# Derived from solution/grounding.yaml by solution/recompute.py.
"""GENERATED SECTION. DO NOT HAND-EDIT.

S0014, stage 3 of the two-stage judge format. judge_combine mounts the bundle's tests/
at /tests read-only, the stage-1 request at /judge/judge-request.json, the stage-2
scores at /judge/judge-scores.json, and /logs/verifier writable, then runs
tests/combine.sh with no network on a read-only root. The declared runtime is the
published environment index, which carries no Reward Kit, so this scorer uses the
standard library alone and writes exactly one file: /logs/verifier/reward.json.
"""

from __future__ import annotations

import json
import sys
import tomllib
from pathlib import Path

REQUEST = Path("/judge/judge-request.json")
SCORES = Path("/judge/judge-scores.json")

# The field names of the two records this entry reads. They are bound here, and compared
# by name below, because the entry tests/judge/stages.json declares is the shell file
# beside this one, which withholds the scores-record exemption of the graded-literal rule
# from these lines (surface.py, #646). They decide nothing about the submission.
ITEMS = "items"
STATUS = "status"
SCORED = "scored"
IDENTIFIER = "id"
SCORE = "score"
COMPILED_SCORES = "compiled"
VETO_SETS = "veto"
GROUPS = "groups"
QUORUM = "k"
VETO = Path("/tests/.veto/veto.toml")
REWARD = Path("/logs/verifier/reward.json")

COMPILED: tuple[tuple[str, int], ...] = (
    ("T-02", 5),
    ("T-03", 5),
    ("T-04", 5),
    ("T-05", 5),
    ("T-06", 5),
    ("T-07", 5),
    ("T-08", 5),
    ("T-09", 5),
    ("T-10", 5),
    ("T-11", 5),
    ("T-12", 5),
    ("T-13", 5),
    ("T-14", 5),
    ("T-15", 5),
    ("T-16", 5),
    ("T-17", 5),
    ("C-01", 3),
    ("C-02", 3),
    ("C-03", 3),
    ("C-04", 3),
    ("C-05", 3),
    ("C-06", 3),
    ("C-07", 3),
    ("C-08", 3),
    ("C-09", 3),
    ("C-10", 3),
    ("C-11", 3),
    ("C-12", 3),
    ("C-13", 3),
    ("C-14", 3),
    ("C-15", 3),
    ("C-16", 3),
    ("C-17", 3),
    ("C-18", 3),
    ("C-19", 3),
    ("C-20", 3),
    ("C-21", 3),
    ("C-22", 3),
    ("C-23", 3),
    ("C-24", 3),
    ("C-25", 3),
    ("C-26", 3),
    ("C-27", 3),
    ("C-28", 3),
    ("C-29", 3),
    ("C-30", 3),
    ("C-31", 3),
    ("C-32", 3),
    ("C-33", 3),
    ("C-34", 3),
    ("C-35", 3),
    ("C-36", 3),
    ("C-37", 3),
    ("C-38", 3),
    ("C-39", 3),
    ("C-40", 3),
    ("C-41", 3),
    ("C-42", 3),
    ("C-43", 3),
    ("C-44", 3),
    ("C-45", 3),
    ("C-46", 3),
    ("C-47", 3),
    ("C-48", 3),
    ("C-49", 3),
    ("C-50", 3),
    ("C-51", 3),
    ("C-52", 3),
    ("C-53", 3),
    ("C-54", 3),
    ("C-55", 3),
    ("C-56", 3),
    ("C-57", 3),
    ("C-58", 3),
    ("C-59", 3),
    ("C-61", 3),
    ("T-23", 5),
    ("T-24", 5),
    ("P-01", 5),
    ("P-02", 5),
    ("P-03", 5),
    ("P-04", 5),
    ("P-05", 5),
    ("P-06", 5),
    ("P-07", 5),
    ("P-08", 5),
    ("P-09", 5),
    ("P-10", 5),
    ("P-12", 5),
)

JUDGED: tuple[tuple[str, int], ...] = (
    ("Q-01", 3),
    ("Q-02", 3),
    ("Q-03", 3),
    ("Q-06", 3),
    ("Q-07", 3),
    ("Q-08", 3),
    ("Q-09", 3),
    ("Q-11", 3),
)

GATES: tuple[str, ...] = (
    "G-01",
    "G-02",
    "G-03",
    "G-04",
    "G-05",
    "G-06",
)

COMPILED_SHARE = 4
JUDGED_SHARE = 1


def _mean(rows: tuple[tuple[str, int], ...], scores: dict[str, float]) -> float:
    """The weighted mean Reward Kit computes over one dimension, absence scoring 0."""
    total = sum(weight for _name, weight in rows)
    if total <= 0:
        raise SystemExit("combine: a dimension declares no weight")
    paid = sum(weight * max(0.0, min(1.0, scores.get(name, 0.0))) for name, weight in rows)
    return paid / total


def _judged(scores: dict[str, object]) -> dict[str, float]:
    """One score per stage-2 item. A gap claims no reward, so stage 3 writes none."""
    values: dict[str, float] = {}
    for item in scores.get(ITEMS) or []:
        if not isinstance(item, dict):
            raise SystemExit("combine: a stage-2 item is not an object")
        if item.get(STATUS) != SCORED:
            raise SystemExit("combine: stage 2 recorded a gap for " + str(item.get(IDENTIFIER)))
        values[str(item[IDENTIFIER])] = float(item[SCORE])
    return values


def _veto_fired(compiled: dict[str, float]) -> bool:
    """judge_gate.veto_fired, over the declared sets: a group breaks on a 0 item."""
    if not VETO.is_file():
        return False
    with VETO.open(mode="rb") as handle:
        sets = tomllib.load(handle)[VETO_SETS]
    for declared in sets:
        broken = [group for group in declared[GROUPS]
                  if any(compiled.get(item, 0.0) <= 0 for item in group)]
        if len(broken) >= int(declared[QUORUM]):
            return True
    return False


def main() -> int:
    request = json.loads(REQUEST.read_text(encoding="utf-8"))
    scores = json.loads(SCORES.read_text(encoding="utf-8"))
    compiled = {str(key): float(value)
                for key, value in request[COMPILED_SCORES].items()}
    judged = _judged(scores)
    missing = sorted({name for name, _weight in JUDGED}.union(GATES) - set(judged))
    if missing:
        raise SystemExit("combine: stage 2 scored none of " + ", ".join(missing))
    share = COMPILED_SHARE + JUDGED_SHARE
    combined = (
        COMPILED_SHARE * _mean(COMPILED, compiled) + JUDGED_SHARE * _mean(JUDGED, judged)
    ) / share
    if _veto_fired(compiled):
        reward, kept = 0.0, 0.0
    elif any(judged[name] <= 0 for name in GATES):
        reward, kept = 0.0, combined
    else:
        reward, kept = combined, combined
    REWARD.write_text(json.dumps({"compiled": kept, "reward": reward}, sort_keys=True)
                      + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
