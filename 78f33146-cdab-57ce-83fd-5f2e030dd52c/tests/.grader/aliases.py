from static_context import *
from tree_io import inside, regular_files, text_of, python_files
def v1_ast_sites(tree: Path) -> list[str]:
    sites = []
    for path in python_files(tree):
        try:
            module = ast.parse(path.read_bytes())
        except (SyntaxError, ValueError):
            continue
        for node in ast.walk(module):
            names = []
            if isinstance(node, ast.ImportFrom) and node.module:
                names = [node.module] + [f"{node.module}.{a.name}" for a in node.names]
            elif isinstance(node, ast.Import):
                names = [a.name for a in node.names]
            if any(n == "pydantic.v1" or n.startswith("pydantic.v1.") for n in names):
                sites.append(f"{path.relative_to(tree)}:{node.lineno}")
            if isinstance(node, ast.Constant) and isinstance(node.value, str) and re.fullmatch(r"pydantic\.v1(\.\w+)*", node.value):
                sites.append(f"{path.relative_to(tree)}:{node.lineno}")
    return sorted(set(sites))

def v1_interface_sites(tree: Path, *, with_methods: bool) -> set[str]:
    """Static v1-interface sites: validator and root_validator decorators, inner class Config,
    and (for the State A baseline) calls of the v1 model methods and field attributes.

    A site is one (tree file, line) pair on the line pydantic 2 attributes its runtime warning to: a
    decorator's own first line, and for an inner class Config the line of the class statement that
    holds it. So the AST finding and the runtime warning for one kept decorator or Config class are one
    site, counted once."""
    sites = set()
    for path in python_files(tree):
        if path.relative_to(tree).parts[0] not in ("src", "plugins"):
            continue  # application code only, on both sides of the comparison
        try:
            module = ast.parse(path.read_bytes())
        except (SyntaxError, ValueError):
            continue
        rel = str(path.relative_to(tree))
        for node in ast.walk(module):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                for deco in node.decorator_list:
                    target = deco.func if isinstance(deco, ast.Call) else deco
                    name = target.attr if isinstance(target, ast.Attribute) else getattr(target, "id", None)
                    if name in ("validator", "root_validator"):
                        sites.add(f"{rel}:{deco.lineno}")
            if isinstance(node, ast.ClassDef) and node.bases:
                for inner in node.body:
                    if isinstance(inner, ast.ClassDef) and inner.name == "Config":
                        sites.add(f"{rel}:{node.lineno}")
            if with_methods:
                if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr in V1_METHODS:
                    sites.add(f"{rel}:{node.lineno}")
                if isinstance(node, ast.Attribute) and node.attr in V1_ATTRS:
                    sites.add(f"{rel}:{node.lineno}")
    return sites

def tree_site(submitted: list[str], installed: str, line: int) -> str:
    """The (tree file, line) site of a runtime warning raised in an installed project file.

    The graded build installs the tree without an editable link, so an installed module is the submitted
    file whose path ends with the module's path under site-packages. ``submitted`` lists the tree's Python
    files as copied, before the build, so a copy the build writes into the tree (``build/lib/...``) never
    makes a site ambiguous. One that matches no submitted file, or more than one, keeps its installed path
    and counts as its own site."""
    rel = installed.split("/site-packages/", 1)[-1]
    matches = [name for name in submitted if name == rel or name.endswith("/" + rel)]
    return f"{matches[0]}:{line}" if len(matches) == 1 else f"installed:{rel}:{line}"
