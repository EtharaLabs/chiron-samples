"""Database engine and session management."""

from contextvars import ContextVar

import sqlalchemy as sa
from fastapi import Depends
from sqlalchemy import orm as so
from sqlalchemy.pool import StaticPool

from api.config import settings


class Model(so.DeclarativeBase):
    @classmethod
    def select(cls):
        return sa.select(cls)

    @classmethod
    def delete(cls):
        return sa.delete(cls)


class Database:
    """Holds the engine and the session factory for the application."""

    def __init__(self):
        self.engine = None
        self.Session = None
        self._scoped_session = None

    def init(self, url=None, engine_options=None):
        url = url if url is not None else settings.DATABASE_URL
        options = dict(engine_options if engine_options is not None
                       else settings.ENGINE_OPTIONS)
        if url in ('sqlite://', 'sqlite:///:memory:'):
            # an in-memory database must be shared by all the threads that
            # take part in a request, so a single connection is used
            options.setdefault('poolclass', StaticPool)
            options.setdefault('connect_args', {'check_same_thread': False})
        self.engine = sa.create_engine(url, **options)
        self.Session = so.sessionmaker(bind=self.engine)
        self._scoped_session = so.scoped_session(self.Session)
        return self.engine

    @property
    def session(self):
        """A session for use outside of a request, such as in the command
        line utilities and the tests."""
        if self._scoped_session is None:  # pragma: no cover
            self.init()
        return self._scoped_session()

    def remove_session(self):
        if self._scoped_session is not None:
            self._scoped_session.remove()

    def create_all(self):
        from api import models  # noqa: F401
        Model.metadata.create_all(self.engine)

    def drop_all(self):
        from api import models  # noqa: F401
        Model.metadata.drop_all(self.engine)


db = Database()

# Request scoped state. The dictionary is created while the request's session
# is created, and is then filled in by the authentication dependencies. It
# allows the request body validators to reach the database session and the
# authenticated user.
request_state = ContextVar('request_state')


def current_state():
    try:
        return request_state.get()
    except LookupError:
        return {}


async def new_request_state():
    """Start the request scoped state.

    This runs in the task of the request, so that the state can also be
    reached from the request body validators.
    """
    state = {'session': None, 'user': None}
    request_state.set(state)
    return state


def get_session(state: dict = Depends(new_request_state)):
    """Provide a database session for the duration of a request."""
    session = db.Session()
    state['session'] = session
    try:
        yield session
    finally:
        session.close()
