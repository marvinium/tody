#include <errno.h>
#include <limits.h>
#include <pthread.h>
#include <signal.h>
#include <spawn.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "scheme.h"
#include <sys/resource.h>
#include <sys/wait.h>
#include <unistd.h>
#include <zlib.h>
#if defined(__APPLE__)
#include <mach-o/dyld.h>
#include <sys/sysctl.h>
#endif

extern const char tody_boot_start[];
extern const char tody_boot_end[];
extern char **environ;

static void set_exe_path(void) {
    char buf[PATH_MAX];
#if defined(__APPLE__)
    uint32_t size = sizeof buf;
    char resolved[PATH_MAX];
    if (_NSGetExecutablePath(buf, &size) == 0 && realpath(buf, resolved) != NULL)
        setenv("TODY_EXE", resolved, 1);
#else
    ssize_t n = readlink("/proc/self/exe", buf, sizeof buf - 1);
    if (n > 0) {
        buf[n] = '\0';
        setenv("TODY_EXE", buf, 1);
    }
#endif
}

static void raise_fd_limit(void) {
    struct rlimit lim;
    if (getrlimit(RLIMIT_NOFILE, &lim) != 0) return;
    rlim_t want = lim.rlim_max;
#if defined(__APPLE__)
    int per_proc = 0;
    size_t size = sizeof per_proc;
    if (sysctlbyname("kern.maxfilesperproc", &per_proc, &size, NULL, 0) == 0 && per_proc > 0 &&
        (rlim_t)per_proc < want)
        want = (rlim_t)per_proc;
#endif
    if (want <= lim.rlim_cur) return;
    lim.rlim_cur = want;
    setrlimit(RLIMIT_NOFILE, &lim);
}

enum { NO_CHILD = 0, CHILD_STARTING = -1 };

static volatile sig_atomic_t tody_stop = 0;
static volatile sig_atomic_t tody_child = NO_CHILD;
static volatile sig_atomic_t term_held = 0;
static volatile sig_atomic_t term_passed_on = 0;
static volatile sig_atomic_t parent_may_repeat_term = 0;
static sigset_t mask_before_fork;
static struct sigaction chez_interrupt;

static void exchange_pids_with_tody_programs(void) {
    const char *published = getenv("TODY_PARENT_PID");
    char pid[24];
    snprintf(pid, sizeof pid, "%d", (int)getppid());
    parent_may_repeat_term = getppid() > 1 && published != NULL && strcmp(published, pid) == 0;
    snprintf(pid, sizeof pid, "%d", (int)getpid());
    setenv("TODY_PARENT_PID", pid, 1);
}

static void default_signals(void) {
    struct sigaction sa;
    memset(&sa, 0, sizeof sa);
    sa.sa_handler = SIG_DFL;
    sigemptyset(&sa.sa_mask);
    sigaction(SIGINT, &sa, &chez_interrupt);
    sigaction(SIGQUIT, &sa, NULL);
    sigaction(SIGCHLD, &sa, NULL);
}

static int tody_stop_signal(void) { return tody_stop; }

static void pass_held_term_on(void) {
    if (!term_held || term_passed_on || tody_child <= 0) return;
    int saved_errno = errno;
    term_passed_on = 1;
    kill(tody_child, SIGTERM);
    errno = saved_errno;
}

static void hold_term_during_fork(void) {
    sigset_t term;
    sigemptyset(&term);
    sigaddset(&term, SIGTERM);
    sigprocmask(SIG_BLOCK, &term, &mask_before_fork);
}

static void release_term_in_parent(void) { sigprocmask(SIG_SETMASK, &mask_before_fork, NULL); }

static void release_term_in_child(void) {
    if (tody_child == CHILD_STARTING) signal(SIGTERM, SIG_DFL);
    sigprocmask(SIG_SETMASK, &mask_before_fork, NULL);
}

static void on_stop_signal(int sig, siginfo_t *info, void *context) {
    if (tody_stop == SIGTERM && sig == SIGTERM && parent_may_repeat_term) {
        parent_may_repeat_term = 0;
        return;
    }
    if (tody_stop) _exit(128 + sig);
    tody_stop = sig;
    if (sig == SIGTERM && tody_child != NO_CHILD) {
        term_held = 1;
        pass_held_term_on();
    } else {
        chez_interrupt.sa_sigaction(SIGINT, info, context);
    }
}

static void tody_watch_child(int pid) {
    tody_child = pid;
    pass_held_term_on();
    if (pid == NO_CHILD && term_held) {
        term_held = 0;
        chez_interrupt.sa_sigaction(SIGINT, NULL, NULL);
    }
}

static int tody_wait_was_interrupted(void) {
    siginfo_t info;
    return waitid(P_PID, (id_t)tody_child, &info, WEXITED | WNOWAIT) == -1 && errno == EINTR;
}

static int tody_child_ended_after_term(void) {
    siginfo_t info;
    info.si_pid = 0;
    return term_passed_on && waitid(P_PID, (id_t)tody_child, &info, WEXITED | WNOWAIT | WNOHANG) == 0 &&
           info.si_pid != 0;
}

static int spawn_shell(pid_t *pid, const char *cmd) {
    char *const argv[] = {"sh", "-c", "--", (char *)cmd, NULL};
    posix_spawnattr_t attr;
    sigset_t defaults;
    sigemptyset(&defaults);
    sigaddset(&defaults, SIGINT);
    sigaddset(&defaults, SIGQUIT);
    int error = posix_spawnattr_init(&attr);
    if (error) return error;
    posix_spawnattr_setsigdefault(&attr, &defaults);
    posix_spawnattr_setflags(&attr, POSIX_SPAWN_SETSIGDEF);
    error = posix_spawn(pid, "/bin/sh", NULL, &attr, argv, environ);
    posix_spawnattr_destroy(&attr);
    return error;
}

static const char *tody_run(const char *cmd, int *code) {
    struct sigaction ignore, old_int, old_quit;
    memset(&ignore, 0, sizeof ignore);
    ignore.sa_handler = SIG_IGN;
    sigemptyset(&ignore.sa_mask);
    sigaction(SIGINT, &ignore, &old_int);
    sigaction(SIGQUIT, &ignore, &old_quit);
    tody_watch_child(CHILD_STARTING);
    pid_t pid = 0;
    int error = tody_stop ? 0 : spawn_shell(&pid, cmd);
    int started = !error && pid > 0;
    if (started) {
        tody_watch_child(pid);
        while (tody_wait_was_interrupted()) continue;
    }
    tody_watch_child(NO_CHILD);
    int status = 0;
    if (started && waitpid(pid, &status, 0) == -1) error = errno;
    sigaction(SIGINT, &old_int, NULL);
    sigaction(SIGQUIT, &old_quit, NULL);
    *code = WIFSIGNALED(status) ? -WTERMSIG(status) : WEXITSTATUS(status);
    return error ? strerror(error) : NULL;
}

static void tody_watch_stop_signals(void) {
    struct sigaction sa;
    memset(&sa, 0, sizeof sa);
    sa.sa_sigaction = on_stop_signal;
    sigemptyset(&sa.sa_mask);
    sa.sa_flags = SA_SIGINFO;
    sigaction(SIGINT, &sa, NULL);
    sigaction(SIGTERM, &sa, NULL);
    pthread_atfork(hold_term_during_fork, release_term_in_parent, release_term_in_child);
}

static int64_t tody_gzip_compress(const unsigned char *in, int64_t n, unsigned char *out, int64_t cap) {
    z_stream s;
    memset(&s, 0, sizeof s);
    if (deflateInit2(&s, Z_DEFAULT_COMPRESSION, Z_DEFLATED, 31, 8, Z_DEFAULT_STRATEGY) != Z_OK) return -1;
    s.next_in = (Bytef *)in;
    s.avail_in = (uInt)n;
    s.next_out = out;
    s.avail_out = (uInt)cap;
    int rc = deflate(&s, Z_FINISH);
    int64_t len = (int64_t)s.total_out;
    deflateEnd(&s);
    return rc == Z_STREAM_END ? len : -2;
}

static int64_t tody_gzip_decompress(const unsigned char *in, int64_t n, unsigned char *out, int64_t cap) {
    z_stream s;
    memset(&s, 0, sizeof s);
    if (inflateInit2(&s, 31) != Z_OK) return -1;
    s.next_in = (Bytef *)in;
    s.avail_in = (uInt)n;
    s.next_out = out;
    s.avail_out = (uInt)cap;
    int64_t result;
    for (;;) {
        int rc = inflate(&s, Z_FINISH);
        if (rc == Z_STREAM_END && s.avail_in > 0) {
            inflateReset(&s);
            continue;
        }
        if (rc == Z_STREAM_END) result = (int64_t)(s.next_out - out);
        else if (s.avail_out == 0) result = -2;
        else result = -1;
        break;
    }
    inflateEnd(&s);
    return result;
}

int main(int argc, const char *argv[]) {
    setenv("TODY_BOOT_EMBEDDED", "1", 1);
    setenv("TODY_ARGV0", argv[0], 1);
    set_exe_path();
    exchange_pids_with_tody_programs();
    raise_fd_limit();
    Sscheme_init(0);
    Sregister_boot_file_bytes("app.boot", (void *)tody_boot_start,
                              tody_boot_end - tody_boot_start);
    Sbuild_heap(0, 0);
    Sforeign_symbol("tody_watch_stop_signals", (void *)tody_watch_stop_signals);
    Sforeign_symbol("tody_stop_signal", (void *)tody_stop_signal);
    Sforeign_symbol("tody_run", (void *)tody_run);
    Sforeign_symbol("tody_watch_child", (void *)tody_watch_child);
    Sforeign_symbol("tody_wait_was_interrupted", (void *)tody_wait_was_interrupted);
    Sforeign_symbol("tody_child_ended_after_term", (void *)tody_child_ended_after_term);
    Sforeign_symbol("tody_gzip_compress", (void *)tody_gzip_compress);
    Sforeign_symbol("tody_gzip_decompress", (void *)tody_gzip_decompress);
    default_signals();
    int rc = Sscheme_start(argc, argv);
    Sscheme_deinit();
    return rc;
}
