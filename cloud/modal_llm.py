"""Neora language model on Modal: Gemma 4 E4B behind an OpenAI-compatible API (vLLM).

Use this instead of Ollama when your computer is too slow. The rest (website, backend, Whisper)
still runs locally; only the language model call goes to Modal.

    modal secret create neora-llm LLM_API_KEY=<choose-a-long-random-string>
    modal deploy cloud/modal_llm.py
    # prints https://<workspace>--neora-llm-serve.modal.run

    LLM_BASE_URL=https://<workspace>--neora-llm-serve.modal.run/v1 \
    LLM_API_KEY=<same string> LLM_MODEL=google/gemma-4-E4B-it ./start.sh

Costs: the GPU (L40S) only runs while requests come in and shuts down 2 minutes after the
last one. The first request after a pause waits for a cold start (1-3 minutes).
"""
import subprocess

import modal

MODEL = "google/gemma-4-E4B-it"
PORT = 8000

image = (
    modal.Image.debian_slim(python_version="3.12")
    .pip_install("vllm[audio]", "huggingface_hub[hf_transfer]")
    .env({"HF_HUB_ENABLE_HF_TRANSFER": "1", "HF_HOME": "/models/hf"})
)
models = modal.Volume.from_name("neora-models", create_if_missing=True)
app = modal.App("neora-llm")


@app.function(
    image=image,
    gpu="L40S",  # 48 GB: Gemma 4 E4B in bf16 plus KV cache
    volumes={"/models": models},
    secrets=[modal.Secret.from_name("neora-llm")],
    scaledown_window=120,  # stop the GPU 2 minutes after the last request
    max_containers=1,
    timeout=1800,
)
@modal.concurrent(max_inputs=32)
@modal.web_server(port=PORT, startup_timeout=900)
def serve():
    import os

    subprocess.Popen([
        "vllm", "serve", MODEL, "--host", "0.0.0.0", "--port", str(PORT),
        "--api-key", os.environ["LLM_API_KEY"],
        "--max-model-len", "8192", "--gpu-memory-utilization", "0.90", "--trust-remote-code",
    ])
