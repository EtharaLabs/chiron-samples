target_sources(yosys_objs PRIVATE techlibs/microchip/synth_microchip.cc)
target_sources(yosys_objs PRIVATE techlibs/microchip/microchip_dffopt.cc)
yosys_share_file(share/microchip techlibs/microchip/arith_map.v)
yosys_share_file(share/microchip techlibs/microchip/cells_map.v)
yosys_share_file(share/microchip techlibs/microchip/cells_sim.v)
yosys_share_file(share/microchip techlibs/microchip/polarfire_dsp_map.v)
yosys_share_file(share/microchip techlibs/microchip/brams_defs.vh)
yosys_share_file(share/microchip techlibs/microchip/LSRAM_map.v)
yosys_share_file(share/microchip techlibs/microchip/LSRAM.txt)
yosys_share_file(share/microchip techlibs/microchip/uSRAM_map.v)
yosys_share_file(share/microchip techlibs/microchip/uSRAM.txt)
target_sources(yosys_objs PRIVATE techlibs/microchip/microchip_dsp.cc)
yosys_pmgen(techlibs/microchip/microchip_dsp_pm.h microchip_dsp
	techlibs/microchip/microchip_dsp.pmg)
yosys_pmgen(techlibs/microchip/microchip_dsp_CREG_pm.h microchip_dsp_CREG
	techlibs/microchip/microchip_dsp_CREG.pmg)
yosys_pmgen(techlibs/microchip/microchip_dsp_cascade_pm.h microchip_dsp_cascade
	techlibs/microchip/microchip_dsp_cascade.pmg)
