#define _GNU_SOURCE
#include <sys/capability.h>
#include <sys/prctl.h>
#include <sys/resource.h>
#include <sys/stat.h>
#include <sys/types.h>
#include <sys/wait.h>
#include <seccomp.h>
#include <sched.h>
#include <dirent.h>
#include <errno.h>
#include <fcntl.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <unistd.h>
#include <grp.h>

#define VUID 24501
#define SUID 24502
static unsigned files;
static size_t bytes;
static void fail(const char *s) { perror(s); exit(125); }
static void ok(int n, const char *s) { if (n < 0) fail(s); }
static void caps(int keep_kill) {
    cap_t c = cap_init();
    if (!c) fail("cap_init");
    if (keep_kill) {
        cap_value_t k = CAP_KILL;
        ok(cap_set_flag(c, CAP_PERMITTED, 1, &k, CAP_SET), "permitted");
        ok(cap_set_flag(c, CAP_EFFECTIVE, 1, &k, CAP_SET), "effective");
    }
    ok(cap_set_proc(c), "cap_set_proc");
    ok(cap_free(c), "cap_free");
    ok(prctl(PR_CAP_AMBIENT, PR_CAP_AMBIENT_CLEAR_ALL, 0, 0, 0), "ambient");
}
/* No path following, special files, ownership or mode inheritance. */
static void copy_tree(int src, int dst) {
    DIR *d = fdopendir(dup(src));
    if (!d) fail("fdopendir");
    struct dirent *e;
    errno = 0;
    while ((e = readdir(d))) {
        if (!strcmp(e->d_name, ".") || !strcmp(e->d_name, "..")) continue;
        if (++files > 10000) { errno = EFBIG; fail("file limit"); }
        int in = openat(src, e->d_name, O_RDONLY|O_NOFOLLOW|O_NONBLOCK|O_CLOEXEC);
        ok(in, "source open");
        struct stat st;
        ok(fstat(in, &st), "source stat");
        if (S_ISDIR(st.st_mode)) {
            ok(mkdirat(dst, e->d_name, 0700), "mkdirat");
            int out = openat(dst, e->d_name, O_RDONLY|O_DIRECTORY|O_NOFOLLOW|O_CLOEXEC);
            ok(out, "directory open");
            copy_tree(in, out);
            ok(fchmod(out, 0555), "directory chmod");
            ok(close(out), "directory close");
        } else if (S_ISREG(st.st_mode) && st.st_nlink == 1) {
            int out = openat(dst, e->d_name, O_WRONLY|O_CREAT|O_EXCL|O_NOFOLLOW|O_CLOEXEC, 0600);
            ok(out, "destination open");
            char buf[65536];
            ssize_t n;
            while ((n = read(in, buf, sizeof(buf))) > 0) {
                bytes += (size_t)n;
                if (bytes > 100*1024*1024) { errno = EFBIG; fail("byte limit"); }
                ssize_t pos = 0;
                while (pos < n) {
                    ssize_t w = write(out, buf+pos, (size_t)(n-pos));
                    if (w <= 0) fail("copy write");
                    pos += w;
                }
            }
            ok((int)n, "copy read");
            ok(fchmod(out, (st.st_mode & 0111) ? 0555 : 0444), "file chmod");
            ok(close(out), "file close");
        } else { errno = EINVAL; fail("special/link input rejected"); }
        ok(close(in), "source close");
        errno = 0;
    }
    if (errno) fail("readdir");
    ok(closedir(d), "closedir");
}
static void sandbox(void) {
    ok(setgroups(0, NULL), "setgroups");
    ok(setresgid(SUID, SUID, SUID), "setresgid");
    ok(setresuid(SUID, SUID, SUID), "setresuid");
    caps(0);
    ok(prctl(PR_SET_NO_NEW_PRIVS, 1, 0, 0, 0), "no_new_privs");
    ok(prctl(PR_SET_DUMPABLE, 0, 0, 0, 0), "dumpable");
    struct rlimit p = {1024, 1024}, f = {150*1024*1024, 150*1024*1024}, core = {0, 0};
    ok(setrlimit(RLIMIT_NPROC, &p), "nproc");
    ok(setrlimit(RLIMIT_FSIZE, &f), "fsize");
    ok(setrlimit(RLIMIT_CORE, &core), "core");
    scmp_filter_ctx ctx = seccomp_init(SCMP_ACT_ALLOW);
    if (!ctx) fail("seccomp_init");
    const char *deny[] = {"unshare", "setns", "ptrace", "process_vm_readv", "process_vm_writev", "kcmp", "bpf", "perf_event_open", "mount", "umount2"};
    for (size_t i=0; i<sizeof(deny)/sizeof(deny[0]); i++) {
        int nr = seccomp_syscall_resolve_name(deny[i]);
        if (nr == __NR_SCMP_ERROR) { errno = ENOSYS; fail("syscall name"); }
        ok(seccomp_rule_add(ctx, SCMP_ACT_ERRNO(EPERM), nr, 0), "seccomp deny");
    }
    ok(seccomp_rule_add(ctx, SCMP_ACT_ERRNO(ENOSYS), SCMP_SYS(clone3), 0), "clone3");
    unsigned long flags[] = {CLONE_NEWUSER, CLONE_NEWPID, CLONE_NEWNS, CLONE_NEWNET, CLONE_NEWIPC, CLONE_NEWUTS, CLONE_NEWCGROUP};
    for (size_t i=0; i<sizeof(flags)/sizeof(flags[0]); i++)
        ok(seccomp_rule_add(ctx, SCMP_ACT_ERRNO(EPERM), SCMP_SYS(clone), 1,
            SCMP_A0(SCMP_CMP_MASKED_EQ, flags[i], flags[i])), "clone namespace");
    ok(seccomp_load(ctx), "seccomp_load");
    seccomp_release(ctx);
    ok(setsid(), "setsid");
}
/* Outputs become VUID:root, files 0640 and directories 0750 (request.py writes packet/);
 * links, special files and hard-linked files are refused. */
static void publish(int dir) {
    DIR *d = fdopendir(dir);
    if (!d) fail("publish fdopendir");
    struct dirent *e;
    errno = 0;
    while ((e = readdir(d))) {
        if (!strcmp(e->d_name, ".") || !strcmp(e->d_name, "..")) continue;
        int fd = openat(dirfd(d), e->d_name, O_RDONLY|O_NOFOLLOW|O_NONBLOCK|O_CLOEXEC);
        ok(fd, "publish file");
        struct stat st;
        ok(fstat(fd, &st), "publish stat");
        if (S_ISDIR(st.st_mode)) {
            ok(fchown(fd, VUID, 0), "publish group");
            ok(fchmod(fd, 0750), "publish mode");
            publish(fd);
        } else if (S_ISREG(st.st_mode) && st.st_nlink == 1) {
            ok(fchown(fd, VUID, 0), "publish group");
            ok(fchmod(fd, 0640), "publish mode");
            ok(close(fd), "publish close");
        } else { errno = EINVAL; fail("publish regular only"); }
        errno = 0;
    }
    if (errno) fail("publish readdir");
    ok(closedir(d), "publish closedir");
}
static double now(void) {
    struct timespec t;
    ok(clock_gettime(CLOCK_MONOTONIC, &t), "clock");
    return t.tv_sec + t.tv_nsec / 1e9;
}
/* Only direct children: each is alive or an unreaped zombie, so PID reuse
 * cannot target an unrelated process. Killing parents adopts all descendants. */
static void kill_children(void) {
    char path[100];
    snprintf(path, sizeof(path), "/proc/self/task/%ld/children", (long)getpid());
    FILE *f = fopen(path, "r");
    if (!f) fail("children open");
    long pid;
    while (fscanf(f, "%ld", &pid) == 1)
        if (kill((pid_t)pid, SIGKILL) && errno != ESRCH) fail("child kill");
    if (ferror(f)) fail("children read");
    ok(fclose(f), "children close");
}
static int supervise(int argc, char **argv) {
    if (argc < 6) { errno = EINVAL; fail("run seconds cwd statusfd argv"); }
    char *end;
    long seconds = strtol(argv[2], &end, 10);
    if (*end || seconds < 1 || seconds > 3600) { errno = EINVAL; fail("seconds"); }
    ok(prctl(PR_SET_CHILD_SUBREAPER, 1, 0, 0, 0), "subreaper");
    double deadline = now()+seconds;
    pid_t child = fork();
    ok(child, "fork");
    if (!child) {
        ok(close_range(3, ~0U, 0), "close inherited descriptors");
        sandbox();
        ok(chdir(argv[3]), "cwd");
        char *env[] = {"PATH=/usr/local/bin:/usr/bin:/bin", "HOME=/tmp", "LANG=C.UTF-8", "PYTHONDONTWRITEBYTECODE=1", NULL};
        execve(argv[5], &argv[5], env);
        fail("execve");
    }
    caps(1);
    int status = 0, reaped = 0, done = 0;
    while (!done && now() < deadline) {
        pid_t p = waitpid(child, &status, WNOHANG);
        ok(p, "wait leader");
        done = p == child;
        if (done) reaped++;
        else usleep(10000);
    }
    int rc = done ? (WIFEXITED(status) ? WEXITSTATUS(status) : 128+WTERMSIG(status)) : 124;
    deadline = now()+10;
    for (;;) {
        kill_children();
        pid_t p;
        while ((p = waitpid(-1, &status, WNOHANG)) > 0) reaped++;
        if (p < 0 && errno == ECHILD) break;
        if (p < 0) fail("wait descendants");
        if (now() > deadline) { errno = ETIMEDOUT; fail("cleanup incomplete; no reward"); }
        usleep(10000);
    }
    fprintf(stderr, "BROKER uid=%d euid=%d reaped=%d ECHILD=1 child_rc=%d\n", getuid(), geteuid(), reaped, rc);
    int statusfd = (int)strtol(argv[4], &end, 10);
    if (*end || statusfd < 3) { errno = EINVAL; fail("statusfd"); }
    if (dprintf(statusfd, "%d %d\n", rc, reaped) < 0) fail("status write");
    /* 0 means cleanup certified, independent of submitted program exit. */
    return 0;
}
int main(int argc, char **argv) {
    if (getuid()!=VUID || geteuid()!=VUID || getgid()!=VUID || getegid()!=VUID) { errno = EPERM; fail("verifier identity"); }
    ok(prctl(PR_SET_DUMPABLE, 0, 0, 0, 0), "broker dumpable");
    umask(077);
    if (argc == 2 && !strcmp(argv[1], "prepare")) {
        int logs = open("/logs/verifier", O_RDONLY|O_DIRECTORY|O_NOFOLLOW|O_CLOEXEC);
        ok(logs, "logs open");
        ok(fchown(logs, VUID, 0), "logs chown");
        ok(fchmod(logs, 0750), "logs chmod");
        ok(close(logs), "logs close");
        int src = open("/app/pydatalab", O_RDONLY|O_DIRECTORY|O_NOFOLLOW|O_CLOEXEC);
        ok(src, "collected source");
        ok(mkdir("/handoff/source", 0700), "snapshot mkdir");
        int dst = open("/handoff/source", O_RDONLY|O_DIRECTORY|O_NOFOLLOW|O_CLOEXEC);
        ok(dst, "snapshot open");
        copy_tree(src, dst);
        ok(fchmod(dst, 0555), "snapshot chmod");
        ok(close(src), "source close");
        ok(close(dst), "snapshot close");
        printf("PREPARED uid=%d euid=%d files=%u bytes=%zu\n", getuid(), geteuid(), files, bytes);
        return 0;
    }
    if (argc == 2 && !strcmp(argv[1], "publish")) {
        int logs = open("/logs/verifier", O_RDONLY|O_DIRECTORY|O_NOFOLLOW|O_CLOEXEC);
        ok(logs, "publish directory");
        publish(logs);
        return 0;
    }
    if (argc >= 2 && !strcmp(argv[1], "run")) return supervise(argc, argv);
    errno = EINVAL; fail("broker operation");
}
