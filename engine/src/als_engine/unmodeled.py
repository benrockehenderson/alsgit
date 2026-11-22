"""Catch-all: find theirs' changes outside tracks and parameters, so merge never drops them (D5, D18)."""

from lxml import etree

from .diff import Diff

# Non-Music Changes
NOISE_TAGS = {
    "IsContentSelectedInDocument",
    "TrackUnfolded",
    "SelectedDevice",
    "SelectedEnvelope",
    "CurrentTime",
    "AnchorTime",
    "OtherTime",
    "HighlightedTrackIndex",
    "LastSelectedTimeableIndex",
    "LastSelectedClipEnvelopeIndex",
    "ScrollerPos",
    "ClientSize",
    "MixerInArrangement",
    "NextColorIndex",
    "NamedRemoteableKeyMidi",
    "NextPointeeId",
}

# Where an element is in the xml
Key = tuple[str, str]  # (track ID, path inside the track), or ("set", full path).

# One unmodeled change: (readable key, base content, ours content, theirs content).
Change = tuple[
    str, str | None, str | None, str | None
]  # A content is None where the element doesn't exist on that side.


def unmodeled_changes(
    base_tree: etree._ElementTree,
    ours_tree: etree._ElementTree,
    theirs_tree: etree._ElementTree,
    their_diff: Diff,
) -> list[Change]:
    """Find theirs' changes that merge doesn't model and ours doesn't already have.

    Raises:
        ValueError: a set has no LiveSet/Tracks
    """
    base = _fingerprint(base_tree)
    ours = _fingerprint(ours_tree)
    theirs = _fingerprint(theirs_tree)

    # Tracks theirs added or deleted are merged as a whole by _build_tree, so skip them here.
    handled_tracks = set()
    for track_id in their_diff.tracks_added:
        handled_tracks.add(str(track_id))
    for track_id in their_diff.tracks_deleted:
        handled_tracks.add(str(track_id))

    # Every address to check: everything in theirs, plus what only base has (theirs removed it).
    removed_in_theirs = [key for key in base if key not in theirs]
    keys_to_check = list(theirs) + removed_in_theirs

    changes = []
    for key in keys_to_check:
        track, path = key

        if track in handled_tracks:
            continue

        base_value = base.get(key)  # None means "not in base"
        ours_value = ours.get(key)
        theirs_value = theirs.get(key)

        if theirs_value == base_value:
            continue  # theirs didn't change it
        if theirs_value == ours_value:
            continue  # ours made the same change, and merge starts from ours

        added_or_removed = base_value is None or theirs_value is None
        if added_or_removed and _inside_added_or_removed_chunk(key, base, theirs):
            continue  # only the top element of an added/removed chunk is reported

        changes.append((_readable(track, path), base_value, ours_value, theirs_value))

    return changes


def _inside_added_or_removed_chunk(key: Key, base: dict[Key, str], theirs: dict[Key, str]) -> bool:
    """True if this element's parent was also added or removed, i.e. it's not the top of the chunk.

    Removing a Reverb removes hundreds of elements. Only the Reverb itself has a parent that
    exists on both sides, so only it is reported.
    """
    track, path = key
    parent_path = path.rsplit("/", 1)[0]  # "/A/B/Reverb" -> "/A/B"
    parent = (track, parent_path)
    return parent not in base or parent not in theirs


def _readable(track: str, path: str) -> str:
    """A key a person can read: "track 8: /TrackDelay/Value" or "set: /Ableton/LiveSet/..."."""
    if track == "set":
        return f"set: {path}"
    return f"track {track}: {path}"


def _fingerprint(tree: etree._ElementTree) -> dict[Key, str]:
    """Map every element we don't model to a string of its content (attributes and text)."""
    root = tree.getroot()
    tracks_element = root.find("LiveSet/Tracks")
    if tracks_element is None:
        raise ValueError("invalid set file: missing LiveSet or Tracks")
    tracks_path = tree.getpath(tracks_element)

    fingerprint: dict[Key, str] = {}

    # Inside tracks: key by track ID, so an added or deleted track doesn't shift the others.
    for track in tracks_element:
        track_path = tree.getpath(track)
        for element in track.iter():
            content = _content(element)
            if content is not None:
                path = tree.getpath(element)[len(track_path) :]
                if path in ("/Name/EffectiveName", "/Name/UserName"):
                    continue  # track names are merged by _build_tree
                fingerprint[(track.get("Id", ""), path)] = content

    # Outside tracks (Main track, transport, scenes, ...): key by full path.
    for element in root.iter():
        path = tree.getpath(element) if isinstance(element.tag, str) else ""
        if path == tracks_path or path.startswith(tracks_path + "/"):
            continue
        content = _content(element)
        if content is not None:
            fingerprint[("set", path)] = content

    return fingerprint


def _content(element: etree._Element) -> str | None:
    """The parts of an element that count as a change, or None to skip it entirely."""
    if not isinstance(element.tag, str):  # comments
        return None
    if element.tag in NOISE_TAGS:
        return None
    attributes = dict(element.attrib)
    if element.tag == "FileRef":
        attributes.pop("Id", None)  # renumbered on reopen (noise)
    parent = element.getparent()
    if (
        element.tag == "Manual"
        and parent is not None
        and parent.find("AutomationTarget") is not None
    ):
        attributes.pop("Value", None)  # parameter values are merged by _build_tree
    text = (element.text or "").strip()  # <Buffer>text.element</Buffer> (often empty)
    return " ".join(f'{name}="{value}"' for name, value in sorted(attributes.items())) + (
        f" text={text}" if text else ""
    )
