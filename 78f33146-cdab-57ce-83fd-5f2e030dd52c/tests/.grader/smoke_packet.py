# /// script
# requires-python = ">=3.8"
# dependencies = []
# ///
# Run: python3 -B smoke_packet.py pack TESTS SOURCE_SDIST PACKET
# Or: python3 -B smoke_packet.py restore CONTEXT
"""Lossless smoke transport; no frozen answers or grading semantics are changed."""
from __future__ import annotations

import hashlib
import io
import json
import keyword
from pathlib import Path
import sys
import tarfile
import tokenize
from typing import Final

FINGERPRINT_PARTS: Final = 4
FINGERPRINTS: Final = tuple(
    Path(f"grader/data/retired-source-fingerprints-{n}.txt") for n in range(1, FINGERPRINT_PARTS + 1)
)
SOURCE: Final = "smoke-tokens.json"


def restore(context: Path) -> None:
    """Recreate the exact fingerprint bytes from their original public sdist."""
    windows: set[str] = set()
    for tokens in json.loads((context / SOURCE).read_bytes()):
        windows.update(hashlib.sha256(" ".join(tokens[i:i + 40]).encode()).hexdigest()
                       for i in range(len(tokens) - 39))
    data = ("\n".join(sorted(windows)) + "\n").encode()
    assert hashlib.sha256(data).hexdigest() == "3edea15755728f820276414693c57607022b36b732509b381d712e5389d1db5d"
    lines = data.decode().splitlines(keepends=True)
    size = -(-len(lines) // FINGERPRINT_PARTS)
    for index, part in enumerate(FINGERPRINTS):
        (context / part).write_text("".join(lines[index * size:(index + 1) * size]))
    (context / SOURCE).unlink()


def source_tokens(source: Path) -> list[list[str]]:
    sequences: list[list[str]] = []
    with tarfile.open(source) as archive:
        for member in archive.getmembers():
            if not member.isfile() or not member.name.endswith(".py"):
                continue
            extracted = archive.extractfile(member)
            assert extracted is not None
            with extracted as stream:
                tokens: list[str] = []
                try:
                    for token in tokenize.generate_tokens(io.StringIO(stream.read().decode()).readline):
                        normalized = {
                            tokenize.NAME: token.string if keyword.iskeyword(token.string) else "N",
                            tokenize.STRING: "S", tokenize.NUMBER: "0", tokenize.OP: token.string,
                        }.get(token.type)
                        if normalized is not None:
                            tokens.append(normalized)
                except (tokenize.TokenError, IndentationError, SyntaxError):
                    # Matches the existing transplant.norm_tokens corpus procedure.
                    tokens = tokens[:]
            sequences.append(tokens)
    return sequences


def pack(tests: Path, source: Path, packet: Path) -> None:
    """Ship source-compressed fingerprints, not incompressible SHA256 strings."""
    with tarfile.open(packet, "w:xz", preset=9) as archive:
        for path in sorted(tests.rglob("*")):
            relative = path.relative_to(tests)
            if path.is_file() and relative not in FINGERPRINTS and "unit" not in relative.parts:
                archive.add(path, arcname=str(relative), recursive=False)
        tokens = json.dumps(source_tokens(source), separators=(",", ":")).encode()
        member = tarfile.TarInfo(SOURCE)
        member.size = len(tokens)
        archive.addfile(member, io.BytesIO(tokens))
    assert packet.stat().st_size <= 3_000_000
    print(f"{packet}: {packet.stat().st_size} bytes")


if __name__ == "__main__":
    commands = {
        "pack": lambda: pack(Path(sys.argv[2]), Path(sys.argv[3]), Path(sys.argv[4])),
        "restore": lambda: restore(Path(sys.argv[2])),
    }
    commands[sys.argv[1]]()
