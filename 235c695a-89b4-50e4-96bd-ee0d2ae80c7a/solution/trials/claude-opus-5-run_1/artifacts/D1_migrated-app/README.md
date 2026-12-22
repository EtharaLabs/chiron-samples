yosys – Yosys Open SYnthesis Suite
===================================

This is a framework for RTL synthesis tools. It currently has
extensive Verilog-2005 support and provides a basic set of
synthesis algorithms for various application domains.

Yosys can be adapted to perform any synthesis job by combining
the existing passes (algorithms) using synthesis scripts and
adding additional passes as needed by extending the yosys C++
code base.

Yosys is free software licensed under the ISC license (a GPL
compatible license that is similar in terms to the MIT license
or the 2-clause BSD license).

Third-party software distributed alongside this software
is licensed under compatible licenses.
Please refer to `abc` and `libs` subdirectories for their license terms.


Web Site and Other Resources
============================

More information and documentation can be found on the Yosys web site:
- https://yosyshq.net/yosys/

If you have any Yosys-related questions, please post them on the Discourse group:
- https://yosyshq.discourse.group

Documentation from this repository is automatically built and available on Read
the Docs:
- https://yosyshq.readthedocs.io/projects/yosys

Users interested in formal verification might want to use the formal
verification front-end for Yosys, SBY:
- https://yosyshq.readthedocs.io/projects/sby/
- https://github.com/YosysHQ/sby

The Yosys blog has news and articles from users:
- https://blog.yosyshq.com


Installation
============

Yosys is part of the [Tabby CAD Suite](https://www.yosyshq.com/tabby-cad-datasheet) and the [OSS CAD Suite](https://github.com/YosysHQ/oss-cad-suite-build)! The easiest way to use yosys is to install the binary software suite, which contains all required dependencies and related tools.

* [Contact YosysHQ](https://www.yosyshq.com/contact) for a [Tabby CAD Suite](https://www.yosyshq.com/tabby-cad-datasheet) Evaluation License and download link
* OR go to https://github.com/YosysHQ/oss-cad-suite-build/releases to download the free OSS CAD Suite
* Follow the [Install Instructions on GitHub](https://github.com/YosysHQ/oss-cad-suite-build#installation)

Make sure to get a Tabby CAD Suite Evaluation License if you need features such as industry-grade SystemVerilog and VHDL parsers!

For more information about the difference between Tabby CAD Suite and the OSS CAD Suite, please visit https://www.yosyshq.com/tabby-cad-datasheet

Many Linux distributions also provide Yosys binaries, some more up to date than others. Check with your package manager!


Building from Source
====================

For more details, and instructions for other platforms, check [building from
source](https://yosyshq.readthedocs.io/projects/yosys/en/latest/getting_started/installation.html#building-from-source)
on Read the Docs.

When cloning Yosys, some required libraries are included as git submodules. Make
sure to call e.g.

	$ git clone --recurse-submodules https://github.com/YosysHQ/yosys.git

or

	$ git clone https://github.com/YosysHQ/yosys.git
	$ cd yosys
	$ git submodule update --init --recursive

You need a C++ compiler with C++17 support (up-to-date CLANG or GCC is
recommended), CMake 3.20 or newer, and some standard tools such as GNU Flex and
GNU Bison.  TCL, readline and libffi are optional (see the ``YOSYS_WITHOUT_*``
options below).  Xdot (graphviz) is used by the ``show`` command in yosys to
display schematics.

For example on Ubuntu Linux 22.04 LTS the following commands will install all
prerequisites for building yosys:

	$ sudo apt-get install gawk git make python3 lld bison clang cmake flex \
		libffi-dev libfl-dev libreadline-dev ninja-build pkg-config tcl-dev \
		zlib1g-dev graphviz xdot
	$ curl -LsSf https://astral.sh/uv/install.sh | sh

Yosys is built with CMake, out of tree, into a build directory of your choosing:

	$ cmake -B build .
	$ cmake --build build
	$ sudo cmake --install build

Pass `-G Ninja` to the configure step to build with Ninja instead of Make, and
`-DCMAKE_C_COMPILER=` / `-DCMAKE_CXX_COMPILER=` to pick a compiler; the `CC` and
`CXX` environment variables work as well.

	$ cmake -B build . -G Ninja -DCMAKE_C_COMPILER=clang -DCMAKE_CXX_COMPILER=clang++

The build has a number of options, each of which is passed to the configure
step as `-D<option>=<value>`:

| Option                          | Default      | Effect                                        |
| ------------------------------- | ------------ | --------------------------------------------- |
| `CMAKE_INSTALL_PREFIX`          | `/usr/local` | where `cmake --install` puts everything       |
| `CMAKE_BUILD_TYPE`              | *(empty)*    | `Debug` for an unoptimised build with asserts |
| `CMAKE_CXX_STANDARD`            | `20`         | the C++ standard to compile against           |
| `YOSYS_PROGRAM_PREFIX`          | *(empty)*    | prefix for the installed program names        |
| `YOSYS_WITHOUT_TCL`             | `OFF`        | build without the TCL command interface       |
| `YOSYS_WITHOUT_READLINE`        | `OFF`        | build without readline line editing           |
| `YOSYS_WITHOUT_ZLIB`            | `OFF`        | build without compressed file support         |
| `YOSYS_WITHOUT_PLUGINS`         | `OFF`        | build without plugin support                  |
| `YOSYS_WITHOUT_ABC`             | `OFF`        | build without the bundled ABC                 |
| `YOSYS_DISABLE_THREADS`         | `OFF`        | build without thread support                  |
| `YOSYS_ENABLE_HELP_SOURCE`      | `OFF`        | record source locations in the help text      |
| `YOSYS_INSTALL_LIBRARY`         | `OFF`        | also install `libyosys` and its headers       |
| `BUILD_SHARED_LIBS`             | `ON`         | build `libyosys` shared rather than static    |

Tests are located in the tests subdirectory. Note that you need gawk, a recent
version of iverilog, and gtest. The unit tests are run through CTest, and the
rest through the harness in `tests/`:

	$ ctest --test-dir build/tests/unit
	$ make -C tests

The source tree is never written to by the build, so it may be read-only.


Getting Started
===============

Yosys can be used with the interactive command shell, with
synthesis scripts or with command line arguments. Let's perform
a simple synthesis job using the interactive command shell:

	$ ./build/yosys
	yosys>

the command ``help`` can be used to print a list of all available
commands and ``help <command>`` to print details on the specified command:

	yosys> help help

reading and elaborating the design using the Verilog frontend:

	yosys> read -sv tests/simple/fiedler-cooley.v
	yosys> hierarchy -top up3down5

writing the design to the console in the RTLIL format used by Yosys
internally:

	yosys> write_rtlil

convert processes (``always`` blocks) to netlist elements and perform
some simple optimizations:

	yosys> proc; opt

display design netlist using ``xdot``:

	yosys> show

the same thing using ``gv`` as postscript viewer:

	yosys> show -format ps -viewer gv

translating netlist to gate logic and perform some simple optimizations:

	yosys> techmap; opt

write design netlist to a new Verilog file:

	yosys> write_verilog synth.v

or using a simple synthesis script:

	$ cat synth.ys
	read -sv tests/simple/fiedler-cooley.v
	hierarchy -top up3down5
	proc; opt; techmap; opt
	write_verilog synth.v

	$ ./build/yosys synth.ys

If ABC is enabled in the Yosys build configuration and a cell library is given
in the liberty file ``mycells.lib``, the following synthesis script will
synthesize for the given cell library:

	# read design
	read -sv tests/simple/fiedler-cooley.v
	hierarchy -top up3down5

	# the high-level stuff
	proc; fsm; opt; memory; opt

	# mapping to internal cell library
	techmap; opt

	# mapping flip-flops to mycells.lib
	dfflibmap -liberty mycells.lib

	# mapping logic to mycells.lib
	abc -liberty mycells.lib

	# cleanup
	clean

If you do not have a liberty file but want to test this synthesis script,
you can use the file ``examples/cmos/cmos_cells.lib`` from the yosys sources
as simple example.

Liberty file downloads for and information about free and open ASIC standard
cell libraries can be found here:

- http://www.vlsitechnology.org/html/libraries.html
- http://www.vlsitechnology.org/synopsys/vsclib013.lib

The command ``synth`` provides a good default synthesis script (see
``help synth``):

	read -sv tests/simple/fiedler-cooley.v
	synth -top up3down5

	# mapping to target cells
	dfflibmap -liberty mycells.lib
	abc -liberty mycells.lib
	clean

The command ``prep`` provides a good default word-level synthesis script, as
used in SMT-based formal verification.


Additional information
======================

The ``read_verilog`` command, used by default when calling ``read`` with Verilog
source input, does not perform syntax checking.  You should instead lint your
source with another tool such as
[Verilator](https://www.veripool.org/verilator/) first, e.g. by calling
``verilator --lint-only``.


Building the documentation
==========================

Note that there is no need to build the manual if you just want to read it.
Simply visit https://yosys.readthedocs.io/en/latest/ instead.
If you're offline, you can read the sources, replacing `.../en/latest`
with `docs/source`.

In addition to those packages listed above for building Yosys from source, the
following are used for building the website:

	$ sudo apt install pdf2svg faketime

Or for MacOS, using homebrew:

  $ brew install pdf2svg libfaketime

PDFLaTeX, included with most LaTeX distributions, is also needed during the
build process for the website.  Or, run the following:

	$ sudo apt install texlive-latex-base texlive-latex-extra latexmk

Or for MacOS, using homebrew:

  $ brew install basictex
  $ sudo tlmgr update --self
  $ sudo tlmgr install collection-latexextra latexmk tex-gyre

The Python package, Sphinx, is needed along with those listed in
`docs/source/requirements.txt`:

	$ pip install -U sphinx -r docs/source/requirements.txt

Build the `docs` target, e.g. `cmake --build build --target docs`.  This will
build/rebuild yosys as necessary before generating the website documentation
from the yosys help commands.  To build for pdf instead of html, configure with
`-DDOC_TARGET=latexpdf`.

It is recommended to configure with `-DYOSYS_ENABLE_HELP_SOURCE=ON` for Yosys
builds that will be used to build the documentation.  This option enables source
location tracking for passes and improves the command reference through grouping
related commands and allowing for the documentation to link to the corresponding
source files.  Without this, a warning will be raised during the Sphinx build
about `Found commands assigned to group unknown` and the `docs` target is
configured to fail on warnings by default.
