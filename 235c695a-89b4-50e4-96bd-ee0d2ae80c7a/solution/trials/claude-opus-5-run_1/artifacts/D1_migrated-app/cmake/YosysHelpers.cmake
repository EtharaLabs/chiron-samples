# Small helpers shared by the Yosys CMake build.
#
# These mirror the `add_share_file`, `add_gen_share_file`, `add_include_file`
# and pmgen helpers that the build used to carry.

include_guard(GLOBAL)

# Ask pkg-config for the flags of a module, exactly the way the build has
# always done it.  Both outputs are plain CMake lists of command line tokens;
# on failure they come back empty and the caller applies its own fallback.
function(yosys_pkgconfig module out_cflags out_libs out_found)
	set(_cflags "")
	set(_libs "")
	set(_found FALSE)
	if(PKG_CONFIG_EXECUTABLE)
		execute_process(
			COMMAND "${PKG_CONFIG_EXECUTABLE}" --silence-errors --cflags "${module}"
			OUTPUT_VARIABLE _raw_cflags
			RESULT_VARIABLE _rc
			ERROR_QUIET
			OUTPUT_STRIP_TRAILING_WHITESPACE)
		if(_rc EQUAL 0)
			execute_process(
				COMMAND "${PKG_CONFIG_EXECUTABLE}" --silence-errors --libs "${module}"
				OUTPUT_VARIABLE _raw_libs
				RESULT_VARIABLE _rc2
				ERROR_QUIET
				OUTPUT_STRIP_TRAILING_WHITESPACE)
			if(_rc2 EQUAL 0)
				set(_found TRUE)
				separate_arguments(_cflags UNIX_COMMAND "${_raw_cflags}")
				separate_arguments(_libs UNIX_COMMAND "${_raw_libs}")
			endif()
		endif()
	endif()
	set(${out_cflags} "${_cflags}" PARENT_SCOPE)
	set(${out_libs} "${_libs}" PARENT_SCOPE)
	set(${out_found} "${_found}" PARENT_SCOPE)
endfunction()

# Place a file from the source tree into the build directory's share/ tree.
#
#   yosys_share_file(<destdir> <source> [<new name>])
#
# <destdir> is relative to the top of the build directory and includes the
# leading "share/" component, matching the old `add_share_file` calls.
function(yosys_share_file destdir source)
	get_filename_component(_name "${source}" NAME)
	if(ARGC GREATER 2)
		set(_name "${ARGV2}")
	endif()
	# Collapse any accidental double slashes the way the old build did.
	string(REGEX REPLACE "/+$" "" destdir "${destdir}")
	set(_out "${CMAKE_BINARY_DIR}/${destdir}/${_name}")
	add_custom_command(
		OUTPUT "${_out}"
		COMMAND "${CMAKE_COMMAND}" -E make_directory "${CMAKE_BINARY_DIR}/${destdir}"
		COMMAND "${CMAKE_COMMAND}" -E copy "${CMAKE_SOURCE_DIR}/${source}" "${_out}"
		DEPENDS "${CMAKE_SOURCE_DIR}/${source}"
		COMMENT "Creating ${destdir}/${_name}"
		VERBATIM)
	set_property(GLOBAL APPEND PROPERTY YOSYS_SHARE_FILES "${_out}")
endfunction()

# Same, but the source is itself generated into the build directory.
function(yosys_generated_share_file destdir generated)
	get_filename_component(_name "${generated}" NAME)
	string(REGEX REPLACE "/+$" "" destdir "${destdir}")
	set(_out "${CMAKE_BINARY_DIR}/${destdir}/${_name}")
	add_custom_command(
		OUTPUT "${_out}"
		COMMAND "${CMAKE_COMMAND}" -E make_directory "${CMAKE_BINARY_DIR}/${destdir}"
		COMMAND "${CMAKE_COMMAND}" -E copy "${CMAKE_BINARY_DIR}/${generated}" "${_out}"
		DEPENDS "${CMAKE_BINARY_DIR}/${generated}"
		COMMENT "Creating ${destdir}/${_name}"
		VERBATIM)
	set_property(GLOBAL APPEND PROPERTY YOSYS_SHARE_FILES "${_out}")
endfunction()

# Install a header (or header-like source) below share/include, keeping its
# path within the source tree.
function(yosys_include_file source)
	get_filename_component(_dir "${source}" DIRECTORY)
	if(_dir STREQUAL "")
		yosys_share_file("share/include" "${source}")
	else()
		yosys_share_file("share/include/${_dir}" "${source}")
	endif()
endfunction()

# Run pmgen.py to produce a pattern matcher header.
#
#   yosys_pmgen(<output header, relative to build dir> <matcher name> <pmg>...)
function(yosys_pmgen output name)
	set(_out "${CMAKE_BINARY_DIR}/${output}")
	get_filename_component(_dir "${_out}" DIRECTORY)
	set(_pmgs "")
	foreach(_pmg IN LISTS ARGN)
		list(APPEND _pmgs "${CMAKE_SOURCE_DIR}/${_pmg}")
	endforeach()
	add_custom_command(
		OUTPUT "${_out}"
		COMMAND "${CMAKE_COMMAND}" -E make_directory "${_dir}"
		COMMAND "${Python3_EXECUTABLE}" "${CMAKE_SOURCE_DIR}/passes/pmgen/pmgen.py"
			-o "${_out}" -p "${name}" ${_pmgs}
		DEPENDS "${CMAKE_SOURCE_DIR}/passes/pmgen/pmgen.py" ${_pmgs}
		COMMENT "Generating ${output}"
		VERBATIM)
	set_property(GLOBAL APPEND PROPERTY YOSYS_GENERATED_HEADERS "${_out}")
endfunction()

# Declare a generated header that compiled sources depend on.  Ninja needs the
# dependency spelled out because the header does not exist on a first build.
function(yosys_declare_generated_header path)
	set_property(GLOBAL APPEND PROPERTY YOSYS_GENERATED_HEADERS "${CMAKE_BINARY_DIR}/${path}")
endfunction()
