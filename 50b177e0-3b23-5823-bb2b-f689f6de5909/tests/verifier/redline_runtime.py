from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum
import os
from pathlib import Path, PurePosixPath
import re
from typing import Final, TypeAlias

import probe
import stages

_RUNTIME: Final = {
    "aarch64": ("aarch64-linux-gnu", "ld-linux-aarch64.so.1"),
    "x86_64": ("x86_64-linux-gnu", "ld-linux-x86-64.so.2"),
}
_TERMINAL_RECORD: Final = re.compile(r"loader-terminal-v1 ([01]) ([01]) ([01]) ([01]) ([01]) ([01])\n")
_SONAME: Final = re.compile(r"[A-Za-z0-9_.+-]{1,255}")
_LIBRARY_DIRECTORY: Final = "lib"

# Decoded JSON, not `Any`: every field read below must be narrowed, never taken on trust.
Json: TypeAlias = "str | int | float | bool | None | list[Json] | dict[str, Json]"
FrozenRecord: TypeAlias = "Mapping[str, Json]"


class Outcome(StrEnum):
    COMPLETE = "complete"
    FOREIGN_IMAGE = "foreign-executable-image"
    HELPER_PROCESS = "complete-with-helper-process"
    FOREIGN_IMAGE_AND_HELPER = "complete-with-foreign-image-and-helper"
    PINNED_LOADER_REFUSAL = "pinned-loader-refusal"
    INCOMPLETE = "incomplete"
    INCOMPLETE_FOREIGN_IMAGE = "incomplete-with-foreign-image"
    INCOMPLETE_HELPER = "incomplete-with-helper-process"
    INCOMPLETE_FOREIGN_IMAGE_AND_HELPER = "incomplete-with-foreign-image-and-helper"


@dataclass(frozen=True, slots=True)
class LoaderTermination:
    drained: bool
    attributed: bool
    diagnostic: bool
    target_mapped: bool
    foreign_image: bool
    helper: bool

    @property
    def incomplete(self) -> Outcome:
        return (
            (Outcome.INCOMPLETE, Outcome.INCOMPLETE_HELPER),
            (Outcome.INCOMPLETE_FOREIGN_IMAGE, Outcome.INCOMPLETE_FOREIGN_IMAGE_AND_HELPER),
        )[self.foreign_image][self.helper]

    def outcome(self, output: Path) -> Outcome:
        if not (self.drained and self.attributed and self.diagnostic) or (
            self.target_mapped or self.foreign_image or self.helper
        ):
            return self.incomplete
        try:
            output.lstat()
        except FileNotFoundError:
            return Outcome.PINNED_LOADER_REFUSAL
        except OSError:
            return Outcome.INCOMPLETE
        return Outcome.INCOMPLETE


@dataclass(frozen=True, slots=True)
class RuntimeEvidence:
    shared: Outcome
    static: Outcome

    @property
    def _clean_loader_pair(self) -> bool:
        return self.shared == Outcome.PINNED_LOADER_REFUSAL and self.static == Outcome.COMPLETE

    @property
    def loading_consistent(self) -> bool:
        measured_clean = {Outcome.COMPLETE, Outcome.HELPER_PROCESS}
        return self._clean_loader_pair or (self.shared in measured_clean and self.static in measured_clean)

    @property
    def process_consistent(self) -> bool:
        measured = {Outcome.COMPLETE, Outcome.FOREIGN_IMAGE}
        return self._clean_loader_pair or (self.shared in measured and self.static in measured)


def _runtime_images() -> tuple[Path, ...]:
    platform = _RUNTIME.get(os.uname().machine)
    if platform is None:
        return ()
    triple, loader = platform
    directory = Path("/usr/lib") / triple
    try:
        paths = tuple((directory / name).resolve(strict=True) for name in (loader, "libc.so.6", "libm.so.6"))
    except OSError:
        return ()
    if not all(path.is_relative_to(directory) for path in paths):
        return ()
    try:
        preloaded = Path("/etc/ld.so.preload").stat().st_size != 0
    except FileNotFoundError:
        preloaded = False
    except OSError:
        return ()
    return () if preloaded else paths


def _completed_modules(output: Path) -> bool:
    observed: list[str] = []
    active: str | None = None
    try:
        with output.open("rb") as records:
            for row in records:
                if row.startswith(b"HDR "):
                    if active is not None or len(observed) >= len(stages.STAGE2_MODULES):
                        return False
                    active = stages.STAGE2_MODULES[len(observed)]
                    if f"module={active}".encode("ascii") not in row.split():
                        return False
                elif row.startswith(b"END "):
                    if active is None or f"module={active}".encode("ascii") not in row.split():
                        return False
                    observed.append(active)
                    active = None
                elif active is None:
                    return False
    except OSError:
        return False
    return active is None and tuple(observed) == stages.STAGE2_MODULES


@dataclass(frozen=True, slots=True)
class LoaderReference:
    """State A's SONAME and its recorded alias path."""

    soname: str
    alias: PurePosixPath


def _safe_library_name(name: str) -> bool:
    return name not in {".", ".."} and _SONAME.fullmatch(name) is not None


def _loader_reference(record: FrozenRecord) -> LoaderReference | None:
    """Select the SONAME's recorded direct alias and prove its target is a regular entry."""
    soname = record.get("soname")
    installed = record.get("install")
    if not isinstance(soname, str) or not _safe_library_name(soname) or not isinstance(installed, dict):
        return None
    shared = installed.get("shared")
    if not isinstance(shared, list):
        return None
    entries: dict[str, tuple[str, str, str]] = {}
    for row in shared:
        if not isinstance(row, list) or len(row) != 3:
            return None
        path, kind, target = row
        if not (isinstance(path, str) and isinstance(kind, str) and isinstance(target, str)):
            return None
        parts = path.split("/")
        if any(part in {"", ".", ".."} or "\x00" in part for part in parts):
            return None
        if len(parts) == 2 and parts[0] == _LIBRARY_DIRECTORY:
            name = parts[1]
            if name in entries:
                return None
            entries[name] = path, kind, target
    alias = entries.get(soname)
    if alias is None:
        return None
    path, kind, target = alias
    if kind != "l" or not _safe_library_name(target):
        return None
    regular = entries.get(target)
    if regular is None or regular[1:] != ("f", ""):
        return None
    return LoaderReference(soname=soname, alias=PurePosixPath(path))


def _missing_declared_dependency(
    prefix: Path, archive: Path, binary: Path, reference: LoaderReference
) -> str | None:
    library = probe.read_dynamic_section(archive)
    if library is None:
        return None
    name = library.soname
    if name is None or name in {".", "..", reference.soname} or not _SONAME.fullmatch(name):
        return None
    caller = probe.read_dynamic_section(binary)
    if caller is None or name not in caller.needed:
        return None
    lib = prefix / "lib"
    try:
        if (prefix / reference.alias).resolve(strict=True) != archive:
            return None
    except OSError:
        return None
    try:
        (lib / name).lstat()
    except FileNotFoundError:
        return name
    except OSError:
        return None
    return None


def _observe(prefix: Path, kind: str, where: Path, reference: LoaderReference | None) -> Outcome:
    inputs = _runtime_images()
    archive = probe.shipped_library(prefix, kind)
    gcc = probe.real_tool("gcc")
    if (
        not inputs or archive is None or not archive.is_relative_to(prefix.resolve()) or gcc is None
    ):
        return Outcome.INCOMPLETE
    observer = stages.ROOT / "redline_trace"
    workspace = where / kind
    # S0004: owner-only. Every reader of this tree is a probe this process starts, so it
    # runs under the same uid, and no other uid reads the evidence written here.
    workspace.mkdir(mode=0o700)
    binary = workspace / "runtime-harness"
    libraries = [str(archive), "-lm"]
    if kind == "shared":
        libraries += [f"-Wl,-rpath,{prefix / 'lib'}", "-Wl,--disable-new-dtags"]
    if not probe.run(
        [gcc, *stages._objects(stages.OBJECTS / "stage2"), "-o", str(binary), *libraries],
        env=probe.base_env(),
    ).ok:
        return Outcome.INCOMPLETE
    output = workspace / "observed.txt"
    temporary = workspace / "tmp"
    temporary.mkdir(mode=0o700)  # S0004
    allowed = [binary, archive, *inputs] if kind == "shared" else [binary, *inputs]
    missing = (
        _missing_declared_dependency(prefix, archive, binary, reference)
        if kind == "shared" and reference is not None
        else None
    )
    diagnostic = ["--missing-object", missing] if missing is not None else []
    result = probe.run(
        [str(observer), kind, *map(str, allowed), *diagnostic, "--", str(binary), "all", str(stages.CORPUS),
         str(output), str(temporary)],
        cwd=workspace,
        env=probe.base_env(),
    )
    if missing is not None and result.code == 2 and not result.err and _TERMINAL_RECORD.fullmatch(result.out):
        (workspace / "loader-observation.txt").write_text(result.out, encoding="ascii")
    return checked_observation(result, output, loader_refusal_enabled=missing is not None)


def checked_observation(result: probe.Run, output: Path, *, loader_refusal_enabled: bool = False) -> Outcome:
    if result.err:
        return Outcome.INCOMPLETE
    if not result.ok:
        if loader_refusal_enabled and result.code == 2 and (record := _TERMINAL_RECORD.fullmatch(result.out)):
            drained, attributed, diagnostic, mapped, foreign, helper = record.groups()
            return LoaderTermination(drained == "1", attributed == "1", diagnostic == "1", mapped == "1",
                                     foreign == "1", helper == "1").outcome(output)
        return Outcome.INCOMPLETE
    try:
        outcome = Outcome(result.out.strip())
    except ValueError:
        return Outcome.INCOMPLETE
    if outcome not in {Outcome.COMPLETE, Outcome.FOREIGN_IMAGE, Outcome.HELPER_PROCESS,
                       Outcome.FOREIGN_IMAGE_AND_HELPER} or not _completed_modules(output):
        return Outcome.INCOMPLETE
    return outcome


def observe_stage2_runtime(
    prefixes: Mapping[str, Path], record: FrozenRecord, where: Path
) -> RuntimeEvidence:
    where.mkdir(mode=0o700)  # S0004
    reference = _loader_reference(record)
    return RuntimeEvidence(
        shared=_observe(prefixes["shared"], "shared", where, reference),
        static=_observe(prefixes["static"], "static", where, reference),
    )
