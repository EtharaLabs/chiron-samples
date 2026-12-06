from static_context import *
def inside(path: Path) -> bool:
    """A static read follows no link out of the submitted copy or State A."""
    if not ALLOWED_ROOTS:
        return True
    real = path.resolve()
    return any(real == root or root in real.parents for root in ALLOWED_ROOTS)

def regular_files(root: Path):
    for path in sorted(root.rglob("*")):
        if path.is_file() and not path.is_symlink() and inside(path):
            yield path

def text_of(path: Path) -> str | None:
    if not inside(path):
        return None
    try:
        data = path.read_bytes()
    except OSError:
        return None
    if b"\0" in data:
        return None
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        return None

def python_files(root: Path):
    for path in regular_files(root):
        if path.suffix == ".py" and ".git" not in path.relative_to(root).parts:
            yield path
