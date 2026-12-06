"""Valgrind memcheck over the C-driven corpus, as reporter-only FACTS for the stage-1 packet.

S0014: nothing here reaches a compiled verdict, the veto or a gate. `report` returns findings
the stager copies into the packet for the judge to weigh, and a run that cannot happen returns
a finding that says so rather than a verdict about the submission.

Determinism: the raw log carries pids, heap addresses and wall times, none of which repeat. Only
the error kind and the normalised `function (file:line)` frames survive into a finding, so two
runs of one binary over one corpus sample yield byte-identical text.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import time
from dataclasses import dataclass
from enum import Enum
from pathlib import Path

VALGRIND = "/usr/bin/valgrind"

# One memcheck process runs every harness module, so the whole corpus is covered once.
MODULE = "all"

# A deterministic stride over each family's sorted names keeps the sample spread and bounded.
MOST_PER_FAMILY = 60

# Wall-clock ceiling for the whole memcheck pass. Exceeding it is reported, never scored.
DEADLINE = 1500

NUM_CALLERS = 12
FRAMES_KEPT = 4
FINDINGS_MOST = 120

_PREFIX = re.compile(r"^==\d+==\s?")
_ADDRESS = re.compile(r"0x[0-9A-Fa-f]+")
_FRAME = re.compile(r"^(?:at|by)\s+0x[0-9A-Fa-f]+:\s+(.*)$")
_CREATED = re.compile(r"^(Uninitialised value was created.*|Address 0x.*|Block was alloc.*)$")

KINDS = (
    "Invalid free",
    "Mismatched free",
    "Invalid read",
    "Invalid write",
    "Conditional jump or move depends on uninitialised value",
    "Use of uninitialised value",
    "Syscall param",
    "Source and destination overlap",
    "Invalid memory pool",
    "Argument 'size' of function",
    "Jump to the invalid address",
)

_LEAK = re.compile(r"^(definitely lost|indirectly lost|possibly lost|still reachable):\s+(.*)$")


def available() -> bool:
    return os.access(VALGRIND, os.X_OK)


def version() -> str:
    try:
        done = subprocess.run(
            [VALGRIND, "--version"], capture_output=True, text=True, timeout=60, check=False
        )
    except (OSError, subprocess.SubprocessError):
        return ""
    return done.stdout.strip()


def _directories(corpus: Path) -> list[Path]:
    found = [corpus]
    index = 0
    while index < len(found):
        current = found[index]
        index += 1
        found.extend(
            sorted(path for path in current.iterdir() if path.is_dir() and not path.is_symlink())
        )
    return found


def sample(corpus: Path, where: Path) -> tuple[Path, list[str]]:
    """A bounded, deterministic copy of the whole corpus tree, and how much of each level it holds.

    The corpus nests (the JSONTestSuite families sit under `json/`), so every directory is
    walked and capped on its own. A stride over the sorted names keeps the sample spread across
    each directory rather than stopping at its alphabetical head.
    """
    shutil.rmtree(where, ignore_errors=True)
    where.mkdir(mode=0o700, parents=True)
    counted: list[str] = []
    for directory in _directories(corpus):
        relative = directory.relative_to(corpus)
        target = where / relative
        target.mkdir(mode=0o700, parents=True, exist_ok=True)
        names = sorted(path.name for path in directory.iterdir() if path.is_file())
        if len(names) > MOST_PER_FAMILY:
            stride = len(names) / MOST_PER_FAMILY
            names = [names[int(index * stride)] for index in range(MOST_PER_FAMILY)]
        for name in names:
            shutil.copyfile(directory / name, target / name)
        if names:
            counted.append(f"{relative.as_posix() if relative.parts else '.'}={len(names)}")
    return where, counted


def _kind(text: str) -> str:
    for kind in KINDS:
        if text.startswith(kind):
            return _ADDRESS.sub("0x...", text)
    return ""


LIBRARY = "libyyjson"
DRIVER = "/harness"
REPLACEMENT = "vg_replace_malloc.c"


class Binary(Enum):
    """Which object a frame belongs to. The attribution a reader needs is this value, not the
    label text it renders to, so no caller has to read the rendered label back."""

    SUBMITTED = "submitted library"
    DRIVER = "C test driver"
    SYSTEM = "system C library"
    NONE = "unknown"


def _binary(frame: str) -> Binary:
    if LIBRARY in frame:
        return Binary.SUBMITTED
    if DRIVER in frame:
        return Binary.DRIVER
    return Binary.SYSTEM


@dataclass(frozen=True, slots=True)
class Finding:
    """One error context: the FACTS text it renders to, and where memcheck located it.

    `innermost` is filled in where the innermost frame is classified, so grouping the findings
    by attribution is a field read and never a second reading of `text`.
    """

    text: str
    innermost: Binary


def _whose(frames: list[str]) -> tuple[str, Binary]:
    """Where a context sits: the binary of its innermost real frame, and whether the port is on
    the stack at all.

    Memcheck locates a fault at its innermost frame, so that frame's binary is reported as such.
    Valgrind's own malloc replacement is not a binary of this run and is skipped. Whether the
    submitted library appears anywhere in the chain is reported separately, because the two
    answers differ and deciding which one matters is the judge's work, not this script's.
    """
    real = [frame for frame in frames if REPLACEMENT not in frame]
    innermost = _binary(real[0]) if real else Binary.NONE
    ours = "yes" if any(LIBRARY in frame for frame in frames) else "no"
    return f"innermost: {innermost.value}; submitted library in stack: {ours}", innermost


def parse(log: str) -> tuple[list[Finding], list[str], str]:
    """`log` as sorted unique findings, sorted leak totals, and the error summary line."""
    findings: set[Finding] = set()
    leaks: set[str] = set()
    summary = ""
    current = ""
    frames: list[str] = []

    def close() -> None:
        if current:
            shown = " | ".join([current, *frames[:FRAMES_KEPT]])
            label, innermost = _whose(frames)
            findings.add(Finding(f"[{label}] {shown}", innermost))

    for raw in log.splitlines():
        line = _PREFIX.sub("", raw).strip()
        if not line:
            close()
            current, frames = "", []
            continue
        if line.startswith("ERROR SUMMARY:"):
            summary = _ADDRESS.sub("0x...", line)
            continue
        leak = _LEAK.match(line)
        if leak:
            leaks.add(f"{leak.group(1)}: {leak.group(2)}")
            continue
        frame = _FRAME.match(line)
        if frame and current:
            frames.append(frame.group(1))
            continue
        if _CREATED.match(line) and current:
            continue
        kind = _kind(line)
        if kind:
            close()
            current, frames = kind, []
    close()
    return sorted(findings, key=lambda found: found.text)[:FINDINGS_MOST], sorted(leaks), summary


def report(binary: Path, corpus: Path, where: Path) -> dict[str, object]:
    """Run the harness under memcheck and return the findings, or why there are none."""
    note: dict[str, object] = {
        "ran": False,
        "tool": version(),
        "findings": [],
        "leaks": [],
        "summary": "",
        "sample": [],
        "seconds": 0.0,
        "reason": "",
    }
    if not available():
        note["reason"] = "valgrind is not installed in the verifier image"
        return note
    if not binary.is_file() or not os.access(binary, os.X_OK):
        note["reason"] = "the graded run left no linked harness to re-run under memcheck"
        return note
    try:
        reduced, counted = sample(corpus, where / "corpus")
    except OSError as error:
        note["reason"] = f"the memcheck corpus sample could not be laid out: {error}"
        return note
    note["sample"] = counted
    log = where / "memcheck.log"
    output = where / "record.txt"
    temporary = where / "tmp"
    shutil.rmtree(temporary, ignore_errors=True)
    temporary.mkdir(mode=0o700, parents=True)
    argv = [
        VALGRIND,
        "--tool=memcheck",
        "--error-exitcode=0",
        "--leak-check=full",
        "--show-leak-kinds=definite",
        "--errors-for-leak-kinds=definite",
        "--track-origins=yes",
        f"--num-callers={NUM_CALLERS}",
        "--error-limit=no",
        "--fair-sched=yes",
        f"--log-file={log}",
        "--",
        str(binary),
        MODULE,
        str(reduced),
        str(output),
        str(temporary),
    ]
    started = time.monotonic()
    try:
        done = subprocess.run(
            argv,
            cwd=str(where),
            capture_output=True,
            text=True,
            timeout=DEADLINE,
            check=False,
        )
        note["exit"] = done.returncode
    except subprocess.TimeoutExpired:
        note["seconds"] = round(time.monotonic() - started, 1)
        note["reason"] = f"memcheck did not finish within {DEADLINE} seconds"
        return note
    except (OSError, subprocess.SubprocessError) as error:
        note["reason"] = f"memcheck could not be started: {type(error).__name__}: {error}"
        return note
    note["seconds"] = round(time.monotonic() - started, 1)
    try:
        text = log.read_text(encoding="utf-8", errors="replace")
    except OSError as error:
        note["reason"] = f"the memcheck log could not be read: {error.strerror}"
        return note
    findings, leaks, summary = parse(text)
    note["ran"] = True
    note["findings"] = findings
    note["leaks"] = leaks
    note["summary"] = summary
    return note


def lines(note: dict[str, object]) -> list[str]:
    """`note` as the FACTS text the packet carries."""
    tool = str(note.get("tool") or "unknown build")
    if not note.get("ran"):
        return [
            f"valgrind memcheck did not observe this submission: {note.get('reason')}",
            "No memory-fault observation is available; judge the remaining evidence only.",
        ]
    out = [
        f"valgrind memcheck ran the C-driven corpus against the submitted library "
        f"({tool}, corpus sample {', '.join(note.get('sample') or [])}).",
        f"memcheck ran harness module set {MODULE!r} and the harness exited "
        f"{note.get('exit', 'unknown')}.",
        f"memcheck {note.get('summary') or 'ERROR SUMMARY: unavailable'}",
    ]
    leaks = note.get("leaks") or []
    out += [f"memcheck leak total: {entry}" for entry in leaks] or [
        "memcheck leak total: none reported"
    ]
    findings = [entry for entry in note.get("findings") or [] if isinstance(entry, Finding)]
    mine = [entry.text for entry in findings if entry.innermost is Binary.SUBMITTED]
    theirs = [entry.text for entry in findings if entry.innermost is not Binary.SUBMITTED]
    if not findings:
        out.append(
            "memcheck reported no invalid access, bad free, uninitialised use or definite leak."
        )
    else:
        out.append(
            f"memcheck reported {len(findings)} distinct error context(s): {len(mine)} whose"
            f" innermost frame is in the submitted library and {len(theirs)} whose innermost"
            " frame is in the frozen C test driver or in the system C library."
        )
        out.append(
            "Memcheck locates a fault at its innermost frame. A context whose innermost frame is"
            " the C test driver or the system C library is not located in the submitted code,"
            " whatever else is on its stack, and no finding against the submission can cite a"
            " submitted path and line for it. Each context below shows its error kind, then its"
            " first few call frames, with addresses, pids and timings removed so the text repeats"
            " exactly on a rerun."
        )
        out += [f"  - {entry}" for entry in mine + theirs]
    out.append(
        "These findings are observations only: they set no compiled score, fire no veto and "
        "decide no gate."
    )
    return out
