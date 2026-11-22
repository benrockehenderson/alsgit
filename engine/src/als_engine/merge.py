"""Three-way merge of two Live Sets that were both edited from the same base."""

import copy
from dataclasses import dataclass

from lxml import etree

from .diff import Diff, diff
from .unmodeled import unmodeled_changes
from .validate import validate


@dataclass(frozen=True)
class Conflict:
    kind: str
    key: int | str
    base: str | None
    ours: str | None
    theirs: str | None


@dataclass(frozen=True)
class MergeResult:
    tree: etree._ElementTree | None
    conflicts: tuple[Conflict, ...]


def merge(
    base_tree: etree._ElementTree,
    ours_tree: etree._ElementTree,
    theirs_tree: etree._ElementTree,
    resolutions: dict[tuple[str, int | str], str] | None = None,
) -> MergeResult:
    """Merge two edited versions of base into a new set.

    Args:
        base_tree: parsed set both branches started from
        ours_tree: parsed set from the branch being merged into
        theirs_tree: parsed set from the branch being merged in
        resolutions: the user's choice per conflict, keyed by (kind, key),
            value "ours" or "theirs"

    Returns:
        MergeResult with every conflict found, and the merged tree, or None if
        any conflict has no resolution

    Raises:
        ValueError: any input set is malformed, or the merged set fails validation
    """
    our_diff = diff(base_tree, ours_tree)
    their_diff = diff(base_tree, theirs_tree)
    resolutions = resolutions or {}

    # check for parameter conflicts
    our_parameters = our_diff.parameters_changed
    their_parameters = their_diff.parameters_changed

    param_conflicts = tuple(
        Conflict(
            kind="parameter",
            key=pointee_id,
            base=before.value,
            ours=after.value,
            theirs=their_parameters[pointee_id][1].value,
        )
        for pointee_id, (before, after) in our_parameters.items()
        if pointee_id in their_parameters
        and their_parameters[pointee_id][1].value != after.value
    )

    # check for renamed tracks
    our_renames = our_diff.tracks_renamed
    their_renames = their_diff.tracks_renamed

    rename_conflicts = tuple(
        Conflict(
            kind="track_rename",
            key=track_id,
            base=before.name,
            ours=after.name,
            theirs=their_renames[track_id][1].name,
        )
        for track_id, (before, after) in our_renames.items()
        if track_id in their_renames and their_renames[track_id][1].name != after.name
    )

    # check for delete vs change cases
    our_deletes = our_diff.tracks_deleted
    their_deletes = their_diff.tracks_deleted

    our_touched_tracks = set()
    for track_id in our_renames:
        our_touched_tracks.add(track_id)

    for pair in our_parameters.values():
        our_touched_tracks.add(pair[1].track_id)

    their_touched_tracks = set()
    for track_id in their_renames:
        their_touched_tracks.add(track_id)

    for pair in their_parameters.values():
        their_touched_tracks.add(pair[1].track_id)

    our_delete_conflicts = tuple(
        Conflict(
            kind="track_delete",
            key=track_id,
            base=track.name,
            ours=None,
            theirs=(
                their_renames[track_id][1].name
                if track_id in their_renames
                # param change (could be multiple param changes so just use name instead of param value)
                else track.name
            ),
        )
        for track_id, track in our_deletes.items()
        if track_id in their_touched_tracks
    )

    their_delete_conflicts = tuple(
        Conflict(
            kind="track_delete",
            key=track_id,
            base=track.name,
            ours=(
                our_renames[track_id][1].name
                if track_id in our_renames
                else track.name
            ),
            theirs=None
        )
        for track_id, track in their_deletes.items()
        if track_id in our_touched_tracks
    )

    delete_conflicts = our_delete_conflicts + their_delete_conflicts
    unmodeled = tuple(
        Conflict(kind="unmodeled", key=key, base=base, ours=ours, theirs=theirs)
        for key, base, ours, theirs in unmodeled_changes(
            base_tree, ours_tree, theirs_tree, their_diff
        )
    )
    all_conflicts = param_conflicts + rename_conflicts + delete_conflicts + unmodeled
    unresolved_conflicts = []

    for conflict in all_conflicts:
        if (conflict.kind, conflict.key) not in resolutions:
            unresolved_conflicts.append(conflict)

    for (kind, key), side in resolutions.items():
        if side not in ("ours", "theirs"):
            raise ValueError(f"resolution for ({kind}, {key}) must be 'ours' or 'theirs', got {side!r}")
        if kind == "unmodeled" and side != "ours":
            raise ValueError(f"unmodeled conflict ({key}) can only be resolved 'ours' for now")

    tree = (
        _build_tree(base_tree, ours_tree, theirs_tree, their_diff, resolutions)
        if not unresolved_conflicts
        else None
    )
    if tree is not None:
        validate(tree)
    return MergeResult(tree, all_conflicts)


def _build_tree(
    base_tree: etree._ElementTree,
    ours_tree: etree._ElementTree,
    theirs_tree: etree._ElementTree,
    their_diff: Diff,
    resolutions: dict[tuple[str, int | str], str],
) -> etree._ElementTree:
    new_tree = copy.deepcopy(ours_tree)
    # Tracks ours deleted and theirs changed (a resolved delete conflict theirs didn't cause).
    ours_deleted = {
        key
        for (kind, key) in resolutions
        if kind == "track_delete" and key not in their_diff.tracks_deleted
    }

    # parameter changes
    param_changes = {
        pid: after
        for pid, (before, after) in their_diff.parameters_changed.items()
        if resolutions.get(("parameter", pid)) != "ours"
        and after.track_id not in ours_deleted
    }

    # walk tree once
    param_elements: dict[int, etree._Element] = {}
    root = new_tree.getroot()

    for element in root.iter("Manual"):
        parent_element = element.getparent()
        if parent_element is None:
            raise ValueError(f"invalid set file: missing parent element for {element.tag}")
        tag = str(parent_element.tag)
        automation_target = parent_element.find("AutomationTarget")
        if automation_target is None:
            continue
        pointee_id = automation_target.get("Id")
        if not pointee_id:
            raise ValueError(f"invalid set file: missing Pointee Id attribute for {tag}")
        pointee_id = int(pointee_id)

        if pointee_id in param_changes:
            param_elements[pointee_id] = parent_element

    # Safety net: every change theirs made must have a parameter to land on in ours.
    # If one is missing (e.g. ours removed the device), applying would silently drop it.
    missing = [pid for pid in param_changes if pid not in param_elements]
    if missing:
        raise ValueError(f"theirs changed parameters that ours no longer has: {missing}")

    for pid, param in param_elements.items():
        new_value = param_changes[pid].value
        manual_element = param.find("Manual")
        if manual_element is None:
            raise ValueError(f"invalid set file: missing Manual for pointee id {pid}")
        manual_element.set("Value", new_value)

    # delete tracks from theirs
    track_elements: dict[int, etree._Element] = {}
    tracks_element = root.find("LiveSet/Tracks")
    if tracks_element is None:
        raise ValueError("invalid set file: missing LiveSet or Tracks")
    theirs_tracks_element = theirs_tree.getroot().find("LiveSet/Tracks")  # used by add and rename
    if theirs_tracks_element is None:
        raise ValueError("invalid set file: missing LiveSet or Tracks in theirs")

    for track in tracks_element:
        track_id = track.get("Id")
        if not track_id:
            raise ValueError(f"invalid set file: missing track id for {track.tag}")
        track_id = int(track_id)
        track_elements[track_id] = track

    for delete_id in their_diff.tracks_deleted:
        if resolutions.get(("track_delete", delete_id)) == "ours":
            continue
        if delete_id not in track_elements:
            continue
        delete_track = track_elements[delete_id]
        tracks_element.remove(delete_track)

    # add tracks from theirs: its new tracks, plus tracks ours deleted that the user chose
    # to keep as theirs has them (copied whole, already carrying theirs' changes)
    tracks_to_add = set(their_diff.tracks_added) | {
        track_id
        for track_id in ours_deleted
        if resolutions.get(("track_delete", track_id)) == "theirs"
    }

    if tracks_to_add:
        first_return_track = tracks_element.find("ReturnTrack")
        next_list_id = _get_next_list_id(tracks_element)
        (next_pid, next_pid_element) = _get_next_pointee_id(root)

        for track in theirs_tracks_element:
            track_id = track.get("Id")
            if not track_id:
                raise ValueError(f"invalid set file: missing track id for {track.tag}")
            track_id = int(track_id)
            if track_id in tracks_to_add:
                copied_track = copy.deepcopy(track)
                next_pid = _renumber_track(copied_track, next_list_id, next_pid)
                next_list_id += 1
                if first_return_track is not None:
                    first_return_track.addprevious(copied_track)
                else:
                    tracks_element.append(copied_track)

        next_pid_element.set("Value", str(next_pid))

    # Rename changes
    for track_id in their_diff.tracks_renamed:
        if track_id in ours_deleted:
            continue
        if resolutions.get(("track_rename", track_id)) == "ours":
            continue
        if track_id not in track_elements:
            # A rename on a track ours deleted should have been a delete conflict.
            raise ValueError(f"theirs renamed track {track_id}, which is not in ours")
        theirs_track = theirs_tracks_element.find(f"*[@Id='{track_id}']")
        if theirs_track is None:
            raise ValueError(f"theirs renamed track {track_id}, but theirs has no such track")
        for child in ("Name/EffectiveName", "Name/UserName"):
            merged_name = track_elements[track_id].find(child)
            theirs_name = theirs_track.find(child)
            if merged_name is None or theirs_name is None:
                raise ValueError(f"invalid set file: missing {child} for track {track_id}")
            theirs_value = theirs_name.get("Value")
            if theirs_value is None:
                raise ValueError(f"invalid set file: {child} has no Value for track {track_id}")
            merged_name.set("Value", theirs_value)

    return new_tree


def _renumber_track(track: etree._Element, next_list_id: int, next_pid: int) -> int:
    track.set("Id", str(next_list_id))
    old_to_new_id: dict[int, int] = {}
    for element in track.iter():
        if not isinstance(element.tag, str):  # skip comments
            continue
        if "Target" in element.tag or element.tag == "Pointee":
            old_id = element.get("Id")
            if old_id is not None:
                old_to_new_id[int(old_id)] = next_pid
                element.set("Id", str(next_pid))
                next_pid += 1
    for element in track.iter("PointeeId"):
        pid_value = element.get("Value")
        if pid_value is None:
            raise ValueError(f"invalid set file: PointeeId without Value in track {next_list_id}")
        pid_value = int(pid_value)
        if pid_value in old_to_new_id:
            element.set("Value", str(old_to_new_id[pid_value]))
    return next_pid


def _get_next_list_id(tracks: etree._Element) -> int:
    largest_so_far = 0
    for track in tracks:
        track_id = track.get("Id")
        if not track_id:
            raise ValueError(f"invalid set file: missing track id for {track.tag}")
        track_id = int(track_id)
        if track_id > largest_so_far:
            largest_so_far = track_id
    return largest_so_far + 1


def _get_next_pointee_id(root: etree._Element) -> tuple[int, etree._Element]:
    next_pid_element = root.find("LiveSet/NextPointeeId")
    if next_pid_element is None:
        raise ValueError("invalid set file: missing LiveSet/NextPointeeId")
    next_pid_value = next_pid_element.get("Value")
    if next_pid_value is None:
        raise ValueError("invalid set file: NextPointeeId has no Value")
    return int(next_pid_value), next_pid_element
