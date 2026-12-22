target_sources(yosys_objs PRIVATE techlibs/common/synth.cc)
target_sources(yosys_objs PRIVATE techlibs/common/prep.cc)
target_sources(yosys_objs PRIVATE techlibs/common/opensta.cc)
target_sources(yosys_objs PRIVATE techlibs/common/sdc_expand.cc)
# kernel/register.cc includes these.
foreach(_lib simlib simcells)
	add_custom_command(
		OUTPUT "${CMAKE_BINARY_DIR}/techlibs/common/${_lib}_help.inc"
		COMMAND "${CMAKE_COMMAND}" -E make_directory
			"${CMAKE_BINARY_DIR}/techlibs/common"
		COMMAND "${CMAKE_COMMAND}"
			"-DOUTPUT=${CMAKE_BINARY_DIR}/techlibs/common/${_lib}_help.inc"
			"-DRUN=${Python3_EXECUTABLE};${CMAKE_SOURCE_DIR}/techlibs/common/cellhelp.py;${CMAKE_SOURCE_DIR}/techlibs/common/${_lib}.v"
			"-DWORKDIR=${CMAKE_BINARY_DIR}"
			-P "${CMAKE_SOURCE_DIR}/cmake/YosysRedirect.cmake"
		DEPENDS "${CMAKE_SOURCE_DIR}/techlibs/common/cellhelp.py"
			"${CMAKE_SOURCE_DIR}/techlibs/common/${_lib}.v"
			"${CMAKE_SOURCE_DIR}/cmake/YosysRedirect.cmake"
		COMMENT "Building techlibs/common/${_lib}_help.inc"
		VERBATIM)
	yosys_declare_generated_header("techlibs/common/${_lib}_help.inc")
endforeach()

yosys_share_file(share techlibs/common/simlib.v)
yosys_share_file(share techlibs/common/simcells.v)
yosys_share_file(share techlibs/common/techmap.v)
yosys_share_file(share techlibs/common/smtmap.v)
yosys_share_file(share techlibs/common/pmux2mux.v)
yosys_share_file(share techlibs/common/adff2dff.v)
yosys_share_file(share techlibs/common/dff2ff.v)
yosys_share_file(share techlibs/common/gate2lut.v)
yosys_share_file(share techlibs/common/cmp2lut.v)
yosys_share_file(share techlibs/common/mul2dsp.v)
yosys_share_file(share techlibs/common/abc9_model.v)
yosys_share_file(share techlibs/common/abc9_map.v)
yosys_share_file(share techlibs/common/abc9_unmap.v)
yosys_share_file(share techlibs/common/cmp2lcu.v)
yosys_share_file(share techlibs/common/cmp2softlogic.v)
yosys_share_file(share/choices techlibs/common/choices/kogge-stone.v)
yosys_share_file(share/choices techlibs/common/choices/han-carlson.v)
yosys_share_file(share/choices techlibs/common/choices/sklansky.v)
