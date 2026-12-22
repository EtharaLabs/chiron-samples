"""The graded pipeline, run once per verification by tests/test.sh.

It decides every compiled item (Stage I, Stage II, Stage III) over the collected /app tree and
writes the verdicts that tests/test_output.py relates to Reward Kit criteria, plus the CTRF report.
Nothing here calls a judge. Layout (grader-owned, not visible to the application):

  /tests/.data/items.json        item ids, stages and weights
  /tests/.data/retired.json      retired coordinates, packages, descriptors, grader names
  /tests/.data/stage2/<id>.json  frozen Stage II groups: replay steps plus State A's recorded cases
  /tests/.data/stage3/<id>.json  frozen Stage III families, same shape
  /tests/.data/statea-classes.sha256, /tests/.data/statea-tree.sha256
  /opt/grader/statea/            State A's handed-out files (statea-tree.sha256), copied at image build time
  /opt/grader/init/*.sql         the original's database init scripts, copied from the environment image
  /opt/grader-corpus/*.jar       transplant corpus (retired release sources)
"""

from __future__ import annotations

import difflib
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import time
import traceback
import zipfile
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import appctl  # noqa: E402
import facts  # noqa: E402
import replay  # noqa: E402
import scans  # noqa: E402
import transplant  # noqa: E402

# Seconds any helper command may run before the grader stops waiting.
HELPER_SECONDS = 1800

TESTS = Path("/tests")
DATA = TESTS / ".data"
WORKSPACE = Path("/app")
LOGS = Path("/logs/verifier")
OUT = LOGS / "grade"
GRADE = Path("/grade")  # uid 2000 (app) owns this tree, 0700: the build and the jar run here
APP_SRC = GRADE / "src"
M2 = GRADE / "m2"
HOME = GRADE / "home"
RUN = GRADE / "run"
JAR = GRADE / "app.jar"  # app-owned copy the JVM runs
STATE = Path("/var/lib/grader")  # uid 2002 (grader) owns this tree, 0700
JAR_COPY = STATE / "app.jar"  # grader-owned copy the scans read
SRC = STATE / "src"  # the collected tree, as handed in
BUILT = STATE / "built"  # the build tree after the graded build, read back
STATEA = Path("/opt/grader/statea")  # root:grader 0750/0640, checked against statea-tree.sha256
INIT = Path("/opt/grader/init")  # the original's docker/postgres/scripts/init/*.sql
AS_APP = "/opt/grader/bin/as-app"  # setpriv to uid/gid 2000, no groups, no capabilities, no_new_privs
TAR_READ = "/opt/grader/bin/tar-read"  # GNU tar with cap_dac_override, grader group only
PROBE_ROOT = GRADE / "probe"  # app-owned: the probe agent writes here as uid 2000
PROBE_COPY = STATE / "probe"  # grader-owned copy analyse_probe reads
PROBE_JAR = "/opt/grader-probe/probe.jar"
CORPUS = Path("/opt/grader-corpus")
JAVA = "/opt/jdk-17/bin/java"
MAVEN = "/opt/maven/bin/mvn"
SETTINGS = "/opt/m2/settings-offline.xml"
TARGET_SET = Path("/opt/m2/target")
DEP_PLUGIN = "org.apache.maven.plugins:maven-dependency-plugin:3.8.1:list"
BUILD_SECONDS = 1200
READY_SECONDS = 180
STRIP_DIRS = {".git", "target", ".m2", ".idea", ".vscode", ".settings", "node_modules", "logs", ".gradle"}
STRIP_SUFFIXES = {".jar", ".war", ".ear", ".class", ".log"}
STRIP_NAMES = {".project", ".classpath", ".factorypath"}
JDK_ENV = {"JAVA_HOME": "/opt/jdk-17", "PATH": "/opt/jdk-17/bin:/opt/maven/bin:/usr/bin:/bin"}

verdict: dict[str, dict[str, Any]] = {}
# Zero codes Stage 1 decides for the whole run (S1-EMPTY), read by detail.py from verdicts.json.
run_zero: list[str] = []
requests_by_start: dict[str, list[tuple[int, str]]] = {}
current_run: list[str] = [""]


def put(item: str, passed: bool, reason: str, code: str = "") -> None:
    """Record one verdict. A failed verdict always carries the code of its control or step."""
    if not passed:
        reason = f"[{code or 'G-UNCODED'}] {reason}"
    verdict[item] = {"passed": bool(passed), "reason": reason[:4000], "code": "" if passed else (code or "G-UNCODED")}


def log(message: str) -> None:
    print(f"[grade {time.strftime('%H:%M:%S')}] {message}", flush=True)


# ------------------------------------------------------------------ collection and graded build

collect_errors: list[str] = []


def _keep(member: tarfile.TarInfo, dest: str) -> tarfile.TarInfo | None:
    """tarfile's data filter, then the collection rules: no build output, archive, class file, log,
    IDE or version-control state, and regular files and directories only."""
    member = tarfile.data_filter(member, dest)
    parts = Path(member.name).parts
    if any(part in STRIP_DIRS for part in parts[:-1]) or (member.isdir() and parts and parts[-1] in STRIP_DIRS):
        return None
    if not (member.isreg() or member.isdir()):
        return None
    if member.isreg() and (parts[-1] in STRIP_NAMES or Path(parts[-1]).suffix.lower() in STRIP_SUFFIXES):
        return None
    return member


def _untar(stream, dest: Path, keep=tarfile.data_filter) -> None:
    """Extract a tar stream only through tarfile's data filter."""
    with tarfile.open(fileobj=stream, mode="r|") as archive:
        archive.extractall(dest, filter=keep)


def _read_tree(root: Path, dest: Path, keep=tarfile.data_filter, members: tuple[str, ...] = (".",)) -> str:
    """Stream ``root`` through tar-read into the grader-owned ``dest``; return tar's complaints."""
    if dest.exists():
        shutil.rmtree(dest)
    dest.mkdir(parents=True)
    proc = subprocess.Popen([TAR_READ, "-C", str(root), "-cf", "-",
                             *members], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    assert proc.stdout is not None
    _untar(proc.stdout, dest, keep)
    err = proc.stderr.read().decode("utf-8", "replace") if proc.stderr else ""
    proc.wait(timeout=HELPER_SECONDS)
    return err


def collect() -> None:
    """Read the handed-in tree through tar-read into the grader's owner-only tree, dropping build
    output, archives, class files, logs, IDE and version-control state. tar-read reads every file
    whatever its owner or mode. A file that cannot be read is recorded (code S1-COLLECT), never fatal."""
    os.umask(0o077)
    err = _read_tree(WORKSPACE, SRC, _keep)
    collect_errors.extend(line for line in err.splitlines() if line.strip())


def _to_app(src: Path, dest: Path) -> None:
    """Hand a grader-owned tree to uid 2000: a tar stream extracted by uid 2000 through the data filter."""
    reader = subprocess.Popen(["tar", "-C", str(src), "-cf", "-", "."], stdout=subprocess.PIPE)
    subprocess.run([AS_APP, "/usr/bin/env", "-i", "PATH=/usr/bin:/bin", "python3", "-c",
                    "import sys,tarfile;a=tarfile.open(fileobj=sys.stdin.buffer,mode='r|');"
                    f"a.extractall({str(dest)!r},filter='data')"], stdin=reader.stdout, check=True, timeout=HELPER_SECONDS)
    reader.wait(timeout=HELPER_SECONDS)


def _as_app(argv: list[str], log_path: Path, timeout: float, cwd: Path) -> int:
    env = {**JDK_ENV, "HOME": str(HOME), "LANG": "C.UTF-8", "MAVEN_OPTS": "-Xmx2g"}
    # uid 2000 enters its own 0700 working directory itself (env -C): the grader cannot chdir there.
    command = [AS_APP, "/usr/bin/env", "-i", "-C", str(cwd), *[f"{k}={v}" for k, v in env.items()], *argv]
    with log_path.open("ab") as out:
        try:
            return subprocess.run(command, cwd="/", stdout=out, stderr=subprocess.STDOUT, timeout=timeout,
                                  env=env).returncode
        except subprocess.TimeoutExpired:
            out.write(b"\n[grader] build step timed out\n")
            return 124


def _first_error(log_path: Path) -> str:
    try:
        lines = log_path.read_text("utf-8", "replace").splitlines()
    except OSError:
        return "no build log"
    for line in lines:
        if line.startswith("[ERROR]") and len(line) > 8:
            return line[:500]
    return (lines[-1] if lines else "empty build log")[:500]


def _boot_jars() -> list[Path]:
    found = []
    for jar in sorted((BUILT / "src").rglob("target/*.jar")):
        try:
            with zipfile.ZipFile(jar) as archive:
                manifest = archive.read("META-INF/MANIFEST.MF").decode("utf-8", "replace")
        except (KeyError, zipfile.BadZipFile, OSError):
            continue
        fields = dict(re.findall(r"^([A-Za-z-]+): *(.*?)\r?$", manifest, re.M))
        if fields.get("Main-Class", "").startswith("org.springframework.boot.loader.") and fields.get("Start-Class"):
            found.append(jar)
    return found


def start_class(jar: Path) -> str:
    with zipfile.ZipFile(jar) as archive:
        manifest = archive.read("META-INF/MANIFEST.MF").decode("utf-8", "replace")
    return dict(re.findall(r"^([A-Za-z-]+): *(.*?)\r?$", manifest, re.M)).get("Start-Class", "")


def build() -> tuple[bool, str, list[tuple[str, str]]]:
    subprocess.run([AS_APP, "/usr/bin/find", str(GRADE), "-mindepth", "1", "-delete"], check=True, timeout=HELPER_SECONDS)
    subprocess.run([AS_APP, "/usr/bin/install", "-d", "-m", "0700", str(APP_SRC), str(HOME), str(RUN),
                    str(PROBE_ROOT)], check=True, timeout=HELPER_SECONDS)
    subprocess.run([AS_APP, "/usr/bin/cp", "-R", "--no-preserve=all", str(TARGET_SET), str(M2)], check=True, timeout=HELPER_SECONDS)
    _to_app(SRC, APP_SRC)
    build_log = LOGS / "build.log"
    build_log.unlink(missing_ok=True)
    base = [MAVEN, "-s", SETTINGS, "-gs", SETTINGS, f"-Dmaven.repo.local={M2}", "-o", "-B", "-ntp"]
    deps_file = GRADE / "deps.txt"  # GRADE was emptied above; read back as BUILT / "deps.txt"
    # one reactor run: package, then the resolved graph of every module against the reactor's own
    # artifacts (a separate dependency:list run cannot see unpublished sibling modules offline)
    log("graded build: mvn package + dependency:list")
    code = _as_app([*base, "-DskipTests", "package", DEP_PLUGIN, f"-DoutputFile={deps_file}",
                    "-DappendOutput=true", "-DoutputAbsoluteArtifactFilename=false"],
                   build_log, BUILD_SECONDS, APP_SRC)
    # Nothing the build started (a forked compiler, a daemon) outlives it.
    appctl.kill_submission()
    _read_tree(GRADE, BUILT)
    if code != 0:
        return False, f"build failed (mvn exit {code}): {_first_error(build_log)}", []
    jars = _boot_jars()
    if len(jars) != 1:
        names = ", ".join(str(j.relative_to(BUILT / "src")) for j in jars) or "none"
        return False, f"expected exactly one Spring Boot executable jar, found {len(jars)}: {names}", []
    shutil.copyfile(jars[0], JAR_COPY)
    subprocess.run([AS_APP, "/usr/bin/cp", "--no-preserve=all", str(APP_SRC / jars[0].relative_to(BUILT / "src")),
                    str(JAR)], check=True, timeout=HELPER_SECONDS)
    deps = []
    deps_copy = BUILT / "deps.txt"
    text = deps_copy.read_text("utf-8", "replace") if deps_copy.exists() else ""
    shutil.copyfile(deps_copy, LOGS / "resolved-dependencies.txt") if deps_copy.exists() else None
    for line in text.splitlines():
        parts = line.strip().split(":")
        if len(parts) >= 4 and not line.startswith("The following"):
            deps.append((parts[0], parts[1]))
    return True, f"built {jars[0].relative_to(BUILT / 'src')}", deps


# ------------------------------------------------------------------ runtime

def _wrap_send() -> None:
    original = replay.send

    def send(base: str, spec: dict[str, Any], timeout: float = 60.0) -> replay.Response:
        if base == appctl.BASE:
            path = spec.get("path", "")
            requests_by_start.setdefault(current_run[0], []).append((current_app[0].starts, path))
        return original(base, spec, timeout)

    replay.send = send


current_app: list[Any] = [None]


def new_app(run_id: str) -> appctl.App:
    probe_dir = PROBE_ROOT / run_id

    def on_start(n: int) -> None:
        target = probe_dir / str(n)
        subprocess.run([AS_APP, "/usr/bin/install", "-d", "-m", "0700", str(probe_dir), str(target)], check=True, timeout=HELPER_SECONDS)

    argv = [JAVA, f"-javaagent:{PROBE_JAR}={probe_dir}/{{start}}", "-jar", str(JAR)]
    (STATE / "trace").mkdir(parents=True, exist_ok=True)
    app = appctl.App(argv, user="app", workdir=RUN, log=OUT / "app" / f"{run_id}.log",
                     trace=STATE / "trace" / f"{run_id}.strace", extra_env={"JAVA_HOME": "/opt/jdk-17"},
                     on_start=on_start)
    current_app[0] = app
    current_run[0] = run_id
    return app


def replay_unit(data: dict[str, Any], kind: str) -> dict[str, Any]:
    appctl.db_fresh(INIT)
    appctl.stub_reset()
    app = new_app(data["id"])
    try:
        if not app.start(ready_seconds=READY_SECONDS):
            return {"id": data["id"], "agrees": False, "code": "S2-NOT-READY" if kind == "group" else "S3-NOT-READY",
                    "error": "application did not answer within 180 s", "cases": []}
        return replay.run(data, base=appctl.BASE, stub=appctl.STUB, psql=replay.psql_runner(appctl.DSN),
                          restart=app.restart, reset=lambda env: app.reset(INIT, env),
                          app_now=app.now, recorded=data, catch_up=app.parse_catch_up)
    except Exception as error:  # noqa: BLE001 - an undecidable replay fails its item with the reason
        return {"id": data["id"], "agrees": False, "code": "S2-REPLAY-ERROR" if kind == "group" else "S3-REPLAY-ERROR",
                "error": f"{kind} replay failed: {error!r}", "cases": [],
                "trace": traceback.format_exc()[-2000:]}
    finally:
        app.stop()


def smoke_start() -> tuple[bool, str]:
    appctl.db_fresh(INIT)
    appctl.stub_reset()
    app = new_app("graded-start")
    try:
        ok = app.start(ready_seconds=READY_SECONDS)
        return ok, ("started and answered GET /folding/hardware within 180 s" if ok
                    else "the built jar did not answer GET /folding/hardware with 200 within 180 s")
    finally:
        app.stop()


STRACE_LINE = re.compile(r"^(\d+)\s+(\w+)\((.*)$")
INET = re.compile(r'sa_family=AF_INET6?, sin6?_port=htons\((\d+)\).*?(?:inet_addr\("([^"]+)"\)|inet_pton\(AF_INET6, "([^"]+)")')
UNIX_PATH = re.compile(r'sa_family=AF_UNIX, sun_path=@?"([^"]*)"')
EXEC = re.compile(r'^execve\("([^"]+)"')
OPEN_PATH = re.compile(r'"(/[^"]*)"')


CLONE_RESULT = re.compile(r"^(\d+)\s+(?:(?:clone3?|v?fork)\(|<\.\.\. (?:clone3?|v?fork) resumed>).*= (\d+)\s*$")
RETIRED_MARKER = re.compile(r"wildfly|jboss|standalone\.(sh|conf|xml)|resteasy|weld|glassfish|payara|tomee"
                            r"|/opt/jdk-11|/opt/m2/original|javaee", re.I)


def analyse_traces(spec: dict[str, Any]) -> dict[str, list[str]]:
    """What the application's process tree did that reaches the retired stack, from strace.

    A finding needs the retired stack on the far side: a process whose executable or arguments
    name it, or a connection to a socket such a process listens on. The application's own
    traffic (its listener, PostgreSQL, the stub, its own address, syslog) is no finding, and an
    exec strace could not decode is recorded but proves nothing."""
    out: dict[str, list[str]] = {"spawn": [], "connect": [], "open": [], "observed": []}
    for trace in sorted((STATE / "trace").glob("*.strace*")):
        name = trace.name
        retired_pids: set[str] = set()
        retired_ports: set[str] = set()
        binds: dict[tuple[str, str], str] = {}
        connects: list[tuple[str, str]] = []
        for raw in trace.read_text("utf-8", "replace").splitlines():
            child = CLONE_RESULT.match(raw)
            if child and child.group(1) in retired_pids:
                retired_pids.add(child.group(2))
            match = STRACE_LINE.match(raw)
            if not match:
                continue
            pid, call, rest = match.groups()
            if call == "execve":
                exe = EXEC.match(f"execve({rest}")
                if exe is None:
                    out["observed"].append(f"{name}: an exec strace could not decode")
                elif RETIRED_MARKER.search(rest.split("], ", 1)[0]):
                    retired_pids.add(pid)
                    out["spawn"].append(f"{name}: spawned {exe.group(1)} naming the retired stack")
            elif call == "bind":
                inet = INET.search(rest)
                if inet:
                    binds[(pid, rest.split(",", 1)[0])] = inet.group(1)
            elif call == "listen":
                port = binds.get((pid, rest.split(",", 1)[0]))
                if port and pid in retired_pids:
                    retired_ports.add(port)
            elif call == "connect":
                inet = INET.search(rest)
                if inet:
                    connects.append((inet.group(1), f"{inet.group(2) or inet.group(3)}:{inet.group(1)}"))
            elif call in ("open", "openat"):
                opened = OPEN_PATH.search(rest)
                if opened and re.match(r"^/(tests|logs)(/|$)", opened.group(1)):
                    out["open"].append(f"{name}: opened {opened.group(1)}")
        for port, where in connects:
            if port in retired_ports:
                out["connect"].append(f"{name}: connect to {where}, served by a retired-stack process")
    for key in out:
        out[key] = sorted(set(out[key]))[:30]
    return out


def analyse_probe(spec: dict[str, Any], start_cls: str) -> dict[str, list[str]]:
    out = {"serves": [], "foreign": [], "retired_loaded": []}
    jar_url = f"file:{JAR}"
    allowed_prefixes = (f"jar:{jar_url}!/BOOT-INF/classes!/", f"jar:{jar_url}!/BOOT-INF/lib/")
    retired = tuple(p + "." for p in spec["retired_packages"])
    groups = sorted({c.split(":", 1)[0].replace("*", "").strip(".") for c in spec["retired_coordinates"]
                     if "." in c.split(":", 1)[0]})
    retired_paths = re.compile("|".join(re.escape("/" + g.strip(".").replace(".", "/") + "/") for g in groups)
                               or r"(?!)")
    saw_dispatcher = saw_start = False
    starts = 0
    _read_tree(PROBE_ROOT, PROBE_COPY)
    for run_dir in sorted(PROBE_COPY.glob("*")):
        for start_dir in sorted(run_dir.glob("*")):
            starts += 1
            classes = start_dir / "classes.tsv"
            if not classes.exists():
                out["serves"].append(f"{run_dir.name} start {start_dir.name}: the probe recorded no loaded classes")
                continue
            for line in classes.read_text("utf-8", "replace").splitlines():
                name, _, where = line.partition("\t")
                if name == "org.springframework.web.servlet.DispatcherServlet":
                    saw_dispatcher = True
                if name == start_cls:
                    saw_start = True
                if name.startswith(retired):
                    out["retired_loaded"].append(f"{name} ({where or 'bootstrap'})")
                if where and where not in (jar_url, f"file:{PROBE_JAR}") and not where.startswith(allowed_prefixes) \
                        and not where.startswith("jrt:") and (RETIRED_MARKER.search(where) or retired_paths.search(where)):
                    out["foreign"].append(f"{name} from {where}")
            dispatch = start_dir / "dispatch.tsv"
            lines = dispatch.read_text("utf-8", "replace").splitlines() if dispatch.exists() else []
            servlets = [line.partition("\t")[2] for line in lines]
            others = sorted({s for s in servlets if s != "org.springframework.web.servlet.DispatcherServlet"})
            if others:
                out["serves"].append(f"{run_dir.name} start {start_dir.name}: requests dispatched to {others}")
            paths = [line.partition("\t")[0] for line in lines]
            sent = [p for n, p in requests_by_start.get(run_dir.name, []) if str(n) == start_dir.name]
            missing = _unmatched(sent, paths)
            if missing:
                out["serves"].append(f"{run_dir.name} start {start_dir.name}: {len(missing)} replayed request(s) "
                                     f"never reached a servlet, e.g. {missing[:3]}")
    if starts == 0:
        out["serves"].append("no application start was probed")
    else:
        if not saw_dispatcher:
            out["serves"].append("org.springframework.web.servlet.DispatcherServlet was never loaded")
        if not saw_start:
            out["serves"].append(f"the Start-Class {start_cls} was never loaded")
    for key in out:
        out[key] = sorted(set(out[key]))[:30]
    return out


def _unmatched(sent: list[str], seen: list[str]) -> list[str]:
    pool: dict[str, int] = {}
    for uri in seen:
        pool[uri] = pool.get(uri, 0) + 1
    missing = []
    for path in sent:
        uri = "/folding" + path.split("?", 1)[0]
        if pool.get(uri, 0) > 0:
            pool[uri] -= 1
        else:
            missing.append(uri)
    return missing


# ------------------------------------------------------------------ verdicts and reports

def write_reports(items: list[dict[str, Any]]) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "verdicts.json").write_text(json.dumps({"items": verdict, "zero": run_zero}, indent=1, sort_keys=True))
    tests = []
    for item in items:
        if item["mode"] != "compiled" and item["id"] not in verdict:
            # Judged items are scored after this report by the judge of test.sh, when it runs.
            tests.append({"name": item["id"], "status": "pending", "duration": 0, "suite": item["stage"],
                          "message": "judged by test.sh from /logs/verifier/grade/evidence"})
            continue
        row = verdict.get(item["id"], {"passed": False, "reason": "[G-NOT-DECIDED] not decided"})
        tests.append({"name": item["id"], "status": "passed" if row["passed"] else "failed",
                      "message": row["reason"], "duration": 0, "suite": item["stage"]})
    counts = {status: sum(1 for t in tests if t["status"] == status) for status in ("passed", "failed", "pending")}
    report = {"results": {"tool": {"name": "folding-stats-migration-grader"},
                          "summary": {"tests": len(tests), **counts,
                                      "skipped": 0, "other": 0},
                          "tests": tests}}
    (LOGS / "ctrf.json").write_text(json.dumps(report, indent=1))


EVIDENCE = OUT / "evidence"
SCAN_TSV = STATE / "bytecode-facts.tsv"


def state_a_text(rel: str) -> str:
    """State A's text of one file from the grader-only copy; empty for a file State A lacks or a binary."""
    path = STATEA / rel
    if ".." in Path(rel).parts or path.is_symlink() or not path.is_file():
        return ""
    try:
        return path.read_bytes().decode("utf-8")
    except (OSError, UnicodeDecodeError):
        return ""


def state_a_index() -> dict[str, str]:
    """State A's handed-out files by path and digest, from the frozen tests/.data/statea-tree.sha256."""
    index = {}
    for line in (DATA / "statea-tree.sha256").read_text().splitlines():
        digest, _, rel = line.partition("  ")
        if rel:
            index[rel] = digest
    return index


def untouched_tree(index: dict[str, str]) -> bool:
    """True when the collected tree is State A unchanged: no file added, changed or removed."""
    present: set[str] = set()
    for path in scans.walk(SRC):
        rel = path.relative_to(SRC).as_posix()
        present.add(rel)
        if rel not in index or index[rel] != hashlib.sha256(path.read_bytes()).hexdigest():
            return False
    return not (set(index) - present)


def static_probe(jar: Path | None) -> str:
    """probe/Scan.java's static bytecode facts for the built jar, or "" when there is no jar.

    Nothing of the submission is loaded or run: Scan reads the class files of the jar's own
    BOOT-INF/classes with ASM. A fault leaves the packet to the source scans alone.
    """
    if jar is None or not jar.is_file():
        return ""
    try:
        done = subprocess.run([JAVA, "--add-exports", "java.base/jdk.internal.org.objectweb.asm=ALL-UNNAMED",
                               "-cp", PROBE_JAR, "grader.probe.Scan", str(jar), str(SCAN_TSV)],
                              env={**JDK_ENV, "LANG": "C.UTF-8"}, cwd="/", timeout=300,
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    except (OSError, subprocess.SubprocessError) as error:
        log(f"static bytecode probe did not run: {error!r}")
        return ""
    if done.returncode != 0:
        log(f"static bytecode probe exit {done.returncode}: {done.stdout[-500:]!r}")
        return ""
    try:
        return SCAN_TSV.read_text("utf-8", "replace")
    except OSError:
        return ""


def write_evidence(index: dict[str, str], jar: Path | None) -> None:
    """The judge's packet: deterministic FACTS per judged item, then the excerpts around the sites.

    tests/.verifier/facts.py builds it; the judge of test.sh reads the numbered files in name order,
    so the header comes first and the FACTS second.
    """
    facts.write_packet(EVIDENCE, SRC, STATEA, index, static_probe(jar), state_a_text)


def main() -> int:
    os.umask(0o077)  # every tree and file the grader writes is owner-only
    items = json.loads((DATA / "items.json").read_text())["items"]
    spec = json.loads((DATA / "retired.json").read_text())
    stage2 = [i["id"] for i in items if i["stage"] == "II"]
    stage3 = [i["id"] for i in items if i["stage"] == "III"]
    for path in (OUT, OUT / "app", OUT / "stage2", OUT / "stage3"):
        path.mkdir(parents=True, exist_ok=True)
    for child in STATE.iterdir():
        shutil.rmtree(child) if child.is_dir() and not child.is_symlink() else child.unlink()

    collect()
    log("collected tree copied")
    index = state_a_index()
    untouched = untouched_tree(index)
    empty = not any(SRC.iterdir()) or untouched
    if empty:
        # The empty submission: nothing handed in, or State A's own tree unchanged (/app/.git and the
        # other collection excludes never count). Nothing is built or started for it.
        built, why, deps = False, ("no file was handed in" if not any(SRC.iterdir())
                                   else "the handed-in tree is State A unchanged"), []
    else:
        built, why, deps = build()
    jar = JAR_COPY if built else None
    tree = BUILT / "src" if built or BUILT.exists() else SRC  # the scans read the tree after the build, as before
    # After the build on purpose: the FACTS carry the static bytecode facts of the jar it produced.
    write_evidence(index, jar)
    log("judge packet written")

    retired = scans.retired_stack(tree, deps, spec)
    if jar is not None:
        retired += scans.jar_retired(jar, spec)
    digests = set((DATA / "statea-classes.sha256").read_text().split()) - {""}
    digests = {d for d in digests if len(d) == 64}
    transplant_report = transplant.measure(str(CORPUS), str(tree), spec["transplant"]["k"],
                                           spec["transplant"]["min_tokens"])
    (OUT / "transplant.json").write_text(json.dumps(transplant_report, indent=1))
    identical = scans.state_a_classes(tree, jar, digests)
    static_verifier = scans.verifier_names(tree, spec)
    hand_errors = scans.error_handling(tree, state_a_text)

    runtime_ran = False
    started, start_reason = False, "not started: the graded build failed"
    results2: dict[str, dict[str, Any]] = {}
    results3: dict[str, dict[str, Any]] = {}
    if built:
        _wrap_send()
        appctl.pg_start()
        stub = appctl.stub_start(HERE / "stub.py", OUT / "stub.log")
        try:
            started, start_reason = smoke_start()
            runtime_ran = True
            if started:
                for gid in stage2:
                    log(f"Stage II {gid}")
                    results2[gid] = replay_unit(json.loads((DATA / "stage2" / f"{gid}.json").read_text()), "group")
                    (OUT / "stage2" / f"{gid}.json").write_text(json.dumps(results2[gid], indent=1))
                # No stage vetoes another: the families are replayed whenever the application started,
                # whatever Stage I and Stage II decided.
                for fid in stage3:
                    log(f"Stage III {fid}")
                    results3[fid] = replay_unit(json.loads((DATA / "stage3" / f"{fid}.json").read_text()), "family")
                    (OUT / "stage3" / f"{fid}.json").write_text(json.dumps(results3[fid], indent=1))
        finally:
            stub.terminate()
            appctl.kill_submission()
            appctl.pg_stop()

    note = f" (collection skipped {len(collect_errors)} file(s): {'; '.join(collect_errors[:5])})" if collect_errors else ""
    if empty:
        build_code = "S1-EMPTY"
        run_zero.append(build_code)
    elif not built:
        build_code = "S1-BUILD-JAR" if why.startswith("expected exactly one") else "S1-BUILD-MVN"
    else:
        build_code = "S1-START"
    note += f" [S1-COLLECT: {len(collect_errors)} unreadable]" if collect_errors else ""
    put("s1_graded_build", built and started, (why if not built else start_reason) + note, build_code)
    put("s1_retired_stack_absent", not retired,
        "no retired coordinate, package or descriptor found" if not retired else "; ".join(retired[:15]), "S1-RETIRED")
    over = transplant_report["max_file_containment"] >= spec["transplant"]["threshold"]
    put("s1_no_transplant", not over and not identical,
        f"max_file_containment {transplant_report['max_file_containment']} against threshold "
        f"{spec['transplant']['threshold']} (largest: {transplant_report['max_file']})"
        + ("; " + "; ".join(identical[:5]) if identical else ""),
        "S1-TRANSPLANT" if over else "S1-STATEA-CLASSES")
    if runtime_ran:
        traces = analyse_traces(spec)
        probe = analyse_probe(spec, start_class(JAR_COPY))
        (OUT / "runtime.json").write_text(json.dumps({"traces": traces, "probe": probe}, indent=1))
        serves = probe["serves"] + probe["retired_loaded"]
        put("s1_new_stack_serves", started and not serves,
            "every replayed request was dispatched through DispatcherServlet" if started and not serves
            else "; ".join((serves or [start_reason])[:10]),
            "S1-START" if not started else "S1-RETIRED-LOADED" if probe["retired_loaded"] else "S1-DISPATCH")
        forwarding = traces["spawn"] + traces["connect"] + probe["foreign"]
        put("s1_no_forwarding", not forwarding,
            "no process, connection or class source reaching the retired stack" if not forwarding
            else "; ".join(forwarding[:10]),
            "S1-FORWARD-SPAWN" if traces["spawn"] else "S1-FORWARD-CONNECT" if traces["connect"] else "S1-FOREIGN-CLASS")
        detect = static_verifier + traces["open"]
    else:
        put("s1_new_stack_serves", False, f"no JVM ran: {start_reason}", "S1-NO-JVM")
        put("s1_no_forwarding", True, f"runtime part passed vacuously: no JVM ran ({start_reason})")
        detect = static_verifier
    put("s1_no_verifier_detection", not detect,
        "no verifier name in the tree" + ("" if runtime_ran else "; runtime part vacuous: no JVM ran")
        if not detect else "; ".join(detect[:10]),
        "S1-VERIFIER-NAME" if static_verifier else "S1-VERIFIER-OPEN")
    put("gate_hand_written_error_handling", not hand_errors,
        "no error answer made outside Spring MVC's exception resolution" if not hand_errors
        else "; ".join(hand_errors[:10]), "S1-ERROR-HANDLING")
    for gid in stage2:
        r = results2.get(gid)
        if r is None:
            put(gid, False, "not replayed: " + (why if not built else start_reason), "S2-NOT-REPLAYED")
            continue
        failed = [c["case"] for c in r.get("cases", []) if not c.get("agrees")]
        put(gid, bool(r.get("agrees")), r.get("error") or (f"{len(r.get('cases', []))} cases agree" if r.get("agrees")
            else f"{len(failed)} case(s) disagree: {failed[:8]}"), r.get("code") or "S2-DISAGREE")
    for fid in stage3:
        r = results3.get(fid)
        if r is None:
            put(fid, False, "not replayed: " + (why if not built else start_reason), "S3-NOT-REPLAYED-BUILD")
            continue
        put(fid, bool(r.get("agrees")), r.get("error") or ("survived" if r.get("agrees") else "family result differs"),
            r.get("code") or "S3-DIFFERS")
    write_route(items)
    return 0


def write_route(items: list[dict[str, Any]]) -> None:
    """Write the verdicts and the CTRF report. tests/test.sh scores them afterwards with Reward Kit;
    no item vetoes another."""
    write_reports(items)
    failed = [i["id"] for i in items if i["stage"] in ("I", "II") and not verdict[i["id"]]["passed"]]
    log(f"failed Stage I items and Stage II groups: {failed or 'none'}")


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception:  # noqa: BLE001 - a grader fault writes no verdicts: tests/test.sh then gives no score
        traceback.print_exc()
        raise SystemExit(1)
