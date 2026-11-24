import os
import re
import tempfile
from pathlib import Path

from flask import current_app

HASH_PATTERN = re.compile(r"[0-9a-f]{64}")


class LocalStorage:
    def __init__(self, root: str | Path):
        self.root = Path(root)

    def _path(self, project_id: int, blob_hash: str) -> Path:
        if not HASH_PATTERN.fullmatch(blob_hash):
            raise ValueError(f"Not a blob hash: {blob_hash!r}")
        return self.root / str(project_id) / blob_hash

    def save(self, project_id: int, blob_hash: str, data: bytes) -> None:
        path = self._path(project_id, blob_hash)
        if path.exists():
            return
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, temp_name = tempfile.mkstemp(dir=path.parent)
        try:
            with os.fdopen(fd, "wb") as file:
                file.write(data)
                file.flush()
                os.fsync(file.fileno())
            os.replace(temp_name, path)
        except BaseException:
            Path(temp_name).unlink(missing_ok=True)
            raise

    def load(self, project_id: int, blob_hash: str) -> bytes:
        return self._path(project_id, blob_hash).read_bytes()


def init_storage(app):
    app.extensions["storage"] = LocalStorage(app.config["STORAGE_DIR"])


def get_storage() -> LocalStorage:
    return current_app.extensions["storage"]
