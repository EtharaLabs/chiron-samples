"""Compiled reward scores each item from the verifier's own stage results."""
import json
import sys
import tempfile
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import test_output as compiled

SECTIONS = (("stage_i", "items"), ("stage_ii", "groups"), ("stage_iii", "families"))
EXAMPLE_FAILING_GROUP = json.loads(
    (Path(__file__).resolve().parents[2] / "grader/data/compiled-output-identifiers.json").read_text()
)["example_failing_group"]


def _values():
    return {identity: compiled.score(section, identity)
            for part, section in SECTIONS for identity in compiled.LAYOUT[part]}


def _reward(values):
    """The compiled score D: the weighted mean of the item scores, with no veto."""
    weights = compiled.WEIGHTS
    return sum(values[item] * weights[item] for item in values) / sum(weights[item] for item in values)


def _write(path, failing=()):
    results = {section: {identity: {"status": "pass", "reason": "ok"} for identity in compiled.LAYOUT[part]}
               for part, section in SECTIONS}
    for section, identity in failing:
        results[section][identity] = {"status": "fail", "reason": "C-injected"}
    path.write_text(json.dumps(results))


def test_all_items_passing_scores_reward_one():
    # Given the verifier recorded every item as passing
    with tempfile.TemporaryDirectory() as directory:
        results = Path(directory) / "results.json"
        _write(results)
        restore, compiled.RESULTS = compiled.RESULTS, results
        try:
            # When the compiled reward reads those results
            values = _values()
            # Then every item scores 1 and the reward is 1.0
            assert all(value == 1.0 for value in values.values())
            assert _reward(values) == 1.0
        finally:
            compiled.RESULTS = restore


def test_single_failing_item_loses_only_its_weight():
    # Given exactly one stage-ii group failed and all else passed
    with tempfile.TemporaryDirectory() as directory:
        results = Path(directory) / "results.json"
        _write(results, failing=[("groups", EXAMPLE_FAILING_GROUP)])
        restore, compiled.RESULTS = compiled.RESULTS, results
        try:
            # When the compiled reward reads those results
            values = _values()
            # Then only that item scores 0 and the reward loses only that item's weight
            assert values[EXAMPLE_FAILING_GROUP] == 0.0
            assert sum(1 for value in values.values() if value == 0.0) == 1
            total = sum(compiled.WEIGHTS[item] for item in values)
            assert _reward(values) == (total - compiled.WEIGHTS[EXAMPLE_FAILING_GROUP]) / total
        finally:
            compiled.RESULTS = restore


def test_missing_results_file_refuses_to_score():
    # Given no results file was written
    with tempfile.TemporaryDirectory() as directory:
        restore, compiled.RESULTS = compiled.RESULTS, Path(directory) / "absent.json"
        try:
            # When the compiled reward reads the absent file
            # Then it raises, so Reward Kit fails and no reward.json is left
            with pytest.raises(compiled.ResultsError, match="VERIFIER_RESULTS_MISSING"):
                _values()
        finally:
            compiled.RESULTS = restore
