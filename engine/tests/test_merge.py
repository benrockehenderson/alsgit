from pathlib import Path

import pytest
from lxml import etree

from als_engine.loading import load_als
from als_engine.merge import merge
from als_engine.parameters import read_parameters

FIXTURES = Path(__file__).parent / "fixtures"


def _merge(base: str, ours: str, theirs: str, resolutions=None):
    return merge(
        load_als(FIXTURES / f"{base}.als"),
        load_als(FIXTURES / f"{ours}.als"),
        load_als(FIXTURES / f"{theirs}.als"),
        resolutions,
    )


def test_conflict_pair_has_no_tree_and_one_conflict():
    result = _merge("base", "conflict_a", "conflict_b")

    assert result.tree is None
    assert len(result.conflicts) == 1
    (conflict,) = result.conflicts
    assert conflict.kind == "parameter"
    assert conflict.key == 15987  # Bass volume
    assert (conflict.base, conflict.ours, conflict.theirs) == ("1", "0.5011872053", "0.251188606")


def test_different_renames_conflict(fake_set):
    base = fake_set("base.als", [(12, "Drums"), (8, "Vox")])
    ours = fake_set("ours.als", [(12, "Drums"), (8, "Lead Vox")])
    theirs = fake_set("theirs.als", [(12, "Drums"), (8, "Main Vox")])

    result = merge(base, ours, theirs)

    assert result.tree is None
    (conflict,) = result.conflicts
    assert conflict.kind == "track_rename"
    assert conflict.key == 8
    assert (conflict.base, conflict.ours, conflict.theirs) == ("Vox", "Lead Vox", "Main Vox")


def test_same_rename_is_not_a_conflict(fake_set):
    base = fake_set("base.als", [(12, "Drums"), (8, "Vox")])
    ours = fake_set("ours.als", [(12, "Drums"), (8, "Lead Vox")])
    theirs = fake_set("theirs.als", [(12, "Drums"), (8, "Lead Vox")])

    result = merge(base, ours, theirs)

    assert result.conflicts == ()


def test_ours_deletes_theirs_renames_is_one_conflict(fake_set):
    base = fake_set("base.als", [(12, "Drums"), (8, "Vox")])
    ours = fake_set("ours.als", [(12, "Drums")])
    theirs = fake_set("theirs.als", [(12, "Drums"), (8, "Lead Vox")])

    result = merge(base, ours, theirs)

    assert result.tree is None
    (conflict,) = result.conflicts
    assert conflict.kind == "track_delete"
    assert conflict.key == 8
    assert (conflict.base, conflict.ours, conflict.theirs) == ("Vox", None, "Lead Vox")


def test_theirs_deletes_ours_renames_is_one_conflict(fake_set):
    base = fake_set("base.als", [(12, "Drums"), (8, "Vox")])
    ours = fake_set("ours.als", [(12, "Drums"), (8, "Lead Vox")])
    theirs = fake_set("theirs.als", [(12, "Drums")])

    result = merge(base, ours, theirs)

    (conflict,) = result.conflicts
    assert conflict.kind == "track_delete"
    assert conflict.key == 8
    assert (conflict.base, conflict.ours, conflict.theirs) == ("Vox", "Lead Vox", None)


def test_both_delete_is_not_a_conflict(fake_set):
    base = fake_set("base.als", [(12, "Drums"), (8, "Vox")])
    ours = fake_set("ours.als", [(12, "Drums")])
    theirs = fake_set("theirs.als", [(12, "Drums")])

    result = merge(base, ours, theirs)

    assert result.conflicts == ()


def test_param_pair_merges_both_changes():
    result = _merge("base", "param_a", "param_b")

    assert result.conflicts == ()
    assert result.tree is not None
    merged = read_parameters(result.tree)
    assert merged[15838].value == "0.251188606"  # Drums volume, from ours
    assert merged[22225].value == "6528.69434"  # Vox Reverb DecayTime, from theirs


def test_merge_does_not_change_its_inputs():
    trees = [load_als(FIXTURES / f"{name}.als") for name in ("base", "param_a", "param_b")]
    before = [etree.tostring(tree) for tree in trees]

    merge(*trees)

    assert [etree.tostring(tree) for tree in trees] == before


def test_add_track_pair_keeps_both_tracks_with_unique_ids():
    # Step 4 target. Both new tracks arrive with list Id 14 and the same pointee IDs,
    # so theirs' track must be renumbered (fixtures README).
    result = _merge("base", "add_track_a", "add_track_b")

    assert result.conflicts == ()
    assert result.tree is not None
    root = result.tree.getroot()

    track_elements = list(root.find("LiveSet/Tracks"))
    track_ids = [element.get("Id") for element in track_elements]
    names = [element.find("Name/EffectiveName").get("Value") for element in track_elements]
    assert "Keys" in names and "Pad" in names
    assert len(track_ids) == len(set(track_ids))

    pointee_ids = [
        int(element.get("Id"))
        for element in root.iter()
        if isinstance(element.tag, str)
        and ("Target" in element.tag or element.tag == "Pointee")
        and element.get("Id") is not None
    ]
    assert len(pointee_ids) == len(set(pointee_ids))
    assert int(root.find("LiveSet/NextPointeeId").get("Value")) > max(pointee_ids)


def test_rename_only_in_theirs_is_applied():
    result = _merge("base", "base", "rename_a")

    assert result.conflicts == ()
    assert result.tree is not None
    track = result.tree.getroot().find("LiveSet/Tracks/AudioTrack[@Id='8']")
    # Live writes the new name to both children (ALS_FORMAT.md).
    assert track.find("Name/EffectiveName").get("Value") == "Lead Vox"
    assert track.find("Name/UserName").get("Value") == "Lead Vox"


def test_rename_pair_is_one_conflict():
    result = _merge("base", "rename_a", "rename_b")

    assert result.tree is None
    (conflict,) = result.conflicts
    assert conflict.kind == "track_rename"
    assert conflict.key == 8
    assert (conflict.base, conflict.ours, conflict.theirs) == ("Vox", "Lead Vox", "Main Vox")


def test_delete_only_in_theirs_is_applied(fake_set):
    base = fake_set("base.als", [(12, "Drums"), (8, "Vox")])
    theirs = fake_set("theirs.als", [(12, "Drums")])

    result = merge(base, base, theirs)

    assert result.conflicts == ()
    assert result.tree is not None
    ids = [track.get("Id") for track in result.tree.getroot().find("LiveSet/Tracks")]
    assert ids == ["12"]


def _base_with_change(change):
    """Load base.als and apply `change(root)` to it, standing in for a branch made in Live."""
    tree = load_als(FIXTURES / "base.als")
    change(tree.getroot())
    return tree


def test_unmodeled_change_in_theirs_is_a_conflict():
    def change_vox_track_delay(root):
        root.find("LiveSet/Tracks/AudioTrack[@Id='8']/TrackDelay/Value").set("Value", "25")

    base = load_als(FIXTURES / "base.als")
    theirs = _base_with_change(change_vox_track_delay)

    result = merge(base, base, theirs)

    assert result.tree is None
    (conflict,) = result.conflicts
    assert conflict.kind == "unmodeled"
    assert conflict.key == "track 8: /TrackDelay/Value"
    assert (conflict.base, conflict.ours, conflict.theirs) == (
        'Value="0"',
        'Value="0"',
        'Value="25"',
    )


def test_device_removed_in_theirs_is_one_conflict():
    def remove_vox_reverb(root):
        reverb = root.find("LiveSet/Tracks/AudioTrack[@Id='8']").find(".//Reverb")
        reverb.getparent().remove(reverb)

    base = load_als(FIXTURES / "base.als")
    theirs = _base_with_change(remove_vox_reverb)

    result = merge(base, base, theirs)

    # One conflict for the whole device, not one per element inside it.
    (conflict,) = result.conflicts
    assert conflict.kind == "unmodeled"
    assert conflict.key.endswith("/Reverb")
    assert conflict.theirs is None


# --- Resolutions ---


def test_conflict_resolved_theirs_uses_theirs_value():
    result = _merge("base", "conflict_a", "conflict_b", {("parameter", 15987): "theirs"})

    assert result.tree is not None
    assert read_parameters(result.tree)[15987].value == "0.251188606"
    assert len(result.conflicts) == 1  # still reported, so the UI can show what was decided


def test_conflict_resolved_ours_keeps_ours_value():
    result = _merge("base", "conflict_a", "conflict_b", {("parameter", 15987): "ours"})

    assert result.tree is not None
    assert read_parameters(result.tree)[15987].value == "0.5011872053"


def test_rename_pair_resolved_theirs():
    result = _merge("base", "rename_a", "rename_b", {("track_rename", 8): "theirs"})

    assert result.tree is not None
    track = result.tree.getroot().find("LiveSet/Tracks/AudioTrack[@Id='8']")
    assert track.find("Name/EffectiveName").get("Value") == "Main Vox"


def test_bad_resolution_is_an_error():
    with pytest.raises(ValueError):
        _merge("base", "conflict_a", "conflict_b", {("parameter", 15987): "their"})


def _track_names(tree):
    return [
        track.find("Name/EffectiveName").get("Value")
        for track in tree.getroot().find("LiveSet/Tracks")
    ]


@pytest.mark.parametrize(
    "ours_deletes, side, expected",
    [
        (False, "ours", ["Drums", "Lead Vox"]),  # theirs deleted, keep ours' renamed track
        (False, "theirs", ["Drums"]),  # theirs deleted, delete it
        (True, "ours", ["Drums"]),  # ours deleted, stay deleted (no error)
        (True, "theirs", ["Drums", "Lead Vox"]),  # ours deleted, bring theirs' track back
    ],
)
def test_delete_conflict_resolutions(fake_set, ours_deletes, side, expected):
    base = fake_set("base.als", [(12, "Drums"), (8, "Vox")])
    deleted = fake_set("deleted.als", [(12, "Drums")])
    renamed = fake_set("renamed.als", [(12, "Drums"), (8, "Lead Vox")])
    ours, theirs = (deleted, renamed) if ours_deletes else (renamed, deleted)

    result = merge(base, ours, theirs, {("track_delete", 8): side})

    assert result.tree is not None
    assert _track_names(result.tree) == expected


def test_unmodeled_conflict_resolved_ours_keeps_ours():
    def change_vox_track_delay(root):
        root.find("LiveSet/Tracks/AudioTrack[@Id='8']/TrackDelay/Value").set("Value", "25")

    base = load_als(FIXTURES / "base.als")
    theirs = _base_with_change(change_vox_track_delay)
    key = "track 8: /TrackDelay/Value"

    result = merge(base, base, theirs, {("unmodeled", key): "ours"})

    assert result.tree is not None
    delay = result.tree.getroot().find("LiveSet/Tracks/AudioTrack[@Id='8']/TrackDelay/Value")
    assert delay.get("Value") == "0"

    with pytest.raises(ValueError):
        merge(base, base, theirs, {("unmodeled", key): "theirs"})
