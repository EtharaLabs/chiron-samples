import json
import math
import sys
from enum import StrEnum
from pathlib import Path
from typing import Final

HOME: Final = Path(__file__).resolve().parent
BOUND: Final = 32 * 1024 * 1024


class Component(StrEnum):
    TEST_OUTPUT = "test_output"


class ScoreInputError(ValueError):
    code = "C-stage-three-input"


def read(path: Path):
    if path.is_symlink() or not path.is_file():
        raise ScoreInputError(path)
    with path.open("rb") as handle:
        data = handle.read(BOUND + 1)
    if len(data) > BOUND:
        raise ScoreInputError(path)
    return json.loads(data)


def number(value: float) -> float:
    if type(value) not in (int, float) or not math.isfinite(value) or not 0 <= value <= 1:
        raise ScoreInputError("C-score-range")
    return float(value)


def combine(request, scores):
    layout = read(HOME / "grader/data/items.json")
    weights = read(HOME / "grader/data/weights.json")
    compiled = request["compiled"]
    expected = set(layout["stage_i"] + layout["stage_ii"] + layout["stage_iii"])
    if set(compiled) != expected | {Component.TEST_OUTPUT} or not expected:
        raise ScoreInputError("C-compiled-inventory")
    values = {identity: number(compiled[identity]) for identity in sorted(expected)}
    vetoes = [identity for identity in layout["stage_i"] + layout["stage_ii"] if values[identity] == 0]
    expected_judged = set(read(HOME / "judge/stages.json")["judgments"])
    judged = {}
    for item in scores["items"]:
        identity = item["id"]
        if identity in judged or item["status"] != "scored":
            raise ScoreInputError("C-judged-inventory")
        judged[identity] = number(item["score"])
    if set(judged) != expected_judged:
        raise ScoreInputError("C-judged-inventory")
    if vetoes:
        return {"reward": 0.0, "compiled": 0.0}
    qweights = {"Q-settings-sources": 3, "Q-discarded-error": 3, "Q-loose-types": 5, "Q-version-branch": 1,
                "Q-errors": 3, "Q-custom-types": 3, "Q-validator-return": 3, "Q-info-data-order": 3,
                "Q-mutated-input": 3, "Q-schema-postprocess": 1}
    d = sum(values[identity] * weights[identity] for identity in sorted(expected)) / sum(weights[identity] for identity in sorted(expected))
    if not math.isclose(number(compiled[Component.TEST_OUTPUT]), d, rel_tol=0, abs_tol=1e-12):
        raise ScoreInputError("C-compiled-mean-binding")
    q = sum(judged[identity] * weight for identity, weight in qweights.items()) / sum(qweights.values())
    blended = (4 * d + q) / 5
    failed_gates = [identity for identity in read(HOME / "grader/data/gates.json") if judged[identity] == 0]
    return {"reward": 0.0 if failed_gates else blended, "compiled": blended}


def main() -> None:
    try:
        request = read(Path("/judge/judge-request.json"))
        scores = read(Path("/judge/judge-scores.json"))
        reward = combine(request, scores)
    except (OSError, ValueError, KeyError, TypeError, AttributeError, OverflowError):
        print(ScoreInputError.code, file=sys.stderr)
        raise SystemExit(1) from None
    output = Path("/logs/verifier")
    output.mkdir(parents=True, exist_ok=True, mode=0o700)
    target = output / "reward.json"
    with target.open("x") as handle:
        handle.write(json.dumps(reward, sort_keys=True, separators=(",", ":")) + "\n")


if __name__ == "__main__":
    main()
