"""Recombine compiled and judged pass bits without changing the Argus score."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from fractions import Fraction
from typing import Final

QUALITY_WEIGHTS: Final = dict(
    Q01=3, Q02=3, Q03=5, Q04=3, Q05=1, Q06=1, Q07=1, Q08=1, Q09=3, Q11=3, Q12=5,
)
JUDGE_ONLY_IDS: Final = frozenset(QUALITY_WEIGHTS)
COMPILED_IDS: Final[frozenset[str]] = frozenset()
BEHAVIOUR_WEIGHT: Final = 337
QUALITY_WEIGHT: Final = 29


class ScoreError(Exception):
    def __init__(self, input_name: str) -> None:
        super().__init__(f"invalid or incomplete scorer input: {input_name}")


@dataclass(frozen=True, slots=True)
class Observations:
    behaviour_points: int
    compiled_quality: Mapping[str, bool]
    judged_quality: Mapping[str, bool]
    compiled_veto: bool
    gate_passed: bool


@dataclass(frozen=True, slots=True)
class Scores:
    reward: Fraction
    compiled: Fraction


def combine(observed: Observations) -> Scores:
    """Consume pass bits only, irrespective of how the judge expressed them."""
    if observed.compiled_veto:
        return Scores(Fraction(0), Fraction(0))
    if not 135 <= observed.behaviour_points <= BEHAVIOUR_WEIGHT:
        raise ScoreError("behaviour_points")
    if observed.compiled_quality.keys() != COMPILED_IDS:
        raise ScoreError("compiled_quality")
    if observed.judged_quality.keys() != JUDGE_ONLY_IDS:
        raise ScoreError("judged_quality")
    quality = sum(
        QUALITY_WEIGHTS[key]
        for group in (observed.compiled_quality, observed.judged_quality)
        for key, passed in group.items()
        if passed is True
    )
    compiled = (
        Fraction(4 * observed.behaviour_points, 5 * BEHAVIOUR_WEIGHT)
        + Fraction(quality, 5 * QUALITY_WEIGHT)
    )
    return Scores(compiled if observed.gate_passed else Fraction(0), compiled)
