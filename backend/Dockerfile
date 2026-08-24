# kokoro/misaki require Python >=3.10,<3.13 -- do not bump to 3.13.
FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    HF_HOME=/root/.cache/huggingface

# espeak-ng is required by misaki[en] (kokoro's G2P), not just as a TTS engine.
RUN apt-get update \
    && apt-get install -y --no-install-recommends espeak-ng ffmpeg libgomp1 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# CUDA torch. Kokoro renders about 10x faster on the GPU, and TTS is the
# dominant term in time-to-first-sound, so this is the single biggest latency
# win available. It also covers CTranslate2 (faster-whisper): torch's CUDA
# build depends on the same cuBLAS/cuDNN wheels, so one install serves both and
# there is no separate nvidia-* install to keep in sync.
# libcuda.so itself is injected at runtime by the NVIDIA Container Toolkit,
# which is why this can stay on python:3.12-slim rather than a CUDA base image.
RUN pip install --index-url https://download.pytorch.org/whl/cu124 torch torchaudio

COPY requirements.txt .
RUN pip install -r requirements.txt

ENV LD_LIBRARY_PATH=/usr/local/lib/python3.12/site-packages/nvidia/cublas/lib:/usr/local/lib/python3.12/site-packages/nvidia/cudnn/lib

# misaki (kokoro's G2P) otherwise pip-installs this at first run, which needs
# network on every fresh container and lands outside the cache volume.
RUN python -m spacy download en_core_web_sm

COPY app ./app

EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--reload"]
