// For the checks that say "no tick is longer than ...": what a thread worked and waited for, in ms.
// The time the computer gave to other programs meanwhile is not in it, so a busy computer makes no check fail: neither while
// the thread worked, nor when it was woken and stood in line for a processor.
#pragma once
#include <fcntl.h>
#include <sys/resource.h>
#include <time.h>
#include <unistd.h>
#include <algorithm>
#include <chrono>
#include <cstdio>
#include <cstdlib>

struct Spent {
    std::chrono::steady_clock::time_point at = std::chrono::steady_clock::now();
    double worked = work();
    long slept = sleeps();
    double queued = in_line();
    static double work() { timespec t{}; clock_gettime(CLOCK_THREAD_CPUTIME_ID, &t); return t.tv_sec * 1e3 + t.tv_nsec / 1e6; }
    static long sleeps() { rusage r{}; getrusage(RUSAGE_THREAD, &r); return r.ru_nvcsw; }
    static double in_line() {  // how long this thread was ready and had no processor (schedstat: ns worked, ns in line, turns)
        thread_local const int f = open("/proc/thread-self/schedstat", O_RDONLY | O_CLOEXEC);
        char b[96];
        const ssize_t n = f < 0 ? -1 : pread(f, b, sizeof b - 1, 0);
        if (n <= 0) return 0;
        b[n] = 0;
        char* rest = b;
        strtoull(b, &rest, 10);
        return strtoull(rest, nullptr, 10) / 1e6;
    }
    double ms() const {  // the whole time without the one in line, as soon as the thread waited for anything
        const double all = std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - at).count(), own = work() - worked;
        return sleeps() == slept ? own : std::max(own, all - (in_line() - queued));
    }
    // A limit of time. The program goes on when it is not kept, and ends with LATE if nothing else failed: _in_time.py runs it
    // again then, twice at most.
    static constexpr int LATE = 3;
    static inline int late = 0;
    static void limit(bool ok, const char* what) {
        std::printf("  %s: %s\n", ok ? "ok" : "TOO LATE", what);
        std::fflush(stdout);
        late += !ok;
    }
    static int end(int failed) { return failed ? 1 : late ? LATE : 0; }
};
