"""Stage 3: R = 1[no veto] x 1[J0 passes] x (0.8 D + 0.2 Q).

D is the weighted mean of the compiled items stage 1 bound into the judge request, recomputed
here and checked against the request's own `test_output`; Q is the weighted mean of the judged
quality items, at the weights tests/judge.toml declares. A veto of tests/.veto/veto.toml (a Stage I
item at 0, or k or more failed Stage II groups) zeroes R and the compiled reward. A failed gate
zeroes R and keeps the compiled reward. Any input that does not match the sealed declarations is
refused.
"""

import json
import math
import sys
import tomllib
from pathlib import Path
from typing import Final

TESTS: Final = Path(__file__).resolve().parent
BOUND: Final = 32 * 1024 * 1024
AGGREGATE: Final = "test_output"


class ScoreInputError(ValueError):
    code = "C-stage-three-input"


def read(path: Path) -> bytes:
    if path.is_symlink() or not path.is_file():
        raise ScoreInputError(path)
    with path.open("rb") as handle:
        data = handle.read(BOUND + 1)
    if len(data) > BOUND:
        raise ScoreInputError(path)
    return data


def number(value: object) -> float:
    if type(value) not in (int, float) or not math.isfinite(value) or not 0 <= value <= 1:
        raise ScoreInputError("C-score-range")
    return float(value)


def criteria(name: str) -> dict[str, int]:
    rows = tomllib.loads(read(TESTS / name).decode("utf-8"))["criterion"]
    return {str(row["id"]): int(row["weight"]) for row in rows}


def combine(request: dict, scores: dict) -> dict[str, float]:
    register = json.loads(read(TESTS / ".grader/items.json"))
    weights = {str(row["id"]): int(row["weight"]) for row in register["items"]}
    compiled = request["compiled"]
    if set(compiled) != set(weights) | {AGGREGATE} or not weights:
        raise ScoreInputError("C-compiled-inventory")
    values = {item: number(compiled[item]) for item in sorted(weights)}
    d = sum(values[item] * weight for item, weight in weights.items()) / sum(weights.values())
    if not math.isclose(number(compiled[AGGREGATE]), d, rel_tol=0, abs_tol=1e-12):
        raise ScoreInputError("C-compiled-mean-binding")
    quality, gates = criteria("judge.toml"), criteria(".gate/judge.toml")
    expected = set(json.loads(read(TESTS / "judge/stages.json"))["judgments"])
    if expected != set(quality) | set(gates) or set(gates) != set(register["gates"]):
        raise ScoreInputError("C-judged-declaration")
    judged: dict[str, float] = {}
    for row in scores["items"]:
        identity = row["id"]
        if identity in judged or row["status"] != "scored":
            raise ScoreInputError("C-judged-inventory")
        judged[identity] = number(row["score"])
    if set(judged) != expected:
        raise ScoreInputError("C-judged-inventory")
    for veto in tomllib.loads(read(TESTS / ".veto/veto.toml").decode("utf-8"))["veto"]:
        broken = [group for group in veto["groups"] if any(values[item] <= 0 for item in group)]
        if len(broken) >= int(veto["k"]):
            return {"reward": 0.0, "compiled": 0.0}
    q = sum(judged[item] * weight for item, weight in quality.items()) / sum(quality.values())
    blended = (4 * d + q) / 5
    failed_gates = [item for item in gates if judged[item] == 0]
    return {"reward": 0.0 if failed_gates else blended, "compiled": blended}


def main() -> None:
    try:
        request = json.loads(read(Path("/judge/judge-request.json")))
        scores = json.loads(read(Path("/judge/judge-scores.json")))
        reward = combine(request, scores)
    except (OSError, ValueError, KeyError, TypeError, AttributeError, OverflowError):
        print(ScoreInputError.code, file=sys.stderr)
        raise SystemExit(1) from None
    output = Path("/logs/verifier")
    output.mkdir(parents=True, exist_ok=True, mode=0o700)
    with (output / "reward.json").open("x", encoding="utf-8") as handle:
        handle.write(json.dumps(reward, sort_keys=True, separators=(",", ":")) + "\n")


if __name__ == "__main__":
    main()
