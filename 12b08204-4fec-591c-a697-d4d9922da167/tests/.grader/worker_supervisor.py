from __future__ import annotations

import http.client
import os
import shutil
import socket
import subprocess
import sys
from contextlib import ExitStack
from pathlib import Path
from time import monotonic, sleep
from typing import Final, assert_never

import client
import rig
from worker_guard import protect_supervisor
from worker_process import Command, guarded_process, run_guarded
from worker_rpc import Call, Op, OperationError, ProtocolError, Value, as_list, as_map, as_text, serve, unpack_body
from worker_transfer import receive_snapshot

WORK: Final = Path("/var/tmp/graded")
TREE: Final = WORK / "tree"
METRICS: Final = WORK / "metrics"
VENV: Final = WORK / "venv"
TMP: Final = WORK / "tmp"
RUNTIME: Final = (Path("/var/log/argus"), Path("/var/lib/argus"))


def configure() -> None:
    for path in (METRICS, VENV, TMP, WORK / "uv-cache", WORK / "home"):
        path.mkdir(mode=0o700)
    config = TREE / "argus_web.yaml"
    if config.is_symlink():
        config.unlink()
    config.write_text(rig.CONFIG.format(keyspace=rig.KEYSPACE), encoding="utf-8")


def command_env() -> dict[str, str]:
    return {
        "PATH": f"{VENV}/bin:/opt/python/bin:/usr/local/bin:/usr/bin:/bin",
        "HOME": str(WORK / "home"), "TMPDIR": str(TMP), "LANG": "C.UTF-8", "LC_ALL": "C.UTF-8", "TZ": "UTC",
        "PYTHONDONTWRITEBYTECODE": "1", "CQLENG_ALLOW_SCHEMA_MANAGEMENT": "1",
        "PROMETHEUS_MULTIPROC_DIR": str(METRICS), "SETUPTOOLS_SCM_PRETEND_VERSION": "0.0.0",
        "UV_CACHE_DIR": str(WORK / "uv-cache"), "UV_OFFLINE": "1", "UV_NO_INDEX": "1",
        "UV_PYTHON_DOWNLOADS": "never",
    }


def _ready(process: subprocess.Popen[bytes], port: int) -> str:
    deadline = monotonic() + 60
    status = 0
    request = client.Request("GET", "/auth/login", None, (("Host", client.FIXED_HOST),))
    while monotonic() < deadline:
        if process.poll() is not None:
            return f"server exited with {process.returncode}"
        try:
            status = client.exchange_loopback(port, request, 3)["status"]
        except (OSError, http.client.HTTPException):
            sleep(0.25)
            continue
        if status == 200:
            return ""
        sleep(0.25)
    return f"no HTTP 200 on GET /auth/login within 60 s (last status {status})"


class Worker:
    def __init__(self, resources: ExitStack) -> None:
        self.resources = resources
        self.server = resources.enter_context(ExitStack())
        self.port = 0
        self.db = rig.Database(Path("/var/tmp/argus-db"), Path("/var/tmp/argus-scylla.log"))

    def start_db(self) -> None:
        for path in sorted(Path("/opt/argus-original/.venv/lib").glob("python*/site-packages")):
            sys.path.append(str(path))
        upstream = rig.start_upstream()
        self.resources.callback(upstream.server_close)
        self.resources.callback(upstream.shutdown)
        self.resources.callback(self.db.stop)
        self.db.start()

    def start_server(self) -> str:
        self.server.close()
        shutil.rmtree(METRICS)
        METRICS.mkdir(mode=0o700)
        self.port = rig.free_port()
        argv = (str(VENV / "bin/gunicorn"), "--worker-class", "uvicorn.workers.UvicornWorker",
                "--workers", "1", "--bind", f"127.0.0.1:{self.port}", "argus_backend:create_app()")
        process = self.server.enter_context(guarded_process(WORK, Command(argv, TREE, rig.clock_env(command_env()), 90, RUNTIME)))
        assert process.stdout is not None and process.stderr is not None
        # A reader owns each stream for the server lifetime so readiness never depends on pipe capacity.
        import threading

        for stream in (process.stdout, process.stderr):
            threading.Thread(target=shutil.copyfileobj, args=(stream, sys.stderr.buffer), daemon=True).start()
        return _ready(process, self.port)

    def execute(self, value: Value) -> Value:
        arguments = as_map(value, {"argv", "seconds"})
        argv = tuple(as_text(arg) for arg in as_list(arguments["argv"]))
        seconds = arguments["seconds"]
        if type(seconds) is not int:
            raise ProtocolError("invalid process deadline")
        result = run_guarded(WORK, Command(argv, TREE, command_env(), seconds, RUNTIME))
        return [result.returncode, result.stdout, result.stderr]

    def exchange(self, value: Value) -> Value:
        parts = as_list(value)
        if len(parts) != 4 or not self.port:
            raise ProtocolError("invalid HTTP request or no server")
        headers: list[tuple[str, str]] = []
        for pair in as_list(parts[3]):
            values = as_list(pair)
            if len(values) != 2:
                raise ProtocolError("invalid request header")
            headers.append((as_text(values[0]), as_text(values[1])))
        request = client.Request(as_text(parts[0]), as_text(parts[1]), unpack_body(parts[2]), tuple(headers))
        try:
            response = client.exchange_loopback(self.port, request)
        except (OSError, http.client.HTTPException) as exc:
            raise OperationError(str(exc)) from exc
        return {"status": response["status"], "headers": [list(pair) for pair in response["headers"]],
                "body": response["body"], "body_sha256": response["body_sha256"], "seconds": response.get("seconds", 0.0)}

    def dispatch(self, call: Call) -> Value:
        match call.op:
            case Op.RUN:
                return self.execute(call.value)
            case Op.DB_START:
                self.start_db()
            case Op.DB_CREATE:
                self.db.create_keyspace()
            case Op.DB_DESCRIBE:
                return self.db.describe()
            case Op.DB_RESTORE:
                if not isinstance(call.value, dict):
                    raise ProtocolError("invalid fixture")
                fixture = {table: [as_text(row) for row in as_list(rows)] for table, rows in call.value.items()}
                try:
                    self.db.restore(fixture)
                except RuntimeError as exc:
                    raise OperationError(str(exc)) from exc
            case Op.SERVER_START:
                return self.start_server()
            case Op.SERVER_STOP:
                self.server.close()
                self.port = 0
            case Op.HTTP:
                return self.exchange(call.value)
            case Op.DONE:
                self.resources.close()
            case unreachable:
                assert_never(unreachable)
        return None


def run(channel: socket.socket) -> None:
    protect_supervisor()
    if not Path(rig.FAKETIME_LIB).is_file() or os.geteuid() != 1000:
        raise RuntimeError("worker identity or clock dependency is absent")
    WORK.mkdir(mode=0o700)
    receive_snapshot(channel, TREE, monotonic() + 180)
    configure()
    with ExitStack() as resources:
        serve(channel, Worker(resources).dispatch)
