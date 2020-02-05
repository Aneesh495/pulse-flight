# Architecture decisions

## ADR 01. Fixed-point units and tick order

Accepted. Position and velocity use integer units. A pulse replaces vertical speed, then integration advances y. Fixed tick order permits independent replay and compact traces. Changes to integration order require a new replay schema and rule profile. [Engine rules](../native/flight.c)

## ADR 02. Continuous collision on discrete steps

Accepted. Use swept continuous overlap within each tick with closed contact intervals. An endpoint-only test can miss contact with a moving gate. Native rational clipping and scalar projected endpoints give independent implementations of the same model. [Scalar check](../tools/rules.py)

## ADR 03. Time-independent seeded course

Accepted. Derive each gate from an immutable seed and chunk index. The generator can produce a distant chunk without holding earlier geometry. Player inputs affect vertical motion only. Sequence order remains suitable for exact replay. [Course function](../native/flight.c)

## ADR 04. Portable native and offline browser runtimes

Accepted. Use C17 and normal browser APIs. A second runtime permits single-folder offline use and native headless campaigns. Model parity checks must cover both builds when either changes. [Parity tests](../tests/browser-model.test.cjs)

## ADR 05. Read the pixels that the player sees

Accepted. Use a visible ship marker at the canvas backing resolution. The agent receives a marker row and its own previous control. It has no live state reference. This places explicit limits on palette changes and introduces a marker-loss interruption. [Frame extraction](../web/view.js)

## ADR 06. Separate exact and perturbed observations

Accepted. Reconstruct integer speed from two samples. For a one-tick delay, propagate the prior sample under the known previous action and enclose observation error by three units. Tagged experiments distinguish exact and delayed runs. [Sensor](../web/flight.js)

## ADR 07. Certify a recoverable set

Accepted. Verify every possible policy successor under the declared observation bound and compare every transition against a common swept-safe vertical corridor. This supports arbitrary chunk continuation for the listed domain. Narrower apertures and other noise models require separate evidence. [Proof checker](../tools/check_viable.py)

## ADR 08. Keep the two cell objectives on matching geometry

Accepted. Collect and Avoid use the same course cell geometry. Their targets establish separate states inside the safe aperture. Collection has at most one pickup per gate and avoidance has an actual contact hazard. Transit omits cell scoring altogether. [Controller certificate](../tools/viable.py)

## ADR 09. Reveal geometry only in the tactical experiment

Accepted. The tactical solver builds forward layers and backpropagates survival and objective values from an explicit terminal set. Its full geometry access is useful for witnesses and disqualifies the results from frame-agent measurements. [Tactical experiment](../tools/tactics.py)

## ADR 10. Freeze terminal state and record segmentation

Accepted. The browser halts after collision and requires a new launch. Pauses, resumes, disconnections and speed changes are recorded. Replays use deterministic pulses to navigate outcomes; seeking establishes no continuation claim. [Session loop](../web/app.js)

## ADR 11. Verify raw evidence with different machinery

Accepted. An acceptance runner records observed totals and raw actions; a separate consumer reconstructs controls, outcomes and timing. Checksums protect transport, while intentionally rehashed mutations test the semantic checks. [Negative controls](../tools/negative.py)

## ADR 12. Publish an exact-source prerelease

Accepted. Build on the tagged checkout and upload runnable files and evidence to a draft. Check hosted bytes against SHA-256 and then publish a prerelease. Promotion requires separate gates, including a continuous day on every certified objective. [Preview workflow](../.github/workflows/preview.yml)
