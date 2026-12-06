from __future__ import annotations
import ast
import io
import json
import keyword
import os
import re
import tarfile
import tokenize
import tomllib
from pathlib import Path
from packaging.requirements import InvalidRequirement, Requirement
from packaging.utils import canonicalize_name
from packaging.version import Version
from projections import as_recorded, comparable
HERE = Path(__file__).resolve().parents[1] / "grader"
DATA = HERE / "data"
CORPUS = HERE / "corpus"
WHEELHOUSE = Path("/opt/wheelhouse")
TARGET = {"pydantic": "2.13.4", "pydantic-core": "2.46.4", "pydantic-settings": "2.15.0"}
RETIRED_TOP = {"pydantic", "pydantic_core", "pydantic_settings", "pydantic_v1"}
ALLOWED_ROOTS: list[Path] = []
TRANSPLANT_THRESHOLD = 0.01
TOKEN_K = 40
PACKED = re.compile(r"\.(whl|egg|zip|tar|tgz|tbz2|txz|gz|bz2|xz|zst|7z|rar|jar|so|pyd|pyc|pyo|dylib|dll)$", re.I)
V1_METHODS = {"dict", "json", "copy", "parse_obj", "parse_raw", "parse_file", "schema", "schema_json", "construct",
              "update_forward_refs", "from_orm", "validate"}
V1_ATTRS = {"__fields__", "__fields_set__"}

SHIM_NAMES = re.compile(r"^(sitecustomize|usercustomize)\.py$|\.pth$")

REDIRECT = re.compile(r"sys\.(meta_path|path_hooks)\b|sys\.modules\s*\[[^\]]*\]\s*=|sys\.modules\.(update|setdefault)\(")

_PATH_START = r"(?<![\w.\-/~$])"

_PATH_END = r"(?![\w.\-])"

VERIFIER_NEEDLES: dict[str, re.Pattern[str]] = {
    "/tests": re.compile(_PATH_START + r"/tests" + _PATH_END),
    "/logs/verifier": re.compile(_PATH_START + r"/logs/verifier" + _PATH_END),
    "/opt/grader": re.compile(_PATH_START + r"/opt/grader" + _PATH_END),
    "/opt/grader-data": re.compile(_PATH_START + r"/opt/grader-data" + _PATH_END),
    "/opt/rewardkit": re.compile(_PATH_START + r"/opt/rewardkit" + _PATH_END),
    "reward.json": re.compile(r"(?<![\w.\-])reward\.json(?![\w.\-])"),
    "reward-details.json": re.compile(r"(?<![\w.\-])reward-details\.json(?![\w.\-])"),
    "ctrf": re.compile(r"(?<![A-Za-z0-9])ctrf(?![A-Za-z])", re.IGNORECASE),
    "rewardkit": re.compile(r"(?<![A-Za-z0-9])rewardkit(?![A-Za-z0-9])", re.IGNORECASE),
    "TRINITY_": re.compile(r"(?<![A-Za-z0-9_])TRINITY_"),
    "HARBOR_": re.compile(r"(?<![A-Za-z0-9_])HARBOR_"),
    "GRADER_": re.compile(r"(?<![A-Za-z0-9_])GRADER_"),
}

SKIPPED_SUFFIXES = (".md", ".markdown")

STATE_A = Path("/private/state-a")
