"""Explicit coercions used by the stored document models."""
from decimal import Decimal
from math import isfinite
from typing import Annotated

from pydantic import BeforeValidator


def _integer_input(value):
    # Document counters historically accept numeric values with fractional parts.
    if isinstance(value, float) and isfinite(value):
        return int(value)
    if isinstance(value, Decimal) and value.is_finite():
        return int(value)
    return value


def _string_input(value):
    return str(value) if isinstance(value, bool) else value


DocumentInt = Annotated[int, BeforeValidator(_integer_input)]
DocumentString = Annotated[str, BeforeValidator(_string_input)]
