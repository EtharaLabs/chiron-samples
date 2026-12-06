from __future__ import annotations

import re
from collections import Counter
from typing import Final

_TOKEN: Final = re.compile(
    r"(?P<literal>'(?:[^']|'')*'|\"(?:[^\"]|\"\")*\"|\$\$[\s\S]*?\$\$)"
    r"|(?P<comment>--[^\n]*|//[^\n]*|/\*[\s\S]*?\*/)"
    r"|(?P<end>;)|(?P<unclosed>['\"]|\$\$|/\*)"
)


class IncompleteSchema(Exception):
    def __init__(self, offset: int) -> None:
        super().__init__(f"incomplete DESCRIBE statement at character {offset}")


def statement_counts(cql: str) -> Counter[str]:
    """Split at CQL terminators outside literals and comments, preserving statement text."""
    start = 0
    result: Counter[str] = Counter()
    for token in _TOKEN.finditer(cql):
        if token.lastgroup == "unclosed":
            raise IncompleteSchema(token.start())
        if token.lastgroup == "end":
            result[cql[start:token.end()].strip()] += 1
            start = token.end()
    if cql[start:].strip():
        raise IncompleteSchema(start)
    return result


def schema_difference(expected: str, observed: str) -> str:
    want = statement_counts(expected)
    try:
        have = statement_counts(observed)
    except IncompleteSchema as exc:
        return str(exc)
    for relation, counts in (("missing", want - have), ("adds", have - want)):
        if counts:
            statement, copies = min(counts.items())
            return f"schema differs from State A: {relation} {copies} occurrence(s) of {statement[:180]}"
    return ""
