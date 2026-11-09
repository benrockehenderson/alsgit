import gzip
from pathlib import Path

import pytest
from lxml import etree

from als_engine.loading import load_als, save_als

FIXTURES = Path(__file__).parent / "fixtures"


def test_load_als_reads_base_fixture():
    tree = load_als(FIXTURES / "base.als")
    root = tree.getroot()

    assert root.tag == "Ableton"
    assert root.get("Creator") == "Ableton Live 12.4.16"
    assert root.find("LiveSet/NextPointeeId").get("Value") == "25863"


def test_load_als_rejects_non_gzip_file():
    with pytest.raises(gzip.BadGzipFile):
        load_als(FIXTURES / "README.md")


def test_load_als_rejects_gzip_that_is_not_xml(tmp_path):
    not_xml = tmp_path / "not_xml.als"
    not_xml.write_bytes(gzip.compress(b"this is not xml"))

    with pytest.raises(etree.XMLSyntaxError):
        load_als(not_xml)


def test_load_als_does_not_expand_entities(tmp_path):
    # Live never writes entities. Expanding them is how XXE and
    # "billion laughs" attacks work... the parser must leave them alone.
    with_entity = tmp_path / "entity.als"
    with_entity.write_bytes(
        gzip.compress(b'<!DOCTYPE x [<!ENTITY s "expanded">]><x>&s;</x>')
    )

    root = load_als(with_entity).getroot()

    assert root.text != "expanded"


def test_load_als_does_not_read_external_files(tmp_path):
    secret = tmp_path / "secret.txt"
    secret.write_text("TOP-SECRET")
    attack = tmp_path / "attack.als"
    attack.write_bytes(
        gzip.compress(
            f'<!DOCTYPE x [<!ENTITY s SYSTEM "file://{secret}">]><x>&s;</x>'.encode()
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
    assert etree.tostring(reloaded, method="c14n") == etree.tostring(
        original, method="c14n"
    )


def test_save_als_never_overwrites(tmp_path):
    tree = load_als(FIXTURES / "base.als")
    path = tmp_path / "out.als"
    save_als(tree, path)

    with pytest.raises(FileExistsError):
        save_als(tree, path)
