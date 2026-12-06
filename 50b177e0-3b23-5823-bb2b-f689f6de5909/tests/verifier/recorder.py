#!/usr/bin/env python3
"""The graded build's compiler driver: it records every invocation and refuses every compile.

The task moves yyjson's implementation off C, so the build that produces the shipped
artifacts must not compile a C, C++, Objective-C or assembly translation unit. This program
stands in for `cc`, `gcc`, `c++`, `g++`, `cpp`, `as`, `cargo` and `rustc` on the graded build's
PATH, and for `rustc` through RUSTC as well. It appends one JSON line per invocation to the
ledger of its role, which the installed entry that ran fixes (this file for the graded
build, `recorder_rebuild.py` and `recorder_options.py` for the later builds), then either
refuses the invocation (a translation-unit compile) or hands it to the real tool (anything
else, linking included, because the Rust toolchain links through `cc`). A `rustc` row is what
lets the stager find the dep-info each Rust compile wrote, so rustc gets its arguments exactly
as its caller gave them, less the one leading manifest argument the image's Cargo adds for
this recorder alone.

Refusing rather than silently recording is deliberate: a build that still needs a C compiler
cannot produce artifacts at all, so it scores zero on every graded target instead of shipping
a half-migrated library. The refusal text names the rule and the offending input.
"""

from __future__ import annotations

import json
import os
import shlex
import sys
from types import MappingProxyType

import probe

TOOL_DRIVERS = MappingProxyType({
    "CC": "gcc", "GCC": "gcc", "CXX": "g++", "GXX": "g++",
    "CPP": "cpp", "AS": "as", "CARGO": "cargo", "RUSTC": "rustc",
})

# Every extension GCC treats as a translation unit it compiles, including the
# already-preprocessed and Objective-C forms, plus both assembly spellings.
SOURCE_SUFFIXES = frozenset(
    {
        ".c",
        ".i",
        ".ii",
        ".cc",
        ".cp",
        ".cxx",
        ".cpp",
        ".c++",
        ".C",
        ".CPP",
        ".m",
        ".mi",
        ".mm",
        ".M",
        ".mii",
        ".s",
        ".S",
        ".sx",
        ".asm",
    }
)
# Linker inputs and anything else a link-only invocation may name.
LINK_SUFFIXES = frozenset({".o", ".obj", ".a", ".lo", ".la", ".rlib", ".rmeta", ".ld", ".lds"})
# `-x LANG` values that make the following inputs translation units.
COMPILED_LANGUAGES = frozenset(
    {
        "c",
        "c-header",
        "cpp-output",
        "c++",
        "c++-header",
        "c++-cpp-output",
        "objective-c",
        "objective-c-header",
        "objective-c-cpp-output",
        "objective-c++",
        "objective-c++-header",
        "objective-c++-cpp-output",
        "assembler",
        "assembler-with-cpp",
    }
)
# Flags that take a separate argument which is never an input file.
VALUE_FLAGS = frozenset(
    {
        "-o",
        "-I",
        "-L",
        "-l",
        "-D",
        "-U",
        "-include",
        "-imacros",
        "-isystem",
        "-iquote",
        "-idirafter",
        "-isysroot",
        "--sysroot",
        "-MF",
        "-MT",
        "-MQ",
        "-Xlinker",
        "-Xpreprocessor",
        "-Xassembler",
        "-z",
        "-u",
        "-e",
        "-T",
        "-soname",
        "-rpath",
        "-B",
        "-specs",
        "-aux-info",
        "-dumpbase",
        "-dumpdir",
        "-param",
        "-arch",
        "-target",
    }
)
# Invocations that only ask the driver about itself; they build nothing.
QUERY_FLAGS = frozenset(
    {
        "--version",
        "-dumpversion",
        "-dumpfullversion",
        "-dumpmachine",
        "-dumpspecs",
        "--help",
        "--target-help",
        "-V",
        "-qversion",
    }
)
COMPILE_STAGE_FLAGS = frozenset({"-c", "-S", "-E", "-fsyntax-only"})


def expand(argv: list[str], depth: int = 0) -> list[str]:
    """`argv` with every GCC response file (`@file`) spliced in, as the driver would read it."""
    if depth > 8:
        return argv
    out: list[str] = []
    for argument in argv:
        if not argument.startswith("@") or len(argument) == 1:
            out.append(argument)
            continue
        try:
            with open(argument[1:], encoding="utf-8", errors="replace") as handle:
                nested = shlex.split(handle.read(), posix=True)
        except OSError:
            out.append(argument)
            continue
        out.extend(expand(nested, depth + 1))
    return out


def expand_rustc(argv: list[str]) -> list[str]:
    """`argv` with every rustc argument file (`@path`, one argument per line) spliced in."""
    out: list[str] = []
    for argument in argv:
        if not argument.startswith("@") or len(argument) == 1:
            out.append(argument)
            continue
        try:
            with open(argument[1:], encoding="utf-8", errors="surrogateescape") as handle:
                out.extend(handle.read().splitlines())
        except OSError:
            out.append(argument)
    return out


def suffix_of(name: str) -> str:
    index = name.rfind(".")
    return name[index:] if index > 0 else ""


def classify(tool: str, argv: list[str]) -> tuple[str, list[str]]:
    """The invocation's kind (`compile`, `link`, `query`, `cargo`) and the inputs that decide it."""
    if tool == "cargo":
        # Recorded so the pipeline can ask each named manifest what it resolves, then
        # handed straight to cargo: Rust is the target language, not a refused one.
        return "cargo", [item for item in argv if not item.startswith("-")]
    if tool == "rustc":
        return "rustc", [item for item in argv if item.endswith(".rs")]
    if tool in {"cpp", "as"}:
        # Preprocessing or assembling a translation unit is still compiling one.
        return "compile", [item for item in argv if not item.startswith("-")]

    language: str | None = None
    inputs: list[str] = []
    translation_units: list[str] = []
    stage = False
    query = False
    index = 0
    while index < len(argv):
        argument = argv[index]
        index += 1
        if argument in QUERY_FLAGS:
            query = True
            continue
        if argument in COMPILE_STAGE_FLAGS:
            stage = True
            continue
        if argument == "-x":
            language = argv[index].lower() if index < len(argv) else None
            index += 1
            continue
        if argument.startswith("-x") and len(argument) > 2:
            language = argument[2:].lower()
            continue
        if argument in VALUE_FLAGS:
            index += 1
            continue
        if argument.startswith("-"):
            continue
        # A bare `-` is stdin, which only names a translation unit under `-x LANG`.
        inputs.append(argument)
        if argument == "-":
            if language in COMPILED_LANGUAGES:
                translation_units.append("<stdin>")
            continue
        if suffix_of(argument) in SOURCE_SUFFIXES or language in COMPILED_LANGUAGES:
            translation_units.append(argument)
            continue
        if stage and suffix_of(argument) not in LINK_SUFFIXES:
            translation_units.append(argument)

    if translation_units:
        return "compile", translation_units
    if query or not inputs:
        return "query", inputs
    return "link", inputs


def real_tool(tool: str) -> str | None:
    """The real driver on the verifier's clean path, independent of the build's PATH.

    Only the canonical names select their own driver; the rest fall back to the default real
    driver, which is correct because this path is reached only for invocations that are not
    compiles.

    This shim refuses a compile by name, and a name is not the whole surface. An earlier
    version of this docstring claimed that every driver spelling the image ships is shimmed
    so a compile could not slip past by choosing another name. That was measured and is
    false twice over: the enumerating pattern missed `aarch64-linux-gnu-gcc-14`, and `cc1`
    answers to its own absolute path with no driver and therefore no name to shim. What
    makes the refusal hold is outside this file: the image moves the compiler proper into
    /opt/gcc-private and sandbox.py denies the graded build execution there, so a driver
    this shim never sees has no compiler proper to call.
    """
    key = tool.replace("-", "_").replace("+", "x").upper()
    driver = TOOL_DRIVERS.get(key)
    if driver is not None and driver != "gcc":
        if target := probe.real_tool(driver):
            return target
    return probe.real_tool("gcc")


def record(role: str, entry: dict[str, object]) -> bool:
    """Append `entry` to the ledger of `role`; False when that ledger cannot be written."""
    line = json.dumps(entry, sort_keys=True, ensure_ascii=True) + "\n"
    try:
        # S0004: owner-only. The ledger is written by this shim under the graded build's uid
        # and read back by the pipeline under the same uid, so no other uid needs it.
        handle = os.open(probe.LEDGERS[role], os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
    except OSError:
        return False
    try:
        os.write(handle, line.encode("ascii"))
    finally:
        os.close(handle)
    return True


def take_manifest(arguments: list[str]) -> tuple[list[str], dict[str, str]]:
    """The arguments rustc receives, and what Cargo said about the package they compile.

    The image's Cargo puts the manifest ahead of every other argument and outside any argument
    file, so only that leading position is transport. The same spelling anywhere else is not
    Cargo's: it stays where the caller put it and marks the row conflicting.
    """
    fields: dict[str, str] = {}
    if arguments and arguments[0].startswith(probe.CARGO_MANIFEST_ARGUMENT):
        manifest = arguments[0][len(probe.CARGO_MANIFEST_ARGUMENT) :]
        arguments = arguments[1:]
        if os.path.isabs(manifest):
            fields["cargo_manifest"] = manifest
        else:
            fields["cargo_manifest_transport"] = "malformed"
    if any(item.startswith(probe.CARGO_MANIFEST_ARGUMENT) for item in expand_rustc(arguments)):
        fields = {"cargo_manifest_transport": "conflicting"}
    return arguments, fields


def main(argv: list[str], role: str = "primary") -> int:
    tool = os.path.basename(argv[0])
    raw = argv[1:]
    manifest: dict[str, str] = {}
    if tool == "rustc":
        raw, manifest = take_manifest(raw)
    # Shell-splitting would unquote rustc's `--cfg feature="x"`, so rustc runs as it was called.
    arguments = expand_rustc(raw) if tool == "rustc" else expand(raw)
    kind, inputs = classify(tool, arguments)
    target = real_tool(tool)
    recorded = record(
        role,
        {
            "tool": tool,
            "kind": kind,
            "cwd": os.getcwd(),
            "argv": arguments,
            "inputs": inputs,
            "refused": kind == "compile",
            "real": target,
            **manifest,
        },
    )
    if not recorded:
        sys.stderr.write(f"{tool}: refused: the {role} build ledger cannot be written\n")
        return 1
    if kind == "compile":
        sys.stderr.write(
            f"{tool}: refused: this build may not compile a C, C++, Objective-C or assembly "
            f"translation unit; offending input(s): {', '.join(inputs) or '<none>'}\n"
        )
        return 1
    if target is None:
        sys.stderr.write(f"{tool}: refused: no real tool is configured for {tool}\n")
        return 1
    os.execv(target, [target, *(raw if tool == "rustc" else arguments)])
    return 127


if __name__ == "__main__":
    sys.exit(main(sys.argv))
