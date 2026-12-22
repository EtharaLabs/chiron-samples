cmake_minimum_required(VERSION 3.20)

list(APPEND CMAKE_MODULE_PATH "${CMAKE_CURRENT_SOURCE_DIR}/cmake")

# The one place the Yosys version is written down.  The Python packaging reads
# it back out of this file, so keep the assignment on a single line.
set(YOSYS_VERSION "0.66")

project(yosys
	VERSION ${YOSYS_VERSION}
	DESCRIPTION "Yosys Open SYnthesis Suite"
	HOMEPAGE_URL "https://yosyshq.net/yosys/"
	LANGUAGES C CXX)

set(CMAKE_CXX_STANDARD 20 CACHE STRING "C++ standard to build Yosys with")
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

# Everything the build produces lands at the top of the build directory, next
# to the share/ tree, which is where Yosys looks for it at run time.
set(CMAKE_RUNTIME_OUTPUT_DIRECTORY "${CMAKE_BINARY_DIR}")
set(CMAKE_LIBRARY_OUTPUT_DIRECTORY "${CMAKE_BINARY_DIR}")
set(CMAKE_ARCHIVE_OUTPUT_DIRECTORY "${CMAKE_BINARY_DIR}")

include(YosysHelpers)
include(YosysOptions)

find_package(Python3 REQUIRED COMPONENTS Interpreter)
find_program(BISON_EXECUTABLE NAMES bison REQUIRED DOC "bison parser generator")
find_program(FLEX_EXECUTABLE NAMES flex REQUIRED DOC "flex lexer generator")
mark_as_advanced(BISON_EXECUTABLE FLEX_EXECUTABLE)

include(YosysVersion)
include(YosysBuildFlags)

yosys_compose_version_string()
message(STATUS "Building ${YOSYS_VER_STR}")

# ----------------------------------------------------------------- yosys-config

# yosys-config is complete as soon as the build has been configured; nothing
# needs compiling for it.
function(yosys_write_config_script output)
	get_filename_component(CXX "${CMAKE_CXX_COMPILER}" NAME)
	set(CXXFLAGS "${YOSYS_CONFIG_CXXFLAGS}")
	set(LINKFLAGS "${YOSYS_CONFIG_LINKFLAGS}")
	set(LIBS "${YOSYS_CONFIG_LIBS}")
	set(BINDIR "${YOSYS_BINDIR}")
	set(DATDIR "${YOSYS_DATDIR}")
	configure_file("${CMAKE_SOURCE_DIR}/misc/yosys-config.in" "${output}" @ONLY
		FILE_PERMISSIONS
			OWNER_READ OWNER_WRITE OWNER_EXECUTE
			GROUP_READ GROUP_EXECUTE
			WORLD_READ WORLD_EXECUTE)
endfunction()

set(YOSYS_CONFIG_PROGRAM "${CMAKE_BINARY_DIR}/${YOSYS_PROGRAM_PREFIX}yosys-config")
yosys_write_config_script("${YOSYS_CONFIG_PROGRAM}")

# ---------------------------------------------------------------- version stamp

configure_file("${CMAKE_SOURCE_DIR}/cmake/version.cc.in"
	"${CMAKE_BINARY_DIR}/kernel/version.cc" @ONLY)

# ------------------------------------------------------------- shared compile

# Carries everything every Yosys translation unit is compiled with, so that the
# unit tests and any other consumer inside this build get the same treatment.
add_library(yosys_build_settings INTERFACE)
target_compile_options(yosys_build_settings INTERFACE ${YOSYS_COMPILE_OPTIONS})
target_include_directories(yosys_build_settings INTERFACE
	"${CMAKE_BINARY_DIR}" "${CMAKE_SOURCE_DIR}")

# Carries the link flags and libraries, in the order they have always been
# passed to the linker.
add_library(yosys_link_settings INTERFACE)
target_link_options(yosys_link_settings INTERFACE ${YOSYS_LINK_OPTIONS})
target_link_libraries(yosys_link_settings INTERFACE ${YOSYS_LIBS})

# ------------------------------------------------------------------- objects

# Everything except kernel/driver.cc, which only the yosys program itself gets;
# libyosys is built from exactly these objects.
add_library(yosys_objs OBJECT "${CMAKE_BINARY_DIR}/kernel/version.cc")
target_link_libraries(yosys_objs PUBLIC yosys_build_settings)

# The source lists, one per directory, as the build has always been organised.
# They are included rather than added as subdirectories so that every rule for
# a generated file lives in the same scope as the targets that consume it.
include(kernel/sources.cmake)
include(libs/sources.cmake)
include(frontends/sources.cmake)
include(passes/sources.cmake)
include(backends/sources.cmake)
include(techlibs/sources.cmake)

if(YOSYS_ENABLE_PYTHON)
	include(pyosys/sources.cmake)
endif()

# The generated headers have to exist before anything is compiled; after that
# the compiler's own dependency output keeps them up to date.
get_property(_generated_headers GLOBAL PROPERTY YOSYS_GENERATED_HEADERS)
add_custom_target(yosys_generated_headers DEPENDS ${_generated_headers})
add_dependencies(yosys_objs yosys_generated_headers)

# ------------------------------------------------------------------- share tree

get_property(_share_files GLOBAL PROPERTY YOSYS_SHARE_FILES)
add_custom_target(share ALL DEPENDS ${_share_files})

# --------------------------------------------------------------------- programs

add_executable(yosys kernel/driver.cc)
set_target_properties(yosys PROPERTIES
	OUTPUT_NAME "${YOSYS_PROGRAM_PREFIX}yosys")
target_link_libraries(yosys PRIVATE yosys_build_settings yosys_objs)
if(YOSYS_LINK_ABC)
	target_link_libraries(yosys PRIVATE yosys-libabc)
endif()
# libpython, which only the embedded interpreter in the program needs, goes in
# ahead of the libraries everything links against, just as it always did.
if(YOSYS_ENABLE_PYTHON)
	target_link_libraries(yosys PRIVATE ${YOSYS_PYTHON_EXE_LIBS})
endif()
target_link_libraries(yosys PRIVATE yosys_link_settings ${YOSYS_VERIFIC_LIBS})

if(BUILD_SHARED_LIBS)
	add_library(libyosys SHARED)
else()
	add_library(libyosys STATIC)
endif()
set_target_properties(libyosys PROPERTIES
	PREFIX ""
	OUTPUT_NAME "libyosys")
target_link_libraries(libyosys PRIVATE yosys_build_settings yosys_objs)
if(YOSYS_LINK_ABC)
	target_link_libraries(libyosys PRIVATE yosys-libabc)
endif()
target_link_libraries(libyosys PUBLIC yosys_link_settings)
target_link_libraries(libyosys PRIVATE ${YOSYS_VERIFIC_LIBS})

if(NOT YOSYS_DISABLE_SPAWN)
	add_executable(yosys-filterlib passes/techmap/filterlib.cc)
	set_target_properties(yosys-filterlib PROPERTIES
		OUTPUT_NAME "${YOSYS_PROGRAM_PREFIX}yosys-filterlib")
	target_link_libraries(yosys-filterlib PRIVATE yosys_build_settings)
	if(YOSYS_ENABLE_PYTHON)
		target_link_libraries(yosys-filterlib PRIVATE ${YOSYS_PYTHON_EXE_LIBS})
	endif()
	target_link_libraries(yosys-filterlib PRIVATE yosys_link_settings)
endif()

# yosys-smtbmc and yosys-witness are the Python drivers with their search path
# for the share/python3 modules filled in.
function(yosys_add_python_program target name source)
	set(_out "${CMAKE_BINARY_DIR}/${YOSYS_PROGRAM_PREFIX}${name}")
	add_custom_command(
		OUTPUT "${_out}"
		COMMAND "${CMAKE_COMMAND}"
			"-DINPUT=${CMAKE_SOURCE_DIR}/${source}"
			"-DOUTPUT=${_out}"
			"-DPROGRAM_PREFIX=${YOSYS_PROGRAM_PREFIX}"
			-P "${CMAKE_SOURCE_DIR}/cmake/YosysSysPath.cmake"
		DEPENDS "${CMAKE_SOURCE_DIR}/${source}"
			"${CMAKE_SOURCE_DIR}/cmake/YosysSysPath.cmake"
		COMMENT "Building ${YOSYS_PROGRAM_PREFIX}${name}"
		VERBATIM)
	add_custom_target("${target}" ALL DEPENDS "${_out}")
	set_property(GLOBAL APPEND PROPERTY YOSYS_PYTHON_PROGRAMS "${_out}")
endfunction()

yosys_add_python_program(smtbmc_program yosys-smtbmc backends/smt2/smtbmc.py)
yosys_add_python_program(witness_program yosys-witness backends/smt2/witness.py)

# ------------------------------------------------------------------------- abc

if(YOSYS_ENABLE_ABC)
	# yosys-abc is part of the default build, but -- as in the build this
	# replaces -- not a prerequisite of the yosys target itself: yosys only
	# needs it at the point an abc pass is actually run.
	include(YosysAbc)
endif()

# --------------------------------------------------------------------- install

include(YosysInstall)

# ----------------------------------------------------------------- unit tests

find_package(GTest QUIET)
if(GTest_FOUND OR GTEST_FOUND)
	enable_testing()
	add_subdirectory(tests/unit)
else()
	message(STATUS "GoogleTest was not found; the unit tests will not be built")
endif()

# ---------------------------------------------------------------------- docs

include(YosysDocs)

# ------------------------------------------------------------------- coverage

if(YOSYS_ENABLE_COVERAGE)
	include(YosysCoverage)
endif()
