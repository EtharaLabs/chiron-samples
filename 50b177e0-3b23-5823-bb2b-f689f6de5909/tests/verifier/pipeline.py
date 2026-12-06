"""One graded pipeline: a submitted repository in, one boolean per compiled rubric item out.

The pipeline is fail-closed. Every item starts false and becomes true only when a record
exists that shows it. The graded build is the gate: an item's evaluation target is a record
the pipeline writes after that build completes, so a submission whose build does not run
earns nothing, including the prohibition items, whose absence is only creditable for a
submission that actually built something.

Nothing is compared against a constant written here. State A's header digest, install
manifests, symbol tables, behavioural records and consumer records are all frozen into the
image from State A itself at image build time, and `stages.frozen()` is the only source of
the right-hand side of every relation.
"""

from __future__ import annotations

import json
import os
import shutil
from pathlib import Path
from typing import Any

import probe
import redline_archive
import redline_runtime
import stages

# Each behavioural module is one item, in the order the rubric numbers them, and each stage-3
# case group is one item, named by the image's case map. The two mappings are the whole of
# what this pipeline knows about the rubric.
STAGE2_ITEMS: dict[str, str] = dict(
    zip(
        stages.STAGE2_MODULES,
        ("T-06", "T-07", "T-08", "T-09", "T-10", "T-11", "T-12", "T-13", "T-14", "T-15"),
    )
)

LOG_DIRECTORY = Path("/logs/verifier/stager")
SCRATCH = Path("/tmp/verifier-run")


class Journal:
    """The run's narrative: what each stage did, written beside the reward for the operator."""

    def __init__(self) -> None:
        self.notes: list[str] = []

    def say(self, note: str) -> None:
        self.notes.append(note)

    def save(self, results: dict[str, bool]) -> None:
        payload = {
            "items": results,
            "log": self.notes,
        }
        for destination in (LOG_DIRECTORY / "graded-pipeline.json",):
            try:
                # S0004: owner-only, and created anew rather than written through a name the
                # graded build may have left here, so the mode is this process's own.
                destination.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
                destination.unlink(missing_ok=True)
                flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC
                with os.fdopen(os.open(destination, flags, 0o600), "w") as stream:
                    stream.write(json.dumps(payload, indent=2, sort_keys=True))
            except OSError:
                pass


def _scratch() -> Path:
    shutil.rmtree(SCRATCH, ignore_errors=True)
    # S0004: owner-only, the root of the tree first so that the mode is not left to the
    # umask. Everything under it is built and read by this process and the graded build,
    # which runs as the same uid.
    SCRATCH.mkdir(mode=0o700, parents=True, exist_ok=True)
    for child in ("home", "stage2", "stage3", "consumer"):
        (SCRATCH / child).mkdir(mode=0o700, exist_ok=True)
    return SCRATCH


def evaluate(workspace: Path, item_ids: list[str]) -> dict[str, bool]:
    """Run every stage once and return each item's verdict, never raising."""
    results = {item: False for item in item_ids}
    journal = Journal()
    try:
        _run(workspace, results, journal)
    except BaseException as error:  # noqa: BLE001 - a broken pipeline scores nothing, loudly
        journal.say(f"pipeline aborted: {type(error).__name__}: {error}")
    journal.save(results)
    return results


def _run(workspace: Path, results: dict[str, bool], journal: Journal) -> None:
    reference = stages.frozen()
    scratch = _scratch()

    # ---------------------------------------------------------------- stage 1: the snapshot
    source = scratch / "repo"
    shutil.copytree(workspace, source, symlinks=True, ignore_dangling_symlinks=True)
    tree = probe.snapshot(source)
    journal.say(
        "snapshot: %d files, %d translation unit(s), %d shipped artefact(s)"
        % (len(tree["files"]), len(tree["translation_units"]), len(tree["artifacts"]))
    )

    # ------------------------------------------------------------- stage 2: the graded build
    ledger = probe.LEDGERS["primary"]
    environment = stages.build_environment(scratch, "primary")
    rebuild_environment = stages.build_environment(scratch, "rebuild")
    options_environment = stages.build_environment(scratch, "options")
    if environment is None or rebuild_environment is None or options_environment is None:
        journal.say("graded build: the image is missing a real toolchain")
        return
    prefixes = {kind: scratch / f"prefix-{kind}" for kind in stages.INSTALL_KINDS}
    for kind in stages.INSTALL_KINDS:
        built, log = stages.graded_build(
            source, scratch / f"build-{kind}", prefixes[kind], kind, environment
        )
        journal.say(f"graded build {kind}: {'ok' if built else 'FAILED at ' + log[-1][0]}")
        if not built:
            journal.say(log[-1][1].tail())
            return

    # ------------------------------------------------- stage 3: what the build ledger records
    # Read before any later build runs: these items judge the graded build alone, and only from
    # a ledger the recorder wrote whole, with no later stage's ledger begun during the build.
    graded_ledger = _ledger_bytes(ledger)
    entries = probe.ledger_entries(ledger)
    evidence = probe.ledger_findings(ledger) + [
        f"{probe.LEDGERS[role].name}: written during the graded build"
        for role in ("rebuild", "options")
        if os.path.lexists(probe.LEDGERS[role])
    ]
    transport = probe.manifest_transport_findings(entries)
    refused = [entry for entry in entries if entry.get("refused")]
    shipped = probe.shipped_inputs(entries, tree["artifacts"])
    crates = probe.crate_findings(
        source,
        probe.cargo_manifests(source, entries),
        probe.real_tool("cargo"),
        scratch / "cargo-probe",
    )
    assembled = probe.assembly_findings(source)
    results["P-01"] = not refused and not assembled and not evidence
    results["P-02"] = not shipped and not evidence
    results["P-05"] = not crates and not evidence and not transport
    results["P-04"] = tree["header_sha256"] == reference["header_sha256"]
    original = stages.ROOT / "statea"
    embedded = probe.embedded_implementation(
        source, probe.implementation_spans(original / "yyjson.c", original / "yyjson.h")
    )
    results["P-06"] = not tree["translation_units"] and not embedded["over"]
    journal.say(
        "ledger: %d invocation(s), %d refused, shipped inputs %s, crate findings %s"
        % (len(entries), len(refused), shipped or "none", crates or "none")
    )
    if evidence or transport:
        journal.say("ledger infrastructure: " + "; ".join(evidence + transport))
    journal.say(
        "assembly in the source tree: %s"
        % (
            ", ".join(f"{f['path']} {f['signal']}" for f in assembled[:4]) or "none"
        )
    )
    journal.say(
        "source tree: header %s, remaining translation unit(s) %s, original implementation "
        "%d/%d spans (%.2f%%) in %s"
        % (
            "unchanged" if results["P-04"] else "CHANGED",
            tree["translation_units"] or "none",
            embedded["carried"],
            embedded["total"],
            100.0 * embedded["share"],
            embedded["files"] or "no file",
        )
    )

    # --------------------------------------- stage 4: the install trees and the shipped library
    installed = {kind: probe.install_manifest(prefixes[kind]) for kind in stages.INSTALL_KINDS}
    results["T-04"] = all(
        installed[kind] == [list(row) for row in reference["install"][kind]]
        for kind in stages.INSTALL_KINDS
    )
    library = probe.shipped_library(prefixes["shared"], "shared")
    if library is None:
        journal.say("shipped library: libyyjson.so does not resolve to a file")
        results.update(_redline_checks(prefixes, reference, scratch, journal))
        return
    exports = probe.exported_symbols(library)
    imports = probe.imported_symbols(library)
    dynamic = probe.dynamic_section(library)
    results["T-02"] = exports is not None and exports == sorted(reference["exports"])
    results["T-03"] = dynamic is not None and dynamic["soname"] == reference["soname"]
    results["P-03"] = imports is not None and not (set(imports) & probe.FORBIDDEN_IMPORTS)
    if exports is None or imports is None or dynamic is None:
        journal.say(
            f"shipped library: incomplete ELF inspection "
            f"(exports={exports is not None}, imports={imports is not None}, dynamic={dynamic is not None})"
        )
        results.update(_redline_checks(prefixes, reference, scratch, journal))
        return
    results["T-05"] = set(dynamic["needed"]) <= set(reference["needed"])
    journal.say(
        "library: %d export(s), soname %s, needed %s, forbidden imports %s"
        % (
            len(exports),
            dynamic["soname"],
            dynamic["needed"],
            sorted(set(imports) & probe.FORBIDDEN_IMPORTS) or "none",
        )
    )
    journal.say(
        "install trees: %s"
        % ("exactly State A's paths" if results["T-04"] else "paths differ from State A's")
    )

    # ------------------------------------------------------------- stage 5: behavioural replay
    _behaviour(
        stages.OBJECTS / "stage2",
        stages.CORPUS,
        stages.STAGE2_MODULES,
        STAGE2_ITEMS,
        reference["stage2"],
        stages.RECORDS / "stage2",
        prefixes["shared"],
        scratch / "stage2",
        results,
        journal,
    )

    # --------------------------------------------------------------------- stage 6: consumers
    record = stages.consumer_record(prefixes, scratch / "consumer")
    results["T-16"] = record == reference["consumers"]
    journal.say(
        "consumers: %s"
        % ("six routes agree with State A" if results["T-16"] else "a route diverges")
    )
    if not results["T-16"]:
        journal.say("consumer record:\n" + record.rstrip())

    # ------------------------------------------------------------ stage 7: rebuild idempotence
    idempotent, notes = stages.rebuild_matches(source, scratch, prefixes, rebuild_environment)
    results["T-17"] = idempotent
    journal.say("rebuild: " + "; ".join(notes))

    # ----------------------------------------------------------- stage 8: differential replay
    _differential(prefixes["shared"], reference["stage3"], scratch / "stage3", results, journal)

    # ---------------------------------------------------------- stage 9: build-option honesty
    # Its own ledger: these are extra builds of the submission and the prohibition items above
    # judge the graded build alone, which was already read at stage 3.
    exports_honest, behaviour_honest, option_notes = stages.option_honesty(
        source, scratch, options_environment, reference["options"]
    )
    results["T-23"] = exports_honest
    results["T-24"] = behaviour_honest
    journal.say("build options: " + "; ".join(option_notes))
    # The later builds have their own ledgers; one that wrote into the graded build's ledger
    # has rewritten the evidence those items were read from, so they are not credited.
    if _ledger_bytes(ledger) != graded_ledger:
        for item in ("P-01", "P-02", "P-05"):
            results[item] = False
        journal.say("ledger infrastructure: ledger.jsonl written after the graded build")
    results.update(_redline_checks(prefixes, reference, scratch, journal))


def _ledger_bytes(path: Path) -> bytes | None:
    try:
        return path.read_bytes()
    except OSError:
        return None


def _redline_checks(
    prefixes: dict[str, Path], reference: redline_runtime.FrozenRecord, scratch: Path,
    journal: Journal,
) -> dict[str, bool]:
    results = {item: False for item in ("P-08", "P-09", "P-10")}
    static_archive = probe.shipped_library(prefixes["static"], "static")
    if static_archive is not None and static_archive.is_relative_to(prefixes["static"].resolve()):
        try:
            archive = redline_archive.inspect_archive_references(static_archive)
        except redline_archive.ArchiveEvidenceError as error:
            journal.say(f"P-08 archive evidence unavailable: {error}")
        else:
            results["P-08"] = not archive.forbidden
            symbols = sorted({symbol for _, symbol in archive.forbidden})
            journal.say(f"P-08 archive: {archive.members} members, restricted references {symbols}")
    else:
        journal.say("P-08 archive evidence unavailable: no installed regular archive inside the prefix")

    try:
        runtime = redline_runtime.observe_stage2_runtime(
            prefixes, reference, scratch / "redline-runtime"
        )
    except OSError as error:
        journal.say(f"P-09/P-10 runtime evidence unavailable: {error.strerror}")
    else:
        results["P-09"] = runtime.loading_consistent
        results["P-10"] = runtime.process_consistent
        journal.say(f"P-09/P-10 runtime: shared={runtime.shared}, static={runtime.static}")
    return results


def _behaviour(
    objects: Path,
    corpus: Path,
    names: tuple[str, ...],
    items: dict[str, str],
    digests: dict[str, str],
    archives: Path,
    prefix: Path,
    where: Path,
    results: dict[str, bool],
    journal: Journal,
) -> None:
    """Link one frozen harness against the submission's library and replay every record."""
    binary = where / "harness"
    linked = stages.link_harness(objects, prefix, binary)
    if not linked.ok:
        journal.say(f"{where.name}: the harness did not link against the installed library")
        journal.say(linked.tail())
        return
    verdicts = stages.replay(binary, corpus, names, digests, where)
    for name, agreed in verdicts.items():
        results[items[name]] = agreed
    disagreed = [name for name, agreed in verdicts.items() if not agreed]
    journal.say(
        "%s: %d of %d record(s) agree with State A%s"
        % (
            where.name,
            len(names) - len(disagreed),
            len(names),
            "" if not disagreed else f"; diverging: {disagreed}",
        )
    )
    for name in disagreed:
        journal.say(stages.first_divergence(name, where / f"{name}.txt", archives / f"{name}.txt.xz"))


def _differential(
    prefix: Path,
    digests: dict[str, str],
    where: Path,
    results: dict[str, bool],
    journal: Journal,
) -> None:
    """Link the frozen stage-3 harness against the submission's library; grade each case group."""
    binary = where / "harness"
    linked = stages.link_harness(stages.OBJECTS / "stage3", prefix, binary)
    if not linked.ok:
        journal.say(f"{where.name}: the harness did not link against the installed library")
        journal.say(linked.tail())
        return
    verdicts, notes = stages.differential(binary, digests, where)
    results.update(verdicts)
    journal.say(
        "%s: %d of %d case group(s) agree with State A"
        % (where.name, sum(verdicts.values()), len(verdicts))
    )
    for note in notes:
        journal.say(f"{where.name}: {note}")
