import io
from pathlib import Path

import pytest
from sqlalchemy import create_engine, func, select, text

from als_engine.diff import diff
from als_engine.loading import dump_als, load_als
from als_engine.parameters import read_parameters
from alsgit_api import merges
from alsgit_api.db import get_session
from alsgit_api.merges import _find_merge_base
from alsgit_api.models import Branch, Commit, CommitFile, CommitParent, Merge, Project, User

FIXTURES = Path(__file__).parents[2] / "engine" / "tests" / "fixtures"
BASE = (FIXTURES / "base.als").read_bytes()
PARAM_A = (FIXTURES / "param_a.als").read_bytes()
PARAM_B = (FIXTURES / "param_b.als").read_bytes()
CONFLICT_A = (FIXTURES / "conflict_a.als").read_bytes()
CONFLICT_B = (FIXTURES / "conflict_b.als").read_bytes()
BASS_VOLUME = 15987


def _base_with_track_delay(value):
    tree = load_als(io.BytesIO(BASE))
    tree.find(".//TrackDelay/Value").set("Value", value)
    return dump_als(tree)


TRACK_DELAY_B = _base_with_track_delay("25")


def log_in(client, email):
    client.post("/auth/register", json={"email": email, "password": "secret123"})
    client.post("/auth/login", json={"email": email, "password": "secret123"})


def create_project(client, name="Summer track"):
    return client.post("/projects", json={"name": name}).get_json()["id"]


def upload(client, project_id, data, *, branch="main", parent_id=None):
    form = {"file": (io.BytesIO(data), "song.als"), "message": "v"}
    if parent_id is not None:
        form["parent_id"] = str(parent_id)
    response = client.post(f"/projects/{project_id}/branches/{branch}/commits", data=form)
    assert response.status_code == 201, response.get_json()
    return response.get_json()["id"]


def start(client, project_id, target="main", source="feature"):
    return client.post(f"/projects/{project_id}/merges", json={"target": target, "source": source})


def resolve(client, project_id, merge_id, resolutions):
    return client.put(
        f"/projects/{project_id}/merges/{merge_id}/resolutions", json={"resolutions": resolutions}
    )


def answer(side, key=BASS_VOLUME, kind="parameter"):
    return {"kind": kind, "key": key, "side": side}


def head_of(app, project_id, name):
    with app.app_context():
        stmt = select(Branch.head_commit_id).where(
            Branch.project_id == project_id, Branch.name == name
        )
        return get_session().scalar(stmt)


def count(app, model):
    with app.app_context():
        return get_session().scalar(select(func.count()).select_from(model))


def parents_of(app, commit_id):
    with app.app_context():
        stmt = (
            select(CommitParent.parent_id)
            .where(CommitParent.commit_id == commit_id)
            .order_by(CommitParent.position)
        )
        return list(get_session().scalars(stmt))


def download(client, project_id, commit_id):
    response = client.get(f"/projects/{project_id}/commits/{commit_id}/file")
    assert response.status_code == 200
    return load_als(io.BytesIO(response.data))


def move_branch_now(app, name, head_id):
    engine = create_engine(app.config["DATABASE_URL"])
    with engine.begin() as connection:
        connection.execute(
            text("UPDATE branches SET head_commit_id = :head WHERE name = :name"),
            {"head": head_id, "name": name},
        )
    engine.dispose()


@pytest.fixture
def project(client):
    log_in(client, "ben@example.com")
    return create_project(client)


@pytest.fixture
def conflict_merge(client, project):
    root = upload(client, project, BASE)
    ours = upload(client, project, CONFLICT_A, parent_id=root)
    theirs = upload(client, project, CONFLICT_B, branch="feature", parent_id=root)
    response = start(client, project)
    assert response.status_code == 201
    return {"id": response.get_json()["id"], "root": root, "ours": ours, "theirs": theirs}


@pytest.fixture
def stored_merge(client, app, project):
    root = upload(client, project, BASE)
    ours = upload(client, project, CONFLICT_A, parent_id=root)
    theirs = upload(client, project, CONFLICT_B, branch="feature", parent_id=root)
    with app.app_context():
        db_session = get_session()
        branches = {
            branch.name: branch.id
            for branch in db_session.scalars(select(Branch).where(Branch.project_id == project))
        }
        merge_row = Merge(
            project_id=project,
            base_commit_id=root,
            ours_commit_id=ours,
            theirs_commit_id=theirs,
            target_branch_id=branches["main"],
            source_branch_id=branches["feature"],
            status="open",
            conflicts=[
                {
                    "kind": "parameter",
                    "key": BASS_VOLUME,
                    "base": "1",
                    "ours": "0.5011872053",
                    "theirs": "0.251188606",
                }
            ],
            author_id=db_session.scalar(select(User.id)),
        )
        db_session.add(merge_row)
        db_session.commit()
        return {"id": merge_row.id, "root": root, "ours": ours, "theirs": theirs}


@pytest.fixture
def graph(app):
    def build(edges):
        with app.app_context():
            db_session = get_session()
            user = User(email="graph@example.com", password_hash="x")
            db_session.add(user)
            db_session.flush()
            project = Project(name="graph", owner_id=user.id)
            db_session.add(project)
            db_session.flush()
            names = sorted({name for edge in edges for name in edge[:2]})
            ids = {}
            for name in names:
                commit = Commit(project_id=project.id, author_id=user.id, message=name)
                db_session.add(commit)
                db_session.flush()
                ids[name] = commit.id
            for child, parent, position in edges:
                db_session.add(
                    CommitParent(commit_id=ids[child], parent_id=ids[parent], position=position)
                )
            db_session.commit()
            return ids

    return build


def merge_base(app, ours_id, theirs_id):
    with app.app_context():
        return _find_merge_base(get_session(), ours_id, theirs_id)


EXAMPLE_GRAPH = [
    ("c11", "c10", 0),
    ("c12", "c10", 0),
    ("c13", "c11", 0),
    ("c14", "c13", 0),
    ("c14", "c12", 1),
    ("c15", "c12", 0),
]


def test_merge_base_follows_both_parents_of_a_merge(app, graph):
    ids = graph(EXAMPLE_GRAPH)

    assert merge_base(app, ids["c14"], ids["c15"]) == ids["c12"]
    assert merge_base(app, ids["c15"], ids["c14"]) == ids["c12"]


def test_merge_base_before_any_merge(app, graph):
    ids = graph(EXAMPLE_GRAPH)

    assert merge_base(app, ids["c13"], ids["c12"]) == ids["c10"]


def test_merge_base_of_a_commit_and_its_ancestor_is_the_ancestor(app, graph):
    ids = graph(EXAMPLE_GRAPH)

    assert merge_base(app, ids["c14"], ids["c12"]) == ids["c12"]


def test_merge_base_with_two_best_candidates_picks_the_newest(app, graph):
    ids = graph(
        [
            ("b", "a", 0),
            ("c", "a", 0),
            ("d", "b", 0),
            ("d", "c", 1),
            ("e", "c", 0),
            ("e", "b", 1),
        ]
    )

    assert merge_base(app, ids["d"], ids["e"]) == max(ids["b"], ids["c"])


def test_merge_base_of_unrelated_commits_is_none(app, graph):
    ids = graph([("b", "a", 0), ("y", "x", 0)])

    assert merge_base(app, ids["b"], ids["y"]) is None


def test_clean_merge_writes_a_merge_commit(client, app, project):
    root = upload(client, project, BASE)
    ours = upload(client, project, PARAM_A, parent_id=root)
    theirs = upload(client, project, PARAM_B, branch="feature", parent_id=root)

    response = start(client, project)

    assert response.status_code == 201
    body = response.get_json()
    assert body["status"] == "done"
    assert body["base_id"] == root
    assert body["conflicts"] == []
    merge_commit = body["merge_commit_id"]
    assert head_of(app, project, "main") == merge_commit
    assert head_of(app, project, "feature") == theirs
    assert parents_of(app, merge_commit) == [ours, theirs]
    with app.app_context():
        db_session = get_session()
        assert db_session.get(Commit, merge_commit).message == "Merge feature into main"
        paths = db_session.scalars(
            select(CommitFile.path).where(CommitFile.commit_id == merge_commit)
        ).all()
        assert paths == ["song.als"]


def test_clean_merge_contains_both_sides_changes(client, project):
    root = upload(client, project, BASE)
    upload(client, project, PARAM_A, parent_id=root)
    upload(client, project, PARAM_B, branch="feature", parent_id=root)

    merge_commit = start(client, project).get_json()["merge_commit_id"]

    merged = read_parameters(download(client, project, merge_commit))
    base_tree = load_als(io.BytesIO(BASE))
    for side in (PARAM_A, PARAM_B):
        changes = diff(base_tree, load_als(io.BytesIO(side))).parameters_changed
        assert changes
        for pointee_id, (_, after) in changes.items():
            assert merged[pointee_id].value == after.value


def test_conflicting_merge_is_stored_open_and_writes_nothing(client, app, conflict_merge, project):
    response = client.get(f"/projects/{project}/merges/{conflict_merge['id']}")

    assert response.get_json() == {
        "id": conflict_merge["id"],
        "status": "open",
        "base_id": conflict_merge["root"],
        "ours_id": conflict_merge["ours"],
        "theirs_id": conflict_merge["theirs"],
        "merge_commit_id": None,
        "conflicts": [
            {
                "kind": "parameter",
                "key": BASS_VOLUME,
                "base": "1",
                "ours": "0.5011872053",
                "theirs": "0.251188606",
                "label": "Bass: Volume",
                "tag": "Volume",
            }
        ],
        "resolutions": [],
        "unresolved": 1,
    }
    assert head_of(app, project, "main") == conflict_merge["ours"]
    assert count(app, Commit) == 3


def test_fast_forward_moves_branch_without_a_new_commit(client, app, project):
    root = upload(client, project, BASE)
    theirs = upload(client, project, PARAM_A, branch="feature", parent_id=root)

    response = start(client, project)

    assert response.status_code == 201
    body = response.get_json()
    assert body["status"] == "done"
    assert body["merge_commit_id"] == theirs
    assert head_of(app, project, "main") == theirs
    assert count(app, Commit) == 2


def test_merge_of_an_already_merged_branch_is_rejected(client, app, project):
    root = upload(client, project, BASE)
    upload(client, project, PARAM_A, branch="feature", parent_id=root)
    start(client, project)
    upload(client, project, PARAM_B, parent_id=head_of(app, project, "main"))

    response = start(client, project)

    assert response.status_code == 400
    assert response.get_json() == {"error": "nothing to merge"}


def test_second_merge_uses_the_first_merge_as_history(client, project):
    root = upload(client, project, BASE)
    upload(client, project, PARAM_A, parent_id=root)
    first_theirs = upload(client, project, PARAM_B, branch="feature", parent_id=root)
    assert start(client, project).get_json()["status"] == "done"
    upload(client, project, CONFLICT_B, branch="feature", parent_id=first_theirs)

    response = start(client, project)

    assert response.status_code == 201
    assert response.get_json()["base_id"] == first_theirs


def test_branches_with_no_common_history_are_rejected(client, app, project):
    upload(client, project, BASE)
    with app.app_context():
        db_session = get_session()
        user_id = db_session.scalar(select(User.id))
        lonely = Commit(project_id=project, author_id=user_id, message="other root")
        db_session.add(lonely)
        db_session.flush()
        db_session.add(Branch(project_id=project, name="feature", head_commit_id=lonely.id))
        db_session.commit()

    response = start(client, project)

    assert response.status_code == 409
    assert response.get_json() == {"error": "branches have no common history"}


def test_clean_merge_rejected_if_target_moved(client, app, project, monkeypatch):
    root = upload(client, project, BASE)
    upload(client, project, PARAM_A, parent_id=root)
    upload(client, project, PARAM_B, branch="feature", parent_id=root)
    storage = app.extensions["storage"]
    original_save = storage.save

    def save_then_move_main(*args):
        original_save(*args)
        move_branch_now(app, "main", root)

    monkeypatch.setattr(storage, "save", save_then_move_main)

    response = start(client, project)

    assert response.status_code == 409
    assert response.get_json() == {"error": "target branch has moved"}
    assert head_of(app, project, "main") == root
    assert count(app, Commit) == 3
    assert count(app, Merge) == 0


def test_fast_forward_rejected_if_target_moved(client, app, project, monkeypatch):
    root = upload(client, project, BASE)
    theirs = upload(client, project, PARAM_A, branch="feature", parent_id=root)
    other = upload(client, project, PARAM_B, branch="other", parent_id=root)
    original = merges._find_merge_base

    def find_then_move_main(*args):
        base_id = original(*args)
        move_branch_now(app, "main", other)
        return base_id

    monkeypatch.setattr(merges, "_find_merge_base", find_then_move_main)

    response = start(client, project)

    assert response.status_code == 409
    assert head_of(app, project, "main") == other
    assert head_of(app, project, "feature") == theirs
    assert count(app, Merge) == 0


@pytest.mark.parametrize(
    ("body", "error"),
    [
        (None, "body must be a JSON object"),
        (["main", "feature"], "body must be a JSON object"),
        ({"target": "main"}, "target and source must be branch names"),
        ({"target": 5, "source": "feature"}, "target and source must be branch names"),
        ({"target": "a/b", "source": "feature"}, "invalid branch name"),
        ({"target": "main", "source": "main"}, "cannot merge a branch into itself"),
    ],
)
def test_start_rejects_bad_body(client, project, body, error):
    url = f"/projects/{project}/merges"
    response = client.post(url) if body is None else client.post(url, json=body)

    assert response.status_code == 400
    assert response.get_json() == {"error": error}


def test_start_with_missing_branch_is_404(client, project):
    upload(client, project, BASE)

    response = start(client, project, source="nope")

    assert response.status_code == 404
    assert response.get_json() == {"error": "branch not found"}


def test_merges_require_login(client):
    assert client.post("/projects/1/merges", json={}).status_code == 401
    assert client.get("/projects/1/merges/1").status_code == 401
    assert client.put("/projects/1/merges/1/resolutions", json={}).status_code == 401


def test_non_member_gets_404(client, stored_merge, project):
    client.post("/auth/logout")
    log_in(client, "stranger@example.com")

    assert start(client, project).status_code == 404
    assert client.get(f"/projects/{project}/merges/{stored_merge['id']}").status_code == 404
    assert resolve(client, project, stored_merge["id"], []).status_code == 404


def test_merge_from_another_project_is_404(client, stored_merge):
    other_project = create_project(client, "Other")

    response = client.get(f"/projects/{other_project}/merges/{stored_merge['id']}")

    assert response.status_code == 404


@pytest.mark.parametrize(
    ("side", "expected"),
    [("ours", "0.5011872053"), ("theirs", "0.251188606")],
)
def test_resolving_every_conflict_writes_the_merge_commit(
    client, app, conflict_merge, project, side, expected
):
    response = resolve(client, project, conflict_merge["id"], [answer(side)])

    assert response.status_code == 200
    body = response.get_json()
    assert body["status"] == "done"
    assert body["unresolved"] == 0
    assert body["resolutions"] == [answer(side)]
    merge_commit = body["merge_commit_id"]
    assert head_of(app, project, "main") == merge_commit
    assert parents_of(app, merge_commit) == [conflict_merge["ours"], conflict_merge["theirs"]]
    merged = read_parameters(download(client, project, merge_commit))
    assert merged[BASS_VOLUME].value == expected


def test_partial_resolution_is_saved_without_merging(client, app, stored_merge, project):
    response = resolve(client, project, stored_merge["id"], [])

    assert response.status_code == 200
    assert response.get_json()["status"] == "open"
    assert response.get_json()["unresolved"] == 1
    assert head_of(app, project, "main") == stored_merge["ours"]
    assert count(app, Commit) == 3


@pytest.mark.parametrize(
    ("body", "error"),
    [
        (None, "body must be a JSON object with a resolutions list"),
        ({"resolutions": "ours"}, "body must be a JSON object with a resolutions list"),
        ({"resolutions": ["ours"]}, "each resolution must be a JSON object"),
        ({"resolutions": [answer("ours", kind=1)]}, "kind must be a string"),
        ({"resolutions": [answer("ours", key=True)]}, "key must be an integer or a string"),
        (
            {"resolutions": [answer("ours", key=float(BASS_VOLUME))]},
            "key must be an integer or a string",
        ),
        ({"resolutions": [answer("mine")]}, "side must be 'ours' or 'theirs'"),
        (
            {"resolutions": [answer("ours", key=str(BASS_VOLUME))]},
            "no such conflict: ('parameter', '15987')",
        ),
        (
            {"resolutions": [answer("ours"), answer("theirs")]},
            "duplicate resolution: ('parameter', 15987)",
        ),
    ],
)
def test_resolve_rejects_bad_body(client, app, stored_merge, project, body, error):
    url = f"/projects/{project}/merges/{stored_merge['id']}/resolutions"
    response = client.put(url) if body is None else client.put(url, json=body)

    assert response.status_code == 400
    assert response.get_json() == {"error": error}
    assert (
        client.get(f"/projects/{project}/merges/{stored_merge['id']}").get_json()["resolutions"]
        == []
    )
    assert count(app, Commit) == 3


def test_finished_merge_cannot_be_resolved_again(client, conflict_merge, project):
    resolve(client, project, conflict_merge["id"], [answer("theirs")])

    response = resolve(client, project, conflict_merge["id"], [answer("ours")])

    assert response.status_code == 409
    assert response.get_json() == {"error": "merge is not open"}


def test_resolve_after_target_moved_marks_merge_stale(client, app, conflict_merge, project):
    bens_commit = upload(client, project, BASE, parent_id=conflict_merge["ours"])

    response = resolve(client, project, conflict_merge["id"], [answer("theirs")])

    assert response.status_code == 409
    assert response.get_json() == {"error": "target branch has moved; start a new merge"}
    assert head_of(app, project, "main") == bens_commit
    assert count(app, Commit) == 4
    merge = client.get(f"/projects/{project}/merges/{conflict_merge['id']}").get_json()
    assert merge["status"] == "stale"
    assert merge["merge_commit_id"] is None
    assert resolve(client, project, conflict_merge["id"], [answer("theirs")]).status_code == 409


def test_unmodeled_conflict_can_only_be_resolved_ours(client, project):
    root = upload(client, project, BASE)
    upload(client, project, PARAM_A, parent_id=root)
    upload(client, project, TRACK_DELAY_B, branch="feature", parent_id=root)
    started = start(client, project).get_json()
    (conflict,) = started["conflicts"]
    assert conflict["kind"] == "unmodeled"

    rejected = resolve(client, project, started["id"], [answer("theirs", **_key_of(conflict))])
    accepted = resolve(client, project, started["id"], [answer("ours", **_key_of(conflict))])

    assert rejected.status_code == 400
    assert rejected.get_json() == {"error": "unmodeled conflicts can only be resolved 'ours'"}
    assert accepted.status_code == 200
    merged = download(client, project, accepted.get_json()["merge_commit_id"])
    assert merged.find(".//TrackDelay/Value").get("Value") == "0"


def _key_of(conflict):
    return {"kind": conflict["kind"], "key": conflict["key"]}
