target_sources(yosys_objs PRIVATE techlibs/achronix/synth_achronix.cc)
yosys_share_file(share/achronix/speedster22i techlibs/achronix/speedster22i/cells_sim.v)
yosys_share_file(share/achronix/speedster22i techlibs/achronix/speedster22i/cells_map.v)
