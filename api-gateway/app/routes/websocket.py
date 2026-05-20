import json
from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from app.services.task_store import TaskStore

router = APIRouter()


@router.websocket("/tasks/{task_id}")
async def task_progress_websocket(websocket: WebSocket, task_id: str):
    await websocket.accept()

    task_store = TaskStore()
    await task_store.initialize()

    try:
        while True:
            task = await task_store.get_task(task_id)
            if not task:
                await websocket.send_json({
                    "type": "error",
                    "message": "Task not found"
                })
                break

            await websocket.send_json({
                "type": "progress",
                "task_id": task.id,
                "status": task.status.value,
                "progress": task.progress,
                "worker_id": task.worker_id,
            })

            if task.status.value in ("completed", "failed", "cancelled"):
                if task.status.value == "completed":
                    result = await task_store.get_result(task_id)
                    await websocket.send_json({
                        "type": "completed",
                        "task_id": task.id,
                        "result": result,
                    })
                else:
                    await websocket.send_json({
                        "type": task.status.value,
                        "task_id": task.id,
                        "error": task.error_message,
                    })
                break

            await websocket.receive_text()

    except WebSocketDisconnect:
        pass
    finally:
        await task_store.close()


@router.websocket("/workers")
async def workers_status_websocket(websocket: WebSocket):
    await websocket.accept()

    task_store = TaskStore()
    await task_store.initialize()

    try:
        while True:
            workers = await task_store.get_all_workers()
            await websocket.send_json({
                "type": "workers_status",
                "workers": [w.model_dump() for w in workers],
            })

            await websocket.receive_text()

    except WebSocketDisconnect:
        pass
    finally:
        await task_store.close()
