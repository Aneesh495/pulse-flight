# Experiment plan and acceptance map

Plan `pulse-campaign-1`. Use the release tag and its clean checkout to reproduce observations. Launch per-scenario phase and counters are reset at the start of each arena case. The arena measures finite deterministic execution. A paced campaign starts three separate long-running processes and measures elapsed time for each.

| Profile | Inputs | Acceptance |
| --- | --- | --- |
| Pilot | 36 scenarios × 384 ticks | Every outcome replays through the independent engine. Reject all seven negative cases for the specified reason |
| Initial corpus | 6,000 consecutive seeds 0–5,999 at gravity 2, gap 114, scroll 7 | Zero deaths, exact input and output parity, progress, correct cell counts |
| Shifted corpus | 6,000 inputs with a mixed per-index seed, gravity 3, gap 110–128, scroll 6–8 | Same conditions. Inputs intentionally differ from the original profile |
| Paced pilot | 512 ticks per objective, fixed seed 42, gravity 2, half gap 110, scroll 7, delayed | Timing and continuity checks with the same event format as a day run |
| Paced day | 2,592,000 ticks per objective, same controls as the paced pilot | Every real-time session lasts at least 86,400 seconds with progress, zero session interruptions, no deaths, positive Collect, zero Avoid contacts |
| Browser | Offline local file, human launch/tap/terminal, Collect under modified controls, Avoid, exact replay, responsive viewport | Actual DOM and Canvas execution, inspect captured outputs and JSON |
| Proof | 12 closures and all allowed integer clock phases, biases, centers and edges | Independently check every policy successor, recovery at the chunk boundary, avoidance and guaranteed pickup |

Every scenario is labeled by the ordered frozen input; the run record includes a unique run ID, source, binary hash, captured machine/OS, Python version, elapsed time, native process exit status, and completed and attempted counts. The arena verifier replays every frozen case, plus five separate recorded input traces. Timing evidence records monotonic and wall clock timestamps per applied action. Browser reports record Chromium version, source, exercised workflows, and unaltered screenshots.

The newly built project's initial corpus is fixed by sequence; no prior player history exists. The shifted cohort tests structured parameter changes. Repeated deterministic runs and neighboring parameters are dependent, so the campaign's zero-failure denominator is descriptive. Under a separate IID Bernoulli assumption, 0/12,000 has a one-sided 95% upper failure probability of approximately 0.025%. The workload does not establish that assumption.

## Evidence map

| Requirement | Implementation / independent check | Preview coverage |
| --- | --- | --- |
| Swept overlap, boundary scoring, one pickup | `native/flight.c`; `tests/flight.c`; `tools/rules.py` | Passed in an accepted preview test job |
| Exact finite dynamics and robust chunk closure | `tools/viable.py`, `tools/check_viable.py`, `tools/tactics.py` | Passed for the stated domain |
| Frozen arena and independent verifier | `tools/evidence.py`, `evidence/arena/arena.jsonl`, `arena-verification.json` | Passed when included in verified preview evidence |
| Tamper and missing-record cases | `tools/negative.py`, `acceptance-tests.log` | Passed when included in verified preview evidence |
| Real-time day for all three objectives | `tools/soaks.py`, per-objective clocks and actions | Open until full timing evidence passes |
| Browser frame controller and player workflow | `tests/browser-flow.mjs`, `browser/browser-check.json` and screenshots | Passed when included in verified preview evidence |
| Licensed original title adapter | [Target coverage](TARGETS.md) | Blocked on access and permission |
| Stable release | Tagged preview workflow and source-bound assets | Open pending remaining requirements |

Use the manifest to bind downloaded bytes before running the independent verifier from the tagged source. The certificate checks a design domain, while the arena and clocks measure executions of implementations. Negative controls are logged by the same verifier that accepts the original bundle.
