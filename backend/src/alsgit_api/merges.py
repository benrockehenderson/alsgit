import io
from dataclasses import asdict
from typing import Any

from flask import Blueprint, abort, g, request
from lxml import etree
from sqlalchemy import CTE, func, select, update
from sqlalchemy.orm import Session

from als_engine.hashing import content_hash
from als_engine.loading import dump_als, load_als
from als_engine.merge import Conflict, merge
from als_engine.parameters import read_parameters
from als_engine.tracks import read_tracks
from alsgit_api.auth import login_required
from alsgit_api.commits import BRANCH_NAME, find_path_and_hash, get_or_create_blob
from alsgit_api.db import get_session
from alsgit_api.models import Branch, Commit, CommitFile, CommitParent, Merge
from alsgit_api.projects import get_project_or_404
from alsgit_api.storage import get_storage

bp = Blueprint(name="merges", import_name=__name__)


def _ancestors(head_id: int, name: str) -> CTE:
    start = select(Commit.id.label("commit_id")).where(Commit.id == head_id)
    walk = start.cte(name, recursive=True)
    step = select(CommitParent.parent_id).join(walk, CommitParent.commit_id == walk.c.commit_id)
    return walk.union(step)


def _find_merge_base(db_session: Session, ours_id: int, theirs_id: int) -> int | None:
    ours = _ancestors(ours_id, "ours_ancestors")
    theirs = _ancestors(theirs_id, "theirs_ancestors")
    stmt = select(func.max(ours.c.commit_id)).join(theirs, ours.c.commit_id == theirs.c.commit_id)
    return db_session.scalar(stmt)


def _load_tree(db_session: Session, project_id: int, commit_id: int) -> etree._ElementTree:
    row = find_path_and_hash(db_session, project_id, commit_id)
    if row is None:
        raise LookupError(f"commit {commit_id} has no file in project {project_id}")
    data = get_storage().load(project_id, row.hash)
    return load_als(io.BytesIO(data))


def _find_branch(db_session: Session, project_id: int, name: str) -> Branch | None:
    stmt = select(Branch).where(Branch.name == name, Branch.project_id == project_id)
    return db_session.scalar(stmt)


def _get_merge_or_404(db_session: Session, project_id: int, merge_id: int) -> Merge:
    stmt = select(Merge).where(Merge.id == merge_id, Merge.project_id == project_id)
    merge_row = db_session.scalar(stmt)
    if merge_row is None:
        abort(404)
    return merge_row


def _parse_resolutions(
    body: Any, conflicts: list[dict[str, Any]]
) -> tuple[list[dict[str, Any]], dict[tuple[str, int | str], str]]:
    if not isinstance(body, dict) or not isinstance(body.get("resolutions"), list):
        raise ValueError("body must be a JSON object with a resolutions list")
    known = {(conflict["kind"], conflict["key"]) for conflict in conflicts}
    resolutions_for_db = []
    resolutions_for_engine = {}
    for item in body["resolutions"]:
        if not isinstance(item, dict):
            raise ValueError("each resolution must be a JSON object")
        kind = item.get("kind")
        key = item.get("key")
        side = item.get("side")
        if not isinstance(kind, str):
            raise ValueError("kind must be a string")
        if isinstance(key, bool) or not isinstance(key, int | str):
            raise ValueError("key must be an integer or a string")
        if side not in ("ours", "theirs"):
            raise ValueError("side must be 'ours' or 'theirs'")
        if (kind, key) not in known:
            raise ValueError(f"no such conflict: ({kind!r}, {key!r})")
        if kind == "unmodeled" and side != "ours":
            raise ValueError("unmodeled conflicts can only be resolved 'ours'")
        if (kind, key) in resolutions_for_engine:
            raise ValueError(f"duplicate resolution: ({kind!r}, {key!r})")
        resolutions_for_engine[(kind, key)] = side
        resolutions_for_db.append({"kind": kind, "key": key, "side": side})
    return resolutions_for_db, resolutions_for_engine


def _conflicts_for_db(
    conflicts: tuple[Conflict, ...], tree: etree._ElementTree
) -> list[dict[str, Any]]:
    parameters = read_parameters(tree)
    tracks = read_tracks(tree)
    rows = []
    for conflict in conflicts:
        row = asdict(conflict)
        if conflict.kind == "parameter":
            parameter = parameters[conflict.key]
            track = "Main" if parameter.track_id is None else tracks[parameter.track_id].name
            row["label"] = f"{track}: {parameter.tag}"
            row["tag"] = parameter.tag
        rows.append(row)
    return rows


def _move_branch(db_session: Session, branch_id: int, expected_head: int, new_head: int) -> bool:
    stmt = (
        update(Branch)
        .where(Branch.id == branch_id, Branch.head_commit_id == expected_head)
        .values(head_commit_id=new_head)
    )
    return db_session.execute(stmt).rowcount == 1


def _write_merge_commit(
    db_session: Session, merge_row: Merge, tree: etree._ElementTree, author_id: int
) -> bool:
    project_id = merge_row.project_id
    data = dump_als(tree)
    blob_hash = content_hash(tree)
    get_storage().save(project_id, blob_hash, data)
    blob = get_or_create_blob(db_session, project_id, blob_hash, len(data))

    ours_file = find_path_and_hash(db_session, project_id, merge_row.ours_commit_id)
    if ours_file is None:
        raise LookupError(f"commit {merge_row.ours_commit_id} has no file")
    target = db_session.get_one(Branch, merge_row.target_branch_id)
    source = db_session.get_one(Branch, merge_row.source_branch_id)

    commit = Commit(
        project_id=project_id,
        author_id=author_id,
        message=f"Merge {source.name} into {target.name}",
    )
    db_session.add(commit)
    db_session.flush()
    db_session.add_all(
        [
            CommitParent(commit_id=commit.id, parent_id=merge_row.ours_commit_id, position=0),
            CommitParent(commit_id=commit.id, parent_id=merge_row.theirs_commit_id, position=1),
            CommitFile(commit_id=commit.id, path=ours_file.path, blob_id=blob.id),
        ]
    )

    if not _move_branch(db_session, target.id, merge_row.ours_commit_id, commit.id):
        return False
    merge_row.status = "done"
    merge_row.merge_commit_id = commit.id
    return True


@bp.post("/projects/<int:project_id>/merges")
@login_required
def start_merge(project_id):
    get_project_or_404(project_id)
    db_session = get_session()

    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        return {"error": "body must be a JSON object"}, 400
    target = body.get("target")
    source = body.get("source")
    if not isinstance(target, str) or not isinstance(source, str):
        return {"error": "target and source must be branch names"}, 400
    if not BRANCH_NAME.fullmatch(target) or not BRANCH_NAME.fullmatch(source):
        return {"error": "invalid branch name"}, 400
    if target == source:
        return {"error": "cannot merge a branch into itself"}, 400

    target_branch = _find_branch(db_session, project_id, target)
    source_branch = _find_branch(db_session, project_id, source)
    if target_branch is None or source_branch is None:
        return {"error": "branch not found"}, 404

    ours_id = target_branch.head_commit_id
    theirs_id = source_branch.head_commit_id
    base_id = _find_merge_base(db_session, ours_id, theirs_id)

    if base_id is None:
        return {"error": "branches have no common history"}, 409
    if base_id == theirs_id:
        return {"error": "nothing to merge"}, 400

    merge_row = Merge(
        project_id=project_id,
        base_commit_id=base_id,
        ours_commit_id=ours_id,
        theirs_commit_id=theirs_id,
        target_branch_id=target_branch.id,
        source_branch_id=source_branch.id,
        status="open",
        author_id=g.user.id,
    )
    db_session.add(merge_row)

    if base_id == ours_id:
        merge_row.status = "done"
        merge_row.merge_commit_id = theirs_id
        if not _move_branch(db_session, target_branch.id, ours_id, theirs_id):
            db_session.rollback()
            return {"error": "target branch has moved"}, 409
    else:
        base_tree = _load_tree(db_session, project_id, base_id)
        ours_tree = _load_tree(db_session, project_id, ours_id)
        theirs_tree = _load_tree(db_session, project_id, theirs_id)
        try:
            result = merge(base_tree, ours_tree, theirs_tree)
        except ValueError:
            db_session.rollback()
            return {"error": "merged set failed validation"}, 422
        merge_row.conflicts = _conflicts_for_db(result.conflicts, ours_tree)
        if result.tree is not None and not _write_merge_commit(
            db_session, merge_row, result.tree, g.user.id
        ):
            db_session.rollback()
            return {"error": "target branch has moved"}, 409

    db_session.commit()

    return {
        "id": merge_row.id,
        "status": merge_row.status,
        "base_id": merge_row.base_commit_id,
        "ours_id": merge_row.ours_commit_id,
        "theirs_id": merge_row.theirs_commit_id,
        "merge_commit_id": merge_row.merge_commit_id,
        "conflicts": merge_row.conflicts,
        "resolutions": merge_row.resolutions,
        "unresolved": len(merge_row.conflicts) - len(merge_row.resolutions),
    }, 201


@bp.get("/projects/<int:project_id>/merges/<int:merge_id>")
@login_required
def get_merge(project_id, merge_id):
    get_project_or_404(project_id)
    merge_row = _get_merge_or_404(get_session(), project_id, merge_id)
    return {
        "id": merge_row.id,
        "status": merge_row.status,
        "base_id": merge_row.base_commit_id,
        "ours_id": merge_row.ours_commit_id,
        "theirs_id": merge_row.theirs_commit_id,
        "merge_commit_id": merge_row.merge_commit_id,
        "conflicts": merge_row.conflicts,
        "resolutions": merge_row.resolutions,
        "unresolved": len(merge_row.conflicts) - len(merge_row.resolutions),
    }


@bp.put("/projects/<int:project_id>/merges/<int:merge_id>/resolutions")
@login_required
def resolve_merge(project_id, merge_id):
    get_project_or_404(project_id)
    db_session = get_session()
    merge_row = _get_merge_or_404(db_session, project_id, merge_id)
    if merge_row.status != "open":
        return {"error": "merge is not open"}, 409

    try:
        resolutions_for_db, resolutions_for_engine = _parse_resolutions(
            request.get_json(silent=True), merge_row.conflicts
        )
    except ValueError as error:
        return {"error": str(error)}, 400

    merge_row.resolutions = resolutions_for_db
    db_session.commit()

    unresolved = len(merge_row.conflicts) - len(resolutions_for_engine)
    if unresolved > 0:
        return {
            "id": merge_row.id,
            "status": merge_row.status,
            "base_id": merge_row.base_commit_id,
            "ours_id": merge_row.ours_commit_id,
            "theirs_id": merge_row.theirs_commit_id,
            "merge_commit_id": merge_row.merge_commit_id,
            "conflicts": merge_row.conflicts,
            "resolutions": resolutions_for_db,
            "unresolved": unresolved,
        }

    base_tree = _load_tree(db_session, project_id, merge_row.base_commit_id)
    ours_tree = _load_tree(db_session, project_id, merge_row.ours_commit_id)
    theirs_tree = _load_tree(db_session, project_id, merge_row.theirs_commit_id)
    try:
        result = merge(base_tree, ours_tree, theirs_tree, resolutions_for_engine)
    except ValueError:
        return {"error": "merged set failed validation"}, 422

    if result.tree is None:
        raise RuntimeError(f"merge {merge_id} has every conflict resolved but no tree")

    if not _write_merge_commit(db_session, merge_row, result.tree, g.user.id):
        db_session.rollback()
        stale_stmt = (
            update(Merge).where(Merge.id == merge_id, Merge.status == "open").values(status="stale")
        )
        db_session.execute(stale_stmt)
        db_session.commit()
        return {"error": "target branch has moved; start a new merge"}, 409

    db_session.commit()

    return {
        "id": merge_row.id,
        "status": merge_row.status,
        "base_id": merge_row.base_commit_id,
        "ours_id": merge_row.ours_commit_id,
        "theirs_id": merge_row.theirs_commit_id,
        "merge_commit_id": merge_row.merge_commit_id,
        "conflicts": merge_row.conflicts,
        "resolutions": resolutions_for_db,
        "unresolved": 0,
    }
