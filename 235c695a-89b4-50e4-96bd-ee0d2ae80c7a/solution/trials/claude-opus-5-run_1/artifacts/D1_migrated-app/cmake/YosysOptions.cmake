# Build options and the feature set they imply.

include_guard(GLOBAL)

option(YOSYS_WITHOUT_TCL "Build without the Tcl command interpreter" OFF)
option(YOSYS_WITHOUT_READLINE "Build without readline command line editing" OFF)
option(YOSYS_WITHOUT_ZLIB "Build without zlib (gzip and FST support)" OFF)
option(YOSYS_WITHOUT_PLUGINS "Build without run time plugin support" OFF)
option(YOSYS_WITHOUT_ABC "Build without ABC" OFF)
option(YOSYS_WITHOUT_GLOB "Build without filename globbing" OFF)
option(YOSYS_DISABLE_THREADS "Build without thread support" OFF)
option(YOSYS_ENABLE_HELP_SOURCE "Record source locations in help output" OFF)
option(YOSYS_ENABLE_PYTHON "Build the pyosys Python bindings into libyosys" OFF)
option(YOSYS_PYOSYS_USE_UV
	"Resolve the pyosys build dependencies in an ephemeral uv environment" ON)
option(YOSYS_INSTALL_LIBRARY "Install libyosys next to the programs" OFF)
option(BUILD_SHARED_LIBS "Build libyosys as a shared library" ON)

option(YOSYS_ENABLE_LTO "Build with link time optimisation" OFF)
option(YOSYS_ENABLE_COVERAGE "Build with source based coverage instrumentation" OFF)

option(YOSYS_ENABLE_VERIFIC "Build with the Verific front end" OFF)
option(YOSYS_VERIFIC_SYSTEMVERILOG "Verific: SystemVerilog support" ON)
option(YOSYS_VERIFIC_VHDL "Verific: VHDL support" ON)
option(YOSYS_VERIFIC_HIER_TREE "Verific: hierarchy tree support" ON)
option(YOSYS_VERIFIC_EDIF "Verific: EDIF support" OFF)
option(YOSYS_VERIFIC_LIBERTY "Verific: Liberty support" OFF)
option(YOSYS_VERIFIC_YOSYSHQ_EXTENSIONS "Verific: YosysHQ extensions" OFF)
set(YOSYS_VERIFIC_DIR "/usr/local/src/verific_lib" CACHE PATH
	"Directory holding the Verific libraries and headers")

set(YOSYS_PROGRAM_PREFIX "" CACHE STRING
	"Prefix prepended to the name of every installed program")
set(YOSYS_ABCEXTERNAL "" CACHE STRING
	"Use this external ABC command instead of building and installing yosys-abc")
set(SANITIZE "" CACHE STRING
	"Comma separated list of sanitizers to build with, e.g. undefined,address")

set(YOSYS_ENABLE_TCL ON)
set(YOSYS_ENABLE_READLINE ON)
set(YOSYS_ENABLE_ZLIB ON)
set(YOSYS_ENABLE_PLUGINS ON)
set(YOSYS_ENABLE_ABC ON)
set(YOSYS_ENABLE_GLOB ON)
set(YOSYS_ENABLE_THREADS ON)
if(YOSYS_WITHOUT_TCL)
	set(YOSYS_ENABLE_TCL OFF)
endif()
if(YOSYS_WITHOUT_READLINE)
	set(YOSYS_ENABLE_READLINE OFF)
endif()
if(YOSYS_WITHOUT_ZLIB)
	set(YOSYS_ENABLE_ZLIB OFF)
endif()
if(YOSYS_WITHOUT_PLUGINS)
	set(YOSYS_ENABLE_PLUGINS OFF)
endif()
if(YOSYS_WITHOUT_ABC)
	set(YOSYS_ENABLE_ABC OFF)
endif()
if(YOSYS_WITHOUT_GLOB)
	set(YOSYS_ENABLE_GLOB OFF)
endif()
if(YOSYS_DISABLE_THREADS)
	set(YOSYS_ENABLE_THREADS OFF)
endif()

# Environments that cannot spawn processes get a reduced command set and link
# ABC in rather than calling out to it.
set(YOSYS_WASI OFF)
if(CMAKE_SYSTEM_NAME STREQUAL "WASI" OR CMAKE_SYSTEM_NAME STREQUAL "Emscripten")
	set(YOSYS_WASI ON)
endif()

set(YOSYS_DISABLE_SPAWN OFF)
set(YOSYS_LINK_ABC OFF)
if(YOSYS_WASI)
	set(YOSYS_DISABLE_SPAWN ON)
	if(YOSYS_ENABLE_ABC)
		set(YOSYS_LINK_ABC ON)
		set(YOSYS_ENABLE_THREADS OFF)
	endif()

	# WebAssembly modules carry the .wasm extension, and there is no such thing
	# as a shared library to build libyosys as.
	set(CMAKE_EXECUTABLE_SUFFIX ".wasm")
	set(CMAKE_EXECUTABLE_SUFFIX_C ".wasm")
	set(CMAKE_EXECUTABLE_SUFFIX_CXX ".wasm")
	set(BUILD_SHARED_LIBS OFF)
endif()

if(YOSYS_ENABLE_ABC AND YOSYS_DISABLE_SPAWN AND NOT YOSYS_LINK_ABC)
	message(FATAL_ERROR
		"ABC support needs either a spawnable ABC or ABC linked into Yosys")
endif()

# Python bindings always need libyosys.
if(YOSYS_ENABLE_PYTHON)
	set(YOSYS_INSTALL_LIBRARY ON)
endif()

# The in-tree yosys-abc is only built, and only installed, when no external ABC
# has been nominated and ABC is not linked straight into Yosys.
set(YOSYS_BUILD_ABC_PROGRAM OFF)
if(YOSYS_ENABLE_ABC AND NOT YOSYS_LINK_ABC AND YOSYS_ABCEXTERNAL STREQUAL "")
	set(YOSYS_BUILD_ABC_PROGRAM ON)
endif()

# Installation layout.  These are the paths baked into the binaries and into
# yosys-config; the install() destinations themselves stay relative so that
# `cmake --install --prefix` keeps working.
set(YOSYS_BINDIR "${CMAKE_INSTALL_PREFIX}/bin")
set(YOSYS_LIBDIR "${CMAKE_INSTALL_PREFIX}/lib/${YOSYS_PROGRAM_PREFIX}yosys")
set(YOSYS_DATDIR "${CMAKE_INSTALL_PREFIX}/share/${YOSYS_PROGRAM_PREFIX}yosys")
set(YOSYS_BINDIR_REL "bin")
set(YOSYS_LIBDIR_REL "lib/${YOSYS_PROGRAM_PREFIX}yosys")
set(YOSYS_DATDIR_REL "share/${YOSYS_PROGRAM_PREFIX}yosys")

# A debug build keeps its symbols; every other build type has them stripped out
# of the installed copies.
set(YOSYS_DEBUG_BUILD OFF)
if(CMAKE_BUILD_TYPE STREQUAL "Debug")
	set(YOSYS_DEBUG_BUILD ON)
endif()
