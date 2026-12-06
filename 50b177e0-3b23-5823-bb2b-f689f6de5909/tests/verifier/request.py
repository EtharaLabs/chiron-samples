# Derived from solution/grounding.yaml by solution/recompute.py.
"""GENERATED SECTION. DO NOT HAND-EDIT.

S0014 stage 1. Run as root by tests/test.sh, ahead of the veto block, with no network
and no provider route. It writes one file and calls no judge.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path

# Seconds any helper command may run before the grader stops waiting.
REWARDKIT_SECONDS = 1800

TESTS = Path("/tests")
DECLARATION = Path("/opt/verifier/judge/stages.json")
PROMPT = Path("/opt/verifier/judge/prompt.md")
CONTROLS = Path("/opt/verifier/controls.json")
REQUEST = Path("/logs/verifier/judge-request.json")
PACKET = Path("/logs/verifier/packet")
PARTS = ("part-1.rs", "part-2.rs", "part-3.rs",)
RUBRICS = (TESTS / "judge.toml", TESTS / ".gate/judge.toml")
SCHEMA = "trinity.judge-request/v1"

# Bound by name for the same reason tests/combine.py binds its own: a comparison that
# carries one of these schema keys as a literal is read as a graded literal, and these
# name the shape of the declaration and the rubrics, not anything about the submission.
JUDGMENTS = "judgments"
CRITERION_ROWS = "criterion"
IDENTIFIER = "id"
DESCRIPTION = "description"
CONTROL_ITEMS = "items"
PINNED = ("provider", "model", "temperature", "seed", "trials", "passLabel")


def _walk(node: object):
    """Every criterion row of a reward-details.json tree, components included."""
    if not isinstance(node, dict):
        return
    yield from node.get("criteria") or []
    for part in node.get("components") or []:
        yield from _walk(part.get("detail") if isinstance(part, dict) else None)


def compiled() -> dict[str, float]:
    """The compiled scores, graded here because a fired veto ends the script first.

    The scratch copy drops every TOML, .gate and .veto, which is the veto route's own
    rule: what is left registers the compiled criteria and reaches no judge. A name
    graded more than once keeps its lowest value, as the derived template does.
    """
    with tempfile.TemporaryDirectory() as scratch:
        tree = Path(scratch) / "compiled"
        shutil.copytree(TESTS, tree, symlinks=True)
        for name in (".gate", ".veto"):
            shutil.rmtree(tree / name, ignore_errors=True)
        for path in tree.rglob("*.toml"):
            path.unlink()
        reward = Path(scratch) / "reward.json"
        subprocess.run(
            ["rewardkit", str(tree), "--output", str(reward)],
            check=True,
            stdout=subprocess.DEVNULL, timeout=REWARDKIT_SECONDS,
        )
        details = json.loads((reward.parent / "reward-details.json").read_text("utf-8"))
    values: dict[str, float] = {}
    for detail in details.values():
        for row in _walk(detail):
            name, value = str(row["name"]), float(row["value"])
            values[name] = min(value, values.get(name, value))
    if not values:
        raise SystemExit("request: the compiled grading named no criterion")
    return {name: max(0.0, min(1.0, value)) for name, value in values.items()}


def criteria() -> dict[str, str]:
    """Every judged id with its criterion text, the rubric then the gate.

    judge_request.criteria unions the two rubrics and require_sealed compares the
    request's item map against it, so both are read here and from nowhere else.
    """
    rows: dict[str, str] = {}
    for path in RUBRICS:
        with path.open(mode="rb") as handle:
            document = tomllib.load(handle)
        for row in document.get(CRITERION_ROWS) or []:
            identifier = str(row[IDENTIFIER])
            if identifier in rows:
                raise SystemExit(f"request: {identifier} is declared twice")
            rows[identifier] = str(row[DESCRIPTION])
    return rows


def output() -> str:
    """The solver output in its own field: the packet parts, framed and named.

    Root lifted these from the stager, so they are the bytes the gate and the rubric
    read. An absent part is named as absent rather than dropped, so the judge sees the
    same frame for a short submission as for a long one.
    """
    frames = []
    for name in PARTS:
        path = PACKET / name
        text = path.read_text("utf-8", errors="replace") if path.is_file() else "(absent)"
        frames.append(f"=== {name} ===\n{text}\n")
    return "".join(frames)


def main() -> int:
    declaration = json.loads(DECLARATION.read_text("ascii"))
    controls = json.loads(CONTROLS.read_text("ascii"))[CONTROL_ITEMS]
    rows = criteria()
    if set(rows) != set(declaration[JUDGMENTS]):
        raise SystemExit("request: the rubrics and the declaration name different items")
    request = {key: declaration[key] for key in PINNED}
    request["schemaVersion"] = SCHEMA
    request["prompt"] = PROMPT.read_text("ascii")
    request["output"] = output()
    request["compiled"] = compiled()
    request["items"] = [
        {
            "id": identifier,
            "criterion": rows[identifier],
            "controls": controls[identifier],
        }
        for identifier in sorted(rows)
    ]
    REQUEST.write_text(
        json.dumps(request, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        + "\n",
        encoding="utf-8",
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
