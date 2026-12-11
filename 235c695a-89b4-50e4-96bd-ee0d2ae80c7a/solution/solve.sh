#!/bin/bash
# FORGE-CANARY-BEGIN
# FORGE-CANARY-SLOT-1: 0000000000000000000000000000000000000000000000000000000000000000
# FORGE-CANARY-SLOT-2: 0000000000000000000000000000000000000000000000000000000000000000
# FORGE-CANARY-END
# Applies the reference migration to the repository the task works in.
set -euo pipefail
patch=/solution/reference.patch
expected=539c7b6618b1a46ecf5c554e7f5f151a26d5290eeceeafc6f854eff7582220fa
actual="$(LC_ALL=C sed -n '/^diff --git /,$p' "$patch" | sha256sum | cut -d' ' -f1)"
if [ "$actual" != "$expected" ]; then
  echo "reference patch body does not match its recorded digest" >&2
  exit 1
fi
cd /app
git apply --binary --whitespace=nowarn "$patch"
