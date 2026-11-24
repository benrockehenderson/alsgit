import gzip
import io
from pathlib import Path

import pytest
from lxml import etree

from als_engine.hashing import content_hash
from als_engine.loading import (
    InvalidSetError,
    SetTooLargeError,
    dump_als,
    load_als,
    save_als,
)

FIXTURES = Path(__file__).parent / "fixtures"


def test_load_als_reads_base_fixture():
    tree = load_als(FIXTURES / "base.als")
    root = tree.getroot()

    assert root.tag == "Ableton"
    assert root.get("Creator") == "Ableton Live 12.4.16"
    assert root.find("LiveSet/NextPointeeId").get("Value") == "25863"


def test_load_als_from_file_object_matches_path():
    from_path = load_als(FIXTURES / "base.als")
    from_object = load_als(io.BytesIO((FIXTURES / "base.als").read_bytes()))

    assert etree.tostring(from_object, method="c14n") == etree.tostring(from_path, method="c14n")


def test_load_als_accepts_set_exactly_at_limit():
    gzipped = (FIXTURES / "base.als").read_bytes()
    xml_size = len(gzip.decompress(gzipped))

    tree = load_als(io.BytesIO(gzipped), max_xml_bytes=xml_size)

    assert tree.getroot().tag == "Ableton"


def test_load_als_rejects_set_one_byte_over_limit():
    gzipped = (FIXTURES / "base.als").read_bytes()
    xml_size = len(gzip.decompress(gzipped))

    with pytest.raises(SetTooLargeError):
        load_als(io.BytesIO(gzipped), max_xml_bytes=xml_size - 1)


def test_load_als_rejects_gzip_bomb():
    bomb = gzip.compress(b"\0" * 10_000_000)

    with pytest.raises(SetTooLargeError):
        load_als(io.BytesIO(bomb), max_xml_bytes=1_000_000)


def test_load_als_rejects_non_gzip_file():
    with pytest.raises(InvalidSetError):
        load_als(FIXTURES / "README.md")


def test_load_als_rejects_gzip_that_is_not_xml(tmp_path):
    not_xml = tmp_path / "not_xml.als"
    not_xml.write_bytes(gzip.compress(b"this is not xml"))

    with pytest.raises(InvalidSetError):
        load_als(not_xml)


def test_load_als_rejects_empty_file():
    with pytest.raises(InvalidSetError):
        load_als(io.BytesIO(b""))


def test_load_als_rejects_truncated_gzip():
    gzipped = (FIXTURES / "base.als").read_bytes()

    with pytest.raises(InvalidSetError):
        load_als(io.BytesIO(gzipped[: len(gzipped) // 2]))


def test_load_als_rejects_corrupt_gzip():
    gzipped = (FIXTURES / "base.als").read_bytes()
    corrupt = gzipped[:100] + b"\0" * 50 + gzipped[150:]

    with pytest.raises(InvalidSetError):
        load_als(io.BytesIO(corrupt))


def test_load_als_rejects_xml_that_is_not_a_live_set():
    with pytest.raises(InvalidSetError):
        load_als(io.BytesIO(gzip.compress(b"<foo/>")))


def test_load_als_keeps_original_error_as_cause():
    with pytest.raises(InvalidSetError) as caught:
        load_als(FIXTURES / "README.md")

    assert isinstance(caught.value.__cause__, gzip.BadGzipFile)


def test_load_als_does_not_wrap_missing_file(tmp_path):
    with pytest.raises(FileNotFoundError):
        load_als(tmp_path / "missing.als")


def test_load_als_does_not_expand_entities(tmp_path):
    # Live never writes entities. Expanding them is how XXE and
    # "billion laughs" attacks work... the parser must leave them alone.
    with_entity = tmp_path / "entity.als"
    with_entity.write_bytes(
        gzip.compress(b'<!DOCTYPE Ableton [<!ENTITY s "expanded">]><Ableton>&s;</Ableton>')
    )

    root = load_als(with_entity).getroot()

    assert root.text != "expanded"


def test_load_als_does_not_read_external_files(tmp_path):
    secret = tmp_path / "secret.txt"
    secret.write_text("TOP-SECRET")
    attack = tmp_path / "attack.als"
    attack.write_bytes(
        gzip.compress(
            f'<!DOCTYPE Ableton [<!ENTITY s SYSTEM "file://{secret}">]><Ableton>&s;</Ableton>'.encode()
        )
    )

    root = load_als(attack).getroot()

    assert "TOP-SECRET" not in etree.tostring(root, encoding="unicode")


def test_load_then_save_round_trip(tmp_path):
    original = load_als(FIXTURES / "base.als")
    copy_path = tmp_path / "copy.als"

    save_als(original, copy_path)
    reloaded = load_als(copy_path)

    # Raw bytes differ so compare canonical XML
    assert etree.tostring(reloaded, method="c14n") == etree.tostring(original, method="c14n")


def test_save_als_never_overwrites(tmp_path):
    tree = load_als(FIXTURES / "base.als")
    path = tmp_path / "out.als"
    save_als(tree, path)

    with pytest.raises(FileExistsError):
        save_als(tree, path)


def test_dump_als_round_trip():
    original = load_als(FIXTURES / "base.als")

    reloaded = load_als(io.BytesIO(dump_als(original)))

    assert content_hash(reloaded) == content_hash(original)
