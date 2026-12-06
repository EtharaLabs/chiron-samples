"""Write /logs/verifier/judge-request.json (trinity.judge-request/v1) from this trial's compiled grade.

Run by tests/test.sh after grade.py and before the compiled veto block. It reads the pins of
tests/judge/stages.json, the prompt of tests/judge/prompt.md, the criteria of tests/judge.toml and
tests/.gate/judge.toml, the known controls of tests/.data/judge-controls.json, the compiled verdicts
grade.py wrote, and the evidence files grade.py wrote. It calls no network and no model. On any fault
it writes nothing and exits 3, so tests/test.sh records the code V-REQUEST and no reward.
"""

from __future__ import annotations

import json
import os
import sys
import tomllib
from pathlib import Path

TESTS = Path("/tests")
LOGS = Path("/logs/verifier")
GRADE = LOGS / "grade"
OUTPUT = LOGS / "judge-request.json"
PINS = ("provider", "model", "temperature", "seed", "trials", "passLabel")
OUTPUT_LIMIT = 12 * 1024 * 1024


def _toml(path: Path) -> dict:
    with path.open("rb") as handle:
        return tomllib.load(handle)


def criteria() -> list[tuple[str, str]]:
    rows = _toml(TESTS / "judge.toml")["criterion"] + _toml(TESTS / ".gate/judge.toml")["criterion"]
    return [(str(row["id"]), str(row["description"])) for row in rows]


def compiled(items: list[dict]) -> dict[str, float]:
    try:
        verdicts = json.loads((GRADE / "verdicts.json").read_text(encoding="utf-8"))["items"]
    except (OSError, ValueError, KeyError, TypeError):
        verdicts = {}  # G-NO-REPORT: every compiled item scores 0, as test_output.py scores it
    out = {}
    for item in items:
        if item["mode"] == "compiled":
            row = verdicts.get(item["id"])
            out[item["id"]] = 1.0 if isinstance(row, dict) and row.get("passed") is True else 0.0
    return out


def evidence() -> str:
    folder = GRADE / "evidence"
    parts: list[str] = []
    used = 0
    for path in sorted(folder.glob("*.txt")):
        if path.is_symlink() or not path.is_file():
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        if used + len(text) > OUTPUT_LIMIT:
            parts.append(f"=== {path.name} not shown: evidence size limit ===\n")
            continue
        used += len(text)
        parts.append(text if text.endswith("\n") else text + "\n")
    return "".join(parts) or "(the submission has no new or changed source file)\n"


def build() -> dict:
    stages = json.loads((TESTS / "judge/stages.json").read_text(encoding="utf-8"))
    controls = json.loads((TESTS / ".data/judge-controls.json").read_text(encoding="utf-8"))["controls"]
    items = json.loads((TESTS / ".data/items.json").read_text(encoding="utf-8"))["items"]
    rows = []
    for ident, description in criteria():
        known = controls.get(ident)
        if not known:
            raise ValueError(f"{ident} has no known controls")
        rows.append({"id": ident, "criterion": description,
                     "controls": [{"caseId": c["caseId"], "referenceLabel": c["referenceLabel"],
                                   "output": c["output"]} for c in known]})
    return {key: stages[key] for key in PINS} | {
        "schemaVersion": "trinity.judge-request/v1",
        "prompt": (TESTS / "judge/prompt.md").read_text(encoding="utf-8"),
        "items": rows,
        "output": evidence(),
        "compiled": compiled(items),
    }


def main() -> int:
    try:
        text = json.dumps(build(), sort_keys=True, separators=(",", ":"), ensure_ascii=False) + "\n"
        old = os.umask(0o077)
        try:
            OUTPUT.write_text(text, encoding="utf-8")
        finally:
            os.umask(old)
    except (OSError, KeyError, TypeError, ValueError) as error:
        print(f"V-REQUEST: judge request not written: {error}", file=sys.stderr)
        return 3
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
