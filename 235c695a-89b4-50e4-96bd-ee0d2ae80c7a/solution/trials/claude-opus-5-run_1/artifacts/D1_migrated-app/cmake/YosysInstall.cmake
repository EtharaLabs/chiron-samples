# Installation rules.
#
# The programs go into <prefix>/bin, the share/ tree into
# <prefix>/share/<prefix->yosys, and libyosys, when it is wanted, into
# <prefix>/lib/<prefix->yosys.  Debug information is stripped out of the
# installed programs, except in a debug build.

include_guard(GLOBAL)

install(TARGETS yosys RUNTIME DESTINATION "${YOSYS_BINDIR_REL}")

if(YOSYS_BUILD_ABC_PROGRAM)
	install(TARGETS yosys-abc RUNTIME DESTINATION "${YOSYS_BINDIR_REL}")
endif()

if(TARGET yosys-filterlib)
	install(TARGETS yosys-filterlib RUNTIME DESTINATION "${YOSYS_BINDIR_REL}")
endif()

install(PROGRAMS "${YOSYS_CONFIG_PROGRAM}" DESTINATION "${YOSYS_BINDIR_REL}")

get_property(_yosys_python_programs GLOBAL PROPERTY YOSYS_PYTHON_PROGRAMS)
install(PROGRAMS ${_yosys_python_programs} DESTINATION "${YOSYS_BINDIR_REL}")

# `cp -r share/. <datdir>/.`: the modes come along with the files.
install(DIRECTORY "${CMAKE_BINARY_DIR}/share/"
	DESTINATION "${YOSYS_DATDIR_REL}"
	USE_SOURCE_PERMISSIONS)

if(YOSYS_INSTALL_LIBRARY)
	# The shared library keeps the executable bit it is linked with; the static
	# archive is an ordinary file.
	install(TARGETS libyosys
		LIBRARY DESTINATION "${YOSYS_LIBDIR_REL}"
			PERMISSIONS
				OWNER_READ OWNER_WRITE OWNER_EXECUTE
				GROUP_READ GROUP_EXECUTE
				WORLD_READ WORLD_EXECUTE
		ARCHIVE DESTINATION "${YOSYS_LIBDIR_REL}")
endif()

# Strip the installed copies.  `strip -S` leaves the symbol table in place;
# the programs that carry no debug information of interest are stripped whole.
if(NOT YOSYS_DEBUG_BUILD AND CMAKE_STRIP)
	function(_yosys_install_strip destination name)
		set(_options "")
		if(ARGC GREATER 2)
			set(_options "${ARGV2}")
		endif()
		install(CODE "
			set(_file \"\$ENV{DESTDIR}\${CMAKE_INSTALL_PREFIX}/${destination}/${name}\")
			if(EXISTS \"\${_file}\")
				message(STATUS \"Stripping: \${_file}\")
				execute_process(COMMAND \"${CMAKE_STRIP}\" ${_options} \"\${_file}\"
					RESULT_VARIABLE _rc)
				if(NOT _rc EQUAL 0)
					message(FATAL_ERROR \"strip failed on \${_file}\")
				endif()
			endif()
		")
	endfunction()

	_yosys_install_strip("${YOSYS_BINDIR_REL}" "${YOSYS_PROGRAM_PREFIX}yosys" -S)
	if(YOSYS_BUILD_ABC_PROGRAM)
		_yosys_install_strip("${YOSYS_BINDIR_REL}" "${YOSYS_PROGRAM_PREFIX}yosys-abc")
	endif()
	if(TARGET yosys-filterlib)
		_yosys_install_strip("${YOSYS_BINDIR_REL}" "${YOSYS_PROGRAM_PREFIX}yosys-filterlib")
	endif()
	if(YOSYS_INSTALL_LIBRARY AND BUILD_SHARED_LIBS)
		_yosys_install_strip("${YOSYS_LIBDIR_REL}" "libyosys.so" -S)
	endif()
endif()

# The pyosys package, when it is built into libyosys, is installed alongside
# the other Python packages.
if(YOSYS_ENABLE_PYTHON)
	install(FILES "${CMAKE_SOURCE_DIR}/pyosys/__init__.py"
		DESTINATION "${YOSYS_PYTHON_DESTDIR}/${YOSYS_PYTHON_PACKAGE}")
	install(PROGRAMS "$<TARGET_FILE:libyosys>"
		DESTINATION "${YOSYS_PYTHON_DESTDIR}/${YOSYS_PYTHON_PACKAGE}")
	install(DIRECTORY "${CMAKE_BINARY_DIR}/share"
		DESTINATION "${YOSYS_PYTHON_DESTDIR}/${YOSYS_PYTHON_PACKAGE}"
		USE_SOURCE_PERMISSIONS)
	if(YOSYS_BUILD_ABC_PROGRAM)
		install(PROGRAMS "$<TARGET_FILE:yosys-abc>"
			DESTINATION "${YOSYS_PYTHON_DESTDIR}/${YOSYS_PYTHON_PACKAGE}"
			RENAME "yosys-abc")
	endif()
endif()
