from __future__ import annotations

from collections.abc import Mapping
from typing import Final

MAX_SOURCE_LINE_BYTES: Final = 999_000


def oversized_source_lines(files: Mapping[str, bytes]) -> tuple[str, ...]:
    return tuple(
        path for path, body in sorted(files.items())
        if any(len(line) > MAX_SOURCE_LINE_BYTES for line in body.split(b"\n"))
    )
