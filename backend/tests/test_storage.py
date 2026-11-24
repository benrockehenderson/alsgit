import pytest

from alsgit_api.storage import LocalStorage, get_storage

HASH = "a" * 64


@pytest.fixture
def storage(tmp_path):
    return LocalStorage(tmp_path)


def test_save_then_load_returns_the_bytes(storage):
    storage.save(1, HASH, b"gzipped set")
    assert storage.load(1, HASH) == b"gzipped set"


def test_blob_is_stored_under_project_and_hash(storage, tmp_path):
    storage.save(42, HASH, b"gzipped set")
    assert (tmp_path / "42" / HASH).read_bytes() == b"gzipped set"


def test_saving_an_existing_blob_keeps_the_first_file(storage):
    storage.save(1, HASH, b"first")
    storage.save(1, HASH, b"second")
    assert storage.load(1, HASH) == b"first"


def test_same_hash_in_two_projects_is_stored_twice(storage, tmp_path):
    storage.save(1, HASH, b"gzipped set")
    storage.save(2, HASH, b"gzipped set")
    assert (tmp_path / "1" / HASH).exists()
    assert (tmp_path / "2" / HASH).exists()


def test_save_leaves_no_temporary_files(storage, tmp_path):
    storage.save(1, HASH, b"gzipped set")
    assert [path.name for path in (tmp_path / "1").iterdir()] == [HASH]


def test_load_of_missing_blob_raises(storage):
    with pytest.raises(FileNotFoundError):
        storage.load(1, HASH)


@pytest.mark.parametrize("bad_hash", ["../" + "a" * 61, "A" * 64, "a" * 63, "a" * 65, ""])
def test_save_and_load_reject_anything_but_a_hash(storage, bad_hash):
    with pytest.raises(ValueError):
        storage.save(1, bad_hash, b"data")
    with pytest.raises(ValueError):
        storage.load(1, bad_hash)


def test_app_storage_uses_storage_dir(app):
    with app.app_context():
        assert get_storage().root == app.config["STORAGE_DIR"]
