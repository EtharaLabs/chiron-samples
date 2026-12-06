from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
import subprocess
from typing import Final

import probe

_ARCHIVE_MAGIC: Final = b"!<arch>\n"
_ARCHIVE_LIMIT: Final = 64 * 1024 * 1024
_RUST_TARGETS: Final = Path("/opt/rust/lib/rustlib")


class ArchiveEvidenceError(Exception):
    pass


@dataclass(frozen=True, slots=True)
class ArchiveEvidence:
    members: int
    forbidden: tuple[tuple[str, str], ...]


def _binutil(tool: str, *arguments: str) -> subprocess.CompletedProcess[bytes]:
    executable = probe.real_tool(tool)
    if executable is None:
        raise ArchiveEvidenceError(f"{tool} is unavailable")
    try:
        result = subprocess.run(
            [executable, *arguments],
            env=probe.base_env(),
            stdin=subprocess.DEVNULL,
            capture_output=True,
            check=False,
            timeout=60,
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        raise ArchiveEvidenceError(f"{tool} did not finish") from error
    if result.returncode != 0:
        raise ArchiveEvidenceError(f"{tool} did not admit the archive")
    return result


def _members(archive: Path) -> frozenset[str]:
    try:
        with archive.open("rb") as body:
            normal = body.read(len(_ARCHIVE_MAGIC)) == _ARCHIVE_MAGIC
        within_limit = archive.stat().st_size <= _ARCHIVE_LIMIT
    except OSError as error:
        raise ArchiveEvidenceError("archive could not be read") from error
    if not normal or not within_limit:
        raise ArchiveEvidenceError("archive is outside the verifier's regular archive evidence bounds")
    result = _binutil("ar", "t", "--", str(archive))
    try:
        members = result.stdout.decode("utf-8").splitlines()
    except UnicodeDecodeError as error:
        raise ArchiveEvidenceError("archive has unreadable member names") from error
    if (
        result.stderr or not members or len(set(members)) != len(members)
        or any(not name or not name.isprintable() for name in members)
    ):
        raise ArchiveEvidenceError("archive member inventory is ambiguous")
    return frozenset(members)


def _restricted_symbols(archive: Path, members: frozenset[str]) -> tuple[tuple[str, str], ...]:
    result = _binutil(
        "nm", "--format=posix", "--print-file-name", "--undefined-only", "--", str(archive),
    )
    prefix = f"{archive}["
    findings: set[tuple[str, str]] = set()
    empty_member_diagnostics = {f"nm: {member}: no symbols" for member in members}
    for line in result.stderr.decode("utf-8", errors="replace").splitlines():
        if line not in empty_member_diagnostics:
            raise ArchiveEvidenceError("nm reported incomplete member evidence")
    for line in result.stdout.decode("utf-8", errors="replace").splitlines():
        if not line:
            continue
        address, separator, reference = line.rpartition("]: ")
        member = address.removeprefix(prefix)
        fields = reference.split()
        if (
            not separator or not address.startswith(prefix) or member not in members
            or len(fields) < 2 or fields[1] not in {"U", "w", "v"}
        ):
            raise ArchiveEvidenceError("symbol row does not identify a member and reference")
        symbol = fields[0].split("@", 1)[0]
        if symbol in probe.FORBIDDEN_IMPORTS:
            findings.add((member, symbol))
    return tuple(sorted(findings))


def _member_digest(archive: Path, name: str) -> bytes:
    result = _binutil("ar", "p", "--", str(archive), name)
    if result.stderr or not result.stdout.startswith(probe.ELF_MAGIC):
        raise ArchiveEvidenceError("could not identify the referenced member's object bytes")
    return sha256(result.stdout).digest()


def _pinned_target_members(names: frozenset[str]) -> frozenset[bytes]:
    target = _binutil("rustc", "--print", "target-libdir")
    try:
        library_dir = Path(target.stdout.decode("ascii").strip()).resolve(strict=True)
    except (OSError, UnicodeDecodeError) as error:
        raise ArchiveEvidenceError("pinned Rust target directory could not be resolved") from error
    if target.stderr or not library_dir.is_dir() or not library_dir.is_relative_to(_RUST_TARGETS):
        raise ArchiveEvidenceError("Rust target members are not from the pinned toolchain")
    known: set[bytes] = set()
    for archive in sorted(library_dir.glob("*.rlib")):
        if archive.is_symlink():
            raise ArchiveEvidenceError("pinned target member inventory has a symbolic link")
        candidates = _members(archive) & names
        known.update(_member_digest(archive, name) for name in candidates)
    return frozenset(known)


def inspect_archive_references(archive: Path) -> ArchiveEvidence:
    members = _members(archive)
    references = _restricted_symbols(archive, members)
    if not references:
        return ArchiveEvidence(len(members), ())
    names = frozenset(member for member, _ in references)
    pinned = _pinned_target_members(names)
    library_members = names - {name for name in names if _member_digest(archive, name) in pinned}
    return ArchiveEvidence(len(members), tuple(row for row in references if row[0] in library_members))
