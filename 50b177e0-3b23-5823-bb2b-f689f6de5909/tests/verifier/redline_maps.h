#ifndef YYJSON_REDLINE_MAPS_H
#define YYJSON_REDLINE_MAPS_H

#include <inttypes.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <sys/sysmacros.h>
#include <sys/syscall.h>
#include <sys/types.h>
#include <unistd.h>
#include <linux/ptrace.h>

enum { MAX_IMAGES = 8 };
enum mapping { CLEAN, FOREIGN_IMAGE, INCOMPLETE };

struct images {
    struct stat approved[MAX_IMAGES];
    size_t count;
    bool require_library;
    bool library_mapped;
    bool track_loader;
    bool library_present;
    bool other_startup_text;
    bool foreign_seen;
    uint64_t loader_begin, loader_end;
};

static enum mapping executable_maps(pid_t child, struct images *images, bool primary) {
    char path[64];
    snprintf(path, sizeof path, "/proc/%jd/maps", (intmax_t)child);
    FILE *maps = fopen(path, "re");
    if (!maps) return INCOMPLETE;
    char *row = NULL;
    size_t capacity = 0;
    bool observed = false;
    enum mapping result = CLEAN;
    while (getline(&row, &capacity, maps) >= 0) {
        char protection[5];
        unsigned dev_major, dev_minor;
        uint64_t ino;
        int offset = 0;
        if (sscanf(row, "%*s %4s %*s %x:%x %" SCNu64 " %n",
                   protection, &dev_major, &dev_minor, &ino, &offset) != 4 || !offset) {
            result = INCOMPLETE;
            break;
        }
        const bool loader_sample = images->track_loader && primary;
        const bool executable = protection[2] == 'x';
        if (!loader_sample && !executable) continue;
        size_t index = 0;
        for (; index < images->count; ++index) {
            const struct stat *identity = &images->approved[index];
            if (dev_major == major(identity->st_dev) && dev_minor == minor(identity->st_dev)
                && ino == identity->st_ino) break;
        }
        if (loader_sample && index == 1) images->library_present = true;
        if (!executable) continue;
        observed = true;
        if (ino == 0) {
            const char *name = row + offset;
            if (!strcmp(name, "[vdso]\n") || !strcmp(name, "[vsyscall]\n")) continue;
            result = INCOMPLETE;
            break;
        }
        if (index == images->count) {
            if (images->track_loader) images->foreign_seen = true;
            result = FOREIGN_IMAGE;
            continue;
        }
        if (primary && images->require_library && index == 1) images->library_mapped = true;
        if (loader_sample && index == 2) {
            /* Only the read-only executable segment of the pinned interpreter is evidence. */
            uint64_t begin, end;
            if (images->loader_end || strcmp(protection, "r-xp")
                || sscanf(row, "%" SCNx64 "-%" SCNx64, &begin, &end) != 2 || begin >= end) {
                images->other_startup_text = true;
            } else {
                images->loader_begin = begin;
                images->loader_end = end;
            }
        } else if (loader_sample && index != 0) {
            images->other_startup_text = true;
        }
    }
    if (ferror(maps) || !observed) result = INCOMPLETE;
    free(row);
    fclose(maps);
    return result;
}

enum loader_state { DISABLED, WAITING_DIAGNOSTIC, WRITING_DIAGNOSTIC, DIAGNOSTIC_WRITTEN, EXITING };

struct loader_trace {
    enum loader_state state;
    uint64_t written;
    bool capture;
    bool exit_seen;
    bool drained;
};

static void loader_entry(struct loader_trace *loader, const struct images *images,
                         const struct ptrace_syscall_info *call) {
    if (loader->state == DISABLED) return;
    const uint64_t ip = call->instruction_pointer;
    if (images->other_startup_text || images->library_present || ip < images->loader_begin
        || ip >= images->loader_end || loader->state == EXITING
        || loader->state == WRITING_DIAGNOSTIC) {
        loader->state = DISABLED;
    } else if ((call->entry.nr == SYS_write || call->entry.nr == SYS_writev)
               && call->entry.args[0] == STDERR_FILENO) {
        loader->state = loader->state == WAITING_DIAGNOSTIC ? WRITING_DIAGNOSTIC : DISABLED;
    } else if (call->entry.nr == SYS_exit || call->entry.nr == SYS_exit_group) {
        loader->state = loader->state == DIAGNOSTIC_WRITTEN && call->entry.args[0] == 127
            ? EXITING : DISABLED;
    }
}

static void loader_syscall_exit(struct loader_trace *loader, bool map_pending,
                                const struct ptrace_syscall_info *call) {
    if (loader->state == EXITING || (map_pending && !call->exit.is_error)) {
        loader->state = DISABLED;
    } else if (loader->state == WRITING_DIAGNOSTIC) {
        if (call->exit.is_error || call->exit.rval <= 0) loader->state = DISABLED;
        else {
            loader->written = (uint64_t)call->exit.rval;
            loader->state = DIAGNOSTIC_WRITTEN;
        }
    }
}

#endif
