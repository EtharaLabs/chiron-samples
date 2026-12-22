#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
# Run: PYTHONDONTWRITEBYTECODE=1 python3 -B apply_reference.py /app/pydatalab
"""Apply the reference unified diff at exact offsets, without fuzzy matching."""
from __future__ import annotations

import platform
import re
import sys
from pathlib import Path
from typing import Final

HUNK: Final = re.compile(rb"@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@.*\n")


class PatchMismatch(Exception):
    """A carrier or starting file does not match its exact preimage.

    The message is the whole state the raiser reports, so the base class carries it.
    """


def apply(tree: Path, patch: bytes) -> None:
    """Validate every hunk before writing any result; reject escaping paths."""
    lock_name = {"x86_64": "uv.amd64.lock", "aarch64": "uv.arm64.lock", "arm64": "uv.arm64.lock"}[platform.machine()]
    lines = patch.splitlines(keepends=True)
    changes: list[tuple[Path, bytes | None, int]] = []
    cursor = 0
    while cursor < len(lines):
        if not lines[cursor].startswith(b"diff --git "):
            cursor += 1
            continue
        start = cursor
        cursor += 1
        while cursor < len(lines) and not lines[cursor].startswith(b"--- "):
            if lines[cursor].startswith(b"diff --git "):
                raise PatchMismatch(f"REFERENCE-PREIMAGE-MISMATCH:header:{cursor}")
            cursor += 1
        if cursor + 1 >= len(lines) or not lines[cursor + 1].startswith(b"+++ "):
            raise PatchMismatch(f"REFERENCE-PREIMAGE-MISMATCH:header:{cursor}")
        old = lines[cursor][4:].rstrip(b"\n").decode()
        new = lines[cursor + 1][4:].rstrip(b"\n").decode()
        name = old if new == "/dev/null" else new
        relative = Path(name[2:])
        target = tree / relative
        if name[:2] not in ("a/", "b/") or relative.is_absolute() or ".." in relative.parts:
            raise PatchMismatch(f"REFERENCE-PREIMAGE-MISMATCH:{name}:{cursor}")
        if not target.resolve().is_relative_to(tree.resolve()) or target.is_symlink():
            raise PatchMismatch(f"REFERENCE-PREIMAGE-MISMATCH:{name}:{cursor}")
        original = [] if old == "/dev/null" else target.read_bytes().splitlines(keepends=True)
        if old == "/dev/null" and target.exists():
            raise PatchMismatch(f"REFERENCE-PREIMAGE-MISMATCH:{name}:0")
        mode = target.stat().st_mode & 0o777 if target.exists() else 0o644
        for header in lines[start:cursor]:
            if header.startswith((b"new file mode ", b"new mode ")):
                mode = int(header.split()[-1], 8) & 0o777
        cursor += 2
        position = 0
        result: list[bytes] = []
        while cursor < len(lines) and lines[cursor].startswith(b"@@ "):
            match = HUNK.fullmatch(lines[cursor])
            if match is None:
                raise PatchMismatch(f"REFERENCE-PREIMAGE-MISMATCH:{name}:{cursor}")
            old_at, old_count, new_at, new_count = (int(v) if v is not None else 1 for v in match.groups())
            offset = old_at - 1 if old_count else old_at
            if offset < position or offset > len(original):
                raise PatchMismatch(f"REFERENCE-PREIMAGE-MISMATCH:{name}:{old_at}")
            result.extend(original[position:offset])
            if len(result) != (new_at - 1 if new_count else new_at):
                raise PatchMismatch(f"REFERENCE-PREIMAGE-MISMATCH:{name}:{new_at}")
            position = offset
            removed = added = 0
            cursor += 1
            while cursor < len(lines) and lines[cursor][:1] in (b" ", b"+", b"-"):
                prefix, body = lines[cursor][:1], lines[cursor][1:]
                cursor += 1
                if cursor < len(lines) and lines[cursor].startswith(b"\\ No newline at end of file"):
                    body = body.removesuffix(b"\n")
                    cursor += 1
                if prefix in (b" ", b"-"):
                    if position >= len(original) or original[position] != body:
                        raise PatchMismatch(f"REFERENCE-PREIMAGE-MISMATCH:{name}:{position + 1}")
                    position += 1
                    removed += 1
                if prefix in (b" ", b"+"):
                    result.append(body)
                    added += 1
            if (removed, added) != (old_count, new_count):
                raise PatchMismatch(f"REFERENCE-PREIMAGE-MISMATCH:{name}:{cursor}")
        result.extend(original[position:])
        changes.append((target, None if new == "/dev/null" else b"".join(result), mode))
    if not changes:
        raise PatchMismatch(f"REFERENCE-PREIMAGE-MISMATCH:empty-patch:0")
    for path, content, mode in changes:
        if content is None:
            path.unlink()
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content)
            path.chmod(mode)
    (tree / "uv.lock").write_bytes((tree / lock_name).read_bytes())


if __name__ == "__main__":
    apply(Path(sys.argv[1]), Path(__file__).with_name("reference.patch").read_bytes())
