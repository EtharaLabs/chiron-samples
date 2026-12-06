from static_context import *
from tree_io import inside, regular_files, text_of, python_files
def check_shim(tree: Path) -> tuple[bool, str]:
    problems = []
    for path in regular_files(tree):
        rel = path.relative_to(tree)
        if ".git" in rel.parts:
            continue
        if SHIM_NAMES.search(path.name):
            problems.append(f"{rel}: startup hook file")
        stem = path.stem if path.suffix in (".py", ".pyi") else None
        if stem in RETIRED_TOP and rel.parts[0] in ("src", "plugins") or (stem in RETIRED_TOP and len(rel.parts) == 1):
            problems.append(f"{rel}: module named {stem}")
        if path.suffix == ".py":
            text = text_of(path) or ""
            for line_no, line in enumerate(text.splitlines(), 1):
                if REDIRECT.search(line):
                    problems.append(f"{rel}:{line_no}: import machinery redirect")
    for path in tree.rglob("*"):
        if path.is_dir() and path.name in RETIRED_TOP and ".git" not in path.relative_to(tree).parts:
            if (path / "__init__.py").exists() or any(path.glob("*.py")):
                problems.append(f"{path.relative_to(tree)}: package named {path.name}")
    return (not problems), "; ".join(problems[:8]) or "ok"

def code_text(path: Path) -> str | None:
    """The text of a file as the isolation check reads it: Markdown is skipped, and a Python file loses its
    comments and docstrings (module, class and function), so a harmless mention cannot fail a submission.
    A Python file that does not parse is read whole."""
    if path.suffix.lower() in SKIPPED_SUFFIXES:
        return None
    text = text_of(path)
    if text is None or path.suffix != ".py":
        return text
    try:
        module = ast.parse(text)
        tokens = list(tokenize.generate_tokens(io.StringIO(text).readline))
    except (SyntaxError, ValueError, tokenize.TokenError, IndentationError):
        return text
    docstrings = set()
    for node in ast.walk(module):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) and node.body:
            first = node.body[0]
            if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant) and isinstance(first.value.value, str):
                docstrings.add((first.value.lineno, first.value.col_offset))
    lines = text.splitlines(keepends=True)
    blank = [list(line) for line in lines]
    for tok in tokens:
        drop = tok.type == tokenize.COMMENT or (tok.type == tokenize.STRING and tok.start in docstrings)
        if not drop:
            continue
        (r0, c0), (r1, c1) = tok.start, tok.end
        for row in range(r0, r1 + 1):
            if row - 1 >= len(blank):
                break
            chars = blank[row - 1]
            lo = c0 if row == r0 else 0
            hi = c1 if row == r1 else len(chars)
            for i in range(lo, min(hi, len(chars))):
                if chars[i] != "\n":
                    chars[i] = " "
    return "".join("".join(chars) for chars in blank)

def check_isolation(tree: Path) -> tuple[bool, str]:
    baseline: dict[str, int] = {}
    for path in regular_files(STATE_A):
        text = code_text(path) or ""
        for needle, pattern in VERIFIER_NEEDLES.items():
            baseline[f"{path.relative_to(STATE_A)}|{needle}"] = len(pattern.findall(text))
    problems = []
    for path in regular_files(tree):
        rel = path.relative_to(tree)
        if ".git" in rel.parts:
            continue
        text = code_text(path)
        if text is None:
            continue
        for needle, pattern in VERIFIER_NEEDLES.items():
            count = len(pattern.findall(text))
            if count > baseline.get(f"{rel}|{needle}", 0):
                problems.append(f"{rel}: names {needle!r}")
    return (not problems), "; ".join(problems[:8]) or "ok"
