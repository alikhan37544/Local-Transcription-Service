import os
from pydantic_settings import BaseSettings
from functools import lru_cache


class Settings(BaseSettings):
    redis_host: str = os.getenv("REDIS_HOST", "redis")
    redis_port: int = int(os.getenv("REDIS_PORT", "6379"))
    redis_db: int = int(os.getenv("REDIS_DB", "0"))

    rabbitmq_host: str = os.getenv("RABBITMQ_HOST", "rabbitmq")
    rabbitmq_port: int = int(os.getenv("RABBITMQ_PORT", "5672"))
    rabbitmq_user: str = os.getenv("RABBITMQ_USER", "transcription")
    rabbitmq_pass: str = os.getenv("RABBITMQ_PASS", "change_me_in_production")
    rabbitmq_vhost: str = "/"

    jwt_secret: str = os.getenv("JWT_SECRET", "change_me")
    jwt_expiry: int = int(os.getenv("JWT_EXPIRY", "3600"))

    max_upload_size_mb: int = int(os.getenv("MAX_UPLOAD_SIZE_MB", "500"))
    allowed_audio_formats: str = "wav,mp3,m4a,flac,ogg"

    storage_path: str = os.getenv("STORAGE_PATH", "/data/uploads")

    log_level: str = os.getenv("LOG_LEVEL", "INFO")

    @property
    def allowed_audio_formats_list(self) -> list[str]:
        return self.allowed_audio_formats.split(",")

    class Config:
        env_file = ".env"
        case_sensitive = False


@lru_cache
def get_settings() -> Settings:
    return Settings()
