# The third party libraries Yosys carries in tree.

target_sources(yosys_objs PRIVATE libs/bigint/BigIntegerAlgorithms.cc)
target_sources(yosys_objs PRIVATE libs/bigint/BigInteger.cc)
target_sources(yosys_objs PRIVATE libs/bigint/BigIntegerUtils.cc)
target_sources(yosys_objs PRIVATE libs/bigint/BigUnsigned.cc)
target_sources(yosys_objs PRIVATE libs/bigint/BigUnsignedInABase.cc)

target_sources(yosys_objs PRIVATE libs/sha1/sha1.cpp)

target_sources(yosys_objs PRIVATE libs/json11/json11.cpp)

target_sources(yosys_objs PRIVATE libs/ezsat/ezsat.cc)
target_sources(yosys_objs PRIVATE libs/ezsat/ezminisat.cc)
target_sources(yosys_objs PRIVATE libs/ezsat/ezcmdline.cc)

target_sources(yosys_objs PRIVATE libs/minisat/Options.cc)
target_sources(yosys_objs PRIVATE libs/minisat/SimpSolver.cc)
target_sources(yosys_objs PRIVATE libs/minisat/Solver.cc)
target_sources(yosys_objs PRIVATE libs/minisat/System.cc)

if(YOSYS_ENABLE_ZLIB)
	target_sources(yosys_objs PRIVATE libs/fst/fstapi.cc)
	target_sources(yosys_objs PRIVATE libs/fst/fastlz.cc)
	target_sources(yosys_objs PRIVATE libs/fst/lz4.cc)
endif()

target_sources(yosys_objs PRIVATE libs/subcircuit/subcircuit.cc)
