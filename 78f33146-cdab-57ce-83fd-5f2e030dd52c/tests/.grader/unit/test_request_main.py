"""Running request.py as a script grades the verifier-owned results stage_one wrote."""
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


def _passing(results: Path, output: Path, data: Path, tests: Path, state_a: Path, monkeypatch) -> None:
    monkeypatch.setattr(request, "OUTPUT", output)
    monkeypatch.setattr(request, "DATA", data)
    monkeypatch.setattr(request, "TESTS", tests)
    monkeypatch.setattr(request, "STATE_A", state_a)
    state_a.mkdir()
    (data / "weights.json").write_text(json.dumps({IDENTIFIERS["unit_item"]: 1}))
    (data / "judge-controls.json").write_text(json.dumps({"c1": ["control"]}))
    (tests / "judge").mkdir(parents=True)
    (tests / ".gate").mkdir()
    (tests / "judge/prompt.md").write_text("prompt")
    (tests / "judge/stages.json").write_text(json.dumps({"provider": "anthropic", "model": "claude-sonnet-5-5",
                                                         "temperature": 0, "seed": "s", "trials": 20, "passLabel": "yes"}))
    (tests / "judge.toml").write_text('[[criterion]]\nid = "c1"\ndescription = "d"\n')
    (tests / ".gate/judge.toml").write_text("criterion = []\n")
    passed: Results = {"items": {IDENTIFIERS["unit_item"]: verdict(True, "ok")}, "groups": {}, "families": {}}
    results.write_text(json.dumps(passed))


def test_script_writes_request_for_a_passing_result(tmp_path, monkeypatch):
    # Given
    output = tmp_path / "output"
    data = tmp_path / "data"
    output.mkdir()
    data.mkdir()
    _passing(output / "results.json", output, data, tmp_path / "tests", tmp_path / "state-a", monkeypatch)
    # When
    request.main()
    # Then
    request_path = output / "judge-request.json"
    assert request_path.exists()
    assert json.loads(request_path.read_text())["model"] == "claude-sonnet-5-5"


def test_script_records_zero_codes_and_request_for_a_failing_result(tmp_path, monkeypatch):
    # Given
    monkeypatch.setattr(request, "OUTPUT", tmp_path)
    data = tmp_path / "data"
    data.mkdir()
    _passing(tmp_path / "results.json", tmp_path, data, tmp_path / "tests", tmp_path / "state-a", monkeypatch)
    (tmp_path / "reward.json").mkdir()
    failed: Results = {"items": {IDENTIFIERS["unit_item"]: verdict(False, "C-manifest")}, "groups": {}, "families": {}}
    (tmp_path / "results.json").write_text(json.dumps(failed))
    # When
    request.main()
    # Then
    assert json.loads((tmp_path / "zero-codes.json").read_text()) == [IDENTIFIERS["unit_item"]]
    assert json.loads((tmp_path / "judge-request.json").read_text())["compiled"][IDENTIFIERS["unit_item"]] == 0.0


def test_script_refuses_when_results_are_absent(tmp_path, monkeypatch):
    # Given
    monkeypatch.setattr(request, "OUTPUT", tmp_path)
    # When / Then
    with pytest.raises(FileNotFoundError):
        request.main()
