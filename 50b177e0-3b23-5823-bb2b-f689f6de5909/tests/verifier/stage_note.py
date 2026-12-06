#!/usr/bin/env python3
"""Run the graded pipeline once, publish its verdicts, and stage the packet the judge reads.

/tests/test.sh runs this first, as uid 1000 under `env -i`, and it is the only place the graded
pipeline runs. The audit files go in /logs/verifier/stager, a directory test.sh gives uid 1000:

  * the verdicts, printed as one JSON object and nothing else on stdout. test.sh captures that
    stdout and publishes it in a root-only record outside the stager's writable directory.
  * the packet: the Rust the graded build compiled, in at most three parts, which test.sh lifts
    into files root owns and the judge reads.
  * graded-verdicts.json, an audit copy. The entry renders CTRF separately from the actual
    observation. Neither audit report is read for scoring.

The packet's file list is the dep-info rustc wrote for every compile the build ledger records,
never a directory walk, so a file the compiler read through `mod`, `#[path]`, `include!`,
`include_str!`, `concat!` or `env!` is either in the packet or fails P-07. P-07 holds only when
each such file is a file of the submitted tree, is valid UTF-8 with no NUL byte, and fits: no
part over PART_BYTES, no line too long to split between parts, PACKET_BYTES in all. A file of
the submitted tree is one whose path resolves inside the copy the graded build compiled and
whose same path in the submission is a regular file with the same bytes, so a file the build
generated or rewrote is outside the tree even when it sits in that copy. The verdict names the
offending files, and a failing packet is not staged: P-07 is in the Stage I veto set, so such a
run scores zero before a judge is called.

The build runs as uid 1000 too, so it can create, chmod or symlink anything this process can.
What it cannot do is write last:

  1. `probe.run` gives every graded command a session of its own and SIGKILLs that command's
     whole process group when it returns, so an orphan a build double-forked dies with it.
  2. `sweep` walks /proc and SIGKILLs anything that escaped that group with `setsid`. It runs
     after the pipeline and before anything is staged.
  3. Every file this process writes is unlinked first and created anew with O_EXCL and
     O_NOFOLLOW, never written through a name the build left behind.
  4. The trusted entry captures the verdicts directly, not from the audit file.

A process is foreign, and a sweep target, only when it runs as GRADER_UID, is not PID 1, is not
an ancestor of the caller, and its `(pid, starttime)` is absent from the snapshot taken at
stager start. The uid term keeps the sweep off root's processes, which nothing uid 1000 runs can
create and which this stager could not signal anyway. The snapshot keeps it off what the
container was already running, which under `docker exec` the ancestor chain does not reach.
`starttime`, field 22 of /proc/<pid>/stat, is in the key because it is the only field that
separates a pid the kernel has since reused, and because adoption into PID 1 changes neither
half of the key, so a writer the build detached stays killable. The snapshot travels in the
payload under `sweep.proc_snapshot`, so the later `foreign` call /tests/test_output.py makes
reuses the tree this stager saw rather than one the submission has had its chance to populate.

`sweep` is a budget, not a guarantee: a writer that spawns a replacement faster than one pass
outlives it. So `foreign` is asked again after the loop and once more immediately before the
payload is published. Either answer that names a pid fails P-07 and removes any part already
staged, and /tests/test_output.py asks once more on its first call.

Every failure is closed. The process exits 0 in every case: test.sh runs under `set -e`, and a
stager that failed the run would replace a zero score with no score at all.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import signal
import sys
import time
from pathlib import Path
from typing import Any

import redline_source

PIPELINE = Path(__file__).resolve().parent
SCRATCH = Path("/tmp/verifier-run")
LOGS = Path("/logs/verifier/stager")

CACHE = LOGS / "graded-verdicts.json"
PACKET = LOGS / "packet"
PARTS = ("part-1.rs", "part-2.rs", "part-3.rs")
PART_BYTES = 1_000_000
PACKET_BYTES = 2_400_000

# Where tests/verifier/pipeline.py leaves the graded build's ledger and the copy it compiled.
LEDGER = SCRATCH / "ledger.jsonl"
COMPILED_TREE = SCRATCH / "repo"

# In the order of /tests/test_output.py's ITEMS.
COMPILED = (
    *(f"T-{number:02d}" for number in range(2, 18)),
    # The build merged C-60 into C-45 and C-62 into C-49: each pair failed together throughout.
    *(f"C-{number:02d}" for number in (*range(1, 60), 61)),
    "T-23",
    "T-24",
    *(f"P-{number:02d}" for number in (*range(1, 11), 12)),
)
PACKET_ITEM = "P-07"

# The uid tests/test.sh runs this stager, and so the graded build, as.
GRADER_UID = 1000

PROC = Path("/proc")
SWEEP_ATTEMPTS = 8
SWEEP_PAUSE = 0.2

# Bound the diagnostic text in the verdict payload.
NAMED_MOST = 20
NAME_MOST = 300

RUSTC_VALUE_FLAGS = frozenset(
    "-A -C -D -F -L -W -Z -l -o --allow --cap-lints --cfg --check-cfg --codegen --color "
    "--crate-name --crate-type --deny --diagnostic-width --edition --emit --error-format "
    "--explain --extern --forbid --force-warn --json --out-dir --print --remap-path-prefix "
    "--sysroot --target --warn".split()
)
_UNESCAPED_SPACES = re.compile(r"(?<!\\) +")

def _status(pid: int) -> dict[str, str]:
    """`/proc/<pid>/status` as a mapping, empty when the process is gone or unreadable."""
    try:
        text = (PROC / str(pid) / "status").read_text(encoding="ascii", errors="replace")
    except (OSError, ValueError):
        return {}
    fields: dict[str, str] = {}
    for line in text.splitlines():
        name, _, value = line.partition(":")
        fields[name.strip()] = value.strip()
    return fields


def _starttime(pid: int) -> str:
    """Field 22 of `/proc/<pid>/stat`, the clock ticks since boot at which `pid` was started.

    Field 2 is `comm`, which is bracketed and may itself contain spaces or brackets, so the
    line is split only from after its last `)`. That tail begins at field 3, which puts field
    22 at index 19 and leaves the index unshiftable by any process name.
    """
    try:
        text = (PROC / str(pid) / "stat").read_text(encoding="ascii", errors="replace")
    except (OSError, ValueError):
        return ""
    _, bracket, tail = text.rpartition(")")
    if not bracket:
        return ""
    fields = tail.split()
    return fields[19] if len(fields) > 19 else ""


def snapshot() -> frozenset[tuple[int, str]]:
    """Every process alive right now, as `(pid, starttime)` pairs.

    A pid whose start time cannot be read is one that vanished mid-walk and is left out rather
    than recorded under an empty key, so it cannot match a later process.
    """
    try:
        entries = os.listdir(PROC)
    except OSError:
        return frozenset()
    pairs: set[tuple[int, str]] = set()
    for entry in entries:
        if not entry.isdigit():
            continue
        pid = int(entry)
        started = _starttime(pid)
        if started:
            pairs.add((pid, started))
    return frozenset(pairs)


def ancestry(pid: int) -> frozenset[int]:
    """`pid` and every process above it, walked through the `PPid` chain of /proc.

    The visited set makes the walk terminate even on a malformed `PPid`.
    """
    chain: set[int] = set()
    current = pid
    while current > 0 and current not in chain:
        chain.add(current)
        parent = _status(current).get("PPid", "0")
        try:
            current = int(parent)
        except ValueError:
            break
    chain.add(1)
    return frozenset(chain)


def foreign(keep: frozenset[int], started: frozenset[tuple[int, str]]) -> list[int]:
    """Every live process that the graded build is the only possible origin of.

    A zombie is skipped deliberately. It has already been killed and can execute nothing, but
    it stays listed until something reaps it, and this container's PID 1 does not reap the
    orphans the kernel hands it; counting one would fail a submission closed for a process
    that cannot write. So is a pid whose start time has become unreadable, which exited during
    the walk.
    """
    found: list[int] = []
    try:
        entries = os.listdir(PROC)
    except OSError:
        return found
    for entry in entries:
        if not entry.isdigit():
            continue
        pid = int(entry)
        if pid == 1 or pid in keep:
            continue
        fields = _status(pid)
        state = fields.get("State", "")
        if not state or state.startswith("Z"):
            continue
        if fields.get("Uid", "").split()[:1] != [str(GRADER_UID)]:
            continue
        current = _starttime(pid)
        if not current or (pid, current) in started:
            continue
        found.append(pid)
    return sorted(found)


def sweep(keep: frozenset[int], started: frozenset[tuple[int, str]]) -> tuple[int, int]:
    """SIGKILL every foreign process until a pass finds none; say how many died and how often.

    The two counts are evidence, not a verdict: a pass kills exactly what its own /proc listing
    named, so whether the tree went quiet is decided by asking `foreign` again.
    """
    killed = 0
    attempts = 0
    for _ in range(SWEEP_ATTEMPTS):
        targets = foreign(keep, started)
        if not targets:
            break
        attempts += 1
        for pid in targets:
            try:
                os.kill(pid, signal.SIGKILL)
            except OSError:
                continue
            killed += 1
        time.sleep(SWEEP_PAUSE)
    return killed, attempts


def _hostile(when: str, pids: list[int], attempts: int) -> str:
    """The reason a tree that is still not quiet stages nothing, naming the surviving pids."""
    listed = ", ".join(str(pid) for pid in pids)
    return (
        f"the process sweep did not converge: {attempts} pass(es) of at most {SWEEP_ATTEMPTS} "
        f"left pid(s) {listed} alive {when}"
    )


def _verifier() -> None:
    if str(PIPELINE) not in sys.path:
        sys.path.insert(0, str(PIPELINE))


def graded(workspace: Path) -> tuple[dict[str, bool], bool]:
    """Every compiled verdict of the one graded run, and whether it installed both libraries.

    `pipeline.evaluate` never raises and returns false for anything it could not establish. The
    libraries are read back from where the graded build installed them, because P-07, an
    absence item, is creditable only for a build that finished.
    """
    _verifier()
    import pipeline
    import probe
    import stages

    verdicts = pipeline.evaluate(workspace, list(COMPILED))
    built = all(
        probe.shipped_library(SCRATCH / f"prefix-{kind}", kind) is not None
        for kind in stages.INSTALL_KINDS
    )
    return {item: bool(verdicts.get(item, False)) for item in COMPILED}, built


# ------------------------------------------------------------------------------- the packet


def _values(argv: list[str], *names: str) -> list[str]:
    """Every value `argv` gives the rustc options `names`: `--name V`, `--name=V`, `-X V`, `-XV`."""
    found: list[str] = []
    index = 0
    while index < len(argv):
        token = argv[index]
        index += 1
        for name in names:
            joined = name + "=" if name.startswith("--") else name
            if token == name:
                if index < len(argv):
                    found.append(argv[index])
                    index += 1
                break
            if token.startswith(joined) and len(token) > len(joined):
                found.append(token[len(joined) :])
                break
        else:
            if token in RUSTC_VALUE_FLAGS:
                index += 1
    return found


def _positional(argv: list[str]) -> list[str]:
    """The arguments rustc reads as its input: neither an option nor an option's value."""
    found: list[str] = []
    index = 0
    while index < len(argv):
        token = argv[index]
        index += 1
        if token in RUSTC_VALUE_FLAGS:
            index += 1
        elif token == "-" or not token.startswith("-"):
            found.append(token)
    return found


def dep_info(row: dict[str, Any]) -> tuple[Path | None, str]:
    """Where one recorded rustc call wrote its dep-info, or why a compile wrote none.

    A call that compiled no file, such as cargo's `-vV` and `--print` probes, gives
    `(None, "")`. Otherwise the path is rustc's own: an explicit `--emit dep-info=PATH`; else
    beside `-o` under its stem, or `-o` itself when dep-info is the only output; else the
    crate name and `-C extra-filename` under `--out-dir`, or under the working directory.
    """
    argv = [str(item) for item in row.get("argv") or []]
    sources = [item for item in _positional(argv) if item != "-"]
    if not sources:
        return None, ""
    emitted = [kind for value in _values(argv, "--emit") for kind in value.split(",") if kind]
    wanted = [kind for kind in emitted if kind.partition("=")[0] == "dep-info"]
    if not wanted:
        return None, f"rustc compiled {sources[0]} without writing dep-info"
    explicit = [kind.partition("=")[2] for kind in wanted if "=" in kind]
    outputs = _values(argv, "-o")
    if explicit:
        target = Path(explicit[-1])
    elif outputs:
        output = Path(outputs[-1])
        target = output if len(emitted) == 1 else output.with_name(output.stem + ".d")
    else:
        names = _values(argv, "--crate-name")
        crate = names[-1] if names else Path(sources[0]).stem.replace("-", "_")
        extra = [
            value.partition("=")[2]
            for value in _values(argv, "-C", "--codegen")
            if value.partition("=")[0] == "extra-filename"
        ]
        directories = _values(argv, "--out-dir")
        target = Path(directories[-1] if directories else ".") / f"{crate}{''.join(extra[-1:])}.d"
    return Path(str(row.get("cwd") or "/")) / target, ""


def listed(text: str) -> list[str]:
    """Every prerequisite a dep-info file names, unescaped, in order of first mention.

    rustc writes one `target: prerequisite ...` rule per output and escapes only spaces, as
    a backslash before the space. A bare `path:` line is a phony rule that names nothing new,
    and a `#` line records an environment variable, not a file.
    """
    found: dict[str, None] = {}
    for line in text.splitlines():
        if line.startswith("#"):
            continue
        _, separator, tail = line.partition(": ")
        if not separator:
            continue
        for token in _UNESCAPED_SPACES.split(tail.strip()):
            if token:
                found.setdefault(token.replace("\\ ", " "), None)
    return list(found)


def _member(resolved: Path, tree: Path, workspace: Path) -> tuple[str, bytes, str]:
    """`resolved` as a file of the submitted tree: its path there and its bytes, or the problem."""
    if not resolved.is_relative_to(tree):
        return "", b"", f"{resolved} lies outside the submitted tree"
    relative = resolved.relative_to(tree).as_posix()
    try:
        relative.encode("utf-8")
    except UnicodeEncodeError:
        return "", b"", f"{relative!r} is a path that is not valid UTF-8"
    if any(ord(character) < 32 or ord(character) == 127 for character in relative):
        return "", b"", f"{relative!r} cannot be named on one marker line"
    try:
        data = resolved.read_bytes()
    except OSError as error:
        return "", b"", f"{relative} cannot be read: {error.strerror}"
    submitted = workspace / relative
    try:
        original = None if submitted.is_symlink() else submitted.read_bytes()
    except OSError:
        original = None
    if original is None:
        return "", b"", f"{relative} is not a file of the submitted tree"
    if original != data:
        return "", b"", f"{relative} differs from the file the submission holds at that path"
    try:
        data.decode("utf-8")
    except UnicodeDecodeError:
        return "", b"", f"{relative} is not valid UTF-8"
    if b"\x00" in data:
        return "", b"", f"{relative} holds a NUL byte"
    return relative, data, ""


def compiled_files(workspace: Path) -> tuple[dict[str, bytes], list[str]]:
    """Every file the graded build's Rust compiles read, by its path in the submission.

    The second value lists the problems, each naming the file it is about. A ledger with no
    compile that wrote dep-info establishes nothing, and is a problem too.
    """
    _verifier()
    import probe

    tree = COMPILED_TREE.resolve()
    files: dict[str, bytes] = {}
    problems: list[str] = []
    seen: set[Path] = set()
    read = 0
    for row in probe.ledger_entries(LEDGER):
        if row.get("kind") != "rustc":
            continue
        target, problem = dep_info(row)
        if problem:
            problems.append(problem)
        if target is None:
            continue
        try:
            text = target.read_bytes().decode("utf-8", "surrogateescape")
        except OSError as error:
            problems.append(f"the dep-info {target} cannot be read: {error.strerror}")
            continue
        read += 1
        base = Path(str(row.get("cwd") or "/"))
        for name in listed(text):
            try:
                resolved = (base / name).resolve()
            except (OSError, RuntimeError) as error:
                problems.append(f"{name} cannot be resolved: {error}")
                continue
            if resolved in seen:
                continue
            seen.add(resolved)
            relative, data, problem = _member(resolved, tree, workspace)
            if problem:
                problems.append(problem)
            else:
                files[relative] = data
    if not read and not problems:
        problems.append("the build ledger records no Rust compile that wrote dep-info")
    elif not files and not problems:
        problems.append("the graded build's dep-info names no file")
    return files, problems


def _lines(data: bytes) -> list[bytes]:
    """`data` cut after each newline, as rustc numbers lines, an unterminated last line closed."""
    pieces = data.split(b"\n")
    lines = [piece + b"\n" for piece in pieces[:-1]]
    if pieces[-1]:
        lines.append(pieces[-1] + b"\n")
    return lines


def marker(path: str, first: int, last: int, count: int) -> bytes:
    """The line that opens one file, or one line range of it, inside a part."""
    span = f"lines {first}-{last} of {count}" if count else "empty file"
    return f"// ===== {path} ({span}) =====\n".encode()


def render(files: dict[str, bytes]) -> tuple[list[bytes], list[str]]:
    """The packet's parts, files in path order and split only between lines, and what fails.

    A line too long for an empty part fails rather than being dropped, and once the budget is
    spent the file that did not fit and every file after it are named.
    """
    parts = [bytearray()]
    total = 0
    problems: list[str] = []
    over = False
    for path in sorted(files):
        lines = _lines(files[path])
        count = len(lines)
        widest = len(marker(path, count, count, count))
        long = [number for number, line in enumerate(lines, 1) if widest + len(line) > PART_BYTES]
        if long:
            problems.append(
                f"{path} holds line {long[0]}, too long to split into a part of at most "
                f"{PART_BYTES} bytes"
            )
            continue
        index = 0
        while not over:
            budget = min(PART_BYTES - len(parts[-1]), PACKET_BYTES - total) - widest
            end, used = index, 0
            while end < count and used + len(lines[end]) <= budget:
                used += len(lines[end])
                end += 1
            if budget < 0 or (count and end == index):
                need = widest + (len(lines[index]) if count else 0)
                if parts[-1] and len(parts) < len(PARTS) and need <= PACKET_BYTES - total:
                    parts.append(bytearray())
                    continue
                over = True
                break
            chunk = marker(path, index + 1, end, count) + b"".join(lines[index:end])
            parts[-1] += chunk
            total += len(chunk)
            index = end
            if index == count:
                break
        if over:
            problems.append(
                f"{path} does not fit the packet: {PACKET_BYTES} bytes in at most "
                f"{len(PARTS)} parts of {PART_BYTES}"
            )
    return [bytes(part) for part in parts if part], problems


def memcheck_note() -> dict[str, object]:
    """What valgrind saw of the graded run's own harness, or why it saw nothing.

    S0014: reporter only. The return value reaches the packet as FACTS and no verdict, veto or
    gate reads it, so a valgrind that cannot run costs the submission nothing.
    """
    try:
        _verifier()
        import memcheck
        import stages

        return memcheck.report(
            SCRATCH / "stage2" / "harness",
            stages.CORPUS,
            SCRATCH / "memcheck",
        )
    except BaseException as error:  # noqa: BLE001 - an unobservable run is reported, never scored
        return {
            "ran": False,
            "reason": f"memcheck could not be attempted: {type(error).__name__}: {error}",
        }


def memcheck_facts(note: dict[str, object]) -> list[str]:
    try:
        _verifier()
        import memcheck

        return memcheck.lines(note)
    except BaseException as error:  # noqa: BLE001
        return [f"valgrind memcheck findings are unavailable: {type(error).__name__}: {error}"]


def facts_parts(files: dict[str, bytes], note: dict[str, object]) -> tuple[list[bytes], list[str]]:
    _verifier()
    import facts

    return facts.parts(files, memcheck_facts(note), PARTS, PART_BYTES)


def _named(problems: list[str]) -> list[str]:
    """`problems` cut to what the payload can carry, saying how many were left out."""
    shown = [
        problem if len(problem) <= NAME_MOST else problem[: NAME_MOST - 3] + "..."
        for problem in problems[:NAMED_MOST]
    ]
    if len(problems) > NAMED_MOST:
        shown.append(f"and {len(problems) - NAMED_MOST} more")
    return shown


def _fresh(path: Path, data: bytes) -> None:
    """Write `data` as a new file at `path`, never through a name the build left there.

    S0004: the mode is owner-only. Every file this writes lands in the stager's own
    directory, and the only readers are root, which any mode admits, and test.sh's
    `as_grader` lift, which runs as uid 1000 and so reads these as their owner.
    """
    path.unlink(missing_ok=True)
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC
    with os.fdopen(os.open(path, flags, 0o600), "wb") as stream:
        stream.write(data)


def _clear(path: Path) -> None:
    """Remove whatever the build left at `path`: a link, a file or a whole tree."""
    if path.is_dir() and not path.is_symlink():
        shutil.rmtree(path)
    else:
        path.unlink(missing_ok=True)


# ----------------------------------------------------------------------------- the stager


def boundary_available() -> bool:
    """Whether this kernel grants the Landlock boundary the graded build is declared to run in.

    A host without it refuses the build rather than run it unconfined, which looks exactly
    like a port that failed to build, so it is reported on its own in the CTRF report: a
    platform missing a kernel feature is not a wrong answer.
    """
    try:
        _verifier()
        import sandbox

        return bool(sandbox.available())
    except BaseException:  # noqa: BLE001 - an unaskable boundary is reported as absent
        return False


def _stage(workspace: Path) -> dict[str, object]:
    # First, before the graded build can create anything: whatever runs now is the container's.
    started = snapshot()

    verdicts = {item: False for item in COMPILED}
    built = False
    problems: list[str] = []
    try:
        verdicts, built = graded(workspace)
    except BaseException as error:  # noqa: BLE001 - an unrunnable pipeline scores nothing
        problems.append(f"the graded pipeline did not run: {type(error).__name__}: {error}")

    # Before the sweep, so the harness valgrind re-runs is the one the graded build linked and
    # every process memcheck starts is swept and accounted for by the existing walk below.
    note = memcheck_note() if built else {"ran": False, "reason": "the graded build installed no library to observe"}

    keep = ancestry(os.getpid())
    swept, attempts = sweep(keep, started)
    survivors = foreign(keep, started)
    alive = sorted(pid for pid, start in started if _starttime(pid) == start)

    # Unconditional and before any decision, so every part test.sh lifts is one written here.
    planted = PACKET.exists() or PACKET.is_symlink()
    try:
        _clear(PACKET)
        # S0004: owner-only. test.sh lifts each part with `as_grader`, as uid 1000, so the
        # owner of this directory is also its only reader besides root.
        PACKET.mkdir(mode=0o700)
    except OSError as error:
        problems.append(f"the packet directory could not be prepared: {error}")

    files: dict[str, bytes] = {}
    parts: list[bytes] = []
    source_set_measured = False
    if survivors:
        problems.append(_hostile("after the sweep", survivors, attempts))
    elif not problems and not built:
        problems.append("the graded build did not install both libraries")
    elif not problems:
        try:
            files, problems = compiled_files(workspace)
            source_set_measured = bool(files) and not problems
            # P-07 and P-12 are measured over the whole compiled set, exactly as before: every
            # file must lie in the submitted tree, decode as UTF-8, hold no NUL byte and be
            # splittable into the declared parts. What the packet then *carries* is the fact
            # digest below, which is a different and much smaller thing.
            measured, overflow = render(files)
            problems += overflow
            parts, left = facts_parts(files, note)
            if left:
                print(f"stage_note: {len(left)} packet line(s) exceeded the part budget")
            print(
                f"stage_note: packet {sum(len(part) for part in parts)} bytes of facts in "
                f"{len(parts)} part(s); the full compiled set would have been "
                f"{sum(len(part) for part in measured)} bytes"
            )
        except BaseException as error:  # noqa: BLE001 - a packet that cannot be built fails P-07
            problems.append(f"the packet could not be built: {type(error).__name__}: {error}")

    staged: list[str] = []
    if not problems:
        try:
            for name, data in zip(PARTS, parts):
                _fresh(PACKET / name, data)
                staged.append(name)
        except OSError as error:
            problems.append(f"the packet could not be staged: {error}")

    late = foreign(keep, started)
    if late:
        problems.append(_hostile("when the verdicts were published", late, attempts))
    if problems:
        for name in staged:
            try:
                (PACKET / name).unlink(missing_ok=True)
            except OSError as error:
                problems.append(f"the staged {name} could not be removed again: {error}")
        staged = []
    verdicts[PACKET_ITEM] = not problems
    oversized = redline_source.oversized_source_lines(files)
    verdicts["P-12"] = source_set_measured and not oversized and not late
    if oversized:
        print(f"P-12: source line exceeds {redline_source.MAX_SOURCE_LINE_BYTES} bytes: {_named(list(oversized))}")
    boundary = boundary_available()

    print(
        f"stage_note: built={built} boundary={boundary} files={len(files)} staged={staged} "
        f"swept={swept} attempts={attempts} survivors={survivors} late={late} "
        f"snapshot={len(started)} snapshot_alive={len(alive)} "
        f"memcheck_ran={bool(note.get('ran'))} memcheck_seconds={note.get('seconds', 0.0)} "
        f"memcheck_contexts={len(note.get('findings') or [])} "
        f"problems={_named(problems)}"
    )
    return {
        "items": verdicts,
        "built": built,
        "boundary_available": boundary,
        "packet": {
            "files": len(files),
            "parts": {name: len(data) for name, data in zip(staged, parts)},
            "problems": _named(problems),
            "cleared_a_pre_existing_entry": planted,
        },
        "memcheck": {
            "ran": bool(note.get("ran")),
            "tool": note.get("tool", ""),
            "seconds": note.get("seconds", 0.0),
            "reason": note.get("reason", ""),
            "error_contexts": len(note.get("findings") or []),
            "summary": note.get("summary", ""),
            "scores_nothing": True,
        },
        "sweep": {
            "killed": swept,
            "attempts": attempts,
            "converged": not survivors and not late,
            "survivors_after_sweep": survivors,
            "survivors_at_publish": late,
            "proc_snapshot_size": len(started),
            "proc_snapshot": sorted([pid, start] for pid, start in started),
            "proc_snapshot_alive_after_sweep": alive,
        },
    }


def ctrf(payload: dict[str, object], *, recorded_ms: int) -> dict[str, object]:
    """The measured verdicts as a CTRF report, one test per compiled item, joined by name.

    The veto scores every criterion of a run it stops at zero, so this report is where a reader
    finds which item actually failed, and P-07's entry carries what failed it. The declared
    cheat checks are matched on `name`, so the identifiers are the rubric's own. Status is only
    ever "passed" or "failed": a third value would make the report malformed, not weaker.
    """
    items = payload.get("items")
    verdicts = items if isinstance(items, dict) else {}
    packet = payload.get("packet")
    problems = packet.get("problems") if isinstance(packet, dict) else None
    tests: list[dict[str, object]] = []
    passed = 0
    for item in COMPILED:
        is_passed = verdicts.get(item) is True
        passed += int(is_passed)
        status = "passed" if is_passed else "failed"
        test: dict[str, object] = {"name": item, "status": status, "duration": 0}
        if item == PACKET_ITEM and not is_passed and problems:
            test["message"] = "; ".join(str(problem) for problem in problems)
        tests.append(test)
    sweep_record = payload.get("sweep")
    converged = sweep_record.get("converged") if isinstance(sweep_record, dict) else None
    extra: dict[str, object] = {
        "built": payload.get("built"),
        "boundary_available": payload.get("boundary_available"),
        "packet": packet,
        "sweep_converged": converged,
    }
    if payload.get("boundary_available") is False:
        extra["verifier_environment"] = (
            "VERIFIER ENVIRONMENT, NOT THE SUBMISSION: this host does not offer the Landlock "
            "boundary the graded build runs behind, so the build was refused rather than run "
            "unconfined. Required: Linux with Landlock at an ABI that handles REFER, and a "
            "container runtime that permits the three Landlock calls."
        )
    return {
        "results": {
            "tool": {"name": "chiron-verifier"},
            "summary": {
                "tests": len(tests),
                "passed": passed,
                "failed": len(tests) - passed,
                "pending": 0,
                "skipped": 0,
                "other": 0,
                "start": recorded_ms,
                "stop": recorded_ms,
            },
            "tests": tests,
            "extra": extra,
        }
    }


def main(argv: list[str]) -> int:
    workspace = Path(argv[1]) if len(argv) > 1 else Path("/workspace/repo")

    # stdout is the verdict channel and carries one JSON object, so every diagnostic this
    # process or the pipeline under it writes is routed to stderr for the duration.
    speaking = sys.stdout
    sys.stdout = sys.stderr
    try:
        payload = _stage(workspace)
    except BaseException as error:  # noqa: BLE001 - a stager that broke credits nothing
        payload = {
            "items": {item: False for item in COMPILED},
            "stager_error": f"{type(error).__name__}: {error}",
        }
    finally:
        sys.stdout = speaking

    try:
        # S0004: owner-only, for the path where test.sh did not already make this directory.
        CACHE.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        _fresh(CACHE, json.dumps(payload, indent=2, sort_keys=True).encode())
    except OSError as error:
        print(f"stage_note: {CACHE.name} could not be written: {error}", file=sys.stderr)
    print(json.dumps(payload, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
