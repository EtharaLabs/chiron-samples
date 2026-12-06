"""Stage 1's last step: bind the compiled scores, the sealed judge declaration and the packet.

Writes /logs/verifier/judge-request.json for stage 2, which judges every item of tests/judge.toml
and tests/.gate/judge.toml outside this container. No model is called here. The request carries
each item's frozen controls (three that pass and three that fail, each a packet the same builder
wrote for a known tree), the packet grade.py wrote for this snapshot, and every compiled item's
score: 1 when the item passed as decided, 0 otherwise, plus their weighted mean D under
`test_output`. A snapshot without a packet gets no request, so stage 2 cannot judge it.
"""

from __future__ import annotations

import json
import os
import sys
import tomllib
from pathlib import Path
from typing import Final

GRADER: Final = Path(__file__).resolve().parent
TESTS: Final = Path(os.environ.get("GRADED_TESTS", "/tests"))
LOGS: Final = Path(os.environ.get("GRADED_LOGS", "/logs/verifier"))
PACKET: Final = LOGS / "packet" / "source-facts.txt"
PINNED: Final = ("provider", "model", "temperature", "seed", "trials", "passLabel")
AGGREGATE: Final = "test_output"
BOUND: Final = 16 * 1024 * 1024


def compiled(graded: dict, register: dict) -> dict[str, float]:
    """Every compiled item at 1.0 when it passed as decided and 0.0 otherwise, and D."""
    verdicts = graded.get("items", {})
    scores: dict[str, float] = {}
    for row in register["items"]:
        verdict = verdicts.get(row["id"])
        held = isinstance(verdict, dict) and verdict.get("pass") is True and verdict.get("observed") is not None
        scores[row["id"]] = 1.0 if held else 0.0
    weights = {row["id"]: int(row["weight"]) for row in register["items"]}
    scores[AGGREGATE] = sum(scores[item] * weight for item, weight in weights.items()) / sum(weights.values())
    return scores


def controls(store: dict, item: str) -> list[dict[str, str]]:
    return [{"caseId": row["caseId"], "referenceLabel": row["referenceLabel"], "output": store["packets"][row["packet"]]}
            for row in store["items"][item]]


def emit() -> None:
    graded = json.loads((LOGS / "graded.json").read_text(encoding="utf-8"))
    packet = graded.get("extra", {}).get("judge_packet", {})
    if packet.get("status") != "ready":
        raise SystemExit(f"no judge packet: {json.dumps(packet, sort_keys=True)[:400]}")
    register = json.loads((GRADER / "items.json").read_text(encoding="utf-8"))
    stages = json.loads((TESTS / "judge/stages.json").read_text(encoding="utf-8"))
    store = json.loads((GRADER / "data/judge-controls.json").read_text(encoding="utf-8"))
    criteria = []
    for name in ("judge.toml", ".gate/judge.toml"):
        criteria.extend(tomllib.loads((TESTS / name).read_text(encoding="utf-8"))["criterion"])
    request = {
        "schemaVersion": "trinity.judge-request/v1",
        **{key: stages[key] for key in PINNED},
        "prompt": (TESTS / "judge/prompt.md").read_text(encoding="utf-8"),
        "items": [{"id": row["id"], "criterion": row["description"], "controls": controls(store, row["id"])}
                  for row in criteria],
        "output": PACKET.read_text(encoding="utf-8"),
        "compiled": compiled(graded, register),
    }
    content = json.dumps(request, sort_keys=True, ensure_ascii=False, separators=(",", ":")) + "\n"
    if len(content.encode("utf-8")) > BOUND:
        raise SystemExit(f"the judge request exceeds {BOUND} bytes")
    (LOGS / "judge-request.json").write_text(content, encoding="utf-8")


if __name__ == "__main__":
    try:
        emit()
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print(f"judge request: {type(exc).__name__}: {exc}", file=sys.stderr)
        raise SystemExit(1) from None
