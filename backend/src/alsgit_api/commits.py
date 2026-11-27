import io
import re

from flask import Blueprint, current_app, g, request, send_file
from sqlalchemy import and_, literal, select, update
from sqlalchemy.exc import IntegrityError

from als_engine.diff import diff
from als_engine.hashing import content_hash
from als_engine.loading import InvalidSetError, SetTooLargeError, load_als
from als_engine.tracks import read_tracks
from als_engine.unmodeled import unmodeled_changes
from als_engine.validate import validate
from alsgit_api.auth import login_required
from alsgit_api.db import get_session
from alsgit_api.models import Blob, Branch, Commit, CommitFile, CommitParent, User
from alsgit_api.projects import get_project_or_404
from alsgit_api.storage import get_storage

bp = Blueprint(name="commits", import_name=__name__)

BRANCH_NAME = re.compile(r"[A-Za-z0-9._-]{1,100}")
MAX_PATH_LENGTH = 255
DEFAULT_PATH = "set.als"


def _clean_filename(name: str) -> str:
    name = name.replace("\\", "/").rsplit("/", 1)[-1]
    name = name.strip()[:MAX_PATH_LENGTH]
    return name or DEFAULT_PATH


def find_path_and_hash(db_session, project_id: int, commit_id: int):
    stmt = (
        select(CommitFile.path, Blob.hash)
        .join(Blob, Blob.id == CommitFile.blob_id)
        .join(Commit, Commit.id == CommitFile.commit_id)
        .where(Commit.id == commit_id, Commit.project_id == project_id)
    )
    return db_session.execute(stmt).one_or_none()


def get_or_create_blob(db_session, project_id: int, blob_hash: str, size: int) -> Blob:
    stmt = select(Blob).where(Blob.hash == blob_hash, Blob.project_id == project_id)
    blob = db_session.scalar(stmt)
    if blob is None:
        blob = Blob(project_id=project_id, hash=blob_hash, size=size)
        db_session.add(blob)
        db_session.flush()
    return blob


@bp.post("/projects/<int:project_id>/branches/<branch>/commits")
@login_required
def make_commit(project_id, branch):
    get_project_or_404(project_id)

    if not BRANCH_NAME.fullmatch(branch):
        return {"error": "invalid branch name"}, 400

    file = request.files.get("file")
    if file is None or not file.filename:
        return {"error": "file is required"}, 400

    message = (request.form.get("message") or "").strip()
    if not message:
        return {"error": "message is required"}, 400

    parent_id = None
    if "parent_id" in request.form:
        try:
            parent_id = int(request.form["parent_id"])
        except ValueError:
            return {"error": "parent_id must be a positive integer"}, 400
        if parent_id < 1:
            return {"error": "parent_id must be a positive integer"}, 400

    data = file.read()

    try:
        tree = load_als(io.BytesIO(data), max_xml_bytes=current_app.config["MAX_XML_BYTES"])
    except SetTooLargeError:
        return {"error": "file too large when uncompressed"}, 413
    except InvalidSetError:
        return {"error": "invalid set file"}, 400

    blob_hash = content_hash(tree)
    blob_size = len(data)
    db_session = get_session()

    try:
        validate(tree)
    except ValueError:
        return {"error": "invalid set file"}, 400

    if parent_id is not None:
        parent_commit = db_session.get(Commit, parent_id)
        if parent_commit is None or parent_commit.project_id != project_id:
            return {"error": "parent commit not found"}, 400
        parent_blob_id = parent_commit.files[0].blob_id
        parent_blob = db_session.get(Blob, parent_blob_id)
        if parent_blob.hash == blob_hash:
            return {"error": "no changes since parent commit"}, 400

    branch_stmt = select(Branch).where(Branch.name == branch, Branch.project_id == project_id)
    branch_row = db_session.scalar(branch_stmt)

    if branch_row is not None and parent_id is None:
        return {
            "error": "branch has commits; send parent_id",
            "head_commit_id": branch_row.head_commit_id,
        }, 409

    if branch_row is not None and branch_row.head_commit_id != parent_id:
        return {"error": "branch has moved", "head_commit_id": branch_row.head_commit_id}, 409

    if branch_row is None and parent_id is None:
        empty_project_stmt = select(Commit.id).where(Commit.project_id == project_id).limit(1)
        existing_commit_id = db_session.scalar(empty_project_stmt)
        if existing_commit_id is not None:
            return {"error": "project already has commits, send parent_id"}, 409

    get_storage().save(project_id, blob_hash, data)
    blob = get_or_create_blob(db_session, project_id, blob_hash, blob_size)

    path = _clean_filename(file.filename)

    commit = Commit(project_id=project_id, author_id=g.user.id, message=message)
    db_session.add(commit)
    db_session.flush()

    if parent_id is not None:
        commit_parent = CommitParent(commit_id=commit.id, parent_id=parent_id, position=0)
        db_session.add(commit_parent)

    commit_file = CommitFile(commit_id=commit.id, path=path, blob_id=blob.id)
    db_session.add(commit_file)

    if branch_row is None:
        new_branch = Branch(project_id=project_id, name=branch, head_commit_id=commit.id)
        db_session.add(new_branch)
    else:
        update_stmt = (
            update(Branch)
            .where(Branch.id == branch_row.id, Branch.head_commit_id == parent_id)
            .values(head_commit_id=commit.id)
        )
        result = db_session.execute(update_stmt)
        if result.rowcount == 0:
            db_session.rollback()
            return {"error": "branch has moved"}, 409

    commit_id = commit.id

    try:
        db_session.commit()
    except IntegrityError:
        db_session.rollback()
        return {"error": "branch was created by another upload"}, 409

    return {
        "id": commit_id,
        "branch": branch,
        "parent_id": parent_id,
        "message": message,
        "path": path,
    }, 201


@bp.get("/projects/<int:project_id>/branches")
@login_required
def list_branches(project_id):
    get_project_or_404(project_id)
    stmt = select(Branch).where(Branch.project_id == project_id).order_by(Branch.id)
    branches = get_session().scalars(stmt).all()
    return {
        "branches": [
            {"name": branch.name, "head_commit_id": branch.head_commit_id} for branch in branches
        ]
    }


@bp.get("/projects/<int:project_id>/branches/<branch>/commits")
@login_required
def get_history(project_id, branch):
    get_project_or_404(project_id)
    db_session = get_session()

    if not BRANCH_NAME.fullmatch(branch):
        return {"error": "invalid branch name"}, 400

    branch_stmt = select(Branch).where(Branch.name == branch, Branch.project_id == project_id)
    branch_row = db_session.scalar(branch_stmt)

    if branch_row is None:
        return {"error": "branch not found"}, 404

    start = select(Commit.id.label("commit_id"), literal(0).label("depth")).where(
        Commit.id == branch_row.head_commit_id
    )
    history = start.cte("history", recursive=True)  # temp table

    step = (
        select(CommitParent.parent_id, history.c.depth + 1)
        .join(history, CommitParent.commit_id == history.c.commit_id)
        .where(CommitParent.position == 0)
    )
    history = history.union_all(step)  # recurse

    history_stmt = (
        select(Commit.id, Commit.message, Commit.created_at, User.email, CommitParent.parent_id)
        .join(history, Commit.id == history.c.commit_id)
        .join(User, User.id == Commit.author_id)
        .outerjoin(
            CommitParent, and_(CommitParent.commit_id == Commit.id, CommitParent.position == 0)
        )
        .order_by(history.c.depth)
    )
    rows = db_session.execute(history_stmt).all()

    return {
        "commits": [
            {
                "id": row.id,
                "message": row.message,
                "author": row.email,
                "created_at": row.created_at.isoformat(),
                "parent_id": row.parent_id,
            }
            for row in rows
        ]
    }


@bp.get("/projects/<int:project_id>/commits/<int:commit_id>/file")
@login_required
def get_file(project_id, commit_id):
    get_project_or_404(project_id)
    db_session = get_session()

    row = find_path_and_hash(db_session, project_id, commit_id)
    if row is None:
        return {"error": "commit not found"}, 404

    data = get_storage().load(project_id, row.hash)

    return send_file(io.BytesIO(data), as_attachment=True, download_name=row.path)


@bp.get("/projects/<int:project_id>/commits/<int:commit_id>/diff")
@login_required
def get_diff(project_id, commit_id):
    get_project_or_404(project_id)
    db_session = get_session()

    commit_path_and_hash = find_path_and_hash(db_session, project_id, commit_id)
    if commit_path_and_hash is None:
        return {"error": "commit not found"}, 404
    commit_hash = commit_path_and_hash.hash

    stmt = select(CommitParent.parent_id).where(
        CommitParent.commit_id == commit_id, CommitParent.position == 0
    )

    parent_id = db_session.scalar(stmt)

    if parent_id is None:
        return {"commit_id": commit_id, "base_id": None, "diff": None}

    parent_hash = find_path_and_hash(db_session, project_id, parent_id).hash

    storage = get_storage()

    parent_data = storage.load(project_id, parent_hash)
    parent_tree = load_als(io.BytesIO(parent_data))

    commit_data = storage.load(project_id, commit_hash)
    commit_tree = load_als(io.BytesIO(commit_data))

    changes = diff(parent_tree, commit_tree)

    other = unmodeled_changes(parent_tree, parent_tree, commit_tree, changes)

    tracks = read_tracks(commit_tree)

    return {
        "commit_id": commit_id,
        "base_id": parent_id,
        "diff": {
            "tracks_added": [
                {"id": track.id, "name": track.name, "kind": track.kind}
                for track in changes.tracks_added.values()
            ],
            "tracks_deleted": [
                {"id": track.id, "name": track.name, "kind": track.kind}
                for track in changes.tracks_deleted.values()
            ],
            "tracks_renamed": [
                {"id": track_id, "old_name": old.name, "new_name": new.name}
                for track_id, (old, new) in changes.tracks_renamed.items()
            ],
            "parameters_changed": [
                {
                    "pointee_id": old.pointee_id,
                    "name": old.tag,
                    "track_id": new.track_id,
                    "track_name": None if new.track_id is None else tracks[new.track_id].name,
                    "old": old.value,
                    "new": new.value,
                }
                for old, new in changes.parameters_changed.values()
            ],
            "other_changes": [
                {"location": location, "old": base, "new": theirs}
                for location, base, _ours, theirs in other
            ],
        },
    }
