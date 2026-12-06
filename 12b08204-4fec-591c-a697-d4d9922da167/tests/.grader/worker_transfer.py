from __future__ import annotations

from hashlib import sha256
from pathlib import Path
from socket import socket
from struct import Struct
from typing import Final

from worker_snapshot import MAX_SNAPSHOT_BYTES, freeze, unpack
from worker_wire import Frame, Kind, receive, send

_OFFER: Final = Struct("!I32s")
_CHUNK: Final = 1 << 20


class TransferError(Exception):
    def __init__(self, problem: str) -> None:
        super().__init__(f"worker snapshot transfer: {problem}")


def send_snapshot(channel: socket, source: Path, deadline: float) -> str:
    """Send the frozen source over an authenticated connection and require an install receipt."""
    snapshot = freeze(source)
    digest = sha256(snapshot).digest()
    send(channel, Frame(Kind.COMMAND, _OFFER.pack(len(snapshot), digest)), deadline)
    for offset in range(0, len(snapshot), _CHUNK):
        send(channel, Frame(Kind.INPUT, snapshot[offset : offset + _CHUNK]), deadline)
    if receive(channel, deadline) != Frame(Kind.OBSERVATION, digest):
        raise TransferError("install receipt does not match the source digest")
    return digest.hex()


def receive_snapshot(channel: socket, destination: Path, deadline: float) -> str:
    """Install no files until the length and digest of every received byte are verified."""
    offer = receive(channel, deadline)
    if offer.kind is not Kind.COMMAND or len(offer.payload) != _OFFER.size:
        raise TransferError("expected a snapshot offer")
    size, expected = _OFFER.unpack(offer.payload)
    if not 0 < size <= MAX_SNAPSHOT_BYTES:
        raise TransferError("declared source length is out of bounds")
    snapshot = bytearray()
    digest = sha256()
    while len(snapshot) < size:
        frame = receive(channel, deadline)
        expected_length = min(_CHUNK, size - len(snapshot))
        if frame.kind is not Kind.INPUT or len(frame.payload) != expected_length:
            raise TransferError("invalid source frame kind or length")
        snapshot.extend(frame.payload)
        digest.update(frame.payload)
    actual = digest.digest()
    if actual != expected:
        raise TransferError("source digest did not match the offer")
    unpack(bytes(snapshot), destination)
    send(channel, Frame(Kind.OBSERVATION, actual), deadline)
    return actual.hex()
