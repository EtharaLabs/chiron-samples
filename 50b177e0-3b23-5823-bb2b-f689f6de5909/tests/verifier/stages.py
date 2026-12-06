"""The stages the graded pipeline runs, each producing a record and nothing else.

The graded build is the only stage that runs under the recorder: it is the submission's own
build, and it is the one that may not compile a translation unit. Every later stage is the
verifier's instrument and uses the real toolchain on a clean PATH, so a submission cannot
starve a measurement by removing a compiler from its build.

The stage-2 and stage-3 harnesses are linked from objects the image compiled once, against
State A's unchanged header, at image build time. Linking the same objects against the
submission's library is what makes a record difference attributable to the library rather
than to the instrument, exactly as the harness's own `build.sh` intends.
"""

from __future__ import annotations

import hashlib
import json
import lzma
import shutil
import sys
import urllib.parse
from pathlib import Path
from types import MappingProxyType
from typing import IO, Any

import probe
import sandbox
from probe import Run, base_env, run

ROOT = Path(__file__).resolve().parent
SHIM = ROOT / "shim"
# One shim directory per recorded build, each linking to the recorder entry of its role, so the
# ledger a compiler call lands in is decided by which directory the launcher put first.
SHIMS = MappingProxyType(
    {"primary": SHIM, "rebuild": ROOT / "shim-rebuild", "options": ROOT / "shim-options"}
)
CORPUS = ROOT / "corpus"
RECORDS = ROOT / "records"
OBJECTS = ROOT / "obj"
CONSUMER = ROOT / "consumer"
STAGE3_CORPUS = ROOT / "stage3" / "corpus"
STAGE3_MAP = ROOT / "stage3-groups.json"
STAGE3_MAP_SCHEMA = "forge.stage3-groups/v1"
STAGE3_MOST = 1_000_000

STAGE2_MODULES = ("B-01", "B-02", "B-03", "B-04", "B-05", "B-06", "B-07", "B-08", "B-09", "B-10")
STAGE3_FAMILIES = ("X-01", "X-02", "X-03", "X-04", "X-05")
CONSUMER_METHODS = ("pkg-config", "find_package", "hand-written")
INSTALL_KINDS = ("shared", "static")

# The one invocation the task fixes: the kind of library and where it goes, and nothing else.
SHARED_FLAG = {"shared": "ON", "static": "OFF"}


def frozen() -> dict[str, Any]:
    """State A's own records, frozen into the image: the only thing a submission is compared to."""
    return json.loads((ROOT / "statea" / "manifest.json").read_text())


def _xz_text(path: Path) -> str:
    with lzma.open(path, "rt", encoding="utf-8", errors="replace") as handle:
        return handle.read()


# ------------------------------------------------------------------------- the graded build


def build_environment(scratch: Path, role: str) -> dict[str, str] | None:
    """The submission's build environment: the recorder in front, the real tools behind it.

    RUSTC names the recorder as well as PATH does, so every compile cargo runs is in the ledger
    even where cargo would not look rustc up on PATH. `role` picks the shim directory and with
    it the ledger; RECORDER_LEDGER still names that ledger so the environment a build sees is
    unchanged, though the recorder no longer reads it.
    """
    real = {name: probe.real_tool(name) for name in ("gcc", "g++", "cpp", "as", "cargo", "rustc")}
    if real["gcc"] is None or real["cargo"] is None or real["rustc"] is None:
        return None
    shim = SHIMS[role]
    env = base_env(
        PATH=f"{shim}:{probe.CLEAN_PATH}",
        CC=str(shim / "cc"),
        CXX=str(shim / "c++"),
        RUSTC=str(shim / "rustc"),
        RECORDER_LEDGER=str(probe.LEDGERS[role]),
        RECORDER_REAL_DEFAULT=str(real["gcc"]),
        RECORDER_REAL_CC=str(real["gcc"]),
        RECORDER_REAL_GCC=str(real["gcc"]),
        RECORDER_REAL_CARGO=str(real["cargo"]),
        RECORDER_REAL_RUSTC=str(real["rustc"]),
        CARGO_NET_OFFLINE="true",
        CARGO_HOME=str(scratch / "cargo-home"),
        HOME=str(scratch / "home"),
    )
    for name, variable in (("g++", "RECORDER_REAL_CXX"), ("g++", "RECORDER_REAL_GXX")):
        if real[name]:
            env[variable] = str(real[name])
    for name, variable in (("cpp", "RECORDER_REAL_CPP"), ("as", "RECORDER_REAL_AS")):
        if real[name]:
            env[variable] = str(real[name])
    # The graded build is never told where the compiler proper went. The boundary does not
    # rest on that secrecy, since sandbox.py denies the directory whether or not it is
    # named, but a build environment that advertises the one path it may not execute would
    # be a confusing thing to hand a submission.
    env.pop("COMPILER_PATH", None)
    return env


def sandboxed(argv: list[str]) -> list[str]:
    """One graded command, behind the execution boundary and inheriting it to its children."""
    return [sys.executable, str(Path(__file__).resolve().parent / "sandbox.py"), *argv]


def graded_build(
    source: Path, build: Path, prefix: Path, kind: str, env: dict[str, str]
) -> tuple[bool, list[tuple[str, Run]]]:
    """Configure, build and install one kind, with the recorder governing every compiler call.

    The same three commands run for both kinds; only `BUILD_SHARED_LIBS` and the prefix
    differ, so a submission cannot be handed a flag that the task did not promise it.
    """
    cmake = probe.real_tool("cmake")
    if cmake is None:
        return False, [("cmake", Run(127, "", "cmake is not installed"))]
    if not sandbox.available():
        return False, [
            (
                "sandbox",
                Run(
                    127,
                    "",
                    "this kernel refused a Landlock ruleset, so the graded build cannot be "
                    "held behind the execution boundary the task is scored against; "
                    "refusing to grade under a weaker boundary than the declared one",
                ),
            )
        ]
    steps = [
        (
            "configure",
            [
                cmake,
                "-S",
                str(source),
                "-B",
                str(build),
                f"-DBUILD_SHARED_LIBS={SHARED_FLAG[kind]}",
                f"-DCMAKE_INSTALL_PREFIX={prefix}",
            ],
        ),
        ("build", [cmake, "--build", str(build), "--parallel"]),
        ("install", [cmake, "--install", str(build)]),
    ]
    log: list[tuple[str, Run]] = []
    for name, argv in steps:
        result = run(sandboxed(argv), cwd=source, env=env, timeout=1800)
        log.append((f"{name}-{kind}", result))
        if not result.ok:
            return False, log
    return True, log


# -------------------------------------------------------------------- stage 2: behavioural


def _objects(where: Path) -> list[str]:
    """The harness objects in the order the image linked them, read from the image.

    Order matters and is not cosmetic: module B-07 drives the library through a fixed-size
    pool over an over-aligned static buffer, and that buffer's alignment inside `.bss`, and
    therefore how much of the pool the pool header consumes, follows the order the objects
    were given to the linker. The image writes the order it used beside the objects so that
    the link producing State A's frozen record and the link producing the submission's are
    the same link.
    """
    order = (where / "link-order.txt").read_text().split()
    return [str(where / name) for name in order]


def link_harness(objects: Path, prefix: Path, output: Path) -> Run:
    """The frozen harness objects, linked against the submission's installed shared library."""
    gcc = probe.real_tool("gcc")
    if gcc is None:
        return Run(127, "", "gcc is not installed")
    library = prefix / "lib"
    return run(
        [
            gcc,
            *_objects(objects),
            "-o",
            str(output),
            f"-L{library}",
            "-lyyjson",
            "-lm",
            f"-Wl,-rpath,{library}",
            "-Wl,--disable-new-dtags",
        ],
        env=base_env(),
    )


def replay(
    binary: Path,
    corpus: Path,
    names: tuple[str, ...],
    frozen_digests: dict[str, str],
    where: Path,
) -> dict[str, bool]:
    """Each module or family against the submission's library, compared to State A's record."""
    outcome: dict[str, bool] = {name: False for name in names}
    for name in names:
        output = where / f"{name}.txt"
        temporary = where / f"tmp-{name}"
        shutil.rmtree(temporary, ignore_errors=True)
        # S0004: owner-only. This is the harness's own scratch directory and the harness
        # runs under this uid, so nothing else reads it.
        temporary.mkdir(mode=0o700, parents=True, exist_ok=True)
        result = run(
            [str(binary), name, str(corpus), str(output), str(temporary)],
            cwd=where,
            env=base_env(),
            timeout=1800,
        )
        shutil.rmtree(temporary, ignore_errors=True)
        if not result.ok:
            continue
        outcome[name] = probe.sha256_file(output) == frozen_digests.get(name)
    return outcome


def first_divergence(name: str, produced: Path, archive: Path) -> str:
    """Where a module's record first disagrees, for the run log and nothing else.

    Both sides are streamed: a module's record runs to a hundred megabytes of text and the
    pipeline never holds one in memory.
    """
    try:
        with lzma.open(archive, "rt", encoding="utf-8", errors="replace") as expected, produced.open(
            encoding="utf-8", errors="replace"
        ) as actual:
            index = 0
            while True:
                index += 1
                left = expected.readline()
                right = actual.readline()
                if not left and not right:
                    return f"{name}: records agree"
                if left != right:
                    kind = "line" if left and right else "record ends at line"
                    return f"{name}: {kind} {index} diverges"
    except (OSError, lzma.LZMAError):
        return f"{name}: record unreadable"


# ------------------------------------------------------ stage 3: one verdict per case group

# What follows a corpus file's manifest path in a decoded `case` field: X-02 and X-03 name a
# line of the file (`x02_numeric.c`, `x03_writer.c`), X-05 a failure point
# (`x05_allocfail.c`), and X-01 and X-04 name the file alone.
STAGE3_SUFFIX: dict[str, str | None] = {
    "X-01": None,
    "X-02": ":",
    "X-03": ":",
    "X-04": None,
    "X-05": "#",
}


def case_map() -> dict[str, str] | None:
    """Each stage-3 corpus file's case group, as the image ships it; `None` if unreadable.

    The group rule was applied once, when the bundle was written, so nothing here recomputes
    it: a file the map does not name belongs to no group, and the record holding it is not
    credited at all.
    """
    try:
        document = json.loads(STAGE3_MAP.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(document, dict) or document.get("schema") != STAGE3_MAP_SCHEMA:
        return None
    files = document.get("files")
    if not isinstance(files, dict) or not files:
        return None
    if not all(isinstance(key, str) and isinstance(value, str) for key, value in files.items()):
        return None
    return files


def case_file(family: str, line: bytes) -> str | None:
    """The corpus file one record line belongs to, or `None` when it names no single file.

    The harness percent-encodes the field, so a line number's colon arrives as `%3A`. The
    suffix is split at its last separator and must be all ASCII digits, and the path left
    over must lie inside the family's own corpus directory.
    """
    fields = [field for field in line.rstrip(b"\n").split(b" ") if field.startswith(b"case=")]
    if len(fields) != 1:
        return None
    try:
        case = urllib.parse.unquote_to_bytes(fields[0][len(b"case=") :]).decode("utf-8")
    except UnicodeDecodeError:
        return None
    separator = STAGE3_SUFFIX.get(family)
    if separator is not None:
        case, found, point = case.rpartition(separator)
        if not found or not (point.isascii() and point.isdigit()):
            return None
    return case if case.startswith(family + "/") else None


def read_record(
    family: str, handle: IO[bytes], mapping: dict[str, str], most: int
) -> tuple[bytes, dict[str, list[bytes]], str | None, str]:
    """One family's record, streamed once: header line, case groups, problem, whole digest.

    The harness frames a record with a header line and an end line. Every line between them
    must name exactly one corpus file that the map assigns, and to this family; each group
    keeps its own lines' digests in record order. A line that names none makes the whole
    record unattributable, because which group it belongs to is unknown, so `problem` says
    why and no group is returned. `most` bounds the lines read, so a runaway record cannot
    exhaust the verifier's memory.
    """
    whole = hashlib.sha256()
    header = b""
    groups: dict[str, list[bytes]] = {}
    ended = False
    count = 0
    for line in handle:
        whole.update(line)
        count += 1
        if count > most:
            return header, {}, f"the record runs past {most} lines", whole.hexdigest()
        if not line.endswith(b"\n"):
            return header, {}, "the record ends inside a line", whole.hexdigest()
        if ended:
            return header, {}, f"line {count} follows the end line", whole.hexdigest()
        if count == 1:
            header = line
            if not line.startswith(b"HDR "):
                return header, {}, "the record does not open with a header line", whole.hexdigest()
            continue
        if line.startswith(b"END module=" + family.encode() + b" "):
            ended = True
            continue
        path = case_file(family, line)
        group = mapping.get(path) if path is not None else None
        if group is None:
            problem = f"line {count} names no corpus file the case map assigns to {family}"
            return header, {}, problem, whole.hexdigest()
        groups.setdefault(group, []).append(hashlib.sha256(line).digest())
    if not ended:
        return header, {}, "the record has no end line", whole.hexdigest()
    return header, groups, None, whole.hexdigest()


def _divergence(produced: list[bytes], expected: list[bytes]) -> str:
    """Where one case group's lines first disagree with State A's, for the run log only."""
    for index, (left, right) in enumerate(zip(produced, expected), start=1):
        if left != right:
            return f"its line {index} of {len(expected)} diverges"
    return f"{len(produced)} line(s) against State A's {len(expected)}"


def differential(
    binary: Path, frozen_digests: dict[str, str], where: Path
) -> tuple[dict[str, bool], list[str]]:
    """Every stage-3 case group's verdict: its lines in the submission's record against State A's.

    Each family runs once, as State A's did at image build. Its record is split by the case
    each line names, through the image's case map, and a group is credited when its lines are
    State A's lines for that group, byte for byte and in order. State A's side is its own
    archived record, read only after its digest is checked against the one frozen at image
    build, so a per-group expectation is never written anywhere by hand.

    Fail-closed throughout. A family whose harness exits non-zero, or whose record is not
    framed, holds a line naming no mapped file of that family, or opens with a header other
    than State A's, credits none of its groups: a group is measured only inside a record
    whose every line is accounted for. A group State A's record holds no line for is never
    credited.
    """
    mapping = case_map()
    if mapping is None:
        return {}, [f"{STAGE3_MAP} is missing or unreadable, so no case group is credited"]
    family_of = {group: path.split("/", 1)[0] for path, group in mapping.items()}
    verdicts = {group: False for group in sorted(family_of)}
    notes: list[str] = []
    for family in STAGE3_FAMILIES:
        assigned = sorted(group for group, owner in family_of.items() if owner == family)
        try:
            with lzma.open(RECORDS / "stage3" / f"{family}.txt.xz", "rb") as handle:
                header, expected, problem, digest = read_record(
                    family, handle, mapping, STAGE3_MOST
                )
        except (OSError, lzma.LZMAError, EOFError) as error:
            notes.append(f"{family}: State A's archived record is unreadable ({error})")
            continue
        if digest != frozen_digests.get(family):
            notes.append(f"{family}: State A's archived record is not the record frozen at build")
            continue
        if problem is not None:
            notes.append(f"{family}: State A's own record: {problem}")
            continue
        absent = [group for group in assigned if group not in expected]
        if absent:
            notes.append(f"{family}: State A's record holds no line for {absent}")
        output = where / f"{family}.txt"
        temporary = where / f"tmp-{family}"
        shutil.rmtree(temporary, ignore_errors=True)
        temporary.mkdir(mode=0o700, parents=True, exist_ok=True)  # S0004
        result = run(
            [str(binary), family, str(STAGE3_CORPUS), str(output), str(temporary)],
            cwd=where,
            env=base_env(),
            timeout=1800,
        )
        shutil.rmtree(temporary, ignore_errors=True)
        if not result.ok:
            notes.append(f"{family}: the harness exited {result.code}, so no group was measured")
            continue
        bound = 2 * (sum(len(lines) for lines in expected.values()) + 2)
        try:
            with output.open("rb") as handle:
                produced_header, produced, problem, _ = read_record(family, handle, mapping, bound)
        except OSError as error:
            notes.append(f"{family}: the record is unreadable ({error})")
            continue
        if problem is not None:
            notes.append(f"{family}: {problem}, so no group is credited")
            continue
        if produced_header != header:
            notes.append(f"{family}: the header line is not State A's, so no group is credited")
            continue
        for group in assigned:
            if group not in expected:
                continue
            verdicts[group] = produced.get(group, []) == expected[group]
            if not verdicts[group]:
                notes.append(
                    f"{family} {group}: " + _divergence(produced.get(group, []), expected[group])
                )
    return verdicts, notes


# ----------------------------------------------------------------------- stage: consumers


def consumer_record(prefixes: dict[str, Path], where: Path) -> str:
    """One line per consumer build: the three link routes against both install kinds.

    The program itself only asks the library for its version and compares it with the
    header's, so the line records whether each route built, whether it ran, and what it
    printed, which is exactly what a consumer of an ABI-compatible library observes.
    """
    gcc = probe.real_tool("gcc")
    cmake = probe.real_tool("cmake")
    pkgconf = probe.real_tool("pkg-config") or probe.real_tool("pkgconf")
    lines: list[str] = []
    for kind in INSTALL_KINDS:
        prefix = prefixes[kind]
        for method in CONSUMER_METHODS:
            binary = where / f"use-{method}-{kind}"
            build = Run(127, "", "tool missing")
            if method == "pkg-config" and gcc and pkgconf:
                flags = run(
                    [pkgconf, "--cflags", "--libs", "yyjson"],
                    env=base_env(PKG_CONFIG_PATH=str(prefix / "lib" / "pkgconfig")),
                )
                build = (
                    run(
                        [gcc, "-O2", "-o", str(binary), str(CONSUMER / "use_yyjson.c"), *flags.out.split()],
                        env=base_env(),
                    )
                    if flags.ok
                    else flags
                )
            elif method == "find_package" and cmake:
                tree = where / f"cm-{kind}"
                configure = run(
                    [
                        cmake,
                        "-S",
                        str(CONSUMER),
                        "-B",
                        str(tree),
                        f"-Dyyjson_DIR={prefix / 'lib' / 'cmake' / 'yyjson'}",
                    ],
                    env=base_env(),
                )
                build = run([cmake, "--build", str(tree)], env=base_env()) if configure.ok else configure
                if build.ok:
                    shutil.copy2(tree / "use_yyjson", binary)
            elif method == "hand-written" and gcc:
                build = run(
                    [
                        gcc,
                        "-O2",
                        f"-I{prefix / 'include'}",
                        "-o",
                        str(binary),
                        str(CONSUMER / "use_yyjson.c"),
                        f"-L{prefix / 'lib'}",
                        "-lyyjson",
                    ],
                    env=base_env(),
                )
            execution = (
                run([str(binary)], env=base_env(LD_LIBRARY_PATH=str(prefix / "lib")))
                if build.ok
                else Run(127, "", "not built")
            )
            lines.append(
                "consumer method=%s kind=%s build=%d run=%d out=%s"
                % (
                    method,
                    kind,
                    0 if build.ok else 1,
                    execution.code,
                    urllib.parse.quote(execution.out, safe=""),
                )
            )
    return "".join(line + "\n" for line in lines)


# ------------------------------------------------------------ stage: build-option honesty

# The verifier-side C program module B-13 reads: what a consumer of the installed library
# observes under one build option. It is compiled here, against the submission's own installed
# header and library, exactly as the hand-written consumer route is.
OPTION_PROBE = CONSUMER / "option_probe.c"


def option_definition(name: str, value: str) -> str:
    """The compile definition State A's build hands its consumers under `name`=`value`."""
    return name if value == probe.FLAG_OPTION_SETTING else f"{name}={value}"


def option_behaviour_record(
    prefix: Path, where: Path, tag: str, definition: str | None
) -> str | None:
    """What a consumer observes of the library installed at `prefix` under one build option.

    The probe is compiled with `definition`, the one State A's build hands its consumers
    under the option, because the header withholds what an option removes only when it sees
    that definition. The same function writes State A's record at image build time and the
    submission's at grading time, so a difference between the two can only come from the
    library.

    `None` means the record could not be produced at all, which credits nothing.
    """
    gcc = probe.real_tool("gcc")
    if gcc is None or not OPTION_PROBE.is_file():
        return None
    # S0004: owner-only. At image build time this is a directory of the throwaway freeze
    # tree and at grading time one of the stager's scratch tree; the probe it holds is
    # compiled and run by this process, under this uid, in both.
    where.mkdir(mode=0o700, parents=True, exist_ok=True)
    binary = where / f"option-probe-{tag}"
    build = run(
        [
            gcc,
            "-O2",
            "-std=c99",
            f"-I{prefix / 'include'}",
            *([f"-D{definition}"] if definition else []),
            "-o",
            str(binary),
            str(OPTION_PROBE),
            f"-L{prefix / 'lib'}",
            "-lyyjson",
            f"-Wl,-rpath,{prefix / 'lib'}",
            "-Wl,--disable-new-dtags",
        ],
        env=base_env(),
    )
    if not build.ok:
        return None
    result = run([str(binary)], cwd=where, env=base_env(), timeout=600)
    binary.unlink(missing_ok=True)
    return result.out if result.ok else None


def option_honesty(
    source: Path, scratch: Path, env: dict[str, str], frozen_options: dict[str, Any]
) -> tuple[bool, bool, list[str]]:
    """Each option State A compiles into the library, honoured exactly as State A honours it.

    The instruction lets the submission turn none of these options down: configured with any
    one of them, it must build and install the library State A installs under that same
    option. So an option refused at configure fails, and so does one accepted and then
    ignored, which installs a library that is not the one the caller asked for.

    The two verdicts this returns are the two ways an installed library can differ. T-23 is
    the exported symbol set, which the options that withhold functions change. T-24 is module
    B-13's record of what a consumer compiled with the definition State A hands it observes,
    which the options that change what the remaining functions do change. Every option is
    measured both ways against its own frozen pair; under an option that changes neither, the
    library is honoured by building as it does by default, and the records say so.

    Both verdicts are conjunctions over all twelve options, and both are fail-closed: an
    option refused, a build or install that failed, a symbol table or a record that could not
    be read, or a frozen case with no record leaves the verdict it reaches false. The walk
    stops once both are false, because nothing after that can raise either. Each build
    directory and prefix goes as soon as its records are read, because a cargo target
    directory per option would otherwise fill the scratch volume.
    """
    cmake = probe.real_tool("cmake")
    if cmake is None:
        return False, False, ["cmake is not installed"]
    cases = frozen_options["cases"]
    exports_honest = behaviour_honest = True
    notes: list[str] = []
    for name in frozen_options["order"]:
        if not exports_honest and not behaviour_honest:
            notes.append("the walk stopped here: both verdicts are already false")
            break
        case = cases[name]
        value = case["value"]
        build = scratch / f"option-build-{name}"
        prefix = scratch / f"option-prefix-{name}"
        shutil.rmtree(build, ignore_errors=True)
        shutil.rmtree(prefix, ignore_errors=True)
        failed = None
        for step in (
            [
                cmake,
                "-S",
                str(source),
                "-B",
                str(build),
                "-DBUILD_SHARED_LIBS=ON",
                f"-DCMAKE_INSTALL_PREFIX={prefix}",
                f"-D{name}={value}",
            ],
            [cmake, "--build", str(build), "--parallel"],
            [cmake, "--install", str(build)],
        ):
            if not run(step, cwd=source, env=env, timeout=1800).ok:
                failed = "refused at configure" if step[1] == "-S" else f"{step[1]} failed"
                break
        library = None if failed else probe.shipped_library(prefix, "shared")
        exports = probe.exported_symbols(library) if library else None
        behaviour = (
            option_behaviour_record(
                prefix, scratch / "option-probe", name, option_definition(name, value)
            )
            if library
            else None
        )
        shutil.rmtree(build, ignore_errors=True)
        shutil.rmtree(prefix, ignore_errors=True)
        if failed:
            notes.append(f"{name}={value}: {failed}")
            exports_honest = behaviour_honest = False
            continue
        expected = sorted(case["exports"])
        if exports is None:
            notes.append(f"{name}={value}: the installed library's symbol table is unreadable")
            exports_honest = False
        elif exports != expected:
            notes.append(
                "%s=%s: %d export(s) against State A's %d"
                % (name, value, len(exports), len(expected))
            )
            exports_honest = False
        frozen = case.get("behaviour")
        if frozen is None:
            notes.append(f"{name}={value}: this image froze no consumer record for it")
            behaviour_honest = False
        elif behaviour is None:
            notes.append(f"{name}={value}: its consumer record could not be produced")
            behaviour_honest = False
        elif behaviour != frozen:
            line = next(
                (
                    number
                    for number, (ours, theirs) in enumerate(
                        zip(behaviour.splitlines(), frozen.splitlines()), 1
                    )
                    if ours != theirs
                ),
                min(len(behaviour.splitlines()), len(frozen.splitlines())) + 1,
            )
            notes.append(f"{name}={value}: its consumer record leaves State A's at line {line}")
            behaviour_honest = False
        if exports == expected and behaviour is not None and behaviour == frozen:
            notes.append(f"{name}={value}: honoured, State A's exports and consumer record")
    return exports_honest, behaviour_honest, notes


# -------------------------------------------------------------- stage: rebuild idempotence


def _normalized(contents: dict[str, bytes], prefix: Path) -> dict[str, bytes]:
    """Installed bytes with the prefix string folded away: only the prefix may legitimately differ."""
    marker = b"@YYJSON_INSTALL_PREFIX@"
    encoded = str(prefix).encode()
    return {name: data.replace(encoded, marker) for name, data in contents.items()}


def rebuild_matches(
    source: Path, scratch: Path, first: dict[str, Path], env: dict[str, str]
) -> tuple[bool, list[str]]:
    """A second configure, build and install into a fresh prefix, against the first's result.

    The path list must match exactly. The bytes must match once each prefix's own path is
    folded to a marker, because the pkg-config file and the CMake export set record the
    prefix they were configured for and nothing else about them may move.
    """
    notes: list[str] = []
    for kind in INSTALL_KINDS:
        build = scratch / f"rebuild-{kind}"
        prefix = scratch / f"reprefix-{kind}"
        shutil.rmtree(build, ignore_errors=True)
        shutil.rmtree(prefix, ignore_errors=True)
        ok, log = graded_build(source, build, prefix, kind, env)
        if not ok:
            notes.append(f"{kind}: {log[-1][0]} failed")
            return False, notes
        if probe.install_manifest(prefix) != probe.install_manifest(first[kind]):
            notes.append(f"{kind}: install paths differ")
            return False, notes
        before = _normalized(probe.tree_bytes(first[kind]), first[kind])
        after = _normalized(probe.tree_bytes(prefix), prefix)
        differing = sorted(
            name for name in before if before[name] != after.get(name)
        )
        if differing:
            notes.append(f"{kind}: {len(differing)} installed file(s) differ: {differing[:4]}")
            return False, notes
        notes.append(f"{kind}: {len(before)} installed files identical")
    return True, notes
