"""Shared test helpers. pytest loads this file automatically."""

import gzip

import pytest

from als_engine.loading import load_als


@pytest.fixture
def fake_set(tmp_path):
    """Return a function that writes a tiny .als with MIDI tracks given as (id, name), and loads it."""

    def make(filename: str, tracks: list[tuple[int, str]]):
        track_xml = "".join(
            f'<MidiTrack Id="{track_id}"><Name>'
            f'<EffectiveName Value="{name}" /><UserName Value="{name}" />'
            f"</Name></MidiTrack>"
            for track_id, name in tracks
        )
        path = tmp_path / filename
        path.write_bytes(
            gzip.compress(
                f'<Ableton><LiveSet><NextPointeeId Value="1" /><Tracks>{track_xml}</Tracks>'
                f"</LiveSet></Ableton>".encode()
            )
        )
        return load_als(path)

    return make
