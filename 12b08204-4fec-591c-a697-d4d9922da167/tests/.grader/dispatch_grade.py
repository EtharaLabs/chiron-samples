from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import TypedDict


class Item(StrEnum):
    DATABASE = "Q03"
    OTHER_IO = "Q12"


class Context(StrEnum):
    LOOP = "event_loop"
    OFFLOADED = "offloaded"


class Reason(StrEnum):
    VIOLATION = "RUNTIME_DISPATCH_BLOCKING_ON_LOOP"
    UNRESOLVED = "RUNTIME_DISPATCH_UNRESOLVED"


@dataclass(frozen=True, slots=True)
class Operation:
    target: str
    context: Context | None


@dataclass(frozen=True, slots=True)
class PathEvidence:
    path: str
    exercised: bool
    worker: tuple[Operation, ...] | None = None
    static: tuple[Operation, ...] | None = None


@dataclass(frozen=True, slots=True)
class Inventory:
    item: Item
    paths: tuple[PathEvidence, ...]
    complete: bool

    def __post_init__(self) -> None:
        labels = tuple(row.path for row in self.paths)
        if "" in labels or len(set(labels)) != len(labels):
            raise InventoryError("dispatch paths must have distinct nonempty identities")


class InventoryError(Exception):
    pass


class ReasonRecord(TypedDict):
    id: str
    code: str
    path: str
    missing_or_target: str


@dataclass(frozen=True, slots=True)
class Finding:
    path: str
    reason: Reason
    detail: str


@dataclass(frozen=True, slots=True)
class Decision:
    item: Item
    findings: tuple[Finding, ...]

    @property
    def passed(self) -> bool:
        return not self.findings

    def reason_records(self) -> tuple[ReasonRecord, ...]:
        return tuple(
            ReasonRecord(id=self.item.value, code=row.reason.value, path=row.path,
                         missing_or_target=row.detail)
            for row in self.findings
        )


def decide(inventory: Inventory) -> Decision:
    """An empty tuple is an explicit absence proof; None means missing path evidence."""
    findings: list[Finding] = []
    if not inventory.complete:
        findings.append(Finding("<inventory>", Reason.UNRESOLVED, "reachable dispatch inventory"))
    for path in inventory.paths:
        operations = path.worker if path.exercised else path.static
        if operations is None:
            source = "worker" if path.exercised else "static"
            findings.append(Finding(path.path, Reason.UNRESOLVED, f"{source} target and context evidence"))
            continue
        for operation in operations:
            if not operation.target or operation.context is None:
                missing = "call target" if not operation.target else "execution context"
                findings.append(Finding(path.path, Reason.UNRESOLVED, missing))
            elif operation.context is Context.LOOP:
                findings.append(Finding(path.path, Reason.VIOLATION, operation.target))
    return Decision(inventory.item, tuple(findings))
