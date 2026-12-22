#!/usr/bin/env bash
# resolve-prev-tag.sh — find the previous cli/v* tag relative to the current one.
#
# Usage:
#   GITHUB_REF_NAME=cli/v1.2.0 ./resolve-prev-tag.sh
#
# Prints the previous tag name to stdout, or "FIRST" when no prior tag exists.

set -euo pipefail

CURRENT_TAG="${GITHUB_REF_NAME}"

TAGS=$(git tag --merged HEAD --list 'cli/v[0-9]*' --sort=version:refname)
PREV=FIRST
while IFS= read -r tag; do
    if [[ -n "$tag" && "$tag" != "$CURRENT_TAG" ]]; then
        PREV=$tag
    fi
done <<< "$TAGS"

echo "${PREV}"
