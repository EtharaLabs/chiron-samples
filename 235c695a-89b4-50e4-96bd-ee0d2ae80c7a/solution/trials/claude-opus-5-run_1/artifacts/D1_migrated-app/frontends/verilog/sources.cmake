set(_verilog_src "${CMAKE_SOURCE_DIR}/frontends/verilog")
set(_verilog_gen "${CMAKE_BINARY_DIR}/frontends/verilog")

add_custom_command(
	OUTPUT "${_verilog_gen}/verilog_parser.tab.cc"
		"${_verilog_gen}/verilog_parser.tab.hh"
		"${_verilog_gen}/verilog_parser.output"
	COMMAND "${CMAKE_COMMAND}" -E make_directory "${_verilog_gen}"
	COMMAND "${BISON_EXECUTABLE}" -Wall -Werror
		-o "${_verilog_gen}/verilog_parser.tab.cc" -d -r all
		-b "${_verilog_gen}/verilog_parser"
		"${_verilog_src}/verilog_parser.y"
	DEPENDS "${_verilog_src}/verilog_parser.y"
	COMMENT "Building frontends/verilog/verilog_parser.tab.cc"
	VERBATIM)

add_custom_command(
	OUTPUT "${_verilog_gen}/verilog_lexer.cc"
	COMMAND "${CMAKE_COMMAND}" -E make_directory "${_verilog_gen}"
	COMMAND "${FLEX_EXECUTABLE}" -o "${_verilog_gen}/verilog_lexer.cc"
		"${_verilog_src}/verilog_lexer.l"
	DEPENDS "${_verilog_src}/verilog_lexer.l"
		"${_verilog_gen}/verilog_parser.tab.cc"
	COMMENT "Building frontends/verilog/verilog_lexer.cc"
	VERBATIM)

# preproc.cc, verilog_frontend.cc and the lexer all include the generated
# parser header.
yosys_declare_generated_header(frontends/verilog/verilog_parser.tab.hh)

set_source_files_properties("${_verilog_gen}/verilog_parser.tab.cc"
	PROPERTIES COMPILE_OPTIONS "-DYYMAXDEPTH=10000000")

target_sources(yosys_objs PRIVATE "${_verilog_gen}/verilog_parser.tab.cc")
target_sources(yosys_objs PRIVATE "${_verilog_gen}/verilog_lexer.cc")
target_sources(yosys_objs PRIVATE frontends/verilog/preproc.cc)
target_sources(yosys_objs PRIVATE frontends/verilog/verilog_frontend.cc)
target_sources(yosys_objs PRIVATE frontends/verilog/verilog_error.cc)
target_sources(yosys_objs PRIVATE frontends/verilog/const2ast.cc)
