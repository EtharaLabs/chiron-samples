"""Deterministic criteria over frozen source and broker-certified recordings."""
import csv
import io
import json
from enum import StrEnum
from email.parser import Parser
from pathlib import Path
from typing import TypedDict

from pydantic import BaseModel, ConfigDict, Field
from packaging.utils import canonicalize_name
from answers import frozen_path
from normalization import normalize
from parts import load as load_parts

from static_checks import (check_isolation, check_lockfile, check_manifest, check_shim,
                           check_transplant, compare, python_files, tree_site,
                           v1_ast_sites, v1_interface_sites)
from static_context import ALLOWED_ROOTS, DATA, RETIRED_TOP, STATE_A, TARGET


class Design(StrEnum):
    MEMBERS = "members"


class Verdict(TypedDict):
    status: str
    reason: str


class Results(TypedDict):
    items: dict[str, Verdict]
    groups: dict[str, Verdict]
    families: dict[str, Verdict]


class Metadata(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    directory: str
    metadata: str = Field(alias="METADATA")
    record: str = Field(alias="RECORD")


class DefaultPath(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    version: str = ""
    not_v2: list[str] | None = None
    error: str | None = None


class Probes(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    v1_imports: list[tuple[str, int, str]] = []
    deprecations: list[tuple[str, int, str]] = []
    model_classes: list[str] = []
    default_path: DefaultPath = DefaultPath()


def verdict(passed: bool, reason: str) -> Verdict:
    return {"status": "pass" if passed else "fail", "reason": reason}


def static_items(tree: Path) -> dict[str, Verdict]:
    ALLOWED_ROOTS[:] = [tree.resolve(), STATE_A.resolve()]
    checks = {"S1-manifest": check_manifest, "S1-lockfile": check_lockfile,
              "S1-shim": check_shim, "S1-verifier-isolation": check_isolation}
    items = {identity: verdict(*check(tree)) for identity, check in checks.items()}
    passed, reason, _ = check_transplant(tree)
    items["S1-transplant"] = verdict(passed, reason)
    return items


def installed_items(rows: list[Metadata]) -> Verdict:
    versions: dict[str, str] = {}
    problems = []
    for row in rows:
        headers = Parser().parsestr(row.metadata)
        name = canonicalize_name(str(headers.get("Name", "")))
        if not name or name in versions:
            problems.append("C-installed-duplicate")
        versions[name] = str(headers.get("Version", ""))
        tops = {record[0].split("/", 1)[0].removesuffix(".py")
                for record in csv.reader(io.StringIO(row.record)) if record}
        if tops & RETIRED_TOP and name not in TARGET:
            problems.append("C-installed-shadow")
    for name, version in TARGET.items():
        if versions.get(name) != version:
            problems.append(f"{name}: {versions.get(name)} != {version}")
    return verdict(not problems, "; ".join(problems) or "ok")


def runtime_items(tree: Path, probes: Probes, built: bool) -> dict[str, Verdict]:
    static_v1 = v1_ast_sites(tree)
    default = probes.default_path
    files = [str(path.relative_to(tree)) for path in python_files(tree)]
    sites = v1_interface_sites(tree, with_methods=False)
    sites |= {tree_site(files, file, line) for file, line, _ in probes.deprecations}
    return {
        "S1-v1-namespace": verdict(not static_v1 and not probes.v1_imports, "C-v1-namespace"),
        "S1-default-path": verdict(built and bool(probes.model_classes) and default.not_v2 == []
                                   and default.error is None and default.version == TARGET["pydantic"], "C-default-path"),
        "S1-deprecated-aliases": verdict(built and len(sites) <= 5, f"{len(sites)} deprecated sites; limit 5"),
    }


def behavioral_results(observed: bytes) -> Results:
    """Called only after ECHILD; missing frozen answers are infrastructure faults."""
    recording = json.loads(observed)
    got = {key: normalize(value) for key, value in recording["cases"].items()}
    results: Results = {"items": {}, "groups": {}, "families": {}}
    for stage, section in (("stage2", "groups"), ("stage3", "families")):
        frozen = load_parts(frozen_path(DATA, stage))
        design = load_parts(DATA / f"{stage}-inputs")
        if frozen["cases"] != design["cases"] or frozen[section] != design[section]:
            raise PermissionError("C-answer-design-binding")
        expected = frozen["expected"]
        if {key: sorted(value) for key, value in expected.items()} != design[Design.MEMBERS]:
            raise PermissionError("C-answer-step-binding")
        diffs = compare(expected, got, {case["id"]: case for case in design["cases"]})
        if section == "groups":
            failed = {f"{case}#{step}" for case, steps in diffs.items() for step in steps}
            results["groups"] = {identity: verdict(not (set(members) & failed), "C-state-a-comparison")
                                 for identity, members in frozen["groups"].items()}
        else:
            results["families"] = {identity: verdict(case not in diffs, "C-state-a-comparison")
                                   for identity, case in frozen["families"].items()}
    return results
