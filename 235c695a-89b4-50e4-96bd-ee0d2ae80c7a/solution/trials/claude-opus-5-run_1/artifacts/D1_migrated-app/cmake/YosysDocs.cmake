# Targets that prepare the generated parts of the documentation.
#
# Everything here writes into docs/source/generated in the source tree, which
# is where Sphinx expects to find it.  The Sphinx build itself, and the code
# example and image harnesses, stay with the makefiles under docs/.

include_guard(GLOBAL)

set(DOC_TARGET "html" CACHE STRING
	"Sphinx builder the `docs` target runs, e.g. html or latexpdf")

set(_docs_dir "${CMAKE_SOURCE_DIR}/docs")
set(_generated "${_docs_dir}/source/generated")
set(_yosys "$<TARGET_FILE:yosys>")
set(_redirect "${CMAKE_SOURCE_DIR}/cmake/YosysRedirect.cmake")

set(_docs_prep_outputs "")

# The command and cell reference, dumped straight out of Yosys.
foreach(_dump cmds cells)
	add_custom_command(
		OUTPUT "${_generated}/${_dump}.json"
		COMMAND "${CMAKE_COMMAND}" -E make_directory "${_generated}"
		COMMAND "${_yosys}" -p "help -dump-${_dump}-json ${_generated}/${_dump}.json"
		DEPENDS yosys share
		COMMENT "Building docs/source/generated/${_dump}.json"
		VERBATIM)
	list(APPEND _docs_prep_outputs "${_generated}/${_dump}.json")
endforeach()

# The usage text of each program.  Some of them print it to stderr and exit
# non-zero, which is not an error here.
set(_usage_stdout yosys yosys-smtbmc yosys-witness yosys-config)
set(_usage_stderr yosys-filterlib)
if(YOSYS_BUILD_ABC_PROGRAM)
	list(APPEND _usage_stderr yosys-abc)
endif()

function(_yosys_docs_usage name stream on_failure)
	add_custom_command(
		OUTPUT "${_generated}/${name}"
		COMMAND "${CMAKE_COMMAND}"
			"-DOUTPUT=${_generated}/${name}"
			"-DRUN=${CMAKE_BINARY_DIR}/${YOSYS_PROGRAM_PREFIX}${name};--help"
			"-DSTREAM=${stream}"
			"-DON_FAILURE=${on_failure}"
			"-DWORKDIR=${CMAKE_BINARY_DIR}"
			-P "${_redirect}"
		DEPENDS yosys share "${_redirect}"
		COMMENT "Building docs/source/generated/${name}"
		VERBATIM)
	set(_docs_prep_outputs ${_docs_prep_outputs} "${_generated}/${name}" PARENT_SCOPE)
endfunction()

foreach(_name IN LISTS _usage_stdout)
	_yosys_docs_usage("${_name}" output discard)
endforeach()
foreach(_name IN LISTS _usage_stderr)
	_yosys_docs_usage("${_name}" error keep)
endforeach()

# The chformal example: its help text and its source side by side.
add_custom_command(
	OUTPUT "${_generated}/chformal.log"
	COMMAND "${CMAKE_COMMAND}" -E make_directory "${_generated}"
	COMMAND "${_yosys}" -qQT -h chformal -l "${_generated}/chformal.log"
	DEPENDS yosys share
	COMMENT "Building docs/source/generated/chformal.log"
	VERBATIM)
add_custom_command(
	OUTPUT "${_generated}/chformal.cc"
	COMMAND "${CMAKE_COMMAND}" -E make_directory "${_generated}"
	COMMAND "${CMAKE_COMMAND}" -E copy
		"${CMAKE_SOURCE_DIR}/passes/cmds/chformal.cc" "${_generated}/chformal.cc"
	DEPENDS "${CMAKE_SOURCE_DIR}/passes/cmds/chformal.cc"
	COMMENT "Building docs/source/generated/chformal.cc"
	VERBATIM)
list(APPEND _docs_prep_outputs
	"${_generated}/chformal.log" "${_generated}/chformal.cc")

# The functional IR chapter quotes one backend and the diff against the other.
add_custom_command(
	OUTPUT "${_generated}/functional/smtlib.cc"
	COMMAND "${CMAKE_COMMAND}" -E make_directory "${_generated}/functional"
	COMMAND "${CMAKE_COMMAND}" -E copy
		"${CMAKE_SOURCE_DIR}/backends/functional/smtlib.cc"
		"${_generated}/functional/smtlib.cc"
	DEPENDS "${CMAKE_SOURCE_DIR}/backends/functional/smtlib.cc"
	COMMENT "Building docs/source/generated/functional/smtlib.cc"
	VERBATIM)
list(APPEND _docs_prep_outputs "${_generated}/functional/smtlib.cc")

find_program(DIFF_EXECUTABLE NAMES diff DOC "diff utility used by the docs")
mark_as_advanced(DIFF_EXECUTABLE)
if(DIFF_EXECUTABLE)
	# diff reports a difference by exiting non-zero, which is the whole point.
	add_custom_command(
		OUTPUT "${_generated}/functional/rosette.diff"
		COMMAND "${CMAKE_COMMAND}"
			"-DOUTPUT=${_generated}/functional/rosette.diff"
			"-DRUN=${DIFF_EXECUTABLE};-U;20;${CMAKE_SOURCE_DIR}/backends/functional/smtlib.cc;${CMAKE_SOURCE_DIR}/backends/functional/smtlib_rosette.cc"
			-DON_FAILURE=keep
			"-DWORKDIR=${CMAKE_BINARY_DIR}"
			-P "${_redirect}"
		DEPENDS "${CMAKE_SOURCE_DIR}/backends/functional/smtlib.cc"
			"${CMAKE_SOURCE_DIR}/backends/functional/smtlib_rosette.cc" "${_redirect}"
		COMMENT "Building docs/source/generated/functional/rosette.diff"
		VERBATIM)
	list(APPEND _docs_prep_outputs "${_generated}/functional/rosette.diff")
endif()

add_custom_target(docs-usage DEPENDS
	${_generated}/yosys ${_generated}/yosys-smtbmc ${_generated}/yosys-witness
	${_generated}/yosys-config ${_generated}/yosys-filterlib)

# The code examples and the images are built by the harness that owns them.
add_custom_target(docs-gen
	COMMAND make -C "${_docs_dir}" gen
	DEPENDS yosys share
	COMMENT "Building the documentation examples and images"
	VERBATIM)

add_custom_target(docs-prep
	DEPENDS ${_docs_prep_outputs}
	COMMAND "${CMAKE_COMMAND}" --build "${CMAKE_BINARY_DIR}" --target docs-gen
	COMMENT "Preparing the generated documentation sources"
	VERBATIM)

add_custom_target(docs-reqs
	COMMAND make -C "${_docs_dir}" reqs
	COMMENT "Installing the documentation prerequisites"
	VERBATIM)

add_custom_target(docs
	COMMAND "${CMAKE_COMMAND}" --build "${CMAKE_BINARY_DIR}" --target docs-prep
	COMMAND make -C "${_docs_dir}" "${DOC_TARGET}"
	COMMENT "Building the documentation (${DOC_TARGET})"
	VERBATIM)

add_custom_target(docs-test
	COMMAND make -C "${_docs_dir}" test
	DEPENDS yosys share
	COMMENT "Running the documentation tests"
	VERBATIM)
