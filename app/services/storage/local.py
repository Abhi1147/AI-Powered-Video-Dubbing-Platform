"""Local filesystem storage - default for dev/single-node deployments."""
import os
import shutil

from app.config import settings
from app.services.storage.base import BaseStorage


class LocalStorage(BaseStorage):
    name = "local"

    def __init__(self, root: str | None = None):
        self.root = root or settings.STORAGE_LOCAL_PATH
        os.makedirs(self.root, exist_ok=True)

    def _path(self, key: str) -> str:
        path = os.path.join(self.root, key)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        return path

    def upload(self, local_path: str, key: str) -> str:
        dest = self._path(key)
        if os.path.abspath(local_path) != os.path.abspath(dest):
            shutil.copyfile(local_path, dest)
        return key

    def download(self, key: str, local_path: str) -> str:
        os.makedirs(os.path.dirname(local_path) or ".", exist_ok=True)
        shutil.copyfile(self._path(key), local_path)
        return local_path

    def get_url(self, key: str, expires_seconds: int = 3600) -> str:
        # Served by the API's static download endpoint rather than a signed URL.
        return f"/api/v1/jobs/files/{key}"

    def delete(self, key: str) -> None:
        path = self._path(key)
        if os.path.exists(path):
            os.remove(path)

    def exists(self, key: str) -> bool:
        return os.path.exists(self._path(key))
