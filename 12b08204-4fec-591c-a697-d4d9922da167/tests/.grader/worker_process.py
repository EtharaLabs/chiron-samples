from __future__ import annotations

import json
import os
import selectors
import signal
import subprocess
import sys
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from time import monotonic
from typing import Final

_OUTPUT_BYTES: Final = 8 << 20
_LAUNCH: Final = """
import json
import os
import sys
from pathlib import Path

support, workspace, receipt, env, runtime, *argv = sys.argv[1:]
sys.path.insert(0, support)
from worker_guard import restrict_child

restrict_child(Path(workspace), tuple(map(Path, json.loads(runtime))))
receipt = int(receipt)
os.write(receipt, b'1')
os.close(receipt)
os.execvpe(argv[0], argv, json.loads(env))
"""


class ProcessError(Exception):
    def __init__(self, problem: str) -> None:
        super().__init__(f"worker process: {problem}")


@dataclass(frozen=True, slots=True)
class Command:
    argv: tuple[str, ...]
    cwd: Path
    env: dict[str, str]
    timeout_seconds: float
    runtime: tuple[Path, ...] = ()


def _stop_session(pid: int) -> None:
    try:
        os.killpg(pid, signal.SIGKILL)
    except ProcessLookupError:
        return


def _collect(process: subprocess.Popen[bytes], deadline: float) -> tuple[bytes, bytes]:
    assert process.stdout is not None and process.stderr is not None
    buffers = [bytearray(), bytearray()]
    total = 0
    with selectors.DefaultSelector() as reader:
        reader.register(process.stdout, selectors.EVENT_READ, 0)
        reader.register(process.stderr, selectors.EVENT_READ, 1)
        while reader.get_map():
            remaining = deadline - monotonic()
            if remaining <= 0:
                raise subprocess.TimeoutExpired(process.args, 0)
            for entry, _ in reader.select(remaining):
                data = os.read(entry.fd, 64 << 10)
                if not data:
                    reader.unregister(entry.fd)
                    continue
                total += len(data)
                if total > _OUTPUT_BYTES:
                    raise ProcessError("output exceeded the observation limit")
                buffers[entry.data].extend(data)
    return bytes(buffers[0]), bytes(buffers[1])


@contextmanager
def guarded_process(workspace: Path, command: Command) -> Iterator[subprocess.Popen[bytes]]:
    if not command.argv or not command.cwd.resolve().is_relative_to(workspace.resolve()):
        raise ProcessError("command must have an argv and a cwd inside the workspace")
    if not 0 < command.timeout_seconds <= 900:
        raise ProcessError("command timeout is outside the admitted range")
    receipt_read, receipt_write = os.pipe()
    with os.fdopen(receipt_read, "rb") as receipt, os.fdopen(receipt_write, "wb") as issuer:
        argv = [sys.executable, "-I", "-B", "-S", "-c", _LAUNCH, str(Path(__file__).resolve().parent),
                str(workspace), str(issuer.fileno()), json.dumps(command.env),
                json.dumps([str(path) for path in command.runtime]), *command.argv]
        with subprocess.Popen(
            argv, cwd=command.cwd, env={"PYTHONDONTWRITEBYTECODE": "1"}, stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, close_fds=True,
            pass_fds=(issuer.fileno(),), start_new_session=True,
        ) as process:
            issuer.close()
            try:
                with selectors.DefaultSelector() as reader:
                    reader.register(receipt, selectors.EVENT_READ)
                    if not reader.select(min(command.timeout_seconds, 5)) or receipt.read(1) != b"1":
                        raise ProcessError("launcher did not confirm isolation")
                yield process
            finally:
                _stop_session(process.pid)


def run_guarded(workspace: Path, command: Command) -> subprocess.CompletedProcess[str]:
    deadline = monotonic() + command.timeout_seconds
    with guarded_process(workspace, command) as process:
        try:
            stdout, stderr = _collect(process, deadline)
            status = process.wait(timeout=max(0.0, deadline - monotonic()))
        except subprocess.TimeoutExpired:
            stdout, stderr, status = b"", f"timeout after {command.timeout_seconds} s".encode(), 124
    return subprocess.CompletedProcess(
        command.argv, status, stdout.decode(errors="replace"), stderr.decode(errors="replace")
    )
