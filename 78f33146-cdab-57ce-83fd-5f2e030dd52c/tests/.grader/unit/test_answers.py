"""Architecture routing and exact-array regressions using private temporary fixtures."""
import json
from pathlib import Path
import sys
from typing import Final

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import answers
import grading
from normalization import JSON, plot_graph
from parts import load as load_parts

IDENTIFIERS: Final = json.loads(
    (Path(__file__).resolve().parents[2] / "grader/data/request-identifiers.json").read_text())


def write_set(directory: Path, payload: dict) -> None:
    """Commit one answer or design set as the single part file that carries all of it."""
    part = {key: value for key, value in payload.items() if key != "cases"}
    part["cases"] = [{"id": case["id"], "case": case} for case in payload.get("cases", [])]
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "part-001.json").write_text(json.dumps(part))


@pytest.mark.parametrize("machine,architecture", [("x86_64", "amd64"), ("aarch64", "arm64")])
def test_platform_answers_ignore_submission_environment(tmp_path, monkeypatch, machine, architecture):
    # Given
    for arch in ("amd64", "arm64"):
        write_set(tmp_path / "expect" / arch / "stage2", {"members": {"architecture": [arch]}})
    monkeypatch.setenv("TARGETARCH", "arm64" if architecture == "amd64" else "amd64")
    monkeypatch.setattr(answers.platform, "machine", lambda: machine)
    # When
    selected = answers.frozen_path(tmp_path, "stage2")
    # Then
    assert load_parts(selected)[grading.Design.MEMBERS] == {"architecture": [architecture]}


def test_missing_native_answers_refuse_fallback(tmp_path, monkeypatch):
    # Given
    write_set(tmp_path / "expect" / "amd64" / "stage2", {})
    monkeypatch.setattr(answers.platform, "machine", lambda: "aarch64")
    # When / Then
    with pytest.raises(answers.AnswerLayoutError):
        answers.frozen_path(tmp_path, "stage2")


def test_shared_answers_select_without_platform_input(tmp_path):
    # Given
    path = tmp_path / "stage2"
    write_set(path, {"members": {"shared": ["0"]}})
    # When
    selected = answers.frozen_path(tmp_path, "stage2")
    # Then
    assert selected == path


def test_ambiguous_answers_refuse(tmp_path):
    # Given
    write_set(tmp_path / "stage2", {})
    (tmp_path / "expect").mkdir()
    # When / Then
    with pytest.raises(answers.AnswerLayoutError):
        answers.frozen_path(tmp_path, "stage2")


@pytest.mark.parametrize("machine,wanted", [("x86_64", 0.125), ("aarch64", 0.12500000000000003)])
def test_behavioral_results_compare_native_arrays_exactly(tmp_path, monkeypatch, machine, wanted):
    # Given
    monkeypatch.setattr(grading, "DATA", tmp_path)
    monkeypatch.setattr(answers.platform, "machine", lambda: machine)
    for stage, section in (("stage2", "groups"), ("stage3", "families")):
        design = {"cases": [{"id": "case"}], section: {"criterion": ["case#0"] if section == "groups" else "case"}, "members": {"case": ["0"]}}
        write_set(tmp_path / f"{stage}-inputs", design)
        for arch, value in (("amd64", 0.125), ("arm64", 0.12500000000000003)):
            write_set(tmp_path / "expect" / arch / stage,
                      {**design, "expected": {"case": {"0": [value, 7.0]}}})
    observed = json.dumps({"cases": {"case": [[0, [wanted, 7.0]]]}}).encode()
    # When
    result = grading.behavioral_results(observed)
    # Then
    assert result["groups"][IDENTIFIERS["criterion_field"]]["status"] == "pass"
    assert result[IDENTIFIERS["families_field"]][IDENTIFIERS["criterion_field"]]["status"] == "pass"


def test_changed_last_array_bit_fails_group(tmp_path, monkeypatch):
    # Given
    monkeypatch.setattr(grading, "DATA", tmp_path)
    for stage, section in (("stage2", "groups"), ("stage3", "families")):
        design = {"cases": [{"id": "case"}], section: {"criterion": ["case#0"] if section == "groups" else "case"}, "members": {"case": ["0"]}}
        write_set(tmp_path / f"{stage}-inputs", design)
        write_set(tmp_path / stage, {**design, "expected": {"case": {"0": [0.125, 7.0]}}})
    observed = json.dumps({"cases": {"case": [[0, [0.12500000000000003, 7.0]]]}}).encode()
    # When
    result = grading.behavioral_results(observed)
    # Then
    assert result["groups"][IDENTIFIERS["criterion_field"]]["status"] == "fail"
    assert result[IDENTIFIERS["families_field"]][IDENTIFIERS["criterion_field"]]["status"] == "fail"


def test_graph_table_uses_edges_without_changing_arrays():
    # Given
    payload: dict[str, JSON] = {"doc": {"roots": {"root_ids": ["root"], "references": [
        {"id": "child", "attributes": {"array": [0.12500000000000003, 2.0]}},
        {"id": "root", "attributes": {"children": [{"id": "child"}]}},
    ]}}}
    # When
    result = plot_graph(payload)
    # Then
    assert result == {"doc": {"roots": {"root_ids": ["<bk1>"], "references": [
        {"id": "<bk1>", "attributes": {"children": [{"id": "<bk2>"}]}},
        {"id": "<bk2>", "attributes": {"array": [0.12500000000000003, 2.0]}},
    ]}}}
