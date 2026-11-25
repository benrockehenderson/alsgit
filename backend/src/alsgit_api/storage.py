import os
import re
import tempfile
from pathlib import Path
from typing import Protocol

import boto3
from botocore.exceptions import ClientError
from flask import current_app

HASH_PATTERN = re.compile(r"[0-9a-f]{64}")


def _check_hash(blob_hash: str) -> None:
    if not HASH_PATTERN.fullmatch(blob_hash):
        raise ValueError(f"Not a blob hash: {blob_hash!r}")


class Storage(Protocol):
    def save(self, project_id: int, blob_hash: str, data: bytes) -> None: ...
    def load(self, project_id: int, blob_hash: str) -> bytes: ...


class LocalStorage:
    def __init__(self, root: str | Path):
        self.root = Path(root)

    def _path(self, project_id: int, blob_hash: str) -> Path:
        _check_hash(blob_hash)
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


class S3Storage:
    def __init__(self, bucket: str, client):
        self.bucket = bucket
        self.client = client

    def _get_key(self, project_id: int, blob_hash: str) -> str:
        _check_hash(blob_hash)
        return f"{project_id}/{blob_hash}"

    def save(self, project_id: int, blob_hash: str, data: bytes) -> None:
        key = self._get_key(project_id, blob_hash)
        try:
            self.client.put_object(Bucket=self.bucket, Key=key, Body=data, IfNoneMatch="*")
        except ClientError as error:
            if error.response["Error"]["Code"] == "PreconditionFailed":
                return
            raise

    def load(self, project_id: int, blob_hash: str) -> bytes:
        key = self._get_key(project_id, blob_hash)
        try:
            response = self.client.get_object(Bucket=self.bucket, Key=key)
            with response["Body"] as body:
                return body.read()
        except self.client.exceptions.NoSuchKey:
            raise FileNotFoundError(f"No blob at s3://{self.bucket}/{key}") from None


def init_storage(app):
    if app.config["STORAGE_BACKEND"] == "local":
        app.extensions["storage"] = LocalStorage(app.config["STORAGE_DIR"])
    else:
        client = boto3.client("s3")
        app.extensions["storage"] = S3Storage(app.config["S3_BUCKET"], client)


def get_storage() -> Storage:
    return current_app.extensions["storage"]
