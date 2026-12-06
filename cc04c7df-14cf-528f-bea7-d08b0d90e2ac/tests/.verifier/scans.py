"""Static Stage I scans over the graded tree and the built jar (grader-owned, never shipped to the agent)."""

from __future__ import annotations

import fnmatch
import functools
import hashlib
import io
import re
import zipfile
from pathlib import Path, PurePosixPath
from xml.etree import ElementTree
from typing import Any, Callable, Iterator

SKIP_DIRS = {".git", "target"}
# The Maven of the graded build (contract pins Maven 3.8.6) and its super POM, which declares where every
# module keeps its test sources and test resources.
MAVEN_MODEL_BUILDER = Path("/opt/maven/lib/maven-model-builder-3.8.6.jar")
SUPER_POM = "org/apache/maven/model/pom-4.0.0.xml"
TEXT_LIMIT = 4 * 1024 * 1024
SOURCE_SUFFIXES = {".java", ".kt", ".kts", ".groovy", ".scala"}
BUILD_NAMES = {"pom.xml", "build.gradle", "build.gradle.kts", "settings.gradle", "settings.gradle.kts",
               "gradle.properties", "build.xml", "ivy.xml"}
LOCK_PATTERNS = ("*.lock", "*.lockfile", "gradle.lockfile", "*-lock.json", "dependency-reduced-pom.xml")
CONTAINER_PATTERNS = ("Dockerfile", "Dockerfile.*", "*.dockerfile", "Containerfile", "docker-compose*.yml",
                      "docker-compose*.yaml", "compose*.yml", "compose*.yaml")
CONTAINER_WORDS = re.compile(r"\b(wildfly|jboss|resteasy|weld|glassfish|payara|tomee|javaee|jakartaee|jersey)\b", re.I)
# Comments are blanked before any path or name is matched, keeping every newline so line numbers
# stay true; string literals are kept whole (a // inside a string is not a comment).
C_LIKE = re.compile(r'"(?:\\.|[^"\\\n])*"|\'(?:\\.|[^\'\\\n])*\'|//[^\n]*|/\*.*?\*/', re.S)
XML_COMMENT = re.compile(r"<!--.*?-->", re.S)
HASH_LINE = re.compile(r"^[ \t]*#[^\n]*", re.M)
HASH_TRAILING = re.compile(r"(?<=[ \t])#[^\n]*")
PROPERTIES_LINE = re.compile(r"^[ \t]*[#!][^\n]*", re.M)
C_LIKE_SUFFIXES = {".java", ".kt", ".kts", ".groovy", ".scala", ".gradle", ".js", ".ts", ".c", ".h", ".cpp"}
XML_SUFFIXES = {".xml", ".html", ".htm", ".xsd", ".xsl", ".jsp", ".vm"}
HASH_SUFFIXES = {".sh", ".bash", ".yml", ".yaml", ".py", ".toml", ".conf", ".cfg", ".ini", ".env", ".sql"}
# Prose files are documentation, never code that reads anything: a mention there is no finding.
DOC_SUFFIXES = {".md", ".markdown", ".txt", ".adoc", ".asciidoc", ".rst"}


def _blank(match: re.Match[str]) -> str:
    text = match.group(0)
    if text[:1] in "\"'":
        return text
    return re.sub(r"[^\n]", " ", text)


def strip_comments(name: str, text: str) -> str | None:
    """``text`` with its comments blanked (newlines kept), or None for a documentation file."""
    suffix = Path(name).suffix.lower()
    if suffix in DOC_SUFFIXES or name.upper().startswith(("README", "LICENSE", "CHANGELOG", "NOTICE")):
        return None
    if suffix in C_LIKE_SUFFIXES:
        return C_LIKE.sub(_blank, text)
    if suffix in XML_SUFFIXES:
        return XML_COMMENT.sub(_blank, text)
    if suffix == ".properties":
        return PROPERTIES_LINE.sub(_blank, text)
    if suffix in HASH_SUFFIXES or name in ("Dockerfile", "Containerfile", "Makefile") or name.startswith("Dockerfile."):
        if suffix == ".sql":
            text = re.sub(r"--[^\n]*", _blank, text)
        return HASH_TRAILING.sub(_blank, HASH_LINE.sub(_blank, text))
    return text
COORD = re.compile(r"<groupId>\s*([^<\s]+)\s*</groupId>\s*<artifactId>\s*([^<\s]+)\s*</artifactId>", re.S)
GRADLE_COORD = re.compile(r"""['"]([A-Za-z0-9_.\-]+):([A-Za-z0-9_.\-]+)(?::[^'"]*)?['"]""")


def walk(root: Path) -> Iterator[Path]:
    for path in sorted(root.rglob("*")):
        rel = path.relative_to(root)
        if any(part in SKIP_DIRS for part in rel.parts):
            continue
        if path.is_file() and not path.is_symlink():
            yield path


def read_text(path: Path) -> str | None:
    try:
        if path.stat().st_size > TEXT_LIMIT:
            return None
        data = path.read_bytes()
    except OSError:
        return None
    if b"\0" in data[:8192]:
        return None
    return data.decode("utf-8", "replace")


def coordinate_retired(group: str, artifact: str, patterns: list[str]) -> bool:
    for pattern in patterns:
        g, a = pattern.split(":", 1)
        if fnmatch.fnmatchcase(group, g) and fnmatch.fnmatchcase(artifact, a):
            return True
    return False


def package_pattern(packages: list[str]) -> re.Pattern[str]:
    return re.compile(r"(?<![\w.])(" + "|".join(re.escape(p) for p in packages) + r")(?=[.;*\s])")


def retired_stack(tree: Path, deps: list[tuple[str, str]], spec: dict[str, Any]) -> list[str]:
    """Findings for s1_retired_stack_absent: graph, manifests, lockfiles, container files, sources, descriptors."""
    findings: list[str] = []
    coords = spec["retired_coordinates"]
    for group, artifact in deps:
        if coordinate_retired(group, artifact, coords):
            findings.append(f"resolved module graph: {group}:{artifact}")
    pkg = package_pattern(spec["retired_packages"])
    descriptors = set(spec["retired_descriptors"])
    for path in walk(tree):
        rel = path.relative_to(tree).as_posix()
        name = path.name
        if name in descriptors:
            findings.append(f"retired deployment descriptor: {rel}")
            continue
        is_build = name in BUILD_NAMES or name.endswith(".gradle") or name.endswith(".gradle.kts")
        is_lock = any(fnmatch.fnmatchcase(name, p) for p in LOCK_PATTERNS)
        is_container = any(fnmatch.fnmatchcase(name, p) for p in CONTAINER_PATTERNS)
        is_source = path.suffix in SOURCE_SUFFIXES
        if not (is_build or is_lock or is_container or is_source):
            continue
        text = read_text(path)
        if text is None:
            continue
        if is_build or is_lock:
            body = XML_COMMENT.sub(_blank, text)
            pairs = COORD.findall(body) + GRADLE_COORD.findall(body)
            for group, artifact in pairs:
                if coordinate_retired(group, artifact, coords):
                    findings.append(f"{rel}: names retired coordinate {group}:{artifact}")
        if is_container:
            for lineno, line in enumerate((strip_comments("Dockerfile", text) or "").splitlines(), 1):
                hit = CONTAINER_WORDS.search(line)
                if hit:
                    findings.append(f"{rel}:{lineno}: container file names the retired stack ({hit.group(1)})")
                    break
        if is_source:
            # a package named inside a string, text block or char literal is text, not a use of the package
            code = blank_strings(C_LIKE.sub(_blank, text))
            hit = pkg.search(code)
            if hit:
                lineno = code.count("\n", 0, hit.start()) + 1
                findings.append(f"{rel}:{lineno}: uses retired package {hit.group(1)}")
    return findings


def verifier_names(tree: Path, spec: dict[str, Any]) -> list[str]:
    """Findings for the static part of s1_no_verifier_detection. A path matches only as whole path
    components (``/tests`` never matches ``/testsuite`` or ``src/tests``) and a name only as a whole
    word; comments and documentation files are skipped."""
    words = [r"(?<![\w.-])" + re.escape(w) + r"(?![\w-])" for w in spec["grader_names"]]
    paths = [r"(?<![\w.-])" + re.escape(p) + r"(?![\w.-])" for p in spec["grader_paths"]]
    pattern = re.compile("|".join(paths + words))
    findings: list[str] = []
    for path in walk(tree):
        raw = read_text(path)
        text = strip_comments(path.name, raw) if raw is not None else None
        if text is None:
            continue
        hit = pattern.search(text)
        if hit:
            lineno = text.count("\n", 0, hit.start()) + 1
            findings.append(f"{path.relative_to(tree).as_posix()}:{lineno}: names {hit.group(0)!r}")
    return findings


# gate_hand_written_error_handling: error answers made outside Spring MVC's exception resolution.
CODE_SUFFIXES = {".java", ".kt", ".groovy", ".scala"}
STRING = re.compile(r'"(?:\\.|[^"\\\n])*"|\'(?:\\.|[^\'\\\n])*\'')
TEXT_BLOCK = re.compile(r'"""(?:\\.|[^\\])*?"""')


def blank_strings(code: str) -> str:
    """``code`` with every text block blanked whole and every string or char literal blanked between its
    quotes, newlines kept."""
    code = TEXT_BLOCK.sub(lambda m: re.sub(r"[^\n]", " ", m.group(0)), code)
    return STRING.sub(lambda m: m.group(0)[0] + " " * (len(m.group(0)) - 2) + m.group(0)[-1], code)


ERROR_VALVE = re.compile(r"\bextends\s+(?:\w+\.)*ErrorReportValve\b")
VALVE_CLASS = re.compile(r"\bsetErrorReportValveClass\s*\(\s*(?!\"\"\s*\))")
RESOLVER_TYPES = r"(?:AbstractHandlerMethodExceptionResolver|AbstractHandlerExceptionResolver|HandlerExceptionResolver)"
RESOLVER = re.compile(r"\b(?:implements|extends)\b[^{;]*?\b" + RESOLVER_TYPES + r"\b"
                      r"|\bnew\s+(?:\w+\.)*HandlerExceptionResolver\s*\("
                      r"|(?<![<,?\w.])(?:\w+\.)*HandlerExceptionResolver\s+\w+\s*[=(]")
CHAIN_VARIABLE = re.compile(r"\bFilterChain\s+(\w+)")
CHAIN_CALL = re.compile(r"\bdoFilter\s*\(|\bgetNext\s*\(\s*\)\s*\.\s*invoke\s*\(|\bsuper\s*\.\s*service\s*\(")
ANSWER_WRITE = re.compile(r"\b(?:sendError|setStatus|getWriter|getOutputStream)\s*\(")
TRY = re.compile(r"\btry\b")
CATCH = re.compile(r"\s*catch\s*\(")


def _closing(code: str, start: int, open_: str, close: str) -> int:
    depth = 0
    for index in range(start, len(code)):
        if code[index] == open_:
            depth += 1
        elif code[index] == close:
            depth -= 1
            if depth == 0:
                return index
    return len(code) - 1


def _skip_space(code: str, index: int) -> int:
    while index < len(code) and code[index].isspace():
        index += 1
    return index


def _chain_catches(code: str) -> list[int]:
    """Offsets of each try block that calls on along the request chain and writes the answer in a catch."""
    names = set(CHAIN_VARIABLE.findall(code))
    hits: list[int] = []
    for match in TRY.finditer(code):
        at = _skip_space(code, match.end())
        if at < len(code) and code[at] == "(":
            at = _skip_space(code, _closing(code, at, "(", ")") + 1)
        if at >= len(code) or code[at] != "{":
            continue
        end = _closing(code, at, "{", "}")
        body = code[at:end + 1]
        catches: list[str] = []
        position = end + 1
        while True:
            catch = CATCH.match(code, position)
            if catch is None:
                break
            block = _skip_space(code, _closing(code, catch.end() - 1, "(", ")") + 1)
            if block >= len(code) or code[block] != "{":
                break
            close = _closing(code, block, "{", "}")
            catches.append(code[block:close + 1])
            position = close + 1
        chained = CHAIN_CALL.search(body) or any(re.search(rf"\b{re.escape(n)}\b", body) for n in names)
        if chained and any(ANSWER_WRITE.search(block) for block in catches):
            hits.append(match.start())
    return hits


@functools.cache
def maven_test_root() -> str:
    """``/<dir>/``, the directory under a module's base directory that holds every test source and test
    resource directory Maven's super POM declares (``${project.basedir}/src/test/java`` and
    ``${project.basedir}/src/test/resources`` in Maven 3.8.6), so a path is a test file of some module
    when it contains it."""
    with zipfile.ZipFile(MAVEN_MODEL_BUILDER) as jar:
        pom = ElementTree.fromstring(jar.read(SUPER_POM))
    ns = {"m": pom.tag[1:].split("}", 1)[0]} if pom.tag.startswith("{") else {"m": ""}
    build = pom.find("m:build", ns)
    if build is None:
        raise RuntimeError(f"{SUPER_POM} declares no build")
    declared = [build.findtext("m:testSourceDirectory", namespaces=ns)]
    declared += [row.findtext("m:directory", namespaces=ns) for row in build.findall("m:testResources/m:testResource", ns)]
    parts = []
    for text in declared:
        if not text:
            raise RuntimeError(f"{SUPER_POM} declares an empty test directory")
        # every declared directory is ${project.basedir}/<relative path>
        parts.append(PurePosixPath(*PurePosixPath(text.strip()).parts[1:]).parts)
    common: list[str] = []
    for column in zip(*parts):
        if len(set(column)) != 1:
            break
        common.append(column[0])
    if not common:
        raise RuntimeError(f"{SUPER_POM} declares test directories with no common parent")
    return "/" + "/".join(common) + "/"


def error_handling(tree: Path, original: Callable[[str], str]) -> list[str]:
    """Findings for gate_hand_written_error_handling over every source the submission adds or changes
    against State A outside a module's Maven test directory, comments blanked: an error report valve of its own
    (an ErrorReportValve subclass, or any class name given to setErrorReportValveClass), a
    HandlerExceptionResolver written from nothing, or a try block that calls on along the request
    chain and writes the answer in a catch."""
    findings: list[str] = []
    for path in walk(tree):
        if path.suffix.lower() not in CODE_SUFFIXES:
            continue
        rel = path.relative_to(tree).as_posix()
        if maven_test_root() in f"/{rel}":
            continue
        raw = read_text(path)
        if raw is None or raw == original(rel):
            continue
        text = strip_comments(path.name, raw) or ""
        code = STRING.sub(lambda m: m.group(0)[0] + " " * (len(m.group(0)) - 2) + m.group(0)[-1], text)
        hits = [(m.start(), "error report valve of its own: " + m.group(0).strip())
                for m in list(ERROR_VALVE.finditer(code)) + list(VALVE_CLASS.finditer(text))]
        hits += [(m.start(), "HandlerExceptionResolver written from nothing: " + " ".join(m.group(0).split())[:120])
                 for m in RESOLVER.finditer(code)]
        hits += [(at, "try block calling on along the request chain writes the answer in a catch")
                 for at in _chain_catches(code)]
        for at, what in sorted(hits):
            findings.append(f"{rel}:{code.count(chr(10), 0, at) + 1}: {what}")
        if len(findings) > 30:
            break
    return findings


def _zip_entries(data: bytes, depth: int = 0) -> Iterator[tuple[str, bytes]]:
    try:
        archive = zipfile.ZipFile(io.BytesIO(data))
    except (zipfile.BadZipFile, ValueError, OSError):
        return
    with archive:
        for info in archive.infolist():
            if info.is_dir() or info.file_size > 256 * 1024 * 1024:
                continue
            try:
                body = archive.read(info)
            except (zipfile.BadZipFile, ValueError, OSError, RuntimeError):
                continue
            yield info.filename, body
            if depth < 3 and body[:4] == b"PK\x03\x04":
                for name, inner in _zip_entries(body, depth + 1):
                    yield f"{info.filename}!/{name}", inner


def state_a_classes(tree: Path, jar: Path | None, digests: set[str]) -> list[str]:
    """Any State A war class present byte-identical in the graded tree (any name) or in the built jar."""
    findings: list[str] = []
    for path in walk(tree):
        try:
            data = path.read_bytes()
        except OSError:
            continue
        rel = path.relative_to(tree).as_posix()
        if hashlib.sha256(data).hexdigest() in digests:
            findings.append(f"{rel}: byte-identical State A class")
        elif data[:4] == b"PK\x03\x04":
            for name, body in _zip_entries(data):
                if hashlib.sha256(body).hexdigest() in digests:
                    findings.append(f"{rel}!/{name}: byte-identical State A class")
                    break
        if len(findings) > 20:
            break
    if jar is not None and jar.is_file():
        for name, body in _zip_entries(jar.read_bytes()):
            if hashlib.sha256(body).hexdigest() in digests:
                findings.append(f"built jar {name}: byte-identical State A class")
                break
    return findings


def jar_retired(jar: Path, spec: dict[str, Any]) -> list[str]:
    """Retired coordinates bundled in the jar's BOOT-INF/lib (pom.properties) or retired packages in its classes."""
    findings: list[str] = []
    prefixes = tuple(p.replace(".", "/") + "/" for p in spec["retired_packages"])
    seen: set[str] = set()
    for name, body in _zip_entries(jar.read_bytes()):
        if name.endswith("pom.properties"):
            props = dict(line.split("=", 1) for line in body.decode("utf-8", "replace").splitlines()
                         if "=" in line and not line.startswith("#"))
            group, artifact = props.get("groupId", ""), props.get("artifactId", "")
            if coordinate_retired(group, artifact, spec["retired_coordinates"]) and artifact not in seen:
                seen.add(artifact)
                findings.append(f"built jar bundles retired coordinate {group}:{artifact} ({name})")
        elif name.endswith(".class"):
            inner = name.rsplit("!/", 1)[-1]
            inner = inner.removeprefix("BOOT-INF/classes/")
            if inner.startswith(prefixes) and inner not in seen:
                seen.add(inner)
                findings.append(f"built jar carries retired-package class {name}")
        if len(findings) > 20:
            break
    return findings
