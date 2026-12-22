"""The Q-custom-types packet section excerpts what a schema hook hands over by name."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from facts import packet

DELEGATED = '''\
from pydantic_core import core_schema

_NAME_SCHEMA = core_schema.str_schema(max_length=150, min_length=1)


class Name(str):
    @classmethod
    def __get_pydantic_core_schema__(cls, source, handler):
        return _NAME_SCHEMA


class ObjectRef(str):
    @classmethod
    def __get_pydantic_core_schema__(cls, source, handler):
        return core_schema.no_info_plain_validator_function(cls._validate)

    @classmethod
    def _validate(cls, value):
        return cls(value.strip())
'''

INLINED = '''\
from pydantic_core import core_schema

_UNUSED = core_schema.int_schema()


class Name(str):
    @classmethod
    def __get_pydantic_core_schema__(cls, source, handler):
        return core_schema.str_schema(max_length=150, min_length=1)

    @classmethod
    def _unused(cls, value):
        return value
'''


def _packet(tmp_path: Path, source: str) -> str:
    submission, state_a = tmp_path / "submission", tmp_path / "state-a"
    (submission / "src/app").mkdir(parents=True)
    state_a.mkdir()
    (submission / "src/app/types.py").write_text(source)
    return packet(submission, state_a)


def _numbered(source: str, text: str) -> str:
    """The excerpt row of the fixture line that holds `text`, numbered as the packet numbers it."""
    lines = source.splitlines()
    index = next(number for number, line in enumerate(lines, 1) if text in line)
    return f"{index}: {lines[index - 1]}"


def test_module_schema_and_delegated_validator_are_excerpted(tmp_path):
    # Given a hook returning a module-level schema and a hook passing cls._validate
    # When the packet is built
    result = _packet(tmp_path, DELEGATED)
    # Then both definitions are cited as facts and appear as numbered excerpt lines
    excerpts = result.split("=== EXCERPTS ===", 1)[1]
    assert _numbered(DELEGATED, "_NAME_SCHEMA = ") in excerpts
    assert _numbered(DELEGATED, "return cls(value.strip())") in excerpts
    assert "hands over _NAME_SCHEMA" in result
    assert "hands over cls._validate" in result


def test_inlined_schema_adds_no_definition(tmp_path):
    # Given a hook that builds its schema inline beside an unreferenced constant and method
    # When the packet is built
    result = _packet(tmp_path, INLINED)
    # Then neither the constant nor the method reaches the packet
    excerpts = result.split("=== EXCERPTS ===", 1)[1]
    assert _numbered(INLINED, "return core_schema.str_schema(") in excerpts
    assert _numbered(INLINED, "_UNUSED = ") not in excerpts
    assert _numbered(INLINED, "return value") not in excerpts
    assert "hands over" not in result
