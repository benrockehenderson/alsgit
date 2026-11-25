import boto3
import pytest
from botocore.exceptions import ClientError
from moto import mock_aws

from alsgit_api import create_app
from alsgit_api.storage import LocalStorage, S3Storage, get_storage

HASH = "a" * 64
BUCKET = "test-blobs"


@pytest.fixture
def aws(monkeypatch):
    monkeypatch.delenv("AWS_PROFILE", raising=False)
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "testing")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "testing")
    monkeypatch.setenv("AWS_DEFAULT_REGION", "us-east-1")
    with mock_aws():
        yield


@pytest.fixture
def s3_storage(aws):
    client = boto3.client("s3")
    client.create_bucket(Bucket=BUCKET)
    return S3Storage(BUCKET, client)


@pytest.fixture
def local_storage(tmp_path):
    return LocalStorage(tmp_path)


@pytest.fixture(params=["local", "s3"])
def storage(request):
    return request.getfixturevalue(f"{request.param}_storage")


def test_save_then_load_returns_the_bytes(storage):
    storage.save(1, HASH, b"gzipped set")
    assert storage.load(1, HASH) == b"gzipped set"


def test_saving_an_existing_blob_keeps_the_first_file(storage):
    storage.save(1, HASH, b"first")
    storage.save(1, HASH, b"second")
    assert storage.load(1, HASH) == b"first"


def test_same_hash_in_two_projects_is_stored_twice(storage):
    storage.save(1, HASH, b"project one")
    storage.save(2, HASH, b"project two")
    assert storage.load(1, HASH) == b"project one"
    assert storage.load(2, HASH) == b"project two"


def test_load_of_missing_blob_raises(storage):
    with pytest.raises(FileNotFoundError):
        storage.load(1, HASH)


@pytest.mark.parametrize("bad_hash", ["../" + "a" * 61, "A" * 64, "a" * 63, "a" * 65, ""])
def test_save_and_load_reject_anything_but_a_hash(storage, bad_hash):
    with pytest.raises(ValueError):
        storage.save(1, bad_hash, b"data")
    with pytest.raises(ValueError):
        storage.load(1, bad_hash)


def test_local_blob_is_stored_under_project_and_hash(local_storage, tmp_path):
    local_storage.save(42, HASH, b"gzipped set")
    assert (tmp_path / "42" / HASH).read_bytes() == b"gzipped set"


def test_local_save_leaves_no_temporary_files(local_storage, tmp_path):
    local_storage.save(1, HASH, b"gzipped set")
    assert [path.name for path in (tmp_path / "1").iterdir()] == [HASH]


def test_s3_save_raises_other_errors(aws):
    storage = S3Storage("no-such-bucket", boto3.client("s3"))
    with pytest.raises(ClientError, match="NoSuchBucket"):
        storage.save(1, HASH, b"gzipped set")


def test_app_storage_uses_storage_dir(app):
    with app.app_context():
        assert get_storage().root == app.config["STORAGE_DIR"]


def test_app_uses_s3_when_configured(aws):
    app = create_app({"SECRET_KEY": "test", "STORAGE_BACKEND": "s3", "S3_BUCKET": BUCKET})
    with app.app_context():
        assert isinstance(get_storage(), S3Storage)


def test_unknown_storage_backend_fails_at_startup(tmp_path):
    with pytest.raises(RuntimeError, match="STORAGE_BACKEND"):
        create_app({"SECRET_KEY": "test", "STORAGE_BACKEND": "S3", "STORAGE_DIR": tmp_path})
