"""Stage 3: combine the compiled and judged scores of one trial into its one reward file.

Inputs, all read-only: /tests, /judge/judge-request.json (the Stage 1 request; its ``compiled`` map
scores every compiled item 1 or 0) and /judge/judge-scores.json (one scored row per judged
criterion). Output: /logs/verifier/reward.json and nothing else. The code of every zero goes to
standard output: C-VETO with the vetoed Stage I check or Stage II group ids (reward and compiled 0),
C-GATE (a gate criterion judged fail, reward 0), C-JUDGED (a quality criterion judged fail) and
C-COMPILED (a compiled item Stage 1 scored 0). A fault prints C-FAULT and writes no reward.

reward.json keys: ``test_output`` (weighted mean of the compiled items at their tests/.data/items.json
weights), ``judge`` (weighted mean of the tests/judge.toml criteria), ``compiled`` and ``reward``
(weighted means of those two at the tests/reward.toml weights, test_output 4 : judge 1) and
``zeroed`` (0 when a veto or a gate zeroed the reward, else 1). Standard library only.
"""

from __future__ import annotations

import json
import math
import sys
import tomllib
from pathlib import Path

TESTS = Path("/tests")
REQUEST = Path("/judge/judge-request.json")
SCORES = Path("/judge/judge-scores.json")
OUTPUT = Path("/logs/verifier/reward.json")
VETO = TESTS / ".veto/veto.toml"
REWARD = Path("/tests/reward.toml")
BOUND = 64 * 1024 * 1024


class CombineError(ValueError):
    pass


def _json(path: Path) -> dict:
    if path.is_symlink() or not path.is_file():
        raise CombineError(f"{path} is not a regular file")
    raw = path.read_bytes()
    if len(raw) > BOUND:
        raise CombineError(f"{path} exceeds its bound")
    value = json.loads(raw)
    if not isinstance(value, dict):
        raise CombineError(f"{path} is not an object")
    return value


def _toml(path: Path) -> dict:
    with path.open("rb") as handle:
        return tomllib.load(handle)


def _score(value: object, what: str) -> float:
    if type(value) not in (int, float) or not math.isfinite(value) or not 0 <= value <= 1:
        raise CombineError(f"{what} is not a score in [0, 1]")
    return float(value)


def _mean(pairs: list[tuple[float, float]], what: str) -> float:
    total = sum(weight for _, weight in pairs)
    if not pairs or total <= 0:
        raise CombineError(f"{what} has no positive weight")
    return sum(score * weight for score, weight in pairs) / total


def judged(scores: dict) -> dict[str, float]:
    rows = scores.get("items")
    if not isinstance(rows, list) or not rows:
        raise CombineError("the judged scores hold no items")
    found: dict[str, float] = {}
    for row in rows:
        if not isinstance(row, dict):
            raise CombineError("a judged item is not scored")
        name = row.get("id")
        if not isinstance(name, str) or name in found:
            raise CombineError("a judged item has no id or repeats one")
        # a scored row carries its score; a gap row carries a reason and no score, and faults here
        found[name] = _score(row.get("score"), f"judged item {name}")
    return found


def zeros(compiled: dict[str, float], scores: dict[str, float]) -> list[dict[str, str]]:
    """The code of every zero, in a fixed order: gates, judged quality items, compiled items."""
    gates = {row["id"] for row in _toml(TESTS / ".gate/judge.toml")["criterion"]}
    rows = [{"id": k, "code": "C-GATE" if k in gates else "C-JUDGED"}
            for k in sorted(scores, key=lambda k: (k not in gates, k)) if scores[k] <= 0]
    rows += [{"id": k, "code": "C-COMPILED"} for k in sorted(compiled) if compiled[k] <= 0]
    return rows


def vetoed(compiled: dict[str, float]) -> list[str]:
    """Ids of the compiled veto groups that broke: any item scored 0 or not scored at all."""
    broken = []
    for veto in _toml(VETO).get("veto", []):
        for group in veto["groups"]:
            if any(compiled.get(item, 0.0) <= 0 for item in group):
                broken += [item for item in group if compiled.get(item, 0.0) <= 0]
    return broken


def combine(compiled: dict[str, float], scores: dict[str, float]) -> dict[str, float]:
    items = _json(TESTS / ".data/items.json")["items"]
    test_output = _mean(
        [(compiled[i["id"]] if i["id"] in compiled else 0.0, float(i["weight"]))
         for i in items if i["mode"] == "compiled"],
        "test_output",
    )
    rubric = _toml(TESTS / "judge.toml")["criterion"]
    missing = [row["id"] for row in rubric if row["id"] not in scores]
    if missing:
        raise CombineError(f"no judged score for {missing}")
    judge = _mean([(scores[row["id"]], float(row.get("weight", 1))) for row in rubric], "judge")
    parts = {"test_output": test_output, "judge": judge}
    result: dict[str, float] = {}
    reward_toml = tomllib.loads(REWARD.read_text(encoding="utf-8"))
    for table in reward_toml["reward"]:
        if table.get("aggregation") != "weighted-mean":
            raise CombineError(f"reward {table.get('name')} is not a weighted mean")
        weights = table["weights"]
        key = str(table["name"])
        result[key] = _mean([(parts[k], float(w)) for k, w in weights.items()], key)
    gates = [row["id"] for row in _toml(TESTS / ".gate/judge.toml")["criterion"]]
    absent = [g for g in gates if g not in scores]
    if absent:
        raise CombineError(f"no judged score for gate {absent}")
    result.update(parts)
    result["zeroed"] = 1.0
    if vetoed(compiled):
        result.update(reward=0.0, compiled=0.0, zeroed=0.0)
    elif any(scores[g] <= 0 for g in gates):
        result.update(reward=0.0, zeroed=0.0)
    return result


def main() -> int:
    try:
        request = _json(REQUEST)
        compiled_map = request.get("compiled")
        if not isinstance(compiled_map, dict):
            raise CombineError("the request holds no compiled scores")
        compiled = {str(k): _score(v, f"compiled item {k}") for k, v in compiled_map.items()}
        scores = judged(_json(SCORES))
        reward = combine(compiled, scores)
        codes = [{"id": k, "code": "C-VETO"} for k in vetoed(compiled)] + zeros(compiled, scores)
        OUTPUT.write_text(json.dumps(reward, sort_keys=True) + "\n", encoding="utf-8")
    except (OSError, KeyError, TypeError, ValueError) as error:
        print(f"C-FAULT: combine failed: {error}")
        return 1
    for row in codes:
        print(f"{row['code']}: {row['id']}")
    print(f"stage 3: reward={reward['reward']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
