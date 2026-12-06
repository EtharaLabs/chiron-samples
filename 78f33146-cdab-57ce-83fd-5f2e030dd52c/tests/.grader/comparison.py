from static_context import *
from tree_io import inside, regular_files, text_of, python_files
from collections.abc import Mapping
from dataclasses import dataclass
from equivalence import JSON, error_response, positional_steps

@dataclass(frozen=True, slots=True)
class RecordedStepError(ValueError):
    case_id: str

    def __str__(self) -> str:
        return f"C-recorded-step-shape:{self.case_id}"
def sample(expected: dict, observed: dict, member: str) -> dict:
    """Expected and observed text of one differing step, truncated, for the verifier log only."""
    case_id, idx = member.split("#")
    got = observed.get(case_id)
    got_map = {str(i): o for i, o in got} if isinstance(got, list) else {}
    return {"step": member, "expected": json.dumps(expected[case_id][idx], sort_keys=True)[:1500],
            "observed": json.dumps(as_recorded(expected[case_id][idx], got_map.get(idx, "<missing>")), sort_keys=True)[:1500]}

def compare(expected: Mapping[str, Mapping[str, JSON]], observed: Mapping[str, JSON],
            specifications: Mapping[str, JSON] | None = None) -> dict[str, list[str]]:
    """Per case, the kept step indexes whose observation differs from the recording."""
    diffs = {}
    for case_id, steps in expected.items():
        got = observed.get(case_id)
        got_map: dict[str, JSON] = {}
        if isinstance(got, list):
            for entry in got:
                if not isinstance(entry, list) or len(entry) != 2 or not isinstance(entry[0], int):
                    raise RecordedStepError(case_id)
                got_map[str(entry[0])] = entry[1]
        indexes = sorted(steps, key=int)
        wanted = {i: error_response(comparable(steps[i])) for i in indexes}
        actual = {i: error_response(as_recorded(steps[i], got_map.get(i))) for i in indexes}
        specification = specifications.get(case_id, {}) if specifications is not None else {}
        wanted = positional_steps(wanted, specification)
        actual = positional_steps(actual, specification)
        bad = [i for i in indexes if actual[i] != wanted[i]]
        if bad:
            diffs[case_id] = bad
    return diffs
