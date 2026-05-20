import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from prometheus_client import make_asgi_app

from app.routes import health, uploads, transcriptions, websocket
from app.services.broker import BrokerService
from app.services.storage import StorageService
from app.services.task_store import TaskStore
from app.utils.logging import setup_logging


@asynccontextmanager
async def lifespan(app: FastAPI):
    setup_logging()

    app.state.broker = BrokerService()
    await app.state.broker.connect()

    app.state.storage = StorageService()
    await app.state.storage.initialize()

    app.state.task_store = TaskStore()
    await app.state.task_store.initialize()

    yield

    await app.state.broker.disconnect()
    await app.state.storage.cleanup()
    await app.state.task_store.close()


def create_app() -> FastAPI:
    app = FastAPI(
        title="Local Transcription Service",
        description="Self-hosted A/V transcription platform with GPU inference",
        version="1.0.0",
        lifespan=lifespan,
    )

    cors_origins = os.getenv("CORS_ORIGINS", "http://localhost:3000").split(",")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(health.router, prefix="/health", tags=["health"])
    app.include_router(uploads.router, prefix="/api/v1/uploads", tags=["uploads"])
    app.include_router(transcriptions.router, prefix="/api/v1/transcriptions", tags=["transcriptions"])
    app.include_router(websocket.router, prefix="/ws", tags=["websocket"])

    metrics_app = make_asgi_app()
    app.mount("/metrics", metrics_app)

    return app


app = create_app()
