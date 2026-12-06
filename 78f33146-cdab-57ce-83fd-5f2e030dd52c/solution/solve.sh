#!/bin/bash
set -euo pipefail
private=$(cd "$(dirname "$0")" && pwd)
PYTHONDONTWRITEBYTECODE=1 python3 -B "$private/apply_reference.py" /app/pydatalab
