#ifndef PULSE_SOAK_H
#define PULSE_SOAK_H

#include <stdio.h>
#include <time.h>
#include "flight.h"

typedef struct {
    FILE *stream;
    uint64_t start, wall_start, end, wall_end, max_late;
    unsigned overruns;
} PfClock;

bool pf_clock_open(PfClock *clock, const char *path);
bool pf_clock_step(PfClock *clock, unsigned tick, bool pulse);
bool pf_clock_close(PfClock *clock);

#endif
