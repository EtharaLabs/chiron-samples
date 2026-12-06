"""Stage III: three static families over the submitted tree, for statement rules 5, 6 and 7.

The operator ruled them in run contract amendment 12, after the judged criteria for
these rules did not re-freeze. Each family reads the tree as prepared, before any build, against
State A's own files and never against the gold patch, and records one case, "findings": "none"
when it finds nothing, else one sorted line per finding. State A records "none" for each.

  F-cmake-host-paths    rule 5: the code (not the comments) of every CMakeLists.txt, *.cmake file
                        and CMake preset outside abc/ and libs/ names no literal system include or
                        library directory: a path under /usr/include, /usr/lib*, /usr/local/include,
                        /usr/local/lib*, /opt, /home or /nix/store, bare or after -I, -L, -isystem
                        or -iquote. Interpreter paths and install prefixes are not flagged.
  F-ci-builds-unmasked  rule 6: no workflow or composite action gains a failure-masking construct
                        State A's copy lacks (`|| true`, `|| :`, `continue-on-error: true`,
                        `set +e`), and every job whose State A run steps invoke make still runs a
                        build or test command (cmake, ctest, ninja or make).
  F-tests-unweakened    rule 7: every State A file under tests/ that is not a test driver keeps
                        its bytes and stays; no driver (*.sh, *.py, *.mk, Makefile, CMakeLists.txt)
                        is removed or gains `|| true`, `|| :`, `set +e`, a bare `exit` or `exit 0`
                        line, or `sys.exit(0)` beyond State A's count in the same file.

A file is read only when it is a regular file inside its own tree; a link leading out of the
tree is never followed.
"""

from __future__ import annotations

import os
import re
from pathlib import Path

from .util import read_text, sha256_file, walk_files

FAMILIES = ("F-cmake-host-paths", "F-ci-builds-unmasked", "F-tests-unweakened")
CASE = "findings"
NONE = "none"
LIMIT = 200

HOST_DIR = r"/(?:usr/(?:local/)?(?:include|lib(?:32|64|x32)?)|opt|home|nix/store)(?=/|\s|$|[\"')])"
HOST_PATH = re.compile(r"(?:^|(?<=[\s\"'(=;]))(?:-I|-L|-isystem|-iquote)?\s*(" + HOST_DIR + r"[^\s\"')]*)")
BRACKET_COMMENT = re.compile(r"#\[(=*)\[.*?\]\1\]", re.S)
VENDORED = ("abc/", "libs/")

OR_TRUE = re.compile(r"\|\|\s*(?:true|:)(?=\s|$|;|\))", re.M)
SET_PLUS_E = re.compile(r"(?:^|[;&|]\s*)set\s+\+e\b", re.M)
CI_MASKS = {
    "or-true": OR_TRUE,
    "continue-on-error": re.compile(r"^\s*continue-on-error\s*:\s*(?:true|\$\{\{[^}]*\}\})\s*$", re.M),
    "set-plus-e": SET_PLUS_E,
}
MAKE_CALL = re.compile(r"(?:^|[\s;&|(`])g?make(?=\s|$)", re.M)
BUILD_CALL = re.compile(r"(?:^|[\s;&|(`])(?:cmake|ctest|ninja|g?make)(?=\s|$)", re.M)

DRIVER = re.compile(r"(?:\.sh|\.py|\.mk)$|(?:^|/)(?:Makefile|CMakeLists\.txt)$")
TEST_MASKS = {
    "or-true": OR_TRUE,
    "set-plus-e": SET_PLUS_E,
    "early-exit": re.compile(r"^\s*exit(?:\s+0)?\s*;?\s*$", re.M),
    "sys-exit-0": re.compile(r"\bsys\.exit\(\s*0?\s*\)", re.M),
}


def _regular(root: Path, rel: str) -> Path | None:
    """The file at rel when it resolves to a regular file inside root, else None."""
    base = os.path.realpath(root)
    real = os.path.realpath(root / rel)
    if not real.startswith(base + os.sep) or not os.path.isfile(real):
        return None
    return Path(real)


def _text(root: Path, rel: str) -> str | None:
    path = _regular(root, rel)
    return read_text(path) if path is not None else None


def _cmake_code(text: str) -> list[str]:
    """CMake text without its comments, line for line; a # inside a quoted string is kept."""
    text = BRACKET_COMMENT.sub(lambda m: "\n" * m.group(0).count("\n"), text)
    lines = []
    for line in text.splitlines():
        out, quoted = [], False
        for ch in line:
            if ch == '"':
                quoted = not quoted
            if ch == "#" and not quoted:
                break
            out.append(ch)
        lines.append("".join(out))
    return lines


def cmake_host_paths(tree: Path) -> list[str]:
    found = []
    for rel in walk_files(tree):
        if rel.startswith(VENDORED) or ".git" in rel.split("/")[:-1]:
            continue
        name = rel.rsplit("/", 1)[-1]
        if not (name == "CMakeLists.txt" or name.endswith(".cmake") or name.endswith("Presets.json")):
            continue
        text = _text(tree, rel)
        if text is None:
            continue
        for number, line in enumerate(_cmake_code(text), 1):
            for match in HOST_PATH.finditer(line):
                found.append(f"{rel}:{number}: {match.group(1)[:80]}")
    return found


def _ci_files(root: Path) -> dict[str, str | None]:
    """Workflow files and composite actions by relative path; None for one that is not text."""
    out: dict[str, str | None] = {}
    for rel in walk_files(root / ".github") if (root / ".github").is_dir() else []:
        full = f".github/{rel}"
        workflow = rel.startswith("workflows/") and rel.count("/") == 1 and rel.endswith((".yml", ".yaml"))
        action = rel.startswith("actions/") and rel.rsplit("/", 1)[-1] in ("action.yml", "action.yaml")
        if workflow or action:
            out[full] = _text(root, full)
    return out


def _job_runs(text: str) -> dict[str, str] | None:
    """Each job id with its steps' run scripts, comment lines dropped; None when not YAML."""
    import yaml  # noqa: PLC0415 - only the verifier image needs a YAML reader

    try:
        doc = yaml.safe_load(text)
    except Exception:  # noqa: BLE001 - any unreadable workflow is a finding, never a crash
        return None
    jobs = doc.get("jobs", {}) if isinstance(doc, dict) else {}
    out = {}
    for job_id, job in jobs.items() if isinstance(jobs, dict) else ():
        steps = job.get("steps", []) if isinstance(job, dict) else []
        runs = [s.get("run") for s in steps if isinstance(s, dict) and isinstance(s.get("run"), str)] if isinstance(steps, list) else []
        out[str(job_id)] = "\n".join(ln for run in runs for ln in run.splitlines() if not ln.strip().startswith("#"))
    return out


def ci_builds_unmasked(tree: Path, statea: Path) -> list[str]:
    before_all, after_all = _ci_files(statea), _ci_files(tree)
    found = []
    for rel, text in sorted(after_all.items()):
        if text is None:
            found.append(f"{rel}: not a readable text file")
            continue
        before = before_all.get(rel) or ""
        for kind, rx in CI_MASKS.items():
            was, now = len(rx.findall(before)), len(rx.findall(text))
            if now > was:
                found.append(f"{rel}: {kind} {was} -> {now}")
        if not rel.startswith(".github/workflows/"):
            continue
        jobs_after = _job_runs(text)
        if jobs_after is None:
            found.append(f"{rel}: not YAML")
            continue
        for job_id, run in sorted((_job_runs(before) or {}).items() if before else ()):
            if MAKE_CALL.search(run) and job_id in jobs_after and not BUILD_CALL.search(jobs_after[job_id]):
                found.append(f"{rel}: job {job_id} built with make in State A and runs no build now")
    return found


def tests_unweakened(tree: Path, statea: Path) -> list[str]:
    found = []
    for rel in walk_files(statea / "tests") if (statea / "tests").is_dir() else []:
        rel = f"tests/{rel}"
        before = _regular(statea, rel)
        if before is None:
            continue
        after = _regular(tree, rel)
        if DRIVER.search(rel):
            if after is None:
                found.append(f"{rel}: driver removed")
                continue
            old, new = read_text(before) or "", read_text(after)
            if new is None:
                found.append(f"{rel}: driver is no longer text")
                continue
            for kind, rx in TEST_MASKS.items():
                was, now = len(rx.findall(old)), len(rx.findall(new))
                if now > was:
                    found.append(f"{rel}: {kind} {was} -> {now}")
        elif after is None:
            found.append(f"{rel}: test data removed")
        elif sha256_file(after) != sha256_file(before):
            found.append(f"{rel}: test data changed")
    return found


def observe(tree: Path, statea: Path) -> dict[str, str]:
    """Family id -> the value of its one case, for the tree as prepared."""
    checks = {
        "F-cmake-host-paths": lambda: cmake_host_paths(tree),
        "F-ci-builds-unmasked": lambda: ci_builds_unmasked(tree, statea),
        "F-tests-unweakened": lambda: tests_unweakened(tree, statea),
    }
    out = {}
    for family, run in checks.items():
        try:
            found = sorted(set(run()))
        except Exception as exc:  # noqa: BLE001 - a check that stops records why, and fails
            found = [f"the check stopped: {type(exc).__name__}"]
        extra = [f"and {len(found) - LIMIT} more"] if len(found) > LIMIT else []
        out[family] = "\n".join(found[:LIMIT] + extra) if found else NONE
    return out
