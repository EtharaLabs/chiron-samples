from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from comparison import compare
from equivalence import JSON, IdentifierCollision, positional_steps


def test_generated_identifiers_preserve_positions_and_embedded_references() -> None:
    # Given
    wanted: dict[str, dict[str, JSON]] = {"case": {"0": {"json": {"block_id": "alpha123"}},
                       "1": {"json": {"blocks_obj": {"alpha123": {"block_id": "alpha123"}}, "edge": "parent->alpha123"}}}}
    got: dict[str, JSON] = {"case": [[0, {"json": {"block_id": "omega987"}}],
                    [1, {"json": {"blocks_obj": {"omega987": {"block_id": "omega987"}}, "edge": "parent->omega987"}}]]}
    # When
    result = compare(wanted, got)
    # Then
    assert result == {}


def test_changed_identifier_relationship_still_fails() -> None:
    # Given
    wanted: dict[str, dict[str, JSON]] = {"case": {"0": {"block_id": "alpha123"}, "1": {"block_id": "alpha123"}}}
    got: dict[str, JSON] = {"case": [[0, {"block_id": "omega987"}], [1, {"block_id": "different456"}]]}
    # When
    result = compare(wanted, got)
    # Then
    assert result == {"case": ["1"]}


def test_supplied_identifier_is_not_normalized_away() -> None:
    # Given
    wanted: dict[str, dict[str, JSON]] = {"case": {"0": {"item_id": "explicit_item"}}}
    got: dict[str, JSON] = {"case": [[0, {"item_id": "renamed_item"}]]}
    specification: dict[str, JSON] = {"case": {"steps": [{"json": {"item_id": "explicit_item"}}]}}
    # When
    result = compare(wanted, got, specification)
    # Then
    assert result == {"case": ["0"]}


def test_primary_error_survives_secondary_model_failure_projection() -> None:
    # Given
    primary = "1 validation error for Sample\nparts -> 0\n  invalid part (type=value_error)"
    secondary = "2 validation errors for Sample\nparts -> 0\n  invalid part (type=value_error)\n__root__\n  'NoneType' object is not iterable (type=type_error)"
    wanted: dict[str, dict[str, JSON]] = {"case": {"0": {"status": 500, "json": {"status": "error", "message": secondary}}}}
    got: dict[str, JSON] = {"case": [[0, {"status": 500, "json": {"status": "error", "message": primary}}]]}
    # When
    result = compare(wanted, got)
    # Then
    assert result == {}


def test_independent_model_error_is_not_dropped() -> None:
    # Given
    wanted: dict[str, dict[str, JSON]] = {"case": {"0": {"json": {"status": "error", "message": "2 validation errors for Sample\nparts\n  invalid (type=value_error)\n__root__\n  totals disagree (type=value_error)"}}}}
    got: dict[str, JSON] = {"case": [[0, {"json": {"status": "error", "message": "1 validation error for Sample\nparts\n  invalid (type=value_error)"}}]]}
    # When
    result = compare(wanted, got)
    # Then
    assert result == {"case": ["0"]}


def test_changed_primary_error_still_fails() -> None:
    # Given
    wanted: dict[str, dict[str, JSON]] = {"case": {"0": {"json": {"status": "error", "message": "2 validation errors for Sample\nparts\n  original (type=value_error)\n__root__\n  'NoneType' object is not iterable (type=type_error)"}}}}
    got: dict[str, JSON] = {"case": [[0, {"json": {"status": "error", "message": "1 validation error for Sample\nparts\n  changed (type=value_error)"}}]]}
    # When
    result = compare(wanted, got)
    # Then
    assert result == {"case": ["0"]}


def test_float_last_bit_and_http_status_remain_exact() -> None:
    # Given
    wanted: dict[str, dict[str, JSON]] = {"case": {"0": {"status": 200, "array": [0.125]}, "1": {"status": 201}}}
    got: dict[str, JSON] = {"case": [[0, {"status": 200, "array": [0.12500000000000003]}], [1, {"status": 200}]]}
    # When
    result = compare(wanted, got)
    # Then
    assert result == {"case": ["0", "1"]}


def test_identifier_key_collision_refuses_instead_of_losing_a_field() -> None:
    # Given
    steps: dict[str, JSON] = {"0": {"block_id": "alpha123"},
                              "1": {"payload": {"alpha123": 1, "<generated-id-1>": 2}}}
    collision = None
    # When
    try:
        positional_steps(steps, {})
    except IdentifierCollision as error:
        collision = error.key
    # Then
    assert collision == "<generated-id-1>"
