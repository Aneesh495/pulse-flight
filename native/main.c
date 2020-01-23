#include <errno.h>
#include <inttypes.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "flight.h"
#include "soak.h"

typedef struct {
    bool success;
    PfState state;
    uint32_t digest;
    PfClock clock;
} Result;

static const char *modes[] = {"transit", "collect", "avoid"};
static const char *causes[] = {"alive", "hull", "gate"};

static bool number(const char *text, uint32_t max, uint32_t *out) {
    if (*text < '0' || *text > '9') {
        return false;
    }
    char *end;
    errno = 0;
    unsigned long value = strtoul(text, &end, 10);
    if (errno || *end || value > max) {
        return false;
    }
    *out = (uint32_t)value;
    return true;
}

static uint32_t step_digest(uint32_t hash, PfState state, bool pulse) {
    uint32_t values[] = {
        state.tick, (uint32_t)state.y, (uint32_t)state.velocity,
        state.passes, state.cells, (uint32_t)state.cause, (uint32_t)pulse
    };
    for (size_t i = 0; i < sizeof values / sizeof *values; ++i) {
        hash = (hash ^ values[i]) * UINT32_C(16777619);
    }
    return hash;
}

static Result fly(PfConfig config, unsigned ticks, const char *path, bool realtime) {
    Result result = {.success = true, .state = pf_start(), .digest = UINT32_C(2166136261)};
    FILE *stream = NULL;
    if (path && realtime && !pf_clock_open(&result.clock, path)) {
        result.success = false;
        return result;
    }
    if (path && !realtime) {
        stream = fopen(path, "wbx");
        if (!stream) {
            result.success = false;
            return result;
        }
    }
    PfSensor sensor = {0};
    for (unsigned tick = 0; tick < ticks && result.state.cause == PF_ALIVE; ++tick) {
        bool pulse = pf_observe(config, &result.state, &sensor);
        if ((realtime && !pf_clock_wait(&result.clock, tick + 1)) ||
            (stream && fputc(pulse ? '1' : '0', stream) == EOF)) {
            result.success = false;
            break;
        }
        pf_step(config, &result.state, pulse);
        result.digest = step_digest(result.digest, result.state, pulse);
        if (realtime && !pf_clock_record(&result.clock, tick + 1, pulse)) {
            result.success = false;
            break;
        }
    }
    if (stream && fclose(stream)) {
        result.success = false;
    }
    if (realtime && !pf_clock_close(&result.clock)) {
        result.success = false;
    }
    return result;
}

static void print(PfConfig config, unsigned requested, Result result) {
    PfState state = result.state;
    printf("{\"seed\":%" PRIu32 ",\"gravity\":%d,\"gap\":%d,\"scroll\":%d,"
           "\"mode\":\"%s\",\"sensor\":\"%s\",\"requested\":%u,\"ticks\":%u,"
           "\"passes\":%u,\"cells\":%u,\"y\":%d,\"velocity\":%d,"
           "\"cause\":\"%s\",\"digest\":\"%08" PRIx32 "\",\"io_ok\":%s,"
           "\"monotonic_start_ns\":%" PRIu64 ",\"monotonic_end_ns\":%" PRIu64 ","
           "\"wall_start_ns\":%" PRIu64 ",\"wall_end_ns\":%" PRIu64 ","
           "\"max_late_ns\":%" PRIu64 ",\"overruns\":%u}\n",
           config.seed, config.gravity, config.gap, config.scroll, modes[config.mode],
           config.delayed ? "delayed" : "exact", requested, state.tick, state.passes,
           state.cells, state.y, state.velocity, causes[state.cause], result.digest,
           result.success ? "true" : "false", result.clock.start, result.clock.end,
           result.clock.wall_start, result.clock.wall_end, result.clock.max_late,
           result.clock.overruns);
}

static int arena(const char *count_arg, const char *ticks_arg) {
    uint32_t count, ticks;
    if (!number(count_arg, 50000, &count) || !count ||
        !number(ticks_arg, 10000, &ticks) || !ticks) {
        return 2;
    }
    for (uint32_t i = 0; i < count; ++i) {
        bool shifted = i >= count / 2;
        PfConfig config = {
            .seed = shifted ? pf_mix(i ^ UINT32_C(0x40c2d135)) : i,
            .gravity = shifted ? 3 : 2,
            .gap = shifted ? 110 + (int)(i % 19) : 114,
            .scroll = shifted ? 6 + (int)((i / 3) % 3) : 7,
            .mode = (PfMode)(i % 3),
            .delayed = (i / 3) % 2 != 0
        };
        print(config, ticks, fly(config, ticks, NULL, false));
    }
    return fflush(stdout) == 0 ? 0 : 3;
}

static bool parse_config(char **args, PfConfig *config, uint32_t *ticks) {
    uint32_t values[5];
    uint32_t limits[] = {UINT32_MAX, PF_MAX_TICKS, 4, 150, 8};
    for (int i = 0; i < 5; ++i) {
        if (!number(args[i], limits[i], &values[i])) {
            return false;
        }
    }
    *ticks = values[1];
    *config = (PfConfig){
        .seed = values[0], .gravity = (int)values[2],
        .gap = (int)values[3], .scroll = (int)values[4], .mode = PF_TRANSIT
    };
    while (config->mode <= PF_AVOID && strcmp(modes[config->mode], args[5])) {
        ++config->mode;
    }
    if (!strcmp(args[6], "delayed")) {
        config->delayed = true;
    } else if (strcmp(args[6], "exact")) {
        return false;
    }
    return *ticks && pf_config_valid(*config);
}

int main(int argc, char **argv) {
    if (argc == 4 && !strcmp(argv[1], "arena")) {
        return arena(argv[2], argv[3]);
    }
    bool realtime = argc == 10 && !strcmp(argv[1], "soak");
    bool run = (argc == 9 || argc == 10) && !strcmp(argv[1], "run");
    uint32_t ticks;
    PfConfig config;
    if (!(realtime || run) || !parse_config(argv + 2, &config, &ticks)) {
        fputs("Usage: pulse-flight run seed ticks gravity half_gap scroll "
              "transit|collect|avoid exact|delayed [trace]\n"
              "       pulse-flight soak seed ticks gravity half_gap scroll "
              "transit|collect|avoid exact|delayed timing-file\n"
              "       pulse-flight arena count ticks_per_seed\n", stderr);
        return 2;
    }
    Result result = fly(config, ticks, argc == 10 ? argv[9] : NULL, realtime);
    print(config, ticks, result);
    if (!result.success || fflush(stdout)) {
        return 3;
    }
    return result.state.cause || result.clock.overruns ? 1 : 0;
}
