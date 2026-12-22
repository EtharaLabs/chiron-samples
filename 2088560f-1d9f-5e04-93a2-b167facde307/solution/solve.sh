#!/bin/bash
# Apply the reference FastAPI port to the original tree.
set -euo pipefail
patch="$(cd "$(dirname "$0")" && pwd)/port.patch"
cd /app
git apply --whitespace=nowarn "$patch" \
    || git apply --3way --whitespace=nowarn "$patch"
