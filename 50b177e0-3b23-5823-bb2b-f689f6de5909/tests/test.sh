#!/bin/bash
# GENERATED SECTION. DO NOT HAND-EDIT.
# Derived from solution/grounding.yaml by solution/recompute.py.
#
# Entered as root. Root normalises the submission, takes /logs/verifier, and runs the graded
# pipeline once as uid 1000 under `env -i` with no inherited host credentials. The pipeline's
# stdout is the sole verdict payload. Root captures it under /run after the stager exits.
# Root then lifts the packet parts into files uid 1000 cannot write. It reads each
# as uid 1000, so a link in the stager's directory grants no extra access.
#
# S0014, two-stage judge format (trinity.judge-stages/v3). The model-judged criteria and the
# six gates are scored in stage 2, outside this verifier, so this script holds no provider
# route and the grader image ships no grader bytes to any registry. Stage 1 is this script:
# it grades the compiled criteria, writes /logs/verifier/judge-request.json as
# trinity.judge-request/v1 ahead of the veto block, and calls no judge. The write comes
# first because a fired veto ends the script and nothing has graded the compiled criteria at
# that point, so /opt/verifier/request.py grades them itself in a scratch copy of
# /tests with no judge TOMLs, no .gate and no .veto (ADR 0336). The gate route is dropped:
# stage 2 judges each gate, and stage 3 runs tests/combine.sh on the declared runtime.
#
# S0013, a root verifier kept. The probes showed that a non-root verifier cannot keep the
# ptrace loader observer and the compile recorder out of the submission's reach, so
# [verifier] user stays root and the root-only frame under /run and the setpriv drop to uid
# 1000 below stay exactly as they are. The evidence is the probe tree at
# runs/forge-elhaan-daud-ethara-ai-20261125t080937z-19f1d7/build/adr0436-9d3c1081/checker-source-ecb72e47/steering/s0013-probe/
# under this run's own private store, which a comment here may not spell in full.
#
# S0002, every zero names the control or the step that produced it. This script writes no
# reward bytes of its own: Reward Kit writes /logs/verifier/reward.json and names every zero
# in /logs/verifier/reward-details.json. A zero this script is the producer of is routed
# through /opt/verifier/zero-route, which carries the code as a weight-0 criterion name.
# The closed code set is verifier-entry-failed, request-write-failed, veto-fired, gate-failed, compiled-zero;
# /opt/verifier/zero-codes.json carries it with the step each code names.
#
# S0004, owner-only output trees. umask 077 and mode 0700 everywhere below, with one
# documented exception noted at the line that takes it.
set -euo pipefail
umask 077

# Establish the trusted reward destination before running the submission or any checker.
chown 0:0 /logs/verifier
# S0004 exception: Harbor fixes this directory, and uid 1000 must traverse it to write the
# stager tree it owns below. Only root can create an entry in it, and the files root writes
# in it stay at 0600 under the umask above.
chmod 0755 /logs/verifier

# /logs/verifier is root's, so nothing uid 1000 runs can plant a reward file there for a
# route that ends without writing one to leave in place. Clearing happens before the zero
# of record is routed, so no window leaves a zero reward without its reason beside it.
rm -f -- /logs/verifier/reward.json
rm -rf -- /logs/verifier/reward-details.json /logs/verifier/ctrf.json /logs/verifier/judge-request.json /logs/verifier/packet /logs/verifier/stager

# S0002: Reward Kit, not this script, writes every reward byte. The routed zero below is the
# zero of record from here on, so a run this script never finishes still carries its code in
# /logs/verifier/reward-details.json, which Reward Kit rewrites only when it scores again.
route_reward_zero() {
  trap - EXIT
  rewardkit "/opt/verifier/zero-route/$1" > /dev/null
}
route_reward_zero verifier-entry-failed
trap 'code=$?; if [ "$code" -ne 0 ]; then route_reward_zero verifier-entry-failed; fi; exit "$code"' EXIT
install -d -o 0 -g 0 -m 0700 -- /run/chiron-verifier
rm -f -- /run/chiron-verifier/observed.json

# Root's own Python reads no user site-packages, and root's home is not uid 1000's.
export PYTHONNOUSERSITE=1
export HOME=/root

grader_env=(HOME=/home/verifier VERIFIER_LOG_DIR=/logs/verifier/stager PYTHONNOUSERSITE=1)
for name in PATH VERIFIER_ROOT VERIFIER_SCRATCH CARGO_NET_OFFLINE LC_ALL LANG TZ SOURCE_DATE_EPOCH; do
  grader_env+=("$name=${!name}")
done
as_grader() {
  env -i "${grader_env[@]}" setpriv --reuid 1000 --regid 1000 --clear-groups -- "$@"
}

# A real agent's editor leaves new files at mode 0600, and Harbor's separate verifier copies
# the tree in with its numeric owner and mode, which uid 1000 then cannot read. Normalising
# rewrites no content, so it only removes owners and modes from what a verdict depends on,
# and it needs the privilege, so it runs here.
chown -R 1000:1000 /workspace/repo
chmod -R u+rwX /workspace/repo

# S0004: the stager gets one directory, owner-only and owned by the uid that writes it;
# the packet directory root lifts into is owner-only and root's.
mkdir -m 0700 -- /logs/verifier/packet /logs/verifier/stager
chown 1000:1000 -- /logs/verifier/stager

verdict_frame="$(as_grader python3 /opt/verifier/stage_note.py /workspace/repo)"
( umask 077; set -o noclobber; printf '%s' "$verdict_frame" > /run/chiron-verifier/observed.json )
unset verdict_frame

for part in part-1.rs part-2.rs part-3.rs; do
  as_grader head -c 1000000 -- "/logs/verifier/stager/packet/$part" > "/logs/verifier/packet/$part" \
    || rm -f -- "/logs/verifier/packet/$part"
done
report_recorded="$(date -u +%s%3N)" || report_recorded=
python3 - "$report_recorded" /run/chiron-verifier/observed.json > /logs/verifier/ctrf.json \
  <<'TRINITY_CTRF' || rm -f -- /logs/verifier/ctrf.json
import json
import sys
from pathlib import Path

sys.path.insert(0, "/opt/verifier")
from stage_note import ctrf

recorded = int(sys.argv[1])
observation = json.loads(Path(sys.argv[2]).read_bytes())
if not isinstance(observation, dict) or recorded <= 0:
    raise SystemExit(2)
print(json.dumps(ctrf(observation, recorded_ms=recorded), sort_keys=True))
TRINITY_CTRF

# S0014: write /logs/verifier/judge-request.json (trinity.judge-request/v1) here, ahead of
# the veto block below, because a fired veto ends this script. The writer grades the
# compiled criteria itself in a scratch copy of /tests with no judge TOMLs, no .gate and no
# .veto, so nothing on this path can reach a judge. S0002: a failure to write it is the
# request-write-failed step, and the zero it routes names that code.
python3 /opt/verifier/request.py || { route_reward_zero request-write-failed; exit 1; }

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

# S0014: the veto did not fire, so stage 1 publishes the compiled layer. The judged
# criteria and the gates are scored in stage 2 and stage 3 pays the combined reward, so
# the only gradeable dimension here is test_output. Reward Kit writes both
# /logs/verifier/reward.json and the reward-details.json beside it from this route, which
# is why this script still writes no reward bytes of its own (S0002). Phase verify item
# 7h.2 reads every compiled criterion out of those details.
stage1_scratch="$(mktemp -d)"
mkdir -- "$stage1_scratch/compiled"
cp -R /tests/. "$stage1_scratch/compiled/"
rm -rf -- "$stage1_scratch/compiled/.gate" "$stage1_scratch/compiled/.veto"
find "$stage1_scratch/compiled" -name '*.toml' -exec rm -f -- {} +
cp -- /opt/verifier/stage1-route/reward.toml "$stage1_scratch/compiled/reward.toml"
# The zero of record stays in place until Reward Kit has replaced it, so a failure here
# still leaves a zero that names the entry step rather than an unscored reward.
rewardkit "$stage1_scratch/compiled"
rm -rf -- "$stage1_scratch"

