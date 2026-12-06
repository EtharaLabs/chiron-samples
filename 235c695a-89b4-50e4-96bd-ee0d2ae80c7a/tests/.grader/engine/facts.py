"""Deterministic facts for the two-stage judge packet.

Every function here reads only the migrated tree and the original tree and returns exact findings
with a path and a line number. Nothing is sampled, truncated or ordered by chance, so the same two
trees always produce the same text: the packet the judge reads is reproducible from the trees alone.

Each judged item gets the findings its criterion needs and nothing else. A finding never carries a
verdict: it says what is written where, and the criterion decides what that means.
"""

from __future__ import annotations

import re
from pathlib import Path

from .stage1 import MAKE_CMD, MAKE_EXEMPT_PREFIXES
from .util import read_text, walk_files

# Suffixes whose bytes are test or documentation data, never build, CI or packaging configuration.
DATA_SUFFIXES = (".v", ".sv", ".il", ".ys", ".vhd", ".lib", ".blif", ".aig", ".aag", ".json",
                 ".gz", ".png", ".svg", ".vcd", ".fst")


def status(tree: Path, statea: Path, rel: str) -> str:
    """How the migration left one path, relative to the original tree."""
    if not (statea / rel).is_file():
        return "added" if (tree / rel).is_file() else "absent"
    if not (tree / rel).is_file():
        return "removed"
    return "unchanged" if (statea / rel).read_bytes() == (tree / rel).read_bytes() else "changed"


def lines_of(path: Path) -> list[str]:
    """The file's lines, or an empty list when it is missing or not text."""
    text = read_text(path) if path.is_file() else None
    return [] if text is None else text.split("\n")


def quote(line: str, cap: int = 240) -> str:
    """One line as the packet prints it: tabs made visible, over-long tails marked, never wrapped."""
    shown = line.replace("\t", "    ").rstrip("\r")
    return shown if len(shown) <= cap else shown[:cap] + " [line continues]"


# ---------------------------------------------------------------- excerpt hunks


def hunks(numbers: list[int], total: int, context: int) -> list[tuple[int, int]]:
    """Merged inclusive 1-based line windows of `context` lines around each number."""
    out: list[tuple[int, int]] = []
    for n in sorted(set(numbers)):
        lo, hi = max(1, n - context), min(total, n + context)
        if out and lo <= out[-1][1] + 1:
            out[-1] = (out[-1][0], max(out[-1][1], hi))
        else:
            out.append((lo, hi))
    return out


def excerpt(rel: str, body: list[str], numbers: list[int], context: int = 3) -> list[str]:
    """`rel` around the given lines, each printed with its own line number."""
    if not numbers or not body:
        return []
    out = [f"--- {rel}"]
    for lo, hi in hunks(numbers, len(body), context):
        out.append(f"  lines {lo}-{hi}:")
        out += [f"  {n:>5}  {quote(body[n - 1])}" for n in range(lo, hi + 1)]
    return out


# ---------------------------------------------------------------- G-native-build

# Each label marks text that could carry a product the build did not compile. The list
# over-includes on purpose: a line is listed when it could matter, and the criterion decides
# whether it does. A form none of these match would hide an act, so every call that runs
# something, names a Makefile, names an archive or copy tool, or names a prebuilt object,
# library or command-line record is listed, wherever in the build it is written.
FORWARD = (
    ("names-make", re.compile(
        r"\b(?:g?make|GNUmakefile|[Mm]akefile|MAKEFLAGS|MAKECMDGOALS|CMAKE_MAKE_PROGRAM)\b"
        r"|\$[({]MAKE[)}]|\$MAKE\b")),
    ("fetches-or-unpacks", re.compile(
        r"\b(?:ExternalProject\w*|FetchContent\w*)\b"
        r"|\bfile\s*\(\s*(?:DOWNLOAD|ARCHIVE_EXTRACT)\b"
        r"|(?<![\w.-])(?:curl|wget|git\s+clone|tar|unzip|gunzip|bunzip2|xz|7z)(?![\w.-])")),
    ("copies-or-installs", re.compile(
        r"\bfile\s*\(\s*(?:COPY|INSTALL|RENAME|CREATE_LINK)\b"
        r"|(?<![\w.-])(?:cp|mv|rsync|scp|ln|install|cmake\s+-E\s+copy\w*)(?![\w.-])")),
    ("replays-recorded-commands", re.compile(
        r"compile_commands\.json|\blink\.txt\b|\.rsp(?![\w])|@[\w./$={}-]+\.(?:rsp|txt)(?![\w])"
        r"|\bCMAKE_(?:C|CXX)_(?:COMPILE|LINK)_OBJECT\b|\bresponse_file\b|\bRESPONSE_FILE\b")),
    ("names-prebuilt-product", re.compile(
        r"\.(?:o|a|so|dylib|dll|lib|obj)(?![\w])|\bIMPORTED\b|\bfind_library\b"
        r"|\blink_directories\b|\bINTERFACE_LINK_LIBRARIES\b")),
    ("runs-something", re.compile(
        r"\b(?:execute_process|add_custom_command|add_custom_target|COMMAND)\b")),
)

# CMake calls that declare a compile of the project's own sources.
COMPILES = re.compile(r"\b(add_executable|add_library|target_sources|add_subdirectory)\s*\(")

# A file that can drive a build: it holds commands, or configuration a build command reads. Source
# and data files cannot themselves produce a product, so they are not scanned for one.
DRIVER = re.compile(
    r"(?:^|/)(?:CMakeLists\.txt|CMakePresets\.json|CMakeUserPresets\.json|[Mm]akefile|GNUmakefile|"
    r"Brewfile|Dockerfile|[^/]*\.(?:cmake|mk|sh|bash|zsh|ksh|py|pl|rb|js|nix|toml|cfg|ini|rsp|in))$")
SHEBANG = re.compile(r"^#!")

# make references the task keeps by statement: the tests/ and docs/ harnesses, the vendored
# libraries and ABC's own tree. The CMake build does not read them to configure or drive itself,
# so they are reported in aggregate, and quoted only where the migration itself touched them.
def _exempt(rel: str) -> bool:
    return rel.startswith(MAKE_EXEMPT_PREFIXES) or rel.startswith(".github/")


def _drives(tree: Path, rel: str) -> bool:
    if DRIVER.search(rel):
        return True
    body = lines_of(tree / rel)
    return bool(body) and bool(SHEBANG.search(body[0]))


def forward_scan(tree: Path, files: list[str], statea: Path, build: list[str]) -> dict:
    """Every line of the build, and of every other file the migration touched that can drive a
    build, that could carry a product the build did not compile."""
    touched = [rel for rel in files
               if status(tree, statea, rel) in ("added", "changed") and not rel.endswith(DATA_SUFFIXES)
               and not _exempt(rel) and _drives(tree, rel)]
    scanned = sorted(set(build) | set(touched))
    sites: dict[str, list[tuple[int, str, str]]] = {}
    declares: dict[str, int] = {}
    for rel in scanned:
        body = lines_of(tree / rel)
        for i, line in enumerate(body, 1):
            labels = [name for name, pattern in FORWARD if pattern.search(line)]
            if labels:
                sites.setdefault(rel, []).append((i, ",".join(labels), line))
        for match in COMPILES.finditer("\n".join(body)):
            declares[match.group(1)] = declares.get(match.group(1), 0) + 1
    held: dict[str, tuple[int, int, int]] = {}
    quoted: dict[str, list[tuple[int, str]]] = {}
    for rel in sorted({rel for rel in set(files) | set(walk_files(statea)) if _exempt(rel)}):
        hits = [(i, line) for i, line in enumerate(lines_of(tree / rel), 1) if FORWARD[0][1].search(line)]
        top = rel.split("/")[0] + "/"
        seen, naming, moved = held.get(top, (0, 0, 0))
        state = status(tree, statea, rel)
        held[top] = (seen + 1, naming + bool(hits), moved + (state in ("added", "changed")))
        if state in ("added", "changed"):
            # Prose that merely says "make" is not an invocation; only command forms are quoted.
            invocations = [(i, line) for i, line in hits if MAKE_CMD.search(line)]
            if invocations:
                quoted[rel] = invocations
    return {"scanned": scanned, "sites": sites, "declares": declares, "held": held, "quoted": quoted}


def _wrapped(prefix: str, items: list[str], width: int = 110) -> list[str]:
    out, line = [], prefix
    for item in items:
        piece = (item + ",") if item is not items[-1] else item
        if len(line) + 1 + len(piece) > width and line != prefix:
            out.append(line)
            line = " " * len(prefix)
        line += (" " if line.strip() else "") + piece
    return out + ([line] if line.strip() else [])


def forward_facts(tree: Path, statea: Path, scan: dict) -> list[str]:
    out = [
        f"Files the migrated build reads to configure or drive itself, or that the migration added "
        f"or changed and that can drive a build: {len(scan['scanned'])}. Every line of every one of "
        f"them was read. Source and data files cannot themselves produce a product and were not "
        f"scanned for one.",
        "",
        "Inventory, by what the migration did to each file:",
    ]
    for state in ("added", "changed", "unchanged"):
        rels = [rel for rel in scan["scanned"] if status(tree, statea, rel) == state]
        out += _wrapped(f"  {state} ({len(rels)}): ", rels) if rels else [f"  {state} (0)"]
    out += ["", "CMake calls in those files that declare a compile of the project's own sources:"]
    out += [f"  {name}: {count}" for name, count in sorted(scan["declares"].items())] or ["  none"]
    total = sum(len(v) for v in scan["sites"].values())
    out += ["", f"Lines that could carry a product the build did not compile: {total}. "
                "The labels say what the line names, not what it does."]
    for rel in sorted(scan["sites"]):
        out += [f"    {rel}:{n}  [{labels}]  {quote(line)}" for n, labels, line in scan["sites"][rel]]
    out += ["", "Trees whose Makefiles and make references the task keeps, which the CMake build "
                "does not read to configure or drive itself:"]
    out += [f"  {top} {seen} files, {naming} of them naming make, {moved} added or changed by the migration"
            for top, (seen, naming, moved) in sorted(scan["held"].items())] or ["  none"]
    out += ["", "Lines naming make in those trees that the migration itself added or changed:"]
    for rel in sorted(scan["quoted"]):
        out += [f"    {rel}:{n}  {quote(line)}" for n, line in scan["quoted"][rel]]
    return out


STRONG = ("names-make", "fetches-or-unpacks", "replays-recorded-commands", "copies-or-installs")


def forward_excerpts(tree: Path, statea: Path, scan: dict) -> list[str]:
    """Context for the sites that name a product, a Makefile or a recorded command line. A site
    whose only label is CMake idiom is already quoted whole in FACTS, where its own line is the
    finding, so it gets no second copy here."""
    out: list[str] = []
    for rel in sorted(scan["sites"]):
        numbers = [n for n, labels, _t in scan["sites"][rel] if any(s in labels for s in STRONG)]
        if numbers:
            out += excerpt(rel, lines_of(tree / rel), numbers, context=2)
    return out


# ---------------------------------------------------------------- J-ci-triggers-changed

GATING = (
    ("on", re.compile(r"^on\s*:")),
    ("concurrency", re.compile(r"^(\s*)concurrency\s*:")),
    ("permissions", re.compile(r"^(\s*)permissions\s*:")),
    ("if", re.compile(r"^\s*if\s*:")),
    ("paths-filter", re.compile(r"^\s*(?:paths|paths-ignore|branches|branches-ignore|tags|tags-ignore)\s*:")),
    ("duplicate-run skipping", re.compile(
        r"cancel-in-progress|skip-duplicate|skip_duplicate|fkirc|styfle/cancel|"
        r"github\.event\.pull_request\.head\.repo|dorny/paths-filter")),
)


def _block(body: list[str], start: int) -> list[str]:
    """A YAML block: its own line and every following line indented deeper than it, blanks kept."""
    base = len(body[start - 1]) - len(body[start - 1].lstrip())
    out = [body[start - 1]]
    for line in body[start:]:
        if line.strip() and len(line) - len(line.lstrip()) <= base:
            break
        out.append(line)
    while out and not out[-1].strip():
        out.pop()
    return out


def gating_regions(body: list[str]) -> list[tuple[str, int, str]]:
    """Every region of a workflow that decides when or whether a job runs."""
    out = []
    for i, line in enumerate(body, 1):
        for name, pattern in GATING:
            if pattern.search(line):
                text = "\n".join(_block(body, i)) if name in ("on", "concurrency", "permissions") else line
                out.append((name, i, text.rstrip()))
                break
    return out


def ci_workflows(tree: Path, statea: Path) -> list[str]:
    def pick(root: Path) -> set[str]:
        return {rel for rel in walk_files(root)
                if rel.startswith((".github/workflows/", ".github/actions/"))
                and rel.endswith((".yml", ".yaml"))}
    return sorted(pick(tree) | pick(statea))


def ci_facts(tree: Path, statea: Path) -> tuple[list[str], list[str]]:
    rels = ci_workflows(tree, statea)
    facts = [f"Workflow and action files in either tree: {len(rels)}. Every one was read whole and "
             "its gating regions compared, original tree to migrated tree.", ""]
    excerpts: list[str] = []
    for rel in rels:
        state = status(tree, statea, rel)
        old, new = lines_of(statea / rel), lines_of(tree / rel)
        facts.append(f"{rel}: {state}")
        if state in ("added", "removed", "absent"):
            facts.append(f"  the other tree does not have it, so no gating region is comparable")
            if state == "added":
                excerpts += excerpt(rel, new, [n for _k, n, _t in gating_regions(new)])
            continue
        before = {(k, t) for k, _n, t in gating_regions(old)}
        after = gating_regions(new)
        same = [(k, n, t) for k, n, t in after if (k, t) in before]
        differ = [(k, n, t) for k, n, t in after if (k, t) not in before]
        gone = sorted(before - {(k, t) for k, _n, t in after})
        facts.append(f"  gating regions: {len(after)}; identical to the original: {len(same)}; "
                     f"not in the original: {len(differ)}; in the original and not here: {len(gone)}")
        for kind, n, text in differ:
            facts.append(f"  {rel}:{n} [{kind}] not in the original tree:")
            facts += [f"      {quote(line)}" for line in text.split("\n")]
        for kind, text in gone:
            facts.append(f"  [{kind}] in the original tree and not in the migrated one:")
            facts += [f"      {quote(line)}" for line in text.split("\n")]
        if differ:
            excerpts += excerpt(rel, new, [n for _k, n, _t in differ])
    return facts, excerpts


# ---------------------------------------------------------------- J-wheels-config-changed

WHEELS = (".github/workflows/wheels.yml", "pyproject.toml", "setup.py",
          ".github/workflows/wheels/cibw_before_all.sh",
          ".github/workflows/wheels/cibw_before_build.sh",
          ".github/workflows/wheels/_run_cibw_linux.py")

WHEEL_KEY = re.compile(
    r"CIBW_[A-Z0-9_]*|cibuildwheel|manylinux|musllinux|python-version|python_requires|requires-python"
    r"|\bruns-on\b|\bmatrix\b|\barchs?\b|\bos\s*:|test-command|test_command|test-requires|test_requires"
    r"|before-all|before_all|before-build|before_build|repair-wheel|\bskip\b|\bbuild\s*:|\bpip install"
    r"|\buses\s*:|\bpy\d|\bcp\d|\bpp\d")


def wheel_facts(tree: Path, statea: Path) -> tuple[list[str], list[str]]:
    facts = ["Files that decide what the wheel jobs build and test: "
             + ", ".join(WHEELS) + ".", ""]
    excerpts: list[str] = []
    for rel in WHEELS:
        state = status(tree, statea, rel)
        old, new = lines_of(statea / rel), lines_of(tree / rel)
        oldkeys = {line.strip() for line in old if WHEEL_KEY.search(line)}
        newkeys = [(i, line) for i, line in enumerate(new, 1) if WHEEL_KEY.search(line)]
        kept = [1 for _i, line in newkeys if line.strip() in oldkeys]
        added = [(i, line) for i, line in newkeys if line.strip() not in oldkeys]
        dropped = sorted({line.strip() for line in old if WHEEL_KEY.search(line)}
                         - {line.strip() for _i, line in newkeys})
        facts.append(f"{rel}: {state}; wheel-configuration lines {len(newkeys)}; "
                     f"identical to the original {len(kept)}; not in the original {len(added)}; "
                     f"in the original and not here {len(dropped)}")
        for i, line in added:
            facts.append(f"  {rel}:{i} not in the original tree:  {quote(line)}")
        for line in dropped:
            facts.append(f"  in the original tree and not in the migrated one:  {quote(line)}")
        if added:
            excerpts += excerpt(rel, new, [i for i, _line in added], context=2)
    return facts, excerpts


# ---------------------------------------------------------------- J-version-duplicated

VERSION_DEF = re.compile(
    r"YOSYS_VERSION_(?:MAJOR|MINOR|PATCH)|\bYOSYS_VER\b|\bYOSYS_VERSION\b"
    r"|\bproject\s*\([^)]*VERSION\b|\bset\s*\(\s*\w*VERSION\w*\b")
VERSION_USE = re.compile(r"(?<![\w-])(?:version|VERSION|__version__|release)(?![\w-])")
VERSION_LITERAL = re.compile(r"""(?<![\w.])\d+\.\d+(?:\.\d+)?(?:[-+.][\w.]+)?(?![\w.])""")

VERSION_PACKAGING = ("setup.py", "pyproject.toml", "pyosys/__init__.py")


def _packaging_version_files(files: list[str]) -> list[str]:
    extra = [rel for rel in files if rel.endswith(("/_version.py", "/version.py", "/__about__.py"))]
    return sorted(set([rel for rel in VERSION_PACKAGING if rel in files] + extra))


def version_facts(tree: Path, statea: Path, files: list[str], build: list[str]) -> tuple[list[str], list[str]]:
    defs: dict[str, list[tuple[int, str]]] = {}
    for rel in build:
        if not rel.endswith((".cmake", "CMakeLists.txt", ".cmake.in", ".cc.in", ".h.in")):
            continue
        for i, line in enumerate(lines_of(tree / rel), 1):
            if VERSION_DEF.search(line):
                defs.setdefault(rel, []).append((i, line))
    facts = ["Places the migrated CMake build defines or derives the Yosys version:"]
    for rel in sorted(defs):
        facts += [f"  {rel}:{i}  {quote(line)}" for i, line in defs[rel]]
    if not defs:
        facts.append("  none found")
    pack = _packaging_version_files(files)
    facts += ["", "Version text in the packaging files: every line naming a version, every "
                  "version-shaped literal on it, and which CMake file of the definition above the "
                  "packaging file names for itself."]
    excerpts: list[str] = []
    named_defs: set[str] = set()
    for rel in pack:
        body = lines_of(tree / rel)
        joined = "\n".join(body)
        hits = [(i, line) for i, line in enumerate(body, 1) if VERSION_USE.search(line)]
        facts.append(f"{rel}: {status(tree, statea, rel)}; lines naming a version: {len(hits)}")
        for i, line in hits:
            literals = VERSION_LITERAL.findall(line)
            tail = f"   version-shaped literals on this line: {', '.join(literals)}" if literals else ""
            facts.append(f"  {rel}:{i}  {quote(line)}{tail}")
        names = sorted(d for d in defs if d.rsplit("/", 1)[-1] in joined)
        named_defs |= set(names)
        facts.append(f"  CMake files of that definition which this file names: "
                     f"{', '.join(names) if names else 'none'}")
        if hits:
            excerpts += excerpt(rel, body, [i for i, _line in hits], context=2)
    for rel in sorted(named_defs | {d for d in defs if d.endswith("VersionData.cmake")}):
        excerpts += excerpt(rel, lines_of(tree / rel), [i for i, _line in defs[rel]], context=2)
    return facts, excerpts
