from __future__ import annotations

import socket
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from time import monotonic
from typing import Final

from client import Exchange, Request
from worker_rpc import Call, Op, OperationError, ProtocolError, Value, as_list, as_map, as_text, invoke, pack_body, write_value
from worker_transfer import send_snapshot
from worker_wire import Kind, accept_worker

RENDEZVOUS: Final = Path("/tmp/argus-verifier.sock")
_SUPPORT: Final = ("client.py", "probe.py", "rig.py", "worker_guard.py", "worker_process.py",
                   "worker_rpc.py", "worker_snapshot.py", "worker_supervisor.py",
                   "worker_transfer.py", "worker_wire.py")


class Remote:
    def __init__(self, channel: socket.socket) -> None:
        self.channel = channel

    def call(self, op: Op, value: Value = None, seconds: float = 90) -> Value:
        return invoke(self.channel, Call(op, value), seconds)

    def exchange(self, request: Request) -> Exchange:
        payload: Value = [request.method, request.target, pack_body(request.body),
                          [[name, value] for name, value in request.headers]]
        try:
            response = self.call(Op.HTTP, payload)
        except OperationError as exc:
            raise OSError(str(exc)) from exc
        parsed = as_map(response, {"status", "headers", "body", "body_sha256", "seconds"})
        status, seconds = parsed["status"], parsed["seconds"]
        if type(status) is not int or not 100 <= status <= 599 or not isinstance(seconds, (int, float)) or isinstance(seconds, bool):
            raise ProtocolError("invalid HTTP observation")
        headers: list[list[str]] = []
        for item in as_list(parsed["headers"]):
            pair = as_list(item)
            if len(pair) != 2:
                raise ProtocolError("invalid HTTP header pair")
            headers.append([as_text(pair[0]), as_text(pair[1])])
        return {"status": status, "headers": headers, "body": as_text(parsed["body"]),
                "body_sha256": as_text(parsed["body_sha256"]), "seconds": float(seconds)}


@contextmanager
def remote_session(source: Path) -> Iterator[Remote]:
    support_root = Path(__file__).resolve().parent
    support: dict[str, Value] = {name: (support_root / name).read_text(encoding="utf-8") for name in _SUPPORT}
    with accept_worker(RENDEZVOUS, 1000, monotonic() + 90) as channel:
        write_value(channel, Kind.INPUT, support, monotonic() + 15)
        send_snapshot(channel, source, monotonic() + 180)
        worker = Remote(channel)
        yield worker
        worker.call(Op.DONE)
