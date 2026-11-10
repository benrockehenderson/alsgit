import gzip
from pathlib import Path

from als_engine.loading import load_als
from als_engine.parameters import Parameter, read_parameters
from als_engine.tracks import read_tracks

FIXTURES = Path(__file__).parent / "fixtures"


def _params(name: str) -> dict[int, Parameter]:
    return read_parameters(load_als(FIXTURES / f"{name}.als"))


def _changed(base: dict[int, Parameter], branch: dict[int, Parameter]):
    """Pointee IDs present in both whose parameter differs."""
    return {pid for pid in base.keys() & branch.keys() if base[pid] != branch[pid]}


def test_read_parameters_base():
    params = _params("base")

    assert len(params) == 2199
    assert params[8] == Parameter(pointee_id=8, tag="Tempo", value="120", track_id=None)


def test_param_a_changes_only_drums_volume():
    base, branch = _params("base"), _params("param_a")
    tracks = read_tracks(load_als(FIXTURES / "base.als"))

    changed = _changed(base, branch)

    assert len(changed) == 1
    (pid,) = changed
    track_id = base[pid].track_id
    assert track_id is not None
    assert tracks[track_id].name == "Drums"
    assert base[pid].tag == "Volume"
    assert (base[pid].value, branch[pid].value) == ("1", "0.251188606")
    assert base.keys() == branch.keys()


def test_param_b_changes_only_vox_reverb_decay():
    base, branch = _params("base"), _params("param_b")

    changed = _changed(base, branch)

    assert len(changed) == 1
    (pid,) = changed
    assert base[pid].track_id == 8  # Vox
    assert base[pid].tag == "DecayTime"
    assert (base[pid].value, branch[pid].value) == ("1200.00012", "6528.69434")


def test_conflict_pair_changes_same_parameter_differently():
    base = _params("base")
    a, b = _params("conflict_a"), _params("conflict_b")

    changed_a = _changed(base, a)
    changed_b = _changed(base, b)

    # Same parameter (Bass volume) changed on both sides to different values.
    assert changed_a == changed_b
    (pid,) = changed_a
    assert base[pid].track_id == 13  # Bass
    assert a[pid].value != b[pid].value


def test_manual_without_automation_target_is_skipped(tmp_path):
    path = tmp_path / "set.als"
    path.write_bytes(
        gzip.compress(
            b"<Ableton><LiveSet>"
            b'<NotAParam><Manual Value="1" /></NotAParam>'
            b'<Volume><Manual Value="0.5" /><AutomationTarget Id="100" /></Volume>'
            b"</LiveSet></Ableton>"
        )
    )

    params = read_parameters(load_als(path))

    assert set(params) == {100}
    assert params[100].track_id is None
