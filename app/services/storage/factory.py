"""Storage provider factory (Requirement #13). MinIO uses the S3 backend
since it is S3-API-compatible - just point STORAGE_S3_ENDPOINT at MinIO."""
from app.config import settings
from app.services.storage.base import BaseStorage
from app.services.storage.local import LocalStorage


def get_storage() -> BaseStorage:
    provider = settings.STORAGE_PROVIDER.lower()
    if provider in ("s3", "minio"):
        from app.services.storage.s3 import S3Storage

        return S3Storage()
    if provider == "gcs":
        from app.services.storage.gcs import GCSStorage

        return GCSStorage()
    if provider == "azure":
        from app.services.storage.azure_blob import AzureBlobStorage

        return AzureBlobStorage()
    return LocalStorage()
