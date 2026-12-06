import json
import math
import sys
from importlib import import_module
from pathlib import Path
from typing import TypedDict

HERE = Path(__file__).parent
LAYOUT = json.loads((HERE / "grader/data/items.json").read_text())
REWARD_KEY = json.loads((HERE / "grader/data/reward-key.json").read_text())
WEIGHTS = json.loads((HERE / "grader/data/weights.json").read_text())
RESULTS = Path("/logs/verifier/results.json")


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


def write_zero(codes: list[str]) -> None:
    """Keep the numeric reward and reason carrier separate on every failure."""
    (RESULTS.parent / "reward.json").write_text('{"reward":0.0,"compiled":0.0}\n')
    (RESULTS.parent / "zero-codes.json").write_text(json.dumps(codes) + "\n")


def finish(status: int, signal_code: str) -> None:
    """Finalize even when the immutable veto route exits before conversion."""
    if signal_code:
        write_zero([signal_code])
        return
    try:
        results = read_results()
        failed = [identity for section in ("items", "groups")
                  for identity, row in results[section].items() if row["status"] != "pass"]
        if failed:
            write_zero(failed)
            return
        if status:
            raise ResultsError("VERIFIER_ABORTED")
        reward = json.loads((RESULTS.parent / "reward.json").read_text())
        if (not isinstance(reward, dict) or not reward
                or any(type(value) not in (int, float) or not math.isfinite(value)
                       for value in reward.values()) or reward.get(REWARD_KEY, 0) == 0):
            raise ResultsError("VERIFIER_REWARD_INVALID")
        (RESULTS.parent / "zero-codes.json").write_text("[]\n")
    except ResultsError as error:
        write_zero([error.code])
    except (OSError, ValueError):
        write_zero(["VERIFIER_REWARD_INVALID"])


def score(section: str, identity: str) -> float:
    try:
        return float(read_results()[section][identity]["status"] == "pass")
    except ResultsError as error:
        write_zero([error.code])
        return 0.0


if __name__ == "__main__":
    finish(int(sys.argv[1]), sys.argv[2])
    sys.exit(0)


rk = import_module("rewardkit")


@rk.criterion(description="{producer}")
def compiled_item(workspace, identity: str, section: str, producer: str) -> float:
    return score(section, identity)


for part, section in (("stage_i", "items"), ("stage_ii", "groups"), ("stage_iii", "families")):
    for identity in LAYOUT[part]:
        rk.compiled_item(identity, section, identity, weight=WEIGHTS[identity], name=identity)
