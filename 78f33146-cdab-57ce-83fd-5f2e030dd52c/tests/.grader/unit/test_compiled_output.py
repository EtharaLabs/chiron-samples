"""Compiled reward scores each item from the verifier's own stage results."""
import json
import sys
import tempfile
import tomllib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import test_output as compiled

VETO = tomllib.loads((Path(__file__).resolve().parents[2] / ".veto/veto.toml").read_text())["veto"]
SECTIONS = (("stage_i", "items"), ("stage_ii", "groups"), ("stage_iii", "families"))
EXAMPLE_FAILING_GROUP = json.loads(
    (Path(__file__).resolve().parents[2] / "grader/data/compiled-output-identifiers.json").read_text()
)["example_failing_group"]


def _values():
    return {identity: compiled.score(section, identity)
            for part, section in SECTIONS for identity in compiled.LAYOUT[part]}


def _reward(values):
    fired = False
    for veto in VETO:
        broken = [group for group in veto["groups"] if any(values.get(item, 0.0) <= 0 for item in group)]
        fired = fired or len(broken) >= veto["k"]
    if fired:
        return 0.0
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
            # Then every item scores 1 and the reward is 1.0 with no veto
            assert all(value == 1.0 for value in values.values())
            assert _reward(values) == 1.0
        finally:
            compiled.RESULTS = restore


def test_single_failing_item_zeroes_reward_through_veto():
    # Given exactly one stage-ii group failed and all else passed
    with tempfile.TemporaryDirectory() as directory:
        results = Path(directory) / "results.json"
        _write(results, failing=[("groups", EXAMPLE_FAILING_GROUP)])
        restore, compiled.RESULTS = compiled.RESULTS, results
        try:
            # When the compiled reward reads those results
            values = _values()
            # Then only that item scores 0 and the veto zeroes the reward
            assert values[EXAMPLE_FAILING_GROUP] == 0.0
            assert sum(1 for value in values.values() if value == 0.0) == 1
            assert _reward(values) == 0.0
        finally:
            compiled.RESULTS = restore


def test_missing_results_file_scores_zero():
    # Given no results file was written
    with tempfile.TemporaryDirectory() as directory:
        restore, compiled.RESULTS = compiled.RESULTS, Path(directory) / "absent.json"
        try:
            # When the compiled reward reads the absent file
            values = _values()
            # Then every item scores 0 and the reward is 0.0
            assert all(value == 0.0 for value in values.values())
            assert _reward(values) == 0.0
        finally:
            compiled.RESULTS = restore
