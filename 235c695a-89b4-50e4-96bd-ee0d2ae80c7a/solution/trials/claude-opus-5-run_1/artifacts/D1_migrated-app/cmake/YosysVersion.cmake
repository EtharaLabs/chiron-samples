# Work out the Yosys version strings.
#
# The base version lives in the top level CMakeLists.txt (YOSYS_VERSION); this
# module decorates it with the information that can only be had from the
# surrounding source tree:
#
#   * a "+<n>" suffix counting commits since the matching release tag, or
#     "+post" when git is available but the sources are not a repository,
#   * the commit the sources came from, taken from .gitcommit when that file
#     has been expanded by git-archive(1) and from git otherwise,
#   * the "<owner>/<repo> at <branch>" annotation for non-upstream builds.

include_guard(GLOBAL)

# `command -v git`: only the command search path counts, so that a build with
# git deliberately kept off PATH behaves like a build on a machine without it.
find_program(YOSYS_GIT_EXECUTABLE NAMES git PATHS ENV PATH NO_DEFAULT_PATH
	DOC "git executable used to describe the source tree")
mark_as_advanced(YOSYS_GIT_EXECUTABLE)

# Run git in the build directory, as the previous build did, and hand back the
# first line of its output.
function(_yosys_git out_var)
	set(_result "")
	if(YOSYS_GIT_EXECUTABLE)
		execute_process(
			COMMAND "${YOSYS_GIT_EXECUTABLE}" ${ARGN}
			WORKING_DIRECTORY "${CMAKE_BINARY_DIR}"
			OUTPUT_VARIABLE _out
			RESULT_VARIABLE _rc
			ERROR_QUIET)
		if(_rc EQUAL 0)
			string(REGEX REPLACE "\n.*" "" _out "${_out}")
			string(STRIP "${_out}" _result)
		endif()
	endif()
	set(${out_var} "${_result}" PARENT_SCOPE)
endfunction()

set(YOSYS_VER "${YOSYS_VERSION}")

set(_yosys_in_git_repo FALSE)
if(YOSYS_GIT_EXECUTABLE)
	_yosys_git(_git_dir rev-parse --git-dir)
	if(NOT _git_dir STREQUAL "")
		set(_yosys_in_git_repo TRUE)
		_yosys_git(_commit_count rev-list --count "v${YOSYS_VERSION}..HEAD")
		if(_commit_count STREQUAL "")
			set(_commit_count "0")
		endif()
		if(NOT _commit_count STREQUAL "0")
			set(YOSYS_VER "${YOSYS_VERSION}+${_commit_count}")
		endif()
	else()
		set(YOSYS_VER "${YOSYS_VERSION}+post")
	endif()
endif()

# YOSYS_MAJOR/MINOR/COMMIT reproduce the cut(1) pipelines of the old build,
# including `cut -d+ -f2` echoing the whole string back when there is no "+".
string(REGEX REPLACE "\\..*" "" YOSYS_MAJOR "${YOSYS_VER}")
string(REGEX REPLACE "^[^.]*\\.([^.+]*).*$" "\\1" YOSYS_MINOR "${YOSYS_VER}")
if(YOSYS_VER MATCHES "\\+")
	string(REGEX REPLACE "^[^+]*\\+" "" YOSYS_COMMIT "${YOSYS_VER}")
else()
	set(YOSYS_COMMIT "${YOSYS_VER}")
endif()

# .gitcommit carries the commit hash in archives produced by git-archive(1)
# (see .gitattributes); in a repository it is still in its unexpanded form and
# git itself has to be asked.
set(_tarball_git_rev "")
if(EXISTS "${CMAKE_SOURCE_DIR}/.gitcommit")
	file(READ "${CMAKE_SOURCE_DIR}/.gitcommit" _tarball_git_rev)
	string(REGEX REPLACE "\n.*" "" _tarball_git_rev "${_tarball_git_rev}")
	string(STRIP "${_tarball_git_rev}" _tarball_git_rev)
endif()

if(_tarball_git_rev MATCHES "Format:")
	_yosys_git(YOSYS_GIT_REV --git-dir "${CMAKE_SOURCE_DIR}/.git" rev-parse --short=9 HEAD)
	if(YOSYS_GIT_REV STREQUAL "")
		set(YOSYS_GIT_REV "UNKNOWN")
	endif()
	set(YOSYS_GIT_DIRTY "-dirty")
	if(YOSYS_GIT_EXECUTABLE)
		execute_process(
			COMMAND "${YOSYS_GIT_EXECUTABLE}" --git-dir "${CMAKE_SOURCE_DIR}/.git"
				diff --exit-code --quiet
			WORKING_DIRECTORY "${CMAKE_BINARY_DIR}"
			RESULT_VARIABLE _diff_rc
			OUTPUT_QUIET ERROR_QUIET)
		if(_diff_rc EQUAL 0)
			set(YOSYS_GIT_DIRTY "")
		endif()
	endif()
else()
	set(YOSYS_GIT_REV "${_tarball_git_rev}")
	set(YOSYS_GIT_DIRTY "")
endif()

set(YOSYS_GIT_STR "${YOSYS_GIT_REV}${YOSYS_GIT_DIRTY}")

# Builds from a fork or a topic branch say so in the version banner.
set(YOSYS_REPO "")
if(_yosys_in_git_repo)
	_yosys_git(_git_remote config --get remote.origin.url)
	string(TOLOWER "${_git_remote}" _git_remote)
	string(STRIP "${_git_remote}" _git_remote)
	if(NOT _git_remote STREQUAL "")
		# Split on ':' and '/' and keep the last two components, dropping a
		# trailing ".git".
		string(REGEX REPLACE "[:/]" ";" _remote_parts "${_git_remote}")
		list(LENGTH _remote_parts _remote_len)
		if(_remote_len GREATER_EQUAL 2)
			math(EXPR _owner_idx "${_remote_len} - 2")
			math(EXPR _name_idx "${_remote_len} - 1")
			list(GET _remote_parts ${_owner_idx} _remote_owner)
			list(GET _remote_parts ${_name_idx} _remote_name)
			string(REGEX REPLACE "\\.git$" "" _remote_name "${_remote_name}")
			set(YOSYS_REPO "${_remote_owner}/${_remote_name}")
		endif()
	endif()
	if(YOSYS_REPO STREQUAL "yosyshq/yosys")
		set(YOSYS_REPO "")
	endif()
	_yosys_git(_git_branch rev-parse --abbrev-ref HEAD)
	if(NOT _git_branch STREQUAL "main"
			AND NOT _git_branch STREQUAL "HEAD"
			AND NOT _git_branch MATCHES "^release/v")
		set(YOSYS_REPO "${YOSYS_REPO} at ${_git_branch}")
	endif()
	string(STRIP "${YOSYS_REPO}" YOSYS_REPO)
endif()

# Compose the banner shown by `yosys -V`.  Has to run after the compile flags
# are known, because the flags are part of it.
function(yosys_compose_version_string)
	# `$(CXX) --version | tr ' ()' '\n' | grep '^[0-9]' | head -n1`
	execute_process(
		COMMAND "${CMAKE_CXX_COMPILER}" --version
		OUTPUT_VARIABLE _ver_out
		ERROR_QUIET
		RESULT_VARIABLE _ver_rc)
	set(_compiler_version "")
	string(REGEX REPLACE "[ ()]" "\n" _ver_out "${_ver_out}")
	string(REPLACE ";" "\\;" _ver_out "${_ver_out}")
	string(REPLACE "\n" ";" _ver_lines "${_ver_out}")
	foreach(_line IN LISTS _ver_lines)
		if(_line MATCHES "^[0-9]")
			set(_compiler_version "${_line}")
			break()
		endif()
	endforeach()

	get_filename_component(_cxx_name "${CMAKE_CXX_COMPILER}" NAME)

	# `$(filter -f% -m% -O% -DNDEBUG,$(CXXFLAGS))`
	set(_filtered "")
	foreach(_flag IN LISTS YOSYS_CXXFLAGS_REPORTED)
		if(_flag MATCHES "^-f" OR _flag MATCHES "^-m" OR _flag MATCHES "^-O"
				OR _flag STREQUAL "-DNDEBUG")
			list(APPEND _filtered "${_flag}")
		endif()
	endforeach()

	set(_compiler "${_cxx_name} ${_compiler_version}")
	foreach(_flag IN LISTS _filtered)
		string(APPEND _compiler " ${_flag}")
	endforeach()

	set(_str "Yosys ${YOSYS_VER} (git sha1 ${YOSYS_GIT_STR}, ${_compiler})")
	if(NOT YOSYS_REPO STREQUAL "")
		set(_str "${_str} [${YOSYS_REPO}]")
	endif()
	set(YOSYS_VER_STR "${_str}" PARENT_SCOPE)
	set(YOSYS_COMPILER_STR "${_compiler}" PARENT_SCOPE)
endfunction()
