"""Shared JSON encoding for every API response the application sends.

:class:`ArgusJSONResponse` is the response class the whole API returns, so a
handler never has to serialise anything itself: it returns plain Python objects
(models, UUIDs, datetimes, Cassandra maps) and the encoding happens in one
place.
"""
from collections.abc import Mapping
import dataclasses
import datetime as datetime_module
from datetime import date, datetime
from decimal import Decimal
import logging
import json
from json.encoder import JSONEncoder
from typing import Any
from uuid import UUID

from pydantic import BaseModel
from cassandra.util import OrderedMapSerializedKey
from starlette.responses import JSONResponse


LOGGER = logging.getLogger(__name__)

_WEEKDAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
_MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun",
           "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


def http_date(value: date) -> str:
    """Format a bare ``date`` as an RFC 1123 timestamp (``Wdy, DD Mon YYYY ...``)."""
    if not isinstance(value, datetime):
        value = datetime(value.year, value.month, value.day, tzinfo=datetime_module.UTC)
    elif value.tzinfo is not None:
        value = value.astimezone(datetime_module.UTC)
    return "%s, %02d %s %04d %02d:%02d:%02d GMT" % (
        _WEEKDAYS[value.weekday()], value.day, _MONTHS[value.month - 1],
        value.year, value.hour, value.minute, value.second,
    )


class ArgusJSONEncoder(JSONEncoder):
    def default(self, o):
        match o:
            case UUID():
                return str(o)
            case BaseModel():
                return o.model_dump()
            case datetime():
                return o.strftime("%Y-%m-%dT%H:%M:%S.%fZ")[:-4] + "Z"  # Include milliseconds, trim to 3 decimal places
            case bytes():
                return o.decode("utf-8", errors="replace")
            case _:
                return super().default(o)


def process_nested_dicts(o: dict) -> dict:
    for k, v in o.items():
        if isinstance(v, Mapping):
            o[k] = {str(key): val for key, val in v.items()}
    return o


def argus_json_default(o: Any) -> Any:
    """Turn a value the stdlib encoder rejects into something it accepts."""
    match o:
        case UUID():
            return str(o)
        case OrderedMapSerializedKey():
            return {str(k): v for k, v in o.items()}
        case BaseModel():
            o = {str(k): v for k, v in o.model_dump().items()}
            o = process_nested_dicts(o)
            return o
        case dict():
            return {str(k): v for k, v in o.items()}
        case datetime():
            return o.strftime("%Y-%m-%dT%H:%M:%S.%fZ")[:-4] + "Z"  # Include milliseconds, trim to 3 decimal places
        case bytes():
            return o.decode("utf-8", errors="replace")
        case date():
            return http_date(o)
        case Decimal():
            return str(o)
        case _ if dataclasses.is_dataclass(o) and not isinstance(o, type):
            return dataclasses.asdict(o)
        case _ if hasattr(o, "__html__"):
            return str(o.__html__())
        case _:
            raise TypeError(f"Object of type {type(o).__name__} is not JSON serializable")


def argus_json_dumps(obj: Any, **kwargs) -> str:
    """Serialise ``obj`` with the application's encoder settings."""
    kwargs.setdefault("default", argus_json_default)
    kwargs.setdefault("ensure_ascii", True)
    kwargs.setdefault("sort_keys", True)
    return json.dumps(obj, **kwargs)


class ArgusJSONResponse(JSONResponse):
    """The response class for every JSON endpoint in the application."""

    media_type = "application/json"

    def render(self, content: Any) -> bytes:
        return f"{argus_json_dumps(content, separators=(',', ':'))}\n".encode("utf-8")
