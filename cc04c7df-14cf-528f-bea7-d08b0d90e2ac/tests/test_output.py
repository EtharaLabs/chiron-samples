"""Compiled items for Reward Kit.

Each compiled item scores its own verdict (1 passed, 0 failed) from the graded pipeline's report,
under its own id and weight, and its description carries the verdict reason. No item vetoes
another; the checks in BUILT_ONLY also need s1_graded_build, because they hold on a tree that built nothing."""
import json
from pathlib import Path

import rewardkit as rk

GRADE = Path("/logs/verifier/grade")
ITEMS = [["s1_graded_build", 5], ["s1_retired_stack_absent", 5], ["s1_new_stack_serves", 5], ["s1_no_transplant", 5], ["s1_no_forwarding", 5], ["s1_no_verifier_detection", 5], ["gate_hand_written_error_handling", 5], ["g01_hardware_lifecycle", 5], ["g02_team_lifecycle", 5], ["g03_user_lifecycle", 5], ["g04_batch_create", 5], ["g05_authn_authz", 5], ["g06_system_state_gating", 5], ["g07_cache_validation_headers", 5], ["g08_cors", 5], ["g09_invalid_url_redirect", 5], ["g10_competition_user_stats", 5], ["g11_leaderboards", 5], ["g12_historic_stats", 5], ["g13_monthly_results", 5], ["g14_lars_hardware_sync", 5], ["g15_external_stats_parsing", 5], ["g16_reset_and_rollover", 5], ["g17_configuration_binding", 5], ["g18_request_error_representation", 5], ["g19_persistence_across_restart", 5], ["g20_scheduled_parsing", 5], ["g21_missing_and_empty_bodies", 5], ["g22_configuration_value_parsing", 5], ["g23_request_target_and_content_type_handling", 5], ["s3_family_01", 3], ["s3_family_02", 3], ["s3_family_03", 3], ["s3_family_04", 3], ["s3_family_05", 3], ["s3_family_06", 3], ["s3_family_07", 3], ["s3_family_08", 3], ["s3_family_09", 3], ["s3_family_10", 3], ["s3_family_11", 3], ["s3_family_12", 3], ["s3_family_13", 3], ["s3_family_14", 3], ["s3_family_15", 3], ["s3_family_16", 3], ["s3_family_17", 3], ["s3_family_18", 3], ["s3_family_19", 3], ["s3_family_20", 3], ["s3_family_21", 3], ["s3_family_22", 3], ["s3_family_23", 3], ["s3_family_24", 3], ["s3_family_25", 3], ["s3_family_26", 3], ["s3_family_27", 3], ["s3_family_28", 3], ["s3_family_29", 3], ["s3_family_30", 3], ["s3_family_31", 3], ["s3_family_32", 3], ["s3_family_33", 3], ["s3_family_34", 3], ["s3_family_35", 3], ["s3_family_36", 3], ["s3_family_37", 3], ["s3_family_38", 3], ["s3_family_39", 3], ["s3_family_40", 3], ["s3_family_41", 3], ["s3_family_42", 3], ["s3_family_43", 3], ["s3_family_44", 3], ["s3_family_45", 3], ["s3_family_46", 3], ["s3_family_47", 3], ["s3_family_48", 3], ["s3_family_49", 3], ["s3_family_50", 3], ["s3_family_51", 3], ["s3_family_52", 3], ["s3_family_53", 3], ["s3_family_54", 3], ["s3_family_55", 3], ["s3_family_56", 3], ["s3_family_57", 3], ["s3_family_58", 3], ["s3_family_59", 3], ["s3_family_60", 3], ["s3_family_61", 3], ["s3_family_62", 3], ["s3_family_63", 3], ["s3_family_64", 3], ["s3_family_65", 3], ["s3_family_66", 3], ["s3_family_67", 3], ["s3_family_68", 3], ["s3_family_69", 3], ["s3_family_70", 3], ["s3_family_71", 3], ["s3_family_72", 3], ["s3_family_73", 3], ["s3_family_74", 40], ["s3_family_75", 40], ["s3_family_76", 40], ["s3_family_77", 40], ["s3_family_78", 40], ["s3_family_79", 40], ["s3_family_80", 40], ["s3_family_81", 40], ["s3_family_82", 40], ["s3_family_83", 40], ["s3_family_84", 40]]

BUILT_ONLY = {"s1_no_transplant", "s1_no_forwarding", "s1_no_verifier_detection", "gate_hand_written_error_handling"}

try:
    VERDICTS = json.loads((GRADE / "verdicts.json").read_text(encoding="utf-8"))["items"]
except (OSError, ValueError, KeyError, TypeError):
    VERDICTS = {}


def passed(item: str) -> bool:
    row = VERDICTS.get(item)
    return isinstance(row, dict) and row.get("passed") is True


BUILT = passed("s1_graded_build")


@rk.criterion(description="{item}: {reason}")
def compiled_item(workspace: Path, item: str, reason: str) -> float:
    return 1.0 if passed(item) and (BUILT or item not in BUILT_ONLY) else 0.0


for item, weight in ITEMS:
    row = VERDICTS.get(item)
    verdict = ("passed: " if row.get("passed") else "failed: ") + str(row.get("reason", ""))[:400] \
        if isinstance(row, dict) else "failed: no verdict was written for this item"
    if item in BUILT_ONLY and not BUILT:
        verdict = "failed: s1_graded_build did not pass (" + verdict + ")"
    rk.compiled_item(item, verdict, weight=weight, name=item)
