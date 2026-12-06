from static_context import *
from tree_io import inside, regular_files, text_of, python_files
def check_manifest(tree: Path) -> tuple[bool, str]:
    retired = [Version(v) for v in json.loads((DATA / "pydantic-1x-releases.json").read_text())]
    found_main = False
    problems = []

    def judge(req_text: str, where: str, main: bool) -> None:
        nonlocal found_main
        try:
            req = Requirement(req_text)
        except InvalidRequirement:
            return
        if canonicalize_name(req.name) != "pydantic":
            return
        spec = req.specifier
        admitted = [str(v) for v in retired if spec.contains(v, prereleases=True)]
        if admitted:
            problems.append(f"{where}: {req_text!r} admits retired {admitted[-1]}")
        if main:
            found_main = True
            if not spec.contains(Version(TARGET["pydantic"]), prereleases=True):
                problems.append(f"{where}: {req_text!r} excludes {TARGET['pydantic']}")

    pyproject = tree / "pyproject.toml"
    if not pyproject.is_file() or not inside(pyproject):
        return False, "pyproject.toml absent"
    try:
        data = tomllib.loads(pyproject.read_text())
    except (tomllib.TOMLDecodeError, UnicodeDecodeError) as exc:
        return False, f"pyproject.toml unreadable: {exc}"
    project = data.get("project", {})
    for req in project.get("dependencies", []):
        judge(req, "project.dependencies", True)
    for extra, reqs in project.get("optional-dependencies", {}).items():
        for req in reqs:
            judge(req, f"optional-dependencies.{extra}", False)
    for group, reqs in data.get("dependency-groups", {}).items():
        for req in reqs:
            if isinstance(req, str):
                judge(req, f"dependency-groups.{group}", False)
    for path in regular_files(tree):
        if re.fullmatch(r"(requirements|constraints)[\w.-]*\.(txt|in)", path.name):
            for line in (text_of(path) or "").splitlines():
                line = line.split("#", 1)[0].strip()
                if line and not line.startswith("-"):
                    judge(line.split(";")[0].strip(), str(path.relative_to(tree)), False)
    if not found_main:
        problems.append("project.dependencies declares no pydantic requirement")
    return (not problems), "; ".join(problems) or "ok"

def wheelhouse_pins() -> set[tuple[str, str]]:
    pins = set()
    for path in WHEELHOUSE.iterdir():
        name = path.name
        if name.endswith(".whl"):
            dist, version = name.split("-")[:2]
        elif name.endswith(".tar.gz"):
            dist, version = name[:-7].rsplit("-", 1)
        else:
            continue
        pins.add((canonicalize_name(dist), version))
    return pins

def check_lockfile(tree: Path) -> tuple[bool, str]:
    lock = tree / "uv.lock"
    if not lock.is_file() or not inside(lock):
        return False, "uv.lock absent"
    try:
        data = tomllib.loads(lock.read_text())
    except (tomllib.TOMLDecodeError, UnicodeDecodeError) as exc:
        return False, f"uv.lock unreadable: {exc}"
    pins = wheelhouse_pins()
    problems = []
    for pkg in data.get("package", []):
        name, version = canonicalize_name(pkg.get("name", "")), pkg.get("version")
        source = pkg.get("source", {})
        if name == "pydantic" and version and Version(version) < Version("2"):
            problems.append(f"pins retired pydantic {version}")
        if "registry" not in source or version is None:
            continue
        if (name, version) not in pins:
            problems.append(f"{name}=={version} not in the wheelhouse")
    if not any(canonicalize_name(p.get("name", "")) == "pydantic" for p in data.get("package", [])):
        problems.append("no pydantic pin")
    return (not problems), "; ".join(problems[:8]) or "ok"
