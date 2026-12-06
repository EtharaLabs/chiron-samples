"""Render exact, bounded source spans for a single shared judge packet."""

from __future__ import annotations

import json
import re
from collections.abc import Iterable, Set
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Final

REWARDKIT_FILE_BYTES: Final = 1024 * 1024
_ANCHOR_INTERVAL: Final = 64
_INTRALINE_BREAK: Final = re.compile(r"[\x0b\x0c\x1c-\x1e\x85\u2028\u2029]")
_JSON_LEGEND: Final = "FILE-JSON headers and text after N|= use JSON string escapes; N is the source line number.\n"


class EvidenceError(Exception):
    def __init__(self, problem: str) -> None:
        super().__init__(f"judge evidence: {problem}")


class PacketTransportLimit(EvidenceError):
    def __init__(self, byte_length: int) -> None:
        self.byte_length = byte_length
        super().__init__(f"UTF-8 packet has {byte_length} bytes; Reward Kit reads at most {REWARDKIT_FILE_BYTES}")


@dataclass(frozen=True, slots=True, order=True)
class Span:
    path: PurePosixPath
    first: int
    last: int


def physical_lines(text: str) -> list[str]:
    """Use Python's physical lines after universal newline normalization."""
    return text.removesuffix("\n").split("\n") if text else []


def render(root: Path, spans: Iterable[Span], *, compact: Set[PurePosixPath] = frozenset()) -> str:
    """Fail closed if any span cannot be cited or the complete selection will not fit."""
    base = root.resolve(strict=True)
    selected: dict[PurePosixPath, set[int]] = {}
    source: dict[PurePosixPath, list[str]] = {}
    for span in spans:
        path = span.path
        if not path.parts or path.is_absolute() or ".." in path.parts or path.suffix != ".py":
            raise EvidenceError(f"not a relative Python source path: {path!s}")
        if path not in source:
            filepath = base / path
            try:
                if filepath.resolve(strict=True) != filepath or not filepath.is_file():
                    raise EvidenceError(f"not a regular snapshot file: {path!s}")
                source[path] = physical_lines(filepath.read_text(encoding="utf-8"))
            except (OSError, UnicodeError) as exc:
                raise EvidenceError(f"unreadable source: {path!s}") from exc
        if not 1 <= span.first <= span.last <= len(source[path]):
            raise EvidenceError(f"invalid line span: {path!s}:{span.first}-{span.last}")
        selected.setdefault(path, set()).update(range(span.first, span.last + 1))
    if not selected:
        raise EvidenceError("no source spans selected")

    chunks: list[str] = ["A line beginning with | continues the source numbering from the preceding line.\n"] if compact else []
    size = sum(len(chunk.encode("utf-8")) for chunk in chunks)
    uses_json = False
    for path, lines in sorted(selected.items()):
        name = path.as_posix()
        if name.isprintable():
            heading = f"### FILE {name}\n"
        else:
            uses_json = True
            heading = f"### FILE-JSON {json.dumps(name)}\n"
        rows = tuple(_numbered(source[path], sorted(lines), path in compact))
        uses_json |= any(quoted for _, quoted in rows)
        section = heading + "".join(row for row, _ in rows)
        size += len(section.encode("utf-8"))
        if size <= REWARDKIT_FILE_BYTES:
            chunks.append(section)
    if uses_json:
        chunks.insert(0, _JSON_LEGEND)
        size += len(_JSON_LEGEND.encode("utf-8"))
    if size > REWARDKIT_FILE_BYTES:
        raise PacketTransportLimit(size)
    return "".join(chunks)


def _numbered(source: list[str], lines: list[int], compact: bool) -> Iterable[tuple[str, bool]]:
    previous = 0
    for number in lines:
        literal = source[number - 1]
        if _INTRALINE_BREAK.search(literal):
            yield f"{number}|= {json.dumps(literal)}\n", True
        elif compact and previous and number == previous + 1 and number % _ANCHOR_INTERVAL != 1:
            yield f"|{literal}\n", False
        else:
            yield f"{number}| {literal}\n", False
        previous = number
