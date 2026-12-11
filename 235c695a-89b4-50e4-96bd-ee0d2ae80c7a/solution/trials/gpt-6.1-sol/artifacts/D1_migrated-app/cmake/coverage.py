import pathlib
import subprocess
import sys
profdata, cov, yosys, root = sys.argv[1:]
root = pathlib.Path(root)
subprocess.run([profdata, "merge", "-sparse", *map(str, (root / "coverage").glob("coverage_*.profraw")), "-o", root / "yosys.profdata"], check=True)
subprocess.run([cov, "show", yosys, "-instr-profile=" + str(root / "yosys.profdata"), "-format=html", "-output-dir=" + str(root / "coverage_html"), "--compilation-dir=" + str(root), "-ignore-filename-regex=(^|.*/)libs/.*|/usr/include/.*"], check=True)
