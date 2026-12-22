"""Write the judged packet from the frozen submission and State A; no calls."""
from pathlib import Path
from typing import Final

from facts import packet
from static_context import STATE_A

OUTPUT: Final = Path("/logs/verifier")
SOURCE: Final = Path("/handoff/source")


def main() -> None:
    """Write packet/source-facts.txt, the one file test.sh hands to the judge.

    One packet per capture, shared by every judged criterion: deterministic AST facts
    against State A first, then the excerpts those facts cite.
    """
    frame = OUTPUT / "packet"
    frame.mkdir(parents=True, exist_ok=True, mode=0o700)
    (frame / "source-facts.txt").write_text(packet(SOURCE, STATE_A))


if __name__ == "__main__":
    main()
