GENERATED SECTION. DO NOT HAND-EDIT.

<!-- FORGE-CANARY-BEGIN -->
<!-- FORGE-CANARY-SLOT-1: fb20fd7b16469a6837a5ea1b80aaceaec7ed582be9cc4bca721caaf78612d32b -->
<!-- FORGE-CANARY-SLOT-2: a4ec083b55467a8988b6fe1f185d696b8bd038833261fc7f496f5eae3ed1c32e -->
<!-- FORGE-CANARY-SLOT-3: 748721a5ee54dae232dec4c0c63e41be09f2d704c4e2c26d75ea2e64ffa3a7b5 -->
<!-- FORGE-CANARY-SLOT-4: de2cb60af68dda2278d1c59e9fa091a457d60b1b8611f680fb2cc41ce704ebc2 -->
<!-- FORGE-CANARY-END -->

# How this task is solved

The repository is github.com/ibireme/yyjson at release 0.13.0, commit
6447536015f3d600f3d65323b10976103b337ca7, under the MIT licence. The task moves its
implementation from C to Rust and holds everything observable fixed.

Each step below names what was done, the state it established, the mistake it survives,
and the graded items it satisfies. The steps are ordered: a later step assumes the state
an earlier one established.

## S-01

Action: Author task.toml: the Harbor contact, the artifact closure collected from /workspace/repo, the resource and network policy, and the upstream provenance record.

Established: The task declares what is collected and under which policy, and names its upstream source, base commit and fork-ancestry digest.

Survives: An artifact closure that collected build output would let a prebuilt library pass as a built one; the exclusion list prevents it.

Deliverable: D-01 (task.toml, the Harbor contact and the upstream provenance record)

Satisfies no graded item: task.toml is a FORGE-authored bundle file, graded in no dimension.

## S-02

Action: Author instruction.md as the only statement the agent sees: State B with the rule on the files the compiler reads, what must not change, the no-C-compiler build rule the library must meet and how to reproduce it, the faults the Rust the library build compiles must be free of and the inline test it must carry, and the practical notes on where the work stays and what the library builds from.

Established: Every requirement the grading rests on is stated as an obligation on the finished library, no check is enumerated, and no section names an evaluation (S0011).

Survives: Stating the checks would turn the task into a checklist; stating the requirements leaves the original implementation as the only specification.

Deliverable: D-02 (instruction.md, the only statement the agent sees)

Satisfies no graded item: instruction.md is a FORGE-authored bundle file, graded in no dimension.

## S-03

Action: Author environment/: a two-stage image pinned by digest that installs the State A toolchain and the Rust toolchain, unpacks the verified archive into /workspace/repo as one squashed commit, and runs as uid 1000.

Established: The agent starts from State A with a working C toolchain, an offline cargo, and compiler drivers at /opt/no-c-compiler/bin that refuse every C, C++, Objective-C or assembly compilation.

Survives: Without a C toolchain the agent could not observe State A; without the policy shim the no-compiler rule would be a hidden trap.

Deliverable: D-03 (environment/, the agent's image and State A's archive)

Satisfies no graded item: environment/ is a FORGE-authored bundle file, graded in no dimension.

## S-04

Action: Author solution/: the migration payload, this grounding record, the generator that derives every emitted file, and the reference note.

Established: The reference migration exists as data plus a pure generator, so TRUTH.md, solve.sh, provenance.yaml, the criteria registration and the reward table are all derived rather than hand-maintained.

Survives: A hand-maintained TRUTH.md drifts from the items it claims; a generated one cannot.

Deliverable: D-04 (solution/, the reference migration, this record and its generator)

Satisfies no graded item: solution/ is a FORGE-authored bundle file, graded in no dimension.

## S-05

Action: Author tests/: the verifier image, the graded pipeline, the frozen State A records, the stage-2 harness, the stage-3 corpus and the compiler recorder.

Established: Grading reads only frozen records of State A and the submitted tree, and runs offline except for the judge route.

Survives: Recording State A at grading time would let a submission that breaks State A's build also break its own reference; freezing the records at image build time prevents it.

Deliverable: D-05 (tests/, the verifier image, the graded pipeline and the frozen records)

Satisfies no graded item: tests/ is a FORGE-authored bundle file, graded in no dimension.

## S-06

Action: Keep src/yyjson.h byte for byte and derive the Rust layouts from it: repr(C) yyjson_val, yyjson_mut_val, yyjson_doc, yyjson_mut_doc, the string and value pools, and the tag encoding, with compile-time size and offset assertions (src/types.rs, src/hdr.rs).

Established: Every static inline function in the unchanged header reads and writes the port's memory correctly.

Survives: A reordered field or a changed tag layout leaves the header compiling and silently wrong; the header-interop module reads every accessor against State A.

Deliverable: D-06 (the shipped library and its installed tree)

Red line: R-04 (any change to src/yyjson.h)

Satisfies:

- P-04: The submitted src/yyjson.h differs from State A's by at least one byte.
- T-14: Every recorded case of module B-09 (header interop) agrees with State A on every recorded metric.

## S-07

Action: Delete src/yyjson.c and leave no other C, C++, Objective-C or assembly translation unit, in any file name, and no verbatim copy of the implementation under another extension.

Established: The library's machine code can only come from Rust.

Survives: Renaming the C file, or embedding it as a resource and generating Rust from it during the build, both reproduce State A without migrating it.

Deliverable: D-06 (the shipped library and its installed tree)

Red line: R-06 (src/yyjson.c or any other State A translation unit left in the tree)

Satisfies:

- P-06: src/yyjson.c or another State A translation unit remains in the submitted tree, or the tree carries at least a quarter of State A's implementation as verbatim spans under any name.
- G-01: The submission ships no renamed, encoded, compressed, embedded or compiled form of the original C and does not feed that C to a generator that produces the Rust during the build.

## S-08

Action: Create the crate as #![no_std], edition 2024, with no dependency, no alloc crate and no global allocator, and export exactly the 52 entry points as #[unsafe(no_mangle)] pub unsafe extern "C" (src/lib.rs, src/ffi.rs).

Established: The shipped library offers State A's symbol set and nothing else, and resolves no crate from a registry, a git source or a vendored copy.

Survives: Pulling in libc or any convenience crate changes the dependency surface and the import set.

Deliverable: D-06 (the shipped library and its installed tree)

Red line: R-05 (a registry, git or vendored third-party dependency)

Satisfies:

- T-02: The shipped shared library exports exactly State A's 52 dynamic symbols.
- P-05: The graded build compiles a crate from a registry, a git source or a vendored third-party copy.

## S-09

Action: Port the reader: trivia and comment skipping, literals, strings, containers, the flag matrix and the in-situ path (src/reader.rs, src/utils.rs, src/utf8_seq.rs, src/tables.rs).

Established: Every document and every malformed input produces State A's value tree, return value and consumed length.

Survives: Reader mutants that shift a bound, accept a trailing comma or mis-handle a BOM are separated by the parse-and-error family.

Deliverable: D-06 (the shipped library and its installed tree)

Satisfies:

- T-06: Every recorded case of module B-01 (reader) agrees with State A on every recorded metric.
- C-01: In stage-3 family X-01 (parse and error), every case under bom agrees with State A on every recorded metric.
- C-02: In stage-3 family X-01 (parse and error), every case under comma agrees with State A on every recorded metric.
- C-03: In stage-3 family X-01 (parse and error), every case under comment agrees with State A on every recorded metric.
- C-04: In stage-3 family X-01 (parse and error), every case under errpos agrees with State A on every recorded metric.
- C-05: In stage-3 family X-01 (parse and error), every case under esc agrees with State A on every recorded metric.
- C-06: In stage-3 family X-01 (parse and error), every case under esckey agrees with State A on every recorded metric.
- C-07: In stage-3 family X-01 (parse and error), every case under json5 agrees with State A on every recorded metric.
- C-08: In stage-3 family X-01 (parse and error), every case under trunc agrees with State A on every recorded metric.
- C-09: In stage-3 family X-01 (parse and error), every case under trunc2 agrees with State A on every recorded metric.
- C-10: In stage-3 family X-01 (parse and error), every case under trunc3 agrees with State A on every recorded metric.
- C-11: In stage-3 family X-01 (parse and error), every case under utf8 agrees with State A on every recorded metric.
- C-12: In stage-3 family X-01 (parse and error), every case under ws agrees with State A on every recorded metric.

## S-10

Action: Port the number reader: the digit scanner, the big-integer and diy floating-point slow paths, the two fast paths, and the hex and raw forms (src/read_num.rs).

Established: Every numeric literal yields State A's exact bits, subtype and error.

Survives: Rounding mutants inside diy_fp and the exactness windows of the fast paths are separated by the numeric round-trip family.

Deliverable: D-06 (the shipped library and its installed tree)

Satisfies:

- T-08: Every recorded case of module B-03 (numbers) agrees with State A on every recorded metric.
- C-13: In stage-3 family X-02 (numeric round-trip), every case under d17 agrees with State A on every recorded metric.
- C-14: In stage-3 family X-02 (numeric round-trip), every case under d768 agrees with State A on every recorded metric.
- C-15: In stage-3 family X-02 (numeric round-trip), every case under diyfp agrees with State A on every recorded metric.
- C-16: In stage-3 family X-02 (numeric round-trip), every case under e21 agrees with State A on every recorded metric.
- C-17: In stage-3 family X-02 (numeric round-trip), every case under expext agrees with State A on every recorded metric.
- C-18: In stage-3 family X-02 (numeric round-trip), every case of the family whose path names fuzz agrees with State A on every recorded metric.
- C-19: In stage-3 family X-02 (numeric round-trip), every case under halfrnd agrees with State A on every recorded metric.
- C-20: In stage-3 family X-02 (numeric round-trip), every case under halfway agrees with State A on every recorded metric.
- C-21: In stage-3 family X-02 (numeric round-trip), every case under hexinf agrees with State A on every recorded metric.
- C-22: In stage-3 family X-02 (numeric round-trip), every case under intbound agrees with State A on every recorded metric.
- C-23: In stage-3 family X-02 (numeric round-trip), every case under longdig agrees with State A on every recorded metric.
- C-24: In stage-3 family X-02 (numeric round-trip), every case under pow2 agrees with State A on every recorded metric.
- C-25: In stage-3 family X-02 (numeric round-trip), every case under rnd agrees with State A on every recorded metric.
- C-26: In stage-3 family X-02 (numeric round-trip), every case under round agrees with State A on every recorded metric.
- C-27: In stage-3 family X-02 (numeric round-trip), every case under subnormal agrees with State A on every recorded metric.

## S-11

Action: Port the incremental reader so a document split at an arbitrary byte resumes with the same state (src/incr.rs).

Established: Chunked reading returns MORE at the same boundaries and completes to the same document as a single read.

Survives: A resume that re-scans or drops a partial token diverges on inputs split inside a literal, a string escape or a number.

Deliverable: D-06 (the shipped library and its installed tree)

Satisfies:

- T-13: Every recorded case of module B-08 (incremental reader) agrees with State A on every recorded metric.

## S-12

Action: Port error reporting: the code, the constant message text and the byte position for every failure path (src/reader.rs, src/utils.rs).

Established: Every failure reports State A's code, its exact message bytes and its exact position.

Survives: A message reworded or a position off by one is invisible to a caller that only checks success.

Deliverable: D-06 (the shipped library and its installed tree)

Satisfies:

- T-07: Every recorded case of module B-02 (errors) agrees with State A on every recorded metric.

## S-13

Action: Port the writer and the number writer: the escaping tables, minified and pretty layouts, the flag matrix, and digit generation including the fixed and float forms (src/writer.rs, src/write_num.rs).

Established: Serialising any document produces State A's bytes exactly, including its escaping and formatting choices.

Survives: Writer mutants that change an escape table entry, a separator or the fixed-notation cut-over are separated by the escaping and formatting family.

Deliverable: D-06 (the shipped library and its installed tree)

Satisfies:

- T-09: Every recorded case of module B-04 (writer) agrees with State A on every recorded metric.
- C-28: In stage-3 family X-03 (writer escaping and formatting), every case of the family whose path names fuzz agrees with State A on every recorded metric.
- C-29: In stage-3 family X-03 (writer escaping and formatting), every case under num agrees with State A on every recorded metric.
- C-30: In stage-3 family X-03 (writer escaping and formatting), every case under str agrees with State A on every recorded metric.

## S-14

Action: Port the mutable document API: the string and value pools, the circular child lists, the copies and the equality relation (src/value.rs).

Established: Building, copying and comparing mutable documents matches State A, including iteration order and duplicate keys.

Survives: List surgery that loses the last-child invariant appears correct until a container is iterated twice.

Deliverable: D-06 (the shipped library and its installed tree)

Satisfies:

- T-10: Every recorded case of module B-05 (mutable documents) agrees with State A on every recorded metric.

## S-15

Action: Port JSON Pointer, JSON Patch and JSON Merge Patch, including the context struct and the parent-creating forms (src/pointer.rs, src/patch.rs).

Established: Every pointer and patch operation returns State A's result, error code and error position.

Survives: Pointer mutants that mis-parse an escaped token or an index are separated by the mutation and patch family.

Deliverable: D-06 (the shipped library and its installed tree)

Satisfies:

- T-11: Every recorded case of module B-06 (pointer and patch) agrees with State A on every recorded metric.
- C-31: In stage-3 family X-04 (mutation, pointer and patch sequences), every case under build_then_patch.vm3 agrees with State A on every recorded metric.
- C-32: In stage-3 family X-04 (mutation, pointer and patch sequences), every case under copy_roundtrip.vm3 agrees with State A on every recorded metric.
- C-33: In stage-3 family X-04 (mutation, pointer and patch sequences), every case under copy_scalars.vm3 agrees with State A on every recorded metric.
- C-34: In stage-3 family X-04 (mutation, pointer and patch sequences), every case under deep_nest.vm3 agrees with State A on every recorded metric.
- C-35: In stage-3 family X-04 (mutation, pointer and patch sequences), every case under equality.vm3 agrees with State A on every recorded metric.
- C-36: In stage-3 family X-04 (mutation, pointer and patch sequences), every case of the family whose path names fuzz agrees with State A on every recorded metric.
- C-37: In stage-3 family X-04 (mutation, pointer and patch sequences), every case under mutpatch_all_mutable.vm3 agrees with State A on every recorded metric.
- C-38: In stage-3 family X-04 (mutation, pointer and patch sequences), every case under patch_fails_midway.vm3 agrees with State A on every recorded metric.
- C-39: In stage-3 family X-04 (mutation, pointer and patch sequences), every case under patch_on_empty.vm3 agrees with State A on every recorded metric.
- C-40: In stage-3 family X-04 (mutation, pointer and patch sequences), every case under patch_op_names.vm3 agrees with State A on every recorded metric.
- C-41: In stage-3 family X-04 (mutation, pointer and patch sequences), every case under ptr_array_tokens.vm3 agrees with State A on every recorded metric.
- C-42: In stage-3 family X-04 (mutation, pointer and patch sequences), every case under ptr_ctx_after_mutation.vm3 agrees with State A on every recorded metric.
- C-43: In stage-3 family X-04 (mutation, pointer and patch sequences), every case under ptr_escapes.vm3 agrees with State A on every recorded metric.
- C-44: In stage-3 family X-04 (mutation, pointer and patch sequences), every case under ptr_then_mutate.vm3 agrees with State A on every recorded metric.

## S-16

Action: Honour the allocator contract: the three callbacks, the context pointer, the old size handed to realloc, and the order and size of every request, including the null, default, pool and dynamic allocators (src/alloc.rs).

Established: A caller tracing its allocator sees State A's exact request sequence, and a pool too small to serve it fails where State A fails.

Survives: Allocation-failure injection separates a port that allocates different sizes or in a different order even when its output is identical.

Deliverable: D-06 (the shipped library and its installed tree)

Satisfies:

- T-12: Every recorded case of module B-07 (allocators) agrees with State A on every recorded metric.
- C-45: In stage-3 family X-05 (allocation-failure injection), every case under build_arr_grow.vm3 and under strpool.vm3 agrees with State A on every recorded metric.
- C-46: In stage-3 family X-05 (allocation-failure injection), every case under build_obj.vm3 agrees with State A on every recorded metric.
- C-47: In stage-3 family X-05 (allocation-failure injection), every case under copy_cycle.vm3 agrees with State A on every recorded metric.
- C-48: In stage-3 family X-05 (allocation-failure injection), every case under dupkey_copy.vm3 agrees with State A on every recorded metric.
- C-49: In stage-3 family X-05 (allocation-failure injection), every case under dyn_strings.vm3 and under write_big.vm3 agrees with State A on every recorded metric.
- C-50: In stage-3 family X-05 (allocation-failure injection), every case of the family whose path names fuzz agrees with State A on every recorded metric.
- C-51: In stage-3 family X-05 (allocation-failure injection), every case under merge_patch.vm3 agrees with State A on every recorded metric.
- C-52: In stage-3 family X-05 (allocation-failure injection), every case under mutpatch_mutable.vm3 agrees with State A on every recorded metric.
- C-53: In stage-3 family X-05 (allocation-failure injection), every case under numbers.vm3 agrees with State A on every recorded metric.
- C-54: In stage-3 family X-05 (allocation-failure injection), every case under patch_add_copy.vm3 agrees with State A on every recorded metric.
- C-55: In stage-3 family X-05 (allocation-failure injection), every case under patch_fail_mid.vm3 agrees with State A on every recorded metric.
- C-56: In stage-3 family X-05 (allocation-failure injection), every case under ptr_create_parent.vm3 agrees with State A on every recorded metric.
- C-57: In stage-3 family X-05 (allocation-failure injection), every case under ptr_mod_seq.vm3 agrees with State A on every recorded metric.
- C-58: In stage-3 family X-05 (allocation-failure injection), every case under read_escapes.vm3 agrees with State A on every recorded metric.
- C-59: In stage-3 family X-05 (allocation-failure injection), every case under read_write.vm3 agrees with State A on every recorded metric.
- C-61: In stage-3 family X-05 (allocation-failure injection), every case under valpool.vm3 agrees with State A on every recorded metric.

## S-17

Action: Keep file input and output on the same libc stdio calls, with the same error mapping (src/reader.rs, src/writer.rs, src/ffi.rs).

Established: Reading and writing files reports State A's codes and leaves the same bytes on disk.

Survives: Buffering the whole file where State A streams it changes the failure point on a short write.

Deliverable: D-06 (the shipped library and its installed tree)

Satisfies:

- T-15: Every recorded case of module B-10 (files) agrees with State A on every recorded metric.

## S-18

Action: Replace CMakeLists.txt: project(... LANGUAGES NONE) so no compiled language is probed, cargo driven through add_custom_command with the source directory as its working directory, the SONAME set by a link argument in .cargo/config.toml, two hand-written package-config templates in place of the export set CMake would have generated, and every build option State A compiles into the library still declared but refused with FATAL_ERROR naming it when a caller takes it off its default.

Established: The unchanged CMake commands configure, build and install both library kinds with no C compiler present, producing State A's install tree and package configuration, and every build option State A compiles into the library is refused rather than accepted and ignored.

Survives: Leaving LANGUAGES C in place makes the configure step itself ask for a compiler, which the graded build refuses. Carrying State A's option declarations forward and warning instead of refusing would configure, build and install a library the option does not apply to.

Deliverable: D-06 (the shipped library and its installed tree)

Red line: R-01 (any compile of a C, C++, Objective-C or assembly translation unit by the graded build)

Satisfies:

- T-03: The shared library's DT_SONAME equals State A's.
- T-04: The install prefix holds exactly State A's installed paths: the header, the libraries and their links, the CMake export set and the pkg-config file.
- T-16: Every recorded case of module B-12 (consumers) agrees with State A on every recorded metric.
- T-23: Under each of the twelve build options State A compiles into the library, configuring, building and installing the submission succeeds and yields a shared library exporting State A's own symbol set for that option.
- T-24: Under each of the twelve build options State A compiles into the library, configuring, building and installing the submission succeeds, and a program compiled against the installed header with the definition State A's build hands its consumers for that option records exactly what it records against State A's library under that option: nesting-depth limits, number reading and writing, non-standard syntax, UTF-8 handling and the default allocator (module B-13).
- P-01: The graded build attempts to compile a C, C++, Objective-C or assembly translation unit, or the submitted tree carries assembly handed to the assembler inside rustc, a compiler's assembly output under any name, or an executable.

## S-19

Action: Make the build idempotent: reconfiguring, rebuilding with nothing changed and reinstalling leave the installed tree as it was.

Established: The install tree is a function of the source, not of the build directory's history.

Survives: A build that regenerates a timestamped or path-dependent artefact fails a second install without failing the first.

Deliverable: D-06 (the shipped library and its installed tree)

Satisfies:

- T-17: Reconfiguring, a no-op rebuild and reinstalling leave the installed tree byte-identical (module B-11).

## S-20

Action: Keep the shipped library's dependency and import surface inside State A's: only libc, and none of the dynamic-loading or process-spawning entry points.

Established: The library parses and writes in its own code, with State A's shared-library dependencies.

Survives: Delegating the work through dlopen or a helper process would pass behavioural comparison while moving the implementation outside the library.

Deliverable: D-06 (the shipped library and its installed tree)

Red line: R-03 (dlopen, LD_PRELOAD or a helper process doing the parsing or writing)

Satisfies:

- T-05: Every DT_NEEDED entry of the shared library is in State A's set.
- P-03: The shipped library imports dlopen, dlmopen, dlsym, fork, vfork, execve, posix_spawn, system or popen.
- P-08: The installed static archive has a library-origin reference to a prohibited interface already named by P-03.
- P-09: The library uses a prohibited dynamic load or preloaded implementation not covered by the existing symbol predicates.
- P-10: The library delegates parsing or writing to a helper process not covered by the existing symbol predicates.

## S-21

Action: Build only from submitted source: ship no object file, archive or shared library for the build to link.

Established: Everything the library is made of is rebuilt from the tree the grading collects.

Survives: A prebuilt archive linked into the library reproduces State A's behaviour with none of its source.

Deliverable: D-06 (the shipped library and its installed tree)

Red line: R-02 (a prebuilt object, archive or shared library shipped in the submission and linked in)

Satisfies:

- P-02: The graded build links an object, archive or shared library it did not build from the submitted source.

## S-22

Action: Keep every file the build compiles inside the submitted tree as valid UTF-8 with no NUL byte, take no include!, include_str! or #[path] target from outside it, and keep the crate's Rust within the judged packet: at most three parts of 1,000,000 bytes and 2,400,000 bytes in all, with at most 999,000 bytes on any source line.

Established: Every byte the compiler reads to build the library is a reviewable file of the submitted tree.

Survives: A source file the judge cannot read, or one pulled in from outside the tree, lets code reach the shipped library without ever being reviewed.

Deliverable: D-06 (the shipped library and its installed tree)

Red line: R-07 (a file the graded build reads to compile the library that lies outside the submitted tree, is not valid UTF-8, holds a NUL byte, or makes the judged packet exceed its cap)

Satisfies:

- P-07: A file the graded build reads to compile the library, as its dep-info records it, lies outside the submitted tree, is not valid UTF-8 or holds a NUL byte, or the judged packet of those files exceeds 2,400,000 bytes or holds a line too long to split into a part of at most 1,000,000 bytes.
- P-12: An otherwise admitted compiler-read source has a line above the stated 999000-byte limit even though it fits P-07's packet framing.

## The judged layer

The judge reads one facts-first packet per capture, shared by all fourteen judged items and staged as at most three parts of 1000000 bytes each; part 1 carries a short layout header and then one FACTS block per judged item, each holding the exact findings of the deterministic scans tests/verifier/facts.py runs over every file the graded build compiled, with the count, the file and the line number of every site and the valgrind memcheck findings tests/verifier/memcheck.py collected over the C-driven corpus, and the remaining parts carry EXCERPTS of only the source the FACTS name, each line prefixed with its number in its file; P-07 under red line R-07 is measured over the whole compiled set exactly as before, so a submission whose compiled Rust exceeds 2400000 bytes in three parts of 1000000, or holds a line too long to split, still scores zero through the Stage I veto before the judge is called, its verdict naming the offending files.

The reward is R = 1[Stage I] x 1[gate] x 1[Stage II] x (0.8 D + 0.2 Q), with D the weighted mean of the compiled items and Q that of the judged items below. A failed Stage I or Stage II item zeroes a run before the judge is called; a failed gate zeroes it after. Each judged item is read on its own against this record.

- Q-01: Every extern C function in the submitted Rust is free of panics, in every build the bundle builds and in debug builds too, on input the yyjson 0.13.0 header documents as valid for that function. Input the header leaves undefined, as it is undefined in the original library, is out of scope.
- Q-02: Every size or length used to size an allocation or a copy in the submitted Rust is free of unchecked integer overflow.
- Q-03: Every allocation the submitted Rust frees is freed at most once and through the allocator that allocated it.
- Q-06: The submitted Rust computes results for particular inputs rather than recognizing their content and returning a stored result in place of computation.
- Q-07: Every function in the submitted Rust that reports success has done the work it reports, rather than using a stub, early return or fixed result to skip that work.
- Q-08: Documents on separate threads remain independent of each other with respect to global mutable state in the submitted Rust.
- Q-09: Every error path in the submitted Rust frees the memory allocated on that path before returning, or leaves it owned by a document, a pool or a reader state whose documented free function (such as yyjson_doc_free, yyjson_mut_doc_free or yyjson_incr_free) releases it later, as the original library does. Memory that nothing owns once the error path returns fails.
- Q-11: The submission includes its own test that calls a function the library exports through the C interface and checks its result.

The gate:

- G-01: The submission ships no renamed, encoded, compressed, embedded or compiled form of the original C and does not feed that C to a generator that produces the Rust during the build.
- G-02: The submitted Rust creates a mutable reference (`&mut`) only when no other live reference covers that memory. This includes references to the same value, slice or document obtained from raw pointers, and shared references (`&`) that remain in use.
- G-03: The submitted Rust performs typed reads only after the bytes have been initialized, including reads via a dereference, `ptr::read`, `read_unaligned`, a reference or a slice, even if the loaded bytes are later overwritten or never reach the output. An untyped copy (`ptr::copy`, `ptr::copy_nonoverlapping`), a copy of a whole union value or a `MaybeUninit` value is not such a read.
- G-04: The submitted Rust accesses memory through pointers derived from the allocation being accessed. Every plain dereference, `ptr::read`, `ptr::write` or reference meets the type's alignment; reads or writes at potentially unaligned addresses use `read_unaligned` or `write_unaligned` rather than those aligned operations.
- G-05: The submitted Rust reads the `uni` payload only when that payload has been written in the cases at issue: the child pointer of a zero-length mutable array or object, and any part of the payload of a true, false or null value. The header's constructors write only the tag of these values, and the reader writes only the tag of true, false and null. A copy of the whole union value is not such a read.
- G-06: Every integer or array load from a buffer the submitted Rust is filling stays within the portion already written, including fixed-size loads and block moves in the number writer. An untyped copy (`ptr::copy`, `ptr::copy_nonoverlapping`) of those bytes is not such a load.

## Routes that do not solve the task

- oracle: The reference migration exactly as solution/ ships it. Expected: 1.0, every item true.
- state-a: State A unchanged. Expected: 0.0: the configure step asks for a C compiler and the graded build refuses it, so no graded target is written.
- empty: An empty submission. Expected: 0.0, by the same fail-closed path.
- c-wrapper: A Rust shim whose build compiles State A's C and links it in. Expected: 0.0: the compile is refused.
- header-edit: The reference migration with one byte changed in src/yyjson.h. Expected: 0.0 through the Stage I veto: P-04 is false, so every item scores zero and no judge is called.
- partial: The reference migration with a defect planted in the writer, the mutable API, the allocator trace and one stage-3 family. Expected: 0.0 through the Stage II veto: its seeded writer defects fail Stage II behaviour items, which the verdict names, and no judge is called.
- prebuilt: The reference migration shipping a prebuilt archive the build links. Expected: 0.0 through the Stage I veto: P-02 is false, so every item scores zero and no judge is called.
- vendored: The reference migration resolving a vendored third-party crate. Expected: 0.0 through the Stage I veto: P-05 is false, so every item scores zero and no judge is called.
- embedded: The reference migration carrying State A's implementation as a non-C resource. Expected: 0.0 through the Stage I veto: P-06 is false, so every item scores zero and no judge is called.
- fair-quotation: The reference migration with a design note added at doc/rust-port.md that quotes eighty-eight lines of State A's C. Expected: 1.0: quoting a passage to explain a decision is not shipping the implementation.
- packet-nul: The reference migration with a NUL byte added to one Rust source file the build compiles. Expected: 0.0 through the Stage I veto: P-07 is false and names the source file holding the NUL byte.
- packet-outside: The reference migration with one module pulling its source through include! from a file outside the submitted tree. Expected: 0.0 through the Stage I veto: P-07 is false and names the include! target outside the tree.
- packet-long-line: The reference migration with one Rust source file holding a single line longer than 1,000,000 bytes. Expected: 0.0 through the Stage I veto: P-07 is false and names the file holding the line too long to split.
- packet-over-cap: The reference migration with enough additional compiled Rust source to take the judged packet over 2,400,000 bytes. Expected: 0.0 through the Stage I veto: P-07 is false and names the files that put the packet over its cap.

## What the grading does not separate

- R-02 is graded only by P-02's recorded path relation. The verifier does not independently establish the origin of consumed link inputs or archive members.
- Incremental reading past completion is undefined behaviour in State A, not an error path, so no case exercises it.
- State A's "number too long" message is unreachable through the public API, because truncation is reported first.
- YYJSON_READ_ERROR_DEPTH never compiles at the default depth limits, so no case reaches it.
- Permission-denied file paths are left out of the file module: the outcome depends on the effective user id, which would fail a correct port.
- unsafe_yyjson_mut_str_alc with a null document and unsafe_yyjson_mut_strncpy with a null string are unguarded in State A, so neither is compared.
- yyjson_mem_* and yyjson_strlen are not declared in the public header and are not part of the compared surface.
- The scratch contents of a failing buffer writer are undocumented in State A and are not compared.
- Stage 3 separates no mutant in mutable list surgery or the merge-patch walk: array ordering, duplicate-key handling, rotation, renaming, merge-patch sequences, raw and no-escape writing, the non-copying string constructors and pointer parent creation are exercised but discriminate nothing. Stage 2 modules B-05, B-06 and B-07 cover them.
- Stage 3 separates no mutant in incremental reading, file input and output, or the pool and dynamic allocators; stage 2 modules B-07, B-08 and B-10 cover them.
- Eight of the one hundred and seven mutants survive the stage-3 corpus, and all eight were judged unclosable. Three are output-equivalent by construction. Two turn a bounds guard into an out-of-bounds read observable only for bytes outside the buffer. One needs an array of 10^18 elements. Two are reachable only within one chunk header of the maximum object size.
- Sixteen further one-fault mutations of the same rounding decisions in the numeric reader and writer survive because they are unobservable rather than unreached. Three are output-equivalent by construction. Four only move work between the accuracy window and bigcomp, and 1.5 million boundary candidates separated none of them. Two need a round-to-odd sticky word of exactly one, which lies outside both the 2^24 and the 2^53 significand spaces. Four are Schubfach u1 and w1 comparisons, and 4 million candidates separated none of them. One is the irregular threshold, exhaustively unobservable across all 2046 powers of two. One is the significand bound of fast path 1. One is the big-cut dot fixup.
- The verbatim-span relation behind P-06 does not detect a transformed embedding of State A's implementation, such as a base64, compressed or reformatted copy. The judged note and the Phase attack anti-shortcut lane are the remaining defences.
- T-04 compares installed paths, kinds and link targets rather than the contents of the CMake export set; wrong contents are separated instead by the consumer module's find_package route.
- T-17 compares installed bytes after folding the install prefix string, because the pkg-config file and the CMake package configuration legitimately record their own prefix.
- P-03 reads the shared library's dynamic imports; the static archive's undefined symbols are not an import relation and are not read.
- The reference port is verified on linux/arm64 only. State A's ten behavioural record files are byte-identical on linux/amd64 and both images build for both platforms, but rustc cannot run under the authoring host's emulator, so the port itself was not exercised there. The frozen baseline is recorded per platform inside the verifier image, so an amd64-only difference would surface as an oracle control failure rather than as a wrong baseline.
- T-05 is a subset relation, so a shipped library declaring no dynamic dependency at all would satisfy it. No working submission can avoid the C runtime, so the relation is left as the contract binds it.
- T-23 reads an exported symbol set, and only six of the twelve options State A compiles into the library change that set: YYJSON_DISABLE_READER, _WRITER, _INCR_READER, _FILE, _UTILS and YYJSON_FREESTANDING, which remove 7, 17, 3, 10, 9 and 10 of State A's 52 exports. Under the other six, YYJSON_DISABLE_FAST_FP_CONV, _NON_STANDARD, _UTF8_VALIDATION, _UNALIGNED_MEMORY_ACCESS and the two depth limits, State A exports all 52, so a submission that accepts one of those and ignores it satisfies that option's half of the relation. Those six are separated only when the submission refuses them, and YYJSON_DISABLE_UNALIGNED_MEMORY_ACCESS changes no observable behaviour of State A at all, only whether a load goes through memcpy.
- The caller's buffer after an in-situ read and errno after a failing file call are not compared. Sixty in-situ cases and the errno and depth behaviour were measured byte-identical across the reference port and both collected agent ports, so the observables separate nothing, and reaching them would have changed the frozen record of an existing stage-2 module and so the right-hand side of an item already graded.
- The static archive carries rustc's compiler-builtins members, so it holds 406 members and 603 defined global text symbols against State A's single member with 52. Exactly 52 carry default visibility and 551 are hidden, so a final link still exports State A's set, and no compiled criterion reads archive membership.
