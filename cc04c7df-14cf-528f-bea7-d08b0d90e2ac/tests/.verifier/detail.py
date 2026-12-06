"""Write /logs/verifier/detail.json: the reward Stage 1 wrote and the code behind every zero.

Runs from the EXIT trap of test.sh as the grader user. It never writes a reward. Codes:
  fault       V-CLAIM, V-SURVIVORS, V-REQUEST or V-ROUTE taken from verifier-error.txt (no reward)
  zero        S1-EMPTY when the handed-in tree is empty or State A unchanged; otherwise the check ids
              of the failed vetoed Stage I items (S1-C01..S1-C06, gate_hand_written_error_handling)
              and the ids of the failed Stage II groups; C-COMPILED when no veto fired
  failed      every failed compiled item with the code grade.py recorded for it
"""

import json
import os
import tomllib

LOGS = "/logs/verifier"
VETO = "/tests/.veto/veto.toml"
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


def vetoed_ids():
    try:
        with open(VETO, "rb") as handle:
            document = tomllib.load(handle)
    except (OSError, ValueError):
        return []
    return [item for veto in document.get("veto", []) for group in veto.get("groups", []) for item in group]


def reward_key():
    """The key Stage 1 writes the reward under: the name of the first [[reward]] table."""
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
            if run_zero:
                codes = run_zero
            else:
                broken = {entry["id"] for entry in failed}
                codes = [CHECKS.get(item, item) for item in vetoed_ids() if item in broken] or ["C-COMPILED"]
            detail["zero"] = {"codes": codes}
    try:
        with open(os.path.join(LOGS, "detail.json"), "w", encoding="utf-8") as handle:
            json.dump(detail, handle, indent=1, sort_keys=True)
            handle.write("\n")
    except OSError as err:
        print(f"detail.json not written: {err}")
    code = detail["fault"] or ",".join(map(str, (detail["zero"] or {}).get("codes", []))) or "no zero"
    print(f"stage 1: reward={None if detail['reward_file'] is None else detail['reward_file'].get(key)} codes={code}")


if __name__ == "__main__":
    main()
