#!/bin/bash
# Stage 1 of the two-stage judge: grades a submitted Yosys tree with no network. The compiled
# grader builds and probes the tree and decides Stage I, Stage II and Stage III, and Reward Kit turns
# its verdicts into the compiled scores. The judged criteria and the gate are scored by stage 2,
# outside this verifier, from the request this script writes; stage 3 (tests/combine.sh) writes the
# task's reward. The reward this script leaves is stage 1's own: zero on the veto route, otherwise
# the compiled layer's weighted mean.
set -uo pipefail
export PYTHONDONTWRITEBYTECODE=1
export PATH="/opt/rewardkit/bin:/usr/sbin:/usr/bin:/sbin:/bin"
umask 077
mkdir -p /logs/verifier/grader
chmod 700 /logs/verifier

# However the script ends, the veto route's own exit included, the grader writes its test report
# and the finished verdict becomes readable. The verdict stays root-only while submitted code runs;
# Harbor reads reward.json straight from the mounted log directory as the user that runs it.
report() {
  cd /opt/grader || return
  if ! python3 -m engine ctrf > /logs/verifier/grader/ctrf.log 2>&1; then
    # The grader itself could not write the report: every declared check is reported unresolved.
    python3 - >> /logs/verifier/grader/ctrf.log 2>&1 <<'GRADER_CTRF'
import json
import time

try:
    with open("/opt/grader/items.json", encoding="utf-8") as handle:
        items = json.load(handle)
except (OSError, ValueError):
    items = {}
names = [name for key in ("stage1", "stage2", "stage3", "gate", "judged") for name in items.get(key, [])]
tests = [
    {"name": name, "status": "other", "duration": 0, "message": "the grader stopped before it reported this check"}
    for name in names
]
tests.append(
    {"name": "grader-error", "status": "failed", "duration": 0, "message": "the grader could not write its report"}
)
now = int(time.time() * 1000)
summary = {"tests": len(tests), "passed": 0, "failed": 1, "skipped": 0, "pending": 0, "other": len(names)}
summary.update(start=now, stop=now)
report = {"results": {"tool": {"name": "yosys-cmake-grader"}, "summary": summary, "tests": tests}}
with open("/logs/verifier/ctrf.json", "w", encoding="utf-8") as handle:
    json.dump(report, handle, indent=1)
GRADER_CTRF
  fi
  chmod -R go+rX /logs/verifier
}
trap report EXIT

# The grader stops after Stage I when an item fails there, and before Stage III when veto_k Stage II
# groups fail: the rule tests/.veto/veto.toml declares for the veto route below.
veto_k=1
cd /opt/grader || exit 1
python3 -m engine grade --tree /app --k "$veto_k" > /logs/verifier/grader/engine.log 2>&1

# A host fault is no verdict on the submission: leave no reward, so the trial fails and is rerun.
veto_failed="$(python3 -m engine veto 2>> /logs/verifier/grader/engine.log)" ||
  veto_failed="grader-error: the grader could not report its verdict (exit $?)"
case "$veto_failed" in
  "grader-error: infrastructure fault"*) echo "$veto_failed" >&2; chmod -R go+rX /logs/verifier; exit 1 ;;
esac

# Stage 2's input, written ahead of the veto route so that a vetoed tree's request carries the
# compiled scores the veto fires on: /logs/verifier/judge-request.json.
python3 /opt/grader/request.py 2>> /logs/verifier/grader/request.log || exit 1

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

# No veto fired: stage 1's own reward is the compiled layer's weighted mean, as reward and as
# compiled, beside the compiled layer's details.
cp "$veto_scratch/reward-details.json" /logs/verifier/reward-details.json || exit 1
python3 - "$veto_scratch/reward.json" > /logs/verifier/reward.json <<'STAGE_ONE' || exit 1
import json
import sys

with open(sys.argv[1], encoding="utf-8") as handle:
    value = json.load(handle)["reward"]
print(json.dumps({"reward": value, "compiled": value}))
STAGE_ONE
