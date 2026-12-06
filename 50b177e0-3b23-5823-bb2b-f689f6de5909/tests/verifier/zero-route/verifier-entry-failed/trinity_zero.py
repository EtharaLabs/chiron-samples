# Derived from solution/grounding.yaml by solution/recompute.py.
"""GENERATED SECTION. DO NOT HAND-EDIT.

The code of this route, verifier-entry-failed, lands in reward-details.json as this criterion's name
at weight 0, so it names the producer of the zero without moving a score. Each code the
entry can produce has its own route directory, so the name is a literal here rather than
a value read out of the environment the route happens to run in.
"""

import rewardkit as rk


CODE = "verifier-entry-failed"


@rk.criterion(description="this zero was produced by: {code}")
def trinity_zero(workspace, code: str) -> float:
    return 0.0


rk.trinity_zero(CODE, weight=0, name=CODE)
