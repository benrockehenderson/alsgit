"""Read the tracks of a Live Set into simple, immutable Track objects."""

from dataclasses import dataclass

from lxml import etree


@dataclass(frozen=True)
class Track:
    id: int
    name: str
    kind: str


SUPPORTED_TRACKS = {"MidiTrack", "ReturnTrack", "AudioTrack", "GroupTrack"}


def read_tracks(tree: etree._ElementTree) -> dict[int, Track]:
    """Read every track in LiveSet/Tracks, keyed by track ID. Will handle MainTrack Later (it has no id)

    Args:
        tree: parsed set

    Returns:
        dict mapping track ID to Track

    Raises:
        ValueError: for bad input
    """
    tracks = {}
    root = tree.getroot()
    tracks_element = root.find("LiveSet/Tracks")
    if tracks_element is None:
        raise ValueError("invalid set file: missing LiveSet or Tracks")

    for track in tracks_element:
        track_id = track.get("Id")
        if not track_id:
            raise ValueError(f"invalid set file: missing track id for {track.tag}")
        track_id = int(track_id)
        effective_name_element = track.find("Name/EffectiveName")
        if effective_name_element is None:
            raise ValueError(
                f"invalid set file: missing EffectiveName for {track.tag} id: {track_id}"
            )
        name = effective_name_element.get("Value")
        # .get() returns "" for tracks with no name which is valid
        if name is None:
            raise ValueError(f"invalid set file: missing name for {track.tag} id: {track_id}")

        kind = str(track.tag)
        tracks[track_id] = Track(id=track_id, name=name, kind=kind)

    return tracks
