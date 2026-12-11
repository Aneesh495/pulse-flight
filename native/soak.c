#include <errno.h>
#include <signal.h>
#include "soak.h"

#define SECOND UINT64_C(1000000000)

static volatile sig_atomic_t interrupted;

static void stop(int signal_number) {
    (void)signal_number;
    interrupted = 1;
}

static uint64_t nanoseconds(clockid_t clock_id) {
    struct timespec now;
    if (clock_gettime(clock_id, &now) != 0) {
        return 0;
    }
    return (uint64_t)now.tv_sec * SECOND + (uint64_t)now.tv_nsec;
}

static bool wait_until(uint64_t deadline, uint64_t *now) {
    while (!interrupted) {
        *now = nanoseconds(CLOCK_MONOTONIC);
        if (!*now) {
            return false;
        }
        if (*now >= deadline) {
            return true;
        }
        uint64_t remaining = deadline - *now;
        struct timespec delay = {
            (time_t)(remaining / SECOND), (long)(remaining % SECOND)
        };
        if (nanosleep(&delay, NULL) && errno != EINTR) {
            return false;
        }
    }
    return false;
}

bool pf_clock_open(PfClock *clock, const char *path) {
    clock->stream = fopen(path, "wbx");
    if (!clock->stream) {
        return false;
    }
    clock->start = nanoseconds(CLOCK_MONOTONIC);
    clock->wall_start = nanoseconds(CLOCK_REALTIME);
    signal(SIGTERM, stop);
    signal(SIGINT, stop);
    if (!clock->start || !clock->wall_start) {
        fclose(clock->stream);
        return false;
    }
    return true;
}

static void encode(unsigned char *out, uint64_t value) {
    for (int i = 0; i < 8; ++i) {
        out[i] = (unsigned char)(value >> (8 * i));
    }
}

static uint64_t deadline_for(const PfClock *clock, unsigned tick) {
    return clock->start + (uint64_t)tick * SECOND / PF_RATE;
}

bool pf_clock_wait(const PfClock *clock, unsigned tick) {
    uint64_t now;
    return wait_until(deadline_for(clock, tick), &now);
}

bool pf_clock_record(PfClock *clock, unsigned tick, bool pulse) {
    uint64_t deadline = deadline_for(clock, tick);
    clock->end = nanoseconds(CLOCK_MONOTONIC);
    if (clock->end < deadline) {
        return false;
    }
    clock->wall_end = nanoseconds(CLOCK_REALTIME);
    uint64_t late = clock->end - deadline;
    if (late > clock->max_late) {
        clock->max_late = late;
    }
    if (late >= SECOND / PF_RATE) {
        ++clock->overruns;
    }
    unsigned char bytes[17] = {0};
    encode(bytes, clock->end);
    encode(bytes + 8, clock->wall_end);
    bytes[16] = pulse ? 1 : 0;
    return clock->wall_end && fwrite(bytes, sizeof bytes, 1, clock->stream) == 1;
}

bool pf_clock_close(PfClock *clock) {
    return fclose(clock->stream) == 0;
}
