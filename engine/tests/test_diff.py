from pathlib import Path

from als_engine.diff import diff
from als_engine.loading import load_als

FIXTURES = Path(__file__).parent / "fixtures"


def _diff(base: str, branch: str):
    return diff(load_als(FIXTURES / f"{base}.als"), load_als(FIXTURES / f"{branch}.als"))


def test_same_set_has_no_changes():
    d = _diff("base", "base")

    assert d.tracks_added == {}
    assert d.tracks_deleted == {}
    assert d.tracks_renamed == {}
    assert d.parameters_changed == {}


def test_param_a_drums_volume():
    d = _diff("base", "param_a")

    assert list(d.parameters_changed) == [15838]
    before, after = d.parameters_changed[15838]
    assert before.tag == "Volume"
    assert before.track_id == 12  # Drums
    assert (before.value, after.value) == ("1", "0.251188606")
    assert d.tracks_added == {} and d.tracks_deleted == {} and d.tracks_renamed == {}


def test_param_b_vox_reverb_decay():
    d = _diff("base", "param_b")

    assert list(d.parameters_changed) == [22225]
    before, after = d.parameters_changed[22225]
    assert before.tag == "DecayTime"
    assert before.track_id == 8  # Vox
    assert (before.value, after.value) == ("1200.00012", "6528.69434")


def test_conflict_pair_touch_same_parameter():
    a = _diff("base", "conflict_a")
    b = _diff("base", "conflict_b")

    # The Day 4 conflict check: same key in both diffs, different new value.
    shared = a.parameters_changed.keys() & b.parameters_changed.keys()
    assert shared == {15987}
    assert a.parameters_changed[15987][1].value != b.parameters_changed[15987][1].value


def test_add_track_a_adds_keys():
    d = _diff("base", "add_track_a")

    assert list(d.tracks_added) == [14]
    assert d.tracks_added[14].name == "Keys"
    assert d.tracks_deleted == {}
    # The new track's parameters are new pointee IDs, not changes.
    assert d.parameters_changed == {}


def test_going_back_to_base_deletes_keys():
    d = _diff("add_track_a", "base")

    assert list(d.tracks_deleted) == [14]
    assert d.tracks_deleted[14].name == "Keys"
    assert d.tracks_added == {}


def test_renamed_track(fake_set):
    base = fake_set("base.als", [(12, "Drums"), (8, "Vox")])
    branch = fake_set("branch.als", [(12, "Drums"), (8, "Lead Vox")])

    d = diff(base, branch)

    assert list(d.tracks_renamed) == [8]
    before, after = d.tracks_renamed[8]
    assert (before.name, after.name) == ("Vox", "Lead Vox")


def test_added_tracks_keep_live_order(fake_set):
    base = fake_set("base.als", [(12, "Drums")])
    branch = fake_set("branch.als", [(12, "Drums"), (20, "Keys"), (15, "Pad")])

    d = diff(base, branch)

    assert list(d.tracks_added) == [20, 15]
