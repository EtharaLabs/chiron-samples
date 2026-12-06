"""Prepare the generated documentation inputs from the native build."""
import difflib
import pathlib
import shutil
import subprocess
import sys

yosys = pathlib.Path(sys.argv[1])
root = pathlib.Path(sys.argv[2])
out = root / "docs/source/generated"
out.mkdir(parents=True, exist_ok=True)
for kind in ("cmds", "cells"):
    subprocess.run([yosys, "-p", f"help -dump-{kind}-json {out / (kind + '.json')}"], check=True)
for command in ("chformal",):
    subprocess.run([yosys, "-qQT", "-h", command, "-l", out / (command + ".log")], check=True)
shutil.copy(root / "passes/cmds/chformal.cc", out)
(out / "functional").mkdir(exist_ok=True)
shutil.copy(root / "backends/functional/smtlib.cc", out / "functional")
a = (root / "backends/functional/smtlib.cc").read_text().splitlines(True)
b = (root / "backends/functional/smtlib_rosette.cc").read_text().splitlines(True)
(out / "functional/rosette.diff").write_text("".join(difflib.unified_diff(a, b, n=20)))
for name in ("yosys", "yosys-smtbmc", "yosys-witness", "yosys-config", "yosys-filterlib", "yosys-abc"):
    program = yosys.parent / (yosys.name.removesuffix("yosys") + name)
    if not program.exists():
        continue
    result = subprocess.run([program, "--help"], capture_output=True)
    if name not in ("yosys-filterlib", "yosys-abc"):
        result.check_returncode()
    (out / name).write_bytes(result.stderr if name in ("yosys-filterlib", "yosys-abc") else result.stdout)
subprocess.run(["make", "-C", root / "docs", "gen"], check=True)
