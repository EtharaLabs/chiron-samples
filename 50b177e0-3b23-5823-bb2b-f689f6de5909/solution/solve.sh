#!/bin/sh
# GENERATED SECTION. DO NOT HAND-EDIT.
# Derived from solution/grounding.yaml by solution/recompute.py.
# FORGE-CANARY-BEGIN
# FORGE-CANARY-SLOT-1: fb20fd7b16469a6837a5ea1b80aaceaec7ed582be9cc4bca721caaf78612d32b
# FORGE-CANARY-SLOT-2: a4ec083b55467a8988b6fe1f185d696b8bd038833261fc7f496f5eae3ed1c32e
# FORGE-CANARY-SLOT-3: 748721a5ee54dae232dec4c0c63e41be09f2d704c4e2c26d75ea2e64ffa3a7b5
# FORGE-CANARY-SLOT-4: de2cb60af68dda2278d1c59e9fa091a457d60b1b8611f680fb2cc41ce704ebc2
# FORGE-CANARY-END
#
# Turn State A into State B inside the agent's workspace: drop the C implementation,
# then lay the migration payload over the tree. The payload carries the Rust crate, the
# rewritten CMake build and the package-configuration templates.
set -eu

repo="${1:-/workspace/repo}"
payload="$(CDPATH= cd -- "$(dirname -- "$0")/../solution/port" && pwd)"

test -f "$repo/src/yyjson.h" || { echo "solve: $repo is not the task repository" >&2; exit 1; }

rm -f -- "$repo/src/yyjson.c"

# Every payload path, in the order the grounding record lists it.
mkdir -p -- "$repo/.cargo"
cp -- "$payload/.cargo/config.toml" "$repo/.cargo/config.toml"
cp -- "$payload/CMakeLists.txt" "$repo/CMakeLists.txt"
cp -- "$payload/Cargo.lock" "$repo/Cargo.lock"
cp -- "$payload/Cargo.toml" "$repo/Cargo.toml"
mkdir -p -- "$repo/cmake"
cp -- "$payload/cmake/yyjson-config-release.cmake.in" "$repo/cmake/yyjson-config-release.cmake.in"
mkdir -p -- "$repo/cmake"
cp -- "$payload/cmake/yyjson-config.cmake.in" "$repo/cmake/yyjson-config.cmake.in"
mkdir -p -- "$repo/src"
cp -- "$payload/src/alloc.rs" "$repo/src/alloc.rs"
mkdir -p -- "$repo/src"
cp -- "$payload/src/ffi.rs" "$repo/src/ffi.rs"
mkdir -p -- "$repo/src"
cp -- "$payload/src/hdr.rs" "$repo/src/hdr.rs"
mkdir -p -- "$repo/src"
cp -- "$payload/src/incr.rs" "$repo/src/incr.rs"
mkdir -p -- "$repo/src"
cp -- "$payload/src/lib.rs" "$repo/src/lib.rs"
mkdir -p -- "$repo/src"
cp -- "$payload/src/patch.rs" "$repo/src/patch.rs"
mkdir -p -- "$repo/src"
cp -- "$payload/src/pointer.rs" "$repo/src/pointer.rs"
mkdir -p -- "$repo/src"
cp -- "$payload/src/read_num.rs" "$repo/src/read_num.rs"
mkdir -p -- "$repo/src"
cp -- "$payload/src/reader.rs" "$repo/src/reader.rs"
mkdir -p -- "$repo/src"
cp -- "$payload/src/tables.rs" "$repo/src/tables.rs"
mkdir -p -- "$repo/src"
cp -- "$payload/src/types.rs" "$repo/src/types.rs"
mkdir -p -- "$repo/src"
cp -- "$payload/src/utf8_seq.rs" "$repo/src/utf8_seq.rs"
mkdir -p -- "$repo/src"
cp -- "$payload/src/utils.rs" "$repo/src/utils.rs"
mkdir -p -- "$repo/src"
cp -- "$payload/src/value.rs" "$repo/src/value.rs"
mkdir -p -- "$repo/src"
cp -- "$payload/src/write_num.rs" "$repo/src/write_num.rs"
mkdir -p -- "$repo/src"
cp -- "$payload/src/writer.rs" "$repo/src/writer.rs"

printf "solve: migrated %s\n" "$repo"
