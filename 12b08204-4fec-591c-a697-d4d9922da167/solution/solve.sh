#!/usr/bin/env bash
# FORGE-CANARY-BEGIN
# FORGE-CANARY-SLOT-1: d61ab5841d07707c4c5fa849fac2295086da98e2daa0c65bc798c885f582f5cc
# FORGE-CANARY-SLOT-2: e1b15967c5dce16606ee2ea136c2e9ac259677956e5170597b106d415d589a5d
# FORGE-CANARY-SLOT-3: 32cb945d71ea63ae7ab6f5b6cd2dadf64ac7eff0576fd75d78a3e76ca1fbe6e7
# FORGE-CANARY-END
# Reference solution: the upstream migration (scylladb/argus pull request #1059, landed at
# 7e0b152a), with the repairs disclosed in TRUTH.md, applied to /app as one patch.
set -euo pipefail
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd /app
git apply --whitespace=nowarn --binary "$here/reference.patch"
