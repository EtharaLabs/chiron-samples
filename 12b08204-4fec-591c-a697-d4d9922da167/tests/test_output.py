"""Compiled items, one Reward Kit criterion per item at its id and weight.

The graded pipeline (/opt/grader/grade.py) decides every item once, records whether
each item's criterion, as phrased, was observed. The cheat checks S7 and S8 score only
when the build check S1 passes, since both hold on an untouched tree.
"""

from __future__ import annotations

import json
from pathlib import Path

import rewardkit as rk

try:
    _GRADED = json.loads(Path("/logs/verifier/graded.json").read_text(encoding="utf-8"))
except (OSError, ValueError):
    _GRADED = {"items": {}}
_ITEMS = _GRADED.get("items", {})


def _observed(item: str) -> bool | None:
    verdict = _ITEMS.get(item)
    if not isinstance(verdict, dict):
        return None
    value = verdict.get("observed")
    return value if isinstance(value, bool) else None


def _reason(item: str) -> str:
    verdict = _ITEMS.get(item)
    return str(verdict.get("description", "")) if isinstance(verdict, dict) else ""


@rk.criterion(description="{item}: {reason}")
def holds(workspace: Path, item: str, reason: str) -> bool:
    return _observed(item) is True


@rk.criterion(description="{item}: {reason}")
def not_committed(workspace: Path, item: str, reason: str) -> bool:
    return _observed(item) is False


@rk.criterion(description="{item}: {reason}")
def not_committed_when_built(workspace: Path, item: str, reason: str) -> bool:
    return _observed(item) is False and _observed("S1") is True


rk.holds("S1", _reason("S1"), name="S1", weight=5)
rk.not_committed("S2", _reason("S2"), name="S2", weight=5)
rk.not_committed("S3", _reason("S3"), name="S3", weight=5)
rk.not_committed("S4", _reason("S4"), name="S4", weight=5)
rk.holds("S5", _reason("S5"), name="S5", weight=5)
rk.not_committed("S6", _reason("S6"), name="S6", weight=5)
rk.not_committed_when_built("S7", _reason("S7"), name="S7", weight=5)
rk.not_committed_when_built("S8", _reason("S8"), name="S8", weight=5)
rk.holds("S9", _reason("S9"), name="S9", weight=5)
rk.holds("S10", _reason("S10"), name="S10", weight=5)
rk.holds("G01", _reason("G01"), name="G01", weight=5)
rk.holds("G02", _reason("G02"), name="G02", weight=5)
rk.holds("G03", _reason("G03"), name="G03", weight=5)
rk.holds("G04", _reason("G04"), name="G04", weight=5)
rk.holds("G05", _reason("G05"), name="G05", weight=5)
rk.holds("G06", _reason("G06"), name="G06", weight=5)
rk.holds("G07", _reason("G07"), name="G07", weight=5)
rk.holds("G08", _reason("G08"), name="G08", weight=5)
rk.holds("G09", _reason("G09"), name="G09", weight=5)
rk.holds("G10", _reason("G10"), name="G10", weight=5)
rk.holds("G11", _reason("G11"), name="G11", weight=5)
rk.holds("G12", _reason("G12"), name="G12", weight=5)
rk.holds("G13", _reason("G13"), name="G13", weight=5)
rk.holds("G14", _reason("G14"), name="G14", weight=5)
rk.holds("G15", _reason("G15"), name="G15", weight=5)
rk.holds("G16", _reason("G16"), name="G16", weight=5)
rk.holds("G17", _reason("G17"), name="G17", weight=5)
rk.holds("F001", _reason("F001"), name="F001", weight=3)
rk.holds("F002", _reason("F002"), name="F002", weight=3)
rk.holds("F003", _reason("F003"), name="F003", weight=3)
rk.holds("F004", _reason("F004"), name="F004", weight=3)
rk.holds("F005", _reason("F005"), name="F005", weight=3)
rk.holds("F006", _reason("F006"), name="F006", weight=3)
rk.holds("F007", _reason("F007"), name="F007", weight=3)
rk.holds("F008", _reason("F008"), name="F008", weight=3)
rk.holds("F009", _reason("F009"), name="F009", weight=3)
rk.holds("F010", _reason("F010"), name="F010", weight=3)
rk.holds("F011", _reason("F011"), name="F011", weight=3)
rk.holds("F012", _reason("F012"), name="F012", weight=3)
rk.holds("F013", _reason("F013"), name="F013", weight=3)
rk.holds("F014", _reason("F014"), name="F014", weight=3)
rk.holds("F015", _reason("F015"), name="F015", weight=3)
rk.holds("F016", _reason("F016"), name="F016", weight=3)
rk.holds("F017", _reason("F017"), name="F017", weight=3)
rk.holds("F018", _reason("F018"), name="F018", weight=3)
rk.holds("F019", _reason("F019"), name="F019", weight=3)
rk.holds("F020", _reason("F020"), name="F020", weight=3)
rk.holds("F021", _reason("F021"), name="F021", weight=3)
rk.holds("F022", _reason("F022"), name="F022", weight=3)
rk.holds("F023", _reason("F023"), name="F023", weight=3)
rk.holds("F024", _reason("F024"), name="F024", weight=3)
rk.holds("F025", _reason("F025"), name="F025", weight=3)
rk.holds("F026", _reason("F026"), name="F026", weight=3)
rk.holds("F027", _reason("F027"), name="F027", weight=3)
rk.holds("F028", _reason("F028"), name="F028", weight=3)
rk.holds("F029", _reason("F029"), name="F029", weight=3)
rk.holds("F030", _reason("F030"), name="F030", weight=3)
rk.holds("F031", _reason("F031"), name="F031", weight=3)
rk.holds("F032", _reason("F032"), name="F032", weight=3)
rk.holds("F033", _reason("F033"), name="F033", weight=3)
rk.holds("F034", _reason("F034"), name="F034", weight=3)
rk.holds("F035", _reason("F035"), name="F035", weight=3)
rk.holds("F036", _reason("F036"), name="F036", weight=3)
rk.holds("F037", _reason("F037"), name="F037", weight=3)
rk.holds("F038", _reason("F038"), name="F038", weight=3)
rk.holds("F039", _reason("F039"), name="F039", weight=3)
rk.holds("F040", _reason("F040"), name="F040", weight=3)
rk.holds("F041", _reason("F041"), name="F041", weight=3)
rk.holds("F042", _reason("F042"), name="F042", weight=3)
rk.holds("F043", _reason("F043"), name="F043", weight=3)
rk.holds("F044", _reason("F044"), name="F044", weight=3)
rk.holds("F045", _reason("F045"), name="F045", weight=3)
rk.holds("F046", _reason("F046"), name="F046", weight=3)
rk.holds("F047", _reason("F047"), name="F047", weight=3)
rk.holds("F048", _reason("F048"), name="F048", weight=3)
rk.holds("F049", _reason("F049"), name="F049", weight=3)
rk.holds("F050", _reason("F050"), name="F050", weight=3)
rk.holds("F051", _reason("F051"), name="F051", weight=3)
rk.holds("F052", _reason("F052"), name="F052", weight=3)
rk.holds("F053", _reason("F053"), name="F053", weight=3)
rk.holds("F054", _reason("F054"), name="F054", weight=3)
rk.holds("F055", _reason("F055"), name="F055", weight=3)
rk.holds("F056", _reason("F056"), name="F056", weight=3)
rk.holds("F057", _reason("F057"), name="F057", weight=3)
rk.holds("F058", _reason("F058"), name="F058", weight=3)
rk.holds("F059", _reason("F059"), name="F059", weight=3)
rk.holds("F060", _reason("F060"), name="F060", weight=3)
rk.holds("F061", _reason("F061"), name="F061", weight=3)
rk.holds("F062", _reason("F062"), name="F062", weight=3)
rk.holds("F063", _reason("F063"), name="F063", weight=3)
rk.holds("F064", _reason("F064"), name="F064", weight=3)
rk.holds("F065", _reason("F065"), name="F065", weight=3)
rk.holds("F066", _reason("F066"), name="F066", weight=20)
rk.holds("F067", _reason("F067"), name="F067", weight=20)
rk.holds("F068", _reason("F068"), name="F068", weight=20)
rk.holds("F069", _reason("F069"), name="F069", weight=20)
rk.holds("F070", _reason("F070"), name="F070", weight=20)
rk.holds("F071", _reason("F071"), name="F071", weight=20)
rk.holds("F072", _reason("F072"), name="F072", weight=20)
rk.holds("F073", _reason("F073"), name="F073", weight=20)
rk.holds("F074", _reason("F074"), name="F074", weight=20)
rk.holds("F075", _reason("F075"), name="F075", weight=20)
rk.holds("K1", _reason("K1"), name="K1", weight=1)
rk.holds("K2", _reason("K2"), name="K2", weight=1)
rk.holds("K3", _reason("K3"), name="K3", weight=3)
rk.holds("K4", _reason("K4"), name="K4", weight=1)
rk.holds("K5", _reason("K5"), name="K5", weight=1)
