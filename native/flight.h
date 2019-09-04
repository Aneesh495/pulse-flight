#ifndef PULSE_FLIGHT_H
#define PULSE_FLIGHT_H

#include <stdbool.h>
#include <stdint.h>

enum {
    PF_HEIGHT = 640, PF_WIDTH = 960, PF_RATE = 30, PF_PERIOD = 128,
    PF_SHIP_X = 144, PF_RADIUS = 8, PF_GATE_X = 704, PF_GATE_WIDTH = 52,
    PF_CELL_X = 12, PF_CELL_Y = 25, PF_START = 310, PF_IMPULSE = -12,
    PF_MAX_SPEED = 16, PF_MAX_TICKS = 4000000
};

typedef enum { PF_TRANSIT, PF_COLLECT, PF_AVOID } PfMode;
typedef enum { PF_ALIVE, PF_HULL, PF_GATE } PfCause;

typedef struct {
    uint32_t seed;
    int gravity, gap, scroll;
    PfMode mode;
    bool delayed;
} PfConfig;

typedef struct {
    int x, center, cell;
} PfGate;

typedef struct {
    unsigned tick, passes, cells;
    int y, velocity;
    bool taken;
    PfCause cause;
} PfState;

typedef struct {
    int low, high;
} PfInterval;

typedef struct {
    int positions[3];
    bool last_pulse;
} PfSensor;

uint32_t pf_mix(uint32_t value);
bool pf_config_valid(PfConfig config);
PfState pf_start(void);
PfGate pf_gate(PfConfig config, unsigned chunk, unsigned phase);
bool pf_intersects(int x0, int x1, int y0, int y1,
                   int left, int right, int top, int bottom);
int pf_velocity(int velocity, int gravity, bool pulse);
int pf_target(PfMode mode);
bool pf_policy(int estimate, int velocity, PfMode mode);
PfInterval pf_interval(int estimate, bool delayed);
void pf_step(PfConfig config, PfState *state, bool pulse);
bool pf_observe(PfConfig config, const PfState *state, PfSensor *sensor);

#endif
