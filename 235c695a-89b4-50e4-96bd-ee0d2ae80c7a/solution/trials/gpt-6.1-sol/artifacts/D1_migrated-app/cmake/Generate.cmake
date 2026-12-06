get_filename_component(flex_bin "${FLEX_EXECUTABLE}" DIRECTORY)
get_filename_component(flex_prefix "${flex_bin}" DIRECTORY)
find_file(FLEXLEXER_HEADER FlexLexer.h HINTS "${flex_prefix}/include" REQUIRED NO_CMAKE_FIND_ROOT_PATH)
add_custom_command(OUTPUT "${PROJECT_BINARY_DIR}/FlexLexer.h"
  COMMAND "${CMAKE_COMMAND}" -E copy "${FLEXLEXER_HEADER}" "${PROJECT_BINARY_DIR}/FlexLexer.h"
  DEPENDS "${FLEXLEXER_HEADER}" VERBATIM)
list(APPEND generated "${PROJECT_BINARY_DIR}/FlexLexer.h")
function(yosys_pattern output)
  set(inputs)
  foreach(input IN LISTS ARGN)
    list(APPEND inputs "${PROJECT_SOURCE_DIR}/${input}")
  endforeach()
  get_filename_component(dir "${output}" DIRECTORY)
  get_filename_component(name "${output}" NAME)
  string(REPLACE "_pm.h" "" name "${name}")
  file(MAKE_DIRECTORY "${PROJECT_BINARY_DIR}/${dir}")
  add_custom_command(OUTPUT "${PROJECT_BINARY_DIR}/${output}"
    COMMAND "${Python3_EXECUTABLE}" "${PROJECT_SOURCE_DIR}/passes/pmgen/pmgen.py" -o "${PROJECT_BINARY_DIR}/${output}" -p "${name}" ${inputs}
    DEPENDS ${inputs} "${PROJECT_SOURCE_DIR}/passes/pmgen/pmgen.py" VERBATIM)
  set(generated ${generated} "${PROJECT_BINARY_DIR}/${output}" PARENT_SCOPE)
endfunction()
include("${PROJECT_SOURCE_DIR}/cmake/Patterns.cmake")
file(MAKE_DIRECTORY "${PROJECT_BINARY_DIR}/frontends/verilog" "${PROJECT_BINARY_DIR}/techlibs/common" "${PROJECT_BINARY_DIR}/kernel")
BISON_TARGET(verilog "${PROJECT_SOURCE_DIR}/frontends/verilog/verilog_parser.y" "${PROJECT_BINARY_DIR}/frontends/verilog/verilog_parser.tab.cc" COMPILE_FLAGS "-Wall -Werror -r all" DEFINES_FILE "${PROJECT_BINARY_DIR}/frontends/verilog/verilog_parser.tab.hh")
FLEX_TARGET(verilog "${PROJECT_SOURCE_DIR}/frontends/verilog/verilog_lexer.l" "${PROJECT_BINARY_DIR}/frontends/verilog/verilog_lexer.cc")
ADD_FLEX_BISON_DEPENDENCY(verilog verilog)
list(APPEND generated ${BISON_verilog_OUTPUTS} ${FLEX_verilog_OUTPUTS})
foreach(lib simlib simcells)
  add_custom_command(OUTPUT "${PROJECT_BINARY_DIR}/techlibs/common/${lib}_help.inc"
    COMMAND "${CMAKE_COMMAND}" "-DPYTHON=${Python3_EXECUTABLE}" "-DARGS=${PROJECT_SOURCE_DIR}/techlibs/common/cellhelp.py;${PROJECT_SOURCE_DIR}/techlibs/common/${lib}.v" "-DOUTPUT=${PROJECT_BINARY_DIR}/techlibs/common/${lib}_help.inc" -P "${PROJECT_SOURCE_DIR}/cmake/RunPython.cmake"
    DEPENDS "techlibs/common/cellhelp.py" "techlibs/common/${lib}.v" VERBATIM)
  list(APPEND generated "${PROJECT_BINARY_DIR}/techlibs/common/${lib}_help.inc")
endforeach()
file(MAKE_DIRECTORY "${PROJECT_BINARY_DIR}/techlibs/gatemate" "${PROJECT_BINARY_DIR}/techlibs/quicklogic/qlf_k6n10f")
add_custom_command(OUTPUT "${PROJECT_BINARY_DIR}/techlibs/gatemate/lut_tree_cells.genlib" "${PROJECT_BINARY_DIR}/techlibs/gatemate/lut_tree_map.v"
  COMMAND "${Python3_EXECUTABLE}" "${PROJECT_SOURCE_DIR}/techlibs/gatemate/make_lut_tree_lib.py"
  WORKING_DIRECTORY "${PROJECT_BINARY_DIR}" DEPENDS techlibs/gatemate/make_lut_tree_lib.py VERBATIM)
add_custom_command(OUTPUT "${PROJECT_BINARY_DIR}/techlibs/quicklogic/qlf_k6n10f/bram_types_sim.v"
  COMMAND "${Python3_EXECUTABLE}" "${PROJECT_SOURCE_DIR}/techlibs/quicklogic/qlf_k6n10f/generate_bram_types_sim.py" "${PROJECT_BINARY_DIR}/techlibs/quicklogic/qlf_k6n10f/bram_types_sim.v"
  DEPENDS techlibs/quicklogic/qlf_k6n10f/generate_bram_types_sim.py VERBATIM)
add_custom_target(generated DEPENDS ${generated})
function(yosys_data src dst)
  if(YOSYS_WITHOUT_ZLIB AND src MATCHES "^(libs/fst/|kernel/fstdata)")
    return()
  endif()
  if(EXISTS "${PROJECT_SOURCE_DIR}/${src}")
    set(input "${PROJECT_SOURCE_DIR}/${src}")
  else()
    set(input "${PROJECT_BINARY_DIR}/${src}")
  endif()
  get_filename_component(dir "${dst}" DIRECTORY)
  add_custom_command(OUTPUT "${PROJECT_BINARY_DIR}/${dst}"
    COMMAND "${CMAKE_COMMAND}" -E make_directory "${PROJECT_BINARY_DIR}/${dir}"
    COMMAND "${CMAKE_COMMAND}" -E copy "${input}" "${PROJECT_BINARY_DIR}/${dst}"
    DEPENDS "${input}" VERBATIM)
  set(data_outputs ${data_outputs} "${PROJECT_BINARY_DIR}/${dst}" PARENT_SCOPE)
endfunction()
