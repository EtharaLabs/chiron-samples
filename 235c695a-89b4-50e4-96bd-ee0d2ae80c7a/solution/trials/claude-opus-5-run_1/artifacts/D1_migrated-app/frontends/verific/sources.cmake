target_sources(yosys_objs PRIVATE frontends/verific/verific.cc)

if(YOSYS_ENABLE_VERIFIC)
	target_sources(yosys_objs PRIVATE frontends/verific/verificsva.cc)

	# The VHDL package databases that ship with Verific are copied into the
	# share/ tree, one directory per language revision.
	if(YOSYS_VERIFIC_VHDL)
		set(_vdb_years 1987 1993 2008 2019)
		set(_vdbs "")
		set(_vdb_copy "")
		foreach(_year IN LISTS _vdb_years)
			list(APPEND _vdbs "${CMAKE_BINARY_DIR}/share/verific/vhdl_vdbs_${_year}")
			list(APPEND _vdb_copy COMMAND "${CMAKE_COMMAND}" -E copy_directory
				"${YOSYS_VERIFIC_DIR}/vhdl_packages/vdbs_${_year}"
				"${CMAKE_BINARY_DIR}/share/verific.new/vhdl_vdbs_${_year}")
		endforeach()
		add_custom_command(
			OUTPUT ${_vdbs}
			COMMAND "${CMAKE_COMMAND}" -E rm -rf "${CMAKE_BINARY_DIR}/share/verific.new"
			COMMAND "${CMAKE_COMMAND}" -E make_directory "${CMAKE_BINARY_DIR}/share/verific.new"
			${_vdb_copy}
			COMMAND "${CMAKE_COMMAND}"
				"-DDIRECTORY=${CMAKE_BINARY_DIR}/share/verific.new"
				-P "${CMAKE_SOURCE_DIR}/cmake/YosysChmodRX.cmake"
			COMMAND "${CMAKE_COMMAND}" -E rm -rf "${CMAKE_BINARY_DIR}/share/verific"
			COMMAND "${CMAKE_COMMAND}" -E rename
				"${CMAKE_BINARY_DIR}/share/verific.new"
				"${CMAKE_BINARY_DIR}/share/verific"
			COMMENT "Creating share/verific"
			VERBATIM)
		set_property(GLOBAL APPEND PROPERTY YOSYS_SHARE_FILES ${_vdbs})
	endif()
endif()
