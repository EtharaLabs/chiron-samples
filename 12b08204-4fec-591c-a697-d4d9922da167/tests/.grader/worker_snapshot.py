"""Transfer the frozen source tree to a new worker directory without following links."""

from __future__ import annotations

import io
import tarfile
from pathlib import Path, PurePosixPath
from posixpath import normpath
from tempfile import TemporaryDirectory
from typing import Final

MAX_SNAPSHOT_BYTES: Final = 128 << 20
MAX_ENTRIES: Final = 30_000


class SnapshotError(Exception):
    def __init__(self, path: str, problem: str) -> None:
        super().__init__(f"invalid source snapshot entry {path!r}: {problem}")


def _admit(entry: tarfile.TarInfo, entries: dict[PurePosixPath, bool]) -> None:
    path = PurePosixPath(entry.name)
    if not path.parts or path.is_absolute() or ".." in path.parts or str(path) != entry.name:
        raise SnapshotError(entry.name, "noncanonical relative path")
    if path in entries or len(entries) >= MAX_ENTRIES:
        raise SnapshotError(entry.name, "duplicate path or entry limit")
    if path.parent != PurePosixPath(".") and entries.get(path.parent) is not True:
        raise SnapshotError(entry.name, "parent is not a previously emitted directory")
    if entry.issym():
        target = PurePosixPath(normpath(str(path.parent / entry.linkname)))
        if not entry.linkname or target.is_absolute() or target.parts[:1] == ("..",):
            raise SnapshotError(entry.name, "link leaves the source tree")
    elif not (entry.isfile() or entry.isdir()):
        raise SnapshotError(entry.name, "not a file, directory or symlink")
    if entry.sparse is not None or not 0 <= entry.size <= MAX_SNAPSHOT_BYTES:
        raise SnapshotError(entry.name, "unsupported sparse file or size")
    entries[path] = entry.isdir()


def freeze(root: Path) -> bytes:
    """Package only an already isolated, non-running source tree."""
    if root.is_symlink() or not root.is_dir():
        raise SnapshotError(str(root), "source root is not a directory")
    entries: dict[PurePosixPath, bool] = {}
    total = 0
    with io.BytesIO() as payload, tarfile.open(fileobj=payload, mode="w", dereference=False) as out:
        for source in sorted(root.rglob("*")):
            relative = source.relative_to(root).as_posix()
            entry = out.gettarinfo(source, arcname=relative)
            if entry.islnk():
                entry.type = tarfile.REGTYPE
                entry.linkname = ""
                entry.size = source.stat(follow_symlinks=False).st_size
            _admit(entry, entries)
            total += entry.size
            if total > MAX_SNAPSHOT_BYTES:
                raise SnapshotError(relative, "snapshot exceeds its total data limit")
            entry.uid = entry.gid = entry.mtime = 0
            entry.uname = entry.gname = ""
            entry.mode &= 0o777
            if entry.isfile():
                with source.open("rb") as handle:
                    out.addfile(entry, handle)
            else:
                out.addfile(entry)
            if payload.tell() > MAX_SNAPSHOT_BYTES:
                raise SnapshotError(relative, "snapshot exceeds its encoded size limit")
        out.close()
        if payload.tell() > MAX_SNAPSHOT_BYTES:
            raise SnapshotError(".", "snapshot exceeds its encoded size limit")
        return payload.getvalue()


def unpack(payload: bytes, destination: Path) -> None:
    """Admit the complete archive before installing it at a previously unused path."""
    if len(payload) > MAX_SNAPSHOT_BYTES:
        raise SnapshotError(".", "snapshot exceeds its encoded size limit")
    if destination.exists() or destination.is_symlink():
        raise SnapshotError(str(destination), "snapshot destination already exists")
    entries: dict[PurePosixPath, bool] = {}
    with tarfile.open(fileobj=io.BytesIO(payload), mode="r:") as archive:
        for entry in archive:
            _admit(entry, entries)
        with TemporaryDirectory(prefix="source-", dir=destination.parent) as directory:
            tree = Path(directory) / "tree"
            tree.mkdir()
            archive.extractall(tree, filter="data")
            tree.rename(destination)
