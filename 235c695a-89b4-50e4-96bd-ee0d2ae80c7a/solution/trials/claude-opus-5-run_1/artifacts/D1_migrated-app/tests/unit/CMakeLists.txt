# One GoogleTest program per *Test.cc, registered with CTest under the name of
# the program, so that GTEST_OUTPUT=json:<dir>/ lands one report per program.

file(GLOB_RECURSE YOSYS_UNIT_TESTS RELATIVE "${CMAKE_CURRENT_SOURCE_DIR}"
	CONFIGURE_DEPENDS "*Test.cc")
list(SORT YOSYS_UNIT_TESTS)

foreach(_source IN LISTS YOSYS_UNIT_TESTS)
	get_filename_component(_name "${_source}" NAME_WE)
	add_executable("${_name}" "${_source}")
	set_target_properties("${_name}" PROPERTIES
		RUNTIME_OUTPUT_DIRECTORY "${CMAKE_CURRENT_BINARY_DIR}")
	target_link_libraries("${_name}" PRIVATE
		yosys_build_settings
		libyosys
		GTest::gtest GTest::gmock GTest::gtest_main
		-pthread)
	add_test(NAME "${_name}" COMMAND "${_name}")
endforeach()
