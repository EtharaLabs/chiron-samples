"""The c-series Stage III families: bound to both platforms' State A answers and able to fail."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from comparison import compare  # noqa: E402
from parts import load  # noqa: E402

DATA = Path(__file__).resolve().parents[2] / "grader/data"
DESIGN = load(DATA / "stage3-inputs")
CONVERSIONS = {identity: case for identity, case in DESIGN["families"].items() if identity.startswith("S3-c")}
SPECIFICATIONS = {case["id"]: case for case in DESIGN["cases"]}


def _replay(expected: dict) -> dict:
    """An observation that answers every kept step exactly as State A recorded it."""
    return {case: [[int(index), answer] for index, answer in steps.items()] for case, steps in expected.items()}


@pytest.mark.parametrize("architecture", ["amd64", "arm64"])
def test_conversion_families_bind_to_each_platform_answers(architecture):
    # Given the committed design and one platform's frozen State A answers
    frozen = load(DATA / "expect" / architecture / "stage3")
    # When the conversion families are looked up in both
    cases = set(CONVERSIONS.values())
    # Then every family has a case, kept steps and an answer for each kept step
    assert len(CONVERSIONS) == 13
    assert cases <= set(SPECIFICATIONS)
    assert all(sorted(frozen["expected"][case]) == DESIGN["members"][case] for case in cases)


def test_conversion_families_are_scored_items_at_the_family_weight():
    # Given the compiled layout and weights
    layout = json.loads((DATA / "items.json").read_text())
    weights = json.loads((DATA / "weights.json").read_text())
    # When the conversion families are looked up
    # Then each is a Stage III item weighted like every other family
    assert set(CONVERSIONS) <= set(layout["stage_iii"])
    assert {weights[identity] for identity in CONVERSIONS} == {3}


@pytest.mark.parametrize("architecture", ["amd64", "arm64"])
def test_state_a_answers_replayed_pass_every_conversion_family(architecture):
    # Given State A's own answers as the observation
    frozen = load(DATA / "expect" / architecture / "stage3")
    expected = {case: frozen["expected"][case] for case in CONVERSIONS.values()}
    # When they are compared with the recording
    diffs = compare(expected, _replay(expected), SPECIFICATIONS)
    # Then no family differs
    assert diffs == {}


def test_rejected_number_for_string_field_fails_its_family():
    # Given State A stores a number sent for a string field as its text, and a build answers 400 instead
    case = CONVERSIONS["S3-c1-save-item-number-to-string"]
    expected = {case: load(DATA / "expect/amd64/stage3")["expected"][case]}
    observed = _replay(expected)
    observed[case][1] = [1, {"status": 400, "json": {"status": "error"}}]
    # When the observation is compared
    diffs = compare(expected, observed, SPECIFICATIONS)
    # Then exactly that step fails the family
    assert diffs == {case: ["1"]}


def test_accepted_decimal_string_for_int_setting_fails_its_family():
    # Given State A refuses to load a decimal string for an int setting, and a build loads it
    case = CONVERSIONS["S3-c4-env-int-decimal-string-rejected"]
    expected = {case: load(DATA / "expect/amd64/stage3")["expected"][case]}
    # When a loaded value is compared with the recorded load error
    diffs = compare(expected, {case: [[0, [{"SESSION_LIFETIME": 60}]]]}, SPECIFICATIONS)
    # Then the family fails
    assert diffs == {case: ["0"]}
