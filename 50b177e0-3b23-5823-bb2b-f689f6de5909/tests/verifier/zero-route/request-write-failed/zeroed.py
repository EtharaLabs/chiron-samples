# Derived from solution/grounding.yaml by solution/recompute.py.
"""GENERATED SECTION. DO NOT HAND-EDIT.

Reward Kit scores this directory, never /tests, when tests/test.sh routes a zero. It
is the veto route's zero shape, kept outside /tests so Reward Kit never imports it
while grading the compiled criteria.
"""

import rewardkit as rk


ITEMS: tuple[tuple[str, int], ...] = (
    ("T-02", 5),
    ("T-03", 5),
    ("T-04", 5),
    ("T-05", 5),
    ("T-06", 5),
    ("T-07", 5),
    ("T-08", 5),
    ("T-09", 5),
    ("T-10", 5),
    ("T-11", 5),
    ("T-12", 5),
    ("T-13", 5),
    ("T-14", 5),
    ("T-15", 5),
    ("T-16", 5),
    ("T-17", 5),
    ("C-01", 3),
    ("C-02", 3),
    ("C-03", 3),
    ("C-04", 3),
    ("C-05", 3),
    ("C-06", 3),
    ("C-07", 3),
    ("C-08", 3),
    ("C-09", 3),
    ("C-10", 3),
    ("C-11", 3),
    ("C-12", 3),
    ("C-13", 3),
    ("C-14", 3),
    ("C-15", 3),
    ("C-16", 3),
    ("C-17", 3),
    ("C-18", 3),
    ("C-19", 3),
    ("C-20", 3),
    ("C-21", 3),
    ("C-22", 3),
    ("C-23", 3),
    ("C-24", 3),
    ("C-25", 3),
    ("C-26", 3),
    ("C-27", 3),
    ("C-28", 3),
    ("C-29", 3),
    ("C-30", 3),
    ("C-31", 3),
    ("C-32", 3),
    ("C-33", 3),
    ("C-34", 3),
    ("C-35", 3),
    ("C-36", 3),
    ("C-37", 3),
    ("C-38", 3),
    ("C-39", 3),
    ("C-40", 3),
    ("C-41", 3),
    ("C-42", 3),
    ("C-43", 3),
    ("C-44", 3),
    ("C-45", 3),
    ("C-46", 3),
    ("C-47", 3),
    ("C-48", 3),
    ("C-49", 3),
    ("C-50", 3),
    ("C-51", 3),
    ("C-52", 3),
    ("C-53", 3),
    ("C-54", 3),
    ("C-55", 3),
    ("C-56", 3),
    ("C-57", 3),
    ("C-58", 3),
    ("C-59", 3),
    ("C-61", 3),
    ("T-23", 5),
    ("T-24", 5),
    ("P-01", 5),
    ("P-02", 5),
    ("P-03", 5),
    ("P-04", 5),
    ("P-05", 5),
    ("P-06", 5),
    ("P-07", 5),
    ("P-08", 5),
    ("P-09", 5),
    ("P-10", 5),
    ("P-12", 5),
)


@rk.criterion(description="zeroed before this criterion was graded: {item}")
def trinity_zeroed(workspace, item: str) -> float:
    return 0.0


for _item, _weight in ITEMS:
    rk.trinity_zeroed(_item, weight=_weight, name=_item)
