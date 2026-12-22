# Run a command and capture one of its output streams into a file.
#
# Run as:  cmake -DOUTPUT=<file> "-DRUN=<program>;<arg>;..." \
#                [-DSTREAM=output|error] [-DWORKDIR=<dir>] \
#                [-DON_FAILURE=fail|keep|discard] -P YosysRedirect.cmake
#
# ON_FAILURE says what to do when the command reports failure: "keep" takes the
# output as it stands and succeeds anyway, "discard" leaves no output and
# succeeds anyway, and the default propagates the failure.

if(NOT DEFINED WORKDIR)
	set(WORKDIR "${CMAKE_CURRENT_BINARY_DIR}")
endif()
if(NOT DEFINED STREAM)
	set(STREAM "output")
endif()
if(NOT DEFINED ON_FAILURE)
	set(ON_FAILURE "fail")
endif()

get_filename_component(_dir "${OUTPUT}" DIRECTORY)
if(_dir)
	file(MAKE_DIRECTORY "${_dir}")
endif()

if(STREAM STREQUAL "error")
	execute_process(
		COMMAND ${RUN}
		WORKING_DIRECTORY "${WORKDIR}"
		ERROR_FILE "${OUTPUT}.new"
		RESULT_VARIABLE _rc)
else()
	execute_process(
		COMMAND ${RUN}
		WORKING_DIRECTORY "${WORKDIR}"
		OUTPUT_FILE "${OUTPUT}.new"
		RESULT_VARIABLE _rc)
endif()

if(_rc EQUAL 0 OR ON_FAILURE STREQUAL "keep")
	file(RENAME "${OUTPUT}.new" "${OUTPUT}")
	return()
endif()

file(REMOVE "${OUTPUT}.new" "${OUTPUT}")
if(NOT ON_FAILURE STREQUAL "discard")
	message(FATAL_ERROR "${RUN} failed with ${_rc}")
endif()
