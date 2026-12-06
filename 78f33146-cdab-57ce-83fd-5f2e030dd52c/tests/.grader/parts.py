"""Read one staged design or frozen answer set from its numbered part files.

A stage design and its frozen answers are too large for one record, so each is committed as
``part-NNN.json`` files that this module merges back into the single mapping the graders read.
Parts are merged in file-name order: a case's step slices and a step's text chunks arrive in
committed order, so the merge is a pure function of the committed bytes.
"""
import json
from pathlib import Path
from typing import Any, Final

SECTIONS: Final = ("groups", "members", "families")


def _append(step: dict[str, Any], field: list[Any], text: str) -> None:
    """Append one committed chunk to the string the field path names."""
    target: Any = step
    for key in field[:-1]:
        target = target[key]
    target[field[-1]] += text


def load(directory: Path) -> dict[str, Any]:
    """The whole mapping the parts under ``directory`` carry between them."""
    names = sorted(path.name for path in directory.glob("part-*.json"))
    if not names:
        raise PermissionError(f"C-answer-parts-missing:{directory.name}")
    merged: dict[str, Any] = {}
    cases: dict[str, dict[str, Any]] = {}
    for name in names:
        part = json.loads((directory / name).read_text())
        for section in SECTIONS:
            if section in part:
                merged.setdefault(section, {}).update(part[section])
        for identity, steps in part.get("expected", {}).items():
            merged.setdefault("expected", {}).setdefault(identity, {}).update(steps)
        for row in part.get("cases", []):
            if "case" in row:
                if row["id"] in cases:
                    raise PermissionError(f"C-answer-parts-repeated:{row['id']}")
                cases[row["id"]] = dict(row["case"])
                merged.setdefault("cases", []).append(cases[row["id"]])
            case = cases[row["id"]]
            if "steps" in row:
                if len(case["steps"]) != row["from"]:
                    raise PermissionError(f"C-answer-parts-order:{row['id']}:{row['from']}")
                case["steps"].extend(row["steps"])
        for row in part.get("text", []):
            _append(cases[row["id"]]["steps"][row["step"]], row["field"], row["value"])
    return merged
