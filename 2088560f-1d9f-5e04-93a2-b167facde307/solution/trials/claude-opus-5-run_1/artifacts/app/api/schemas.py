"""The request bodies and query string arguments of the API, declared as
pydantic models.

The fields that are optional but that may not be null are declared with a
``None`` default instead of an optional type, so that a field that is sent
with a null value is reported as an error, as the original application did.
"""

from datetime import datetime
from typing import Annotated, Optional

from pydantic import AfterValidator, BaseModel, BeforeValidator, ConfigDict, \
    model_validator

from api.db import current_state
from api.models import User
from api.validation import email, length, to_datetime, to_integer, validators


def _current_user():
    return current_state().get('user')


def _session():
    return current_state().get('session')


def _validate_username(value):
    """The checks that the original made on a username once its length was
    found to be acceptable."""
    if not value[0].isalpha():
        raise ValueError('Username must start with a letter')
    user = _current_user()
    old_username = user.username if user else None
    session = _session()
    if session is not None and value != old_username and \
            session.scalar(User.select().filter_by(username=value)):
        raise ValueError('Use a different username.')
    return value


def _validate_email(value):
    user = _current_user()
    old_email = user.email if user else None
    session = _session()
    if session is not None and value != old_email and \
            session.scalar(User.select().filter_by(email=value)):
        raise ValueError('Use a different email.')
    return value


def _validate_old_password(value):
    user = _current_user()
    if user is None or not user.verify_password(value):
        raise ValueError('Password is incorrect')
    return value


Username = Annotated[str, AfterValidator(validators(length(min=3, max=64))),
                     AfterValidator(_validate_username)]
UserEmail = Annotated[str, AfterValidator(validators(length(max=120), email)),
                      AfterValidator(_validate_email)]
Password = Annotated[str, AfterValidator(validators(length(min=3)))]
OldPassword = Annotated[str, AfterValidator(validators(length(min=3))),
                        AfterValidator(_validate_old_password)]
AboutMe = Annotated[Optional[str], AfterValidator(validators(length(max=140)))]
PostText = Annotated[str, AfterValidator(validators(length(min=1, max=280)))]
EmailAddress = Annotated[str, AfterValidator(
    validators(length(max=120), email))]
Integer = Annotated[int, BeforeValidator(to_integer)]
DateTime = Annotated[datetime, BeforeValidator(to_datetime)]


class RequestSchema(BaseModel):
    """Base class for the request bodies, which reject unknown fields."""

    model_config = ConfigDict(extra='forbid')

    def fields_sent(self):
        """The fields that the client actually sent."""
        return {name: getattr(self, name) for name in self.model_fields_set}


class QuerySchema(BaseModel):
    """Base class for the query string arguments, which ignore arguments
    that are not part of the schema."""

    model_config = ConfigDict(extra='ignore')


class PaginationSchema(QuerySchema):
    limit: Integer = None
    offset: Integer = None

    @model_validator(mode='after')
    def validate_schema(self):
        if self.offset is not None and \
                getattr(self, 'after', None) is not None:
            raise ValueError('Cannot specify both offset and after')
        return self


class DateTimePaginationSchema(PaginationSchema):
    after: DateTime = None


class StringPaginationSchema(PaginationSchema):
    after: str = None


class UserSchema(RequestSchema):
    username: Username
    email: UserEmail
    password: Password
    about_me: AboutMe = None


class UpdateUserSchema(RequestSchema):
    username: Username = None
    email: UserEmail = None
    password: Password = None
    about_me: AboutMe = None
    old_password: OldPassword = None


class PostSchema(RequestSchema):
    text: PostText


class UpdatePostSchema(RequestSchema):
    text: PostText = None


class TokenSchema(RequestSchema):
    access_token: str
    refresh_token: str = None


class PasswordResetRequestSchema(RequestSchema):
    email: EmailAddress


class PasswordResetSchema(RequestSchema):
    token: str
    new_password: Password


class OAuth2Schema(RequestSchema):
    code: str
    state: str
