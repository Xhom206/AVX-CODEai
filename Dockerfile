FROM python:3.11-slim
WORKDIR /app
RUN pip install --no-cache-dir torch --index-url https://download.pytorch.org/whl/cpu --timeout 300 --retries 10
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY chat.py avx_codefile.py ./
COPY lora_out_v4/ ./lora_out_v4/
ENV BASE_MODEL=Qwen/Qwen2.5-Coder-0.5B-Instruct
ENV LORA_ADAPTER=/app/lora_out_v4
RUN python3 -c "from huggingface_hub import snapshot_download; snapshot_download('Qwen/Qwen2.5-Coder-0.5B-Instruct')"
CMD ["python", "chat.py"]