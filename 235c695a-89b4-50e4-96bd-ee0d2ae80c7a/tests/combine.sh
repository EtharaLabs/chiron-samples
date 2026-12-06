#!/bin/sh
# Stage 3 of the two-stage judge. trinity/tools/judge_combine.py runs this in the verifier's
# runtime image with no network and a read-only root, over stage 1's request and stage 2's scores:
#   compiled = (4 x test_output + judge) / 5, to four places, where test_output is the compiled
#   layer's weighted mean stage 1 bound into the request and judge is the weighted mean of the
#   judged criteria's scores under the weights of /tests/judge.toml;
#   reward = compiled when every gate in /tests/.gate/judge.toml scores 1, and 0 with
#   trinity_gate 0 when one scores 0.
# A criterion or a gate with no score writes nothing, so no reward is claimed.
set -eu
request=/judge/judge-request.json
scores=/judge/judge-scores.json
out=/logs/verifier/reward.json
test_output=$(head -c 65536 "$request" | sed -n 's/^{"compiled":{[^}]*"test_output":\([0-9.eE+-]*\)[,}].*/\1/p')
if [ -z "$test_output" ]; then
  echo "combine: the request binds no compiled test_output" >&2
  exit 1
fi
grep -o '"id":"[^"]*","judgmentId":"[^"]*","score":[01],"status":"scored"' "$scores" | awk -v t="$test_output" -v out="$out" '
  FILENAME == "/tests/judge.toml" && /^\[\[criterion\]\]/ { id = "" }
  FILENAME == "/tests/judge.toml" && /^id = "/ { id = $0; sub(/^id = "/, "", id); sub(/".*/, "", id) }
  FILENAME == "/tests/judge.toml" && /^weight = / && id != "" { w = $0; sub(/^weight = /, "", w); weight[id] = w + 0; judged[++nj] = id; id = "" }
  FILENAME == "/tests/.gate/judge.toml" && /^id = "/ { g = $0; sub(/^id = "/, "", g); sub(/".*/, "", g); gate[++ng] = g }
  FILENAME != "/tests/judge.toml" && FILENAME != "/tests/.gate/judge.toml" {
    item = $0; sub(/^"id":"/, "", item); sub(/".*/, "", item)
    value = $0; sub(/.*"score":/, "", value); sub(/,.*/, "", value)
    score[item] = value + 0; scored[item] = 1
  }
  END {
    if (nj == 0 || ng == 0) { print "combine: no judged criterion or no gate is declared" > "/dev/stderr"; exit 1 }
    for (n = 1; n <= nj; n++) {
      if (!(judged[n] in scored)) { print "combine: no score for " judged[n] > "/dev/stderr"; exit 1 }
      sum += weight[judged[n]] * score[judged[n]]; total += weight[judged[n]]
    }
    passed = 1
    for (n = 1; n <= ng; n++) {
      if (!(gate[n] in scored)) { print "combine: no score for " gate[n] > "/dev/stderr"; exit 1 }
      if (score[gate[n]] < 1) passed = 0
    }
    judge = sum / total; compiled = (4 * t + judge) / 5
    if (passed) printf "{\"compiled\":%.4f,\"judge\":%.4f,\"reward\":%.4f,\"test_output\":%.4f}\n", compiled, judge, compiled, t > out
    else printf "{\"compiled\":%.4f,\"judge\":%.4f,\"reward\":0,\"test_output\":%.4f,\"trinity_gate\":0}\n", compiled, judge, t > out
  }
' /tests/judge.toml /tests/.gate/judge.toml -
