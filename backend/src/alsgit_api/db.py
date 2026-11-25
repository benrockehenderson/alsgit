import json

import boto3
from flask import current_app, g
from sqlalchemy import Engine, create_engine, event
from sqlalchemy.orm import DeclarativeBase, sessionmaker


class Base(DeclarativeBase):
    pass


def make_engine(url: str, secret_arn: str | None = None, **kwargs) -> Engine:
    engine = create_engine(url, **kwargs)
    if secret_arn is None:
        return engine

    secrets = boto3.client("secretsmanager")

    @event.listens_for(engine, "do_connect")
    def use_current_password(dialect, conn_rec, cargs, cparams):
        secret = secrets.get_secret_value(SecretId=secret_arn)
        #cparams is the dict of settings sqlalc is about to connect with
        cparams["password"] = json.loads(secret["SecretString"])["password"] 

    return engine


def init_db(app):
    engine = make_engine(app.config["DATABASE_URL"], app.config.get("DB_SECRET_ARN"))

    make_session = sessionmaker(bind=engine)
    app.teardown_appcontext(close_session)

    app.extensions["db_sessions"] = make_session


def close_session(exception):
    session = g.pop("db_session", None)
    if session is not None:
        session.close()


def get_session():
    if "db_session" not in g:
        g.db_session = current_app.extensions["db_sessions"]()
    return g.db_session
