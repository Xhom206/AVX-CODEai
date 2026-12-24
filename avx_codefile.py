import os
import py_compile
import re
from pathlib import Path

DEFAULT_FILENAME = "code.py"

_PYFILE_RE = re.compile(
    r"(?i)(?:[A-Za-z]:)?(?:[\\/]?[\w\-.]+(?:[\\/][\w\-.]+)*)\.py\b"
)
_NAMED_FILE_RE = re.compile(r"(?i)\b(?:файл|file)\s+([A-Za-zА-Яа-яЁё0-9_\-]+)\b")
_GEN_VERB_RE = re.compile(
    r"(?i)(?<!\w)(?:напиши|написать|сгенерируй|сгенерировать|создай|создать|"
    r"сделай|сделать|реализуй|write|generate|create|make)(?!\w)"
)
_SAVE_START_RE = re.compile(
    r"(?i)^\s*(?:сохрани|сохраните|запиши|запишите|положи|положите|перезапиши|"
    r"помести|save|put|write)\b"
)
_CODE_HINT_RE = re.compile(
    r"(?i)\b(?:код\w*|скрипт\w*|программ\w*|функци\w*|python\w*|питон\w*|котор\w*)\b"
)
_TASK_HINT_RE = re.compile(r"(?i)\b(?:для|котор\w*|чтобы|на\s+тему|по\s+теме)\b")
_SAVE_CUT_RE = re.compile(
    r"(?i)\s+(?:и\s+)?(?:положи|положите|сохрани|сохраните|запиши|запишите|"
    r"перезапиши|помести|save|put|write)\b.*$"
)
_TRAILING_TO_FILE_RE = re.compile(
    r"(?i)\s+(?:в|во|into|to)\s*(?:файл\w*|file|папк\w*|каталог\w*|директори\w*)?\s*$"
)
_LEAD_VERB_RE = re.compile(
    r"(?i)^\s*(?:пожалуйста[,\s]+)?(?:напиши|написать|сгенерируй|сгенерировать|"
    r"создай|создать|сделай|сделать|реализуй|запиши|записать|write|generate|create|make)\b"
)
_LEAD_FILE_RE = re.compile(r"(?i)^\s*(?:файл|скрипт|программу)\b")
_LEAD_CODE_RE = re.compile(
    r"(?i)^\s*(?:с\s+)?(?:кодом|код|скриптом|программой|функцией)\b"
)
_FENCE_RE = re.compile(r"```([A-Za-z0-9_+-]*)[ \t]*\r?\n?(.*?)```", re.S)
_CODE_LINE_RE = re.compile(
    r"^(?:import |from |def |class |async def |@|#|[A-Za-z_]\w*\s*=|print\s*\()"
)


def _find_filename(question):
    m = _PYFILE_RE.search(question)
    if m:
        return m.group(0)
    m = _NAMED_FILE_RE.search(question)
    if m:
        name = m.group(1)
        if name.lower() not in {"с", "для", "код", "кодом", "текст", "текстом"}:
            return name + ".py"
    return None


def _extract_task(question, filename):
    text = (question or "").strip()
    if filename:
        text = text.replace(filename, " ", 1)
    text = _SAVE_CUT_RE.sub(" ", text)
    text = _TRAILING_TO_FILE_RE.sub(" ", text)
    text = _LEAD_VERB_RE.sub(" ", text, count=1)
    text = _LEAD_FILE_RE.sub(" ", text)
    text = _LEAD_CODE_RE.sub(" ", text)
    text = _LEAD_FILE_RE.sub(" ", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip(" \t\r\n,.:;-")


def parse_codefile_request(question):
    q = (question or "").strip()
    if not q:
        return None
    low = q.lower().replace("ё", "е")
    filename = _find_filename(q)
    if not filename:
        return None
    gen = bool(_GEN_VERB_RE.search(q))
    save_start = bool(_SAVE_START_RE.search(q))
    code_hint = bool(_CODE_HINT_RE.search(q))
    task_hint = bool(_TASK_HINT_RE.search(q))
    if save_start and not gen and not task_hint and (code_hint or "этот" in low or "его" in low):
        return {"action": "save_previous", "filename": filename, "task": "", "question": q}
    if (gen or save_start) and code_hint:
        task = _extract_task(q, filename)
        return {"action": "generate", "filename": filename, "task": task, "question": q}
    return None


def build_code_prompt(task, original=""):
    task = (task or "").strip(" \t\r\n,.:;-")
    if not task:
        task = (original or "").strip(" \t\r\n,.:;-")
    if not task:
        return "Напиши код на Python."
    low = task.lower()
    if low.startswith(("котор", "чтобы")):
        return f"Напиши код на Python, {task}."
    if low.startswith(("для ", "на ", "по ", "с ", "про ")):
        return f"Напиши код на Python {task}."
    return f"Напиши код на Python: {task}."


def _compiles(code):
    try:
        compile(code, "<avx_code>", "exec")
        return True
    except SyntaxError:
        return False


def extract_code(text):
    text = text or ""
    blocks = []
    for m in _FENCE_RE.finditer(text):
        lang = (m.group(1) or "").lower()
        code = m.group(2).strip("\n")
        if not code.strip():
            continue
        if lang not in ("", "python", "py", "python3"):
            continue
        blocks.append((len(code), code))
    if blocks:
        blocks.sort(key=lambda item: item[0], reverse=True)
        return blocks[0][1].strip() + "\n"
    stripped = text.strip()
    if not stripped:
        return None
    if _compiles(stripped):
        return stripped + "\n"
    lines = stripped.splitlines()
    for i, line in enumerate(lines):
        if _CODE_LINE_RE.match(line.strip()):
            candidate = "\n".join(lines[i:]).strip()
            if _compiles(candidate):
                return candidate + "\n"
    return None


def resolve_python_path(filename, base_dir):
    base = Path(base_dir).resolve()
    base.mkdir(parents=True, exist_ok=True)
    name = (filename or DEFAULT_FILENAME).strip().strip('"').strip("'")
    name = os.path.expandvars(os.path.expanduser(name))
    path = Path(name)
    if not path.is_absolute():
        path = base / path
    path = path.resolve()
    if path != base and base not in path.parents:
        raise ValueError(f"Доступ разрешён только внутри {base}")
    if path.suffix.lower() != ".py":
        path = path.with_suffix(".py")
    return path


def save_python_code(filename, code, base_dir):
    path = resolve_python_path(filename, base_dir)
    existed = path.exists()
    path.parent.mkdir(parents=True, exist_ok=True)
    content = (code or "").rstrip() + "\n"
    path.write_text(content, encoding="utf-8")
    status = "Файл перезаписан" if existed else "Файл создан"
    try:
        py_compile.compile(str(path), doraise=True)
        check = "py_compile: OK"
    except py_compile.PyCompileError as exc:
        check = f"py_compile: ошибка — {exc}"
    return f"{status}: {path}\n{check}", path
