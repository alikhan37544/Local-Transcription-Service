import os
import shutil
from typing import Optional
from fastapi import UploadFile
from app.config import get_settings


class StorageService:
    def __init__(self):
        self.settings = get_settings()
        self.base_path = self.settings.storage_path

    async def initialize(self):
        os.makedirs(self.base_path, exist_ok=True)
        os.makedirs(os.path.join(self.base_path, "uploads"), exist_ok=True)
        os.makedirs(os.path.join(self.base_path, "results"), exist_ok=True)
        os.makedirs(os.path.join(self.base_path, "temp"), exist_ok=True)

    def _upload_path(self, file_id: str) -> str:
        return os.path.join(self.base_path, "uploads", file_id)

    def _result_path(self, task_id: str) -> str:
        return os.path.join(self.base_path, "results", f"{task_id}.json")

    async def save_upload(self, file: UploadFile, file_id: str, filename: str) -> str:
        upload_dir = self._upload_path(file_id)
        os.makedirs(upload_dir, exist_ok=True)

        file_path = os.path.join(upload_dir, filename)
        with open(file_path, "wb") as f:
            content = await file.read()
            f.write(content)

        return file_path

    async def upload_exists(self, file_id: str) -> bool:
        return os.path.isdir(self._upload_path(file_id))

    async def get_upload_path(self, file_id: str) -> Optional[str]:
        upload_dir = self._upload_path(file_id)
        if os.path.isdir(upload_dir):
            files = os.listdir(upload_dir)
            if files:
                return os.path.join(upload_dir, files[0])
        return None

    async def save_result(self, task_id: str, result: dict) -> str:
        import json
        result_path = self._result_path(task_id)
        with open(result_path, "w") as f:
            json.dump(result, f, indent=2, ensure_ascii=False)
        return result_path

    async def get_result(self, task_id: str) -> Optional[dict]:
        import json
        result_path = self._result_path(task_id)
        if os.path.exists(result_path):
            with open(result_path, "r") as f:
                return json.load(f)
        return None

    async def delete_upload(self, file_id: str) -> bool:
        upload_dir = self._upload_path(file_id)
        if os.path.isdir(upload_dir):
            shutil.rmtree(upload_dir)
            return True
        return False

    async def cleanup(self):
        temp_dir = os.path.join(self.base_path, "temp")
        if os.path.isdir(temp_dir):
            shutil.rmtree(temp_dir)
            os.makedirs(temp_dir, exist_ok=True)
