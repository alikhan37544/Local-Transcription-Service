#!/bin/bash
set -e

echo "=== Transcription Worker Starting ==="
echo "Worker ID: ${WORKER_ID:-unknown}"
echo "Model: ${MODEL_NAME:-openai/whisper-large-v3-turbo}"
echo "VRAM Reserve: ${VRAM_RESERVE_MB:-2048}MB"
echo "OOM Recovery Attempts: ${OOM_RECOVERY_ATTEMPTS:-3}"

# Pre-download model if specified
if [ -n "$MODEL_NAME" ]; then
    echo "Pre-loading model: $MODEL_NAME"
    python -c "
import os
os.environ['TRANSFORMERS_CACHE'] = '/models'
from faster_whisper import WhisperModel
print('Loading model into memory...')
model = WhisperModel(
    '${MODEL_NAME}',
    device='cuda',
    compute_type='int8',
    download_root='/models'
)
print('Model loaded successfully')
del model
import torch
torch.cuda.empty_cache()
print('VRAM cleared, ready for tasks')
"
fi

echo "=== Worker Ready ==="
exec "$@"
