import json
from importlib import import_module
from pathlib import Path
from typing import TypedDict

HERE = Path("/tests")
LAYOUT = json.loads((HERE / "grader/data/items.json").read_text())
WEIGHTS = json.loads((HERE / "grader/data/weights.json").read_text())
RESULTS = Path("/logs/verifier/results.json")
# Each of these scores only when S1-build also passes (they hold vacuously on an untouched tree).
BUILD = "S1-build"
NEEDS_BUILD = frozenset({"S1-transplant", "S1-shim", "S1-v1-namespace", "S1-installed", "S1-verifier-isolation"})


class ResultsError(ValueError):
    """A verifier-owned result cannot be scored, with a persistent code."""

    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


class Row(TypedDict):
    status: str
    reason: str


def read_results() -> dict[str, dict[str, Row]]:
    """Parse the complete frozen inventory before any criterion can score."""
    try:
        results = json.loads(RESULTS.read_text())
    except OSError:
        raise ResultsError("VERIFIER_RESULTS_MISSING") from None
    except ValueError:
        raise ResultsError("VERIFIER_RESULTS_MALFORMED") from None
    if not isinstance(results, dict):
        raise ResultsError("VERIFIER_RESULTS_MALFORMED")
    for part, section in (("stage_i", "items"), ("stage_ii", "groups"), ("stage_iii", "families")):
        rows = results.get(section)
        if not isinstance(rows, dict) or set(rows) != set(LAYOUT[part]):
            raise ResultsError("VERIFIER_RESULTS_INVENTORY")
        for row in rows.values():
            if (not isinstance(row, dict) or row.get("status") not in ("pass", "fail")
                    or not isinstance(row.get("reason"), str) or not row["reason"]):
                raise ResultsError("VERIFIER_RESULTS_MALFORMED")
    return results


def score(section: str, identity: str) -> float:
    results = read_results()
    passed = results[section][identity]["status"] == "pass"
    if identity in NEEDS_BUILD:
        passed = passed and results["items"][BUILD]["status"] == "pass"
    return float(passed)


rk = import_module("rewardkit")


@rk.criterion(description="{producer}")
def compiled_item(workspace, identity: str, section: str, producer: str) -> float:
    return score(section, identity)


for part, section in (("stage_i", "items"), ("stage_ii", "groups"), ("stage_iii", "families")):
    for identity in LAYOUT[part]:
        rk.compiled_item(identity, section, identity, weight=WEIGHTS[identity], name=identity)
