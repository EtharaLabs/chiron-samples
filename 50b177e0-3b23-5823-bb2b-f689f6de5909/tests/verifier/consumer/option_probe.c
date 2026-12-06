/* What a consumer observes from the installed library under one build option: module B-13.
 *
 * An option State A compiles into the library can change which functions the library
 * exports, which its symbol table settles (T-23), and what the remaining functions do, which
 * only a caller can see (T-24). This program is that caller. The verifier compiles it with
 * the definition State A's build hands every consumer of the option (`-DNAME` for a switch,
 * `-DNAME=VALUE` for a limit) against the unchanged public header and the installed library,
 * runs it, and compares its whole output with the output it gave against State A's library
 * under the same option, frozen into the image at image build time.
 *
 * It asks, through the public interface alone: which nesting depths the reader, the
 * incremental reader and both writers accept; what the number reader returns and the number
 * writer prints; what the reader makes of non-standard syntax under the flags that ask for
 * it; what the reader and the writer do with text that is not valid UTF-8; and whether the
 * default allocator allocates. A section whose functions the header withholds under the
 * option is reported absent, because a consumer built that way cannot call them.
 *
 * Every section but the last allocates from a pool this program owns, so an option that
 * changes the default allocator still leaves the other sections something to observe.
 *
 * The output carries booleans, State A's own error codes, positions and messages, lengths,
 * the bit patterns of the numbers read and the bytes written. It reads no clock, prints no
 * address and names no module, type or function of the submission, so a port laid out
 * differently from the reference produces the same output.
 */

#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "yyjson.h"

/* Deeper than any limit the harness configures, and shallow enough that every case is an
 * ordinary document. State A's own records under a limit of 8 turn over inside this range. */
#define PROBE_MAX_DEPTH 12

#define COUNT(array) (sizeof(array) / sizeof((array)[0]))

static char pool_memory[1 << 16];
static yyjson_alc pool;

/* Each case starts the pool afresh, so no case depends on what an earlier one left in it. */
static const yyjson_alc *fresh_pool(void) {
    if (!yyjson_alc_pool_init(&pool, pool_memory, sizeof pool_memory)) return NULL;
    return &pool;
}

/* Bytes as a line can carry them: printable ASCII stays, everything else is \xHH. */
static void put_bytes(const char *bytes, size_t length) {
    size_t i;
    putchar('"');
    for (i = 0; i < length; i++) {
        unsigned char c = (unsigned char)bytes[i];
        if (c >= 0x20 && c < 0x7f && c != '\\' && c != '"') {
            putchar(c);
        } else {
            printf("\\x%02x", c);
        }
    }
    putchar('"');
}

static const char *message(const char *msg) {
    return msg ? msg : "-";
}

/* --------------------------------------------------------------------------------- depth */

/* `[[[...1...]]]` at the requested depth. With `pretty`, a line break and a space follow
 * every opening bracket, which sends the reader down its pretty path. */
static size_t nested_text(char *text, int depth, int pretty) {
    size_t at = 0;
    int i;
    for (i = 0; i < depth; i++) {
        text[at++] = '[';
        if (pretty) {
            text[at++] = '\n';
            text[at++] = ' ';
        }
    }
    text[at++] = '1';
    for (i = 0; i < depth; i++) {
        if (pretty) text[at++] = '\n';
        text[at++] = ']';
    }
    text[at] = '\0';
    return at;
}

#if !YYJSON_DISABLE_WRITER
/* An array nested `depth` deep, built through the mutable API and never through the reader,
 * so the mutable writer is observed even when the reader is the limited side. */
static yyjson_mut_doc *nested_mutable(const yyjson_alc *alc, int depth) {
    yyjson_mut_doc *doc = yyjson_mut_doc_new(alc);
    yyjson_mut_val *root, *cursor, *child;
    int i;
    if (!doc) return NULL;
    root = yyjson_mut_arr(doc);
    if (!root) {
        yyjson_mut_doc_free(doc);
        return NULL;
    }
    cursor = root;
    for (i = 1; i < depth; i++) {
        child = yyjson_mut_arr(doc);
        if (!child || !yyjson_mut_arr_append(cursor, child)) {
            yyjson_mut_doc_free(doc);
            return NULL;
        }
        cursor = child;
    }
    yyjson_mut_doc_set_root(doc, root);
    return doc;
}
#endif

static void depth_section(void) {
    char text[PROBE_MAX_DEPTH * 5 + 8];
    int depth, style;
    printf("depth max=%d\n", PROBE_MAX_DEPTH);
#if !YYJSON_DISABLE_READER
    for (style = 0; style <= 1; style++) {
        for (depth = 1; depth <= PROBE_MAX_DEPTH; depth++) {
            size_t length = nested_text(text, depth, style);
            const yyjson_alc *alc = fresh_pool();
            yyjson_read_err read_error;
            yyjson_doc *doc;
            memset(&read_error, 0, sizeof read_error);
            doc = alc ? yyjson_read_opts(text, length, 0, alc, &read_error) : NULL;
            printf("read pretty=%d d=%d ok=%d code=%u pos=%zu msg=%s\n", style, depth,
                   doc != NULL, (unsigned)read_error.code, read_error.pos,
                   message(read_error.msg));
#if !YYJSON_DISABLE_WRITER
            if (doc) {
                int out_style;
                for (out_style = 0; out_style <= 1; out_style++) {
                    yyjson_write_err write_error;
                    size_t written = 0;
                    char *out;
                    memset(&write_error, 0, sizeof write_error);
                    out = yyjson_write_opts(doc, out_style ? YYJSON_WRITE_PRETTY : 0, alc,
                                            &written, &write_error);
                    printf("write pretty=%d d=%d ok=%d code=%u len=%zu msg=%s\n", out_style,
                           depth, out != NULL, (unsigned)write_error.code,
                           out ? written : (size_t)0, message(write_error.msg));
                }
            }
#endif
            yyjson_doc_free(doc);
        }
    }
#else
    (void)text;
    (void)style;
    printf("read absent\n");
#endif
#if !YYJSON_DISABLE_READER && !YYJSON_DISABLE_INCR_READER
    for (depth = 1; depth <= PROBE_MAX_DEPTH; depth++) {
        size_t length = nested_text(text, depth, 0), fed = 0;
        const yyjson_alc *alc = fresh_pool();
        yyjson_incr_state *state = alc ? yyjson_incr_new(text, length, 0, alc) : NULL;
        yyjson_read_err read_error;
        yyjson_doc *doc = NULL;
        memset(&read_error, 0, sizeof read_error);
        if (!state) {
            printf("incr d=%d unbuilt\n", depth);
            continue;
        }
        /* One byte more each call, so every depth is reached across a call boundary. */
        for (fed = 1; fed <= length; fed++) {
            doc = yyjson_incr_read(state, fed, &read_error);
            if (doc || read_error.code != YYJSON_READ_ERROR_MORE) break;
        }
        printf("incr d=%d ok=%d code=%u pos=%zu fed=%zu msg=%s\n", depth, doc != NULL,
               (unsigned)read_error.code, read_error.pos, fed, message(read_error.msg));
        yyjson_doc_free(doc);
        yyjson_incr_free(state);
    }
#else
    printf("incr absent\n");
#endif
#if !YYJSON_DISABLE_WRITER
    for (depth = 1; depth <= PROBE_MAX_DEPTH; depth++) {
        const yyjson_alc *alc = fresh_pool();
        yyjson_mut_doc *doc = alc ? nested_mutable(alc, depth) : NULL;
        if (!doc) {
            printf("mutwrite d=%d unbuilt\n", depth);
            continue;
        }
        for (style = 0; style <= 1; style++) {
            yyjson_write_err write_error;
            size_t written = 0;
            char *out;
            memset(&write_error, 0, sizeof write_error);
            out = yyjson_mut_write_opts(doc, style ? YYJSON_WRITE_PRETTY : 0, alc, &written,
                                        &write_error);
            printf("mutwrite pretty=%d d=%d ok=%d code=%u len=%zu msg=%s\n", style, depth,
                   out != NULL, (unsigned)write_error.code, out ? written : (size_t)0,
                   message(write_error.msg));
        }
        yyjson_mut_doc_free(doc);
    }
#else
    printf("mutwrite absent\n");
#endif
}

/* ------------------------------------------------------------------------------- numbers */

#if !YYJSON_DISABLE_READER
static void put_value(const yyjson_val *val) {
    yyjson_type type = yyjson_get_type(val);
    printf(" type=%u sub=%u", (unsigned)type, (unsigned)yyjson_get_subtype(val));
    if (type == YYJSON_TYPE_NUM) {
        uint64_t bits;
        memcpy(&bits, &val->uni, sizeof bits);
        printf(" bits=%016llx", (unsigned long long)bits);
    } else if (type == YYJSON_TYPE_RAW) {
        printf(" raw=");
        put_bytes(val->uni.str, yyjson_get_len(val));
    }
}
#endif

static void number_read_section(void) {
#if !YYJSON_DISABLE_READER
    static const char *const texts[] = {
        "0", "-0", "7", "-7", "0.1", "-0.0", "1.5", "3.141592653589793", "1e10", "1E-10",
        "123.456e-7", "0.30000000000000004", "1.7976931348623157e308",
        "1.7976931348623159e308", "1e400", "-1e400", "4.9e-324", "2e-324", "1e-400",
        "2.2250738585072011e-308", "9007199254740993", "18446744073709551615",
        "18446744073709551616", "-9223372036854775808", "-9223372036854775809",
        "123456789012345678901234567890", "0.1e1", "1e", "1e+", "1.", ".5", "+1", "01", "-",
        "0x1F", "Infinity", "-Infinity", "NaN", "inf", "1.5,", "2.5]", "7 ",
        "1.00000000000000011102230246251565404236316680908203125",
    };
    /* Longer than any buffer a number reader keeps on its stack. */
    char long_fraction[200], long_integer[200];
    const char *all[COUNT(texts) + 2];
    yyjson_read_flag flags[5];
    size_t t, f;
    memset(long_fraction, '0', sizeof long_fraction);
    long_fraction[1] = '.';
    long_fraction[sizeof long_fraction - 2] = '7';
    long_fraction[sizeof long_fraction - 1] = '\0';
    memset(long_integer, '9', sizeof long_integer);
    long_integer[sizeof long_integer - 1] = '\0';
    for (t = 0; t < COUNT(texts); t++) all[t] = texts[t];
    all[COUNT(texts)] = long_fraction;
    all[COUNT(texts) + 1] = long_integer;
    flags[0] = 0;
    flags[1] = YYJSON_READ_BIGNUM_AS_RAW;
    flags[2] = YYJSON_READ_NUMBER_AS_RAW;
    flags[3] = YYJSON_READ_ALLOW_EXT_NUMBER | YYJSON_READ_ALLOW_INF_AND_NAN;
    flags[4] = flags[3] | YYJSON_READ_BIGNUM_AS_RAW;
    for (t = 0; t < COUNT(all); t++) {
        for (f = 0; f < COUNT(flags); f++) {
            yyjson_val val;
            yyjson_read_err err;
            const char *end;
            memset(&val, 0, sizeof val);
            memset(&err, 0, sizeof err);
            end = yyjson_read_number(all[t], &val, flags[f], NULL, &err);
            printf("num-read t=%zu f=%zu end=%ld code=%u pos=%zu msg=%s", t, f,
                   end ? (long)(end - all[t]) : -1L, (unsigned)err.code, err.pos,
                   message(err.msg));
            if (end) put_value(&val);
            putchar('\n');
        }
    }
#else
    printf("num-read absent\n");
#endif
}

static void number_write_section(void) {
#if !YYJSON_DISABLE_WRITER
    const double values[] = {
        0.0, -0.0, 1.0, -1.0, 0.1, 0.30000000000000004, 1.0 / 3.0, 2.0 / 3.0, 1.5, 100.0,
        123.456, 123456789.0, 4.35, 2.675, 1e15, 1e16, 1e17, 1e21, 1e22, 1e100, -1e-100,
        1e-7, 5e-7, 5e-324, 2.2250738585072014e-308, 1.7976931348623157e308,
        9007199254740994.0, 3.4028234663852886e38, 1e39, HUGE_VAL, -HUGE_VAL, NAN,
    };
    yyjson_write_flag flags[7];
    size_t v, f;
    flags[0] = 0;
    flags[1] = YYJSON_WRITE_FP_TO_FLOAT;
    flags[2] = YYJSON_WRITE_FP_TO_FIXED(1);
    flags[3] = YYJSON_WRITE_FP_TO_FIXED(6);
    flags[4] = YYJSON_WRITE_FP_TO_FIXED(15);
    flags[5] = YYJSON_WRITE_ALLOW_INF_AND_NAN;
    flags[6] = YYJSON_WRITE_INF_AND_NAN_AS_NULL;
    for (v = 0; v < COUNT(values); v++) {
        yyjson_val val;
        char buf[64];
        char *end;
        memset(&val, 0, sizeof val);
        val.tag = YYJSON_TYPE_NUM | YYJSON_SUBTYPE_REAL;
        val.uni.f64 = values[v];
        memset(buf, 0, sizeof buf);
        end = yyjson_write_number(&val, buf);
        printf("num-write v=%zu single ok=%d", v, end != NULL);
        if (end) {
            printf(" out=");
            put_bytes(buf, (size_t)(end - buf));
        }
        putchar('\n');
        for (f = 0; f < COUNT(flags); f++) {
            const yyjson_alc *alc = fresh_pool();
            yyjson_mut_doc *doc = alc ? yyjson_mut_doc_new(alc) : NULL;
            yyjson_mut_val *array = doc ? yyjson_mut_arr(doc) : NULL;
            yyjson_write_err err;
            size_t written = 0;
            char *out = NULL;
            memset(&err, 0, sizeof err);
            if (array && yyjson_mut_arr_append(array, yyjson_mut_real(doc, values[v])) &&
                yyjson_mut_arr_append(array, yyjson_mut_float(doc, (float)values[v]))) {
                yyjson_mut_doc_set_root(doc, array);
                out = yyjson_mut_write_opts(doc, flags[f], alc, &written, &err);
                printf("num-write v=%zu f=%zu ok=%d code=%u msg=%s", v, f, out != NULL,
                       (unsigned)err.code, message(err.msg));
                if (out) {
                    printf(" out=");
                    put_bytes(out, written);
                }
                putchar('\n');
            } else {
                printf("num-write v=%zu f=%zu unbuilt\n", v, f);
            }
            yyjson_mut_doc_free(doc);
        }
    }
#else
    printf("num-write absent\n");
#endif
}

/* ------------------------------------------------------------------------ text and bytes */

#if !YYJSON_DISABLE_READER
/* Read `text` under `flg`, then write what was read back under each of `out_flags`. */
static void read_then_write(const char *label, size_t index, const char *text,
                            yyjson_read_flag flg, const yyjson_write_flag *out_flags,
                            size_t out_count) {
    char copy[256];
    size_t length = strlen(text);
    const yyjson_alc *alc = fresh_pool();
    yyjson_read_err err;
    yyjson_doc *doc;
    memcpy(copy, text, length + 1);
    memset(&err, 0, sizeof err);
    doc = alc ? yyjson_read_opts(copy, length, flg, alc, &err) : NULL;
    printf("%s t=%zu flg=%u ok=%d code=%u pos=%zu msg=%s\n", label, index, (unsigned)flg,
           doc != NULL, (unsigned)err.code, err.pos, message(err.msg));
#if !YYJSON_DISABLE_WRITER
    if (doc) {
        size_t o;
        for (o = 0; o < out_count; o++) {
            yyjson_write_err write_error;
            size_t written = 0;
            char *out;
            memset(&write_error, 0, sizeof write_error);
            out = yyjson_write_opts(doc, out_flags[o], alc, &written, &write_error);
            printf("%s t=%zu flg=%u write=%u ok=%d code=%u msg=%s", label, index,
                   (unsigned)flg, (unsigned)out_flags[o], out != NULL,
                   (unsigned)write_error.code, message(write_error.msg));
            if (out) {
                printf(" out=");
                put_bytes(out, written);
            }
            putchar('\n');
        }
    }
#else
    (void)out_flags;
    (void)out_count;
#endif
    yyjson_doc_free(doc);
}
#endif

static void syntax_section(void) {
#if !YYJSON_DISABLE_READER
    static const char *const texts[] = {
        "[1,]", "{\"a\":1,}", "// c\n[1]", "/* c */[1]", "[1]/* tail */", "{a:1}",
        "{'a':'b'}", "['x']", "[0x1F]", "[+1]", "[.5]", "[5.]", "[Infinity,-Infinity,NaN]",
        "[inf,nan]", "\"\\x41\"", "\"a\\\nb\"", "[1,\xc2\xa0" "2]", "[1\v,2]",
        "\xef\xbb\xbf[1]", "[\"\\u00e9\"]", "{\"k\":[1,2,{\"m\":null}]}", "[1e999]",
    };
    yyjson_read_flag flags[3];
    yyjson_write_flag out_flags[2];
    size_t t, f;
    flags[0] = 0;
    flags[1] = YYJSON_READ_JSON5;
    flags[2] = YYJSON_READ_JSON5 | YYJSON_READ_ALLOW_BOM;
    out_flags[0] = 0;
    out_flags[1] = YYJSON_WRITE_ALLOW_INF_AND_NAN;
    for (t = 0; t < COUNT(texts); t++) {
        for (f = 0; f < COUNT(flags); f++) {
            read_then_write("syntax", t, texts[t], flags[f], out_flags, COUNT(out_flags));
        }
    }
#else
    printf("syntax absent\n");
#endif
}

static void utf8_section(void) {
#if !YYJSON_DISABLE_WRITER
    static const struct {
        const char *bytes;
        size_t length;
    } strings[] = {
        {"\xff", 1}, {"\xc3(", 2}, {"\xc0\xaf", 2}, {"\xed\xa0\x80", 3},
        {"\xf4\x90\x80\x80", 4}, {"\xe2\x82", 2}, {"ok \xc3\xa9", 5},
        {"\xf0\x9f\x98\x80", 4}, {"a\0b", 3},
    };
    size_t s;
#endif
    yyjson_write_flag out_flags[4];
    out_flags[0] = 0;
    out_flags[1] = YYJSON_WRITE_ESCAPE_UNICODE;
    out_flags[2] = YYJSON_WRITE_ALLOW_INVALID_UNICODE;
    out_flags[3] = YYJSON_WRITE_ESCAPE_UNICODE | YYJSON_WRITE_ALLOW_INVALID_UNICODE;
#if !YYJSON_DISABLE_READER
    {
        static const char *const texts[] = {
            "\"\xff\"", "\"\xc3(\"", "\"\xc0\xaf\"", "\"\xed\xa0\x80\"",
            "\"\xf4\x90\x80\x80\"", "\"\xe2\x82\"", "\"ok \xc3\xa9\"", "[\"\xff\",1]",
            "{\"\xfe\":1}", "\"\xf0\x9f\x98\x80\"",
        };
        yyjson_read_flag flags[2];
        size_t t, f;
        flags[0] = 0;
        flags[1] = YYJSON_READ_ALLOW_INVALID_UNICODE;
        for (t = 0; t < COUNT(texts); t++) {
            for (f = 0; f < COUNT(flags); f++) {
                read_then_write("utf8", t, texts[t], flags[f], out_flags, COUNT(out_flags));
            }
        }
    }
#else
    printf("utf8 read absent\n");
#endif
#if !YYJSON_DISABLE_WRITER
    for (s = 0; s < COUNT(strings); s++) {
        size_t o;
        for (o = 0; o < COUNT(out_flags); o++) {
            const yyjson_alc *alc = fresh_pool();
            yyjson_mut_doc *doc = alc ? yyjson_mut_doc_new(alc) : NULL;
            yyjson_mut_val *root = doc ? yyjson_mut_strn(doc, strings[s].bytes,
                                                         strings[s].length) : NULL;
            yyjson_write_err err;
            size_t written = 0;
            char *out;
            if (!root) {
                printf("utf8-mut s=%zu write=%u unbuilt\n", s, (unsigned)out_flags[o]);
                yyjson_mut_doc_free(doc);
                continue;
            }
            yyjson_mut_doc_set_root(doc, root);
            memset(&err, 0, sizeof err);
            out = yyjson_mut_write_opts(doc, out_flags[o], alc, &written, &err);
            printf("utf8-mut s=%zu write=%u ok=%d code=%u msg=%s", s, (unsigned)out_flags[o],
                   out != NULL, (unsigned)err.code, message(err.msg));
            if (out) {
                printf(" out=");
                put_bytes(out, written);
            }
            putchar('\n');
            yyjson_mut_doc_free(doc);
        }
    }
#else
    (void)out_flags;
    printf("utf8 write absent\n");
#endif
}

/* ----------------------------------------------------------------------------- allocator */

static void allocator_section(void) {
    yyjson_mut_doc *doc;
    yyjson_alc *dynamic;
#if !YYJSON_DISABLE_READER
    {
        char text[] = "[1,2,3]";
        yyjson_read_err err;
        yyjson_doc *read;
        memset(&err, 0, sizeof err);
        read = yyjson_read_opts(text, strlen(text), 0, NULL, &err);
        printf("alloc read-default ok=%d code=%u msg=%s\n", read != NULL, (unsigned)err.code,
               message(err.msg));
        yyjson_doc_free(read);
    }
#endif
    doc = yyjson_mut_doc_new(NULL);
    printf("alloc mut-default ok=%d\n", doc != NULL);
#if !YYJSON_DISABLE_WRITER
    if (doc) {
        yyjson_mut_val *root = yyjson_mut_arr(doc);
        yyjson_write_err err;
        size_t written = 0;
        char *out;
        memset(&err, 0, sizeof err);
        if (root) yyjson_mut_doc_set_root(doc, root);
        out = yyjson_mut_write_opts(doc, 0, NULL, &written, &err);
        printf("alloc write-default ok=%d code=%u len=%zu\n", out != NULL, (unsigned)err.code,
               out ? written : (size_t)0);
        free(out);
    }
#endif
    yyjson_mut_doc_free(doc);
    dynamic = yyjson_alc_dyn_new();
    printf("alloc dyn ok=%d\n", dynamic != NULL);
    if (dynamic) {
        doc = yyjson_mut_doc_new(dynamic);
        printf("alloc dyn-doc ok=%d\n", doc != NULL);
        yyjson_mut_doc_free(doc);
        yyjson_alc_dyn_free(dynamic);
    }
    printf("alloc pool ok=%d\n", fresh_pool() != NULL);
}

int main(void) {
    printf("option-probe\n");
    depth_section();
    number_read_section();
    number_write_section();
    syntax_section();
    utf8_section();
    allocator_section();
    return 0;
}
