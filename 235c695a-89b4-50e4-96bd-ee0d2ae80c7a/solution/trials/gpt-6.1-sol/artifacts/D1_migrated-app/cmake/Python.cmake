find_package(Python3 REQUIRED COMPONENTS Interpreter Development)
execute_process(COMMAND "${Python3_EXECUTABLE}" -m pybind11 --cmakedir OUTPUT_VARIABLE pybind11_DIR OUTPUT_STRIP_TRAILING_WHITESPACE COMMAND_ERROR_IS_FATAL ANY)
find_package(pybind11 CONFIG REQUIRED)
list(APPEND yosys_defs YOSYS_ENABLE_PYTHON)
list(APPEND yosys_includes ${Python3_INCLUDE_DIRS} ${pybind11_INCLUDE_DIRS})
file(GLOB_RECURSE python_headers CONFIGURE_DEPENDS "${PROJECT_SOURCE_DIR}/kernel/*.h" "${PROJECT_SOURCE_DIR}/libs/*.h" "${PROJECT_SOURCE_DIR}/passes/*.h")
file(MAKE_DIRECTORY "${PROJECT_BINARY_DIR}/pyosys")
add_custom_command(OUTPUT "${PROJECT_BINARY_DIR}/pyosys/wrappers.cc"
  BYPRODUCTS "${PROJECT_BINARY_DIR}/pyosys/wrappers.inc.cc"
  COMMAND "${Python3_EXECUTABLE}" "${PROJECT_SOURCE_DIR}/pyosys/generator.py" "${PROJECT_BINARY_DIR}/pyosys/wrappers.cc"
  DEPENDS pyosys/generator.py pyosys/wrappers_tpl.cc pyosys/hashlib.h ${python_headers}
  VERBATIM)
list(APPEND YOSYS_SOURCES "${PROJECT_BINARY_DIR}/pyosys/wrappers.cc")
list(APPEND yosys_includes "${PROJECT_SOURCE_DIR}/pyosys")
