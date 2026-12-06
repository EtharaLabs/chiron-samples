#!/bin/sh
# Stage 3: combine the compiled and judged scores into the one reward file (standard library only).
exec python3 /tests/.verifier/combine.py "$@"
