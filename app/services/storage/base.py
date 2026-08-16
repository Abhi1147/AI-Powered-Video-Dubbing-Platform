"""Storage provider abstraction (Requirement #13)."""
from abc import ABC, abstractmethod


class BaseStorage(ABC):
    name: str = "base"

    @abstractmethod
    def upload(self, local_path: str, key: str) -> str:
        """Upload a local file to `key`. Returns the storage key."""
        raise NotImplementedError

    @abstractmethod
    def download(self, key: str, local_path: str) -> str:
        """Download `key` to a local path. Returns the local path."""
        raise NotImplementedError

    @abstractmethod
    def get_url(self, key: str, expires_seconds: int = 3600) -> str:
        """Return a (possibly signed/temporary) URL to fetch the object directly."""
        raise NotImplementedError

    @abstractmethod
    def delete(self, key: str) -> None:
        raise NotImplementedError

    @abstractmethod
    def exists(self, key: str) -> bool:
        raise NotImplementedError
