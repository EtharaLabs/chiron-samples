"""Merging committed part files back into one design or answer set."""
import json
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from parts import SECTIONS, load

GROUPS, MEMBERS, FAMILIES = SECTIONS


def commit(directory: Path, *rows: dict) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    for index, row in enumerate(rows, 1):
        (directory / f"part-{index:03d}.json").write_text(json.dumps(row))


def test_step_slices_and_text_chunks_rebuild_one_case(tmp_path):
    # Given
    commit(
        tmp_path,
        {GROUPS: {"G": ["case#0"]}, "cases": [{"id": "case", "case": {"id": "case", "kind": "http", "steps": []}}]},
        {"cases": [{"id": "case", "from": 0, "steps": [{"files": {"file": [{"b64": "AA"}]}}]}],
         "text": [{"id": "case", "step": 0, "field": ["files", "file", 0, "b64"], "value": "BB"}]},
        {"cases": [{"id": "case", "from": 1, "steps": [{"path": "/info"}]}],
         MEMBERS: {"case": ["0", "1"]}},
    )
    # When
    merged = load(tmp_path)
    # Then
    assert merged == {GROUPS: {"G": ["case#0"]}, MEMBERS: {"case": ["0", "1"]},
                      "cases": [{"id": "case", "kind": "http", "steps": [
                          {"files": {"file": [{"b64": "AABB"}]}}, {"path": "/info"}]}]}


def test_a_step_slice_out_of_order_refuses(tmp_path):
    # Given
    commit(
        tmp_path,
        {"cases": [{"id": "case", "case": {"id": "case", "steps": []}},
                   {"id": "case", "from": 3, "steps": [{"path": "/info"}]}]},
    )
    # When / Then
    with pytest.raises(PermissionError):
        load(tmp_path)


def test_an_empty_set_refuses(tmp_path):
    # When / Then
    with pytest.raises(PermissionError):
        load(tmp_path)
