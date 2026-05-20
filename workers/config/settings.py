import os
from pydantic_settings import BaseSettings
from functools import lru_cache


class WorkerSettings(BaseSettings):
    worker_id: str = os.getenv("WORKER_ID", "worker-1")
    worker_type: str = os.getenv("WORKER_TYPE", "transcription")

    rabbitmq_host: str = os.getenv("RABBITMQ_HOST", "rabbitmq")
    rabbitmq_port: int = int(os.getenv("RABBITMQ_PORT", "5672"))
    rabbitmq_user: str = os.getenv("RABBITMQ_USER", "transcription")
    rabbitmq_pass: str = os.getenv("RABBITMQ_PASS", "change_me_in_production")
    rabbitmq_vhost: str = "/"

    redis_host: str = os.getenv("REDIS_HOST", "redis")
    redis_port: int = int(os.getenv("REDIS_PORT", "6379"))
    redis_db: int = int(os.getenv("REDIS_DB", "0"))

    model_name: str = os.getenv("MODEL_NAME", "whisper-large-v3-turbo")
    model_quantization: str = os.getenv("MODEL_QUANTIZATION", "int8")
    batch_size: int = int(os.getenv("BATCH_SIZE", "4"))
    max_audio_length_sec: int = int(os.getenv("MAX_AUDIO_LENGTH_SEC", "7200"))

    # Per-model HuggingFace / backend identifiers
    model_whisper_turbo_id: str = os.getenv(
        "MODEL_WHISPER_TURBO_ID", "turbo"
    )
    model_canary_qwen_id: str = os.getenv(
        "MODEL_CANARY_QWEN_ID", "nvidia/canary-qwen-2.5b"
    )
    model_oriserve_hinglish_id: str = os.getenv(
        "MODEL_ORISERVE_HINGLISH_ID", "Oriserve/Whisper-Hindi2Hinglish-Apex"
    )
    model_indic_conformer_id: str = os.getenv(
        "MODEL_INDIC_CONFORMER_ID", "ai4bharat/IndicConformer"
    )

    # Output directory for multi-format results
    results_path: str = os.getenv("RESULTS_PATH", "/data/results")

    vram_reserve_mb: int = int(os.getenv("VRAM_RESERVE_MB", "2048"))
    oom_recovery_attempts: int = int(os.getenv("OOM_RECOVERY_ATTEMPTS", "3"))
    task_ttl_sec: int = int(os.getenv("TASK_TTL_SEC", "3600"))
    heartbeat_interval_sec: int = int(os.getenv("HEARTBEAT_INTERVAL_SEC", "5"))

    storage_path: str = os.getenv("STORAGE_PATH", "/data/uploads")
    models_cache: str = os.getenv("MODELS_CACHE", "/models")
    state_path: str = os.getenv("STATE_PATH", "/app/state")

    log_level: str = os.getenv("LOG_LEVEL", "INFO")
    cuda_visible_devices: str = os.getenv("CUDA_VISIBLE_DEVICES", "0")

    class Config:
        env_file = ".env"
        case_sensitive = False


@lru_cache
def get_settings() -> WorkerSettings:
    return WorkerSettings()
