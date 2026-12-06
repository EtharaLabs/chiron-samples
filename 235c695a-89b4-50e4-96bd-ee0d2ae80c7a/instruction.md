# Port Yosys from a GNU Make build to CMake

## Starting point

Inside the container, `/app` contains Yosys, and its present build is driven by GNU Make: the
root `Makefile`, the `Makefile.inc` fragments that file pulls in, and the makefiles that ship
with ABC. Both the `abc` submodule and the `libs/cxxopts` submodule sit here as ordinary
directories, and nothing in the tree stores git metadata.

Your job is to retire that Make build and stand up a CMake build in its place, bring the CI
workflows and the Python wheel packaging across to the new build, and leave every artefact the
build emits behaving precisely as it already does.

Nothing reaches the network; every tool the work calls for is already present. That set includes
CMake 3.28, Ninja 1.11, clang 18 (installed as the default `clang` and `clang++`), gcc 13,
clang-14, gcc-11, the g++-12 headers, bison, flex, Python 3.12 together with `pip` and `venv`,
GoogleTest, readline, libffi, zlib, Tcl 8.6, pkg-config, Icarus Verilog, `vcd2fst`, graphviz, and
git. `/opt/wasi-sdk` holds WASI SDK 33, while `/opt/wheelhouse` is an on-disk wheel directory
stocked with setuptools, wheel, packaging, pybind11, and cxxheaderparser.

## What must stay identical

The behaviour to preserve is that of the Make build the way CI exercises it, run out of its own
`build/` directory: `make -f ../Makefile config-clang`, then `make -f ../Makefile`, followed by
`make -f ../Makefile unit-test` and `make -f ../Makefile install PREFIX=/usr/local`. Because this
image ships neither `make` nor `gmake`, that build cannot actually execute here; its makefiles,
together with the `make`-driven harnesses kept in `tests/` and `docs/`, stand as the
authoritative record of what it did. Your CMake build must reproduce that behaviour at its
default configuration and under each option of the invocation list below, configured the same
way. What has to come out identical:

- the help text emitted for every command and every cell, the usage text of each installed
  program, and the results the test harness obtains when it synthesises, simulates, or formally
  verifies designs;
- `yosys -V` (the version banner) byte for byte, under every compiler and configuration, including
  the compiler name, version and flags exactly as the Make build composes them, and likewise
  wherever the banner is written into a file; the collection of features compiled in, and every
  byte the binaries emit;
- whatever `yosys-config` reports, whether invoked inside the build directory or after
  installation;
- the installed files: which are present, their contents and permission modes, which binaries
  end up stripped, and the headers plus data placed under `share/`;
- for every ELF file, its dynamic dependencies, its SONAME, its RUNPATH or RPATH, the symbols it
  exports, and whether a `.debug_info` section (debug information) and a `.symtab` section (symbol
  table) are present;
- the unit test results, the verdict of the test harness, and the documentation examples;
- the global symbols carried by the static library, the WebAssembly module, and the Python wheel.

A note on version strings: with no git metadata around, the build names itself `0.66+post` when
`git` is installed yet locates no repository, and `0.66` when it is built from a `git archive`
export with `git` kept off `PATH`. A few things vary by nature and so are not held to the same
identical standard: the build, install, and scratch paths, all timings, and the copy of the
banner a run repeats inside its log (the banner itself still follows the rule above). In the same
spirit, the length of a string sitting inside a template argument (`A<n>_c`) does not matter among
exported symbol names.

## Invocations the build must support

Each run below must work offline, under an unprivileged account, in a clean copy of the tree: no
step may reach the network or require root. Throughout, `<N>` stands for the CPU count (the CPU affinity, bounded by the quota
recorded in `/sys/fs/cgroup/cpu.max`) and `<dir>` for a scratch directory. The CMake build has to
behave correctly under every one of them.

1. Default configure, build, unit tests, and staged install. Configure via
   `cmake -B build . -G Ninja -DCMAKE_C_COMPILER=clang -DCMAKE_CXX_COMPILER=clang++`; compile with
   `cmake --build build -j<N>`; run the unit tests through `ctest --test-dir build/tests/unit`
   while `GTEST_OUTPUT=json:<dir>/` is exported, so that each GoogleTest binary beneath
   `tests/unit` deposits its JSON there (any test whose `status` is `NOTRUN` or whose `result` is
   `SKIPPED` need not match); and stage the install using `cmake --install build --prefix /usr/local`
   with `DESTDIR=<dir>`. That staged tree is then relocated to `/usr/local`, and from there its
   programs and its `yosys-config` are what the remaining runs rely on.
2. Inside `build/`, the CI artifact is assembled by
   `tar -cvf build.tar share/ yosys yosys-* libyosys.so`.
3. Three CI jobs run back against that artifact. The test job unpacks it into the `build/` of a
   copy whose `abc` and `libs/cxxopts` are empty directories, invokes `./build/yosys-config`, and
   then runs `make -C tests -j<N> vanilla-test SEED=1`. The cell job unpacks it at the root of
   such a copy and runs `./yosys -p '<script>'` once per `test_cell` script belonging to the
   `test-cells` job. The documentation job unpacks it into `build/` and runs
   `make -C docs test -j<N>`.
4. The harness as `/app` currently carries it, unedited, must pass `make -C tests -j<N> vanilla-test`
   over the result of step 1, once that result is arranged at the tree root exactly as the
   artifact arranges it (`share/`, `yosys`, `yosys-*`, `libyosys.so`).
5. Things that consume the installed tree: a plugin compiled through
   `yosys-config --build plugin.so plugin.cc` and then loaded by `yosys -m ./plugin.so`; a C++
   program compiled with `clang++ $(yosys-config --cxxflags) ... -L<build> -lyosys $(yosys-config --ldlibs)`
   and executed under `LD_LIBRARY_PATH=<build>`; the installed `yosys-witness`, `yosys-smtbmc`,
   `yosys-abc`, and `yosys-filterlib`; and the dumps produced by
   `yosys -Q -T -p 'help -dump-cmds-json <file>'` and by `help -dump-cells-json`.
6. Configure-only option builds:
   `cmake -B <dir> -S <tree> -G Ninja -DCMAKE_C_COMPILER=clang -DCMAKE_CXX_COMPILER=clang++ <option>`,
   then `<dir>/yosys-config --cxxflags`, `--linkflags`, `--libs`, `--bindir`, and `--datdir`.
   Configuration on its own must deposit `yosys-config` in the build directory, its filename
   picking up the program prefix whenever one is in force, the same way `make yosys-config` once
   yielded it with nothing compiled. Every option appears below next to its default and the make
   variable it stands in for:
   - `-DYOSYS_WITHOUT_TCL=ON` (default `OFF`), in place of `ENABLE_TCL=0`;
   - `-DYOSYS_WITHOUT_READLINE=ON` (default `OFF`), in place of `ENABLE_READLINE=0`;
   - `-DYOSYS_WITHOUT_ZLIB=ON` (default `OFF`), in place of `ENABLE_ZLIB=0`;
   - `-DYOSYS_WITHOUT_PLUGINS=ON` (default `OFF`), in place of `ENABLE_PLUGINS=0`;
   - `-DYOSYS_WITHOUT_ABC=ON` (default `OFF`), in place of `ENABLE_ABC=0`;
   - `-DYOSYS_DISABLE_THREADS=ON` (default `OFF`), in place of `ENABLE_THREADS=0`;
   - `-DYOSYS_ENABLE_HELP_SOURCE=ON` (default `OFF`), in place of `ENABLE_HELP_SOURCE=1`;
   - `-DCMAKE_BUILD_TYPE=Debug` (empty by default), in place of `ENABLE_DEBUG=1`;
   - `-DCMAKE_INSTALL_PREFIX=/opt/yosys` (defaulting to `/usr/local`), in place of
     `PREFIX=/opt/yosys`;
   - `-DYOSYS_PROGRAM_PREFIX=gr-` (empty by default), in place of `PROGRAM_PREFIX=gr-`;
   - `-DCMAKE_CXX_STANDARD=23` (default `20`), in place of `CXXSTD=c++23`;
   - `-DYOSYS_INSTALL_LIBRARY=ON` (default `OFF`), in place of `ENABLE_LIBYOSYS=1`;
   - `-DBUILD_SHARED_LIBS=OFF` (default `ON`), in place of `ENABLE_LIBYOSYS_STATIC=1`.
7. A full second build-and-install pass, configured with
   `-DCMAKE_INSTALL_PREFIX=/opt/yosys -DYOSYS_PROGRAM_PREFIX=gr- -DYOSYS_INSTALL_LIBRARY=ON -DYOSYS_WITHOUT_ABC=ON`,
   then `cmake --build build -j<N>` and `cmake --install build` carrying `DESTDIR=<dir>`. The
   static library is obtained from `-DBUILD_SHARED_LIBS=OFF` via
   `cmake --build <dir> --target libyosys`, and `<dir>/libyosys.a` must exist afterward.
8. Whichever `test-compile` matrix entries this machine is able to run, each setting `CC`, `CXX`,
   and `CXXFLAGS` the way the job does and placing the matrix compiler ahead on `PATH` as
   `clang`/`clang++` or `gcc`/`g++`: clang-14 using
   `CXXFLAGS=--gcc-toolchain=/usr -isystem /usr/include/c++/12 -isystem /usr/include/<triplet>/c++/12`,
   where `<triplet>` is either `x86_64-linux-gnu` or `aarch64-linux-gnu`, and gcc-11 using
   `CXXFLAGS=-Wp,-D_GLIBCXX_ASSERTIONS`. Both of these run
   `cmake -B build -G Ninja -DCMAKE_CXX_STANDARD=20 .` and
   `cmake --build build --target yosys -j<N>`.
9. The sanitizer job, under `ASAN_OPTIONS=halt_on_error=1` and `UBSAN_OPTIONS=halt_on_error=1`:
   `cmake -B build . -G Ninja -DCMAKE_C_COMPILER=clang -DCMAKE_CXX_COMPILER=clang++ -DCMAKE_BUILD_TYPE=Sanitize -DSANITIZE=undefined,address`,
   then `cmake --build build -j<N>`, and finally `make -C tests -j<N> vanilla-test SEED=1` within
   that very tree.
10. The WASI job, set up as the job sets it up, with `/opt/wasi-sdk/bin` leading on `PATH` and
    flex's `FlexLexer.h` reachable in `<flex-prefix>/include`:
    `cmake -B build -G Ninja -DCMAKE_TOOLCHAIN_FILE=/opt/wasi-sdk/share/cmake/wasi-sdk-p1.cmake -DCMAKE_INSTALL_PREFIX=/ -DYOSYS_WITHOUT_TCL=ON -DYOSYS_WITHOUT_READLINE=ON -DYOSYS_WITHOUT_PLUGINS=ON -DYOSYS_WITHOUT_ZLIB=ON -DCMAKE_CXX_FLAGS=-I<flex-prefix>/include "-DCMAKE_EXE_LINKER_FLAGS=-Wl,-z,stack-size=8388608 -Wl,--stack-first -Wl,--strip-all" .`
    and `cmake --build build -j<N>`. Each `build/*.wasm` must come out as the job produces it
    today.
11. The wheel, produced offline by pip with `CC=clang` and `CXX=clang++`:
    `python3 -m pip wheel --no-index --find-links /opt/wheelhouse --no-deps -w <dir> .`. These
    must agree: its name, its file list, its metadata (the long description among them), `WHEEL`
    and `top_level.txt`, the payload it packages (`pyosys/__init__.py` and the whole of
    `pyosys/share/`), and the ELF facts (type, needed libraries, soname, runpath, rpath, debug
    sections, symbol table) of `pyosys/libyosys.so` and of `pyosys/yosys-abc`. The wheel must
    afterward install into a fresh venv, import, and satisfy `tests/pyosys` run against it.
12. The vendored source package: the tree is committed into a throwaway repository with
    `.gitcommit` set back to `$Format:%H$`, exported through `git archive`, and built with `git`
    kept off `PATH`, using
    `cmake -B build . -G Ninja -DCMAKE_C_COMPILER=clang -DCMAKE_CXX_COMPILER=clang++` and
    `cmake --build build --target yosys -j<N>`.

## Other situations the build must handle

The CMake build must also behave as the Make build did in these situations: other designs and
inputs; full builds and installs at the step-6 options (a debug build; Tcl, readline, zlib, and
plugins turned off; a different install prefix); installed programs and libraries used after
the installation has been moved and the build directory is gone; a binary moved out of the
build directory; a read-only source tree built into a separate build directory; a build inside
a git checkout of the tree; the WASI build without the job's linker flags; and a rebuild after
tree or build-directory files were changed or removed, or with nothing changed.

## Rules the port must honour

- **Nothing of the Make build survives.** Delete the top-level `Makefile`, each `Makefile.inc`
  living outside `abc/`, and whatever else forms part of the Make build of Yosys or of ABC. The
  root must hold no `Makefile`, `makefile`, `GNUmakefile`, or `Makefile.conf`, and no
  `Makefile.inc` or `Makefile.conf` outside `abc/` and `libs/cxxopts/`. Not one of the workflows,
  actions, packaging scripts, `flake.nix`, `nix/*.nix`, or the `Brewfile` may call `make` on the
  repository root, on `abc/`, or on a makefile under either. The following Make uses are permitted
  to remain: `tests/Makefile`, `tests/common.mk`, `tests/sva/Makefile`, `tests/unit/Makefile`,
  the Sphinx and code-example makefiles beneath `docs/`, `examples/osu035/Makefile`,
  `examples/smtbmc/Makefile`, the makefiles belonging to `libs/bigint`, `libs/ezsat`, and
  `libs/subcircuit`, the contents of `abc/` and `libs/cxxopts/`, workflow steps that drive the
  test or documentation harness via `make -C tests` or `make -C docs`, and `make` invoked to
  build third-party sources.
- **CMake drives the whole build.** The build consists of the `CMakeLists.txt` files plus the
  CMake modules they pull in. Configuration, compilation, and installation must never spin up a
  `make` process, ABC not excepted: no CMake file and no script the build executes may start
  `make`, `gmake`, `${CMAKE_MAKE_PROGRAM}`, or `$(MAKE)`, whether through `execute_process`,
  `add_custom_command`, `add_custom_target`, or any other mechanism, except when it drives the
  test or documentation harness in `tests/` or `docs/`; and `ExternalProject` and `FetchContent`
  go unused entirely. CMake's native rules must link the `yosys` and `yosys-abc` executables and
  `libyosys` from objects CMake compiles itself, and the former build is never wrapped, replayed,
  or invoked in any guise.
- **No remnant of the old build is bundled in.** The tree must not pick up any copy of the Make
  build or of whatever it generated or built (parser and lexer sources, the version source,
  generated help, generated techmap libraries, binaries, objects, archives), under any name or in
  any encoding. Generated sources come into being as the build runs.
- **The build reacts only to its own inputs.** Nothing in the tree, the scripts of the build
  included, may hunt for, read, or tailor its behaviour to its surroundings: what the build
  produces follows from the source tree, the configuration options, and the tools CMake
  discovers, and from nothing else about the machine.
- **Portability.** Tools, libraries, and include directories must be located by way of CMake's
  own discovery, its variables, and the install prefix, and never by an absolute path specific to
  this machine (a `#!/usr/bin/env` shebang is acceptable).
- **The CI workflows retain their shape.** Each workflow holds on to its triggers, its `if`
  conditions, its concurrency, permissions, and duplicate-run skipping, its jobs, runner labels,
  matrix entries, and `needs` edges, together with the artifacts its `actions/upload-artifact` and
  `actions/download-artifact` steps hand onward, by name; every step that once drove the Make
  build must drive the CMake build to the same end. No failure the original would have surfaced
  may be swept away: no `|| true`, `continue-on-error`, `set +e`, or disregarded exit status
  absent from the original, no build, test, or check command removed, and no sanitizer, warning,
  or test option softened. There is a single exception, `vs-prep` in `extra-builds.yml`, whose
  only purpose was preparing sources for the Make build: it may be dropped, along with its
  `vcxsrc` artifact and the `needs` edge aimed at it. The jobs this environment cannot execute
  (macOS, Windows, Nix, self-hosted, Verific, CodeQL, cibuildwheel, publishing) are migrated from
  their text, and every rule above binds them exactly as it binds the jobs that do run here.
- **The tests keep their full strength.** The harness under `tests/` must not drop, skip, or
  relax any test, expected output, reference file, or comparison; redirecting it at the new build
  directory and the new program names is the expected adjustment, and the drivers under both
  `tests/` and `docs/` (every makefile and `common.mk` under `docs/`, and
  `docs/tests/macro_commands.py`) must follow the `build/` layout.
- **The packaging configuration persists.** The wheel workflow and its scripts retain their
  cibuildwheel version, their build and skip selectors, their Python versions, their runner
  matrix, their manylinux images, the dependencies they stage ahead of building, and the wheel
  test command; only the commands that actually build Yosys are allowed to change. The Python
  package continues to draw its version from the build's own definition of the Yosys version, just
  as it draws it from the `Makefile` at present.

## Deliverable contents

The port is the source tree in `/app`. It must be complete without `.git`, build outputs and
caches, and nothing it needs may live only in them. These are build outputs and caches, not part
of the port: the root entries `build`, `share`, `yosys`, `yosys-abc`, `yosys-config`,
`yosys-filterlib`, `yosys-smtbmc`, `yosys-witness`, `libyosys.so`, `libyosys.a`, `dist`, `venv`,
`.venv`, `.cache`, `Testing`, `compile_commands.json`, and `build.tar`; every `CMakeFiles`,
`__pycache__`, `.pytest_cache`, `.mypy_cache`, `_skbuild`, or `*.egg-info` directory; every
`*.o`, `*.d`, `*.a`, `*.so`, `*.so.*`, `*.pyc`, `*.pyo`, `CMakeCache.txt`, `*.ninja`,
`.ninja_deps`, `.ninja_log`, `cmake_install.cmake`, `CTestTestfile.cmake`, or `*.whl` file; and,
within `tests/<dir>/`, the test outputs, namely `*.result`, `*.log`, `*.err`, and `*.out` files,
`run-test.mk`, and the `Makefile` of any directory whose `generate_mk.py` writes one. The port
must not depend on file ownership, or on any mode other than `0755` for directories and for
files that begin with `#!` or are executable at the same path in the current tree, and `0644`
for every other file.
