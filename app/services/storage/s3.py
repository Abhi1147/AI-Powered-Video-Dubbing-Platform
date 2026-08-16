"""AWS S3 storage backend."""
from app.config import settings
from app.services.storage.base import BaseStorage


class S3Storage(BaseStorage):
    name = "s3"

    def __init__(self):
        import boto3

        self.bucket = settings.STORAGE_S3_BUCKET
        self.client = boto3.client("s3")

    def upload(self, local_path: str, key: str) -> str:
        self.client.upload_file(local_path, self.bucket, key)
        return key

    def download(self, key: str, local_path: str) -> str:
        self.client.download_file(self.bucket, key, local_path)
        return local_path

    def get_url(self, key: str, expires_seconds: int = 3600) -> str:
        return self.client.generate_presigned_url(
            "get_object", Params={"Bucket": self.bucket, "Key": key}, ExpiresIn=expires_seconds
        )

    def delete(self, key: str) -> None:
        self.client.delete_object(Bucket=self.bucket, Key=key)

    def exists(self, key: str) -> bool:
        try:
            self.client.head_object(Bucket=self.bucket, Key=key)
            return True
        except Exception:
            return False
