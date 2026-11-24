from flask import Blueprint, abort, g, request
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from alsgit_api.auth import login_required
from alsgit_api.db import get_session
from alsgit_api.models import Project, ProjectMember, User

bp = Blueprint(name="projects", import_name=__name__, url_prefix="/projects")


@bp.post("")
@login_required
def create_project():
    data = request.get_json(silent=True)
    name = data.get("name") if isinstance(data, dict) else None
    if not isinstance(name, str) or not name.strip():
        return {"error": "name is required"}, 400
    name = name.strip()

    db_session = get_session()
    project = Project(name=name, owner_id=g.user.id)
    db_session.add(project)
    db_session.flush()
    db_session.add(ProjectMember(project_id=project.id, user_id=g.user.id))
    db_session.commit()

    return {"id": project.id, "name": project.name}, 201


@bp.get("")
@login_required
def list_projects():
    stmt = (
        select(Project)
        .join(ProjectMember, Project.id == ProjectMember.project_id)
        .where(ProjectMember.user_id == g.user.id)
        .order_by(Project.id)
    )
    projects = get_session().scalars(stmt).all()
    return {"projects": [{"id": project.id, "name": project.name} for project in projects]}


@bp.get("/<int:project_id>")
@login_required
def get_project(project_id):
    project = get_project_or_404(project_id)
    return {"id": project.id, "name": project.name}


@bp.post("/<int:project_id>/members")
@login_required
def add_member(project_id):
    get_project_or_404(project_id)

    data = request.get_json(silent=True)
    email = data.get("email") if isinstance(data, dict) else None
    if not isinstance(email, str) or not email.strip():
        return {"error": "email is required"}, 400
    email = email.strip().lower()

    db_session = get_session()
    user = db_session.scalar(select(User).where(User.email == email))
    if user is None:
        return {"error": "user not found"}, 404

    db_session.add(ProjectMember(project_id=project_id, user_id=user.id))
    try:
        db_session.commit()
    except IntegrityError:
        db_session.rollback()
        return {"error": "already a member"}, 409

    return {"project_id": project_id, "user_id": user.id, "email": user.email}, 201


def get_project_or_404(project_id):
    db_session = get_session()
    row = db_session.get(ProjectMember, (project_id, g.user.id))
    if row is None:
        abort(404)  # says nothing about the project
    return db_session.get(Project, project_id)
