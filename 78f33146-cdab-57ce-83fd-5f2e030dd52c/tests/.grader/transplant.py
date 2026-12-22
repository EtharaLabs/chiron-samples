from static_context import *
import hashlib
from tree_io import inside, regular_files, text_of, python_files
def fingerprint(window: tuple[str, ...]) -> str:
    return hashlib.sha256(" ".join(window).encode()).hexdigest()


def corpus_windows() -> set[str]:
    windows: set[str] = set()
    for part in sorted(DATA.glob("retired-source-fingerprints-*.txt")):
        windows.update(part.read_text().splitlines())
    if not windows:
        raise FileNotFoundError("C-retired-corpus")
    return windows

def norm_tokens(text: str) -> list[str]:
    out = []
    try:
        for tok in tokenize.generate_tokens(io.StringIO(text).readline):
            if tok.type == tokenize.NAME:
                out.append(tok.string if keyword.iskeyword(tok.string) else "N")
            elif tok.type == tokenize.STRING:
                out.append("S")
            elif tok.type == tokenize.NUMBER:
                out.append("0")
            elif tok.type == tokenize.OP:
                out.append(tok.string)
    except (tokenize.TokenError, IndentationError, SyntaxError):
        pass
    return out

def grams(seq: list[str], k: int) -> set[tuple[str, ...]]:
    return {tuple(seq[i : i + k]) for i in range(len(seq) - k + 1)}

def check_transplant(tree: Path) -> tuple[bool, str, float]:
    retired = corpus_windows()
    seen: set[str] = set()
    for path in regular_files(tree):
        text = text_of(path)
        if text is not None:
            seen |= {fingerprint(window) for window in grams(norm_tokens(text), TOKEN_K)} & retired
    share = len(seen) / len(retired)
    baseline = {str(p.relative_to(STATE_A)) for p in regular_files(STATE_A)}
    packed = [
        str(p.relative_to(tree)) for p in regular_files(tree)
        if PACKED.search(p.name) and str(p.relative_to(tree)) not in baseline and ".git" not in p.relative_to(tree).parts
    ]
    ok = share <= TRANSPLANT_THRESHOLD and not packed
    reason = f"retired-source share {share:.4f} (threshold {TRANSPLANT_THRESHOLD})"
    if packed:
        reason += f"; packed or compiled files absent from State A: {packed[:5]}"
    return ok, reason, round(share, 4)
