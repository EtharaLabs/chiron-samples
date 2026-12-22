target_sources(yosys_objs PRIVATE passes/cmds/sdc/sdc.cc)
yosys_share_file(share/sdc passes/cmds/sdc/graph-stubs.sdc)
