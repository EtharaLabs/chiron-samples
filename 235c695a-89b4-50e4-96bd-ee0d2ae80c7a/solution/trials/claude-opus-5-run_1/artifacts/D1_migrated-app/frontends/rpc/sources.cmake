if(NOT YOSYS_DISABLE_SPAWN)
	target_sources(yosys_objs PRIVATE frontends/rpc/rpc_frontend.cc)
endif()
