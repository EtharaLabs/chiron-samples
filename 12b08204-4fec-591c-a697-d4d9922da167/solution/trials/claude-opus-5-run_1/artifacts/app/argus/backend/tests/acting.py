"""The user the tests are acting as.

The application resolves its caller once per request, before routing, from the
token or the session. Tests mostly care about *who* is calling rather than how
that was proved, so they assign to :data:`acting` and the fixture that stands
in for the resolver hands that user to the request.

Assigning also publishes the user to the running context, so a test that calls
a service directly -- without going through a request -- sees the same caller
the endpoints would.
"""
from __future__ import annotations

from typing import TYPE_CHECKING, Optional

from argus.backend.context import set_current_user

if TYPE_CHECKING:
    from argus.backend.models.web import User


class ActingUser:
    """A mutable holder for the caller the tests are impersonating."""

    def __init__(self) -> None:
        self._user: Optional["User"] = None

    @property
    def user(self) -> Optional["User"]:
        return self._user

    @user.setter
    def user(self, value: Optional["User"]) -> None:
        self._user = value
        set_current_user(value)


#: The single holder every test shares.
acting = ActingUser()
