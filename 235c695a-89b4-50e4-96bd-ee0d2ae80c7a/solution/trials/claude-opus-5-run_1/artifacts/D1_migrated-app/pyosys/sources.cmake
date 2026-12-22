# The generated pybind11 wrappers that make up the pyosys module.

set(_pyosys_generator "${CMAKE_SOURCE_DIR}/pyosys/generator.py")

# The generator knows which headers it reads; ask it, so that editing one of
# them regenerates the wrappers.
execute_process(
	COMMAND ${YOSYS_PYTHON_RUN} "${_pyosys_generator}" --print-includes
	OUTPUT_VARIABLE _pyosys_includes
	RESULT_VARIABLE _rc
	ERROR_VARIABLE _err
	OUTPUT_STRIP_TRAILING_WHITESPACE)
if(NOT _rc EQUAL 0)
	message(FATAL_ERROR "pyosys/generator.py --print-includes failed:\n${_err}")
endif()
string(REPLACE "\n" ";" _pyosys_includes "${_pyosys_includes}")
set(_pyosys_wrapped_headers "")
foreach(_header IN LISTS _pyosys_includes)
	string(STRIP "${_header}" _header)
	if(NOT _header STREQUAL "")
		list(APPEND _pyosys_wrapped_headers "${CMAKE_SOURCE_DIR}/${_header}")
	endif()
endforeach()

add_custom_command(
	OUTPUT "${CMAKE_BINARY_DIR}/pyosys/wrappers.cc"
		"${CMAKE_BINARY_DIR}/pyosys/wrappers.inc.cc"
	COMMAND "${CMAKE_COMMAND}" -E make_directory "${CMAKE_BINARY_DIR}/pyosys"
	COMMAND ${YOSYS_PYTHON_RUN} "${_pyosys_generator}"
		"${CMAKE_BINARY_DIR}/pyosys/wrappers.cc"
	DEPENDS "${_pyosys_generator}"
		"${CMAKE_SOURCE_DIR}/pyosys/wrappers_tpl.cc"
		"${CMAKE_SOURCE_DIR}/pyosys/hashlib.h"
		${_pyosys_wrapped_headers}
	COMMENT "Building pyosys/wrappers.cc"
	VERBATIM)

target_sources(yosys_objs PRIVATE "${CMAKE_BINARY_DIR}/pyosys/wrappers.cc")
