# Build ABC from its own sources.
#
# ABC ships a list of modules and, per module, a list of source files.  Those
# lists are read straight out of the files that carry them, so that updating
# the ABC sources does not need this file touched.
#
# Yosys compiles all of ABC as C++ inside the `abc` namespace, with CUDD, and
# produces either the yosys-abc program or a static library to link into Yosys.

include_guard(GLOBAL)

set(YOSYS_ABC_DIR "${CMAKE_SOURCE_DIR}/abc")

if(NOT EXISTS "${YOSYS_ABC_DIR}/Makefile")
	message(FATAL_ERROR
		"The 'abc' directory does not contain ABC's sources.\n"
		"Initialize the submodule: run 'git submodule update --init' to set up "
		"'abc' as a submodule, or configure with -DYOSYS_WITHOUT_ABC=ON, or "
		"point -DYOSYS_ABCEXTERNAL=<abc command> at an ABC you already have.")
endif()

# Fold away line continuations so that a variable assignment is one line.
function(_yosys_abc_read_unwrapped path out_var)
	file(READ "${path}" _text)
	string(REGEX REPLACE "\\\\[ \t]*\r?\n[ \t]*" " " _text "${_text}")
	set(${out_var} "${_text}" PARENT_SCOPE)
endfunction()

# The module list, plus the CUDD modules that come with ABC_USE_CUDD.
_yosys_abc_read_unwrapped("${YOSYS_ABC_DIR}/Makefile" _abc_makefile)
set(ABC_MODULES "")
foreach(_pattern "MODULES[ \t]*:=[ \t]*([^\n]*)" "MODULES[ \t]*\\+=[ \t]*(src/bdd[^\n]*)")
	if(_abc_makefile MATCHES "${_pattern}")
		string(REGEX REPLACE "[ \t]+" ";" _words "${CMAKE_MATCH_1}")
		foreach(_word IN LISTS _words)
			# Skip the wildcard for the optional src/ext* modules and anything
			# else that is not a plain directory name.
			if(_word STREQUAL "" OR _word MATCHES "[$*]")
				continue()
			endif()
			if(IS_DIRECTORY "${YOSYS_ABC_DIR}/${_word}")
				list(APPEND ABC_MODULES "${_word}")
			endif()
		endforeach()
	endif()
endforeach()
# ABC also allows dropping extra modules into src/ext*.
file(GLOB _abc_ext_modules RELATIVE "${YOSYS_ABC_DIR}" "${YOSYS_ABC_DIR}/src/ext*")
foreach(_word IN LISTS _abc_ext_modules)
	if(IS_DIRECTORY "${YOSYS_ABC_DIR}/${_word}")
		list(APPEND ABC_MODULES "${_word}")
	endif()
endforeach()
list(REMOVE_DUPLICATES ABC_MODULES)

if(ABC_MODULES STREQUAL "")
	message(FATAL_ERROR "Could not work out ABC's module list from abc/Makefile")
endif()

set(ABC_SOURCES "")
set(_abc_module_files "")
foreach(_module IN LISTS ABC_MODULES)
	set(_module_make "${YOSYS_ABC_DIR}/${_module}/module.make")
	if(NOT EXISTS "${_module_make}")
		continue()
	endif()
	list(APPEND _abc_module_files "${_module_make}")
	_yosys_abc_read_unwrapped("${_module_make}" _module_text)
	string(REGEX REPLACE "SRC[ \t]*\\+?=" " " _module_text "${_module_text}")
	string(REGEX REPLACE "[ \t\r\n]+" ";" _words "${_module_text}")
	foreach(_word IN LISTS _words)
		if(_word MATCHES "\\.(c|cc|cpp)$")
			list(APPEND ABC_SOURCES "${YOSYS_ABC_DIR}/${_word}")
		endif()
	endforeach()
endforeach()

if(ABC_SOURCES STREQUAL "")
	message(FATAL_ERROR "Could not work out ABC's source list from abc/*/module.make")
endif()

# Keep ABC's own grouping of the translation units: C++ first, then C.
set(_abc_cc "")
set(_abc_cpp "")
set(_abc_c "")
foreach(_src IN LISTS ABC_SOURCES)
	if(_src MATCHES "\\.cc$")
		list(APPEND _abc_cc "${_src}")
	elseif(_src MATCHES "\\.cpp$")
		list(APPEND _abc_cpp "${_src}")
	else()
		list(APPEND _abc_c "${_src}")
	endif()
endforeach()
set(ABC_SOURCES ${_abc_cc} ${_abc_cpp} ${_abc_c})

# Re-run configuration when ABC's source lists change.
set_property(DIRECTORY "${CMAKE_SOURCE_DIR}" APPEND
	PROPERTY CMAKE_CONFIGURE_DEPENDS "${YOSYS_ABC_DIR}/Makefile" ${_abc_module_files})

set(ABC_MAIN_SOURCE "${YOSYS_ABC_DIR}/src/base/main/main.c")
set(ABC_LIB_SOURCES ${ABC_SOURCES})
list(REMOVE_ITEM ABC_LIB_SOURCES "${ABC_MAIN_SOURCE}")

# ABC's C sources are compiled by the C++ compiler, in a namespace.
set_source_files_properties(${ABC_SOURCES} PROPERTIES LANGUAGE CXX)

set(ABC_COMPILE_OPTIONS
	-Wall -Wno-unused-function -Wno-write-strings -Wno-sign-compare)
if(CMAKE_SYSTEM_PROCESSOR MATCHES "arm")
	list(APPEND ABC_COMPILE_OPTIONS -DABC_MEMALIGN=4)
endif()
# Yosys always asks for the C99 stdint.h types rather than probing for them.
list(APPEND ABC_COMPILE_OPTIONS -DABC_USE_STDINT_H)
if(CMAKE_SYSTEM_NAME STREQUAL "OpenBSD")
	list(APPEND ABC_COMPILE_OPTIONS -DABC_NO_RLIMIT)
endif()
if(YOSYS_WASI)
	list(APPEND ABC_COMPILE_OPTIONS -D_WASI_EMULATED_PROCESS_CLOCKS
		-DABC_NO_DYNAMIC_LINKING -DABC_NO_RLIMIT)
endif()
list(APPEND ABC_COMPILE_OPTIONS -DABC_NAMESPACE=abc -fpermissive -x c++)
list(APPEND ABC_COMPILE_OPTIONS -DABC_USE_CUDD=1)

set(ABC_LIBS "")
if(YOSYS_ENABLE_READLINE AND NOT YOSYS_WASI)
	list(APPEND ABC_COMPILE_OPTIONS -DABC_USE_READLINE)
	list(APPEND ABC_LIBS -lreadline)
endif()
if(YOSYS_ENABLE_THREADS)
	list(APPEND ABC_COMPILE_OPTIONS -DABC_USE_PTHREADS)
	list(APPEND ABC_LIBS -lpthread)
endif()
if(CMAKE_CXX_COMPILER_ID STREQUAL "GNU")
	list(APPEND ABC_COMPILE_OPTIONS -Wno-unused-but-set-variable)
endif()
list(APPEND ABC_LIBS -lm)
if(NOT CMAKE_SYSTEM_NAME MATCHES "^(FreeBSD|OpenBSD|NetBSD)$")
	list(APPEND ABC_LIBS -ldl)
endif()
if(NOT CMAKE_SYSTEM_NAME MATCHES "^(FreeBSD|OpenBSD|NetBSD|Darwin)$")
	list(APPEND ABC_LIBS -lrt)
endif()
list(APPEND ABC_LIBS -lstdc++)

# ABC's own optimisation level; a smaller one for WebAssembly.
if(YOSYS_WASI)
	set(_abc_opt_flags_default -Os)
else()
	set(_abc_opt_flags_default -g -O)
endif()
set(YOSYS_ABC_OPT_FLAGS "${_abc_opt_flags_default}" CACHE STRING
	"Optimisation flags ABC itself is compiled with")
set(ABC_OPT_FLAGS ${YOSYS_ABC_OPT_FLAGS})

function(_yosys_abc_target target)
	target_include_directories(${target} PRIVATE "${YOSYS_ABC_DIR}/src")
	target_compile_options(${target} PRIVATE ${ABC_OPT_FLAGS} ${ABC_COMPILE_OPTIONS})
	set_target_properties(${target} PROPERTIES
		CXX_STANDARD 17
		CXX_STANDARD_REQUIRED ON
		CXX_EXTENSIONS OFF)
	# ABC is built without exceptions.
	target_compile_options(${target} PRIVATE -fno-exceptions)
endfunction()

if(YOSYS_LINK_ABC)
	# Linked straight into Yosys, so it has to be position independent.
	add_library(yosys-libabc STATIC ${ABC_LIB_SOURCES})
	_yosys_abc_target(yosys-libabc)
	target_compile_options(yosys-libabc PRIVATE -fPIC)
	set_target_properties(yosys-libabc PROPERTIES
		PREFIX ""
		OUTPUT_NAME "${YOSYS_PROGRAM_PREFIX}yosys-libabc")
elseif(YOSYS_BUILD_ABC_PROGRAM)
	add_executable(yosys-abc ${ABC_SOURCES})
	_yosys_abc_target(yosys-abc)
	target_link_libraries(yosys-abc PRIVATE ${ABC_LIBS})
	set_target_properties(yosys-abc PROPERTIES
		OUTPUT_NAME "${YOSYS_PROGRAM_PREFIX}yosys-abc"
		POSITION_INDEPENDENT_CODE OFF)
endif()
