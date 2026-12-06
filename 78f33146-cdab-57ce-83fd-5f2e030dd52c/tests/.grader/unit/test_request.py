"""Veto publication is independent of Phase 2 judge calibration."""
import json
from pathlib import Path
import sys
from typing import Final

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import request
from grading import Results, verdict

IDENTIFIERS: Final = json.loads(
    (Path(__file__).resolve().parents[2] / "grader/data/request-identifiers.json").read_text())


def test_veto_writes_request_without_reading_reward(tmp_path, monkeypatch):
    # Given
    monkeypatch.setattr(request, "OUTPUT", tmp_path)
    (tmp_path / "reward.json").mkdir()
    layout = json.loads((request.DATA / "items.json").read_text())
    results: Results = {
        "items": {identity: verdict(True, "ok") for identity in layout["stage_i"]},
        "groups": {identity: verdict(True, "ok") for identity in layout["stage_ii"]},
        "families": {identity: verdict(True, "ok") for identity in layout["stage_iii"]},
    }
    results["items"][IDENTIFIERS["unit_item"]] = verdict(False, "C-manifest")
    # When
    request.emit(results)
    # Then
    assert json.loads((tmp_path / "zero-codes.json").read_text()) == [IDENTIFIERS["unit_item"]]
    assert json.loads((tmp_path / "judge-request.json").read_text())["compiled"][IDENTIFIERS["unit_item"]] == 0.0


def test_judge_request_refuses_missing_controls(tmp_path, monkeypatch):
    # Given
    monkeypatch.setattr(request, "DATA", tmp_path)
    monkeypatch.setattr(request, "OUTPUT", tmp_path)
    (tmp_path / "weights.json").write_text(json.dumps({IDENTIFIERS["unit_item"]: 1}))
    results: Results = {"items": {IDENTIFIERS["unit_item"]: verdict(True, "C-manifest")},
                        "groups": {}, "families": {}}
    # When / Then
    with pytest.raises(FileNotFoundError, match="judge-controls.json"):
        request.emit(results)
