"""Three-way merge of two Live Sets that were both edited from the same base."""

from dataclasses import dataclass
from lxml import etree
from .diff import diff, Diff
import copy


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
    all_conflicts = param_conflicts + rename_conflicts + delete_conflicts

    tree = (
        build_tree(base_tree, ours_tree, theirs_tree, their_diff)
        if len(all_conflicts) == 0
        else None
    )


    return MergeResult(tree, all_conflicts)


def build_tree(
    base_tree: etree._ElementTree,
    ours_tree: etree._ElementTree,
    theirs_tree: etree._ElementTree,
    their_diff: Diff,
    resolutions: dict[tuple[str, int | str], str] | None = None,
) -> etree._ElementTree:
    new_tree = copy.deepcopy(ours_tree)

    # parameter changes
    param_changes = {
        pid: param[1]
        for pid, param in their_diff.parameters_changed.items()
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
            raise ValueError(f"invalid tree")
        manual_element.set("Value", new_value)

    return new_tree

        




