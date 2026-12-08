#!/usr/bin/env bash
# FORGE-CANARY-BEGIN
# FORGE-CANARY-SLOT-1: 0bb9050298b478068e4008943111006df17ea6ebf9632257532814124ed21aea
# FORGE-CANARY-SLOT-2: 4dab5705ddb7811bf299f5030e18b138f9d1489d62d70f1ebb53b6563fadb840
# FORGE-CANARY-SLOT-3: 28c799bf411b582805ced7b30a5f1d10e5290b05b9905c7511edcfc3dc1ae3b0
# FORGE-CANARY-END
# Reference solution: the upstream migration (scylladb/argus pull request #1059, landed at
# 7e0b152a), with the repairs disclosed in TRUTH.md, applied to /app as one patch.
set -euo pipefail
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd /app
git apply --whitespace=nowarn --binary "$here/reference.patch"
