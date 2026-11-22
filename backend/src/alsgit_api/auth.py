import functools

from flask import Blueprint, g, request, session
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from werkzeug.security import check_password_hash, generate_password_hash

from alsgit_api.db import get_session
from alsgit_api.models import User

bp = Blueprint(name="auth", import_name=__name__, url_prefix="/auth")


def _read_credentials() -> tuple[str, str] | None:
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return None

    email = data.get("email")
    password = data.get("password")
    if not isinstance(email, str) or not isinstance(password, str):
        return None

    email = email.strip().lower()
    if not email or not password:
        return None

    return email, password


def login_required(view):

    @functools.wraps(view)
    def wrapper(*args, **kwargs):
        user_id = session.get("user_id")

        if user_id is None:
            return {"error": "login required"}, 401

        db_session = get_session()

        user = db_session.get(User, user_id)

        if user is None:
            return {"error": "login required"}, 401
        g.user = user

        return view(*args, **kwargs)

    return wrapper


@bp.get("/me")
@login_required
def me():
    return {"user_id": g.user.id, "email": g.user.email}


@bp.post("/register")
def register():
    credentials = _read_credentials()
    if credentials is None:
        return {"error": "email and password are required"}, 400
    email, password = credentials

    user = User(email=email, password_hash=generate_password_hash(password))
    db_session = get_session()
    db_session.add(user)
    try:
        db_session.commit()
    except IntegrityError:
        db_session.rollback()
        return {"error": "user already exists"}, 409

    return {"user_id": user.id, "email": email}, 201


@bp.post("/login")
def login():
    credentials = _read_credentials()
    if credentials is None:
        return {"error": "email and password are required"}, 400
    email, password = credentials

    db_session = get_session()
    user = db_session.scalar(select(User).where(User.email == email))
    if user is None or not check_password_hash(user.password_hash, password):
        return {"error": "invalid email or password"}, 401

    session.clear()
    session["user_id"] = user.id

    return {"user_id": user.id, "email": email}, 200


@bp.post("/logout")
def logout():
    session.clear()
    return "", 204
