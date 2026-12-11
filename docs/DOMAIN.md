# Flight dynamics and control

## Discrete rules

The range is 960 by 640 units. Positive y points down. Position and velocity are integer fixed point with scale 1. One simulation tick is 1/30 second. Rendering uses browser animation callbacks and can repeat a frame. Each agent tick uses the canvas rendered at the preceding state boundary.

A pulse sets vertical velocity to -12 units per tick. A coast adds the configured gravity and clamps at terminal downward velocity 16. The engine then adds the resulting velocity to position. Its horizontal position is 144. The collider extends 8 units from the center along each axis. Space and a primary pointer press each queue a Boolean pulse for the next tick. Multiple input events before one tick collapse to one pulse.

The gate advances left by 6, 7 or 8 units per tick and is 52 units wide. Its triangular aperture modulation shifts at one unit per tick. For a seed and chunk index, a 32-bit mixing function selects a phase, a center baseline in 302 through 322, and a cell center in 349 through 351. Each chunk is 128 ticks. The center stays in 302 through 338. Seed, index, and legal parameters reproduce the course.

## Contact and progression

Relative ship x and aperture-relative y are piecewise linear between tick endpoints. The moving gate's expanded slabs and token collider are compared on the entire closed segment. The native engine clips rational entry and exit times. The independent scalar verifier evaluates vertical extrema on the horizontally clipped subsegment with integer numerators. Exact contact counts at a wall or token edge.

The gate's surviving center interval at time t is the open interval between center minus half gap plus radius and center plus half gap minus radius. A collision ends the run before a score or pickup can be added. The score increments once when the craft's trailing edge clears the gate; tokens increment once per chunk. A failed run retains its terminal tick and never advances. A new launch creates a new run. Browser end means operator cancellation. A paused or restored showcase cannot satisfy a continuous time workload.

The visible cell diamond sits inside its axis-aligned collision rectangle with half extents 12 and 25. The visual glow has no collision effect. A collision along a frame interval can occur between rendered endpoints. Moving apertures use swept coordinates, so a safe start and finish separated by different collision times cannot bypass the slab.

## Observation and robust control

The native controller accepts integer centers sampled once per tick. The browser controller reads only the canvas column through the craft and selects its visible RGB marker. The canvas uses unscaled integer backing coordinates; CSS scales presentation independently. From two successive centers the controller recovers velocity exactly. In the delayed path it extrapolates one tick using its previous applied input and known gravity. The experiment applies a deterministic integer bias in [-3,3] after extrapolation. The interval shown by the UI subtracts and adds 3 to the biased center. There is no rounding beyond integer geometry. Certification covers all biases in the interval independently at every tick. Fractional marker positions, missing pixels, control drops, and delays above one tick are outside it.

The fair policy fires on descent at an observed threshold of 320 in Transit, 356 in Collect, or 286 in Avoid. It uses no seed, hidden course geometry, or future per-gate observations. Each target defines a recoverable band. Live telemetry shows the aperture center separately from controller inputs. The action clearance shown is a conservative one-tick bound from the observed interval to the universal safe corridor. The proof's minimum actual clearance over the current parameter domain is 8 units.

Declared parameter domain

- Gravity 2 or 3, scroll 6 through 8, and gate half gap 110 through 150.
- Center 302 through 338, token center 349 through 351, and start at y=310, v=0.
- Fixed impulse and terminal velocity, one control per tick, delayed bias at most 3.
- One non-overlapping gate and at most one token per 128 ticks.
- Exact center observations with zero turn delay also have separate certificates.

Take the union of all hull-safe positions strictly between 236 and 404. For the narrowest certified gap this interval remains clear at every possible aperture center. The certificate checks that every transition endpoint lies inside it, so interpolation is safe. Closure under all allowed observations carries to every chunk. The independent checker separately constructs the phase-0 fixed point and propagates all still-uncollected paths during the token window. In Collect they all contact a token by an integer endpoint. In Avoid every allowed ship y and swept endpoint is above the upper edge of every cell collider. Transit has no cell checks. A 128-tick progress recurrence clears each gate once. These are conditional continuation statements about the dynamics. Elapsed execution and jank require separate evidence.

## Revealed-chunk search

`tools/viable.py` computes exact forward reachable layers of (y, v, taken) and walks backward from allowed terminal states. At equal viability it ranks collection above no pickup in Collect, forbids pickup in Avoid, and uses deterministic tie breaking. The returned viable sets are relative to the starting ensemble and revealed geometry. `tools/tactics.py --recover` requires the end to return to the policy's recoverable set and exports a checked witness. The solver takes one tick at a time and can be rerun with a new measured state and horizon by callers of `exact`; the default fair policy does no geometry lookahead.

Velocity bins group integer transitions by source bin, action, and destination bin. The displacement intervals cover every exact transition within each group. Keeping complete destination bins may admit unreachable states. The certificate uses exact speeds and universal observation error, so it does not infer safety from an approximate bin.

The synthetic witnesses show an empty strict aperture center interval, a speed increase that reaches a static wall before the craft can enter its legal interval, and a mandatory token that spans a narrow surviving corridor. They are named separately from seeded workloads.

## Reproduction references

- [Native dynamics](../native/flight.c)
- [Independent scalar verifier model](../tools/rules.py)
- [Original browser canvas renderer](../web/view.js)
- [Box2D overview for continuous collision background](https://box2d.org/documentation/)
- [SDL performance-counter reference](https://wiki.libsdl.org/SDL3/SDL_GetPerformanceCounter)
