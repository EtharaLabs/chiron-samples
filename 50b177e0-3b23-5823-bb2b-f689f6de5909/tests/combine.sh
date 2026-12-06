#!/bin/sh
# GENERATED SECTION. DO NOT HAND-EDIT.
# Derived from solution/grounding.yaml by solution/recompute.py.
#
# S0014: the stage-3 entry of the two-stage judge format. It runs on the declared
# runtime (public.ecr.aws/d4u1d3p6/chiron@...), not in the grader image, with no
# network and a read-only root. Its only output is /logs/verifier/reward.json.
set -eu
exec python3 /tests/combine.py "$@"
