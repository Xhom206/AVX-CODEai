# AVX CODE — Terminal Edition

Terminal-based AI coding assistant for Python, built on **Qwen2.5-Coder-0.5B-Instruct + LoRA**. Runs locally in the command line with a pixel blue cat and `AVX CODE` banner.

**🌐 Web version (no installation):** https://huggingface.co/spaces/Xhom206/AVX-CODE

> The web version runs on ZeroGPU (free quota: 5 minutes/day). The terminal version runs locally with no limits.

## Contents

| File | Description |
|---|---|
| `chat.py` | Terminal chat with pixel cat and file commands |
| `AVX.bat` | Windows launcher (run `AVX` in CMD) |
| `lora_out_v2/` | LoRA adapter (`adapter_config.json`, `adapter_model.safetensors`) |
| `requirements.txt` | Python dependencies |

## Requirements

- Python 3.10+
- Windows (for `AVX.bat`)
- ~1 GB free disk space for the base model Qwen2.5-Coder-0.5B-Instruct

## Installation

```bash
pip install -r requirements.txt

The base model Qwen/Qwen2.5-Coder-0.5B-Instruct is downloaded automatically on first run. You can also set a local path via the BASE_MODEL environment variable.
Run
Option 1: Python
bash

python chat.py

Option 2: AVX.bat

Place AVX.bat in a folder that is in your PATH (e.g., C:\Windows), then in CMD run:
cmd

AVX

Option 3: Limit tokens
bash

python chat.py 512

(512 = maximum tokens in the response)
Terminal Usage

After launch, you will see a blue pixel cat and the AVX CODE banner. Enter a Python question and press Enter.
File Commands (only D:\Desktop)
Command	Description
/ls	List files on the desktop
/read <path>	Read a file
/create <path> <text>	Create or overwrite a file
/mkdir <path>	Create a directory

Or use a phrase: создай файл D:\Desktop\test.txt с текстом Привет мир
Exit

Type exit or press Ctrl+C.
Model

    Base: Qwen/Qwen2.5-Coder-0.5B-Instruct

    Adapter: LoRA, rank 8, alpha 16

    Training: Python code (instruction → code) with replay of earlier examples

    Task: Python code generation

Limitations

    0.5B model — small. Good for simple Python questions, may make mistakes on complex tasks.

    Terminal version runs on CPU (no discrete GPU required).

    File commands work only inside D:\Desktop.

Links

    Web version (Hugging Face Space): https://huggingface.co/spaces/Xhom206/AVX-CODE

    GitHub repository (web version): https://github.com/Xhom206/AVX-CODE

License

MIT
text
