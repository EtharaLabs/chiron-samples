# Script form of the `coverage` target: merges whatever profile data the test
# runs left behind and renders it as HTML.
#
# Expects YOSYS, LLVM_PROFDATA, LLVM_COV, COVERAGE_DIR, PROFDATA, HTML_DIR,
# SOURCE_DIR and IGNORE_REGEX to be passed in with -D.

execute_process(
	COMMAND "${YOSYS}" -qp "help; help -all"
	WORKING_DIRECTORY "${SOURCE_DIR}"
	RESULT_VARIABLE _rc)
if(NOT _rc EQUAL 0)
	message(FATAL_ERROR "yosys exited with ${_rc}")
endif()

file(REMOVE_RECURSE "${HTML_DIR}")

file(GLOB _profraw "${COVERAGE_DIR}/coverage_*.profraw")
if(_profraw STREQUAL "")
	message(FATAL_ERROR "no profile data found in ${COVERAGE_DIR}")
endif()

execute_process(
	COMMAND "${LLVM_PROFDATA}" merge -sparse ${_profraw} -o "${PROFDATA}"
	RESULT_VARIABLE _rc)
if(NOT _rc EQUAL 0)
	message(FATAL_ERROR "llvm-profdata exited with ${_rc}")
endif()

execute_process(
	COMMAND "${LLVM_COV}" show "${YOSYS}"
		"-instr-profile=${PROFDATA}"
		-format=html
		"-output-dir=${HTML_DIR}"
		"--compilation-dir=${SOURCE_DIR}"
		"-ignore-filename-regex=${IGNORE_REGEX}"
	RESULT_VARIABLE _rc)
if(NOT _rc EQUAL 0)
	message(FATAL_ERROR "llvm-cov exited with ${_rc}")
endif()
