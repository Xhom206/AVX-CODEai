import ctypes
import json
import os
import re
import sys
import threading
from pathlib import Path

import torch
from transformers import AutoModelForCausalLM, AutoTokenizer, TextIteratorStreamer
from peft import PeftModel

from avx_office import handle_office_request
from avx_codefile import (
    build_code_prompt,
    extract_code,
    parse_codefile_request,
    save_python_code,
)

BASE_MODEL = r"C:\Users\relotech\lora_qwen\model"
ADAPTER = os.environ.get("LORA_ADAPTER", r"D:\Desktop\LORA_RESULTS\lora_out_v3")
MAX_NEW_TOKENS = int(sys.argv[1]) if len(sys.argv) > 1 else 1024
DESKTOP_DIR = Path(r"D:\Desktop")
HISTORY_PATH = DESKTOP_DIR / "LORA_RESULTS" / "chat_history.json"
HISTORY_LIMIT = 4
CREATOR = "Ахмадуллин Ильназ"
NAME = "AVX CODE"
IDENTITY = f"Я — {NAME}, ИИ-помощник по Python. Мой создатель — {CREATOR}."
SYSTEM = (
    f"You are {NAME}, an AI Python coding assistant created by {CREATOR}. "
    f"Your name is {NAME}; you are not {CREATOR} — {CREATOR} is your creator. "
    f"If asked who you are, say you are {NAME}, an AI assistant created by {CREATOR}. "
    f"If asked who created you, answer: {CREATOR}. "
    "Answer with a short explanation and a Python code block."
)


def _normalize_question(question):
    q = re.sub(r"[^\w\s]", " ", question.lower().replace("ё", "е"))
    return " ".join(q.split())


def identity_reply(question):
    q = _normalize_question(question)
    if not q:
        return None
    markers = (
        "кто ты",
        "ты кто",
        "как тебя зовут",
        "как тебя звать",
        "твое имя",
        "как твое имя",
        "who are you",
        "what are you",
        "what is your name",
        "whats your name",
        "your name",
    )
    return IDENTITY if any(m in q for m in markers) else None


def creator_reply(question):
    q = _normalize_question(question)
    if not q:
        return None
    who = "кто" in q or "who" in q
    action = any(
        w in q
        for w in (
            "создател",
            "создал",
            "сделал",
            "разработал",
            "написал",
            "придумал",
            "created",
            "made",
            "built",
            "developed",
        )
    )
    you = any(
        w in q
        for w in ("тебя", "тебе", "тобой", "твой", "твоя", "твое", "вас", "ваш", "you", "your")
    )
    return CREATOR if who and action and you else None

BLUE = "\033[94m"
ORANGE = "\033[38;2;232;168;124m"
CYAN = "\033[96m"
DIM = "\033[2m"
BOLD = "\033[1m"
RESET = "\033[0m"

PIXEL = {
    "A": ["01110", "10001", "11111", "10001", "10001"],
    "V": ["10001", "10001", "10001", "01010", "00100"],
    "X": ["10001", "01010", "00100", "01010", "10001"],
    "Q": ["01110", "10001", "10001", "01110", "00001"],
    "W": ["10001", "10001", "10101", "10101", "01010"],
    "E": ["11111", "10000", "11110", "10000", "11111"],
    "N": ["10001", "11001", "10101", "10011", "10001"],
    " ": ["000", "000", "000", "000", "000"],
    "C": ["01110", "10001", "10000", "10001", "01110"],
    "O": ["01110", "10001", "10001", "10001", "01110"],
    "D": ["11110", "10001", "10001", "10001", "11110"],
}

CAT = [
    "       ██     ██       ",
    "       ███   ███       ",
    "      ███████████      ",
    "     █████████████     ",
    "    ████ ██ ██ ████    ",
    "    ███████████████    ",
    "     █████████████     ",
    "      ███████████      ",
    "       ██     ██       ",
]


def enable_ansi():
    try:
        kernel32 = ctypes.windll.kernel32
        kernel32.SetConsoleOutputCP(65001)
        kernel32.SetConsoleCP(65001)
        handle = kernel32.GetStdHandle(-11)
        mode = ctypes.c_uint32()
        kernel32.GetConsoleMode(handle, ctypes.byref(mode))
        kernel32.SetConsoleMode(handle, mode.value | 0x0004)
    except Exception:
        pass
    if not sys.stdout.isatty():
        for stream in (sys.stdout, sys.stderr):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass


def pixel_word(word):
    rows = [""] * 5
    for ch in word.upper():
        glyph = PIXEL.get(ch, PIXEL[" "])
        for i in range(5):
            rows[i] += glyph[i].replace("1", "█").replace("0", " ") + " "
    return rows


def box(lines, width=64):
    top = "╭" + "─" * width + "╮"
    bottom = "╰" + "─" * width + "╯"
    out = [ORANGE + top + RESET]
    for line in lines:
        out.append(ORANGE + "│" + RESET + " " + line)
    out.append(ORANGE + bottom + RESET)
    return "\n".join(out)


def _safe_desktop_path(raw):
    raw = os.path.expandvars(os.path.expanduser(str(raw).strip().strip('"').strip("'")))
    path = Path(raw)
    if not path.is_absolute():
        path = DESKTOP_DIR / path
    base = DESKTOP_DIR.resolve()
    path = path.resolve()
    if path != base and base not in path.parents:
        raise ValueError("Доступ разрешён только внутри D:\\Desktop")
    return path


def read_file(path):
    p = _safe_desktop_path(path)
    if not p.exists():
        return f"Файл не найден: {p}"
    if p.is_dir():
        return f"Это папка, а не файл: {p}"
    return p.read_text(encoding="utf-8")


def create_file(path, content=""):
    p = _safe_desktop_path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(content, encoding="utf-8")
    return f"Файл создан: {p}"


def create_dir(path):
    p = _safe_desktop_path(path)
    p.mkdir(parents=True, exist_ok=True)
    return f"Папка создана: {p}"


def list_dir(path="."):
    p = _safe_desktop_path(path)
    if not p.exists():
        return f"Папка не найдена: {p}"
    if not p.is_dir():
        return f"Это не папка: {p}"
    lines = []
    for child in sorted(p.iterdir(), key=lambda x: (not x.is_dir(), x.name.lower())):
        if child.is_dir():
            lines.append(f"[DIR]  {child.name}/")
        else:
            try:
                size = child.stat().st_size
            except OSError:
                size = 0
            lines.append(f"       {child.name} ({size} байт)")
    return "\n".join(lines) if lines else "(пусто)"


def load_history():
    try:
        data = json.loads(HISTORY_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    if not isinstance(data, list):
        return []
    history = []
    for item in data:
        if isinstance(item, dict) and "user" in item and "assistant" in item:
            history.append({"user": str(item["user"]), "assistant": str(item["assistant"])})
    return history[-HISTORY_LIMIT:]


def save_history(history):
    try:
        HISTORY_PATH.parent.mkdir(parents=True, exist_ok=True)
        trimmed = history[-HISTORY_LIMIT:]
        HISTORY_PATH.write_text(
            json.dumps(trimmed, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
    except OSError:
        pass


TOOLS = {
    "read_file": read_file,
    "create_file": create_file,
    "create_dir": create_dir,
    "list_dir": list_dir,
}

TOOLS_HELP = (
    "Инструменты (только D:\\Desktop):\n"
    "  /read <путь>                — прочитать файл\n"
    "  /create <путь> <текст>      — создать/перезаписать файл\n"
    "  /mkdir <путь>               — создать папку\n"
    "  /ls [путь]                  — список файлов\n"
    "  /clear                      — очистить историю диалога\n"
    "Также понимаются фразы: «прочитай файл X», «создай файл X с текстом Y», "
    "«создай папку X», «покажи файлы в X».\n"
    "Генерация кода в файл (только D:\\Desktop):\n"
    "  «напиши код для сложения чисел и положи его в файл file.py»\n"
    "  «создай file.py с кодом для сортировки списка»\n"
    "  «сохрани этот код в my_script.py»\n"
    "Office-документы (MCP mcp-docgen, только D:\\Desktop):\n"
    "  «создай Word-файл ...»       — создать .docx\n"
    "  «создай презентацию ...»     — создать .pptx\n"
    "  «создай таблицу ...»         — создать .xlsx\n"
    "  «создай Word, презентацию и таблицу ...» — все три файла сразу."
)


def call_tool(name, args):
    fn = TOOLS.get(name)
    if fn is None:
        return f"Неизвестный инструмент: {name}"
    try:
        if isinstance(args, str):
            args = {"path": args}
        args = dict(args or {})
        if name == "create_file" and "content" not in args:
            args["content"] = args.pop("text", "")
        return fn(**args)
    except Exception as exc:
        return f"Ошибка инструмента {name}: {exc}"


def try_direct_tool(question):
    q = question.strip()
    creator = creator_reply(q)
    if creator is not None:
        return creator
    identity = identity_reply(q)
    if identity is not None:
        return identity
    office = handle_office_request(q, DESKTOP_DIR)
    if office is not None:
        return office
    if q.startswith("/"):
        cmd, _, rest = q.partition(" ")
        rest = rest.strip()
        if cmd in ("/tools", "/help"):
            return TOOLS_HELP
        if cmd in ("/read", "/read_file"):
            return call_tool("read_file", {"path": rest})
        if cmd in ("/create", "/create_file"):
            path, _, content = rest.partition(" ")
            return call_tool("create_file", {"path": path, "content": content})
        if cmd in ("/mkdir", "/create_dir"):
            return call_tool("create_dir", {"path": rest})
        if cmd in ("/ls", "/list_dir"):
            return call_tool("list_dir", {"path": rest or "."})
        return None

    m = re.match(r"^(?:прочитай|прочти|read)\s+(?:файл\s+)?(.+)$", q, re.I)
    if m:
        return call_tool("read_file", {"path": m.group(1).strip()})
    m = re.match(r"^покажи\s+(?:содержимое\s+)?файл\s+(.+)$", q, re.I)
    if m:
        return call_tool("read_file", {"path": m.group(1).strip()})
    m = re.match(r"^(?:создай|сделай|запиши|create)\s+файл\s+(.+)$", q, re.I)
    if m:
        rest = m.group(1).strip()
        path, sep, content = rest.partition(" ")
        for marker in (" с текстом ", " с содержимым ", " текст ", " содержимое ", " content "):
            if sep and (content.startswith(marker.strip() + " ") or (" " + content).startswith(" " + marker)):
                content = content.split(marker.strip(), 1)[1].strip()
                break
        return call_tool("create_file", {"path": path, "content": content})
    m = re.match(r"^(?:создай|сделай|create)\s+(?:папку|каталог|директорию|folder|dir)\s+(.+)$", q, re.I)
    if m:
        return call_tool("create_dir", {"path": m.group(1).strip()})
    m = re.match(r"^(?:покажи\s+)?(?:список\s+)?(?:файлы|файлов|содержимое|list)\b(?:\s+(?:в\s+)?(?:папке\s+)?(.*))?$", q, re.I)
    if m:
        return call_tool("list_dir", {"path": (m.group(1) or ".").strip() or "."})
    return None


TOOL_CALL_RE = re.compile(r"```(?:tool|json)\s*(\{.*?\})\s*```|<tool_call>\s*(\{.*?\})\s*</tool_call>", re.S)


def execute_tool_calls_in_text(text):
    executed = False
    for match in TOOL_CALL_RE.finditer(text):
        raw = match.group(1) or match.group(2)
        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            continue
        if not isinstance(data, dict):
            continue
        name = data.get("name")
        if name not in TOOLS:
            continue
        args = data.get("arguments", data.get("args", data.get("parameters", {})))
        result = call_tool(name, args)
        print(f"\n{BLUE}{BOLD}⚙ {name}{RESET} {DIM}{args}{RESET}")
        print(f"{BLUE}{result}{RESET}")
        executed = True
    return executed


def banner():
    os.system("cls" if os.name == "nt" else "clear")
    art = [ORANGE + "  " + line + RESET for line in CAT]
    title = [ORANGE + BOLD + "  " + row + RESET for row in pixel_word("AVX CODE")]
    print()
    print("\n".join(art))
    print()
    print("\n".join(title))
    print()
    info = [
        f"{BOLD}Добро пожаловать в AVX CODE{RESET} {DIM}(Claude Code style){RESET}",
        f"{DIM}База:{RESET} Qwen2.5-Coder-0.5B-Instruct  {DIM}+ LoRA v3 (r=8){RESET}",
        f"{DIM}Устройство:{RESET} CPU  {DIM}Потоки:{RESET} {torch.get_num_threads()}  {DIM}Max tokens:{RESET} {MAX_NEW_TOKENS}",
        f"{DIM}Файлы (D:\\Desktop):{RESET} /read  /create  /mkdir  /ls  {DIM}(или «создай файл ...»){RESET}",
        f"{DIM}Память:{RESET} последние {HISTORY_LIMIT} пары  {DIM}Очистка:{RESET} /clear",
        f"{DIM}Задайте вопрос по Python. Выход: {RESET}{BOLD}exit{RESET}{DIM} или Ctrl+C{RESET}",
    ]
    print(box(info))
    print()


def main():
    enable_ansi()
    torch.set_num_threads(os.cpu_count() or 4)
    banner()

    print(f"{DIM}Загрузка модели...{RESET}", flush=True)
    tokenizer = AutoTokenizer.from_pretrained(BASE_MODEL)
    model = AutoModelForCausalLM.from_pretrained(BASE_MODEL, dtype=torch.float32)
    model = PeftModel.from_pretrained(model, ADAPTER)
    model.eval()
    print(f"{DIM}Модель готова.{RESET}\n", flush=True)
    history = load_history()
    if history:
        print(f"{DIM}Загружена история диалога: {len(history)} пар(ы).{RESET}\n", flush=True)

    while True:
        try:
            question = input(BLUE + BOLD + "❯ " + RESET).strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if not question:
            continue
        if question.lower() in {"exit", "quit", "/exit", ":q"}:
            break
        if question.lower() == "/clear":
            history.clear()
            save_history(history)
            print(f"\n{DIM}История диалога очищена.{RESET}\n")
            continue

        code_request = parse_codefile_request(question)
        if code_request is not None and code_request["action"] == "save_previous":
            previous = history[-1]["assistant"] if history else ""
            code = extract_code(previous)
            if code is None:
                print(f"\n{BLUE}Не найден предыдущий код для сохранения.{RESET}\n")
                continue
            try:
                result, _ = save_python_code(code_request["filename"], code, DESKTOP_DIR)
            except Exception as exc:
                print(f"\n{BLUE}Ошибка сохранения файла: {exc}{RESET}\n")
                continue
            print(f"\n{BLUE}{result}{RESET}\n")
            continue

        if code_request is None or code_request["action"] != "generate":
            tool_result = try_direct_tool(question)
            if tool_result is not None:
                print(f"\n{BLUE}{tool_result}{RESET}\n")
                continue
            model_question = question
        else:
            model_question = build_code_prompt(code_request["task"], question)

        messages = [{"role": "system", "content": SYSTEM}]
        for turn in history:
            messages.append({"role": "user", "content": turn["user"]})
            messages.append({"role": "assistant", "content": turn["assistant"]})
        messages.append({"role": "user", "content": model_question})
        prompt = tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
        inputs = tokenizer(prompt, return_tensors="pt")
        streamer = TextIteratorStreamer(tokenizer, skip_prompt=True, skip_special_tokens=True)
        thread = threading.Thread(
            target=model.generate,
            kwargs=dict(
                **inputs,
                max_new_tokens=MAX_NEW_TOKENS,
                do_sample=False,
                repetition_penalty=1.05,
                pad_token_id=tokenizer.pad_token_id or tokenizer.eos_token_id,
                streamer=streamer,
            ),
            daemon=True,
        )

        print()
        thread.start()
        print(CYAN + "⏺" + RESET, end=" ", flush=True)
        answer = ""
        try:
            for chunk in streamer:
                answer += chunk
                sys.stdout.write(CYAN + chunk + RESET)
                sys.stdout.flush()
        except KeyboardInterrupt:
            print(f"\n{DIM}Генерация прервана.{RESET}")
            continue
        thread.join()
        execute_tool_calls_in_text(answer)
        if code_request is not None and code_request["action"] == "generate":
            code = extract_code(answer)
            if code is None:
                print(f"\n{BLUE}Не удалось извлечь Python-код из ответа; файл не сохранён.{RESET}")
            else:
                try:
                    result, _ = save_python_code(code_request["filename"], code, DESKTOP_DIR)
                    print(f"\n{BLUE}{result}{RESET}")
                except Exception as exc:
                    print(f"\n{BLUE}Ошибка сохранения файла: {exc}{RESET}")
        history.append({"user": question, "assistant": answer})
        del history[:-HISTORY_LIMIT]
        save_history(history)
        print("\n")

    print(BLUE + "До встречи! / Bye!" + RESET)


if __name__ == "__main__":
    main()
