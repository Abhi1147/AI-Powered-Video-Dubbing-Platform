"""Azure Blob Storage backend."""
from app.config import settings
from app.services.storage.base import BaseStorage


class AzureBlobStorage(BaseStorage):
    name = "azure"

    def __init__(self):
        from azure.storage.blob import BlobServiceClient

        conn_str = settings.__dict__.get("AZURE_STORAGE_CONNECTION_STRING")
        self.container = settings.STORAGE_AZURE_CONTAINER
        self.service = BlobServiceClient.from_connection_string(conn_str)
        self.client = self.service.get_container_client(self.container)

    def upload(self, local_path: str, key: str) -> str:
        with open(local_path, "rb") as f:
            self.client.upload_blob(name=key, data=f, overwrite=True)
        return key

    def download(self, key: str, local_path: str) -> str:
        with open(local_path, "wb") as f:
            f.write(self.client.download_blob(key).readall())
        return local_path

    def get_url(self, key: str, expires_seconds: int = 3600) -> str:
        return f"{self.client.url}/{key}"

    def delete(self, key: str) -> None:
        self.client.delete_blob(key)

    def exists(self, key: str) -> bool:
        return self.client.get_blob_client(key).exists()
