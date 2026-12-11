add_custom_target(docs-prep
  COMMAND "${Python3_EXECUTABLE}" "${PROJECT_SOURCE_DIR}/cmake/docs.py" "$<TARGET_FILE:yosys>" "${PROJECT_SOURCE_DIR}"
  DEPENDS yosys VERBATIM)
find_program(LLVM_PROFDATA llvm-profdata)
find_program(LLVM_COV llvm-cov)
add_custom_target(coverage
  COMMAND "${CMAKE_COMMAND}" -E make_directory "${PROJECT_SOURCE_DIR}/coverage"
  COMMAND "${CMAKE_COMMAND}" -E env "LLVM_PROFILE_FILE=${PROJECT_SOURCE_DIR}/coverage/coverage_%p.profraw" $<TARGET_FILE:yosys> -qp "help; help -all"
  COMMAND "${Python3_EXECUTABLE}" "${PROJECT_SOURCE_DIR}/cmake/coverage.py" "${LLVM_PROFDATA}" "${LLVM_COV}" "$<TARGET_FILE:yosys>" "${PROJECT_SOURCE_DIR}"
  DEPENDS yosys VERBATIM)
add_custom_target(clean_coverage COMMAND "${CMAKE_COMMAND}" -E rm -rf "${PROJECT_SOURCE_DIR}/coverage" "${PROJECT_SOURCE_DIR}/yosys.profdata")
