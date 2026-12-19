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
