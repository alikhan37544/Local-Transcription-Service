from fastapi import APIRouter, HTTPException, Depends
from app.schemas.transcription import (
    TranscriptionRequest,
    TranscriptionResponse,
    TaskStatusResponse,
)
from app.services.broker import BrokerService
from app.services.task_store import TaskStore
from app.models.task import TaskStatus

router = APIRouter()


def get_broker() -> BrokerService:
    from app.main import app
    return app.state.broker


def get_task_store() -> TaskStore:
    from app.main import app
    return app.state.task_store


@router.post("/", response_model=TranscriptionResponse)
async def create_transcription_task(
    request: TranscriptionRequest,
    broker: BrokerService = Depends(get_broker),
    task_store: TaskStore = Depends(get_task_store),
):
    task = await task_store.create_task(request)

    await broker.publish_task(task)

    return TranscriptionResponse(
        task_id=task.id,
        status=task.status.value,
        progress=task.progress,
    )


@router.get("/{task_id}", response_model=TaskStatusResponse)
async def get_task_status(
    task_id: str,
    task_store: TaskStore = Depends(get_task_store),
):
    task = await task_store.get_task(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    return TaskStatusResponse(
        task_id=task.id,
        status=task.status.value,
        progress=task.progress,
        worker_id=task.worker_id,
        attempts=task.attempts,
        error_message=task.error_message,
        created_at=task.created_at.isoformat(),
        started_at=task.started_at.isoformat() if task.started_at else None,
        completed_at=task.completed_at.isoformat() if task.completed_at else None,
    )


@router.get("/{task_id}/result")
async def get_transcription_result(
    task_id: str,
    task_store: TaskStore = Depends(get_task_store),
):
    task = await task_store.get_task(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    if task.status != TaskStatus.COMPLETED:
        raise HTTPException(
            status_code=400,
            detail=f"Task not completed. Current status: {task.status.value}"
        )

    result = await task_store.get_result(task_id)
    return result


@router.delete("/{task_id}")
async def cancel_task(
    task_id: str,
    task_store: TaskStore = Depends(get_task_store),
    broker: BrokerService = Depends(get_broker),
):
    task = await task_store.get_task(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    if task.status in (TaskStatus.COMPLETED, TaskStatus.FAILED, TaskStatus.CANCELLED):
        raise HTTPException(status_code=400, detail=f"Cannot cancel task in {task.status.value} state")

    await task_store.update_status(task_id, TaskStatus.CANCELLED)
    await broker.cancel_task(task_id)

    return {"task_id": task_id, "status": "cancelled"}


@router.get("/")
async def list_tasks(
    limit: int = 50,
    offset: int = 0,
    status: str = None,
    task_store: TaskStore = Depends(get_task_store),
):
    tasks = await task_store.list_tasks(limit=limit, offset=offset, status=status)
    return {
        "tasks": [
            TaskStatusResponse(
                task_id=t.id,
                status=t.status.value,
                progress=t.progress,
                worker_id=t.worker_id,
                attempts=t.attempts,
                error_message=t.error_message,
                created_at=t.created_at.isoformat(),
                started_at=t.started_at.isoformat() if t.started_at else None,
                completed_at=t.completed_at.isoformat() if t.completed_at else None,
            )
            for t in tasks
        ],
        "total": await task_store.count_tasks(status=status),
    }
