import os
import uuid
import hashlib
from fastapi import APIRouter, UploadFile, File, HTTPException, Depends
from fastapi.responses import JSONResponse
from app.models.task import AudioFormat
from app.schemas.transcription import UploadResponse
from app.services.storage import StorageService
from app.utils.audio import probe_audio_file

router = APIRouter()


def get_storage() -> StorageService:
    from app.main import app
    return app.state.storage


ALLOWED_EXTENSIONS = {".wav", ".mp3", ".m4a", ".flac", ".ogg", ".aac", ".wma"}
MAX_FILE_SIZE = 500 * 1024 * 1024


def validate_filename(filename: str) -> tuple[str, AudioFormat]:
    ext = os.path.splitext(filename)[1].lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported format: {ext}. Allowed: {', '.join(ALLOWED_EXTENSIONS)}"
        )
    return ext[1:], AudioFormat(ext[1:])


@router.post("/", response_model=UploadResponse)
async def upload_audio(
    file: UploadFile = File(...),
    storage: StorageService = Depends(get_storage),
):
    if not file.filename:
        raise HTTPException(status_code=400, detail="No filename provided")

    ext, audio_format = validate_filename(file.filename)

    file_id = str(uuid.uuid4())
    file_hash = hashlib.sha256(f"{file_id}{file.filename}".encode()).hexdigest()[:12]

    safe_filename = f"{file_hash}_{file.filename}"
    file_path = await storage.save_upload(file, file_id, safe_filename)

    file_size = os.path.getsize(file_path)
    if file_size > MAX_FILE_SIZE:
        await storage.delete_upload(file_id)
        raise HTTPException(
            status_code=413,
            detail=f"File too large: {file_size / 1024 / 1024:.1f}MB (max: {MAX_FILE_SIZE / 1024 / 1024:.0f}MB)"
        )

    duration = await probe_audio_file(file_path)

    return UploadResponse(
        file_id=file_id,
        filename=file.filename,
        file_size_bytes=file_size,
        audio_format=audio_format,
        duration_seconds=duration,
        upload_url=f"/api/v1/uploads/{file_id}",
    )


@router.get("/{file_id}")
async def get_upload_status(
    file_id: str,
    storage: StorageService = Depends(get_storage),
):
    exists = await storage.upload_exists(file_id)
    if not exists:
        raise HTTPException(status_code=404, detail="Upload not found")
    return {"file_id": file_id, "status": "available"}


@router.delete("/{file_id}")
async def delete_upload(
    file_id: str,
    storage: StorageService = Depends(get_storage),
):
    deleted = await storage.delete_upload(file_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Upload not found")
    return {"file_id": file_id, "status": "deleted"}
