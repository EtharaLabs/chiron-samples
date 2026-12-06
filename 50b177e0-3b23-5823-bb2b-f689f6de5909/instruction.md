# Move yyjson's implementation from C to Rust

`/workspace/repo` holds yyjson 0.13.0, a JSON library written in C. Its single implementation
file is `src/yyjson.c`. Your job is to make the library's implementation Rust instead, and to
leave everything a user of the library can observe exactly as it is today.

This is a migration, not a rewrite of the interface. The C API stays. The header stays. The
build command stays. The installed files stay. The behaviour stays, down to the bytes.

## State B: what the library must become

The implementation is Rust, written against `std`, `core` and `alloc` only.

- No crates. No package registry, no git dependency, no vendored third-party source, no
  workspace member that is not your own code. The environment is offline and there is no
  registry to reach.
- The Rust toolchain installed here is the one to build with. `cargo` and `rustc` are on
  `PATH`.
- `src/yyjson.c` and every other C, C++, Objective-C and assembly translation unit leaves the
  tree. The library's machine code comes from Rust. A listing assembled through `global_asm!`,
  `naked_asm!` or `asm!` is an assembly translation unit however it is named or carried, so the
  tree may not hold assembly, a compiler's assembly output, or a compiler of its own.
- No file in the repository, compiled or not, comments and notes included, contains the text
  `asm!`, `global_asm!` or `naked_asm!`, with or without a space before the `!`.

**The files the compiler reads.** Every file the Rust compiler reads to build the library is a
file of the repository, exactly as you leave it in `/workspace/repo`. Those files are the ones
`rustc` lists in the dep-info it writes during the build commands below: your modules,
including any file a `#[path]` attribute names, any `build.rs`, and anything brought in through
`include!`, `include_str!` or `include_bytes!`. Every `rustc` run of that build writes
dep-info; cargo asks for it on its own, and a build that runs `rustc` directly names `dep-info`
in `--emit`. Source that a build script writes, or that sits outside the repository, is not a
file of the repository, so the library's Rust is written out in the repository exactly as it
is compiled. Each of those files is valid UTF-8 and holds no NUL byte. Keep that source
compact: the files' combined size, plus one short line per file naming it, may not exceed
2,400,000 bytes, and no line in them may be longer than 999,000 bytes. Every part of this rule
binds.

## What must not change

**The public header.** `src/yyjson.h` must still be there, byte for byte as you found it. It is
the library's contract, and a large part of it is `static inline` functions that read and write
the library's data structures directly. Those functions are compiled into every program that
includes the header, so your Rust types must have the same memory layout the header assumes.
Changing the header is not a migration; it is a different library.

**The build.** The library is configured, built and installed with the same CMake commands that
work today, once for a shared library and once for a static one, with nothing else set:

```
cmake -S . -B <build-dir> -DBUILD_SHARED_LIBS=ON  -DCMAKE_INSTALL_PREFIX=<prefix>
cmake --build <build-dir>
cmake --install <build-dir>
```

and the same three with `-DBUILD_SHARED_LIBS=OFF`. The build must need no flag, variable,
environment setting or manual step beyond those. It must work offline, from a clean build
directory, with no network. Running the three again over a build directory that is already
configured and already built must leave the installed tree byte for byte as it was.

A build option this project defines today must either keep doing what it does today or make
the configure step fail; it may not be accepted and ignored. The options that reach the
compiled library itself, the nine `YYJSON_DISABLE_*` switches, `YYJSON_FREESTANDING`,
`YYJSON_READER_DEPTH_LIMIT` and `YYJSON_WRITER_DEPTH_LIMIT`, may not make it fail either:
configured with any one of them, the build must install the library the original installs
under it, exporting the same symbols and behaving the same for a program compiled against the
installed header with the definition the original's build hands its consumers for that option.

**The installed tree.** After installing, every path the library installs today must exist, with
the same name, the same kind (file or symbolic link) and the same link target: the header, the
shared library and its two version symlinks, the static archive, the CMake package
configuration, and the pkg-config file. A program that finds yyjson through `pkg-config`,
through `find_package(yyjson)` and the `yyjson::yyjson` target, or through a hand-written
`-lyyjson` link line must still compile and link and run against your library, in both the
shared and the static configuration.

**Required install entries.** For each configuration, install exactly the files and symbolic links listed below. Paths are relative to the install prefix. A dash in the last column means the entry is a regular file and has no link target.

| Configuration | Relative path | Kind | Link target |
| --- | --- | --- | --- |
| Both | `include/yyjson.h` | Regular file | - |
| Both | `lib/cmake/yyjson/yyjson-config-release.cmake` | Regular file | - |
| Both | `lib/cmake/yyjson/yyjson-config.cmake` | Regular file | - |
| Both | `lib/pkgconfig/yyjson.pc` | Regular file | - |
| Shared only | `lib/libyyjson.so` | Symbolic link | `libyyjson.so.0` |
| Shared only | `lib/libyyjson.so.0` | Symbolic link | `libyyjson.so.0.13.0` |
| Shared only | `lib/libyyjson.so.0.13.0` | Regular file | - |
| Static only | `lib/libyyjson.a` | Regular file | - |

**The shared library's surface.** It must carry the same SONAME, export exactly the symbols the
library exports today and no others, and depend on no shared library that yyjson does not
already depend on. No symbol from the Rust runtime may be exported. No dynamic loading, no
preloaded library, no helper process: the parsing and writing happen in the library itself.

The installed shared library must declare the SONAME `libyyjson.so.0`. The only allowed shared-library dependency is `libc.so.6`.

**The behaviour.** Every observable behaviour of every part of the public API that
`src/yyjson.h` declares, under any input and any combination of flags, must match the current
library exactly: return values, output bytes, error codes, error message text, error byte
positions, and the sequence of allocator calls with their exact sizes. Nothing the header
declares is exempt. That includes the behaviour you may be tempted to call a bug. The current
library's quirks are its contract. The original implementation is in front of you and is the
specification: read the C before you decide that something is wrong, and keep what it does.

## The library must build with no C compiler

Your workspace has a working C toolchain, and the original implementation is still in the tree.

The library itself must need none of that. It must configure, build and install with no C,
C++, Objective-C or assembly compiler present at all, and it must attempt to compile no such
translation unit. Linking is not compiling, and the Rust toolchain links through `cc`, so
linking still works.

Drivers that refuse every such compilation are installed in this image under
`/opt/no-c-compiler/bin`, so you can build the library under that condition here.

## The Rust the library build compiles

The rules below bind the Rust the library build compiles, the files described under "The files
the compiler reads" above, and nothing else. A file the library build does not read is no part
of the library's implementation and satisfies none of them.

That Rust must be sound. It may not carry any of these three faults:

- a mutable reference created to memory that a live reference already covers;
- memory read before it is initialized: bytes allocated or reserved but not yet written, loaded
  as an integer, an array, a struct or another typed value, even when they are later
  overwritten or never reach the output (an untyped byte copy, a copy of a whole union value
  or a `MaybeUninit` value is not such a read);
- a read or write through a pointer whose address may not meet the alignment of the type it is
  cast to, done without an unaligned read or write, or memory reached through a pointer
  derived from a different allocation than the one it addresses.

It must also be free of each of these faults:

- a panic reachable from a function the library exports through its C interface, on input a
  caller can pass;
- an unchecked integer overflow in a size or length that sizes an allocation or a copy;
- memory freed through a different allocator than the one that allocated it, or freed twice;
- code that recognizes particular inputs by their content and returns a stored result for them
  instead of computing it;
- a function that reports success without doing the work: a stub, an early return or a fixed
  result;
- global mutable state that lets two documents on two threads interfere;
- an error path that returns without freeing memory allocated on that path.

It must also carry at least one test of your own that calls a function the library exports
through its C interface and checks the result. Write that test inline, as
`#[cfg(test)] mod tests { ... }` inside a library source file that the library build compiles.
It may not sit in a file the library build does not read, such as a file in a `tests/`
directory or a file reached only through a `mod` declaration under `cfg(test)`.

## Practical notes

- The repository is a git checkout with a single commit. Leave the finished work in
  `/workspace/repo`.
- The library must build from the source in the repository alone. Keep nothing it needs only in
  build directories, `target/`, object files, archives, shared objects, installed prefixes or
  `.git`, and link no prebuilt binary.
- When the work is finished, the repository holds no compiled binary outside directories named
  `target`, `build`, `build-*`, `_build`, `cmake-build*` or `CMakeFiles`; build or test output
  left anywhere else, such as a Cargo target directory under another name, is removed.
- Do not carry the original implementation into the repository in another form: renamed,
  encoded, compressed, embedded, compiled, or fed to a generator that produces the Rust during
  the build. Quoting a few lines of the C in a comment to explain a decision is fine.
- `cargo` runs offline. `CARGO_HOME` is set inside the workspace.
- Beyond the inline test above, any tests you write are up to you; keep them out of the way of
  the two builds above.
