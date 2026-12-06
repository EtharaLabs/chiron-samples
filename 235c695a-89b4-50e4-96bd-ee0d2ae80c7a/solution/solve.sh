#!/bin/bash
# FORGE-CANARY-BEGIN
# FORGE-CANARY-SLOT-1: 074083ea3fbafd3483b8234c8bb24e14e049b68a41a5cf8fb362e2e451f43b0c
# FORGE-CANARY-SLOT-2: 2afa927b5b0aebdd79f19649ed9baa56a9b43ba2b8a8e20b6b65f1fd78fbf428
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
