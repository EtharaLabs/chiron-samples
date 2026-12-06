#!/usr/bin/env bash
# Verifier of the Argus Flask-to-FastAPI migration: stage 1 of the two-stage judge.
#
# R = 1[Stage I] x 1[Stage II] x 1[J0] x (0.8 x (135 + 195 x f + 7 x k) / 337 + 0.2 x q)
#   Stage I = every compiled item S1-S10; Stage II = fewer than k failed behaviour groups G01-G17,
#   with k = 1 declared in /opt/grader/items.json; J0 = the judged gate; f = the Stage III family
#   share survived, k (in the bracket) = the weighted share of K1-K5, q = the judged share.
#
# 1. The verifier freezes /app and hands the source to the non-root offline worker, then decides
#    every compiled item, writes them to /logs/verifier/graded.json and writes the snapshot's one
#    judge packet, FACTS then EXCERPTS, to /logs/verifier/packet/source-facts.txt.
# 2. request.py binds the compiled scores, tests/judge/stages.json, the prompt, every judged item
#    with its frozen controls and the packet into /logs/verifier/judge-request.json. No model is
#    called in this container.
# 3. veto: a Stage I item failed or k or more Stage II groups failed. Reward Kit scores a route on
#    which every compiled item and every q criterion keeps its id and weight and scores 0.
# 4. clear: this stage's reward is D, the weighted mean of the compiled items. Stage 2 judges J0
#    and q from the request; stage 3, tests/combine.sh, writes R from both.
set -uo pipefail

mkdir -p /logs/verifier

# Harbor resolves a trial from /logs/verifier/reward.json (or reward.txt) alone and raises
# RewardFileNotFoundError when neither exists, whatever this script's exit code. So a route that
# abandons the run still records a zero reward, and names the reason in reward-details.json so the
# infrastructure failure stays visible instead of reading as a scored submission. /logs/verifier
# also keeps graded-error.txt, and the exit code stays 75.
argus_abandon() {
  printf '{"status":"abandoned","reason":"%s"}\n' "$1" > /logs/verifier/reward-details.json
  printf '{"reward":0.0,"compiled":0.0}\n' > /logs/verifier/reward.json
  exit 75
}

timeout --kill-after=30 3000 /opt/grader/venv/bin/python /opt/grader/grade.py
pipeline=$?
if [ "$pipeline" -eq 75 ]; then
  argus_abandon "worker infrastructure; see graded-error.txt"
fi
if [ ! -s /logs/verifier/graded.json ]; then
  /opt/grader/venv/bin/python /opt/grader/grade.py --fallback "pipeline exited $pipeline"
fi
# Write /logs/verifier/judge-request.json before the veto route can exit. A snapshot whose packet
# could not be built scores 0 here, as stage 2 has nothing to judge it on.
/opt/grader/venv/bin/python -B /opt/grader/request.py 2> /logs/verifier/judge-request-error.txt \
  || argus_abandon "judge request unavailable; see judge-request-error.txt and graded.json extra.judge_packet"
rm -f /logs/verifier/judge-request-error.txt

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
