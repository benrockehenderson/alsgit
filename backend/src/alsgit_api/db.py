from flask import current_app, g
from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker


class Base(DeclarativeBase):
    pass


def init_db(app):
    engine = create_engine(app.config["DATABASE_URL"])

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
