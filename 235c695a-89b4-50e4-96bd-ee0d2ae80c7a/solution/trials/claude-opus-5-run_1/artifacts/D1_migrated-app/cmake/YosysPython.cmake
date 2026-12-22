# Flags and paths for the pyosys Python bindings.

include_guard(GLOBAL)

find_program(PYTHON_CONFIG_EXECUTABLE
	NAMES "${Python3_EXECUTABLE}-config" python3-config python-config
	REQUIRED
	DOC "python-config of the interpreter the bindings are built against")
mark_as_advanced(PYTHON_CONFIG_EXECUTABLE)

function(_yosys_python_config out_var)
	execute_process(
		COMMAND "${PYTHON_CONFIG_EXECUTABLE}" ${ARGN}
		OUTPUT_VARIABLE _out
		RESULT_VARIABLE _rc
		ERROR_QUIET
		OUTPUT_STRIP_TRAILING_WHITESPACE)
	if(NOT _rc EQUAL 0)
		message(FATAL_ERROR "${PYTHON_CONFIG_EXECUTABLE} ${ARGN} failed")
	endif()
	separate_arguments(_list UNIX_COMMAND "${_out}")
	set(${out_var} "${_list}" PARENT_SCOPE)
endfunction()

_yosys_python_config(YOSYS_PYTHON_INCLUDES --includes)
_yosys_python_config(YOSYS_PYTHON_LIBS --libs)
_yosys_python_config(_python_ldflags --ldflags)

# The interpreter embedded in the yosys program needs libpython itself, which
# only `--embed` reports; libyosys leaves it to whoever loads it.
execute_process(
	COMMAND "${PYTHON_CONFIG_EXECUTABLE}" --embed --libs
	OUTPUT_VARIABLE _python_embed_libs
	RESULT_VARIABLE _rc
	ERROR_QUIET
	OUTPUT_STRIP_TRAILING_WHITESPACE)
if(_rc EQUAL 0)
	separate_arguments(_python_embed_libs UNIX_COMMAND "${_python_embed_libs}")
else()
	set(_python_embed_libs ${YOSYS_PYTHON_LIBS})
endif()
set(YOSYS_PYTHON_EXE_LIBS "")
foreach(_lib IN LISTS _python_embed_libs)
	if(NOT _lib IN_LIST YOSYS_PYTHON_LIBS)
		list(APPEND YOSYS_PYTHON_EXE_LIBS "${_lib}")
	endif()
endforeach()

# LINKFLAGS only ever carried the -L entries; the libraries go in LIBS.
set(YOSYS_PYTHON_LDFLAGS "")
foreach(_flag IN LISTS _python_ldflags)
	if(NOT _flag MATCHES "^-l")
		list(APPEND YOSYS_PYTHON_LDFLAGS "${_flag}")
	endif()
endforeach()

# The generator and pybind11 are build time only dependencies; by default they
# are resolved in an ephemeral environment rather than the one in use, which is
# what YOSYS_PYTHON_RUN prefixes the interpreter with.
if(YOSYS_PYOSYS_USE_UV)
	find_program(UV_EXECUTABLE NAMES uv REQUIRED
		DOC "uv, used to resolve the pyosys build dependencies")
	mark_as_advanced(UV_EXECUTABLE)
	set(YOSYS_PYTHON_RUN "${UV_EXECUTABLE}" run --no-project
		--with "pybind11>3,<4" --with cxxheaderparser "${Python3_EXECUTABLE}")
else()
	set(YOSYS_PYTHON_RUN "${Python3_EXECUTABLE}")
endif()

# pybind11's headers.  Overridable so that a wheel build can pin the very
# include path its build dependency resolved to.
if(NOT DEFINED YOSYS_PYBIND11_INCLUDE OR YOSYS_PYBIND11_INCLUDE STREQUAL "")
	execute_process(
		COMMAND ${YOSYS_PYTHON_RUN} -c "import pybind11; print(pybind11.get_include())"
		OUTPUT_VARIABLE _pybind11_include
		RESULT_VARIABLE _rc
		ERROR_VARIABLE _err
		OUTPUT_STRIP_TRAILING_WHITESPACE)
	if(NOT _rc EQUAL 0)
		message(FATAL_ERROR
			"pybind11 was not found for ${Python3_EXECUTABLE}:\n${_err}")
	endif()
	set(YOSYS_PYBIND11_INCLUDE "${_pybind11_include}" CACHE PATH
		"Directory holding pybind11's headers")
endif()

# Where `cmake --install` puts the Python package.
if(NOT DEFINED YOSYS_PYTHON_DESTDIR OR YOSYS_PYTHON_DESTDIR STREQUAL "")
	execute_process(
		COMMAND "${Python3_EXECUTABLE}" -c "import site; print(site.getsitepackages()[-1])"
		OUTPUT_VARIABLE _site_packages
		OUTPUT_STRIP_TRAILING_WHITESPACE)
	set(YOSYS_PYTHON_DESTDIR "${_site_packages}" CACHE PATH
		"Directory the pyosys package is installed into")
endif()

string(REPLACE "-" "_" YOSYS_PYTHON_PACKAGE "${YOSYS_PROGRAM_PREFIX}pyosys")
