# generate_bram_types_sim.py records how it was invoked in its output, so it
# is run from the build directory by the same relative path as ever.
file(RELATIVE_PATH _bram_types_script "${CMAKE_BINARY_DIR}"
	"${CMAKE_SOURCE_DIR}/techlibs/quicklogic/qlf_k6n10f/generate_bram_types_sim.py")
add_custom_command(
	OUTPUT "${CMAKE_BINARY_DIR}/techlibs/quicklogic/qlf_k6n10f/bram_types_sim.v"
	COMMAND "${CMAKE_COMMAND}" -E make_directory
		"${CMAKE_BINARY_DIR}/techlibs/quicklogic/qlf_k6n10f"
	COMMAND "${Python3_EXECUTABLE}" "${_bram_types_script}"
		techlibs/quicklogic/qlf_k6n10f/bram_types_sim.v
	WORKING_DIRECTORY "${CMAKE_BINARY_DIR}"
	DEPENDS "${CMAKE_SOURCE_DIR}/techlibs/quicklogic/qlf_k6n10f/generate_bram_types_sim.py"
	COMMENT "Building techlibs/quicklogic/qlf_k6n10f/bram_types_sim.v"
	VERBATIM)
target_sources(yosys_objs PRIVATE techlibs/quicklogic/synth_quicklogic.cc)
target_sources(yosys_objs PRIVATE techlibs/quicklogic/ql_bram_merge.cc)
target_sources(yosys_objs PRIVATE techlibs/quicklogic/ql_bram_types.cc)
target_sources(yosys_objs PRIVATE techlibs/quicklogic/ql_dsp_simd.cc)
target_sources(yosys_objs PRIVATE techlibs/quicklogic/ql_dsp_io_regs.cc)
target_sources(yosys_objs PRIVATE techlibs/quicklogic/ql_ioff.cc)
target_sources(yosys_objs PRIVATE techlibs/quicklogic/ql_dsp_macc.cc)
yosys_pmgen(techlibs/quicklogic/ql_dsp_macc_pm.h ql_dsp_macc
	techlibs/quicklogic/ql_dsp_macc.pmg)
yosys_share_file(share/quicklogic/common techlibs/quicklogic/common/cells_sim.v)
yosys_share_file(share/quicklogic/pp3 techlibs/quicklogic/pp3/ffs_map.v)
yosys_share_file(share/quicklogic/pp3 techlibs/quicklogic/pp3/lut_map.v)
yosys_share_file(share/quicklogic/pp3 techlibs/quicklogic/pp3/latches_map.v)
yosys_share_file(share/quicklogic/pp3 techlibs/quicklogic/pp3/cells_map.v)
yosys_share_file(share/quicklogic/pp3 techlibs/quicklogic/pp3/cells_sim.v)
yosys_share_file(share/quicklogic/pp3 techlibs/quicklogic/pp3/abc9_model.v)
yosys_share_file(share/quicklogic/pp3 techlibs/quicklogic/pp3/abc9_map.v)
yosys_share_file(share/quicklogic/pp3 techlibs/quicklogic/pp3/abc9_unmap.v)
yosys_share_file(share/quicklogic/qlf_k6n10f techlibs/quicklogic/qlf_k6n10f/arith_map.v)
yosys_share_file(share/quicklogic/qlf_k6n10f techlibs/quicklogic/qlf_k6n10f/libmap_brams.txt)
yosys_share_file(share/quicklogic/qlf_k6n10f techlibs/quicklogic/qlf_k6n10f/libmap_brams_map.v)
yosys_share_file(share/quicklogic/qlf_k6n10f techlibs/quicklogic/qlf_k6n10f/brams_map.v)
yosys_share_file(share/quicklogic/qlf_k6n10f techlibs/quicklogic/qlf_k6n10f/brams_sim.v)
yosys_generated_share_file(share/quicklogic/qlf_k6n10f techlibs/quicklogic/qlf_k6n10f/bram_types_sim.v)
yosys_share_file(share/quicklogic/qlf_k6n10f techlibs/quicklogic/qlf_k6n10f/cells_sim.v)
yosys_share_file(share/quicklogic/qlf_k6n10f techlibs/quicklogic/qlf_k6n10f/ffs_map.v)
yosys_share_file(share/quicklogic/qlf_k6n10f techlibs/quicklogic/qlf_k6n10f/dsp_sim.v)
yosys_share_file(share/quicklogic/qlf_k6n10f techlibs/quicklogic/qlf_k6n10f/dsp_map.v)
yosys_share_file(share/quicklogic/qlf_k6n10f techlibs/quicklogic/qlf_k6n10f/dsp_final_map.v)
yosys_share_file(share/quicklogic/qlf_k6n10f techlibs/quicklogic/qlf_k6n10f/TDP18K_FIFO.v)
yosys_share_file(share/quicklogic/qlf_k6n10f techlibs/quicklogic/qlf_k6n10f/ufifo_ctl.v)
yosys_share_file(share/quicklogic/qlf_k6n10f techlibs/quicklogic/qlf_k6n10f/sram1024x18_mem.v)
