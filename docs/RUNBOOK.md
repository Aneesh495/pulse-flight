# Operator runbook

## 1. Play a fresh flight

Open `web/index.html`, leave the Pilot tab active, and press Space or click Launch. Space and a tap on the range deliver the same pulse. Set a different seed, aperture or gravity before launch. A contact ends the current flight. New flight starts at tick zero. The link between rendered input and rule advancement is [the browser session loop](../web/app.js).

## 2. Inspect the agent's observations

Select Agent, set Gravity to 3, aperture width to 224, and choose Collect cells. Watch the altitude interval, vertical speed, and action clearance as the agent clears the first gate. Select Avoid and repeat after ending the previous flight. A marker-loss error pauses the controller. The marker reader is in [the Canvas view](../web/view.js); its sensor and legal pulse policy are in [browser dynamics](../web/flight.js).

## 3. Replay an independent run

On the release tag, run `make demo DEMO_OUTPUT=build/my-demo` and `make verify BUNDLE=build/my-demo`. Import `build/my-demo/demo.json` in Replay. Use the seek slider and play at 1× or 4×. The final values are 30 gates and zero cells. The file is accepted only if its final state and digest reproduce through [the browser replay loader](../web/flight.js). Browser export can be imported the same way; its interruption ledger travels with it.

## 4. Recover after interruption

If a browser flight pauses on visibility change, return and choose Resume for a segmented showcase, or choose End flight and launch a fresh attempt. Reload starts a new session. To recover a stopped paced session, keep its output directory and stderr. Use a distinct output directory for a new invocation. Never splice or rename a partial file into a valid bundle. The independent checker refuses a missing timing record, late tick, wrong ending clock, altered action, or nonzero lifecycle counter. Review [the clock replay verifier](../tools/soaks.py) for the exact constraints.

Paced native sessions need a host that stays awake for the complete window. Run three modes with a common watchdog and roughly 140 MB of available evidence storage. On macOS, connect external power and use `caffeinate -i make soak` where permitted. A crash, signal, extended sleep, or task timeout leaves a rejected or incomplete attempt.

## Bundle checks

Download the assets listed in the release. Check `SHA256SUMS` using `sha256sum -c SHA256SUMS` on Linux or `shasum -a 256 -c SHA256SUMS` on macOS. Extract `pulse-flight-evidence.zip` to a new directory. Check out the release tag in the source repository and run the following commands. The release check ties the Linux executable, offline browser source, timing pilot and arena to that checkout.

```sh
python3 tools/check_release.py /path/to/downloaded/assets
python3 tools/evidence.py verify /path/to/evidence/arena
python3 tools/evidence.py verify /path/to/evidence/demo
python3 tools/check_viable.py /path/to/evidence/viability.json
python3 tools/soaks.py verify /path/to/evidence/timing-pilot
python3 tools/negative_timing.py /path/to/evidence/timing-pilot
python3 tools/browser_evidence.py /path/to/evidence/browser/campaign
```

The preview timing pilot uses a 512-tick window. The day session has a distinct frozen record and independent verifier. Use a fresh checkout or a different `DEMO_OUTPUT` to keep prior evidence intact.

If import fails, check the replay schema, maximum action count, version and source. Keep the original file. Generate a fresh replay under the same version or use the corresponding documented tag to examine an older record.

Browser replay version 2 requires the control origin and event log written by the game. Import accepts version 1 native demos and validates the lifecycle when a version 1 browser export supplies it. A paused flight cannot advance ticks until a resume event is recorded. The replay format stores simulation history; continuous real time is checked by the paced native verifier.
