# Locate the optional dependencies and compose the compiler and linker flags.
#
# Two parallel flag lists come out of this module:
#
#   YOSYS_CXXFLAGS_REPORTED  the flags as yosys-config advertises them, and as
#                            the version banner summarises them
#   YOSYS_COMPILE_OPTIONS    the flags handed to the compiler; these leave out
#                            what CMake itself already supplies (the language
#                            standard, dependency generation and the include
#                            path of the source and build trees)

include_guard(GLOBAL)

find_package(PkgConfig QUIET)

# CMake supplies the language standard flag and the dependency flags, and it
# knows about the source and build directories, so those entries only need to
# show up in the advertised flags.
set(YOSYS_CXXFLAGS_REPORTED "")
set(YOSYS_COMPILE_OPTIONS "")
set(YOSYS_LINK_OPTIONS "")
set(YOSYS_LIBS "")

macro(_yosys_cxxflag)
	list(APPEND YOSYS_CXXFLAGS_REPORTED ${ARGN})
	list(APPEND YOSYS_COMPILE_OPTIONS ${ARGN})
endmacro()

macro(_yosys_reported_cxxflag)
	list(APPEND YOSYS_CXXFLAGS_REPORTED ${ARGN})
endmacro()

# Flags the user handed in through CXXFLAGS or -DCMAKE_CXX_FLAGS come first;
# CMake already puts them on the command line itself.
if(NOT CMAKE_CXX_FLAGS STREQUAL "")
	separate_arguments(_yosys_user_cxxflags UNIX_COMMAND "${CMAKE_CXX_FLAGS}")
	_yosys_reported_cxxflag(${_yosys_user_cxxflags})
endif()

_yosys_cxxflag(-Wall -Wextra -Werror=unused -ggdb)
# The build and source trees during the build; the installed headers after.
_yosys_reported_cxxflag("-I\"${YOSYS_DATDIR}/include\"")
_yosys_reported_cxxflag(-MD -MP)
_yosys_cxxflag(-D_YOSYS_)
if(NOT YOSYS_WASI)
	_yosys_cxxflag(-fPIC)
endif()
_yosys_cxxflag("-I${CMAKE_INSTALL_PREFIX}/include")

if(YOSYS_ENABLE_HELP_SOURCE)
	_yosys_cxxflag(-DYOSYS_ENABLE_HELP_SOURCE)
endif()

if(APPLE)
	list(APPEND YOSYS_PLUGIN_LINK_OPTIONS -undefined dynamic_lookup)
	list(APPEND YOSYS_LINK_OPTIONS -rdynamic)
elseif(NOT YOSYS_WASI)
	list(APPEND YOSYS_LINK_OPTIONS -rdynamic)
endif()

list(APPEND YOSYS_LIBS -lstdc++ -lm)
if(NOT APPLE AND NOT YOSYS_WASI AND NOT CMAKE_SYSTEM_NAME STREQUAL "OpenBSD")
	list(APPEND YOSYS_LIBS -lrt)
endif()
if(CMAKE_SYSTEM_NAME STREQUAL "Haiku")
	# Allow usage of non-posix vasprintf, mkstemps functions
	_yosys_cxxflag(-D_DEFAULT_SOURCE)
endif()

_yosys_cxxflag("-DYOSYS_VER=\"${YOSYS_VER}\"")
_yosys_cxxflag("-DYOSYS_MAJOR=${YOSYS_MAJOR}")
_yosys_cxxflag("-DYOSYS_MINOR=${YOSYS_MINOR}")
_yosys_cxxflag("-DYOSYS_COMMIT=${YOSYS_COMMIT}")

# ---------------------------------------------------------------- target setup

set(YOSYS_OPT_LEVEL "-O3")

if(YOSYS_WASI)
	# WebAssembly needs a different exception model, emulated clocks, and a
	# larger stack placed before the data segments.  These flags lead the list,
	# as they did before, so that the version banner summarises them in the
	# same order.
	set(_wasi_flags ${YOSYS_OPT_LEVEL} -D_WASI_EMULATED_PROCESS_CLOCKS
		-fwasm-exceptions -mllvm -wasm-use-legacy-eh=false)
	set(YOSYS_CXXFLAGS_REPORTED
		-std=c++${CMAKE_CXX_STANDARD} ${_wasi_flags} ${YOSYS_CXXFLAGS_REPORTED})
	set(YOSYS_COMPILE_OPTIONS ${_wasi_flags} ${YOSYS_COMPILE_OPTIONS})

	list(REMOVE_ITEM YOSYS_LIBS -lrt)
	set(YOSYS_LIBS -lwasi-emulated-process-clocks ${YOSYS_LIBS})

	# The stack size has to precede any the caller asks for, so that theirs is
	# the one that takes effect; the unwinder goes on ahead of the objects
	# just as it used to.
	foreach(_kind EXE SHARED MODULE)
		set(CMAKE_${_kind}_LINKER_FLAGS
			"-Wl,-z,stack-size=1048576 ${CMAKE_${_kind}_LINKER_FLAGS} -fwasm-exceptions -lunwind")
	endforeach()
else()
	_yosys_reported_cxxflag(-std=c++${CMAKE_CXX_STANDARD})
	_yosys_cxxflag(${YOSYS_OPT_LEVEL})
endif()

# Clang's thin LTO wants its own linker; GCC had no LTO flags of its own.
if(YOSYS_ENABLE_LTO AND CMAKE_CXX_COMPILER_ID MATCHES "Clang")
	list(APPEND YOSYS_LINK_OPTIONS -fuse-ld=lld)
	set(_yosys_lto_flags -flto=thin)
else()
	set(_yosys_lto_flags "")
endif()

# ------------------------------------------------------------------ sanitizers

if(NOT SANITIZE STREQUAL "")
	message(STATUS "[Sanitizer] ${SANITIZE}")
	_yosys_cxxflag(-g -O1 -fno-omit-frame-pointer -fno-optimize-sibling-calls
		"-fsanitize=${SANITIZE}")
	list(APPEND YOSYS_LINK_OPTIONS -g "-fsanitize=${SANITIZE}")
	if(SANITIZE MATCHES "memory")
		_yosys_cxxflag(-fPIE -fsanitize-memory-track-origins)
		list(APPEND YOSYS_LINK_OPTIONS -fPIE -fsanitize-memory-track-origins)
	endif()
	if(SANITIZE MATCHES "cfi")
		_yosys_cxxflag(-flto)
		list(APPEND YOSYS_LINK_OPTIONS -flto)
		set(_yosys_lto_flags "")
	endif()
endif()

# --------------------------------------------------------- link time optimising

if(YOSYS_ENABLE_LTO AND NOT _yosys_lto_flags STREQUAL "")
	_yosys_cxxflag(${_yosys_lto_flags})
	list(APPEND YOSYS_LINK_OPTIONS ${_yosys_lto_flags})
endif()

# --------------------------------------------------------------- python module

if(YOSYS_ENABLE_PYTHON)
	include(YosysPython)
	_yosys_cxxflag("-I${YOSYS_PYBIND11_INCLUDE}" -DYOSYS_ENABLE_PYTHON)
	_yosys_cxxflag(${YOSYS_PYTHON_INCLUDES} -DYOSYS_ENABLE_PYTHON)
	list(APPEND YOSYS_LINK_OPTIONS ${YOSYS_PYTHON_LDFLAGS})
	list(APPEND YOSYS_LIBS ${YOSYS_PYTHON_LIBS})
endif()

# -------------------------------------------------------------------- readline

if(YOSYS_ENABLE_READLINE)
	find_path(READLINE_INCLUDE_DIR readline/readline.h
		DOC "Directory containing readline/readline.h")
	find_library(READLINE_LIBRARY readline DOC "readline library")
	mark_as_advanced(READLINE_INCLUDE_DIR READLINE_LIBRARY)
	if(NOT READLINE_INCLUDE_DIR OR NOT READLINE_LIBRARY)
		message(FATAL_ERROR
			"readline was not found; configure with -DYOSYS_WITHOUT_READLINE=ON "
			"to build without command line editing")
	endif()
	_yosys_cxxflag(-DYOSYS_ENABLE_READLINE)
	list(APPEND YOSYS_LIBS -lreadline)
endif()

if(YOSYS_DISABLE_SPAWN)
	_yosys_cxxflag(-DYOSYS_DISABLE_SPAWN)
endif()

# --------------------------------------------------------------------- plugins

if(YOSYS_ENABLE_PLUGINS)
	yosys_pkgconfig(libffi _ffi_cflags _ffi_libs _ffi_found)
	if(NOT _ffi_found)
		set(_ffi_cflags "")
		set(_ffi_libs "-lffi")
	endif()
	_yosys_cxxflag(${_ffi_cflags} -DYOSYS_ENABLE_PLUGINS)
	list(APPEND YOSYS_LIBS ${_ffi_libs})
	if(NOT CMAKE_SYSTEM_NAME MATCHES "^(FreeBSD|OpenBSD|NetBSD|Windows)$")
		list(APPEND YOSYS_LIBS -ldl)
	endif()
endif()

if(YOSYS_ENABLE_GLOB)
	_yosys_cxxflag(-DYOSYS_ENABLE_GLOB)
endif()

# ------------------------------------------------------------------------ zlib

if(YOSYS_ENABLE_ZLIB)
	find_package(ZLIB)
	if(NOT ZLIB_FOUND)
		message(FATAL_ERROR
			"zlib was not found; configure with -DYOSYS_WITHOUT_ZLIB=ON to build "
			"without gzip and FST support")
	endif()
	_yosys_cxxflag(-DYOSYS_ENABLE_ZLIB)
	list(APPEND YOSYS_LIBS -lz)
endif()

# ------------------------------------------------------------------------- tcl

if(YOSYS_ENABLE_TCL)
	yosys_pkgconfig(tcl _tcl_cflags _tcl_libs _tcl_found)
	if(NOT _tcl_found)
		find_package(TCL QUIET)
		if(NOT TCL_INCLUDE_PATH OR NOT TCL_LIBRARY)
			message(FATAL_ERROR
				"Tcl was not found; configure with -DYOSYS_WITHOUT_TCL=ON to build "
				"without the Tcl command interpreter")
		endif()
		set(_tcl_cflags "-I${TCL_INCLUDE_PATH}")
		get_filename_component(_tcl_libname "${TCL_LIBRARY}" NAME_WE)
		string(REGEX REPLACE "^lib" "" _tcl_libname "${_tcl_libname}")
		set(_tcl_libs "-l${_tcl_libname}")
	endif()
	_yosys_cxxflag(${_tcl_cflags} -DYOSYS_ENABLE_TCL)
	list(APPEND YOSYS_LIBS ${_tcl_libs})
	if("${YOSYS_CXXFLAGS_REPORTED}" MATCHES "TCL_WITH_EXTERNAL_TOMMATH")
		yosys_pkgconfig(libtommath _tm_cflags _tm_libs _tm_found)
		if(_tm_found)
			list(APPEND YOSYS_LIBS ${_tm_libs})
		endif()
	endif()
endif()

# -------------------------------------------------------------- code coverage

if(YOSYS_ENABLE_COVERAGE)
	_yosys_cxxflag(-fprofile-instr-generate -fcoverage-mapping)
	list(APPEND YOSYS_LINK_OPTIONS -fprofile-instr-generate)
endif()

# ----------------------------------------------------------------------- debug

if(YOSYS_DEBUG_BUILD)
	list(REMOVE_ITEM YOSYS_CXXFLAGS_REPORTED ${YOSYS_OPT_LEVEL})
	list(REMOVE_ITEM YOSYS_COMPILE_OPTIONS ${YOSYS_OPT_LEVEL})
	set(YOSYS_CXXFLAGS_REPORTED -Og -DDEBUG ${YOSYS_CXXFLAGS_REPORTED})
	set(YOSYS_COMPILE_OPTIONS -Og -DDEBUG ${YOSYS_COMPILE_OPTIONS})
endif()

# --------------------------------------------------------------------- threads

if(YOSYS_ENABLE_THREADS)
	_yosys_cxxflag(-DYOSYS_ENABLE_THREADS)
	list(APPEND YOSYS_LIBS -lpthread)
endif()

# ------------------------------------------------------------------------- abc

if(YOSYS_ENABLE_ABC)
	_yosys_cxxflag(-DYOSYS_ENABLE_ABC)
	if(YOSYS_LINK_ABC)
		_yosys_cxxflag(-DYOSYS_LINK_ABC)
		if(YOSYS_ENABLE_THREADS)
			list(APPEND YOSYS_LIBS -lpthread)
		endif()
	endif()
endif()

# --------------------------------------------------------------------- verific

set(YOSYS_VERIFIC_HAS_EXTENSIONS OFF)
set(YOSYS_VERIFIC_LIBS "")
if(YOSYS_ENABLE_VERIFIC)
	set(_verific_components database util containers)
	if(YOSYS_VERIFIC_HIER_TREE)
		list(APPEND _verific_components hier_tree)
		_yosys_cxxflag(-DVERIFIC_HIER_TREE_SUPPORT)
	elseif(IS_DIRECTORY "${YOSYS_VERIFIC_DIR}/hier_tree")
		list(APPEND _verific_components hier_tree)
	endif()
	if(YOSYS_VERIFIC_SYSTEMVERILOG)
		list(APPEND _verific_components verilog)
		_yosys_cxxflag(-DVERIFIC_SYSTEMVERILOG_SUPPORT)
	elseif(IS_DIRECTORY "${YOSYS_VERIFIC_DIR}/verilog")
		list(APPEND _verific_components verilog)
	endif()
	if(YOSYS_VERIFIC_VHDL)
		list(APPEND _verific_components vhdl)
		_yosys_cxxflag(-DVERIFIC_VHDL_SUPPORT)
	elseif(IS_DIRECTORY "${YOSYS_VERIFIC_DIR}/vhdl")
		list(APPEND _verific_components vhdl)
	endif()
	if(YOSYS_VERIFIC_EDIF)
		list(APPEND _verific_components edif)
		_yosys_cxxflag(-DVERIFIC_EDIF_SUPPORT)
	endif()
	if(YOSYS_VERIFIC_LIBERTY)
		list(APPEND _verific_components synlib)
		_yosys_cxxflag(-DVERIFIC_LIBERTY_SUPPORT)
	endif()
	if(YOSYS_VERIFIC_YOSYSHQ_EXTENSIONS)
		list(APPEND _verific_components extensions)
		_yosys_cxxflag(-DYOSYSHQ_VERIFIC_EXTENSIONS)
		set(YOSYS_VERIFIC_HAS_EXTENSIONS ON)
	elseif(IS_DIRECTORY "${YOSYS_VERIFIC_DIR}/extensions")
		# The YosysHQ flavour of Verific always needs the extensions linked in;
		# with the support disabled they are simply never invoked.
		list(APPEND _verific_components extensions)
		set(YOSYS_VERIFIC_HAS_EXTENSIONS ON)
	endif()
	foreach(_component IN LISTS _verific_components)
		_yosys_cxxflag("-I${YOSYS_VERIFIC_DIR}/${_component}")
	endforeach()
	_yosys_cxxflag(-DYOSYS_ENABLE_VERIFIC)

	set(_verific_archives "")
	foreach(_component IN LISTS _verific_components)
		if(APPLE)
			file(GLOB _found "${YOSYS_VERIFIC_DIR}/${_component}/*-mac.a")
		else()
			file(GLOB _found "${YOSYS_VERIFIC_DIR}/${_component}/*-linux.a")
		endif()
		list(APPEND _verific_archives ${_found})
	endforeach()
	if(APPLE)
		foreach(_archive IN LISTS _verific_archives)
			list(APPEND YOSYS_VERIFIC_LIBS -Wl,-force_load "${_archive}")
		endforeach()
		list(APPEND YOSYS_VERIFIC_LIBS -lz)
	else()
		list(APPEND YOSYS_VERIFIC_LIBS
			-Wl,--whole-archive ${_verific_archives} -Wl,--no-whole-archive -lz)
	endif()
endif()

# --------------------------------------------------------- flags as advertised

# CMake's per-configuration flags would otherwise be layered on top of the
# flags composed above; everything this build needs is already there.
foreach(_cfg DEBUG RELEASE RELWITHDEBINFO MINSIZEREL SANITIZE)
	set(CMAKE_C_FLAGS_${_cfg} "")
	set(CMAKE_CXX_FLAGS_${_cfg} "")
endforeach()

# What yosys-config reports: single spaced, just like the old $(strip ...).
# Anything pointing into the Verific tree is left out, since a plugin built
# against the installed headers has no business reaching in there.
function(_yosys_mentions_verific flag out_var)
	set(_hit FALSE)
	if(YOSYS_ENABLE_VERIFIC)
		string(FIND "${flag}" "${YOSYS_VERIFIC_DIR}" _pos)
		if(NOT _pos EQUAL -1)
			set(_hit TRUE)
		endif()
	endif()
	set(${out_var} ${_hit} PARENT_SCOPE)
endfunction()

set(_yosys_reported_cxxflags "")
foreach(_flag IN LISTS YOSYS_CXXFLAGS_REPORTED)
	_yosys_mentions_verific("${_flag}" _is_verific)
	if(_is_verific)
		continue()
	endif()
	list(APPEND _yosys_reported_cxxflags "${_flag}")
endforeach()
list(JOIN _yosys_reported_cxxflags " " YOSYS_CONFIG_CXXFLAGS)

set(_yosys_reported_linkflags "")
if(NOT CMAKE_EXE_LINKER_FLAGS STREQUAL "")
	separate_arguments(_yosys_user_linkflags UNIX_COMMAND "${CMAKE_EXE_LINKER_FLAGS}")
	list(APPEND _yosys_reported_linkflags ${_yosys_user_linkflags})
endif()
list(APPEND _yosys_reported_linkflags ${YOSYS_LINK_OPTIONS} ${YOSYS_PLUGIN_LINK_OPTIONS})
list(JOIN _yosys_reported_linkflags " " YOSYS_CONFIG_LINKFLAGS)

set(_yosys_reported_libs "")
foreach(_flag IN LISTS YOSYS_LIBS)
	_yosys_mentions_verific("${_flag}" _is_verific)
	if(_is_verific)
		continue()
	endif()
	list(APPEND _yosys_reported_libs "${_flag}")
endforeach()
list(APPEND _yosys_reported_libs ${YOSYS_PLUGIN_LIBS})
list(JOIN _yosys_reported_libs " " YOSYS_CONFIG_LIBS)
