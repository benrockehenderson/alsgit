import gzip
import io
from pathlib import Path

import pytest
from lxml import etree
from sqlalchemy import create_engine, func, select, text

from als_engine.loading import load_als
from alsgit_api.db import get_session
from alsgit_api.models import Blob, Branch, Commit, CommitFile, CommitParent

FIXTURES = Path(__file__).parents[2] / "engine" / "tests" / "fixtures"
BASE = (FIXTURES / "base.als").read_bytes()
PARAM_A = (FIXTURES / "param_a.als").read_bytes()
PARAM_B = (FIXTURES / "param_b.als").read_bytes()


def log_in(client, email):
    client.post("/auth/register", json={"email": email, "password": "secret123"})
    client.post("/auth/login", json={"email": email, "password": "secret123"})


def create_project(client, name="Summer track"):
    return client.post("/projects", json={"name": name}).get_json()["id"]


def upload(
    client, project_id, data, *, branch="main", parent_id=None, message="v", filename="song.als"
):
    form = {"file": (io.BytesIO(data), filename), "message": message}
    if parent_id is not None:
        form["parent_id"] = str(parent_id)
    return client.post(f"/projects/{project_id}/branches/{branch}/commits", data=form)


def head_of(app, project_id, name):
    with app.app_context():
        stmt = select(Branch.head_commit_id).where(
            Branch.project_id == project_id, Branch.name == name
        )
        return get_session().scalar(stmt)


def count(app, model):
    with app.app_context():
        return get_session().scalar(select(func.count()).select_from(model))


@pytest.fixture
def project(client):
    log_in(client, "ben@example.com")
    return create_project(client)


def test_first_upload_creates_commit_and_branch(client, app, project):
    response = upload(client, project, BASE, message="  first idea  ")

    assert response.status_code == 201
    assert response.get_json() == {
        "id": 1,
        "branch": "main",
        "parent_id": None,
        "message": "first idea",
        "path": "song.als",
    }
    assert head_of(app, project, "main") == 1
    assert count(app, CommitParent) == 0
    stored = list((Path(app.config["STORAGE_DIR"]) / str(project)).iterdir())
    assert len(stored) == 1
    assert gzip.decompress(stored[0].read_bytes()) == gzip.decompress(BASE)


def test_upload_on_head_moves_branch(client, app, project):
    upload(client, project, BASE)

    response = upload(client, project, PARAM_A, parent_id=1)

    assert response.status_code == 201
    assert response.get_json()["id"] == 2
    assert head_of(app, project, "main") == 2
    with app.app_context():
        link = get_session().get(CommitParent, (2, 0))
        assert link.parent_id == 1


def test_stale_parent_is_rejected_and_nothing_is_written(client, app, project):
    upload(client, project, BASE)
    upload(client, project, PARAM_A, parent_id=1)

    response = upload(client, project, PARAM_B, parent_id=1)

    assert response.status_code == 409
    assert response.get_json() == {"error": "branch has moved", "head_commit_id": 2}
    assert head_of(app, project, "main") == 2
    assert count(app, Commit) == 2


def test_upload_to_existing_branch_without_parent_is_rejected(client, project):
    upload(client, project, BASE)

    response = upload(client, project, PARAM_A)

    assert response.status_code == 409
    assert response.get_json() == {
        "error": "branch has commits; send parent_id",
        "head_commit_id": 1,
    }


def test_new_branch_from_parent(client, app, project):
    upload(client, project, BASE)
    upload(client, project, PARAM_A, parent_id=1)

    response = upload(client, project, PARAM_B, branch="alt", parent_id=1)

    assert response.status_code == 201
    assert head_of(app, project, "alt") == 3
    assert head_of(app, project, "main") == 2


def test_new_branch_without_parent_in_project_with_commits_is_rejected(client, app, project):
    upload(client, project, BASE)

    response = upload(client, project, PARAM_A, branch="alt")

    assert response.status_code == 409
    assert response.get_json() == {"error": "project already has commits, send parent_id"}
    assert head_of(app, project, "alt") is None


def test_upload_identical_to_parent_is_rejected(client, app, project):
    upload(client, project, BASE)

    response = upload(client, project, BASE, parent_id=1)

    assert response.status_code == 400
    assert response.get_json() == {"error": "no changes since parent commit"}
    assert count(app, Commit) == 1


def test_reverting_to_older_content_reuses_its_blob(client, app, project):
    upload(client, project, BASE)
    upload(client, project, PARAM_A, parent_id=1)

    response = upload(client, project, BASE, parent_id=2)

    assert response.status_code == 201
    assert count(app, Blob) == 2
    with app.app_context():
        session = get_session()
        assert (
            session.get(CommitFile, (3, "song.als")).blob_id
            == session.get(CommitFile, (1, "song.als")).blob_id
        )


def test_same_content_in_two_projects_gets_a_blob_each(client, app, project):
    other_project = create_project(client, "Winter track")

    upload(client, project, BASE)
    upload(client, other_project, BASE)

    with app.app_context():
        owners = get_session().scalars(select(Blob.project_id).order_by(Blob.project_id)).all()
    assert owners == [project, other_project]


def test_parent_from_another_project_is_rejected(client, project):
    other_project = create_project(client, "Winter track")
    upload(client, other_project, BASE)

    response = upload(client, project, PARAM_A, parent_id=1)

    assert response.status_code == 400
    assert response.get_json() == {"error": "parent commit not found"}


def test_missing_parent_is_rejected(client, project):
    response = upload(client, project, BASE, parent_id=99)

    assert response.status_code == 400
    assert response.get_json() == {"error": "parent commit not found"}


@pytest.mark.parametrize(
    ("sent", "stored"),
    [
        ("C:/Users/ben/Music/song.als", "song.als"),
        ("/home/ben/  My Song.als ", "My Song.als"),
        ("   ", "set.als"),
        ("a" * 300 + ".als", "a" * 255),
    ],
)
def test_filename_is_cleaned(client, project, sent, stored):
    response = upload(client, project, BASE, filename=sent)

    assert response.get_json()["path"] == stored


@pytest.mark.parametrize("name", ["bad!name", "a" * 101, "sp ace"])
def test_invalid_branch_name_is_rejected(client, project, name):
    response = upload(client, project, BASE, branch=name)

    assert response.status_code == 400
    assert response.get_json() == {"error": "invalid branch name"}


def test_missing_file_is_rejected(client, project):
    response = client.post(f"/projects/{project}/branches/main/commits", data={"message": "v"})

    assert response.status_code == 400
    assert response.get_json() == {"error": "file is required"}


@pytest.mark.parametrize("message", ["", "   "])
def test_missing_message_is_rejected(client, project, message):
    response = upload(client, project, BASE, message=message)

    assert response.status_code == 400
    assert response.get_json() == {"error": "message is required"}


@pytest.mark.parametrize("parent_id", ["abc", "0", "-1", "1.5"])
def test_invalid_parent_id_is_rejected(client, project, parent_id):
    response = upload(client, project, BASE, parent_id=parent_id)

    assert response.status_code == 400
    assert response.get_json() == {"error": "parent_id must be a positive integer"}


@pytest.mark.parametrize(
    "data",
    [
        b"not gzip",
        gzip.compress(b"not xml"),
        gzip.compress(b"<foo/>"),
        gzip.compress(b"<Ableton/>"),
        BASE[: len(BASE) // 2],
    ],
    ids=["not-gzip", "not-xml", "wrong-root", "no-tracks", "truncated"],
)
def test_invalid_set_is_rejected_and_nothing_is_stored(client, app, project, data):
    response = upload(client, project, data)

    assert response.status_code == 400
    assert response.get_json() == {"error": "invalid set file"}
    assert count(app, Commit) == 0
    assert not (Path(app.config["STORAGE_DIR"]) / str(project)).exists()


def test_set_over_decompressed_limit_is_rejected(client, app, project):
    app.config["MAX_XML_BYTES"] = 1000

    response = upload(client, project, BASE)

    assert response.status_code == 413
    assert response.get_json() == {"error": "file too large when uncompressed"}


def test_request_over_body_limit_is_rejected(client, app, project):
    app.config["MAX_CONTENT_LENGTH"] = 1000

    response = upload(client, project, BASE)

    assert response.status_code == 413
    assert response.get_json() == {"error": "request too large"}


def test_non_member_gets_404(client, app, project):
    other = app.test_client()
    log_in(other, "alice@example.com")

    response = upload(other, project, BASE)

    assert response.status_code == 404
    assert response.get_json() == {"error": "not found"}


def test_upload_requires_login(client):
    assert upload(client, 1, BASE).status_code == 401


def test_branch_moved_between_check_and_write_is_rejected(client, app, project, monkeypatch):
    upload(client, project, BASE)
    upload(client, project, PARAM_A, branch="alt", parent_id=1)

    storage = app.extensions["storage"]
    original_save = storage.save

    def save_then_move_main(*args):
        original_save(*args)
        engine = create_engine(app.config["DATABASE_URL"])
        with engine.begin() as connection:
            connection.execute(text("UPDATE branches SET head_commit_id = 2 WHERE name = 'main'"))
        engine.dispose()

    monkeypatch.setattr(storage, "save", save_then_move_main)

    response = upload(client, project, PARAM_B, parent_id=1)

    assert response.status_code == 409
    assert response.get_json() == {"error": "branch has moved"}
    assert head_of(app, project, "main") == 2
    assert count(app, Commit) == 2


def test_branch_created_between_check_and_write_is_rejected(client, app, project, monkeypatch):
    storage = app.extensions["storage"]
    original_save = storage.save

    def save_then_create_main(*args):
        original_save(*args)
        engine = create_engine(app.config["DATABASE_URL"])
        with engine.begin() as connection:
            commit_id = connection.execute(
                text(
                    "INSERT INTO commits (project_id, author_id, message) "
                    "VALUES (:project, 1, 'other') RETURNING id"
                ),
                {"project": project},
            ).scalar()
            connection.execute(
                text(
                    "INSERT INTO branches (project_id, name, head_commit_id) "
                    "VALUES (:project, 'main', :head)"
                ),
                {"project": project, "head": commit_id},
            )
        engine.dispose()

    monkeypatch.setattr(storage, "save", save_then_create_main)

    response = upload(client, project, BASE)

    assert response.status_code == 409
    assert response.get_json() == {"error": "branch was created by another upload"}
    assert count(app, Commit) == 1
    assert count(app, Branch) == 1


def history(client, project_id, branch="main"):
    return client.get(f"/projects/{project_id}/branches/{branch}/commits")


def test_history_walks_first_parents_newest_first(client, project):
    upload(client, project, BASE, message="first")
    upload(client, project, PARAM_A, parent_id=1, message="louder vox")
    upload(client, project, PARAM_B, branch="alt", parent_id=1)
    upload(client, project, BASE, parent_id=2, message="back to first")

    response = history(client, project)

    assert response.status_code == 200
    commits = response.get_json()["commits"]
    assert [(c["id"], c["parent_id"]) for c in commits] == [(4, 2), (2, 1), (1, None)]
    assert [c["message"] for c in commits] == ["back to first", "louder vox", "first"]
    assert {c["author"] for c in commits} == {"ben@example.com"}
    assert all(c["created_at"] for c in commits)


def test_history_of_other_branch_shares_the_root(client, project):
    upload(client, project, BASE)
    upload(client, project, PARAM_A, parent_id=1)
    upload(client, project, PARAM_B, branch="alt", parent_id=1)

    commits = history(client, project, "alt").get_json()["commits"]

    assert [c["id"] for c in commits] == [3, 1]


def test_history_of_missing_branch_is_404(client, project):
    response = history(client, project, "nope")

    assert response.status_code == 404
    assert response.get_json() == {"error": "branch not found"}


def test_history_with_invalid_branch_name_is_400(client, project):
    assert history(client, project, "bad!name").status_code == 400


def test_history_non_member_gets_404(client, app, project):
    upload(client, project, BASE)
    other = app.test_client()
    log_in(other, "alice@example.com")

    response = history(other, project)

    assert response.status_code == 404
    assert response.get_json() == {"error": "not found"}


def test_history_requires_login(client):
    assert history(client, 1).status_code == 401


def branches(client, project_id):
    return client.get(f"/projects/{project_id}/branches")


def test_branches_lists_each_branch_with_its_head(client, project):
    upload(client, project, BASE)
    upload(client, project, PARAM_A, parent_id=1)
    upload(client, project, PARAM_B, branch="alt", parent_id=1)

    response = branches(client, project)

    assert response.status_code == 200
    assert response.get_json() == {
        "branches": [
            {"name": "main", "head_commit_id": 2},
            {"name": "alt", "head_commit_id": 3},
        ]
    }


def test_branches_of_empty_project_is_empty_list(client, project):
    assert branches(client, project).get_json() == {"branches": []}


def test_branches_leaves_out_other_projects(client, project):
    upload(client, project, BASE)
    other_project = create_project(client, "Other")
    upload(client, other_project, PARAM_A, branch="elsewhere")

    names = [b["name"] for b in branches(client, project).get_json()["branches"]]

    assert names == ["main"]


def test_branches_non_member_gets_404(client, app, project):
    upload(client, project, BASE)
    other = app.test_client()
    log_in(other, "alice@example.com")

    response = branches(other, project)

    assert response.status_code == 404
    assert response.get_json() == {"error": "not found"}


def test_branches_requires_login(client):
    assert branches(client, 1).status_code == 401


def download(client, project_id, commit_id):
    return client.get(f"/projects/{project_id}/commits/{commit_id}/file")


def test_download_returns_uploaded_file(client, project):
    upload(client, project, BASE)

    response = download(client, project, 1)

    assert response.status_code == 200
    assert response.data == BASE
    assert response.headers["Content-Disposition"] == "attachment; filename=song.als"
    assert response.headers["Content-Type"] == "application/octet-stream"
    assert "Content-Encoding" not in response.headers


def test_download_uses_stored_non_ascii_name(client, project):
    upload(client, project, BASE, filename="Café mix.als")

    response = download(client, project, 1)

    assert response.headers["Content-Disposition"] == (
        "attachment; filename=\"Cafe mix.als\"; filename*=UTF-8''Caf%C3%A9%20mix.als"
    )


def test_download_returns_each_commits_own_file(client, project):
    upload(client, project, BASE)
    upload(client, project, PARAM_A, parent_id=1)

    assert download(client, project, 1).data == BASE
    assert download(client, project, 2).data == PARAM_A


def test_download_of_revert_returns_first_upload_of_that_content(client, project):
    regzipped = gzip.compress(gzip.decompress(BASE), mtime=0)
    assert regzipped != BASE
    upload(client, project, BASE)
    upload(client, project, PARAM_A, parent_id=1)
    upload(client, project, regzipped, parent_id=2)

    response = download(client, project, 3)

    assert response.status_code == 200
    assert response.data == BASE


def test_download_of_missing_commit_is_404(client, project):
    upload(client, project, BASE)

    response = download(client, project, 999)

    assert response.status_code == 404
    assert response.get_json() == {"error": "commit not found"}


def test_download_of_commit_from_another_project_is_404(client, project):
    other_project = create_project(client, "Winter track")
    upload(client, other_project, BASE)

    response = download(client, project, 1)

    assert response.status_code == 404
    assert response.get_json() == {"error": "commit not found"}


def test_download_by_non_member_is_404(client, app, project):
    upload(client, project, BASE)
    other = app.test_client()
    log_in(other, "alice@example.com")

    response = download(other, project, 1)

    assert response.status_code == 404
    assert response.get_json() == {"error": "not found"}


def test_download_requires_login(client):
    assert download(client, 1, 1).status_code == 401


ADD_TRACK_A = (FIXTURES / "add_track_a.als").read_bytes()
RENAME_A = (FIXTURES / "rename_a.als").read_bytes()


def diff_of(client, project_id, commit_id):
    return client.get(f"/projects/{project_id}/commits/{commit_id}/diff")


def edited_base(edit):
    tree = load_als(io.BytesIO(BASE))
    edit(tree.getroot())
    return gzip.compress(etree.tostring(tree, encoding="UTF-8", xml_declaration=True))


def no_changes(**overrides):
    return {
        "tracks_added": [],
        "tracks_deleted": [],
        "tracks_renamed": [],
        "parameters_changed": [],
        "other_changes": [],
        **overrides,
    }


def test_diff_of_root_commit_has_no_base(client, project):
    upload(client, project, BASE)

    response = diff_of(client, project, 1)

    assert response.status_code == 200
    assert response.get_json() == {"commit_id": 1, "base_id": None, "diff": None}


def test_diff_shows_parameter_change(client, project):
    upload(client, project, BASE)
    upload(client, project, PARAM_A, parent_id=1)

    response = diff_of(client, project, 2)

    assert response.status_code == 200
    assert response.get_json() == {
        "commit_id": 2,
        "base_id": 1,
        "diff": no_changes(
            parameters_changed=[
                {
                    "pointee_id": 15838,
                    "name": "Volume",
                    "track_id": 12,
                    "track_name": "Drums",
                    "old": "1",
                    "new": "0.251188606",
                }
            ]
        ),
    }


def test_diff_shows_added_track(client, project):
    upload(client, project, BASE)
    upload(client, project, ADD_TRACK_A, parent_id=1)

    response = diff_of(client, project, 2)

    assert response.get_json()["diff"] == no_changes(
        tracks_added=[{"id": 14, "name": "Keys", "kind": "MidiTrack"}]
    )


def test_diff_shows_renamed_track(client, project):
    upload(client, project, BASE)
    upload(client, project, RENAME_A, parent_id=1)

    response = diff_of(client, project, 2)

    assert response.get_json()["diff"] == no_changes(
        tracks_renamed=[{"id": 8, "old_name": "Vox", "new_name": "Lead Vox"}]
    )


def test_diff_compares_with_first_parent_not_root(client, project):
    upload(client, project, BASE)
    upload(client, project, PARAM_A, parent_id=1)
    upload(client, project, RENAME_A, parent_id=2)

    response = diff_of(client, project, 3)

    body = response.get_json()
    assert body["base_id"] == 2
    assert body["diff"]["tracks_renamed"] == [{"id": 8, "old_name": "Vox", "new_name": "Lead Vox"}]
    assert [(p["track_name"], p["old"], p["new"]) for p in body["diff"]["parameters_changed"]] == [
        ("Drums", "0.251188606", "1")
    ]


def test_diff_of_main_track_parameter_has_no_track(client, project):
    def faster(root):
        root.find(".//AutomationTarget[@Id='8']").getparent().find("Manual").set("Value", "128")

    upload(client, project, BASE)
    upload(client, project, edited_base(faster), parent_id=1)

    response = diff_of(client, project, 2)

    assert response.get_json()["diff"] == no_changes(
        parameters_changed=[
            {
                "pointee_id": 8,
                "name": "Tempo",
                "track_id": None,
                "track_name": None,
                "old": "120",
                "new": "128",
            }
        ]
    )


# def test_diff_reports_unmodeled_change(client, project):
#     def delay_vox(root):
#         root.find("LiveSet/Tracks/AudioTrack[@Id='8']/TrackDelay/Value").set("Value", "20")
#
#     upload(client, project, BASE)
#     upload(client, project, edited_base(delay_vox), parent_id=1)
#
#     response = diff_of(client, project, 2)
#
#     assert response.get_json()["diff"] == no_changes(
#         other_changes=[
#             {"location": "track 8: /TrackDelay/Value", "old": 'Value="0"', "new": 'Value="20"'}
#         ]
#     )


def test_diff_of_missing_commit_is_404(client, project):
    response = diff_of(client, project, 999)

    assert response.status_code == 404
    assert response.get_json() == {"error": "commit not found"}


def test_diff_of_commit_from_another_project_is_404(client, project):
    other_project = create_project(client, "Winter track")
    upload(client, other_project, BASE)

    response = diff_of(client, project, 1)

    assert response.status_code == 404
    assert response.get_json() == {"error": "commit not found"}


def test_diff_by_non_member_is_404(client, app, project):
    upload(client, project, BASE)
    other = app.test_client()
    log_in(other, "alice@example.com")

    response = diff_of(other, project, 1)

    assert response.status_code == 404
    assert response.get_json() == {"error": "not found"}


def test_diff_requires_login(client):
    assert diff_of(client, 1, 1).status_code == 401
