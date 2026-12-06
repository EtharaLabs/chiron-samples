"""Instruction lines 33 and 37: positional generated IDs and secondary validation errors."""
from __future__ import annotations

import json
import re
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Final, TypeAlias, assert_never

JSON: TypeAlias = None | bool | int | float | str | list["JSON"] | dict[str, "JSON"]
HEADER: Final = re.compile(r"(?P<count>[1-9][0-9]*) validation errors? for (?P<model>[^\n]+)\n")
SECONDARY: Final = "__root__\n  'NoneType' object is not iterable (type=type_error)"
_IDENTIFIERS: Final = json.loads(
    (Path(__file__).resolve().parents[1] / "grader/data/equivalence-identifiers.json").read_text()
)
IDENTIFIER_KEYS: Final = tuple(_IDENTIFIERS["identifier_keys"])
BLOCK_MAP_KEY: Final = _IDENTIFIERS["block_map_key"]


@dataclass(frozen=True, slots=True)
class IdentifierCollision(ValueError):
    key: str

    def __str__(self) -> str:
        return f"C-generated-id-key-collision:{self.key}"


def error_response(observation: JSON) -> JSON:
    match observation:
        case {"json": {"status": "error", "message": str() as message} as body}:
            header = HEADER.search(message)
            if header is None:
                return observation
            blocks = re.findall(r"(?m)^\S[^\n]*(?:\n[ \t]+[^\n]*)*", message[header.end():])
            if (len(blocks) != int(header["count"]) or len(blocks) < 2
                    or blocks[-1] != SECONDARY
                    or not any(block.split("\n", 1)[0] != "__root__" for block in blocks[:-1])):
                return observation
            count = len(blocks) - 1
            summary = f"{count} validation error{'s' if count != 1 else ''} for {header['model']}\n"
            rewritten = message[:header.start()] + summary + "\n".join(blocks[:-1])
            return {**observation, "json": {**body, "message": rewritten}}
        case _:
            return observation


def positional_steps(steps: Mapping[str, JSON], specification: JSON) -> dict[str, JSON]:
    candidates: set[str] = set()
    literals: list[str] = []

    def collect(node: JSON, *, inputs: bool) -> None:
        match node:
            case dict():
                for key, value in node.items():
                    if inputs:
                        literals.append(key)
                    elif key in IDENTIFIER_KEYS and isinstance(value, str) and value:
                        candidates.add(value)
                    elif key == BLOCK_MAP_KEY and isinstance(value, dict):
                        candidates.update(value)
                    collect(value, inputs=inputs)
            case list():
                for value in node:
                    collect(value, inputs=inputs)
            case str():
                if inputs:
                    literals.append(node)
            case None | bool() | int() | float():
                return
            case unreachable:
                assert_never(unreachable)

    collect(specification, inputs=True)
    for observation in steps.values():
        collect(observation, inputs=False)
    generated = set()
    for identifier in candidates:
        token = re.compile(r"(?<![A-Za-z0-9_])" + re.escape(identifier) + r"(?![A-Za-z0-9_])")
        if not any(token.search(literal) for literal in literals):
            generated.add(identifier)
    if not generated:
        return dict(steps)
    pattern = re.compile(r"(?<![A-Za-z0-9_])(?:" + "|".join(
        re.escape(identifier) for identifier in sorted(generated, key=lambda value: (-len(value), value))
    ) + r")(?![A-Za-z0-9_])")
    assigned: dict[str, str] = {}

    def replace(found: re.Match[str]) -> str:
        return assigned.setdefault(found[0], f"<generated-id-{len(assigned) + 1}>")

    def walk(node: JSON) -> JSON:
        match node:
            case str():
                return pattern.sub(replace, node)
            case list():
                return [walk(value) for value in node]
            case dict():
                result: dict[str, JSON] = {}
                for key, value in node.items():
                    rewritten = pattern.sub(replace, key)
                    if rewritten in result:
                        raise IdentifierCollision(rewritten)
                    result[rewritten] = walk(value)
                return result
            case None | bool() | int() | float():
                return node
            case unreachable:
                assert_never(unreachable)

    return {index: walk(value) for index, value in steps.items()}
