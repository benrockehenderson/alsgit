import gzip
import io
import re
from pathlib import Path

from als_engine.hashing import content_hash
from als_engine.loading import load_als, save_als

FIXTURES = Path(__file__).parent / "fixtures"


def load_xml(xml: bytes):
    return load_als(io.BytesIO(gzip.compress(xml)))


def test_content_hash_is_64_lowercase_hex():
    digest = content_hash(load_als(FIXTURES / "base.als"))

    assert re.fullmatch(r"[0-9a-f]{64}", digest)


def test_content_hash_same_file_same_hash():
    first = content_hash(load_als(FIXTURES / "base.als"))
    second = content_hash(load_als(FIXTURES / "base.als"))

    assert first == second


def test_content_hash_differs_when_content_differs():
    base = content_hash(load_als(FIXTURES / "base.als"))
    changed = content_hash(load_als(FIXTURES / "param_a.als"))

    assert base != changed


def test_content_hash_survives_save_round_trip(tmp_path):
    original = load_als(FIXTURES / "base.als")
    copy_path = tmp_path / "copy.als"

    save_als(original, copy_path)

    assert content_hash(load_als(copy_path)) == content_hash(original)


def test_content_hash_ignores_gzip_header():
    xml = b'<Ableton><Tempo Value="120" /></Ableton>'
    first = load_als(io.BytesIO(gzip.compress(xml, mtime=1)))
    second = load_als(io.BytesIO(gzip.compress(xml, mtime=2)))

    assert content_hash(first) == content_hash(second)


def test_content_hash_ignores_xml_formatting():
    live_style = (
        b'<?xml version="1.0" encoding="UTF-8"?>\n'
        b'<Ableton B="2" A="1"><Tempo Value="120" /></Ableton>'
    )
    other_style = (
        b"<?xml version='1.0' encoding='UTF-8'?>\n"
        b'<Ableton A="1" B="2"><Tempo Value="120"/></Ableton>'
    )

    assert content_hash(load_xml(live_style)) == content_hash(load_xml(other_style))


def test_content_hash_includes_noise():
    playhead_0 = b'<Ableton><CurrentTime Value="0" /></Ableton>'
    playhead_8 = b'<Ableton><CurrentTime Value="8" /></Ableton>'

    assert content_hash(load_xml(playhead_0)) != content_hash(load_xml(playhead_8))
