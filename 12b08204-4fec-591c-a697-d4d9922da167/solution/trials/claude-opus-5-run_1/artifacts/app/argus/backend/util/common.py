import base64
from itertools import islice
import logging
import os
from typing import Callable, Iterable, TypeVar
from uuid import UUID

from starlette.requests import Request

from argus.backend.context import get_current_user
from argus.backend.models.web import User

T = TypeVar('T')

LOGGER = logging.getLogger(__name__)


def first(iterable, value, key: Callable = None, predicate: Callable = None):
    for elem in iterable:
        if predicate and predicate(elem, value):
            return elem
        elif key and key(elem) == value:
            return elem
        elif elem == value:
            return elem
    return None


def chunk(iterable: Iterable[T], slice_size=90) -> list[list[T]]:
    it = iter(iterable)
    return iter(lambda: list(islice(it, slice_size)), [])


def check_scheduled_test(test, group, testname):
    return testname in (f"{group}/{test}", test)


def strip_html_tags(text: str):
    return text.replace("<", "&lt;").replace(">", "&gt;")


def convert_str_list_to_uuid(lst: list[str]) -> list[UUID]:
    return [UUID(s) for s in lst]


def current_user() -> User:
    """The user behind the request currently being served."""
    return get_current_user()


async def optional_payload(client_request: Request) -> dict | None:
    """The JSON body of ``client_request``, or ``None`` if it did not send one.

    For the handful of endpoints whose body is genuinely optional: anything
    that is not a well-formed JSON body simply reads as "no body", so a client
    that posts nothing at all is answered the same way it always was.
    """
    mimetype = (client_request.headers.get("content-type") or "").split(";", 1)[0].strip().lower()
    if mimetype != "application/json" and not (
        mimetype.startswith("application/") and mimetype.endswith("+json")
    ):
        return None
    try:
        return await client_request.json()
    except ValueError:
        return None


def gen_pass() -> str:
    return base64.encodebytes(os.urandom(48)).decode("ascii").strip()


def get_build_number(build_job_url: str) -> int | None:
    build_number = build_job_url.rstrip("/").split("/")[-1] if build_job_url else -1
    if build_number:
        try:
            return int(build_number)
        except ValueError:
            LOGGER.error("Error parsing build number from %s: got %s as build_number", build_job_url, build_number)
    return None


def check_version(filter_string: str, version: str) -> bool:
    if not version:
        return False
    if version.startswith(filter_string):
        return True

    return False
