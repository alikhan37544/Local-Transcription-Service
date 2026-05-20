from pydantic import BaseModel, Field
from typing import Optional
from app.models.task import TaskPriority, TranscriptionModel, Language, AudioFormat


class UploadResponse(BaseModel):
    file_id: str
    filename: str
    file_size_bytes: int
    audio_format: AudioFormat
    duration_seconds: Optional[float] = None
    upload_url: str


class TranscriptionRequest(BaseModel):
    file_id: str
    model: TranscriptionModel = TranscriptionModel.WHISPER_LARGE_V3_TURBO
    language: Language = Language.AUTO
    task_type: str = "transcribe"
    word_timestamps: bool = False
    temperature: float = 0.0
    priority: TaskPriority = TaskPriority.NORMAL
    output_formats: list[str] = ["txt", "srt", "vtt", "json"]


class TranscriptionResponse(BaseModel):
    task_id: str
    status: str
    progress: float = 0.0
    result_url: Optional[str] = None
    error_message: Optional[str] = None


class TranscriptionResult(BaseModel):
    task_id: str
    text: str
    segments: list[dict]
    language: str
    duration: float
    word_timestamps: Optional[list[dict]] = None


class TaskStatusResponse(BaseModel):
    task_id: str
    status: str
    progress: float
    worker_id: Optional[str] = None
    attempts: int
    error_message: Optional[str] = None
    created_at: str
    started_at: Optional[str] = None
    completed_at: Optional[str] = None


class WorkerStatusResponse(BaseModel):
    worker_id: str
    status: str
    current_task_id: Optional[str] = None
    gpu_memory_used_mb: int
    gpu_memory_total_mb: int
    tasks_completed: int
    tasks_failed: int
    last_heartbeat: str
    crash_count: int
