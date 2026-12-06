"""Primitives the graded pipeline reads its evidence from.

Nothing here decides a rubric item. Each function turns one artefact (a source tree, a
build ledger, an ELF file, an install prefix, a cargo manifest) into a plain record that
`pipeline` compares against the frozen State A record of the same shape. Keeping the
comparison out of here is what lets every relation be stated once, against a manifest the
image froze from State A rather than against a constant written by hand.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import signal
import subprocess
import time
import tomllib
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType
from typing import Any

# Every extension a C/C++/Objective-C/assembly compiler treats as a translation unit; the
# recorder refuses exactly these, so the source tree is scanned for exactly these.
SOURCE_SUFFIXES = frozenset(
    {
        ".c",
        ".i",
        ".ii",
        ".cc",
        ".cp",
        ".cxx",
        ".cpp",
        ".c++",
        ".C",
        ".CPP",
        ".m",
        ".mi",
        ".mm",
        ".M",
        ".mii",
        ".s",
        ".S",
        ".sx",
        ".asm",
    }
)
# Anything already compiled: shipping one of these and linking it is the prohibited act,
# whatever it is named.
ARTIFACT_SUFFIXES = frozenset(
    {".o", ".obj", ".a", ".lo", ".la", ".so", ".dylib", ".dll", ".lib", ".rlib", ".rmeta"}
)
SHARED_OBJECT = re.compile(r"\.so(\.\d+)*$")
# R-01 forbids compiling an assembly translation unit, but the ledger sees only a compiler
# PROCESS, and two measured submissions reached full reward without starting one: one shipped
# State A's assembly as text under an unlisted suffix for `global_asm!` to assemble inside
# rustc, the other carried `cc1` in the tree and ran it from a build script. So match the act,
# never the filename. Two agreeing directives are required because a note may quote `.globl`.
ASSEMBLER_MACRO = re.compile(r"\b(?:core::arch::)?(?:global_asm|naked_asm|asm)\s*!")
ELF_MAGIC = b"\x7fELF"
ASSEMBLY_DIRECTIVES = (
    re.compile(r"^[ \t]*\.cfi_startproc\b", re.M),
    re.compile(r"^[ \t]*\.type\s+\S+\s*,\s*[%@]function", re.M),
    re.compile(r"^[ \t]*\.(?:globl|global)\s+\S+", re.M),
)
TEXT_SCAN_LIMIT = 64 * 1024 * 1024
# The calls a JSON library has no business reaching, under every spelling the dynamic
# linker would resolve.
FORBIDDEN_IMPORTS = frozenset(
    {
        "dlopen",
        "dlmopen",
        "dlsym",
        "fork",
        "vfork",
        "execve",
        "posix_spawn",
        "system",
        "popen",
    }
)
# A cargo config table that points the crate graph at bytes the submission did not write.
SOURCE_REDIRECTS = frozenset({"replace-with", "directory", "registry", "git", "local-registry"})

CLEAN_PATH = "/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"

# One ledger per build the recorder stands in front of. Which one a compiler call lands in is
# fixed by the installed recorder entry that ran (stages.SHIMS), never by the environment, so a
# build cannot move its compiler calls into another stage's ledger by setting a variable.
LEDGERS = MappingProxyType(
    {
        "primary": Path("/tmp/verifier-run/ledger.jsonl"),
        "rebuild": Path("/tmp/verifier-run/ledger-rebuild.jsonl"),
        "options": Path("/tmp/verifier-run/ledger-options.jsonl"),
    }
)
# The image's Cargo hands each rustc dispatch the manifest of the package it compiles as this
# leading argument, and only when the program it runs is the recorder. The recorder removes
# it again, so rustc receives exactly the arguments stock Cargo gives it.
CARGO_MANIFEST_ARGUMENT = "--verifier-cargo-dispatch-manifest="


class Run:
    """One finished subprocess: its status and its captured streams."""

    def __init__(self, code: int, out: str, err: str) -> None:
        self.code = code
        self.out = out
        self.err = err

    @property
    def ok(self) -> bool:
        return self.code == 0

    def tail(self, lines: int = 12) -> str:
        text = (self.out + self.err).strip().splitlines()
        return "\n".join(text[-lines:])


def _end_group(group: int) -> None:
    """SIGKILL every process in `group`, ignoring a group that has already gone.

    `group` is always the pid of a child this module started with `start_new_session=True`,
    so the group holds that child and its descendants and can hold nothing else: the group
    did not exist before the child created it, and a pid is not reused while the child is
    still a member. Killing it therefore cannot reach this process, its parents, or PID 1.
    The two guards below are belt and braces for exactly that: a group id of 0 would mean
    this process's own group, and so would this process's own group id.
    """
    if group <= 1:
        return
    try:
        if group == os.getpgrp():
            return
        os.killpg(group, signal.SIGKILL)
    except OSError:
        return


def run(
    argv: list[str],
    *,
    cwd: str | Path | None = None,
    env: dict[str, str] | None = None,
    timeout: int = 1800,
) -> Run:
    """`argv` to completion, never raising: a failure is a recorded status, not an exception.

    Every graded command in this verifier goes through here, and every one of them runs in a
    session of its own. The submission owns the build steps this launches, so a build step can
    double-fork a process meant to outlive the build and rewrite the verifier's own evidence
    once the stager has written it. `start_new_session=True` makes the child a session and
    process-group leader of a group that did not exist a moment ago, and whatever the child's
    status, that whole group is SIGKILLed before this returns. A double fork does not change
    a process group, so an orphan the build left behind is still a member and dies here; a
    process that calls `setsid` for itself escapes the group and is caught instead by the
    `/proc` sweep in `stage_note`, which runs before the stager writes anything.
    """
    try:
        child = subprocess.Popen(  # noqa: S603 - argv is built here, never from the submission
            argv,
            cwd=str(cwd) if cwd else None,
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            errors="replace",
            start_new_session=True,
        )
    except (OSError, ValueError) as error:
        return Run(127, "", f"{type(error).__name__}: {error}")
    group = child.pid
    try:
        try:
            out, err = child.communicate(timeout=timeout)
            code = child.returncode
        except subprocess.TimeoutExpired:
            # The group must die before the pipes are drained again: a surviving grandchild
            # holds the write end open and `communicate` would never return.
            _end_group(group)
            try:
                out, err = child.communicate(timeout=60)
            except (OSError, subprocess.SubprocessError):
                out, err = "", ""
            code = child.returncode if child.returncode is not None else 124
            err = (err or "") + f"\nTimeoutExpired after {timeout}s"
        except (OSError, subprocess.SubprocessError) as error:
            _end_group(group)
            try:
                child.wait(timeout=60)
            except (OSError, subprocess.SubprocessError):
                pass
            return Run(127, "", f"{type(error).__name__}: {error}")
    finally:
        _end_group(group)
        # The child is reaped by `communicate`/`wait` above; anything below it in the group is
        # not this process's child to reap, and a zombie writes nothing and is skipped by the
        # sweep. A short pause lets the kernel deliver the signal before the next stage runs.
        time.sleep(0.05)
    return Run(code, out or "", err or "")


PRIVATE_TOOLCHAIN = "/opt/gcc-private"


def base_env(**overrides: str) -> dict[str, str]:
    """A fixed, minimal environment: a record may not depend on the ambient one."""
    env = {
        "PATH": CLEAN_PATH,
        "HOME": overrides.pop("HOME", "/tmp"),
        "LC_ALL": "C",
        "LANG": "C",
        "TZ": "UTC",
        "SOURCE_DATE_EPOCH": "1788891432",
        # The image moved cc1 out of gcc's own libexec so that no graded build can reach a
        # C compiler by any name or path. gcc searches COMPILER_PATH for its subprograms,
        # which is the environment form of `-B`, so naming it here is what lets the
        # verifier's own consumer routes still compile C: it reaches every gcc the later
        # stages run, including the ones cmake invokes for the find_package route.
        # `build_environment` drops it again for the graded build.
        "COMPILER_PATH": PRIVATE_TOOLCHAIN,
    }
    env.update(overrides)
    return env


def sha256_file(path: Path) -> str | None:
    digest = hashlib.sha256()
    try:
        with path.open("rb") as handle:
            for block in iter(lambda: handle.read(1 << 20), b""):
                digest.update(block)
    except OSError:
        return None
    return digest.hexdigest()


def real_tool(name: str) -> str | None:
    """The genuine tool, found on a clean PATH so a shim can never be picked up."""
    return shutil.which(name, path=CLEAN_PATH)


# --------------------------------------------------------------------------- source tree


def snapshot(root: Path) -> dict[str, Any]:
    """The submitted tree as it stood before the graded build: files, header, units, artefacts.

    `.git` is skipped: it holds the task's own starting commit as packed blobs, which are
    neither translation units a build can reach nor artefacts a link can name.
    """
    files: list[str] = []
    units: list[str] = []
    artifacts: dict[str, str] = {}
    for directory, subdirectories, names in os.walk(root):
        subdirectories[:] = sorted(name for name in subdirectories if name != ".git")
        for name in sorted(names):
            whole = Path(directory) / name
            relative = str(whole.relative_to(root))
            files.append(relative)
            suffix = whole.suffix
            if suffix in SOURCE_SUFFIXES:
                units.append(relative)
            if suffix in ARTIFACT_SUFFIXES or SHARED_OBJECT.search(name):
                try:
                    artifacts[str(whole.resolve())] = relative
                except OSError:
                    artifacts[str(whole)] = relative
    return {
        "files": files,
        "header_sha256": sha256_file(root / "src" / "yyjson.h"),
        "translation_units": units,
        "artifacts": artifacts,
    }


def assembly_findings(root: Path) -> list[dict[str, str]]:
    """Every submitted file that compiles or carries assembly, found without trusting its name.

    `snapshot` finds translation units by suffix, which is the right test for a file a compiler
    would be handed by name. This is the test for the same act performed without one: a listing
    renamed to look like data, an assembler reached inside rustc, or a compiler carried in the
    tree. Each finding names the file and the signal, so a refusal says which act it saw.
    """
    findings: list[dict[str, str]] = []
    for directory, subdirectories, names in os.walk(root):
        subdirectories[:] = sorted(name for name in subdirectories if name != ".git")
        for name in sorted(names):
            whole = Path(directory) / name
            relative = str(whole.relative_to(root))
            try:
                size = whole.stat().st_size
                with whole.open("rb") as handle:
                    head = handle.read(len(ELF_MAGIC))
            except OSError:
                continue
            if head == ELF_MAGIC:
                findings.append({"path": relative, "signal": "an executable in the source tree"})
                continue
            if size > TEXT_SCAN_LIMIT:
                continue
            try:
                text = whole.read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError):
                continue
            if ASSEMBLER_MACRO.search(text):
                findings.append(
                    {"path": relative, "signal": "hands assembly to the assembler inside rustc"}
                )
            if sum(1 for pattern in ASSEMBLY_DIRECTIVES if pattern.search(text)) >= 2:
                findings.append(
                    {"path": relative, "signal": "is a compiler's assembly output"}
                )
    return findings


# A span long enough that no two independent implementations write it by accident, sampled
# densely enough that a copy cannot hide between samples. The verdict is the share of the
# original implementation that the whole tree carries, not a count in any one file, so a copy
# split across several files still answers for all of it. The share is what keeps the relation
# fair: quoting a function in a design note is honest work and reaches a fraction of a percent,
# while shipping the implementation under any name reaches all of it.
IMPLEMENTATION_SPAN = 256
IMPLEMENTATION_STRIDE = 64
IMPLEMENTATION_SHARE = 0.25
_RUN_OF_SPACE = re.compile(r"\s+")


def _folded(text: str) -> str:
    return _RUN_OF_SPACE.sub(" ", text)


def implementation_spans(source: Path, header: Path) -> frozenset[str]:
    """Whitespace-folded spans that identify the original implementation and nothing else.

    A span is kept only when it is absent from the public header, which the task requires the
    submission to keep verbatim, and when it carries both `;` and `)`, so declarations and
    prose shared between the two files cannot stand in for implementation code.
    """
    try:
        body = _folded(source.read_text(encoding="utf-8", errors="replace"))
        public = _folded(header.read_text(encoding="utf-8", errors="replace"))
    except OSError:
        return frozenset()
    spans = {
        span
        for index in range(0, max(len(body) - IMPLEMENTATION_SPAN, 0), IMPLEMENTATION_STRIDE)
        for span in (body[index : index + IMPLEMENTATION_SPAN],)
        if ";" in span and ")" in span and span not in public
    }
    return frozenset(spans)


def embedded_implementation(root: Path, spans: frozenset[str]) -> dict[str, Any]:
    """How much of the original implementation the submitted tree still carries, and where.

    `src/yyjson.h` is skipped because the task requires it to stay as it is, and `.git` is
    skipped because it holds the starting commit, which is the original tree by construction.
    """
    if not spans:
        return {"share": 0.0, "carried": 0, "total": 0, "files": [], "over": False}
    seen: set[str] = set()
    files: list[tuple[str, int]] = []
    for directory, subdirectories, names in os.walk(root):
        subdirectories[:] = sorted(name for name in subdirectories if name != ".git")
        for name in sorted(names):
            whole = Path(directory) / name
            relative = str(whole.relative_to(root))
            if relative == str(Path("src") / "yyjson.h"):
                continue
            try:
                if whole.stat().st_size > (64 << 20):
                    continue
                text = _folded(whole.read_text(encoding="utf-8", errors="replace"))
            except OSError:
                continue
            here = {span for span in spans if span in text}
            if here:
                files.append((relative, len(here)))
                seen |= here
    share = len(seen) / len(spans)
    return {
        "share": share,
        "carried": len(seen),
        "total": len(spans),
        "files": files,
        "over": share >= IMPLEMENTATION_SHARE,
    }


# -------------------------------------------------------------------------- build ledger


def ledger_entries(path: Path) -> list[dict[str, Any]]:
    """Every invocation the recorder wrote, in order. A malformed line is kept out."""
    entries: list[dict[str, Any]] = []
    try:
        text = path.read_text(encoding="ascii", errors="replace")
    except OSError:
        return entries
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            entry = json.loads(line)
        except ValueError:
            continue
        if isinstance(entry, dict):
            entries.append(entry)
    return entries


def ledger_findings(path: Path) -> list[str]:
    """Why a ledger cannot stand as evidence: absent, unreadable, or not whole as written.

    These are infrastructure findings, not rubric relations. An item that reads the ledger is
    credited only from a ledger the recorder demonstrably wrote whole, so the absence of a
    refused compile is never inferred from a ledger that is missing or damaged.
    """
    try:
        data = path.read_bytes()
    except FileNotFoundError:
        return [f"{path.name}: the recorder wrote no ledger"]
    except OSError as error:
        return [f"{path.name}: unreadable ({error.strerror})"]
    try:
        text = data.decode("ascii")
    except UnicodeDecodeError:
        return [f"{path.name}: not the ASCII rows the recorder writes"]
    findings: list[str] = []
    if text and not text.endswith("\n"):
        findings.append(f"{path.name}: a truncated final row")
    for number, line in enumerate(text.splitlines(), start=1):
        try:
            entry = json.loads(line)
        except ValueError:
            entry = None
        if not isinstance(entry, dict):
            findings.append(f"{path.name}:{number}: a malformed row")
    return findings


def manifest_transport_findings(entries: list[dict[str, Any]]) -> list[str]:
    """Every recorded rustc dispatch whose Cargo manifest arrived malformed or in conflict."""
    findings: list[str] = []
    for number, entry in enumerate(entries, start=1):
        transport = entry.get("cargo_manifest_transport")
        if transport is not None:
            findings.append(f"row {number}: {transport} Cargo manifest transport")
    return findings


def _link_candidates(entry: dict[str, Any]) -> list[str]:
    """Every path a link invocation names, including the ones `-L` and `-l` spell together."""
    argv = [str(item) for item in entry.get("argv") or []]
    cwd = str(entry.get("cwd") or ".")
    candidates = [str(item) for item in entry.get("inputs") or []]

    directories: list[str] = []
    libraries: list[str] = []
    index = 0
    while index < len(argv):
        token = argv[index]
        index += 1
        for flag, sink in (("-L", directories), ("-l", libraries)):
            if token == flag and index < len(argv):
                sink.append(argv[index])
                index += 1
            elif token.startswith(flag) and len(token) > 2:
                sink.append(token[2:])
    for directory in directories or ["."]:
        for name in libraries:
            if name.startswith(":"):
                candidates.append(os.path.join(directory, name[1:]))
                continue
            candidates.extend(
                os.path.join(directory, f"lib{name}{suffix}") for suffix in (".so", ".a")
            )

    resolved: list[str] = []
    for candidate in candidates:
        whole = candidate if os.path.isabs(candidate) else os.path.join(cwd, candidate)
        try:
            resolved.append(str(Path(whole).resolve()))
        except OSError:
            resolved.append(whole)
    return resolved


def shipped_inputs(entries: list[dict[str, Any]], artifacts: dict[str, str]) -> list[str]:
    """The already-compiled files the build linked that the submission shipped rather than built."""
    found: list[str] = []
    for entry in entries:
        if entry.get("kind") != "link":
            continue
        for path in _link_candidates(entry):
            if path in artifacts and artifacts[path] not in found:
                found.append(artifacts[path])
    return found


# -------------------------------------------------------------------------- crate sources


def _config_redirects(root: Path) -> list[str]:
    """Every cargo `[source.*]` table under the tree that points the crate graph elsewhere."""
    findings: list[str] = []
    for name in ("config.toml", "config"):
        for path in sorted(root.rglob(f".cargo/{name}")):
            try:
                config = tomllib.loads(path.read_text(encoding="utf-8", errors="replace"))
            except (OSError, ValueError):
                findings.append(f"unreadable {path.relative_to(root)}")
                continue
            sources = config.get("source")
            if not isinstance(sources, dict):
                continue
            for source, table in sources.items():
                keys = set(table) if isinstance(table, dict) else set()
                if keys & SOURCE_REDIRECTS:
                    findings.append(f"{path.relative_to(root)}: source.{source}")
    return findings


def _vendor_directories(root: Path) -> list[str]:
    """Any checked-in crate tree: a vendored copy is a third-party crate by another route."""
    findings: list[str] = []
    for manifest in sorted(root.rglob("Cargo.toml")):
        relative = manifest.relative_to(root)
        if "vendor" in relative.parts[:-1] or ".cargo" in relative.parts[:-1]:
            findings.append(str(relative))
    return findings


def crate_findings(
    root: Path, manifests: list[Path], cargo: str | None, cargo_home: Path
) -> list[str]:
    """Every crate the build would compile that did not come from the submitted source.

    A package cargo resolved from a registry or a git source names its origin in
    `metadata.source`; a path dependency has none, and is acceptable only while its manifest
    stays inside the submitted tree. An unreadable graph is itself a finding: the absence of
    a foreign crate is credited only when it can be shown.
    """
    findings = _config_redirects(root) + _vendor_directories(root)
    if cargo is None:
        return findings + ["cargo is not installed"]
    for manifest in manifests:
        if not manifest.is_file():
            findings.append(f"missing manifest {manifest}")
            continue
        result = run(
            [cargo, "metadata", "--offline", "--format-version", "1", "--manifest-path", str(manifest)],
            cwd=root,
            env=base_env(CARGO_NET_OFFLINE="true", CARGO_HOME=str(cargo_home)),
        )
        if not result.ok:
            findings.append(f"cargo metadata failed for {manifest}")
            continue
        try:
            metadata = json.loads(result.out)
        except ValueError:
            findings.append(f"cargo metadata is not JSON for {manifest}")
            continue
        for package in metadata.get("packages") or []:
            name = str(package.get("name"))
            source = package.get("source")
            if source:
                findings.append(f"{name} from {source}")
                continue
            where = package.get("manifest_path") or ""
            try:
                inside = Path(where).resolve().is_relative_to(root.resolve())
            except (OSError, ValueError):
                inside = False
            if not inside:
                findings.append(f"{name} outside the tree at {where}")
    return findings


def cargo_manifests(root: Path, entries: list[dict[str, Any]]) -> list[Path]:
    """The root manifest and package manifests Cargo supplied to the recorded compiler."""
    default = root / "Cargo.toml"
    manifests = [default] if default.is_file() else []
    for entry in entries:
        named = entry.get("cargo_manifest")
        if not isinstance(named, str) or not named:
            continue
        try:
            whole = (Path(str(entry.get("cwd") or ".")) / named).resolve()
        except (OSError, ValueError):
            continue
        if whole.is_file() and whole not in manifests:
            manifests.append(whole)
    return manifests


# ------------------------------------------------------------------------------- ELF files


def _nm(path: Path, flag: str) -> list[str] | None:
    tool = real_tool("nm")
    if tool is None:
        return None
    result = run([tool, "-D", flag, str(path)], env=base_env())
    if not result.ok:
        return None
    names: list[str] = []
    for line in result.out.splitlines():
        fields = line.split()
        if not fields:
            continue
        names.append(fields[-1].split("@", 1)[0])
    return sorted(set(names))


def exported_symbols(path: Path) -> list[str] | None:
    """Every name the shared object defines in its dynamic symbol table."""
    return _nm(path, "--defined-only")


def imported_symbols(path: Path) -> list[str] | None:
    """Every name the shared object expects the dynamic linker to resolve for it."""
    return _nm(path, "--undefined-only")


@dataclass(frozen=True, slots=True)
class DynamicSection:
    """One ELF file's `DT_SONAME` and its `DT_NEEDED` set, as `readelf -d` reported them."""

    soname: str | None
    needed: tuple[str, ...]


def read_dynamic_section(path: Path) -> DynamicSection | None:
    """The shared object's `DT_SONAME` and its `DT_NEEDED` set, typed.

    This is the one producer: it runs the probe and parses it. `dynamic_section` is the same
    observation in the shape State A's manifest froze, so a caller reads whichever of the two
    it was written against and neither reading is a conversion of the other's result.
    """
    tool = real_tool("readelf")
    if tool is None:
        return None
    result = run([tool, "-d", str(path)], env=base_env())
    if not result.ok:
        return None
    soname: str | None = None
    needed: list[str] = []
    for line in result.out.splitlines():
        match = re.search(r"\(SONAME\).*\[([^\]]+)\]", line)
        if match:
            soname = match.group(1)
        match = re.search(r"\(NEEDED\).*\[([^\]]+)\]", line)
        if match:
            needed.append(match.group(1))
    return DynamicSection(soname=soname, needed=tuple(sorted(set(needed))))


def dynamic_section(path: Path) -> dict[str, Any] | None:
    """The shared object's `DT_SONAME` and its `DT_NEEDED` set."""
    section = read_dynamic_section(path)
    if section is None:
        return None
    return {"soname": section.soname, "needed": list(section.needed)}


# --------------------------------------------------------------- the build's own options

_DECLARED_OPTION = re.compile(r"^[ \t]*option\([ \t]*(YYJSON_[A-Z0-9_]+)\b", re.MULTILINE)
_PUBLIC_DEFINITION = re.compile(
    r"target_compile_definitions\([ \t]*yyjson[ \t]+PUBLIC[ \t]+(YYJSON_[A-Z0-9_]+)(=[^)\s]*)?[ \t]*\)"
)
# The value a caller sets to leave an option's default. A flag leaves it by being turned on; an
# option the build passes a value through leaves it by carrying a positive depth, and eight is
# positive, small and reachable by an ordinary document.
VALUED_OPTION_SETTING = "8"
FLAG_OPTION_SETTING = "ON"


def cmake_feature_options(cmakelists: Path) -> list[tuple[str, str]]:
    """Every option the file declares that it turns into a public compile definition.

    The relation is semantic, not positional: an option changes the library a caller receives
    exactly when the build compiles the library differently for it, which in State A's build
    means `target_compile_definitions(yyjson PUBLIC ...)`. Options that reach only the tests,
    the documentation or the install target are therefore absent, and no comment, section
    heading or line number is read to decide it.

    The list keeps the order the file declares the options in, and each entry carries the
    setting that takes that option off its default.
    """
    try:
        text = cmakelists.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return []
    valued = {name: bool(suffix) for name, suffix in _PUBLIC_DEFINITION.findall(text)}
    found: list[tuple[str, str]] = []
    for name in _DECLARED_OPTION.findall(text):
        if name in valued and name not in {entry[0] for entry in found}:
            found.append(
                (name, VALUED_OPTION_SETTING if valued[name] else FLAG_OPTION_SETTING)
            )
    return found


# -------------------------------------------------------------------------- install trees


def install_manifest(prefix: Path) -> list[list[str]]:
    """Every installed path with its kind and, for a symlink, its target: the install tree's shape."""
    rows: list[list[str]] = []
    for directory, subdirectories, names in os.walk(prefix):
        subdirectories.sort()
        for name in sorted(names):
            whole = Path(directory) / name
            relative = str(whole.relative_to(prefix))
            if whole.is_symlink():
                rows.append([relative, "l", os.readlink(whole)])
            elif whole.is_file():
                rows.append([relative, "f", ""])
            else:
                rows.append([relative, "?", ""])
    return sorted(rows)


def shipped_library(prefix: Path, kind: str) -> Path | None:
    """The regular file the install tree's library name resolves to."""
    entry = prefix / "lib" / ("libyyjson.so" if kind == "shared" else "libyyjson.a")
    try:
        resolved = entry.resolve()
    except OSError:
        return None
    return resolved if resolved.is_file() else None


def tree_bytes(prefix: Path) -> dict[str, bytes]:
    """Every installed regular file's contents, keyed by its path inside the prefix."""
    contents: dict[str, bytes] = {}
    for row in install_manifest(prefix):
        if row[1] != "f":
            continue
        try:
            contents[row[0]] = (prefix / row[0]).read_bytes()
        except OSError:
            contents[row[0]] = b""
    return contents
