"""Select private frozen answers using the verifier kernel's architecture."""
from dataclasses import dataclass
from pathlib import Path
import platform


@dataclass(frozen=True, slots=True)
class AnswerLayoutError(RuntimeError):
    detail: str

    def __str__(self) -> str:
        return self.detail


def running_architecture() -> str:
    machine = platform.machine()
    architectures = {"x86_64": "amd64", "aarch64": "arm64"}
    try:
        return architectures[machine]
    except KeyError as error:
        raise AnswerLayoutError(f"C-verifier-architecture:{machine}") from error


def frozen_path(data: Path, stage: str) -> Path:
    """Use one shared set or a complete pair; never fall back across platforms.

    A set is the directory of ``part-NNN.json`` records ``parts.load`` merges, because one
    stage's answers exceed the record byte limit every reader of this bundle holds.
    """
    shared = data / stage
    platforms = data / "expect"
    if shared.is_dir():
        if platforms.exists():
            raise AnswerLayoutError("C-answer-layout-ambiguous")
        return shared
    architecture = running_architecture()
    if not all((platforms / arch / stage).is_dir() for arch in ("amd64", "arm64")):
        raise AnswerLayoutError(f"C-answer-platform-pair-missing:{stage}")
    return platforms / architecture / stage
