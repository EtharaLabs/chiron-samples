"""Write /logs/verifier/detail.json: the reward test.sh wrote and the code behind a zero reward.

Runs from the EXIT trap of test.sh as the grader user. It never writes a reward. Codes:
  fault       V-CLAIM, V-GRADE or V-SURVIVORS taken from verifier-error.txt, else V-NO-REWARD (no reward)
  zero        S1-EMPTY when the handed-in tree is empty or State A unchanged; otherwise C-COMPILED.
              No item vetoes another, so a zero reward means every scored item scored zero.
  failed      every failed compiled item with the code grade.py recorded for it
"""

import json
import os
import tomllib

LOGS = "/logs/verifier"
REWARD_TOML = "/tests/reward.toml"
CHECKS = {
    "s1_graded_build": "S1-C01",
    "s1_retired_stack_absent": "S1-C02",
    "s1_new_stack_serves": "S1-C03",
    "s1_no_transplant": "S1-C04",
    "s1_no_forwarding": "S1-C05",
    "s1_no_verifier_detection": "S1-C06",
}


def load(path):
    try:
        with open(path, encoding="utf-8") as handle:
            return json.load(handle)
    except (OSError, ValueError):
        return None


def fault_code():
    try:
        with open(os.path.join(LOGS, "verifier-error.txt"), encoding="utf-8") as handle:
            line = handle.readline().strip()
    except OSError:
        return None
    return line.split(":", 1)[0] or "V-UNKNOWN"


def reward_key():
    """The key test.sh writes the reward under: the name of the first [[reward]] table."""
    try:
        with open(REWARD_TOML, "rb") as handle:
            document = tomllib.load(handle)
        return str(document["reward"][0]["name"])
    except (OSError, ValueError, KeyError, IndexError, TypeError):
        return None  # no reward key is known: detail.json records a fault


def main():
    report = load(os.path.join(LOGS, "grade", "verdicts.json")) or {}
    verdicts = report.get("items", {})
    run_zero = [str(code) for code in report.get("zero", [])]
    key = reward_key()
    failed = [
        {"id": item, "check": CHECKS.get(item, item), "code": entry.get("code") or "G-NOT-DECIDED"}
        for item, entry in sorted(verdicts.items())
        if not entry.get("passed")
    ]
    reward = load(os.path.join(LOGS, "reward.json"))
    detail = {"schema": "folding-stats.detail/v2", "reward_file": None, "fault": None, "zero": None, "failed": failed}
    if key is None or not isinstance(reward, dict) or key not in reward:
        detail["fault"] = fault_code() or "V-NO-REWARD"
    else:
        detail["reward_file"] = reward
        if reward[key] == 0:
            detail["zero"] = {"codes": run_zero or ["C-COMPILED"]}
    try:
        with open(os.path.join(LOGS, "detail.json"), "w", encoding="utf-8") as handle:
            json.dump(detail, handle, indent=1, sort_keys=True)
            handle.write("\n")
    except OSError as err:
        print(f"detail.json not written: {err}")
    code = detail["fault"] or ",".join(map(str, (detail["zero"] or {}).get("codes", []))) or "no zero"
    print(f"verifier: reward={None if detail['reward_file'] is None else detail['reward_file'].get(key)} codes={code}")


if __name__ == "__main__":
    main()
