"""Stage 1 of the two-stage judge: write /logs/verifier/judge-request.json (trinity.judge-request/v1).

Reward Kit grades the compiled criteria again in a scratch copy of /tests that holds no TOML, no
.gate and no .veto, so the request binds the scores the veto route reads, with the compiled
layer's weighted mean as test_output. The request also binds the pins of /tests/judge/stages.json,
the prompt /tests/judge/prompt.md, every judged criterion and the gate with their six known
controls, and the packet the grader wrote of the collected tree. No judge is called here: this
verifier has no network.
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
GRADER = Path("/opt/grader")
PACKET = Path("/logs/verifier/grader/packet.txt")
OUT = Path("/logs/verifier/judge-request.json")
PINNED = ("provider", "model", "temperature", "seed", "trials", "passLabel")
LIMIT = 16 * 1024 * 1024
NO_PACKET = "(no packet: the grader stopped before it read the collected tree)\n"


def load(path: Path) -> dict:
    with path.open("rb") as handle:
        return tomllib.load(handle)


def criteria() -> dict[str, str]:
    found: dict[str, str] = {}
    for path in (TESTS / "judge.toml", TESTS / ".gate/judge.toml"):
        for row in load(path).get("criterion") or []:
            found[row["id"]] = row["description"]
    return found


def walk(node: object):
    if not isinstance(node, dict):
        return
    yield from node.get("criteria") or []
    for part in node.get("components") or []:
        yield from walk(part.get("detail") if isinstance(part, dict) else None)


def number(value: float) -> int | float:
    return int(value) if float(value).is_integer() else value


def compiled() -> dict[str, int | float]:
    scratch = Path(tempfile.mkdtemp(prefix="judge-request-"))
    try:
        copy = scratch / "compiled"
        shutil.copytree(TESTS, copy, symlinks=True)
        for name in (".gate", ".veto"):
            shutil.rmtree(copy / name, ignore_errors=True)
        for path in copy.rglob("*.toml"):
            path.unlink()
        subprocess.run(["rewardkit", str(copy), "--output", str(scratch / "reward.json")], check=True, stdout=sys.stderr, timeout=REWARDKIT_SECONDS)
        reward = json.loads((scratch / "reward.json").read_text(encoding="utf-8"))
        details = json.loads((scratch / "reward-details.json").read_text(encoding="utf-8"))
    finally:
        shutil.rmtree(scratch, ignore_errors=True)
    values: dict[str, float] = {}
    for detail in details.values():
        for row in walk(detail):
            name, value = str(row["name"]), float(row["value"])
            values[name] = min(value, values.get(name, value))
    values["test_output"] = float(reward["reward"])
    return {name: number(value) for name, value in values.items()}


def main() -> int:
    stages = json.loads((TESTS / "judge/stages.json").read_text(encoding="utf-8"))
    table = json.loads((GRADER / "controls.json").read_text(encoding="utf-8"))
    packets: dict[str, str] = {}

    def control(case: str) -> str:
        if case not in packets:
            packets[case] = (GRADER / "controls" / f"{case}.txt").read_text(encoding="utf-8")
        return packets[case]

    request = {
        "schemaVersion": "trinity.judge-request/v1",
        **{key: stages[key] for key in PINNED},
        "prompt": (TESTS / "judge/prompt.md").read_text(encoding="utf-8"),
        "items": [
            {
                "id": ident,
                "criterion": text,
                "controls": [{"caseId": case, "referenceLabel": label, "output": control(case)} for case, label in table[ident]],
            }
            for ident, text in criteria().items()
        ],
        "output": PACKET.read_text(encoding="utf-8") if PACKET.is_file() else NO_PACKET,
        "compiled": compiled(),
    }
    data = (json.dumps(request, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8")
    OUT.write_bytes(data)
    if len(data) > LIMIT:
        print(f"judge-request.json holds {len(data)} bytes, over the 16 MiB stage 2 reads: no reward follows", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
