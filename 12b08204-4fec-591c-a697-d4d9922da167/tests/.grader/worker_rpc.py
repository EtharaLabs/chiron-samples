"""Request/observation exchange; the worker does not receive grading decisions."""

from __future__ import annotations

import json
import socket
from base64 import b64decode, b64encode
from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum
from time import monotonic
from typing import Final

from worker_wire import Frame, Kind, receive, send

type Value = None | bool | int | float | str | list[Value] | dict[str, Value]


class Op(StrEnum):
    RUN = "run"
    DB_START = "db-start"
    DB_CREATE = "db-create"
    DB_DESCRIBE = "db-describe"
    DB_RESTORE = "db-restore"
    SERVER_START = "server-start"
    SERVER_STOP = "server-stop"
    HTTP = "http"
    DONE = "done"


class ProtocolError(Exception):
    pass


class OperationError(Exception):
    pass


@dataclass(frozen=True, slots=True)
class Call:
    op: Op
    value: Value = None


_MAX_IDLE_SECONDS: Final = 950


def read_value(channel: socket.socket, kind: Kind, deadline: float) -> Value:
    frame = receive(channel, deadline)
    if frame.kind is not kind:
        raise ProtocolError(f"expected {kind.name} frame")
    try:
        return json.loads(frame.payload)
    except (ValueError, RecursionError) as exc:
        raise ProtocolError("invalid JSON frame") from exc


def write_value(channel: socket.socket, kind: Kind, payload: Value, deadline: float) -> None:
    send(channel, Frame(kind, json.dumps(payload, ensure_ascii=False, allow_nan=False).encode()), deadline)


def as_text(value: Value) -> str:
    if not isinstance(value, str):
        raise ProtocolError("expected text")
    return value


def as_list(value: Value) -> list[Value]:
    if not isinstance(value, list):
        raise ProtocolError("expected array")
    return value


def as_map(value: Value, fields: set[str]) -> dict[str, Value]:
    if not isinstance(value, dict) or value.keys() != fields:
        raise ProtocolError("invalid object fields")
    return value


def pack_body(body: bytes | None) -> str | None:
    return None if body is None else b64encode(body).decode("ascii")


def unpack_body(value: Value) -> bytes | None:
    return None if value is None else b64decode(as_text(value), validate=True)


def invoke(channel: socket.socket, call: Call, seconds: float) -> Value:
    deadline = monotonic() + seconds
    write_value(channel, Kind.COMMAND, [call.op.value, call.value], deadline)
    response = as_list(read_value(channel, Kind.OBSERVATION, deadline))
    match response:
        case [True, value]:
            return value
        case [False, str(problem)]:
            raise OperationError(problem)
        case _:
            raise ProtocolError("invalid observation envelope")


def serve(channel: socket.socket, dispatch: Callable[[Call], Value]) -> None:
    while True:
        request = as_list(read_value(channel, Kind.COMMAND, monotonic() + _MAX_IDLE_SECONDS))
        if len(request) != 2:
            raise ProtocolError("invalid command envelope")
        try:
            op = Op(as_text(request[0]))
        except ValueError as exc:
            raise ProtocolError("unexpected operation") from exc
        try:
            response: Value = [True, dispatch(Call(op, request[1]))]
        except OperationError as exc:
            response = [False, str(exc)]
        write_value(channel, Kind.OBSERVATION, response, monotonic() + 15)
        if op is Op.DONE:
            return
