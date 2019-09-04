#include "flight.h"

typedef struct {
    int numerator, denominator;
} Fraction;

static int compare(Fraction a, Fraction b) {
    return a.numerator * b.denominator - b.numerator * a.denominator;
}

static bool clip(int start, int end, int min, int max, Fraction *entry,
                 Fraction *exit) {
    if (start == end) {
        return min <= start && start <= max;
    }
    if (end < start) {
        return clip(-start, -end, -max, -min, entry, exit);
    }
    Fraction enter_axis = {min - start, end - start};
    Fraction leave_axis = {max - start, end - start};
    if (compare(enter_axis, *entry) > 0) {
        *entry = enter_axis;
    }
    if (compare(leave_axis, *exit) < 0) {
        *exit = leave_axis;
    }
    return compare(*entry, *exit) <= 0;
}

bool pf_intersects(int x0, int x1, int y0, int y1,
                   int left, int right, int top, int bottom) {
    Fraction entry = {0, 1};
    Fraction exit = {1, 1};
    return clip(x0, x1, left, right, &entry, &exit) &&
           clip(y0, y1, top, bottom, &entry, &exit);
}

uint32_t pf_mix(uint32_t value) {
    value ^= value >> 16;
    value *= UINT32_C(0x7feb352d);
    value ^= value >> 15;
    value *= UINT32_C(0x846ca68b);
    return value ^ (value >> 16);
}

bool pf_config_valid(PfConfig config) {
    return config.gravity >= 1 && config.gravity <= 4 &&
           config.gap >= 9 && config.gap <= 150 &&
           config.scroll >= 6 && config.scroll <= 8 &&
           config.mode >= PF_TRANSIT && config.mode <= PF_AVOID;
}

PfState pf_start(void) {
    return (PfState){.y = PF_START};
}

PfGate pf_gate(PfConfig config, unsigned chunk, unsigned phase) {
    uint32_t key = pf_mix(config.seed ^ ((chunk + 1) * UINT32_C(0x9e3779b9)));
    int wave = (int)((phase + (key >> 16)) % 32);
    if (wave > 16) {
        wave = 32 - wave;
    }
    return (PfGate){
        .x = PF_GATE_X - config.scroll * (int)phase,
        .center = 302 + (int)(key % 21) + wave,
        .cell = 350 + (int)((key >> 8) % 3) - 1,
    };
}

int pf_velocity(int velocity, int gravity, bool pulse) {
    int next = pulse ? PF_IMPULSE : velocity + gravity;
    return next > PF_MAX_SPEED ? PF_MAX_SPEED : next;
}

int pf_target(PfMode mode) {
    const int targets[] = {320, 356, 286};
    return targets[mode];
}

bool pf_policy(int estimate, int velocity, PfMode mode) {
    return velocity >= 0 && estimate >= pf_target(mode);
}

PfInterval pf_interval(int estimate, bool delayed) {
    int uncertainty = delayed ? 3 : 0;
    return (PfInterval){estimate - uncertainty, estimate + uncertainty};
}

bool pf_observe(PfConfig config, const PfState *state, PfSensor *sensor) {
    unsigned tick = state->tick;
    sensor->positions[tick % 3] = state->y;
    if (tick == 0) {
        sensor->last_pulse = pf_policy(state->y, 0, config.mode);
        return sensor->last_pulse;
    }
    unsigned observed = config.delayed && tick >= 2 ? tick - 1 : tick;
    int y = sensor->positions[observed % 3];
    int velocity = y - sensor->positions[(observed - 1) % 3];
    if (observed != tick) {
        /* The current velocity follows from the previous applied control. */
        velocity = pf_velocity(velocity, config.gravity, sensor->last_pulse);
        int noise = (int)(pf_mix(tick ^ UINT32_C(0xb9b33a8d)) % 7) - 3;
        y += velocity + noise;
    }
    sensor->last_pulse = pf_policy(y, velocity, config.mode);
    return sensor->last_pulse;
}

void pf_step(PfConfig config, PfState *state, bool pulse) {
    if (state->cause || state->tick >= PF_MAX_TICKS) {
        return;
    }
    unsigned phase = state->tick % PF_PERIOD;
    unsigned chunk = state->tick / PF_PERIOD;
    PfGate before = pf_gate(config, chunk, phase);
    PfGate after = pf_gate(config, chunk, phase + 1);
    int old_y = state->y;
    state->velocity = pf_velocity(state->velocity, config.gravity, pulse);
    state->y += state->velocity;
    ++state->tick;
    if (state->y <= PF_RADIUS || state->y >= PF_HEIGHT - PF_RADIUS) {
        state->cause = PF_HULL;
        return;
    }
    int x0 = PF_SHIP_X - before.x;
    int x1 = PF_SHIP_X - after.x;
    if (x1 >= -PF_RADIUS && x0 <= PF_GATE_WIDTH + PF_RADIUS) {
        int y0 = old_y - before.center;
        int y1 = state->y - after.center;
        int left = -PF_RADIUS;
        int right = PF_GATE_WIDTH + PF_RADIUS;
        if (pf_intersects(x0, x1, y0, y1, left, right,
                          -PF_HEIGHT, -config.gap + PF_RADIUS) ||
            pf_intersects(x0, x1, y0, y1, left, right,
                          config.gap - PF_RADIUS, PF_HEIGHT)) {
            state->cause = PF_GATE;
            return;
        }
        if (x0 <= right && x1 > right) {
            ++state->passes;
        }
        if (config.mode != PF_TRANSIT && !state->taken) {
            int cell_x = PF_GATE_WIDTH / 2;
            int reach_x = PF_CELL_X + PF_RADIUS;
            int reach_y = PF_CELL_Y + PF_RADIUS;
            if (pf_intersects(x0, x1, old_y, state->y,
                              cell_x - reach_x, cell_x + reach_x,
                              before.cell - reach_y, before.cell + reach_y)) {
                state->taken = true;
                ++state->cells;
            }
        }
    }
    if (phase + 1 == PF_PERIOD) {
        state->taken = false;
    }
}
