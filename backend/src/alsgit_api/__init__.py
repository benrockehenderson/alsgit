import os

from flask import Flask

from alsgit_api import auth, commits, db, health, merges, projects, storage


def create_app(test_config: dict | None = None) -> Flask:
    app = Flask(__name__)
    app.config.from_mapping(
        SECRET_KEY=os.environ.get("SECRET_KEY"),
        DATABASE_URL=os.environ.get("DATABASE_URL"),
        DB_SECRET_ARN=os.environ.get("DB_SECRET_ARN"),
        STORAGE_DIR=os.environ.get("STORAGE_DIR"),
        STORAGE_BACKEND=os.environ.get("STORAGE_BACKEND", "local"),
        S3_BUCKET=os.environ.get("S3_BUCKET"),
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=os.environ.get("SESSION_COOKIE_SECURE") == "1",
        MAX_CONTENT_LENGTH=25 * 1024 * 1024,
        MAX_XML_BYTES=100 * 1024 * 1024,
    )
    if test_config is not None:
        app.config.update(test_config)

    if not app.config["SECRET_KEY"]:
        raise RuntimeError("SECRET_KEY is not set")
    backend = app.config["STORAGE_BACKEND"]
    if backend not in ("local", "s3"):
        raise RuntimeError(f"STORAGE_BACKEND must be 'local' or 's3', got {backend!r}")
    if backend == "local" and not app.config["STORAGE_DIR"]:
        raise RuntimeError("STORAGE_DIR is not set")
    if backend == "s3" and not app.config["S3_BUCKET"]:
        raise RuntimeError("S3_BUCKET is not set")

    db.init_db(app)
    storage.init_storage(app)
    app.register_blueprint(health.bp)
    app.register_blueprint(auth.bp)
    app.register_blueprint(projects.bp)
    app.register_blueprint(commits.bp)
    app.register_blueprint(merges.bp)
    app.register_error_handler(404, not_found)
    app.register_error_handler(413, too_large)
    return app


def not_found(error):
    return {"error": "not found"}, 404


def too_large(error):
    return {"error": "request too large"}, 413
