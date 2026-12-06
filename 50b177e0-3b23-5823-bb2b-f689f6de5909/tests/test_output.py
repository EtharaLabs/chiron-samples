# Derived from solution/grounding.yaml by solution/recompute.py.
"""One Reward Kit criterion per compiled rubric item, all served by one graded run.

GENERATED SECTION. DO NOT HAND-EDIT.

Nothing happens when this file is imported beyond registering the criteria. The pipeline
itself ran before Reward Kit started, in tests/verifier/stage_note.py, which tests/test.sh
runs once as uid 1000. This file reads the verdicts that run published and runs nothing
itself. Reward Kit reads it in the veto block of tests/test.sh, where any Stage I or
Stage II item at 0 zeroes the run before a judge is called, and again in its gate block,
where these items are the compiled mean.

The trusted entry captures the stager's actual stdout into a root-only record under /run.
The writable copy under /logs/verifier/stager/ is only an audit trail and is never graded.

One window stays open, and `_foreign` closes it. The judge reads the packet of submitted
Rust as files, which root lifted out of the stager's directory after the stager exited.
On its first call this checker repeats the live process check against the pre-build
snapshot in the same trusted frame. A foreign process fires the veto before judging.

A missing or malformed observation credits nothing. An item absent from a usable
observation stays false. The criterion carries only the item identifier.
"""

from __future__ import annotations

import json
import os
import stat
import sys
import threading
from pathlib import Path
from typing import Never

import rewardkit as rk
from rewardkit import criterion

VERDICT_FRAME = Path("/run/chiron-verifier/observed.json")
FRAME_LIMIT = 32 * os.sysconf("SC_PAGESIZE") - len("VERIFIER_GRADED_VERDICTS=") - 1
STAGER_ROOT = "/opt/verifier"

ITEMS: tuple[tuple[str, int], ...] = (
    ("T-02", 5),
    ("T-03", 5),
    ("T-04", 5),
    ("T-05", 5),
    ("T-06", 5),
    ("T-07", 5),
    ("T-08", 5),
    ("T-09", 5),
    ("T-10", 5),
    ("T-11", 5),
    ("T-12", 5),
    ("T-13", 5),
    ("T-14", 5),
    ("T-15", 5),
    ("T-16", 5),
    ("T-17", 5),
    ("C-01", 3),
    ("C-02", 3),
    ("C-03", 3),
    ("C-04", 3),
    ("C-05", 3),
    ("C-06", 3),
    ("C-07", 3),
    ("C-08", 3),
    ("C-09", 3),
    ("C-10", 3),
    ("C-11", 3),
    ("C-12", 3),
    ("C-13", 3),
    ("C-14", 3),
    ("C-15", 3),
    ("C-16", 3),
    ("C-17", 3),
    ("C-18", 3),
    ("C-19", 3),
    ("C-20", 3),
    ("C-21", 3),
    ("C-22", 3),
    ("C-23", 3),
    ("C-24", 3),
    ("C-25", 3),
    ("C-26", 3),
    ("C-27", 3),
    ("C-28", 3),
    ("C-29", 3),
    ("C-30", 3),
    ("C-31", 3),
    ("C-32", 3),
    ("C-33", 3),
    ("C-34", 3),
    ("C-35", 3),
    ("C-36", 3),
    ("C-37", 3),
    ("C-38", 3),
    ("C-39", 3),
    ("C-40", 3),
    ("C-41", 3),
    ("C-42", 3),
    ("C-43", 3),
    ("C-44", 3),
    ("C-45", 3),
    ("C-46", 3),
    ("C-47", 3),
    ("C-48", 3),
    ("C-49", 3),
    ("C-50", 3),
    ("C-51", 3),
    ("C-52", 3),
    ("C-53", 3),
    ("C-54", 3),
    ("C-55", 3),
    ("C-56", 3),
    ("C-57", 3),
    ("C-58", 3),
    ("C-59", 3),
    ("C-61", 3),
    ("T-23", 5),
    ("T-24", 5),
    ("P-01", 5),
    ("P-02", 5),
    ("P-03", 5),
    ("P-04", 5),
    ("P-05", 5),
    ("P-06", 5),
    ("P-07", 5),
    ("P-08", 5),
    ("P-09", 5),
    ("P-10", 5),
    ("P-12", 5),
)

_lock = threading.Lock()
_verdicts: dict[str, bool] | None = None


def _foreign(started: frozenset[tuple[int, str]]) -> bool:
    """Whether a process this one did not descend from is alive, fail-closed on any error.

    The check is /opt/verifier/stage_note.py's own, imported rather than restated, so the
    tree this file demands be quiet is the same tree the stager swept. A failure to run it
    at all is reported as hostile: the image ships the stager, so the check failing means
    the verifier is not the one this task built, and nothing may be credited on that
    footing.
    """
    try:
        if STAGER_ROOT not in sys.path:
            sys.path.insert(0, STAGER_ROOT)
        import stage_note

        return bool(stage_note.foreign(stage_note.ancestry(os.getpid()), started))
    except BaseException:  # noqa: BLE001 - a check that cannot run credits nothing
        return True


type _Json = None | bool | int | float | str | list[_Json] | _JsonFields
type _JsonFields = dict[str, _Json]


class _InvalidVerdictFrame(ValueError):
    """A frame that JSON would otherwise accept with ambiguous or non-JSON values."""


def _unique_fields(pairs: list[tuple[str, _Json]]) -> _JsonFields:
    fields: _JsonFields = {}
    for key, value in pairs:
        if key in fields:
            raise _InvalidVerdictFrame
        fields[key] = value
    return fields


def _reject_constant(_token: str) -> Never:
    raise _InvalidVerdictFrame


def _observation() -> _JsonFields | None:
    flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC | os.O_NONBLOCK
    try:
        with os.fdopen(os.open(VERDICT_FRAME, flags), "rb") as source:
            meta = os.fstat(source.fileno())
            if (not stat.S_ISREG(meta.st_mode) or meta.st_uid != 0 or meta.st_nlink != 1
                    or stat.S_IMODE(meta.st_mode) != 0o600):
                return None
            frame = source.read(FRAME_LIMIT + 1)
        if len(frame) > FRAME_LIMIT:
            return None
        document: _Json = json.loads(
            frame.decode("utf-8"), object_pairs_hook=_unique_fields, parse_constant=_reject_constant
        )
    except (OSError, ValueError, RecursionError):
        return None
    return document if isinstance(document, dict) else None


def _started(document: _JsonFields) -> frozenset[tuple[int, str]] | None:
    sweep = document.get("sweep")
    rows = sweep.get("proc_snapshot") if isinstance(sweep, dict) else None
    if not isinstance(rows, list):
        return None
    observed: set[tuple[int, str]] = set()
    for row in rows:
        if not isinstance(row, list) or len(row) != 2:
            return None
        pid, start = row
        if (not isinstance(pid, int) or isinstance(pid, bool) or pid <= 0
                or not isinstance(start, str) or not start.isascii() or not start.isdecimal()):
            return None
        observed.add((pid, start))
    return frozenset(observed)


def _passing_ids(items: _JsonFields) -> frozenset[str]:
    known = frozenset(item for item, _ in ITEMS)
    seen: set[str] = set()
    passing: set[str] = set()
    for label, verdict in items.items():
        item, separator, ordinal = label.removeprefix("yyjson::verifier::").partition(" #")
        if item not in known or (separator and not (ordinal.isascii() and ordinal.isdecimal())):
            continue
        if item in seen:
            passing.discard(item)
        elif verdict is True:
            passing.add(item)
        seen.add(item)
    return frozenset(passing)


def _live_passes() -> frozenset[str]:
    document = _observation()
    if document is None:
        return frozenset()
    items = document.get("items")
    started = _started(document)
    if not isinstance(items, dict) or started is None or _foreign(started):
        return frozenset()
    return _passing_ids(items)


def _results() -> dict[str, bool]:
    """The published verdicts of the one graded run, fail-closed in every outcome."""
    global _verdicts
    with _lock:
        if _verdicts is None:
            passing = _live_passes()
            _verdicts = {item: item in passing for item, _ in ITEMS}
        return _verdicts


@criterion(description="{item}")
def graded_item(workspace: Path, item: str) -> bool:
    return _results()[item]


for _item, _weight in ITEMS:
    rk.graded_item(_item, weight=_weight, name=_item)
