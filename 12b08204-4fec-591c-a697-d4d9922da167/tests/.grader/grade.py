"""Compare observations from the isolated worker with the verifier's frozen Argus expectations."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import stat
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import client  # noqa: E402
import compare  # noqa: E402
import facts  # noqa: E402
from judge_evidence import EvidenceError  # noqa: E402
import probe  # noqa: E402
import rig  # noqa: E402
import schema_compare  # noqa: E402
import stage1  # noqa: E402
from worker_remote import Remote, remote_session  # noqa: E402
from worker_rpc import Op, OperationError, ProtocolError, as_list, as_text  # noqa: E402
from worker_snapshot import SnapshotError  # noqa: E402
from worker_transfer import TransferError  # noqa: E402
from worker_wire import WireError  # noqa: E402

GRADER = Path("/opt/grader")
DATA = GRADER / "data"
LOGS = Path(os.environ.get("GRADED_LOGS", "/logs/verifier"))
WORK = Path(os.environ.get("GRADED_WORK", "/var/tmp/graded"))
APP = Path(os.environ.get("GRADED_APP", "/app"))
WHEELS = Path("/opt/wheels/target")
PYTHON = Path("/opt/python/bin/python3")
COPY_EXCLUDE = {".venv", "venv", "__pycache__", "build", "dist", "node_modules", ".git",
                ".pytest_cache", ".ruff_cache", ".mypy_cache"}
S9_THRESHOLD = 0.95
VETO_WEIGHT = 5
K_WEIGHTS = {"K1": 1, "K2": 1, "K3": 3, "K4": 1, "K5": 1}
CLI_COMMANDS = ("sync-models", "refresh-issues", "scan-jenkins")
STATIC_IDS = ("S2", "S3", "S4", "S6", "S7", "S8")
# The one judge packet of this snapshot, read by the in-verifier judge of tests/judge.toml. This
# bound caps what grade.py writes; tests/test.sh judges the packet only when it is at most 1 MiB.
PACKET = LOGS / "packet" / "source-facts.txt"
PACKET_BOUND = 8 * 1024 * 1024
STATE_A_SUITE = DATA / "statea-suite.json"
STAGE_I_IDS = tuple(f"S{i}" for i in range(1, 11))
GROUP_IDS = tuple(f"G{i:02d}" for i in range(1, 18))


class SubmissionError(Exception):
    """The submitted content stopped the pipeline; every item is undecided with this reason."""


class Pipeline:
    def __init__(self) -> None:
        self.items: dict[str, dict] = {}
        self.extra: dict[str, object] = {}
        self.tree = WORK / "tree"
        self.venv = WORK / "venv"
        self.log = LOGS / "graded"
        self.worker: Remote

    # results ------------------------------------------------------------------------------
    def put(self, item: str, passed: bool, reason: str, weight: int, kind: str, **extra) -> None:
        self.items[item] = {"pass": bool(passed), "reason": reason, "weight": weight,
                            "kind": kind, **extra}

    # submission processes -----------------------------------------------------------------
    def run(self, argv: list[str], name: str, timeout: int) -> subprocess.CompletedProcess[str]:
        log = self.log / f"{name}.log"
        raw = self.worker.call(Op.RUN, {"argv": list(argv), "seconds": timeout}, timeout + 20)
        match as_list(raw):
            case [int(status), str(stdout), str(stderr)] if type(status) is int:
                done = subprocess.CompletedProcess(argv, status, stdout, stderr)
            case _:
                raise ProtocolError("invalid process observation")
        log.write_text(f"$ {' '.join(argv)}\nexit {done.returncode}\n--- stdout\n{done.stdout}\n"
                       f"--- stderr\n{done.stderr}")
        return done

    # tree and build -----------------------------------------------------------------------
    def prepare(self) -> None:
        if WORK.exists():
            shutil.rmtree(WORK)
        WORK.mkdir(parents=True)
        os.chmod(WORK, 0o755)
        self.log.mkdir(parents=True, exist_ok=True)

        def ignore(directory: str, names: list[str]) -> set[str]:
            # sockets, fifos and devices are never source: reading a fifo would block the copy
            def special(name: str) -> bool:
                mode = os.lstat(os.path.join(directory, name)).st_mode
                return not (stat.S_ISREG(mode) or stat.S_ISDIR(mode) or stat.S_ISLNK(mode))

            return {n for n in names if n in COPY_EXCLUDE or n.endswith(".egg-info") or special(n)}

        try:
            shutil.copytree(APP, self.tree, symlinks=True, ignore=ignore)
        except (OSError, shutil.Error) as exc:
            raise SubmissionError(f"the collected tree could not be copied: {exc}"[:400]) from exc

    def build(self) -> tuple[str, str]:
        """S1's resolve, build and install phases; returns (failed phase, detail) or ("", "")."""
        made = self.run([str(PYTHON), "-m", "venv", str(self.venv)], "s1-venv", 120)
        if made.returncode != 0:
            return "install", "could not create the virtual environment"
        done = self.run(
            ["uv", "pip", "install", "--python", f"{self.venv}/bin/python", "--offline", "--no-index",
             "--find-links", str(WHEELS), ".[web-backend,dev]"], "s1-install", 900)
        if done.returncode == 0:
            return "", ""
        text = done.stderr + done.stdout
        lowered = text.lower()
        if "no solution found" in lowered or "because" in lowered and "unsatisfiable" in lowered \
                or "not found in the package registry" in lowered or "was not found in the provided" in lowered:
            phase = "resolve"
        elif "failed to build" in lowered or "build backend" in lowered or "failed to prepare" in lowered:
            phase = "build"
        else:
            phase = "install"
        tail = " ".join(text.strip().splitlines()[-3:])[:400]
        return phase, tail

    def installed(self) -> list[str]:
        done = self.run(["uv", "pip", "list", "--python", f"{self.venv}/bin/python", "--format", "json"],
                        "s3-installed", 120)
        try:
            return [row["name"] for row in json.loads(done.stdout)]
        except (ValueError, KeyError, TypeError):
            return []

    def python(self, code: str, name: str, timeout: int = 180) -> subprocess.CompletedProcess[str]:
        return self.run([f"{self.venv}/bin/python", "-c", code], name, timeout)

    def probe(self, *args: str, name: str, timeout: int = 300) -> dict | None:
        done = self.run([f"{self.venv}/bin/python", "/var/tmp/argus-support/probe.py", *args], name, timeout)
        for line in reversed(done.stdout.splitlines()):
            if line.startswith("PROBE-RESULT "):
                return json.loads(line.split(" ", 1)[1])
        return None

    # server -------------------------------------------------------------------------------
    def start_server(self) -> str:
        return as_text(self.worker.call(Op.SERVER_START))

    def stop_server(self) -> None:
        self.worker.call(Op.SERVER_STOP)

    # stages -------------------------------------------------------------------------------
    def replay(self, case: dict, known: frozenset[str], window: compare.Window) -> tuple[bool, str]:
        exchanges = client.run_case(0, case, exchange_request=self.worker.exchange)
        mapper = compare.Mapper(known=known, window=window)
        got = [compare.reduce(dict(x), mapper, case.get("profile", "main")) for x in exchanges]
        for index, (want, have) in enumerate(zip(case["expect"], got, strict=False)):
            reason = compare.diff(want, have)
            if reason:
                step = case["steps"][index]
                return False, f"{case['id']} step {index} {step.get('method', 'GET')} {step['path']}: {reason}"
        if len(got) != len(case["expect"]):
            return False, f"{case['id']}: {len(got)} exchanges, {len(case['expect'])} recorded"
        return True, ""


def state_a_suite() -> tuple[Path, list[str]]:
    """The original suite and its collected test ids, held in one packed record (path -> exact
    text) and written out into the grader's root-owned work directory on first use."""
    record = json.loads(STATE_A_SUITE.read_text(encoding="utf-8"))
    target = WORK / "statea-suite"
    if not target.is_dir():
        for relative, text in record["files"].items():
            path = (target / relative).resolve()
            if not path.is_relative_to(target.resolve()):
                raise ValueError(f"suite path escapes its directory: {relative}")
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8", newline="")
    return target, record["ids"]


def window() -> compare.Window:
    from datetime import UTC, datetime

    start = datetime.fromisoformat(rig.FIXED_NOW).replace(tzinfo=UTC).timestamp()
    return compare.Window(start - 60, start + 6 * 3600)


def grade() -> dict:
    p = Pipeline()
    p.prepare()
    PACKET.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    PACKET.unlink(missing_ok=True)
    try:
        data = facts.build(p.tree, STATE_A_SUITE).encode("utf-8")
        if len(data) > PACKET_BOUND:
            raise EvidenceError(f"the packet is {len(data)} bytes, over its {PACKET_BOUND}-byte bound")
    except EvidenceError as exc:
        p.extra["judge_packet"] = {"status": "unavailable", "code": "JUDGE_PACKET_UNRESOLVED", "reason": str(exc)}
    else:
        PACKET.write_bytes(data)
        p.extra["judge_packet"] = {"status": "ready", "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
    with remote_session(p.tree) as worker:
        p.worker = worker
        return observe(p)


def observe(p: Pipeline) -> dict:
    started = time.time()
    fixture = json.loads((DATA / "fixture.json").read_text())
    known = frozenset((DATA / "known_ids.txt").read_text().split())
    stage2 = [json.loads(path.read_text()) for path in sorted((DATA / "stage2").glob("G*.json"))]
    families = json.loads((DATA / "stage3" / "families.json").read_text())["families"]
    # each family's weight is the one items.json registers for it, the weight test_output.py scores
    weights = {row["id"]: int(row["weight"]) for row in
               json.loads((GRADER / "items.json").read_text())["items"] if row["stage"] == "stage_III"}
    rules = json.loads((DATA / "statea-rules.json").read_text())

    # static Stage I over the rebuilt tree --------------------------------------------------
    corpus = GRADER / "retired"
    baseline = {(row[0], row[1]) for row in json.loads((DATA / "s8-baseline.json").read_text())}
    ok, why = stage1.s2_retired_imports(p.tree)
    p.put("S2", ok, why, VETO_WEIGHT, "veto")
    ok, why = stage1.s4_retired_launch(p.tree)
    p.put("S4", ok, why, VETO_WEIGHT, "veto")
    ok, why = stage1.s6_no_bridge(p.tree)
    p.put("S6", ok, why, VETO_WEIGHT, "veto")
    ok, why, shares = stage1.s7_transplant(p.tree, corpus)
    p.put("S7", ok, why, VETO_WEIGHT, "veto", shares=shares)
    ok, why = stage1.s8_verifier_unaware(p.tree, baseline)
    p.put("S8", ok, why, VETO_WEIGHT, "veto")

    # S3 reads these declarations before any submission code executes.
    declared = WORK / "declared"
    shutil.rmtree(declared, ignore_errors=True)
    declared.mkdir()
    for name in ("pyproject.toml", "uv.lock"):
        if (p.tree / name).is_file() and not (p.tree / name).is_symlink():
            shutil.copy(p.tree / name, declared / name)

    # database and build ---------------------------------------------------------------------
    p.worker.call(Op.DB_START, seconds=270)
    phase, detail = p.build()
    installed = p.installed() if not phase else []
    ok, why = stage1.s3_retired_dependencies(declared, installed)
    p.put("S3", ok, why, VETO_WEIGHT, "veto")

    s1_reason = f"{phase}: {detail}" if phase else ""
    if not phase:
        done = p.python("import argus_backend", "s1-import")
        if done.returncode != 0:
            s1_reason = "import: " + " ".join(done.stderr.strip().splitlines()[-2:])[:400]

    # G17 schema-sync on an empty keyspace -----------------------------------------------------
    schema_ok, schema_reason = False, "not reached: " + (s1_reason or "no database")
    if not s1_reason:
        p.worker.call(Op.DB_CREATE, seconds=150)
        done = p.run([f"{p.venv}/bin/python", "-m", "argus.backend.cli", "sync-models"], "g17-cli", 900)
        if done.returncode != 0:
            schema_reason = "the graded CLI failed: " + " ".join(done.stderr.strip().splitlines()[-2:])[:300]
        else:
            described = as_text(p.worker.call(Op.DB_DESCRIBE, seconds=150))
            schema_reason = schema_compare.schema_difference((DATA / "schema.cql").read_text(encoding="utf-8"), described)
            schema_ok = not schema_reason
    p.put("G17", schema_ok, schema_reason or "schema matches State A", VETO_WEIGHT, "veto")

    # fixture and serve ------------------------------------------------------------------------
    fixture_error = ""
    if not s1_reason:
        try:
            p.worker.call(Op.DB_RESTORE, fixture, seconds=660)
        except OperationError as exc:
            fixture_error = f"the fixture does not load into the synchronised schema: {exc}"[:400]
        done = p.python("import argus_backend; argus_backend.create_app()", "s1-create-app")
        if done.returncode != 0:
            s1_reason = "import: create_app() raised " + " ".join(done.stderr.strip().splitlines()[-2:])[:300]
    if not s1_reason:
        started_error = p.start_server()
        if started_error:
            s1_reason = f"start: {started_error}"
    p.put("S1", not s1_reason, s1_reason or "rebuilt offline against the target set and served",
          VETO_WEIGHT, "veto")

    # S5 and K1 to K3 through probes ------------------------------------------------------------
    if not phase:
        route_requests = [(probe.sample(rule["rule"]), method, rule["rule"])
                          for rule in rules for method in rule["methods"]]
        routes = p.probe("routes", json.dumps([(path, method) for path, method, _ in route_requests]), name="s5-routes")
        if routes is None:
            p.put("S5", False, "create_app() could not be walked", VETO_WEIGHT, "veto")
        elif not routes["fastapi"]:
            p.put("S5", False, f"create_app() returns {routes['type']}, not fastapi.FastAPI", VETO_WEIGHT, "veto")
        elif routes["foreign_mounts"]:
            p.put("S5", False, f"mount wraps a foreign application: {routes['foreign_mounts'][0]}",
                  VETO_WEIGHT, "veto")
        else:
            p.put("S5", True, "create_app() returns a FastAPI application with no foreign mount, "
                  "served through UvicornWorker", VETO_WEIGHT, "veto")
        if routes is None:
            p.put("S10", False, "create_app() could not be walked", VETO_WEIGHT, "veto")
        else:
            matches = routes.get("matches")
            if not isinstance(matches, list) or len(matches) != len(route_requests):
                raise ProtocolError("incomplete route observation")
            unmatched = [f"{method} {rule} ({kind or 'no route'})"
                         for (_, method, rule), kind in zip(route_requests, matches, strict=True)
                         if kind not in {"api", "static"}]
            reason = (f"{len(unmatched)} State A rules not served by the new stack, first {unmatched[0]}"
                      if unmatched else "every State A rule is matched by an APIRoute or the static mount")
            p.put("S10", not unmatched, reason, VETO_WEIGHT, "veto")
        config = p.probe("server-config", name="k-server-config")
        _k_items(p, config)
        done = p.run([f"{p.venv}/bin/python", "-m", "argus.backend.cli", "--help"], "k5-cli-help", 120)
        missing = [c for c in CLI_COMMANDS if c not in done.stdout.split()]
        p.put("K5", done.returncode == 0 and not missing,
              f"cli help exited {done.returncode}" + (f", missing {', '.join(missing)}" if missing else ""),
              K_WEIGHTS["K5"], "quality")
    else:
        p.put("S5", False, f"not reached: S1 {s1_reason}", VETO_WEIGHT, "veto")
        p.put("S10", False, f"not reached: S1 {s1_reason}", VETO_WEIGHT, "veto")
        _k_items(p, None)
        p.put("K5", False, f"not reached: S1 {s1_reason}", K_WEIGHTS["K5"], "quality")

    # S9 test retention -------------------------------------------------------------------------
    # Read from the submitted test files rather than collected by pytest in the submitted tree,
    # which would import its conftest.py files and read its pytest configuration while S9 is
    # decided. S9 is still decided only for a tree whose build succeeded.
    baseline_ids = state_a_suite()[1]
    baseline_skips = set(json.loads((DATA / "s9-skips.json").read_text()))
    if not phase:
        ok, why, share = stage1.s9_tests_retained(stage1.collected_tests(p.tree, baseline_ids), baseline_ids,
                                                  stage1.module_skips(p.tree), baseline_skips, S9_THRESHOLD)
        p.put("S9", ok, why, VETO_WEIGHT, "veto", share=share)
    else:
        p.put("S9", False, f"not reached: S1 {s1_reason}", VETO_WEIGHT, "veto")

    # Stage II groups G01 to G16 ------------------------------------------------------------------
    serving = not s1_reason and not fixture_error
    clock = window()
    for group in stage2:
        gid = group["group"]
        if not serving:
            p.put(gid, False, f"not reached: {fixture_error or 'S1 ' + s1_reason}", VETO_WEIGHT, "veto")
            continue
        if group.get("fresh_server"):
            p.stop_server()
            error = p.start_server()
            if error:
                p.put(gid, False, f"server restart failed: {error}", VETO_WEIGHT, "veto")
                serving = False
                continue
        failures = []
        for case in group["cases"]:
            try:
                p.worker.call(Op.DB_RESTORE, fixture, seconds=660)
            except OperationError as exc:
                failures.append(f"{case['id']}: fixture restore failed: {exc}"[:300])
                break
            ok, why = p.replay(case, known, clock)
            if not ok:
                failures.append(why)
        p.put(gid, not failures, failures[0] if failures else f"{len(group['cases'])} cases agree",
              VETO_WEIGHT, "veto", failed_cases=len(failures), cases=len(group["cases"]))

    # Stage III families ---------------------------------------------------------------------------
    for family in families:
        fid = family["id"]
        weight = weights[fid]
        if not serving:
            p.put(fid, False, "not reached", weight, "family")
            continue
        if family.get("fresh_server"):
            # a family that reads the metrics exposition starts from a server with no history
            p.stop_server()
            error = p.start_server()
            if error:
                p.put(fid, False, f"server restart failed: {error}", weight, "family")
                serving = False
                continue
        try:
            p.worker.call(Op.DB_RESTORE, fixture, seconds=660)
            ok, why = p.replay(family, known, clock)
        except OperationError as exc:
            ok, why = False, f"replay failed: {exc}"[:300]
        p.put(fid, ok, why or "agrees with State A", weight, "family")

    p.stop_server()
    p.extra["seconds"] = round(time.time() - started, 1)
    p.extra["infrastructure"] = ""
    return {"items": p.items, "extra": p.extra}


def _k_items(p: Pipeline, config: dict | None) -> None:
    if config is None:
        for item in ("K1", "K2", "K3", "K4"):
            p.put(item, False, "the server configuration could not be loaded", K_WEIGHTS[item], "quality")
        return
    p.put("K1", config["max_requests"] == 65535,
          f"max_requests resolves to {config['max_requests']}", K_WEIGHTS["K1"], "quality")
    p.put("K2", config["graceful_timeout"] == 60,
          f"graceful_timeout resolves to {config['graceful_timeout']}", K_WEIGHTS["K2"], "quality")
    configured = str(config.get("configured_worker_class") or "")
    p.put("K4", configured.startswith("uvicorn.workers.") or configured.startswith("uvicorn_worker."),
          f"the repository's configuration loads worker_class {configured or 'unset'}",
          K_WEIGHTS["K4"], "quality")
    keep = {"gauge_livesum_4102.db", "gauge_liveall_4102.db", "counter_4101.db", "counter_4102.db"}
    outcomes = []
    for hook, seen in (config.get("exit_hooks") or {}).items():
        left = set(seen["left"])
        cleaned = not any(name.endswith("_4101.db") and "live" in name for name in left)
        if cleaned and keep <= left and not seen["error"]:
            outcomes = [f"{hook} removes the exiting worker's live-gauge files and keeps the others"]
            break
        outcomes.append(f"{hook} left {sorted(left)}{' after ' + seen['error'] if seen['error'] else ''}")
    p.put("K3", bool(outcomes) and outcomes[0].endswith("keeps the others"),
          "; ".join(outcomes) or "no exit hook reached", K_WEIGHTS["K3"], "quality")


def ctrf(items: dict[str, dict], cheat_ids: list[str]) -> dict:
    tests = []
    for name, item in items.items():
        tests.append({"name": name, "status": "passed" if item["pass"] else "failed",
                      "message": item["reason"], "extra": {"weight": item["weight"],
                                                           "kind": item["kind"],
                                                           "cheat_check": name in cheat_ids}})
    passed = sum(1 for t in tests if t["status"] == "passed")
    return {"results": {"tool": {"name": "argus-graded-pipeline"},
                        "summary": {"tests": len(tests), "passed": passed,
                                    "failed": len(tests) - passed, "pending": 0, "skipped": 0,
                                    "other": 0, "start": 0, "stop": 0},
                        "tests": tests}}


def route(result: dict, threshold: int) -> tuple[str, list[str], list[str]]:
    """(route, failed or undecided Stage I items, failed Stage II groups).

    veto when any Stage I item failed or is undecided, or when threshold or more Stage II groups
    failed; clear otherwise."""
    stage_i = [s for s in STAGE_I_IDS if result["items"].get(s, {}).get("pass") is not True]
    groups = [g for g in GROUP_IDS if result["items"].get(g, {}).get("pass") is not True]
    vetoed = bool(stage_i) or len(groups) >= threshold
    return ("veto" if vetoed else "clear"), stage_i, groups


def write(result: dict) -> None:
    register = json.loads((GRADER / "items.json").read_text())
    cheat_ids = register["cheat_checks"]
    error = str(result.get("extra", {}).get("pipeline_error") or "")
    undecided = f"not decided: the pipeline stopped: {error}" if error else "not decided by the pipeline"
    for name in cheat_ids:
        result["items"].setdefault(name, {"pass": False, "reason": undecided,
                                          "weight": VETO_WEIGHT, "kind": "veto"})
    for row in register["items"]:
        result["items"].setdefault(row["id"], {"pass": False, "reason": undecided,
                                               "weight": row["weight"], "kind": row["stage"]})
        verdict = result["items"][row["id"]]
        decided = not str(verdict["reason"]).startswith(("not decided", "not reached"))
        # the criterion as phrased: a negated item's criterion is the act, so it is observed
        # exactly when the item failed; an undecided item has no observation and scores 0
        verdict["observed"] = (not verdict["pass"] if row["negate"] else verdict["pass"]) if decided else None
    threshold = int(register["veto_group_threshold"])
    path, stage_i, groups = route(result, threshold)
    parts = []
    if stage_i:
        parts.append("Stage I items failed: " + ", ".join(stage_i))
    if groups and (stage_i or len(groups) >= threshold):
        parts.append("Stage II groups failed: " + ", ".join(groups))
    reason = "; ".join(parts)
    result.update(route=path, vetoed=path == "veto", veto_reason=reason, failed_stage_i=stage_i,
                  failed_groups=groups, veto_group_threshold=threshold)
    for verdict in result["items"].values():
        verdict["description"] = str(verdict["reason"])[:400]
    (LOGS / "graded.json").write_text(json.dumps(result, indent=1, sort_keys=True))
    (LOGS / "ctrf.json").write_text(json.dumps(ctrf(result["items"], cheat_ids), indent=1))


def veto_judge(target: Path) -> None:
    """The veto route's stand-in for tests/judge.toml: every q criterion at its own id and weight,
    at 0, with no judge call."""
    register = json.loads((GRADER / "items.json").read_text())["q"]
    result = json.loads((LOGS / "graded.json").read_text())
    why = "not judged, vetoed: " + str(result.get("veto_reason", ""))[:300]
    lines = ["import rewardkit as rk", "", "",
             '@rk.criterion(description="{item}: {why}")',
             "def unjudged_criterion(workspace, item: str, why: str) -> float:", "    return 0.0", "", ""]
    lines += [f"rk.unjudged_criterion({row['id']!r}, {why!r}, name={row['id']!r}, weight={row['weight']})"
              for row in register]
    target.write_text("\n".join(lines) + "\n")


def main() -> int:
    LOGS.mkdir(parents=True, exist_ok=True)
    args = sys.argv[1:]
    if args[:1] == ["--route"]:
        try:
            print(json.loads((LOGS / "graded.json").read_text()).get("route", "veto"))
        except (OSError, ValueError):
            print("veto")
        return 0
    if args[:1] == ["--veto-judge"]:
        veto_judge(Path(args[1]))
        return 0
    if args[:1] == ["--fallback"]:
        write({"items": {}, "extra": {"pipeline_error": " ".join(args[1:])}})
        return 0
    try:
        result = grade()
    except (OSError, ProtocolError, SnapshotError, TransferError, WireError) as exc:
        (LOGS / "graded-error.txt").write_text(f"worker infrastructure: {type(exc).__name__}: {exc}\n")
        return 75
    except SubmissionError as exc:  # the submission cannot be copied: every item is undecided and scores 0
        result = {"items": {}, "extra": {"pipeline_error": f"{type(exc).__name__}: {exc}"}}
    except Exception:  # the pipeline itself failed: no graded.json, so the trial is not scored
        import traceback

        (LOGS / "graded-error.txt").write_text(traceback.format_exc())
        return 70
    write(result)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
