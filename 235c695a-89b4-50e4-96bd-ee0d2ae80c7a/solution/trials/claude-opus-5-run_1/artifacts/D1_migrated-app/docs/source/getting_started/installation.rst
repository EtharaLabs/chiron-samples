Installation
------------

This document will guide you through the process of installing Yosys.

CAD suite(s)
~~~~~~~~~~~~

Yosys is part of the `Tabby CAD Suite
<https://www.yosyshq.com/tabby-cad-datasheet>`_ and the `OSS CAD Suite
<https://github.com/YosysHQ/oss-cad-suite-build>`_! The easiest way to use yosys
is to install the binary software suite, which contains all required
dependencies and related tools.

* `Contact YosysHQ <https://www.yosyshq.com/contact>`_ for a `Tabby CAD Suite
  <https://www.yosyshq.com/tabby-cad-datasheet>`_ Evaluation License and
  download link
* OR go to https://github.com/YosysHQ/oss-cad-suite-build/releases to download
  the free OSS CAD Suite
* Follow the `Install Instructions on GitHub
  <https://github.com/YosysHQ/oss-cad-suite-build#installation>`_

Make sure to get a Tabby CAD Suite Evaluation License if you need features such
as industry-grade SystemVerilog and VHDL parsers!

For more information about the difference between Tabby CAD Suite and the OSS
CAD Suite, please visit https://www.yosyshq.com/tabby-cad-datasheet

Many Linux distributions also provide Yosys binaries, some more up to date than
others. Check with your package manager!

Targeted architectures
^^^^^^^^^^^^^^^^^^^^^^

The `OSS CAD Suite`_ releases `nightly builds`_ for the following architectures:

- **linux-x64** - Most personal Linux based computers
- **darwin-x64** - macOS 12 or later with Intel CPU
- **darwin-arm64** - macOS 12 or later with M1/M2 CPU
- **windows-x64** - Targeted for Windows 10 and 11
- **linux-arm64** - Devices such as Raspberry Pi with 64bit OS

For more information about the targeted architectures, and the current build
status, check the `OSS CAD Suite`_ git repository.

.. _OSS CAD Suite: https://github.com/YosysHQ/oss-cad-suite-build
.. _nightly builds: https://github.com/YosysHQ/oss-cad-suite-build/releases/latest

Building from source
~~~~~~~~~~~~~~~~~~~~

The Yosys source files can be obtained from the `YosysHQ/Yosys git repository`_.
`ABC`_ and some of the other libraries used are included as git submodules.  To
clone these submodules at the same time, use e.g.:

.. code:: console

   git clone --recurse-submodules https://github.com/YosysHQ/yosys.git  # ..or..
   git clone https://github.com/YosysHQ/yosys.git
   cd yosys
   git submodule update --init --recursive

.. _YosysHQ/Yosys git repository: https://github.com/yosyshq/yosys/
.. _ABC: https://github.com/berkeley-abc/abc

.. note::

   As of Yosys v0.47, releases include a ``yosys.tar.gz`` file which includes
   all source code and all sub-modules in a single archive.  This can be used as
   an alternative which does not rely on ``git``.

Supported platforms
^^^^^^^^^^^^^^^^^^^

The following platforms are supported and regularly tested:

- Linux
- macOS

Other platforms which may work, but instructions may not be up to date and are
not regularly tested:

- FreeBSD
- WSL
- Windows with (e.g.) Cygwin

Build prerequisites
^^^^^^^^^^^^^^^^^^^

A C++ compiler with C++20 support is required as well as some standard tools
such as GNU Flex, GNU Bison (>=3.8), CMake (>=3.20), and Python (>=3.11). Some
additional tools: readline, libffi, Tcl and zlib; are optional but enabled by
default (see the :makevar:`YOSYS_WITHOUT_*` options below). Graphviz and Xdot
are used by the `show` command to display schematics.

Installing all prerequisites:

.. tab:: Ubuntu 22.04

   .. code:: console

      sudo apt-get install gawk git make python3 lld bison clang cmake flex \
         libffi-dev libfl-dev libreadline-dev ninja-build pkg-config tcl-dev \
         zlib1g-dev graphviz xdot
      curl -LsSf https://astral.sh/uv/install.sh | sh

.. tab:: macOS 13 (with Homebrew)

   .. code:: console

      brew tap Homebrew/bundle && brew bundle

.. tab:: MacPorts

   .. code:: console

      sudo port install bison cmake flex readline gawk libffi graphviz \
         ninja pkgconfig python311 zlib tcl

.. tab:: FreeBSD

   .. code:: console

      pkg install bison cmake flex readline gawk libffi graphviz \
         ninja pkgconf python311 tcl-wrapper

   .. note:: On FreeBSD system use gmake instead of make when running the test
      harness: ``MAKE=gmake CXX=cxx CC=cc gmake -C tests``

.. tab:: Cygwin

   Use the following command to install all prerequisites, or select these
   additional packages:

   .. code:: console

      setup-x86_64.exe -q --packages=bison,cmake,flex,gcc-core,gcc-g++,git,libffi-devel,libreadline-devel,make,ninja,pkg-config,python3,tcl-devel,zlib-devel

   .. warning::

      As of this writing, Cygwin only supports up to Python 3.9.16 while the
      minimum required version of Python is 3.11.  This means that Cygwin is not
      compatible with many of the Python-based frontends.  While this does not
      currently prevent Yosys itself from working, no guarantees are made for
      continued support.  You may also need to configure with
      ``-DCMAKE_CXX_STANDARD=17 -DCMAKE_CXX_EXTENSIONS=ON`` to resolve a missing
      ``strdup`` function when using gcc.  It is instead recommended to use
      Windows Subsystem for Linux (WSL) and follow the instructions for
      Ubuntu.

.. 
   tab:: MSYS2 (MINGW64)

   .. code:: console

      pacman -S bison cmake flex mingw-w64-x86_64-gcc git libffi-devel libreadline-devel make ninja pkg-config python3 tcl-devel zlib-devel

   Not that I can get this to work; it's failing during ld with what looks like
   math library issues: ``multiple definition of `tanh'`` and
   ``undefined reference to `__imp_acosh'``, as well as issues in `aiger2` with
   ``seekg`` et al not being available.

   .. note::

      Point ``-DCMAKE_C_COMPILER`` and ``-DCMAKE_CXX_COMPILER`` at the
      ``mingw-w64-x86_64-`` prefixed compiler in order to allow compiled exe
      files to be run without an MSYS2 shell.

Build configuration
^^^^^^^^^^^^^^^^^^^

The Yosys build is driven by CMake, and uses a number of cache variables which
influence the build process.  Each is given to the configure step as
``-D<name>=<value>``; the build directory remembers them, so they only need to
be repeated when they change:

.. code:: console

   cmake -B build . -DYOSYS_WITHOUT_ZLIB=ON

The options specific to Yosys are:

.. list-table::
   :header-rows: 1

   * - Option
     - Default
     - Effect
   * - :makevar:`YOSYS_WITHOUT_TCL`
     - ``OFF``
     - Build without the Tcl command interface.
   * - :makevar:`YOSYS_WITHOUT_READLINE`
     - ``OFF``
     - Build without readline line editing.
   * - :makevar:`YOSYS_WITHOUT_ZLIB`
     - ``OFF``
     - Build without support for compressed files.
   * - :makevar:`YOSYS_WITHOUT_PLUGINS`
     - ``OFF``
     - Build without plugin support.
   * - :makevar:`YOSYS_WITHOUT_ABC`
     - ``OFF``
     - Build without the bundled `ABC`_.
   * - :makevar:`YOSYS_DISABLE_THREADS`
     - ``OFF``
     - Build without thread support.
   * - :makevar:`YOSYS_ENABLE_HELP_SOURCE`
     - ``OFF``
     - Record source locations in the help text.
   * - :makevar:`YOSYS_PROGRAM_PREFIX`
     - *(empty)*
     - Prefix added to each installed program name.
   * - :makevar:`YOSYS_INSTALL_LIBRARY`
     - ``OFF``
     - Also install ``libyosys`` and the Yosys headers.
   * - :makevar:`YOSYS_ABCEXTERNAL`
     - *(empty)*
     - Use an ABC that is already installed, instead of the bundled one.
   * - :makevar:`YOSYS_ENABLE_LTO`
     - ``OFF``
     - Build with link time optimisation.
   * - :makevar:`YOSYS_ENABLE_PYTHON`
     - ``OFF``
     - Build the ``pyosys`` Python bindings.

CMake's own cache variables apply as well, in particular
:makevar:`CMAKE_INSTALL_PREFIX` (where ``cmake --install`` puts everything,
``/usr/local`` by default), :makevar:`CMAKE_BUILD_TYPE` (set it to ``Debug`` for
an unoptimised build with assertions and without stripping),
:makevar:`CMAKE_CXX_STANDARD` (``20`` by default) and
:makevar:`BUILD_SHARED_LIBS` (``ON``; turn it off for a static ``libyosys.a``).

To use a different compiler than the default when building, set
:makevar:`CMAKE_C_COMPILER` and :makevar:`CMAKE_CXX_COMPILER`, or the ``CC`` and
``CXX`` environment variables:

.. code:: console

   cmake -B build . -DCMAKE_C_COMPILER=gcc-11 -DCMAKE_CXX_COMPILER=g++-11

.. note::

   To build through a compiler cache, use
   ``-DCMAKE_CXX_COMPILER_LAUNCHER=ccache`` rather than naming ``ccache`` as the
   compiler.

If you have clang, and (a compatible version of) ``ld.lld`` available in PATH,
it's recommended to speed up incremental builds with lld by enabling LTO with
``-DYOSYS_ENABLE_LTO=ON``.  On macOS, LTO requires using clang from homebrew
rather than clang from xcode.  For example:

.. code:: console

   cmake -B build . -DYOSYS_ENABLE_LTO=ON \
      -DCMAKE_CXX_COMPILER=$(brew --prefix)/opt/llvm/bin/clang++

By default, building (and installing) yosys will build (and install) `ABC`_,
using :program:`yosys-abc` as the executable name.  To use an existing ABC
executable instead, set the :makevar:`YOSYS_ABCEXTERNAL` cache variable to point
to the desired executable.

Running the build system
^^^^^^^^^^^^^^^^^^^^^^^^

From the root ``yosys`` directory, call the following commands:

.. code:: console

   cmake -B build .
   cmake --build build
   sudo cmake --install build

The build directory is kept separate from the sources, so the source tree may be
read-only.  Pass ``-G Ninja`` to the configure step to build with Ninja, and
``-j<N>`` to the build step to choose how many compiles run at once.

.. seealso::

   Refer to :doc:`/yosys_internals/extending_yosys/test_suites` for details on
   testing Yosys once compiled.

Source tree and build system
~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The Yosys source tree is organized into the following top-level
directories:

``backends/``
   This directory contains a subdirectory for each of the backend modules.

``docs/``
   Contains the source for this documentation, including images and sample code.

``examples/``
   Contains example code for using Yosys with some other tools including a demo
   of the Yosys Python api, and synthesizing for various toolchains such as
   Intel and Anlogic.

``frontends/``
   This directory contains a subdirectory for each of the frontend modules.

``kernel/``
   This directory contains all the core functionality of Yosys. This includes
   the functions and definitions for working with the RTLIL data structures
   (:file:`rtlil.{h|cc}`), the ``main()`` function (:file:`driver.cc`), the
   internal framework for generating log messages (:file:`log.{h|cc}`), the
   internal framework for registering and calling passes
   (:file:`register.{h|cc}`), some core commands that are not really passes
   (:file:`select.cc`, :file:`show.cc`, …) and a couple of other small utility
   libraries.

``libs/``
   Libraries packaged with Yosys builds are contained in this folder.  See
   :doc:`/appendix/auxlibs`.

``misc/``
   Other miscellany which doesn't fit anywhere else.

``passes/``
   This directory contains a subdirectory for each pass or group of passes. For
   example as of this writing the directory :file:`passes/hierarchy/` contains
   the code for three passes: `hierarchy`, `submod`, and `uniquify`.

``techlibs/``
   This directory contains simulation models and standard implementations for
   the cells from the internal cell library.

``tests/``
   This directory contains the suite of unit tests and regression tests used by
   Yosys.  See :doc:`/yosys_internals/extending_yosys/test_suites`.

The top-level :file:`CMakeLists.txt` includes
:file:`frontends/sources.cmake`, :file:`passes/sources.cmake` and
:file:`backends/sources.cmake`, each of which in turn includes the
:file:`sources.cmake` of every subdirectory. So when extending Yosys it is
enough to create a new directory in :file:`frontends/`, :file:`passes/` or
:file:`backends/` with your sources and a :file:`sources.cmake`, and to list it
in the :file:`sources.cmake` one level up. The Yosys kernel automatically
detects all commands linked with Yosys. So it is not needed to add additional
commands to a central list of commands.

Good starting points for reading example source code to learn how to write
passes are :file:`passes/opt/opt_dff.cc` and :file:`passes/opt/opt_merge.cc`.

Most IDEs can consume the :file:`compile_commands.json` that configuring with
``-DCMAKE_EXPORT_COMPILE_COMMANDS=ON`` leaves in the build directory, which is
the simplest way to get code completion and navigation while programming
extensions to Yosys or just browsing the Yosys code base.
