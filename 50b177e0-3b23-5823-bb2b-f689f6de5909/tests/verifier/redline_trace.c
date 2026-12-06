#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <inttypes.h>
#include <limits.h>
#include <sched.h>
#include <signal.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/prctl.h>
#include <sys/ptrace.h>
#include <sys/stat.h>
#include <sys/syscall.h>
#include <sys/wait.h>
#include <unistd.h>
#include <linux/ptrace.h>

#include "redline_maps.h"

enum { MAX_TASKS = 32 };
enum task_state { EMPTY, AWAITING_STOP, EARLY_STOP, TRACING };

struct task {
    pid_t pid;
    enum task_state state;
    bool map_pending;
};

struct observation {
    pid_t primary;
    bool exec_seen;
    bool foreign_image;
    bool helper_process;
    struct loader_trace loader;
    struct task tasks[MAX_TASKS];
};

static const unsigned long options = PTRACE_O_EXITKILL | PTRACE_O_TRACESYSGOOD | PTRACE_O_TRACEEXEC
    | PTRACE_O_TRACEFORK | PTRACE_O_TRACEVFORK | PTRACE_O_TRACECLONE;

static bool process_leader(pid_t pid) {
    char path[64];
    snprintf(path, sizeof path, "/proc/%jd/status", (intmax_t)pid);
    FILE *status = fopen(path, "re");
    if (!status) return false;
    char line[256];
    unsigned group = 0;
    while (fgets(line, sizeof line, status)) {
        if (sscanf(line, "Tgid: %u", &group) == 1) break;
    }
    fclose(status);
    return group == (unsigned)pid;
}

static pid_t wait_for(pid_t child, int *status) {
    pid_t waited;
    do { waited = waitpid(child, status, __WALL); } while (waited < 0 && errno == EINTR);
    return waited;
}

static bool map_operation(const struct ptrace_syscall_info *call) {
    switch (call->entry.nr) {
        case SYS_mmap:
        case SYS_mprotect:
#ifdef SYS_pkey_mprotect
        case SYS_pkey_mprotect:
#endif
            return (call->entry.args[2] & PROT_EXEC) != 0;
        case SYS_mremap:
#ifdef SYS_shmat
        case SYS_shmat:
#endif
            return true;
        default:
            return false;
    }
}

static struct task *task_slot(struct observation *run, pid_t pid) {
    struct task *empty = NULL;
    for (size_t i = 0; i < MAX_TASKS; ++i) {
        struct task *slot = &run->tasks[i];
        if (slot->state != EMPTY && slot->pid == pid) return slot;
        if (slot->state == EMPTY && !empty) empty = slot;
    }
    return empty;
}

static bool sample(struct observation *run, struct images *images, pid_t pid) {
    enum mapping map = executable_maps(pid, images, pid == run->primary);
    run->foreign_image |= map == FOREIGN_IMAGE || images->foreign_seen;
    return map != INCOMPLETE;
}

static bool resume_task(pid_t pid, int signal) {
    return ptrace(PTRACE_SYSCALL, pid, NULL, (unsigned long)signal) == 0;
}

static bool start_helper(struct observation *run, struct images *images, struct task *task) {
    task->state = TRACING;
    return process_leader(task->pid) && ptrace(PTRACE_SETOPTIONS, task->pid, NULL, options) == 0
        && sample(run, images, task->pid) && resume_task(task->pid, 0);
}

static bool register_helper(struct observation *run, struct images *images, pid_t parent) {
    unsigned long pid;
    if (ptrace(PTRACE_GETEVENTMSG, parent, NULL, &pid) < 0 || !pid || pid > INT_MAX) return false;
    struct task *task = task_slot(run, (pid_t)pid);
    if (!task) return false;
    run->helper_process = true;
    if (task->state == EARLY_STOP) return start_helper(run, images, task);
    if (task->state != EMPTY) return false;
    *task = (struct task){.pid = (pid_t)pid, .state = AWAITING_STOP};
    return true;
}

static bool observed_spawn_form(const struct ptrace_syscall_info *call) {
#ifdef SYS_clone3
    if (call->entry.nr == SYS_clone3) return false;
#endif
    if (call->entry.nr != SYS_clone) return true;
    unsigned long flags = call->entry.args[0];
    return !(flags & (CLONE_UNTRACED | CLONE_THREAD)) && (!(flags & CLONE_VM) || (flags & CLONE_VFORK));
}

static bool observe(struct observation *run, struct images *images) {
    pid_t primary = run->primary;
    int status;
    if (wait_for(primary, &status) != primary || !WIFSTOPPED(status) || WSTOPSIG(status) != SIGSTOP)
        return false;
    if (ptrace(PTRACE_SETOPTIONS, primary, NULL, options) < 0 || !resume_task(primary, 0)) return false;
    run->tasks[0] = (struct task){.pid = primary, .state = TRACING};
    for (;;) {
        pid_t child = wait_for(-1, &status);
        if (child < 0) {
            if (errno != ECHILD) return false;
            for (size_t i = 0; i < MAX_TASKS; ++i) if (run->tasks[i].state != EMPTY) return false;
            run->loader.drained = true;
            return !run->loader.exit_seen && run->exec_seen
                && (!images->require_library || images->library_mapped);
        }
        struct task *task = task_slot(run, child);
        if (!task) return false;
        if (task->state != TRACING) {
            if (!WIFSTOPPED(status) || (unsigned)status >> 16 || WSTOPSIG(status) != SIGSTOP) return false;
            if (task->state == AWAITING_STOP) {
                if (!start_helper(run, images, task)) return false;
            } else if (task->state == EMPTY) {
                /* A helper's first stop can arrive before its parent's birth event. */
                *task = (struct task){.pid = child, .state = EARLY_STOP};
            } else return false;
            continue;
        }
        if (WIFEXITED(status)) {
            if (WEXITSTATUS(status) != 0) {
                if (!run->loader.capture || child != primary || WEXITSTATUS(status) != 127) return false;
                run->loader.exit_seen = true;
            }
            task->state = EMPTY;
            continue;
        }
        if (!WIFSTOPPED(status)) return false;
        switch ((unsigned int)status >> 16) {
            case PTRACE_EVENT_EXEC:
                if (child != primary || run->exec_seen) run->helper_process = true;
                if (child == primary && run->loader.capture && !run->exec_seen)
                    run->loader.state = WAITING_DIAGNOSTIC;
                else run->loader.state = DISABLED;
                if (child == primary) run->exec_seen = true;
                task->map_pending = false;
                if (!sample(run, images, child) || !resume_task(child, 0)) return false;
                continue;
            case PTRACE_EVENT_FORK:
            case PTRACE_EVENT_VFORK:
            case PTRACE_EVENT_CLONE:
                if (!register_helper(run, images, child) || !resume_task(child, 0)) return false;
                continue;
            case 0:
                break;
            default:
                return false;
        }
        if ((unsigned int)WSTOPSIG(status) != (SIGTRAP | 0x80)) {
            if (child == primary) run->loader.state = DISABLED;
            if (!resume_task(child, WSTOPSIG(status))) return false;
            continue;
        }
        struct ptrace_syscall_info call = {0};
        const long amount = ptrace(PTRACE_GET_SYSCALL_INFO, child, sizeof call, &call);
        switch (call.op) {
            case PTRACE_SYSCALL_INFO_ENTRY:
                if (amount < (long)(offsetof(struct ptrace_syscall_info, entry.args)
                                    + sizeof call.entry.args) || !observed_spawn_form(&call)) return false;
                if (child == primary) loader_entry(&run->loader, images, &call);
                task->map_pending = run->exec_seen && map_operation(&call);
                break;
            case PTRACE_SYSCALL_INFO_EXIT:
                if (amount < (long)(offsetof(struct ptrace_syscall_info, exit.is_error)
                                     + sizeof call.exit.is_error)) return false;
                if (child == primary) loader_syscall_exit(&run->loader, task->map_pending, &call);
                if (task->map_pending && !call.exit.is_error && !sample(run, images, child)) return false;
                task->map_pending = false;
                break;
            default:
                return false;
        }
        if (!resume_task(child, 0)) return false;
    }
}

static void start_child(char *const argv[], int diagnostic) {
    int nullfd = open("/dev/null", O_RDWR | O_CLOEXEC);
    if (nullfd < 3 || dup2(nullfd, STDIN_FILENO) < 0 || dup2(nullfd, STDOUT_FILENO) < 0
        || dup2(diagnostic >= 0 ? diagnostic : nullfd, STDERR_FILENO) < 0 || close(nullfd) != 0
        || ptrace(PTRACE_TRACEME, 0, NULL, NULL) < 0 || raise(SIGSTOP) != 0) _exit(125);
    execv(argv[0], argv);
    _exit(126);
}

static void loader_record(const struct observation *run, const struct images *images,
                          int fd, const char *expected) {
    char body[512], extra;
    const size_t length = strlen(expected);
    const bool attributed = run->exec_seen && run->loader.exit_seen && run->loader.state == EXITING;
    bool diagnostic = false;
    if (run->loader.drained && attributed && run->loader.written == length) {
        const ssize_t count = TEMP_FAILURE_RETRY(read(fd, body, sizeof body));
        diagnostic = count == (ssize_t)length && !memcmp(body, expected, length)
            && TEMP_FAILURE_RETRY(read(fd, &extra, 1)) == 0;
    }
    printf("loader-terminal-v1 %d %d %d %d %d %d\n", run->loader.drained, attributed,
           diagnostic, images->library_present, run->foreign_image, run->helper_process);
}

int main(int argc, char **argv) {
    if (argc < 6 || (strcmp(argv[1], "shared") && strcmp(argv[1], "static"))) return 2;
    struct images images = {.require_library = !strcmp(argv[1], "shared")};
    int separator = 2;
    for (; separator < argc && strcmp(argv[separator], "--") &&
           strcmp(argv[separator], "--missing-object"); ++separator) {
        if (images.count == MAX_IMAGES || stat(argv[separator], &images.approved[images.count]) != 0
            || !S_ISREG(images.approved[images.count].st_mode)) return 2;
        ++images.count;
    }
    const char *missing = NULL;
    if (separator < argc && !strcmp(argv[separator], "--missing-object")) {
        if (!images.require_library || images.count != 5 || separator + 2 >= argc
            || strcmp(argv[separator + 2], "--")) return 2;
        missing = argv[separator + 1];
        images.track_loader = true;
        separator += 2;
    }
    if (separator + 1 >= argc || images.count < (images.require_library ? 4U : 3U)
        || strcmp(argv[2], argv[separator + 1]) || prctl(PR_SET_DUMPABLE, 0, 0, 0, 0) != 0) return 2;
    char expected[512];
    int diagnostic[2] = {-1, -1};
    if (missing) {
        int length = snprintf(expected, sizeof expected,
            "%s: error while loading shared libraries: %s: cannot open shared object file: No such file or directory\n",
            argv[separator + 1], missing);
        if (length < 1 || (size_t)length >= sizeof expected
            || pipe2(diagnostic, O_CLOEXEC | O_NONBLOCK) != 0) return 2;
    }
    pid_t child = fork();
    if (child < 0) return 2;
    if (child == 0) start_child(&argv[separator + 1], diagnostic[1]);
    if (missing) close(diagnostic[1]);
    struct observation run = {.primary = child, .loader.capture = missing != NULL};
    if (!observe(&run, &images)) {
        int status;
        if (waitpid(child, &status, WNOHANG) == 0) {
            kill(child, SIGKILL);
            wait_for(child, &status);
        }
        if (missing) loader_record(&run, &images, diagnostic[0], expected);
        else puts("incomplete");
        return 2;
    }
    static const char *const labels[2][2] = {
        {"complete", "complete-with-helper-process"},
        {"foreign-executable-image", "complete-with-foreign-image-and-helper"},
    };
    puts(labels[run.foreign_image][run.helper_process]);
    return 0;
}
