const assert = require("node:assert/strict");
const {spawnSync} = require("node:child_process");
const {test} = require("node:test");
const flight = require("../web/flight.js");

for (const mode of ["transit", "collect", "avoid"]) {
  for (const observation of ["exact", "delayed"]) {
    test(mode + " / " + observation + " matches the native runtime", () => {
      const cfg = {...flight.defaultConfig, seed: 4294967295, mode, sensor: observation};
      const cli = spawnSync("build/pulse-flight", ["run", String(cfg.seed), "1536", "2", "110", "7", mode, observation],
                            {encoding: "utf8"});
      assert.equal(cli.status, 0, cli.stderr);
      const state = flight.start();
      const sensor = flight.sensor(cfg);
      let actions = "";
      for (let i = 0; i < 1536; i++) {
        const reading = sensor(state.y);
        assert(state.y >= reading.low && state.y <= reading.high);
        assert(reading.margin > 0);
        actions += Number(reading.pulse);
        flight.step(cfg, state, reading.pulse);
      }
      const outcome = flight.outcome(state);
      const native = JSON.parse(cli.stdout);
      for (const key of Object.keys(outcome)) assert.equal(outcome[key], native[key], key);
      const trace = {schema: "pulse-replay-1", actions, config: cfg, outcome, segmented: false};
      const playback = flight.importReplay(trace);
      assert.equal(playback.seek(1000).tick, 1000);
      assert.deepEqual(flight.outcome(playback.seek(1536)), outcome);
      assert.throws(() => flight.importReplay({...trace, outcome: {...outcome, passes: -1}}), /outcome/);
      assert.throws(() => flight.importReplay({...trace, actions: "3" + actions}), /Invalid/);
    });
  }
}
