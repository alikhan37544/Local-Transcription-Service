FROM nvidia/cuda:12.4.1-runtime-ubuntu22.04 AS base

WORKDIR /app

ENV DEBIAN_FRONTEND=noninteractive \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

RUN apt-get update && apt-get install -y --no-install-recommends \
    software-properties-common curl \
    && add-apt-repository -y ppa:deadsnakes/ppa \
    && apt-get update && apt-get install -y --no-install-recommends \
    python3.12 python3.12-dev python3.12-venv \
    ffmpeg libsndfile1 \
    && rm -rf /var/lib/apt/lists/* \
    && ln -sf /usr/bin/python3.12 /usr/bin/python

RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

FROM base AS builder

COPY requirements.txt .
RUN pip install --upgrade pip setuptools wheel
RUN pip install --no-build-isolation -r requirements.txt

FROM base AS production

COPY --from=builder /opt/venv /opt/venv

COPY ./transcription /app/transcription
COPY ./utils /app/utils
COPY ./config /app/config
COPY entrypoint.sh /app/entrypoint.sh
RUN chmod +x /app/entrypoint.sh

RUN useradd -m -u 1000 worker && \
    mkdir -p /app/state && \
    chown -R worker:worker /app

USER worker

ENV PATH="/opt/venv/bin:$PATH" \
    PYTHONPATH="/app" \
    CUDA_VISIBLE_DEVICES=0 \
    PYTORCH_CUDA_ALLOC_CONF="expandable_segments:True,max_split_size_mb:128"

ENTRYPOINT ["/app/entrypoint.sh"]
CMD ["python", "-m", "transcription.worker"]
