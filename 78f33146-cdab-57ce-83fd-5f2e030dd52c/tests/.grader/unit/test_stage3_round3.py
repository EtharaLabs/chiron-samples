"""The e-series Stage III family: bound to both platforms' State A answers and able to fail."""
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
ROUND3 = {identity: case for identity, case in DESIGN["families"].items() if identity.startswith("S3-e")}
SPECIFICATIONS = {case["id"]: case for case in DESIGN["cases"]}
FAMILY = "S3-e1-update-refused-cache-age-keeps-settings"


def _frozen(architecture: str) -> dict:
    case = ROUND3[FAMILY]
    return {case: load(DATA / "expect" / architecture / "stage3")["expected"][case]}


@pytest.mark.parametrize("architecture", ["amd64", "arm64"])
def test_round3_family_binds_to_each_platform_answers(architecture):
    # Given the committed design and one platform's frozen State A answers
    frozen = load(DATA / "expect" / architecture / "stage3")
    # When the e-series families are looked up in both
    cases = set(ROUND3.values())
    # Then the family has a case, kept steps and an answer for each kept step
    assert list(ROUND3) == [FAMILY]
    assert cases <= set(SPECIFICATIONS)
    assert all(sorted(frozen["expected"][case]) == DESIGN["members"][case] for case in cases)


def test_round3_family_is_a_scored_item_at_the_family_weight():
    # Given the compiled layout and weights
    layout = json.loads((DATA / "items.json").read_text())
    weights = json.loads((DATA / "weights.json").read_text())
    # When the e-series family is looked up
    # Then it is a Stage III item weighted like every other family
    assert FAMILY in layout["stage_iii"]
    assert weights[FAMILY] == 3


@pytest.mark.parametrize("architecture", ["amd64", "arm64"])
def test_state_a_answers_replayed_pass_the_round3_family(architecture):
    # Given State A's own answers as the observation
    expected = _frozen(architecture)
    observed = {case: [[int(index), answer] for index, answer in steps.items()] for case, steps in expected.items()}
    # When they are compared with the recording
    diffs = compare(expected, observed, SPECIFICATIONS)
    # Then the family does not differ
    assert diffs == {}


def test_settings_case_is_compared_whole_without_projection():
    # Given the settings family, which has no HTTP steps
    case = SPECIFICATIONS[ROUND3[FAMILY]]
    # When the projection and exclusion rules are asked about its one observation
    # Then it is neither projected nor excluded
    assert (projection_for(case, "0"), excluded_read(case, "0")) == (None, None)


def test_update_refused_after_a_kept_refused_value_fails_the_family():
    # Given State A accepts the APP_URL update that follows a refused cache-age update,
    # and a build that kept the refused minimum refuses it
    expected = _frozen("amd64")
    case = ROUND3[FAMILY]
    rows = json.loads(json.dumps(expected[case]["0"]))
    position = next(i for i, row in enumerate(rows) if "APP_URL" in row)
    rows[position] = {"update": "error"}
    # When the observation is compared
    diffs = compare(expected, {case: [[0, rows]]}, SPECIFICATIONS)
    # Then the family fails
    assert diffs == {case: ["0"]}
