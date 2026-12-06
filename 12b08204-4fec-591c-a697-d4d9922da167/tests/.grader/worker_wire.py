"""Bounded framing on the verifier's one-shot worker connection."""

from __future__ import annotations

import os
import socket
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from enum import IntEnum, StrEnum
from pathlib import Path
from struct import Struct
from time import monotonic
from typing import Final


class Kind(IntEnum):
    COMMAND = 1
    INPUT = 2
    OBSERVATION = 3


class Refusal(StrEnum):
    DEADLINE = "worker wire deadline expired"
    TRUNCATED = "worker wire closed mid-frame"
    VERSION = "worker wire version mismatch"
    KIND = "worker wire frame kind is unknown"
    SIZE = "worker wire frame exceeds its kind limit"
    PEER = "worker wire peer has the wrong UID"


class WireError(Exception):
    def __init__(self, reason: Refusal) -> None:
        super().__init__(reason.value)
        self.reason = reason


@dataclass(frozen=True, slots=True)
class Frame:
    kind: Kind
    payload: bytes


_MAGIC: Final = b"ARG1"
_HEADER: Final = Struct("!4sBI")
_PEER: Final = Struct("@iII")
_LIMITS: Final = {Kind.COMMAND: 1 << 20, Kind.INPUT: 8 << 20, Kind.OBSERVATION: 16 << 20}


def _bound(channel: socket.socket, deadline: float) -> None:
    remaining = deadline - monotonic()
    if remaining <= 0:
        raise WireError(Refusal.DEADLINE)
    channel.settimeout(remaining)


def _read(channel: socket.socket, size: int, deadline: float) -> bytes:
    data = bytearray(size)
    with memoryview(data) as view:
        offset = 0
        while offset < size:
            _bound(channel, deadline)
            count = channel.recv_into(view[offset:])
            if not count:
                raise WireError(Refusal.TRUNCATED)
            offset += count
    return bytes(data)


def receive(channel: socket.socket, deadline: float) -> Frame:
    magic, raw_kind, size = _HEADER.unpack(_read(channel, _HEADER.size, deadline))
    if magic != _MAGIC:
        raise WireError(Refusal.VERSION)
    try:
        kind = Kind(raw_kind)
    except ValueError as exc:
        raise WireError(Refusal.KIND) from exc
    if size > _LIMITS[kind]:
        raise WireError(Refusal.SIZE)
    return Frame(kind, _read(channel, size, deadline))


def send(channel: socket.socket, frame: Frame, deadline: float) -> None:
    if len(frame.payload) > _LIMITS[frame.kind]:
        raise WireError(Refusal.SIZE)
    _bound(channel, deadline)
    channel.sendall(_HEADER.pack(_MAGIC, frame.kind, len(frame.payload)))
    _bound(channel, deadline)
    channel.sendall(frame.payload)


def require_peer(channel: socket.socket, uid: int) -> None:
    _, actual, _ = _PEER.unpack(
        channel.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, _PEER.size)
    )
    if actual != uid:
        raise WireError(Refusal.PEER)


@contextmanager
def accept_worker(path: Path, uid: int, deadline: float) -> Iterator[socket.socket]:
    """Close and unlink the rendezvous before sending the submission to the worker."""
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as listener:
        listener.bind(os.fspath(path))
        try:
            path.chmod(0o666)
            listener.listen(1)
            _bound(listener, deadline)
            channel, _ = listener.accept()
        finally:
            path.unlink()
    with channel:
        require_peer(channel, uid)
        yield channel
