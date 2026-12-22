# Source based coverage reporting, for builds configured with
# -DYOSYS_ENABLE_COVERAGE=ON.
#
# The instrumented binaries write their raw profiles wherever LLVM_PROFILE_FILE
# points; YOSYS_COVERAGE_DIR says where the `coverage` target looks for them.

include_guard(GLOBAL)

set(YOSYS_COVERAGE_DIR "${CMAKE_SOURCE_DIR}/coverage" CACHE PATH
	"Directory the instrumented binaries write their raw profiles to")

find_program(LLVM_PROFDATA_EXECUTABLE NAMES llvm-profdata
	DOC "llvm-profdata, used to merge raw coverage profiles")
find_program(LLVM_COV_EXECUTABLE NAMES llvm-cov
	DOC "llvm-cov, used to render the coverage report")
mark_as_advanced(LLVM_PROFDATA_EXECUTABLE LLVM_COV_EXECUTABLE)

# Neither the bundled libraries nor the system headers nor Verific are ours.
set(_ignore "(^|.*/)libs/.*|/usr/include/.*")
if(YOSYS_ENABLE_VERIFIC)
	string(REPLACE "/" "\\/" _verific_re "${YOSYS_VERIFIC_DIR}")
	set(_ignore "${_ignore}|${_verific_re}/.*")
endif()

if(LLVM_PROFDATA_EXECUTABLE AND LLVM_COV_EXECUTABLE)
	add_custom_target(coverage
		COMMAND "${CMAKE_COMMAND}"
			"-DYOSYS=$<TARGET_FILE:yosys>"
			"-DLLVM_PROFDATA=${LLVM_PROFDATA_EXECUTABLE}"
			"-DLLVM_COV=${LLVM_COV_EXECUTABLE}"
			"-DCOVERAGE_DIR=${YOSYS_COVERAGE_DIR}"
			"-DPROFDATA=${CMAKE_SOURCE_DIR}/yosys.profdata"
			"-DHTML_DIR=${CMAKE_SOURCE_DIR}/coverage_html"
			"-DSOURCE_DIR=${CMAKE_SOURCE_DIR}"
			"-DIGNORE_REGEX=${_ignore}"
			-P "${CMAKE_CURRENT_LIST_DIR}/YosysCoverageRun.cmake"
		DEPENDS yosys share
		COMMENT "Rendering the coverage report"
		VERBATIM)
endif()

add_custom_target(clean_coverage
	COMMAND "${CMAKE_COMMAND}" -E rm -rf "${YOSYS_COVERAGE_DIR}"
	COMMAND "${CMAKE_COMMAND}" -E rm -f "${CMAKE_SOURCE_DIR}/yosys.profdata"
	COMMENT "Removing the raw coverage profiles"
	VERBATIM)
