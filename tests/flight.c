#include <assert.h>
#include <stdio.h>
#include "flight.h"

static bool lattice_oracle(int x0, int x1, int y0, int y1) {
    /* All contact times for these segments have denominator dividing 60. */
    for (int t = 0; t <= 60; ++t) {
        int x = x0 * (60 - t) + x1 * t;
        int y = y0 * (60 - t) + y1 * t;
        if (-60 <= x && x <= 120 && -120 <= y && y <= 60) {
            return true;
        }
    }
    return false;
}

static void swept_oracle(void) {
    for (int x = -4; x <= 4; ++x) {
        for (int y = -4; y <= 4; ++y) {
            for (int dx = -5; dx <= 5; ++dx) {
                for (int dy = -5; dy <= 5; ++dy) {
                    bool actual = pf_intersects(x, x + dx, y, y + dy, -1, 2, -2, 1);
                    assert(actual == lattice_oracle(x, x + dx, y, y + dy));
                }
            }
        }
    }
    assert(pf_intersects(-2, 2, 4, -4, -1, 1, -1, 1));
    assert(!pf_intersects(-2, 2, 4, 1, -1, 1, -1, 1));
}

static void rules(void) {
    assert(pf_velocity(13, 4, false) == 16);
    assert(pf_velocity(13, 4, true) == -12);
    assert(pf_velocity(-12, 2, false) == -10);
    assert(pf_policy(320, 0, PF_TRANSIT));
    assert(!pf_policy(322, -1, PF_TRANSIT));
    PfInterval i = pf_interval(310, true);
    assert(i.low == 307 && i.high == 313);

    PfConfig cfg = {.seed = 42, .gap = 110, .scroll = 6, .gravity = 2, .mode = PF_TRANSIT};
    assert(pf_config_valid(cfg));
    PfGate gate = pf_gate(cfg, 0, 103);
    PfState boundary = {.tick = 103, .y = gate.center - cfg.gap + PF_RADIUS, .velocity = -2};
    pf_step(cfg, &boundary, false);
    assert(boundary.cause == PF_GATE && boundary.passes == 0);
    pf_step(cfg, &boundary, true);
    assert(boundary.tick == 104);

    PfState pass = {.tick = 103, .y = gate.center, .velocity = -2};
    pf_step(cfg, &pass, false);
    assert(pass.cause == PF_ALIVE && pass.passes == 1 && pass.cells == 0);
    pf_step(cfg, &pass, false);
    assert(pass.passes == 1);

    cfg.mode = PF_COLLECT;
    gate = pf_gate(cfg, 0, 95);
    PfState token = {.tick = 95, .y = gate.cell, .velocity = -2};
    pf_step(cfg, &token, false);
    assert(token.cells == 1);
    pf_step(cfg, &token, false);
    assert(token.cells == 1);
    while (token.tick < PF_PERIOD) {
        token.velocity = -2;
        pf_step(cfg, &token, false);
    }
    assert(!token.taken);
}

int main(void) {
    swept_oracle();
    rules();
    puts("9,801 swept segments and boundary outcomes passed");
}
