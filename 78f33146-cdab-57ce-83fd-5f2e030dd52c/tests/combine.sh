#!/bin/sh
set -eu
umask 077
export PYTHONDONTWRITEBYTECODE=1
exec /opt/python/bin/python3.11 -B /tests/combine.py
