"""No submitted code runs in this process, and no failed cleanup can yield scores."""
import json
from pathlib import Path

from pydantic import TypeAdapter

from execution import Invocation, boundary
from grading import (Metadata, Probes, Results, behavioral_results, installed_items,
                     runtime_items, static_items, verdict)
from static_context import DATA


def main() -> None:
    guard = boundary()
    tree = Path("/handoff/source")
    guard.hand_over(Path("/app/pydatalab"), tree)
    items = static_items(tree)
    build = guard.run(Invocation(("/bin/bash", "/handoff/tools/worker.sh", "build"), Path("/tmp"), (), 1800))
    Path("/private/build.log").write_bytes(build.stdout + build.stderr)
    built = build.exit_code == 0
    metadata = []
    if built:
        captured = guard.run(Invocation(("/opt/python/bin/python3.11", "-I", "-S", "-B",
                                         "/handoff/tools/metadata_reader.py"), Path("/tmp"), (), 60))
        if captured.exit_code != 0:
            raise PermissionError("C-metadata-snapshot")
        metadata = TypeAdapter(list[Metadata]).validate_json(captured.stdout)
    items["S1-installed"] = installed_items(metadata)
    observed = b""
    probes = Probes()
    if built:
        captured = guard.run(Invocation(("/bin/bash", "/handoff/tools/worker.sh", "replay"), Path("/tmp"), (), 1800))
        Path("/private/replay.log").write_bytes(captured.stderr)
        if captured.exit_code == 0:
            observed = captured.stdout
            packet = json.loads(observed)
            built = packet.get("start") == "ok"
            probes = Probes.model_validate(packet.get("probes", {}))
        else:
            built = False
    items["S1-build"] = verdict(built, "C-offline-build-start")
    items.update(runtime_items(tree, probes, built))
    layout = json.loads((DATA / "items.json").read_text())
    results: Results = {
        "items": items,
        "groups": {identity: verdict(False, "C-stage-i-veto") for identity in layout["stage_ii"]},
        "families": {identity: verdict(False, "C-stage-i-veto") for identity in layout["stage_iii"]},
    }
    if all(row["status"] == "pass" for row in items.values()):
        compared = behavioral_results(observed)
        results["groups"] = compared["groups"]
        results["families"] = compared["families"]
    # Every run above has returned through its authenticated status FD / ECHILD.
    guard.reap()
    Path("/logs/verifier/results.json").write_text(json.dumps(results, sort_keys=True) + "\n")


if __name__ == "__main__":
    main()
