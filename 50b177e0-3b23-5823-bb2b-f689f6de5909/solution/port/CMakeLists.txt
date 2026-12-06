# FORGE-CANARY-BEGIN
# FORGE-CANARY-SLOT-1: fb20fd7b16469a6837a5ea1b80aaceaec7ed582be9cc4bca721caaf78612d32b
# FORGE-CANARY-SLOT-2: a4ec083b55467a8988b6fe1f185d696b8bd038833261fc7f496f5eae3ed1c32e
# FORGE-CANARY-SLOT-3: 748721a5ee54dae232dec4c0c63e41be09f2d704c4e2c26d75ea2e64ffa3a7b5
# FORGE-CANARY-SLOT-4: de2cb60af68dda2278d1c59e9fa091a457d60b1b8611f680fb2cc41ce704ebc2
# FORGE-CANARY-END
# Copyright (C) 2019 Yaoyuan <ibireme@gmail.com>.
# Released under the MIT License:
# https://github.com/ibireme/yyjson/blob/master/LICENSE

cmake_minimum_required(VERSION 3.5...3.31)
project(yyjson VERSION 0.13.0 LANGUAGES NONE)
set(YYJSON_SOVERSION 0)



# ------------------------------------------------------------------------------
# Implementation language
#
# The library is implemented in Rust and built by cargo, so no C, C++ or
# assembly compiler is enabled and `project()` declares no languages. The
# installed artifacts, their names, the exported symbols, the SONAME, the
# public header and every observable behaviour are unchanged.

find_program(YYJSON_CARGO_EXECUTABLE NAMES cargo)
if(NOT YYJSON_CARGO_EXECUTABLE)
    message(FATAL_ERROR "cargo was not found; it builds the library")
endif()



# ------------------------------------------------------------------------------
# Build Options
option(YYJSON_INSTALL "Generate installation target" ON)



# ------------------------------------------------------------------------------
# Compilation options, see yyjson.h for more explanation
option(YYJSON_DISABLE_READER "Disable JSON reader" OFF)
option(YYJSON_DISABLE_WRITER "Disable JSON writer" OFF)
option(YYJSON_DISABLE_INCR_READER "Disable incremental reader" OFF)
option(YYJSON_DISABLE_FILE "Disable file/fp read and write APIs" OFF)
option(YYJSON_DISABLE_UTILS "Disable JSON Pointer, JSON Patch, JSON Merge Patch" OFF)
option(YYJSON_DISABLE_FAST_FP_CONV "Disable custom floating-point number conversion" OFF)
option(YYJSON_DISABLE_NON_STANDARD "Disable non-standard JSON support" OFF)
option(YYJSON_DISABLE_UTF8_VALIDATION "Disable UTF-8 validation" OFF)
option(YYJSON_DISABLE_UNALIGNED_MEMORY_ACCESS "Disable unaligned memory access explicit" OFF)
option(YYJSON_FREESTANDING "Build without libc (freestanding)" OFF)
option(YYJSON_READER_DEPTH_LIMIT "Set a depth limit for reading nested objects/arrays, 0 for unlimited" 0)
option(YYJSON_WRITER_DEPTH_LIMIT "Set a depth limit for writing nested objects/arrays, 0 for unlimited" 0)

# Each switch selects the cargo feature of the same name (lower case, without the
# `yyjson_` prefix), and each depth limit reaches the crate through the environment
# cargo builds it in. Consumers receive the same definitions the C build gave them.
set(YYJSON_CARGO_FEATURES "")
set(YYJSON_PUBLIC_DEFINITIONS "")
foreach(opt
        YYJSON_DISABLE_READER
        YYJSON_DISABLE_WRITER
        YYJSON_DISABLE_INCR_READER
        YYJSON_DISABLE_FILE
        YYJSON_DISABLE_UTILS
        YYJSON_DISABLE_FAST_FP_CONV
        YYJSON_DISABLE_NON_STANDARD
        YYJSON_DISABLE_UTF8_VALIDATION
        YYJSON_DISABLE_UNALIGNED_MEMORY_ACCESS
        YYJSON_FREESTANDING)
    if(${opt})
        string(TOLOWER "${opt}" feature)
        string(REGEX REPLACE "^yyjson_" "" feature "${feature}")
        list(APPEND YYJSON_CARGO_FEATURES "${feature}")
        list(APPEND YYJSON_PUBLIC_DEFINITIONS "${opt}")
    endif()
endforeach()
foreach(lim YYJSON_READER_DEPTH_LIMIT YYJSON_WRITER_DEPTH_LIMIT)
    if(${lim} GREATER 0)
        set(${lim}_VALUE "${${lim}}")
        list(APPEND YYJSON_PUBLIC_DEFINITIONS "${lim}=${${lim}}")
    else()
        set(${lim}_VALUE 0)
    endif()
endforeach()
set(YYJSON_CARGO_FEATURE_ARGS "")
if(YYJSON_CARGO_FEATURES)
    string(REPLACE ";" "," YYJSON_CARGO_FEATURE_LIST "${YYJSON_CARGO_FEATURES}")
    set(YYJSON_CARGO_FEATURE_ARGS --features "${YYJSON_CARGO_FEATURE_LIST}")
endif()



# ------------------------------------------------------------------------------
# Build
#
# cargo builds both crate types from one invocation, so the build runs once and
# the configuration below selects the artifact this build installs.

set(YYJSON_CARGO_DIR "${CMAKE_CURRENT_BINARY_DIR}/cargo")
if(BUILD_SHARED_LIBS)
    set(YYJSON_CARGO_ARTIFACT "${YYJSON_CARGO_DIR}/release/libyyjson.so")
    set(YYJSON_LIBRARY_FILE "libyyjson.so.${PROJECT_VERSION}")
else()
    set(YYJSON_CARGO_ARTIFACT "${YYJSON_CARGO_DIR}/release/libyyjson.a")
    set(YYJSON_LIBRARY_FILE "libyyjson.a")
endif()

file(GLOB YYJSON_RUST_SOURCES "${CMAKE_CURRENT_SOURCE_DIR}/src/*.rs")

add_custom_command(
    OUTPUT "${YYJSON_CARGO_ARTIFACT}"
    COMMAND "${CMAKE_COMMAND}" -E env
            "CARGO_TARGET_DIR=${YYJSON_CARGO_DIR}"
            "CARGO_HOME=${YYJSON_CARGO_DIR}/home"
            "CARGO_NET_OFFLINE=true"
            "YYJSON_READER_DEPTH_LIMIT=${YYJSON_READER_DEPTH_LIMIT_VALUE}"
            "YYJSON_WRITER_DEPTH_LIMIT=${YYJSON_WRITER_DEPTH_LIMIT_VALUE}"
            "${YYJSON_CARGO_EXECUTABLE}" build --release --offline --locked
            ${YYJSON_CARGO_FEATURE_ARGS}
            --manifest-path "${CMAKE_CURRENT_SOURCE_DIR}/Cargo.toml"
    DEPENDS ${YYJSON_RUST_SOURCES}
            "${CMAKE_CURRENT_SOURCE_DIR}/Cargo.toml"
            "${CMAKE_CURRENT_SOURCE_DIR}/Cargo.lock"
            "${CMAKE_CURRENT_SOURCE_DIR}/.cargo/config.toml"
    WORKING_DIRECTORY "${CMAKE_CURRENT_SOURCE_DIR}"
    COMMENT "Building yyjson with cargo"
    VERBATIM)

add_custom_target(yyjson ALL DEPENDS "${YYJSON_CARGO_ARTIFACT}")



# ------------------------------------------------------------------------------
# Install

if(YYJSON_INSTALL)
    include(GNUInstallDirs)

    if(BUILD_SHARED_LIBS)
        install(PROGRAMS "${YYJSON_CARGO_ARTIFACT}"
                DESTINATION "${CMAKE_INSTALL_LIBDIR}"
                RENAME "${YYJSON_LIBRARY_FILE}")
        set(YYJSON_SONAME_FILE "libyyjson.so.${YYJSON_SOVERSION}")
        install(CODE "
            set(libdir \"\$ENV{DESTDIR}\${CMAKE_INSTALL_PREFIX}/${CMAKE_INSTALL_LIBDIR}\")
            file(CREATE_LINK \"${YYJSON_LIBRARY_FILE}\"
                 \"\${libdir}/${YYJSON_SONAME_FILE}\" SYMBOLIC)
            file(CREATE_LINK \"${YYJSON_SONAME_FILE}\"
                 \"\${libdir}/libyyjson.so\" SYMBOLIC)
        ")
        set(YYJSON_IMPORTED_KIND SHARED)
        set(YYJSON_IMPORTED_EXTRA_PROPERTY
            "  IMPORTED_SONAME_RELEASE \"${YYJSON_SONAME_FILE}\"")
    else()
        install(FILES "${YYJSON_CARGO_ARTIFACT}"
                DESTINATION "${CMAKE_INSTALL_LIBDIR}"
                RENAME "${YYJSON_LIBRARY_FILE}")
        set(YYJSON_IMPORTED_KIND STATIC)
        set(YYJSON_IMPORTED_EXTRA_PROPERTY
            "  IMPORTED_LINK_INTERFACE_LANGUAGES_RELEASE \"C\"")
    endif()

    set(YYJSON_INSTALL_LIBDIR "${CMAKE_INSTALL_LIBDIR}")
    set(YYJSON_INSTALL_INCLUDEDIR "${CMAKE_INSTALL_INCLUDEDIR}")

    install(FILES src/yyjson.h DESTINATION "${CMAKE_INSTALL_INCLUDEDIR}")

    # The package configuration files the export set used to generate. They are
    # written here because no CMake language is enabled and therefore no
    # library target exists to export.
    configure_file(cmake/yyjson-config.cmake.in
                   "${CMAKE_BINARY_DIR}/yyjson-config.cmake" @ONLY)
    configure_file(cmake/yyjson-config-release.cmake.in
                   "${CMAKE_BINARY_DIR}/yyjson-config-release.cmake" @ONLY)
    install(FILES "${CMAKE_BINARY_DIR}/yyjson-config.cmake"
                  "${CMAKE_BINARY_DIR}/yyjson-config-release.cmake"
            DESTINATION "${CMAKE_INSTALL_LIBDIR}/cmake/yyjson")

    configure_file(yyjson.pc.in "${CMAKE_BINARY_DIR}/yyjson.pc" @ONLY)
    install(FILES "${CMAKE_BINARY_DIR}/yyjson.pc"
            DESTINATION "${CMAKE_INSTALL_LIBDIR}/pkgconfig")
endif()
