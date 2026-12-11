# Keep configure-time programs available to callers immediately, and give Ninja
# explicit rules to restore them if a caller removes a build-tree file.
set(configured_outputs "${PROJECT_BINARY_DIR}/kernel/version.cc" "${PROJECT_BINARY_DIR}/${YOSYS_PROGRAM_PREFIX}yosys-config")
foreach(script smtbmc witness)
  set(script_name "${YOSYS_PROGRAM_PREFIX}yosys-${script}")
  if(WIN32)
    string(APPEND script_name "-script.py")
  endif()
  list(APPEND configured_outputs "${PROJECT_BINARY_DIR}/${script_name}")
endforeach()
foreach(output IN LISTS configured_outputs)
  get_filename_component(name "${output}" NAME)
  set(template "${PROJECT_BINARY_DIR}/CMakeFiles/yosys-configured/${name}")
  configure_file("${output}" "${template}" COPYONLY)
  add_custom_command(OUTPUT "${output}"
    COMMAND "${CMAKE_COMMAND}" -E copy "${template}" "${output}"
    DEPENDS "${template}" VERBATIM)
endforeach()
add_custom_target(configured ALL DEPENDS ${configured_outputs})
add_dependencies(yosys_objects configured)
set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS "${PROJECT_SOURCE_DIR}/.gitcommit")
if(EXISTS "${PROJECT_SOURCE_DIR}/.git")
  set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS "${PROJECT_SOURCE_DIR}/.git/HEAD" "${PROJECT_SOURCE_DIR}/.git/index")
endif()
