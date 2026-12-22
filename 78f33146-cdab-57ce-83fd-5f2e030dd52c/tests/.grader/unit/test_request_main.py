"""Running request.py writes the judged packet and nothing else."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import request

HOOKED = '''\
class Name(str):
    @classmethod
    def __get_pydantic_core_schema__(cls, source, handler):
        return handler(str)
'''


def _trees(tmp_path: Path, monkeypatch) -> Path:
    output, source, state_a = tmp_path / "output", tmp_path / "source", tmp_path / "state-a"
    (source / "src/app").mkdir(parents=True)
    state_a.mkdir()
    output.mkdir()
    (source / "src/app/types.py").write_text(HOOKED)
    monkeypatch.setattr(request, "OUTPUT", output)
    monkeypatch.setattr(request, "SOURCE", source)
    monkeypatch.setattr(request, "STATE_A", state_a)
    return output


def test_script_writes_the_packet_for_the_submitted_tree(tmp_path, monkeypatch):
    # Given a submitted tree with one schema hook and no results.json
    output = _trees(tmp_path, monkeypatch)
    # When
    request.main()
    # Then the packet cites the hook by path and line, in a private directory
    facts = (output / "packet/source-facts.txt").read_text()
    assert "SUBMISSION src/app/types.py:3 Name.__get_pydantic_core_schema__" in facts
    assert (output / "packet").stat().st_mode & 0o777 == 0o700


def test_script_writes_no_request_for_an_external_judge(tmp_path, monkeypatch):
    # Given
    output = _trees(tmp_path, monkeypatch)
    # When
    request.main()
    # Then the packet is the only output
    assert sorted(path.name for path in output.rglob("*")) == ["packet", "source-facts.txt"]
