target_sources(yosys_objs PRIVATE techlibs/sf2/synth_sf2.cc)
yosys_share_file(share/sf2 techlibs/sf2/arith_map.v)
yosys_share_file(share/sf2 techlibs/sf2/cells_map.v)
yosys_share_file(share/sf2 techlibs/sf2/cells_sim.v)
