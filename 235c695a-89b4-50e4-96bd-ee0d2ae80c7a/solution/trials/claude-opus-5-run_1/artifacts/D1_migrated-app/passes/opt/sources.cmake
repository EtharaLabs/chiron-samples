target_sources(yosys_objs PRIVATE passes/opt/opt.cc)
target_sources(yosys_objs PRIVATE passes/opt/opt_merge.cc)
target_sources(yosys_objs PRIVATE passes/opt/opt_mem.cc)
target_sources(yosys_objs PRIVATE passes/opt/opt_mem_feedback.cc)
target_sources(yosys_objs PRIVATE passes/opt/opt_mem_priority.cc)
target_sources(yosys_objs PRIVATE passes/opt/opt_mem_widen.cc)
target_sources(yosys_objs PRIVATE passes/opt/opt_muxtree.cc)
target_sources(yosys_objs PRIVATE passes/opt/opt_reduce.cc)
target_sources(yosys_objs PRIVATE passes/opt/opt_dff.cc)
target_sources(yosys_objs PRIVATE passes/opt/opt_share.cc)
target_sources(yosys_objs PRIVATE passes/opt/opt_expr.cc)
target_sources(yosys_objs PRIVATE passes/opt/opt_hier.cc)
target_sources(yosys_objs PRIVATE passes/opt/share.cc)
target_sources(yosys_objs PRIVATE passes/opt/wreduce.cc)
target_sources(yosys_objs PRIVATE passes/opt/opt_demorgan.cc)
target_sources(yosys_objs PRIVATE passes/opt/rmports.cc)
target_sources(yosys_objs PRIVATE passes/opt/opt_lut.cc)
target_sources(yosys_objs PRIVATE passes/opt/opt_lut_ins.cc)
target_sources(yosys_objs PRIVATE passes/opt/opt_ffinv.cc)
target_sources(yosys_objs PRIVATE passes/opt/pmux2shiftx.cc)
target_sources(yosys_objs PRIVATE passes/opt/muxpack.cc)
target_sources(yosys_objs PRIVATE passes/opt/opt_balance_tree.cc)
target_sources(yosys_objs PRIVATE passes/opt/peepopt.cc)
yosys_pmgen(passes/opt/peepopt_pm.h peepopt
	passes/opt/peepopt_shiftmul_right.pmg
	passes/opt/peepopt_shiftmul_left.pmg
	passes/opt/peepopt_shiftadd.pmg
	passes/opt/peepopt_shiftpow2.pmg
	passes/opt/peepopt_muldiv.pmg
	passes/opt/peepopt_muldiv_c.pmg
	passes/opt/peepopt_formal_clockgateff.pmg)

include("${CMAKE_SOURCE_DIR}/passes/opt/opt_clean/sources.cmake")
