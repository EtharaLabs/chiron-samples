from dataclasses import dataclass
from pathlib import Path
from typing import Protocol
import json
import shutil

from isolation import prepare, run
from parts import load as load_parts


@dataclass(frozen=True, slots=True)
class Invocation:
    argv: tuple[str, ...]
    directory: Path
    environment: tuple[tuple[str, str], ...]
    timeout_seconds: int


@dataclass(frozen=True, slots=True)
class Captured:
    exit_code: int
    stdout: bytes
    stderr: bytes


class SubmissionBoundary(Protocol):
    """Own hand-over, process identity, complete reaping and immutable output capture."""

    def hand_over(self, source: Path, destination: Path) -> None: ...
    def run(self, invocation: Invocation) -> Captured: ...
    def reap(self) -> None: ...


class BrokerBoundary:
    """Every call returns only after the broker's status FD certifies ECHILD.

    No Python from the delivered tree is imported by this process. The only
    consumed submission-origin bytes are immutable source or anonymous recordings.
    """

    def hand_over(self, source: Path, destination: Path) -> None:
        if source != Path("/app/pydatalab") or destination != Path("/handoff/source"):
            raise PermissionError((source, destination))
        prepare()
        tools = Path("/handoff/tools")
        tools.mkdir(mode=0o755)
        home = Path(__file__).parent
        for name in ("worker.sh", "platform_hashes.py", "drive.py", "installed.py", "metadata_reader.py"):
            shutil.copyfile(home / name, tools / name)
            (tools / name).chmod(0o444)
        cases = []
        for name in ("stage2", "stage3"):
            cases.extend(load_parts(home.parent / f"grader/data/{name}-inputs")["cases"])
        (tools / "cases.json").write_text(json.dumps(cases))
        (tools / "cases.json").chmod(0o444)
        tools.chmod(0o555)

    def run(self, invocation: Invocation) -> Captured:
        command = list(invocation.argv)
        if invocation.environment:
            command = ["/usr/bin/env", *(f"{key}={value}" for key, value in invocation.environment), *command]
        recorded = run(command, seconds=invocation.timeout_seconds, cwd=str(invocation.directory))
        return Captured(recorded.returncode, recorded.stdout, recorded.stderr)

    def reap(self) -> None:
        """Synchronous run already certified the full ancestry, not just a pgid."""

def boundary() -> BrokerBoundary:
    return BrokerBoundary()
