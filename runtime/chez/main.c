#include <limits.h>
#include <signal.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include "scheme.h"
#include <sys/resource.h>
#include <unistd.h>
#include <zlib.h>
#if defined(__APPLE__)
#include <mach-o/dyld.h>
#include <sys/sysctl.h>
#endif

extern const char tody_boot_start[];
extern const char tody_boot_end[];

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

static volatile sig_atomic_t tody_stop = 0;
static struct sigaction chez_interrupt;

static void default_signals(void) {
    struct sigaction sa;
    memset(&sa, 0, sizeof sa);
    sa.sa_handler = SIG_DFL;
    sigemptyset(&sa.sa_mask);
    sigaction(SIGINT, &sa, &chez_interrupt);
    sigaction(SIGQUIT, &sa, NULL);
}

static int tody_stop_signal(void) { return tody_stop; }

static void on_stop_signal(int sig, siginfo_t *info, void *context) {
    if (tody_stop) _exit(128 + sig);
    tody_stop = sig;
    chez_interrupt.sa_sigaction(SIGINT, info, context);
}

static void tody_watch_stop_signals(void) {
    struct sigaction sa;
    memset(&sa, 0, sizeof sa);
    sa.sa_sigaction = on_stop_signal;
    sigemptyset(&sa.sa_mask);
    sa.sa_flags = SA_SIGINFO;
    sigaction(SIGINT, &sa, NULL);
    sigaction(SIGTERM, &sa, NULL);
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
    raise_fd_limit();
    Sscheme_init(0);
    Sregister_boot_file_bytes("app.boot", (void *)tody_boot_start,
                              tody_boot_end - tody_boot_start);
    Sbuild_heap(0, 0);
    Sforeign_symbol("tody_watch_stop_signals", (void *)tody_watch_stop_signals);
    Sforeign_symbol("tody_stop_signal", (void *)tody_stop_signal);
    Sforeign_symbol("tody_gzip_compress", (void *)tody_gzip_compress);
    Sforeign_symbol("tody_gzip_decompress", (void *)tody_gzip_decompress);
    default_signals();
    int rc = Sscheme_start(argc, argv);
    Sscheme_deinit();
    return rc;
}
