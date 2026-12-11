# Pulse Flight

Pilot a survey craft through drifting orbital gates with one thruster. Watch an agent read the rendered ship marker, or import the exact pulses from a recorded flight. The game, graphics, and replay run offline.

[GitHub Releases](https://github.com/Aneesh495/pulse-flight/releases) contains the offline browser pack, native headless builds, and downloadable verification evidence.

## Play

Open `web/index.html` in Chromium. Press **Space** or tap the range to fire the thruster. Select **Agent** to watch the frame reader, or **Replay** to import a flight record and seek by tick. Select **Collect cells** or **Avoid cells** for an actual pickup course. Transit has no cells.

The default range uses seed 42, a 220-unit aperture, gravity of 2 units per tick squared, and one-tick observation delay. The course setup can be changed before launch. Pause, resume, and speed controls are visible. Export captures the pulses, terminal state, and interruptions.

## Build and reproduce

Requires a C17 compiler, Make, Git, Python 3.11+, and Node 22+ for tests. The browser test also requires installed Chromium or Chrome. Graphviz renders the architecture figures.

```sh
make bootstrap
make test
make demo
make browser-test DEMO_OUTPUT=build/browser-demo
make arena
make verify
```

Import `build/demo/demo.json` in the game. The native demonstration runs seed 42 for 3,840 ticks in delayed avoidance mode. It should reproduce 30 passes, zero cell contacts, and digest `a86d3507`. Use a new `DEMO_OUTPUT` for an independent run. Replay displays simulation time. The timed workload records monotonic and wall-clock time separately.

| Command | Result |
| --- | --- |
| `make check-dynamics` | Swept-contact oracle, cross-runtime parity, and domain tests |
| `make viable` | Generate and independently check 12 finite safe-continuation sets |
| `python3 tools/tactics.py --recover` | Solve a revealed chunk and emit witnesses and velocity bounds |
| `make browser-campaign` | Run six offline frame-agent scenarios and independently replay their applied inputs |
| `make timing-pilot` | Verify a short measured run and exercise six timing rejection cases |
| `make arena` or `make bench` | Run 12,000 scenarios and attempt 11,520,000 ticks |
| `make verify BUNDLE=evidence/arena` | Recheck the frozen run bundle with an independent scalar engine |
| `make soak` | Run three paced 24-hour sessions on an awake host |
| `python3 tools/soaks.py verify evidence/soaks` | Independently derive timing, progress, and outcomes from raw records |
| `make acceptance` | Run the full workload, including the paced sessions |
| `make docs` | Render editable DOT figures to SVG |
| `make release` | Package the local browser and native builds; tagged previews publish through GitHub Actions |

Use a clean checkout to create source-bound evidence. Each run uses an exclusive output directory. See the [runbook](docs/RUNBOOK.md) for recovery and evidence verification.

## Design and evidence

- [Dynamics, robust bounds, and controller scope](docs/DOMAIN.md)
- [Architecture and editable figures](docs/ARCHITECTURE.md)
- [Experiment protocol and evidence map](docs/EXPERIMENTS.md)
- [Operator walkthroughs and recovery](docs/RUNBOOK.md)
- [Original and later Flappy Bird target coverage](docs/TARGETS.md)
- [Dependencies, artwork, and source registry](docs/INVENTORY.md)
