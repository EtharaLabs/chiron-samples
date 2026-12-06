#!/bin/bash
# Fresh native smoke, admitted only after anonymous published-config equality.
set -euo pipefail
arch=$1
out=$2
packet=$3
expected=$4
step=$5
slot="$HOME/745d2e/datalab/$step"
image="chiron-745d2e/datalab-verifier:$step"
base="public.ecr.aws/d4u1d3p6/chiron@sha256:3f43f21c74a958cb2cc09f8c56aa5a5a9892540b7efb17d0bfa148559847d7d3"
mkdir -p "$slot/context" "$out"
tar -xJf "$packet" -C "$slot/context" --no-same-owner
export DOCKER_CONFIG="$slot/docker-config"
mkdir -m 0700 "$DOCKER_CONFIG"
docker pull --platform "linux/$arch" "$base" > "$out/pull.log" 2>&1
docker image inspect "$base" > "$out/base-image.json"
actual=$(docker image inspect --format '{{.Id}}' "$base")
equal=false
test "$actual" != "$expected" || equal=true
printf '{"tag":"%s","arch":"%s","actual":"%s","expected":"%s","equal":%s}\n' "$base" "$arch" "$actual" "$expected" "$equal" | tee "$out/base-equality.json"
test "$equal" = true
test "$(docker image inspect --format '{{.Architecture}}' "$base")" = "$arch"
python3 -B "$slot/context/.grader/smoke_packet.py" restore "$slot/context"
export SOURCE_DATE_EPOCH=1780872864
builder="$step"
docker buildx create --name "$builder" --driver docker-container --driver-opt memory=10g,memory-swap=10g > "$out/builder.txt"
trap 'docker buildx rm "$builder" >/dev/null 2>&1' EXIT
docker buildx build --builder "$builder" --platform "linux/$arch" --build-arg SOURCE_DATE_EPOCH \
  --provenance=false --sbom=false --load -t "$image" \
  -f "$slot/context/Dockerfile" "$slot/context" > "$out/build.log" 2>&1
docker buildx rm "$builder" > "$out/builder-removed.txt"
trap - EXIT
docker image inspect "$image" > "$out/verifier-image.json"
test "$(docker image inspect --format '{{.Config.User}}' "$image")" = 24501:24501
docker run --rm --network none --memory 8g "$image" /bin/bash -c '
  for package in gcc libc6-dev libcap-dev libseccomp-dev; do
    if dpkg-query -W -f="\${db:Status-Status}" "$package" 2>/dev/null | grep -qx installed; then exit 1; fi
  done
  test ! -e /usr/bin/gcc && test ! -d /usr/include/x86_64-linux-gnu/bits && test ! -d /usr/include/aarch64-linux-gnu/bits
  echo "{\"tools_packages_absent\":true}"
' > "$out/final-package-scan.json"
docker run --rm --network none --cpus 4 --memory 8g "$image" /opt/rewardkit/bin/python -I -B -c '
import json, os, sys
sys.path.insert(0, "/tests/.grader")
from isolation import prepare, run
prepare()
assert os.getresuid() == (24501,24501,24501)
identity=run(["/usr/bin/id", "-u"])
assert identity.returncode == 0 and identity.stdout.strip() == b"24502"
orphan=run(["/bin/bash", "-c", "sleep 600 & exit 0"])
assert orphan.returncode == 0 and orphan.reaped >= 2
attack=run(["/bin/bash", "-c", "if cat /tests/.grader/stage_one.py; then exit 90; fi; if echo attack > /logs/verifier/reward.json; then exit 91; fi"])
assert attack.returncode == 0 and not os.path.exists("/logs/verifier/reward.json")
print(json.dumps({"verifier_uid": os.getresuid(), "submission_uid":24502,"reaped":orphan.reaped,"private_denied":True},sort_keys=True))
' > "$out/broker.json" 2> "$out/broker.log"
name="datalab-$step"
docker create --name "$name" --network none --cpus 4 --memory 8g "$image" /bin/bash /tests/test.sh > "$out/container.txt"
grade_code=0
docker start -ai "$name" > "$out/grader.log" 2>&1 || grade_code=$?
docker inspect "$name" > "$out/container.json"
docker cp "$name:/logs/verifier/." "$out/logs"
python3 -B - "$out" <<'PY'
import json, pathlib, sys
out = pathlib.Path(sys.argv[1])
reward = json.loads((out / 'logs/reward.json').read_text())
assert reward['reward'] == 0
(out / 'empty-smoke.json').write_text(json.dumps({'reward': reward, 'veto': True}))
PY
docker rm "$name"
docker image rm "$image"
test "$grade_code" = 0
printf '{"status":"PASS","empty_reward":0,"broker_isolation":true,"nonroot_final_stage":true}\n' > "$out/status.json"
