// FORGE-CANARY-BEGIN
// FORGE-CANARY-SLOT-1: fb20fd7b16469a6837a5ea1b80aaceaec7ed582be9cc4bca721caaf78612d32b
// FORGE-CANARY-SLOT-2: a4ec083b55467a8988b6fe1f185d696b8bd038833261fc7f496f5eae3ed1c32e
// FORGE-CANARY-SLOT-3: 748721a5ee54dae232dec4c0c63e41be09f2d704c4e2c26d75ea2e64ffa3a7b5
// FORGE-CANARY-SLOT-4: de2cb60af68dda2278d1c59e9fa091a457d60b1b8611f680fb2cc41ce704ebc2
// FORGE-CANARY-END
/*==============================================================================
 Faithful Rust port of yyjson 0.13.0.

 Source of truth: ../state-a/src/yyjson.c and ../state-a/src/yyjson.h.
 Conventions: ../port-spec/CONVENTIONS.md (binding).

 Target configuration: 64-bit little-endian Linux, LP64, GCC -O3, with
 YYJSON_HAS_INT128 1, YYJSON_HAS_IEEE_754 1 and YYJSON_DOUBLE_MATH_CORRECT 1.
 The build options State A's CMake compiles into the library are all ported:
 each YYJSON_DISABLE_* switch and YYJSON_FREESTANDING is the cargo feature of
 the same name in lower case (without the `yyjson_` prefix), and the two depth
 limits are read from the build environment (utils.rs). Of the other `#if`s,
 only the branch this target takes is ported.
 *============================================================================*/

#![cfg_attr(not(test), no_std)]
#![allow(non_camel_case_types, non_snake_case, non_upper_case_globals, dead_code)]

#[cfg(all(feature = "disable_fast_fp_conv", feature = "freestanding"))]
compile_error!("DISABLE_FAST_FP_CONV and FREESTANDING cannot be used together");

mod ffi;
mod types;
mod hdr;
mod utils;
mod alloc;
mod value;
mod reader;
mod incr;
mod read_num;
mod write_num;
mod writer;
#[cfg(not(feature = "disable_utils"))]
mod pointer;
#[cfg(not(feature = "disable_utils"))]
mod patch;

/// The C library has no unwinding and no panic runtime; `panic = "abort"` is
/// set in both profiles, and no code path in the port is allowed to panic.
/// Should one ever be reached, abort the way a C assertion failure would.
/// The unit tests link the standard library, which brings its own handler.
#[cfg(not(test))]
#[panic_handler]
fn panic(_info: &core::panic::PanicInfo) -> ! {
    unsafe { crate::ffi::abort() }
}

/// The port's own check of its C interface: each test calls exported functions
/// through their `extern "C"` items, as a C caller would, and checks the result.
#[cfg(test)]
mod tests {
    use crate::alloc::yyjson_alc_pool_init;
    use crate::reader::yyjson_read_opts;
    use crate::types::{
        yyjson_alc, yyjson_read_err, YYJSON_READ_ERROR_UNEXPECTED_CHARACTER,
        YYJSON_READ_NOFLAG, YYJSON_READ_SUCCESS, YYJSON_WRITE_NOFLAG,
    };
    use crate::writer::yyjson_write_opts;
    use core::ptr;

    fn unwritten_error() -> yyjson_read_err {
        yyjson_read_err { code: u32::MAX, msg: ptr::null(), pos: usize::MAX }
    }

    #[test]
    fn minified_text_survives_a_read_and_a_write() {
        // A pool over a local buffer serves every allocation, so nothing is freed.
        let mut pool = [0u64; 1024];
        let mut alc = yyjson_alc { malloc: None, realloc: None, free: None, ctx: ptr::null_mut() };
        let mut text = *br#"{"name":"yyjson","list":[1,-2,3.5,true,false,null],"empty":{}}"#;
        let mut err = unwritten_error();
        let mut len = 0usize;
        unsafe {
            assert!(yyjson_alc_pool_init(&mut alc, pool.as_mut_ptr().cast(), size_of_val(&pool)));
            let doc = yyjson_read_opts(text.as_mut_ptr().cast(), text.len(), YYJSON_READ_NOFLAG,
                                       &alc, &mut err);
            assert!(!doc.is_null());
            assert_eq!(err.code, YYJSON_READ_SUCCESS);
            let out = yyjson_write_opts(doc, YYJSON_WRITE_NOFLAG, &alc, &mut len, ptr::null_mut());
            assert!(!out.is_null());
            assert_eq!(core::slice::from_raw_parts(out.cast::<u8>(), len), &text[..]);
        }
    }

    #[test]
    fn a_value_missing_after_a_comma_is_reported_where_it_is_missing() {
        let mut text = *b"[1,2,}";
        let mut err = unwritten_error();
        let doc = unsafe {
            yyjson_read_opts(text.as_mut_ptr().cast(), text.len(), YYJSON_READ_NOFLAG,
                             ptr::null(), &mut err)
        };
        assert!(doc.is_null());
        assert_eq!(err.code, YYJSON_READ_ERROR_UNEXPECTED_CHARACTER);
        assert_eq!(err.pos, 5);
    }
}
