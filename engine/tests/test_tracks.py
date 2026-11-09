import gzip
from pathlib import Path

import pytest

from als_engine.loading import load_als
from als_engine.tracks import Track, read_tracks

FIXTURES = Path(__file__).parent / "fixtures"


def _load_xml(tmp_path, xml: bytes):
    """Write xml as a throwaway .als file and load it."""
    path = tmp_path / "set.als"
    path.write_bytes(gzip.compress(xml))
    return load_als(path)


def test_read_tracks_base():
    tracks = read_tracks(load_als(FIXTURES / "base.als"))

    assert set(tracks) == {12, 13, 8, 2, 3}
    assert tracks[8] == Track(id=8, name="Vox", kind="AudioTrack")
    assert tracks[2].kind == "ReturnTrack"


def test_read_tracks_keeps_live_order():
    tracks = read_tracks(load_als(FIXTURES / "base.als"))

    assert [t.name for t in tracks.values()] == [
        "Drums",
        "Bass",
        "Vox",
        "A-Reverb",
        "B-Delay",
    ]


def test_read_tracks_finds_added_track():
    base = read_tracks(load_als(FIXTURES / "base.als"))
    branch = read_tracks(load_als(FIXTURES / "add_track_a.als"))

    added = branch.keys() - base.keys()
    deleted = base.keys() - branch.keys()

    assert added == {14}
    assert deleted == set()
    assert branch[14].name == "Keys"


def test_read_tracks_rejects_set_without_tracks(tmp_path):
    tree = _load_xml(tmp_path, b"<Ableton><LiveSet /></Ableton>")

    with pytest.raises(ValueError, match="Tracks"):
        read_tracks(tree)


def test_read_tracks_error_names_the_track_id(tmp_path):
    tree = _load_xml(
        tmp_path,
        b'<Ableton><LiveSet><Tracks><MidiTrack Id="12" /></Tracks></LiveSet></Ableton>',
    )

    with pytest.raises(ValueError, match="12"):
        read_tracks(tree)
