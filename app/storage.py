"""Where patient documents are kept.

- AZURE_STORAGE_CONNECTION_STRING set  -> Azure Blob Storage (used on AKS)
- not set                              -> a local folder (used for local runs and unit tests)

Both backends offer the same three methods, so the API code doesn't care which one is in use.
"""
import os
import re
import uuid
from pathlib import Path

CONTAINER = os.getenv("STORAGE_CONTAINER", "patient-documents")


def safe_name(filename: str) -> str:
    """Keep letters, digits, dot, dash and underscore; drop any folder part."""
    name = os.path.basename(filename or "").strip()
    name = re.sub(r"[^A-Za-z0-9._-]", "_", name)
    return name[:100] or "file"


class LocalStorage:
    kind = "local"

    def __init__(self, root: str):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)

    def save(self, patient_id: int, filename: str, data: bytes, content_type: str) -> str:
        key = f"patients/{patient_id}/{uuid.uuid4().hex[:8]}-{safe_name(filename)}"
        path = self.root / key
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return key

    def list(self, patient_id: int):
        folder = self.root / "patients" / str(patient_id)
        if not folder.exists():
            return []
        return [
            {"name": f"patients/{patient_id}/{p.name}", "size": p.stat().st_size}
            for p in sorted(folder.iterdir())
        ]

    def read(self, key: str):
        path = self.root / key
        if not path.is_file():
            return None, None
        return path.read_bytes(), "application/octet-stream"


class BlobStorage:
    kind = "azure-blob"

    def __init__(self, connection_string: str, container: str):
        from azure.storage.blob import BlobServiceClient

        service = BlobServiceClient.from_connection_string(connection_string)
        self.container = service.get_container_client(container)
        self._ensure_container()

    def _ensure_container(self):
        """Create the container if it is missing (Azurite starts empty). Never stops the app."""
        from azure.core.exceptions import ResourceExistsError

        try:
            self.container.create_container()
        except ResourceExistsError:
            pass
        except Exception as exc:  # e.g. no permission to create: assume it exists
            print(f"Could not check/create container: {exc}", flush=True)

    def save(self, patient_id: int, filename: str, data: bytes, content_type: str) -> str:
        from azure.storage.blob import ContentSettings

        key = f"patients/{patient_id}/{uuid.uuid4().hex[:8]}-{safe_name(filename)}"
        self.container.upload_blob(
            name=key,
            data=data,
            overwrite=False,
            content_settings=ContentSettings(content_type=content_type),
        )
        return key

    def list(self, patient_id: int):
        prefix = f"patients/{patient_id}/"
        return [
            {"name": b.name, "size": b.size}
            for b in self.container.list_blobs(name_starts_with=prefix)
        ]

    def read(self, key: str):
        from azure.core.exceptions import ResourceNotFoundError

        try:
            blob = self.container.get_blob_client(key)
            props = blob.get_blob_properties()
            return blob.download_blob().readall(), props.content_settings.content_type
        except ResourceNotFoundError:
            return None, None


def get_storage():
    conn = os.getenv("AZURE_STORAGE_CONNECTION_STRING", "")
    if conn:
        return BlobStorage(conn, CONTAINER)
    return LocalStorage(os.getenv("LOCAL_STORAGE_DIR", "/tmp/meditrack-docs"))
