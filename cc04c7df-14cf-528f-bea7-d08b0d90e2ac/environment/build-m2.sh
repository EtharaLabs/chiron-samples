#!/bin/bash
# build-m2.sh <downloaded-m2> <ctx> <out>
# Lay out the two offline Maven local repositories from the verified downloads:
#   <out>/target    exactly the artifacts target.sha256 names (the migrated application's set)
#   <out>/original  exactly the artifacts original.sha256 names (State A's own closure)
# verify each against its manifest, write the offline metadata gen-metadata.py derives, give the
# tree to uid/gid 1000 and clamp every timestamp to SOURCE_DATE_EPOCH.
set -euo pipefail
src="$1"; ctx="$2"; out="$3"; sde="${SOURCE_DATE_EPOCH:?}"
umask 022
for set in target original; do
  install -d -m 0755 "$out/$set"
  awk '{print $2}' "$ctx/$set.sha256" | tar -C "$src" -cf - --no-recursion -T - | tar -C "$out/$set" -xf - --no-same-owner
  (cd "$out/$set" && sha256sum --quiet -c "$ctx/$set.sha256")
  python3 -B "$ctx/gen-metadata.py" "$out/$set"
done
chown -R 1000:1000 "$out"
find "$out" -newermt "@$sde" -exec touch -h -d "@$sde" {} +
