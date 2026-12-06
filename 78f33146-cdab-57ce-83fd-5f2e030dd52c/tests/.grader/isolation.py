"""Grader-side interface. Never import or execute submission code in this process."""
from dataclasses import dataclass
from pathlib import Path
import os
import subprocess
import tempfile
from typing import Final

BROKER: Final = "/usr/local/libexec/isolation-broker"
# The broker enforces each run's own limit; this margin only bounds a broker that stops answering.
BROKER_GRACE_SECONDS: Final = 300


@dataclass(frozen=True, slots=True)
class Recording:
    returncode: int
    reaped: int
    stdout: bytes
    stderr: bytes


def _broker(argv: list[str], seconds: int, **kwargs) -> None:
    """Run the broker; a broker that outlives its bound ends grading instead of being scored past."""
    try:
        subprocess.run([BROKER, *argv], check=True, timeout=seconds + BROKER_GRACE_SECONDS, **kwargs)
    except subprocess.TimeoutExpired as exc:
        raise SystemExit(f"isolation broker gave no answer within {exc.timeout} s") from exc


def prepare() -> None:
    """Secure Harbor outputs and snapshot collected regular files before launch."""
    if os.getresuid() != (24501, 24501, 24501):
        raise PermissionError(os.getresuid())
    os.umask(0o077)
    _broker(["prepare"], 0)


def run(argv: list[str], seconds: int = 20, cwd: str = "/tmp") -> Recording:
    """Read recordings only after broker certifies ECHILD; fail closed otherwise.

    These files are verifier-owned in a 0700 directory. The submission receives
    only stdout/stderr writer FDs, never grader-private files or reward FDs.
    Do not use a parent timeout that kills the broker and then scores anyway.
    """
    with (tempfile.TemporaryFile(dir="/private") as out,
          tempfile.TemporaryFile(dir="/private") as err,
          tempfile.TemporaryFile(dir="/private") as status):
        _broker(["run", str(seconds), cwd, str(status.fileno()), *argv], seconds,
                stdin=subprocess.DEVNULL, stdout=out, stderr=err,
                close_fds=True, pass_fds=(status.fileno(),))
        status.seek(0)
        returncode, reaped = map(int, status.read().split())
        out.seek(0)
        err.seek(0)
        return Recording(returncode, reaped, out.read(), err.read())
