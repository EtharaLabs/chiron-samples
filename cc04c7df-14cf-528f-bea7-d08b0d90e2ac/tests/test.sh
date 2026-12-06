#!/usr/bin/env bash
# Stage 1 of the two-stage grade: compiled items only, no network, no judge, run as uid 2002.
# Every zero carries the code of its control or step in /logs/verifier/detail.json, beside the reward
# file that run read, which detail.json reports under its reward_file key (schema folding-stats.detail/v2).
# A fault that cannot be graded prints its code, writes it to verifier-error.txt, writes no reward.json
# and so leaves reward_file null.
set -uo pipefail
umask 077
export TMPDIR=/var/lib/grader/tmp
# Reward Kit imports LiteLLM; keep its price table local so nothing reaches for a network that is not there.
export LITELLM_LOCAL_MODEL_COST_MAP=True
logs=/logs/verifier
fault() {
  echo "$1" | tee "$logs/verifier-error.txt"
  exit 1
}
# Harbor reads the reward from the host as neither uid 2002 nor, on a Linux daemon, root. Once no
# submission process is left, the exit trap opens the log tree back up for reading; nobody but the
# grader can write it.
released=0
trap '/usr/bin/python3 /tests/.verifier/detail.py; [ "$released" -eq 1 ] && chmod -R a+rX "$logs"' EXIT
# The log tree becomes grader-only before any submission code runs; /tests is grader-only in the image.
if ! /opt/grader/bin/claim -R 2002:2002 "$logs" || ! chmod -R go-rwx "$logs"; then
  echo "V-CLAIM: $logs could not be made grader-only"
  exit 1
fi
rm -rf "$logs/reward.json" "$logs/reward.txt" "$logs/reward-details.json" "$logs/verifier-error.txt" \
  "$logs/judge-request.json" "$logs/detail.json" "$logs/ctrf.json" "$logs/grade" "$TMPDIR"
mkdir -p "$TMPDIR"
/usr/bin/python3 /tests/.verifier/grade.py > "$logs/grade.log" 2>&1
submission_gone=0
for _ in $(seq 1 150); do
  /opt/grader/bin/as-app /usr/bin/kill -KILL -1 2> /dev/null
  if ! pgrep -u 2000 -r D,R,S,T,t,W,P,I > /dev/null 2>&1; then submission_gone=1; break; fi
  sleep 0.2
done
[ "$submission_gone" -eq 1 ] || fault "V-SURVIVORS: live processes of the submission uid 2000 survived 30 s of SIGKILL"
released=1
mkdir -p "$TMPDIR"
if [ ! -s "$logs/ctrf.json" ]; then
  printf '{"results": {"tool": {"name": "folding-stats-migration-grader"}, "summary": {"tests": 3, "passed": 0, "failed": 3}, "tests": [%s]}}\n' \
    '{"name": "s1_no_transplant", "status": "failed", "message": "G-NO-REPORT: grade.py wrote no report"}, {"name": "s1_no_forwarding", "status": "failed", "message": "G-NO-REPORT: grade.py wrote no report"}, {"name": "s1_no_verifier_detection", "status": "failed", "message": "G-NO-REPORT: grade.py wrote no report"}' \
    > "$logs/ctrf.json"
fi
# Stage 2 input: the judge-request.json packet. Stage 1 itself calls no judge.
/usr/bin/python3 /tests/.verifier/request.py 2>> "$logs/grade.log" \
  || fault "V-REQUEST: the judge request could not be written; see grade.log"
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
# No veto fired: the compiled reward is the weighted test_output score, written once by rewardkit.
cat > "$veto_scratch/compiled/reward.toml" <<'REWARD'
[[reward]]
name = "reward"
aggregation = "weighted-mean"
weights = { test_output = 1 }

[[reward]]
name = "compiled"
aggregation = "weighted-mean"
weights = { test_output = 1 }

[[reward]]
name = "test_output"
aggregation = "weighted-mean"
weights = { test_output = 1 }

[scoring.test_output]
aggregation = "weighted-mean"
REWARD
rewardkit "$veto_scratch/compiled" || fault "V-ROUTE: rewardkit wrote no compiled reward"
