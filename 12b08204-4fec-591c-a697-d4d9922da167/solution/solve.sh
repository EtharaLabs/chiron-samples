#!/usr/bin/env bash
# Reference solution: the upstream migration (scylladb/argus pull request #1059, landed at
# 7e0b152a), with the repairs disclosed in TRUTH.md, applied to /app as one patch.
set -euo pipefail
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd /app
git apply --whitespace=nowarn --binary "$here/reference.patch"
