"""Authentication dependencies.

The routes that need authentication reuse ``basic_auth`` or ``token_auth``,
which play the role that the Flask-HTTPAuth objects of the original
application played.
"""

import base64
import binascii
from typing import Annotated, Optional

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from api.config import settings
from api.db import get_session, new_request_state
from api.errors import APIError
from api.models import User

BASIC_AUTH_HEADER = {'WWW-Authenticate': 'Form'}
TOKEN_AUTH_HEADER = {'WWW-Authenticate': 'Bearer realm="Authentication '
                                         'Required"'}


def _basic_credentials(request: Request):
    """The username and password of an HTTP Basic ``Authorization`` header."""
    header = request.headers.get('Authorization')
    if not header:
        return '', ''
    try:
        scheme, credentials = header.split(None, 1)
    except ValueError:
        return '', ''
    if scheme.lower() != 'basic':
        return '', ''
    try:
        decoded = base64.b64decode(credentials).decode('utf-8')
    except (binascii.Error, ValueError, UnicodeDecodeError):
        return '', ''
    username, separator, password = decoded.partition(':')
    if not separator:
        return '', ''
    return username, password


def _access_token(request: Request):
    """The token of an HTTP Bearer ``Authorization`` header."""
    header = request.headers.get('Authorization')
    if not header:
        return ''
    try:
        scheme, token = header.split(None, 1)
    except ValueError:
        return ''
    if scheme.lower() != 'bearer':
        return ''
    return token


def verify_password(session, username, password):
    if username and password:
        user = session.scalar(User.select().filter_by(username=username))
        if user is None:
            user = session.scalar(User.select().filter_by(email=username))
        if user and user.verify_password(password):
            return user


def verify_token(session, access_token):
    if settings.DISABLE_AUTH:
        user = session.get(User, 1)
        user.ping()
        return user
    if access_token:
        return User.verify_access_token(session, access_token)


def basic_auth(request: Request, session: Session = Depends(get_session),
               state: dict = Depends(new_request_state)) -> User:
    """Authenticate a user with a username and password."""
    username, password = _basic_credentials(request)
    user = verify_password(session, username, password)
    if user is None:
        raise APIError(401, headers=BASIC_AUTH_HEADER)
    state['user'] = user
    return user


def token_auth(request: Request, session: Session = Depends(get_session),
               state: dict = Depends(new_request_state)) -> User:
    """Authenticate a user with an access token."""
    user = verify_token(session, _access_token(request))
    if user is None:
        raise APIError(401, headers=TOKEN_AUTH_HEADER)
    state['user'] = user
    return user


BasicAuthUser = Annotated[User, Depends(basic_auth)]
TokenAuthUser = Annotated[User, Depends(token_auth)]
CurrentSession = Annotated[Session, Depends(get_session)]
OptionalUser = Optional[User]
