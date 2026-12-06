#!/usr/bin/env python3
"""The recorder in front of the rebuild-idempotence builds, writing the rebuild ledger."""

from __future__ import annotations

import sys

import recorder

if __name__ == "__main__":
    sys.exit(recorder.main(sys.argv, "rebuild"))
