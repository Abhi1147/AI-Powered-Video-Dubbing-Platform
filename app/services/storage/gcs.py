"""Google Cloud Storage backend."""
from app.config import settings
from app.services.storage.base import BaseStorage


class GCSStorage(BaseStorage):
    name = "gcs"

    def __init__(self):
        from google.cloud import storage as gcs

        self.bucket_name = settings.STORAGE_GCS_BUCKET
        self.client = gcs.Client()
        self.bucket = self.client.bucket(self.bucket_name)

    def upload(self, local_path: str, key: str) -> str:
        blob = self.bucket.blob(key)
        blob.upload_from_filename(local_path)
        return key

    def download(self, key: str, local_path: str) -> str:
        blob = self.bucket.blob(key)
        blob.download_to_filename(local_path)
        return local_path

    def get_url(self, key: str, expires_seconds: int = 3600) -> str:
        blob = self.bucket.blob(key)
        return blob.generate_signed_url(expiration=expires_seconds)

    def delete(self, key: str) -> None:
        self.bucket.blob(key).delete()

    def exists(self, key: str) -> bool:
        return self.bucket.blob(key).exists()
