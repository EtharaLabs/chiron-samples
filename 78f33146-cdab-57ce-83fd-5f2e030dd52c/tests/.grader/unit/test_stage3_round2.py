"""The d-series Stage III families: bound to both platforms' State A answers and able to fail."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from comparison import compare  # noqa: E402
from parts import load  # noqa: E402
from projections import excluded_read, projection_for  # noqa: E402

DATA = Path(__file__).resolve().parents[2] / "grader/data"
DESIGN = load(DATA / "stage3-inputs")
ROUND2 = {identity: case for identity, case in DESIGN["families"].items() if identity.startswith("S3-d")}
SPECIFICATIONS = {case["id"]: case for case in DESIGN["cases"]}


def _replay(expected: dict) -> dict:
    """An observation that answers every kept step exactly as State A recorded it."""
    return {case: [[int(index), answer] for index, answer in steps.items()] for case, steps in expected.items()}


def _frozen(architecture: str, family: str) -> dict:
    case = ROUND2[family]
    return {case: load(DATA / "expect" / architecture / "stage3")["expected"][case]}


@pytest.mark.parametrize("architecture", ["amd64", "arm64"])
def test_round2_families_bind_to_each_platform_answers(architecture):
    # Given the committed design and one platform's frozen State A answers
    frozen = load(DATA / "expect" / architecture / "stage3")
    # When the d-series families are looked up in both
    cases = set(ROUND2.values())
    # Then every family has a case, kept steps and an answer for each kept step
    assert len(ROUND2) == 3
    assert cases <= set(SPECIFICATIONS)
    assert all(sorted(frozen["expected"][case]) == DESIGN["members"][case] for case in cases)


def test_round2_families_are_scored_items_at_the_family_weight():
    # Given the compiled layout and weights
    layout = json.loads((DATA / "items.json").read_text())
    weights = json.loads((DATA / "weights.json").read_text())
    # When the d-series families are looked up
    # Then each is a Stage III item weighted like every other family
    assert set(ROUND2) <= set(layout["stage_iii"])
    assert all(weights[identity] == 3 for identity in ROUND2)


@pytest.mark.parametrize("architecture", ["amd64", "arm64"])
def test_state_a_answers_replayed_pass_every_round2_family(architecture):
    # Given State A's own answers as the observation
    frozen = load(DATA / "expect" / architecture / "stage3")
    expected = {case: frozen["expected"][case] for case in ROUND2.values()}
    # When they are compared with the recording
    diffs = compare(expected, _replay(expected), SPECIFICATIONS)
    # Then no family differs
    assert diffs == {}


def test_model_case_is_compared_whole_without_projection():
    # Given the model-construction family, which has no HTTP steps
    case = SPECIFICATIONS[ROUND2["S3-d3-permission-keys-implicit-none-expiry"]]
    # When the projection and exclusion rules are asked about its one observation
    # Then it is neither projected nor excluded
    assert (projection_for(case, "0"), excluded_read(case, "0")) == (None, None)


def test_null_for_a_non_finite_float_fails_its_family():
    # Given State A serves an infinite characteristic mass as Infinity, and a build serves null
    family = "S3-d1-item-read-non-finite-floats"
    expected = _frozen("amd64", family)
    case = ROUND2[family]
    observed = _replay(expected)
    answer = json.loads(json.dumps(expected[case]["1"]))
    answer["json"]["/item_data/characteristic_mass"] = None
    observed[case][1] = [1, answer]
    # When the observation is compared
    diffs = compare(expected, observed, SPECIFICATIONS)
    # Then exactly that step fails the family
    assert diffs == {case: ["1"]}


def test_accepted_nameless_identity_fails_its_family():
    # Given State A refuses to load a user whose stored identity has no name, and a build serves it
    family = "S3-d2-stored-identity-without-name-rejected"
    expected = _frozen("amd64", family)
    case = ROUND2[family]
    observed = _replay(expected)
    position = next(i for i, (index, _) in enumerate(observed[case]) if index == 3)
    observed[case][position] = [3, {"status": 200}]
    # When the observation is compared
    diffs = compare(expected, observed, SPECIFICATIONS)
    # Then exactly that step fails the family
    assert diffs == {case: ["3"]}


def test_required_expiry_fails_its_family():
    # Given State A builds a key without an expiry (an implicit None default), and a build refuses it
    family = "S3-d3-permission-keys-implicit-none-expiry"
    expected = _frozen("amd64", family)
    case = ROUND2[family]
    rows = json.loads(json.dumps(expected[case]["0"]))
    rows[0] = {"construct": "error"}
    # When the observation is compared
    diffs = compare(expected, {case: [[0, rows]]}, SPECIFICATIONS)
    # Then the family fails
    assert diffs == {case: ["0"]}
