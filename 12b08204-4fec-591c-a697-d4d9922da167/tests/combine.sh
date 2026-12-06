#!/bin/sh
# Stage 3 of the two-stage judge: runs offline in the pinned runtime image (the same image the
# verifier is built from, ADR 0248) with /tests, the judge request and the judge scores mounted
# read-only, under that image's own CPython 3.12, and writes /logs/verifier/reward.json.
set -eu
umask 077
export PYTHONDONTWRITEBYTECODE=1
exec /opt/python/bin/python3 -B /tests/combine.py
