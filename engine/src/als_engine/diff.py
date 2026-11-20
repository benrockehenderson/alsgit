"""Compare two Live Sets: tracks added, deleted or renamed, and settings changed."""

from dataclasses import dataclass
from .tracks import Track, read_tracks
from .parameters import read_parameters, Parameter
from lxml import etree


@dataclass(frozen=True)
class Diff:
    tracks_added: dict[int, Track]
    tracks_deleted: dict[int, Track]
    tracks_renamed: dict[int, tuple[Track, Track]]
    parameters_changed: dict[int, tuple[Parameter, Parameter]]

def diff(base_tree: etree._ElementTree, branch_tree: etree._ElementTree) -> Diff:
    """Find what changed from base to branch, in Live's order.

    Args:
        base_tree: parsed set before the changes
        branch_tree: parsed set after the changes

    Returns:
        Diff keyed by track ID and pointee ID, with (base, branch) pairs for changes

    Raises:
        ValueError: either set is missing a track or parameter Id, name or Value
    """
    base_tracks = read_tracks(base_tree)
    branch_tracks = read_tracks(branch_tree)

    tracks_added = {
        track_id: track
        for track_id, track in branch_tracks.items()
        if track_id not in base_tracks
    }

    tracks_deleted = {
        track_id: track
        for track_id, track in base_tracks.items()
        if track_id not in branch_tracks
    }

    tracks_renamed = {
        track_id: (track, branch_tracks[track_id])
        for track_id, track in base_tracks.items()
        if track_id in branch_tracks and track.name != branch_tracks[track_id].name
    }

    base_params = read_parameters(base_tree)
    branch_params = read_parameters(branch_tree)

    parameters_changed = {
        pointee_id: (param, branch_params[pointee_id])
        for pointee_id, param in base_params.items()
        if pointee_id in branch_params and param.value != branch_params[pointee_id].value
    }

    return Diff(
        tracks_added=tracks_added,
        tracks_deleted=tracks_deleted,
        tracks_renamed=tracks_renamed,
        parameters_changed=parameters_changed,
    )
