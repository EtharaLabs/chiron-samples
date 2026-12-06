"""Bind frozen source, compiled scores and the sealed judge declaration; no calls."""
import json
import tomllib
from pathlib import Path
from typing import Final

from facts import packet
from grading import Results
from static_context import DATA, STATE_A

TESTS: Final = Path(__file__).resolve().parents[1]
IDENTIFIERS: Final = json.loads((TESTS / "grader/data/request-identifiers.json").read_text())
OUTPUT: Final = Path("/logs/verifier")
SOURCE: Final = Path("/handoff/source")
PINNED: Final = ("provider", "model", "temperature", "seed", "trials", "passLabel")


def emit(results: Results) -> None:
    zero_codes = [identity for section in (results["items"], results["groups"], results["families"])
                  for identity, row in section.items() if row["status"] != "pass"]
    (OUTPUT / "zero-codes.json").write_text(json.dumps(zero_codes) + "\n")
    stages = json.loads((TESTS / "judge/stages.json").read_text())
    weights = json.loads((DATA / "weights.json").read_text())
    compiled = {identity: float(row["status"] == "pass") for section in (results["items"], results["groups"], results["families"])
                for identity, row in section.items()}
    compiled[IDENTIFIERS["aggregate"]] = sum(compiled[key] * weights[key] for key in weights) / sum(weights.values())
    # One packet per capture, shared by every judged item: deterministic AST facts
    # against State A first, then the excerpts those facts cite.
    evidence = packet(SOURCE, STATE_A)
    frame = OUTPUT / "packet"
    frame.mkdir(parents=True, exist_ok=True, mode=0o700)
    (frame / "source-facts.txt").write_text(evidence)
    controls = json.loads((DATA / "judge-controls.json").read_text())
    criteria = []
    for name in ("judge.toml", ".gate/judge.toml"):
        criteria.extend(tomllib.loads((TESTS / name).read_text())["criterion"])
    request = {
        "schemaVersion": "trinity.judge-request/v1", **{key: stages[key] for key in PINNED},
        "prompt": (TESTS / "judge/prompt.md").read_text(),
        "items": [{"id": row["id"], "criterion": row["description"], "controls": controls[row["id"]]}
                  for row in criteria],
        "output": evidence, "compiled": compiled,
    }
    content = json.dumps(request, sort_keys=True, ensure_ascii=False, separators=(",", ":")) + "\n"
    if len(content.encode()) > 16 * 1024 * 1024:
        raise PermissionError("C-judge-packet-bound")
    (OUTPUT / "judge-request.json").write_text(content)


def main() -> None:
    """Emit from the verifier-owned results stage_one wrote after reaping each submission process."""
    emit(json.loads((OUTPUT / "results.json").read_text()))


if __name__ == "__main__":
    main()
