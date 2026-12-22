target_sources(yosys_objs PRIVATE techlibs/gatemate/synth_gatemate.cc)
target_sources(yosys_objs PRIVATE techlibs/gatemate/gatemate_foldinv.cc)
yosys_share_file(share/gatemate techlibs/gatemate/reg_map.v)
yosys_share_file(share/gatemate techlibs/gatemate/mux_map.v)
yosys_share_file(share/gatemate techlibs/gatemate/lut_map.v)
yosys_share_file(share/gatemate techlibs/gatemate/mul_map.v)
yosys_share_file(share/gatemate techlibs/gatemate/arith_map.v)
yosys_share_file(share/gatemate techlibs/gatemate/cells_sim.v)
yosys_share_file(share/gatemate techlibs/gatemate/cells_bb.v)
yosys_share_file(share/gatemate techlibs/gatemate/brams_map.v)
yosys_share_file(share/gatemate techlibs/gatemate/brams.txt)
yosys_share_file(share/gatemate techlibs/gatemate/brams_init_20.vh)
yosys_share_file(share/gatemate techlibs/gatemate/brams_init_40.vh)
yosys_share_file(share/gatemate techlibs/gatemate/inv_map.v)

# make_lut_tree_lib.py writes both of its outputs below techlibs/gatemate,
# relative to wherever it is run from.
add_custom_command(
	OUTPUT "${CMAKE_BINARY_DIR}/techlibs/gatemate/lut_tree_cells.genlib"
		"${CMAKE_BINARY_DIR}/techlibs/gatemate/lut_tree_map.v"
	COMMAND "${CMAKE_COMMAND}" -E make_directory
		"${CMAKE_BINARY_DIR}/techlibs/gatemate"
	COMMAND "${Python3_EXECUTABLE}"
		"${CMAKE_SOURCE_DIR}/techlibs/gatemate/make_lut_tree_lib.py"
	WORKING_DIRECTORY "${CMAKE_BINARY_DIR}"
	DEPENDS "${CMAKE_SOURCE_DIR}/techlibs/gatemate/make_lut_tree_lib.py"
	COMMENT "Building techlibs/gatemate/lut_tree_cells.genlib"
	VERBATIM)

yosys_generated_share_file(share/gatemate techlibs/gatemate/lut_tree_cells.genlib)
yosys_generated_share_file(share/gatemate techlibs/gatemate/lut_tree_map.v)
