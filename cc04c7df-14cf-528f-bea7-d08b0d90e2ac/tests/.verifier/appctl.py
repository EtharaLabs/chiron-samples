"""Grader-owned services and the application process for one replay.

PostgreSQL 16 runs as the grader's own account (uid 2002) on 127.0.0.1:5432; every scenario starts on a
database freshly initialised from State A's docker/postgres/scripts/init SQL. The stub runs on
127.0.0.1:8082. The application runs as the unprivileged ``app`` account (uid 2000, gid 2000, no
other group, no capabilities, no_new_privs, through /opt/grader/bin/as-app) under strace (sockets,
processes and file opens; the trace leaves through a pipe the grader reads), under ``env -i`` with the
bound environment alone, so no judge, grader or Harbor variable reaches it; every process of that
uid is killed after each stop.
"""

from __future__ import annotations

import calendar
import glob
import math
import os
import shutil
import signal
import subprocess
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

# Seconds any helper command may run before the grader stops waiting.
HELPER_SECONDS = 900

PG_BIN = Path("/usr/lib/postgresql/16/bin")
PG_DATA = Path("/var/lib/grader-pg/data")
PG_PORT = 5432
DB = "folding_db"
DB_USER = "folding_user"
DB_PASSWORD = "shroot"
STUB_PORT = 8082
APP_PORT = 8080
CONTEXT = "/folding"
BASE = f"http://127.0.0.1:{APP_PORT}{CONTEXT}"
STUB = f"http://127.0.0.1:{STUB_PORT}"
DSN = f"postgresql://{DB_USER}:{DB_PASSWORD}@127.0.0.1:{PG_PORT}/{DB}"

# Application clock: every start runs under libfaketime with a whole-second offset fixed at
# launch, so the application's clock reads CLOCK_START (plus the launch's sub-second fraction)
# at the launch instant and advances in real time; the grader knows the clock exactly as
# real time + clock_offset, where real time is the clock of the PostgreSQL server the
# application writes its timestamped rows to (server_clock).
CLOCK_START = calendar.timegm((2026, 3, 15, 11, 0, 0))
STRACE = shutil.which("strace", path="/usr/bin:/bin") or "/usr/bin/strace"
# libfaketime 0.9.10 built from its release tarball (sha256 729ad33b...) without FAKE_PTHREAD: the
# stock build's pthread_cond_timedwait interception misconverts the JVM's condition-variable deadlines
# and spins it (State A: 581 s boot, ~394% idle CPU, against 5 s and 1% without it).
FAKETIME_LIB = "/opt/faketime/libfaketime-nopthread.so.1"

CLOCK_ENV_EXTRA: dict[str, str] = {}


def clock_env(offset: int) -> dict[str, str]:
    # NO_FAKE_STAT: file timestamps stay real. With stat faked, WildFly's deployment scanner sees
    # the marker files it timestamps itself shifted a second time and redeploys the application
    # mid-scenario (measured on State A at Phase build); the clock the application reads is unchanged.
    return {"LD_PRELOAD": FAKETIME_LIB, "FAKETIME": f"{offset:+d}", "FAKETIME_DONT_FAKE_MONOTONIC": "1",
            "NO_FAKE_STAT": "1", **CLOCK_ENV_EXTRA}


SETTLE_SECONDS = 3

BOUND_ENV = {
    "LARS_URL_ROOT": STUB,
    "STATS_URL_ROOT": STUB,
    "REDIRECT_URL": "http://frontend.example",
    "ENABLE_LARS_HARDWARE_UPDATE": "false",
    "ENABLE_MONTHLY_RESULT_STORAGE": "false",
    "ENABLE_STATS_MONTHLY_RESET": "false",
    "ENABLE_STATS_SCHEDULED_PARSING": "false",
    "STATS_PARSING_SCHEDULE_HOUR": "*",
    "STATS_PARSING_SCHEDULE_MINUTE": "55",
    "STATS_PARSING_SCHEDULE_SECOND": "0",
    "STATS_PARSING_SCHEDULE_FIRST_DAY_OF_MONTH": "3",
    "STATS_PARSING_SCHEDULE_LAST_DAY_OF_MONTH": "31",
    "USERS_IN_AMD_GPU": "1",
    "USERS_IN_NVIDIA_GPU": "1",
    "USERS_IN_WILDCARD": "1",
    "DEPLOYED_DATABASE": "postgresql",
    "JDBC_CONNECTION_URL": f"jdbc:postgresql://127.0.0.1:{PG_PORT}/{DB}",
    "JDBC_CONNECTION_USER": DB_USER,
    "JDBC_CONNECTION_PASSWORD": DB_PASSWORD,
    "JDBC_CONNECTION_DRIVER": "org.postgresql.Driver",
}


SUBMISSION_UID = 2000
AS_APP = "/opt/grader/bin/as-app"
PGREP = shutil.which("pgrep", path="/usr/bin:/bin") or "/usr/bin/pgrep"
LIVE_STATES = "D,R,S,T,t,W,P,I"  # every process state but Z (zombie) and X (dead)


class Deadline:
    """A timer that expires ``seconds`` after it is made; loops poll ``expired`` instead of a clock."""

    def __init__(self, seconds: float) -> None:
        self._event = threading.Event()
        self._timer = threading.Timer(max(0.0, seconds), self._event.set)
        self._timer.daemon = True
        self._timer.start()

    @property
    def expired(self) -> bool:
        return self._event.is_set()


def kill_submission(seconds: float = 30) -> bool:
    """Kill every process of the submission uid and wait until none remains; True when none does."""
    deadline = Deadline(seconds)
    while True:
        # kill(-1) as uid 2000 signals every process of that uid (the killer included)
        subprocess.run([AS_APP, "/usr/bin/kill", "-KILL", "-1"], check=False, capture_output=True, timeout=HELPER_SECONDS)
        # a zombie (state Z) runs nothing and holds nothing; an orphan left to a PID 1 that never reaps
        # stays one, so only live states count
        if subprocess.run([PGREP, "-u", str(SUBMISSION_UID), "-r", LIVE_STATES], check=False,
                          capture_output=True, timeout=HELPER_SECONDS).returncode == 1:
            return True
        if deadline.expired:
            return False
        time.sleep(0.2)


def _run(argv: list[str], **kw) -> subprocess.CompletedProcess:
    done = subprocess.run(argv, capture_output=True, timeout=kw.pop("timeout", HELPER_SECONDS), **kw)
    if done.returncode:
        raise RuntimeError(f"{argv[0]} exited {done.returncode}: {done.stderr.decode(errors='replace')[-2000:]}")
    return done


def pg_start() -> None:
    if not (PG_DATA / "PG_VERSION").exists():
        PG_DATA.mkdir(mode=0o700, parents=True, exist_ok=True)
        pwfile = PG_DATA.parent / "pwfile"
        pwfile.write_text("postgres\n")
        _run([str(PG_BIN / "initdb"), "-D", str(PG_DATA), "-A", "md5", "-U", "postgres",
                         f"--pwfile={pwfile}", "-E", "UTF8", "--locale=C.UTF-8"])
        pwfile.unlink()
    _run([str(PG_BIN / "pg_ctl"), "-D", str(PG_DATA), "-w", "-l", str(PG_DATA.parent / "pg.log"),
                     "-o", f"-c listen_addresses=127.0.0.1 -c port={PG_PORT} -c fsync=off "
                           f"-c unix_socket_directories={PG_DATA.parent} "
                           "-c synchronous_commit=off -c full_page_writes=off", "start"])


def pg_stop() -> None:
    subprocess.run([str(PG_BIN / "pg_ctl"), "-D", str(PG_DATA),
                    "-m", "fast", "-w", "stop"], check=False, capture_output=True, timeout=HELPER_SECONDS)


def _psql_env(password: str) -> dict[str, str]:
    """The whole environment of a grader psql: fixed values, nothing inherited."""
    return {"PATH": "/usr/bin:/bin", "LANG": "C.UTF-8", "PGPASSWORD": password}


def _super(sql: str, db: str = "postgres") -> None:
    env = _psql_env("postgres")
    subprocess.run([str(PG_BIN / "psql"), "-h", "127.0.0.1", "-p", str(PG_PORT), "-U", "postgres", "-d", db,
                    "-v", "ON_ERROR_STOP=1", "-q", "-c", sql], check=True, capture_output=True, env=env, timeout=HELPER_SECONDS)


def server_clock() -> float:
    """Seconds since the epoch on the grader's PostgreSQL server (clock_timestamp(), not frozen per
    transaction): the host clock libfaketime shifts for the application and the one the database
    stamps beside the application's rows."""
    done = _run([str(PG_BIN / "psql"), "-h", "127.0.0.1", "-p", str(PG_PORT), "-U", "postgres", "-d", "postgres",
                 "-X", "-A", "-t", "-q", "-c", "SELECT extract(epoch FROM clock_timestamp())"],
                env=_psql_env("postgres"))
    return float(done.stdout.decode().strip())


# A start that enables the statistics schedule after an earlier start in the same database
# lifetime: every start's clock begins at CLOCK_START, so a row an earlier start wrote late in its
# own run (the user-creation row of a slow setup start) can carry a later timestamp than the parses
# the enabled start runs during the recorded sleep; the newest row is the one the reads return.
# Such a sleep lasts its recorded length and at least until this start's clock has passed the
# latest clock an earlier start reached by one gap of the schedule's second field plus this margin,
# so one parse fires after every earlier row. A fast start (as at recording) is already there.
PARSE_MARGIN_SECONDS = 2


def second_gap(field: str) -> int:
    """The longest wait, in seconds, from any instant to the next second the schedule's second field
    names; 60 for a field naming one second or one this reading cannot parse."""
    seconds: set[int] = set()
    for part in field.split(","):
        span, slash, step = part.strip().partition("/")
        try:
            stride = int(step) if slash else 1
            if span == "*":
                low, high = 0, 59
            elif "-" in span:
                low, high = (int(x) for x in span.split("-", 1))
            else:
                low = int(span)
                high = 59 if slash else low
        except ValueError:
            return 60
        if stride < 1 or not 0 <= low <= high <= 59:
            return 60
        seconds.update(range(low, high + 1, stride))
    if not seconds:
        return 60
    ordered = sorted(seconds)
    return max([b - a for a, b in zip(ordered, ordered[1:])] + [ordered[0] + 60 - ordered[-1]])


def db_fresh(init_dir: Path) -> None:
    """Drop and recreate folding_db from State A's init SQL (system users root/root2)."""
    _super(f"DROP DATABASE IF EXISTS {DB} WITH (FORCE)")
    _super(f"DO $$BEGIN IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname='{DB_USER}') THEN "
           f"CREATE ROLE {DB_USER} LOGIN PASSWORD '{DB_PASSWORD}'; END IF; END$$")
    _super(f"CREATE DATABASE {DB} OWNER {DB_USER}")
    for sql in sorted(init_dir.glob("*.sql")):
        text = sql.read_text()
        for key, value in {"%ADMIN_USERNAME%": "root", "%ADMIN_PASSWORD%": "shroot",
                           "%READ_ONLY_USERNAME%": "root2", "%READ_ONLY_PASSWORD%": "shroot2"}.items():
            text = text.replace(key, value)
        env = _psql_env(DB_PASSWORD)
        subprocess.run([str(PG_BIN / "psql"), "-h", "127.0.0.1", "-p", str(PG_PORT), "-U", DB_USER, "-d", DB,
                        "-v", "ON_ERROR_STOP=1", "-q"], input=text.encode(), check=True,
                       capture_output=True, env=env, timeout=HELPER_SECONDS)


def stub_start(stub_py: Path, log: Path) -> subprocess.Popen:
    proc = subprocess.Popen(["python3", str(stub_py), str(STUB_PORT)], stdout=log.open("ab"),
                            stderr=subprocess.STDOUT)
    _wait(f"{STUB}/__stub/reset", 30, method="POST")
    return proc


def stub_reset() -> None:
    urllib.request.urlopen(urllib.request.Request(f"{STUB}/__stub/reset", method="POST"), timeout=10).read()


def _wait(url: str, seconds: float, method: str = "GET", ok=lambda s: s < 500) -> int:
    deadline = Deadline(seconds)
    last = 0
    while not deadline.expired:
        try:
            with urllib.request.urlopen(urllib.request.Request(url, method=method), timeout=5) as r:
                last = r.status
        except urllib.error.HTTPError as e:
            last = e.code
        except OSError:
            last = 0
        if last and ok(last):
            return last
        time.sleep(0.5)
    return last



def _group_alive(pgid: int) -> bool:
    """Whether a process of group ``pgid`` other than a zombie still exists (PID 1 may not reap)."""
    for stat in Path("/proc").glob("[0-9]*/stat"):
        try:
            fields = stat.read_text().rsplit(")", 1)[1].split()
        except OSError:
            continue
        if fields[0] != "Z" and int(fields[2]) == pgid:
            return True
    return False


def _signal_group(pgid: int, signum: int) -> None:
    """Signal a process group of the submission uid; the grader uid may not signal it itself."""
    done = subprocess.run([AS_APP, "/usr/bin/kill", f"-{int(signum)}", "--", f"-{pgid}"],
                          check=False, capture_output=True, timeout=HELPER_SECONDS)
    if done.returncode != 0:
        raise ProcessLookupError(pgid)


def _wait_group_gone(pgid: int, seconds: float) -> None:
    for signum, limit in ((None, seconds), (signal.SIGKILL, 30)):
        if signum is not None:
            try:
                _signal_group(pgid, signum)
            except ProcessLookupError:
                return
        deadline = Deadline(limit)
        while not deadline.expired:
            if not _group_alive(pgid):
                return
            time.sleep(0.1)


def _drain(read_end: int, trace: Path) -> None:
    with os.fdopen(read_end, "rb") as source, trace.open("ab") as sink:
        for chunk in iter(lambda: source.read(65536), b""):
            sink.write(chunk)


class App:
    """One application process: ``argv`` run as ``user`` with the bound environment."""

    def __init__(self, argv: list[str], *, user: str, workdir: Path, log: Path,
                 trace: Path | None = None, extra_env: dict[str, str] | None = None,
                 on_start=None) -> None:
        self.argv, self.user, self.workdir, self.log, self.trace = argv, user, workdir, log, trace
        self.on_start = on_start  # called with the start number before each launch
        self.env = {"PATH": "/usr/bin:/bin", "HOME": str(workdir), "LANG": "C.UTF-8", "TZ": "UTC",
                    **BOUND_ENV, **(extra_env or {})}
        self.base_env = dict(self.env)
        self.proc: subprocess.Popen | None = None
        self.starts = 0
        self.clock_offset = 0
        self.reached: list[float] = []  # the clock each earlier start of this database lifetime reached

    def app_clock(self, real: float) -> float:
        return real + self.clock_offset

    def now(self) -> float:
        """The application's clock now: real time plus this start's offset (contract environment.clock)."""
        return self.app_clock(server_clock())

    def start(self, ready_seconds: float = 180) -> bool:
        self.starts += 1
        self.clock_offset = CLOCK_START - math.floor(server_clock())
        env = {**self.env, **clock_env(self.clock_offset)}
        if self.on_start is not None:
            self.on_start(self.starts)
        command = [part.replace("{start}", str(self.starts)) for part in self.argv]
        # uid 2000 enters its own 0700 working directory itself (env -C): the grader cannot chdir there.
        argv = ["/usr/bin/env", "-i", "-C", str(self.workdir), *[f"{k}={v}" for k, v in env.items()], *command]
        pass_fds: tuple[int, ...] = ()
        if self.trace is not None:
            # strace runs as uid 2000 beside the JVM (a capability-raising exec cannot run under a
            # non-root tracer) and writes into a pipe whose read end only the grader holds, so the
            # submission can add lines to its own trace but never remove one; --kill-on-exit stops
            # the JVM if strace dies.
            trace = self.trace.with_name(f"{self.trace.stem}.{self.starts}{self.trace.suffix}")
            read_end, write_end = os.pipe()
            # strace (uid 2000) reopens /dev/fd/N, so the pipe inode must admit a write by uid 2000;
            # the read end stays in the grader alone.
            os.fchmod(write_end, 0o602)
            threading.Thread(target=_drain, args=(read_end, trace), daemon=True).start()
            argv = [STRACE, "--kill-on-exit", "-f", "-qq", "-e",
                    "trace=execve,?clone,?clone3,?fork,?vfork,connect,bind,listen,openat,?open",
                    "-e", "signal=none", "-o", f"/dev/fd/{write_end}", *argv]
            pass_fds = (write_end,)
        with self.log.open("ab") as out:
            self.proc = subprocess.Popen([AS_APP, *argv], cwd="/", env=self.env, stdout=out,
                                         stderr=subprocess.STDOUT, start_new_session=True, pass_fds=pass_fds)
        for fd in pass_fds:
            os.close(fd)
        status = _wait(f"{BASE}/hardware", ready_seconds, ok=lambda s: s == 200)
        if status != 200:
            return False
        # Start-up work the original runs asynchronously (its statistics parse when no hourly
        # statistics exist) may still hold the system state after the first answer; every start,
        # recorded or graded, waits the same settle time before the next request.
        time.sleep(SETTLE_SECONDS)
        return True

    def stop(self) -> None:
        if self.proc is None:
            return
        try:
            _signal_group(self.proc.pid, signal.SIGTERM)
            self.proc.wait(timeout=60)
        except subprocess.TimeoutExpired:
            _signal_group(self.proc.pid, signal.SIGKILL)
            self.proc.wait(timeout=30)
        except ProcessLookupError:
            pass
        # The traced parent can exit while the application it started is still shutting down and
        # still answering on the bound port; the next start must not be answered by it.
        _wait_group_gone(self.proc.pid, 60)
        # A process that left the group (setsid, a double fork) dies with the uid.
        kill_submission()
        self.proc = None
        self.reached.append(self.now())

    def reset(self, init_dir: Path, env: dict[str, str] | None = None) -> None:
        """Stop, recreate the database and the stub state, start with the bound environment + ``env``."""
        self.stop()
        self.reached.clear()
        db_fresh(init_dir)
        stub_reset()
        self.env = {**self.base_env, **(env or {})}
        if not self.start():
            raise RuntimeError("application did not answer after reset")

    def restart(self, env: dict[str, str] | None = None) -> None:
        self.stop()
        if env:
            self.env.update(env)
        if not self.start():
            raise RuntimeError("application did not answer after restart")

    def parse_catch_up(self) -> float:
        """Seconds this start must still run before its scheduled parse has fired after every row an
        earlier start of this database lifetime wrote (PARSE_MARGIN_SECONDS); 0 when the schedule is
        off or this start is the lifetime's first."""
        if not self.reached or self.env.get("ENABLE_STATS_SCHEDULED_PARSING", "").strip().lower() == "false":
            return 0.0
        gap = second_gap(self.env.get("STATS_PARSING_SCHEDULE_SECOND", ""))
        return max(0.0, max(self.reached) + gap + PARSE_MARGIN_SECONDS - self.now())
