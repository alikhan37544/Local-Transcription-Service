import json
import asyncio
from typing import Optional
from datetime import datetime
import redis.asyncio as aioredis
from app.models.task import TranscriptionTask, TaskStatus, WorkerState
from app.schemas.transcription import TranscriptionRequest
from app.config import get_settings


class TaskStore:
    def __init__(self):
        self.settings = get_settings()
        self.redis: Optional[aioredis.Redis] = None

    async def initialize(self):
        self.redis = aioredis.Redis(
            host=self.settings.redis_host,
            port=self.settings.redis_port,
            db=self.settings.redis_db,
            decode_responses=True,
        )

    async def close(self):
        if self.redis:
            await self.redis.close()

    async def create_task(self, request: TranscriptionRequest) -> TranscriptionTask:
        from app.services.storage import StorageService
        storage = StorageService()

        file_path = await storage.get_upload_path(request.file_id)
        if not file_path:
            raise ValueError(f"File not found: {request.file_id}")

        import os
        filename = os.path.basename(file_path)
        file_size = os.path.getsize(file_path)
        ext = os.path.splitext(filename)[1][1:]

        task = TranscriptionTask(
            file_id=request.file_id,
            filename=filename,
            file_path=file_path,
            file_size_bytes=file_size,
            audio_format=ext,
            model=request.model,
            language=request.language,
            task_type=request.task_type,
            word_timestamps=request.word_timestamps,
            temperature=request.temperature,
            priority=request.priority,
            output_formats=request.output_formats,
        )

        await self.redis.set(
            f"task:{task.id}",
            json.dumps(task.model_dump()),
            ex=86400,
        )

        await self.redis.lpush("tasks:all", task.id)

        return task

    async def get_task(self, task_id: str) -> Optional[TranscriptionTask]:
        data = await self.redis.get(f"task:{task_id}")
        if data:
            return TranscriptionTask(**json.loads(data))
        return None

    async def update_task(self, task: TranscriptionTask):
        task.updated_at = datetime.utcnow()
        await self.redis.set(
            f"task:{task.id}",
            json.dumps(task.model_dump()),
            ex=86400,
        )

        if task.worker_id:
            await self.redis.set(
                f"worker:{task.worker_id}:current_task",
                task.id,
                ex=3600,
            )

    async def update_status(self, task_id: str, status: TaskStatus, **kwargs):
        task = await self.get_task(task_id)
        if task:
            task.status = status
            if status == TaskStatus.PROCESSING:
                task.started_at = datetime.utcnow()
            elif status in (TaskStatus.COMPLETED, TaskStatus.FAILED, TaskStatus.CANCELLED):
                task.completed_at = datetime.utcnow()
            for key, value in kwargs.items():
                setattr(task, key, value)
            await self.update_task(task)

    async def update_progress(self, task_id: str, progress: float):
        await self.redis.set(
            f"task:{task_id}:progress",
            str(progress),
            ex=3600,
        )

    async def save_result(self, task_id: str, result: dict):
        from app.services.storage import StorageService
        storage = StorageService()
        result_path = await storage.save_result(task_id, result)
        await self.update_status(task_id, TaskStatus.COMPLETED, result_path=result_path)

    async def get_result(self, task_id: str) -> Optional[dict]:
        from app.services.storage import StorageService
        storage = StorageService()
        return await storage.get_result(task_id)

    async def list_tasks(self, limit: int = 50, offset: int = 0, status: str = None) -> list[TranscriptionTask]:
        task_ids = await self.redis.lrange("tasks:all", offset, offset + limit - 1)
        tasks = []
        for task_id in task_ids:
            task = await self.get_task(task_id)
            if task and (not status or task.status.value == status):
                tasks.append(task)
        return tasks

    async def count_tasks(self, status: str = None) -> int:
        if not status:
            return await self.redis.llen("tasks:all")

        count = 0
        task_ids = await self.redis.lrange("tasks:all", 0, -1)
        for task_id in task_ids:
            task = await self.get_task(task_id)
            if task and task.status.value == status:
                count += 1
        return count

    async def register_worker(self, worker_state: WorkerState):
        await self.redis.set(
            f"worker:{worker_state.worker_id}",
            json.dumps(worker_state.model_dump()),
            ex=120,
        )
        await self.redis.sadd("workers:active", worker_state.worker_id)

    async def update_worker_heartbeat(self, worker_id: str, state: dict):
        state["last_heartbeat"] = datetime.utcnow().isoformat()
        await self.redis.set(
            f"worker:{worker_id}",
            json.dumps(state),
            ex=120,
        )

    async def get_all_workers(self) -> list[WorkerState]:
        worker_ids = await self.redis.smembers("workers:active")
        workers = []
        for worker_id in worker_ids:
            data = await self.redis.get(f"worker:{worker_id}")
            if data:
                workers.append(WorkerState(**json.loads(data)))
        return workers
