#!/bin/bash
# Empty-only rerun with discovery-safe helpers on the retained t3 verifier.
set -euo pipefail
arch=$1
out=$2
packet=$3
expected=$4
step=$5
slot="$HOME/745d2e/datalab/$step"
base="public.ecr.aws/d4u1d3p6/chiron@sha256:3f43f21c74a958cb2cc09f8c56aa5a5a9892540b7efb17d0bfa148559847d7d3"
image="chiron-745d2e/datalab-verifier:datalab-grader-published-$arch-t3"
mkdir -p "$slot/patch" "$out"
tar -xJf "$packet" -C "$slot/patch" --no-same-owner
export DOCKER_CONFIG="$slot/docker-config"
mkdir -m 0700 "$DOCKER_CONFIG"
docker pull --platform "linux/$arch" "$base" > "$out/pull.log" 2>&1
docker image inspect "$base" > "$out/base-image.json"
actual=$(docker image inspect --format '{{.Id}}' "$base")
printf '{"arch":"%s","actual":"%s","expected":"%s","equal":%s}\n' "$arch" "$actual" "$expected" "$([ "$actual" = "$expected" ] && printf true || printf false)" > "$out/base-equality.json"
test "$actual" = "$expected"
test "$(docker image inspect --format '{{.Architecture}}' "$base")" = "$arch"
docker image inspect "$image" > "$out/verifier-image.json"
test "$(docker image inspect --format '{{.Config.User}}' "$image")" = 24501:24501
name="datalab-$step"
docker create --name "$name" --network none --cpus 4 --memory 8g "$image" sleep infinity > "$out/container.txt"
docker start "$name" > "$out/container-started.txt"
docker exec -u 0:0 "$name" /bin/bash -euc 'rm -f /tests/grader/*.py; mkdir -p /tests/.grader'
docker cp "$slot/patch/test.sh" "$name:/tests/test.sh"
docker cp "$slot/patch/.grader/." "$name:/tests/.grader/"
docker exec -u 0:0 "$name" /bin/bash -euc 'chown -R root:24501 /tests/.grader; find /tests/.grader -type d -exec chmod 0750 {} +; find /tests/.grader -type f -exec chmod 0640 {} +; chown root:24501 /tests/test.sh; chmod 0750 /tests/test.sh'
grade_code=0
docker exec -u 24501:24501 "$name" /bin/bash /tests/test.sh > "$out/grader.log" 2>&1 || grade_code=$?
docker inspect "$name" > "$out/container.json"
docker cp "$name:/logs/verifier/." "$out/logs"
python3 -B - "$out" <<'PY'
import json, pathlib, sys
out = pathlib.Path(sys.argv[1])
reward = json.loads((out / 'logs/reward.json').read_text())
assert reward['reward'] == 0 and reward['compiled'] == 0
assert not (out / 'logs/judge-request.json').exists()
(out / 'empty-smoke.json').write_text(json.dumps({'reward': reward, 'veto': True, 'judge_request': False}))
PY
docker rm -f "$name" > "$out/container-removed.txt"
test "$grade_code" = 0
printf '{"status":"PASS","empty_reward":0,"judge_called":false,"memory_gb":8}\n' > "$out/status.json"
