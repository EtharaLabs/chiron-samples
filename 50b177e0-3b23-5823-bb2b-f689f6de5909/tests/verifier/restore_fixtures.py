"""Restore the original corpus bytes from the readable build sources.

The sources carry escapes rather than raw bytes because these JSONTestSuite
vectors hold NUL bytes and other byte sequences no reviewer can read in a
committed file; the escapes keep the recipe reviewable and the restored bytes
are checked against the frozen digests below before anything is written.
"""

from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path, PurePosixPath
from typing import Final

TEXT_ENCODINGS: Final = frozenset({"utf-16-le", "utf-16-be", "utf-32-le", "utf-32-be", "iso-8859-1"})
BYTE_ESCAPE: Final = re.compile(r"\\x([0-9a-f]{2})|[^\\]+")
SHA: Final = re.compile(r"[0-9a-f]{64}")


class FixtureError(ValueError):
    def __init__(self, fixture: str, detail: str) -> None:
        super().__init__(f"{fixture}: {detail}")


def escaped_bytes(text: str, fixture: str) -> bytes:
    """Read ordinary UTF-8 text and explicit backslash-x byte escapes."""
    decoded = bytearray()
    offset = 0
    while offset < len(text):
        token = BYTE_ESCAPE.match(text, offset)
        if token is None:
            raise FixtureError(fixture, f"invalid byte escape at character {offset}")
        hex_byte = token[1]
        decoded.extend(bytes.fromhex(hex_byte) if hex_byte is not None else token[0].encode("utf-8"))
        offset = token.end()
    return bytes(decoded)


def restore(source: Path, destination: Path) -> None:
    """Check every restored byte against the frozen digest list before writing it."""
    expected: dict[str, str] = {}
    for line in (source / "fixture-bytes.sha256").read_text(encoding="ascii").splitlines():
        digest, separator, name = line.partition("  ")
        if not separator or not SHA.fullmatch(digest) or name in expected:
            raise FixtureError(name, "invalid or duplicate frozen digest record")
        expected[name] = digest

    rows = json.loads((source / "fixture-sources.json").read_text(encoding="utf-8"))
    if not isinstance(rows, list) or not rows:
        raise FixtureError("fixture-sources.json", "expected a nonempty list")
    restored: dict[Path, bytes] = {}
    root = destination.resolve(strict=True)
    for row in rows:
        match row:
            case {"path": str(name), "encoding": str(encoding), "bom": bool(bom), "text": str(text)} if len(row) == 4:
                pass
            case _:
                raise FixtureError("fixture-sources.json", "expected a path, encoding, BOM flag and text")
        relative = PurePosixPath(name)
        if (
            relative.as_posix() != name or ".." in relative.parts
            or not name.startswith(("corpus/", "stage3/corpus/")) or relative.suffix != ".json"
        ):
            raise FixtureError(name, "not a canonical corpus path")
        if encoding == "escaped-bytes" and not bom:
            data = escaped_bytes(text, name)
        elif encoding in TEXT_ENCODINGS and (not bom or encoding.startswith("utf-")):
            try:
                data = (("\ufeff" if bom else "") + text).encode(encoding)
            except UnicodeEncodeError as error:
                raise FixtureError(name, "text does not fit its encoding") from error
        else:
            raise FixtureError(name, "unsupported encoding or BOM")
        target = root / relative
        if target in restored or target.resolve() != target or target.exists():
            raise FixtureError(name, "duplicate, linked or existing output")
        if hashlib.sha256(data).hexdigest() != expected.pop(name, None):
            raise FixtureError(name, "restored bytes differ from the frozen SHA-256")
        restored[target] = data
    if expected:
        raise FixtureError(", ".join(sorted(expected)), "frozen fixture has no readable source")
    for target, data in restored.items():
        # S0004 exception, kept deliberately: this runs once at image build time, as root,
        # and writes into /opt/verifier, which the image publishes world-readable so that
        # the graded pipeline can read the corpus as uid 1000. An owner-only mode here
        # would leave the fixtures unreadable to the only process that consumes them.
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("xb") as stream:
            stream.write(data)
        target.chmod(0o644)
    print(f"  {len(restored)} original fixture SHA-256 digests match")


if __name__ == "__main__":
    restore(Path(sys.argv[1]), Path(sys.argv[2]))
