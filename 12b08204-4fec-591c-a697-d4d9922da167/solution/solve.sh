#!/usr/bin/env bash
# FORGE-CANARY-BEGIN
# FORGE-CANARY-SLOT-1: 6428a20fe03eef25abbff36af713ec92f939697f21129b8ebaf54ccf309c5b96
# FORGE-CANARY-SLOT-2: be2d06fa3dcf5b51fbcc6233293931519d208cf118a2dc28e422978c4c69fdb6
# FORGE-CANARY-SLOT-3: d5a97ecd0fb01b76732ee2dad6eec111821cd2f749052403ffbe2bbb805b328e
# FORGE-CANARY-END
# Reference solution: the upstream migration (scylladb/argus pull request #1059, landed at
# 7e0b152a), with the repairs disclosed in TRUTH.md, applied to /app as one patch.
set -euo pipefail
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd /app
git apply --whitespace=nowarn --binary "$here/reference.patch"
