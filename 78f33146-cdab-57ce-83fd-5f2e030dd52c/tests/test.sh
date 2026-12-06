#!/bin/bash
set -euo pipefail
mkdir -p /logs/verifier
printf '%s\n' '{"reward":0.0,"compiled":0.0}' > /logs/verifier/reward.json
printf '%s\n' '["VERIFIER_NOT_FINISHED"]' > /logs/verifier/zero-codes.json
umask 077
export PYTHONDONTWRITEBYTECODE=1
export PATH=/opt/rewardkit/bin:/usr/local/bin:/usr/bin:/bin
python3() { /opt/rewardkit/bin/python -B "$@"; }
verifier_signal=''
trap 'verifier_signal=VERIFIER_SIGTERM; exit 143' TERM
trap 'verifier_signal=VERIFIER_SIGINT; exit 130' INT
trap 'verifier_signal=VERIFIER_SIGHUP; exit 129' HUP
report() {
  local verifier_status=$?
  set +e
  python3 /tests/test_output.py "$verifier_status" "$verifier_signal"
  local reward_status=$?
  python3 - <<'CTRF'
import json
import sys
from pathlib import Path

logs = Path("/logs/verifier")
layout = json.loads(Path("/tests/grader/data/items.json").read_text())
identities = [identity for stage in ("stage_i", "stage_ii", "stage_iii") for identity in layout[stage]]
held = dict.fromkeys(identities, False)
reasons = {}
try:
    sys.path.insert(0, "/tests/.grader")
    from grading import verdict
    passing = verdict(True, "")["status"]
    results = json.loads((logs / "results.json").read_text())
    for section in ("items", "groups", "families"):
        for identity, row in results[section].items():
            if identity in held:
                held[identity] = row["status"] == passing
                reasons[identity] = row["reason"]
except Exception as error:
    print(f"CTRF: grader results unavailable: {error}")
    held = dict.fromkeys(identities, False)
    reasons = {}
tests = [{"name": identity, "status": "passed" if held[identity] else "failed",
          "message": reasons.get(identity, "grader did not produce this check's outcome")}
         for identity in identities]
passed = sum(held.values())
report = {"results": {"tool": {"name": "datalab"}, "tests": tests,
                      "summary": {"tests": len(tests), "passed": passed,
                                  "failed": len(tests) - passed, "pending": 0,
                                  "skipped": 0, "other": 0, "start": 0, "stop": 0}}}
(logs / "ctrf.json").write_text(json.dumps(report, sort_keys=True) + "\n")
CTRF
  local ctrf_status=$?
  /usr/local/libexec/isolation-broker publish
  local publish_status=$?
  if [ "$verifier_status" -ne 0 ]; then return "$verifier_status"; fi
  if [ "$reward_status" -ne 0 ]; then return "$reward_status"; fi
  if [ "$ctrf_status" -ne 0 ]; then return "$ctrf_status"; fi
  return "$publish_status"
}
trap report EXIT
python3 /tests/.grader/stage_one.py || exit 1
# Write /logs/verifier/judge-request.json before the veto route can exit.
python3 /tests/.grader/request.py || exit 1

stage_one_reward() {
# trinity veto route begin (build item 8, #643): keep every line byte-identical to the template
veto_scratch="$(mktemp -d)" || exit 1
mkdir "$veto_scratch/compiled" || exit 1
cp -R /tests/. "$veto_scratch/compiled/" || exit 1
rm -rf "$veto_scratch/compiled/.gate" "$veto_scratch/compiled/.veto" || exit 1
find "$veto_scratch/compiled" -name '*.toml' -exec rm -f {} + || exit 1
rewardkit "$veto_scratch/compiled" --output "$veto_scratch/reward.json" || exit 1
veto_status=0
TRINITY_VETO_SCRATCH="$veto_scratch" python3 - <<'TRINITY_VETO' || veto_status=$?
import json
import os
import sys
import tomllib
from pathlib import Path

TESTS = Path("/tests")
SCRATCH = Path(os.environ["TRINITY_VETO_SCRATCH"])


def load(path):
    with path.open("rb") as handle:
        return tomllib.load(handle)


def walk(node):
    if not isinstance(node, dict):
        return
    yield from node.get("criteria") or []
    for part in node.get("components") or []:
        yield from walk(part.get("detail") if isinstance(part, dict) else None)


try:
    sets = load(TESTS / ".veto/veto.toml")["veto"]
    details = json.loads((SCRATCH / "reward-details.json").read_text(encoding="utf-8"))
    rows, values = [], {}
    for detail in details.values():
        for row in walk(detail):
            name, value = str(row["name"]), float(row["value"])
            rows.append((name, float(row.get("weight", 1.0))))
            values[name] = min(value, values.get(name, value))
    for path in sorted(TESTS.rglob("*.toml")):
        parts = path.relative_to(TESTS).parts
        if path.name == "reward.toml" or parts[0] in (".gate", ".veto"):
            continue
        for item in load(path).get("criterion") or []:
            if not isinstance(item.get("id"), str):
                sys.exit(2)
            rows.append((item["id"], float(item.get("weight", 1.0))))
    root = TESTS / "reward.toml"
    tables = load(root).get("reward") or [] if root.exists() else []
    names = ["reward"] + (["compiled"] if any(t.get("name") == "compiled" for t in tables) else [])
    failed, fired = [], False
    for veto in sets:
        broken = [g for g in veto["groups"] if any(values.get(i, 0.0) <= 0 for i in g)]
        fired = fired or len(broken) >= veto["k"]
        failed += [i for g in veto["groups"] for i in g if values.get(i, 0.0) <= 0]
except (OSError, KeyError, TypeError, ValueError, AttributeError):
    sys.exit(2)
if not fired:
    sys.exit(0)
route = SCRATCH / "route"
route.mkdir()
(route / "zeroed.py").write_text(
    "import json\n\nimport rewardkit as rk\n\n\n"
    '@rk.criterion(description="zeroed by the veto: {item}")\n'
    "def trinity_zeroed(workspace, item: str) -> float:\n    return 0.0\n\n\n"
    f"for name, weight in json.loads({json.dumps(rows)!r}):\n"
    "    rk.trinity_zeroed(name, name=name, weight=weight)\n",
    encoding="utf-8",
)
(route / "trinity_veto.py").write_text(
    "import rewardkit as rk\n\n\n"
    '@rk.criterion(description="veto failed: {items}")\n'
    "def trinity_veto(workspace, items: str) -> float:\n    return 0.0\n\n\n"
    f'rk.trinity_veto({", ".join(failed)!r}, name="trinity_veto", weight=0)\n',
    encoding="utf-8",
)
(route / "reward.toml").write_text(
    "".join(
        f'[[reward]]\nname = "{name}"\naggregation = "weighted-mean"\n'
        "weights = { zeroed = 1, trinity_veto = 0 }\n"
        for name in names
    ),
    encoding="utf-8",
)
sys.exit(10)
TRINITY_VETO
if [ "$veto_status" -eq 10 ]; then
  rewardkit "$veto_scratch/route"
  exit $?
elif [ "$veto_status" -ne 0 ]; then
  exit 1
fi
# trinity veto route end
cp "$veto_scratch/reward-details.json" /logs/verifier/reward-details.json || exit 1
python3 - "$veto_scratch/reward.json" > /logs/verifier/reward.json <<'STAGE_ONE' || exit 1
import json
import sys

with open(sys.argv[1], encoding="utf-8") as handle:
    value = json.load(handle)["reward"]
print(json.dumps({"reward": value, "compiled": value}))
STAGE_ONE
python3 /tests/test_output.py 0 '' || exit 1
}
stage_one_reward || exit 1
