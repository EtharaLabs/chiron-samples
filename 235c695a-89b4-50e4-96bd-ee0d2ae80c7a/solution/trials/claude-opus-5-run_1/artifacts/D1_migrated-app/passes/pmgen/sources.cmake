target_sources(yosys_objs PRIVATE passes/pmgen/test_pmgen.cc)

yosys_pmgen(passes/pmgen/test_pmgen_pm.h test_pmgen passes/pmgen/test_pmgen.pmg)
