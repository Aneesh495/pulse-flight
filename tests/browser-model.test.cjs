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

test("recorded browser lifecycle must agree with the replay and its segmentation", () => {
  const cfg = flight.defaultConfig;
  const state = flight.start();
  const actions = "000000";
  for (const pulse of actions) flight.step(cfg, state, pulse === "1");
  const launch = {kind: "launch", tick: 0};
  const pause = {kind: "pause", tick: 3};
  const resume = {kind: "resume", tick: 3};
  const end = {kind: "end", tick: 6};
  const valid = {schema: "pulse-replay-2", config: cfg, outcome: flight.outcome(state),
    actions, events: [launch, pause, resume, end], segmented: true, controller: "human"};
  assert.equal(flight.importReplay(valid).seek(6).tick, 6);
  assert.equal(flight.importReplay({...valid, schema: "pulse-replay-1"}).outcome.ticks, 6);
  assert.equal(flight.importReplay({...valid, events: [launch, {kind: "pause", tick: 6}]}).outcome.ticks, 6);
  for (const change of [
    {events: undefined, controller: undefined},
    {segmented: false},
    {events: [launch, resume, end]},
    {events: [launch, pause, {kind: "resume", tick: 4}, end]},
    {events: [launch, pause]},
    {events: [launch, pause, resume, {kind: "end", tick: 5}]},
    {events: [launch, pause, resume, {kind: "dead", tick: 6}]},
    {events: [launch, pause, resume, end, end]},
    {events: [launch, {kind: "rate", tick: 0}, end]}
  ]) {
    assert.throws(() => flight.importReplay({...valid, ...change}), /lifecycle/);
  }
});

test("verified replay seeks are independent of later changes to the supplied document", () => {
  const state = flight.start();
  const config = {...flight.defaultConfig};
  const actions = "000001";
  for (const pulse of actions) flight.step(config, state, pulse === "1");
  const outcome = flight.outcome(state);
  const input = {schema: "pulse-replay-1", config, actions, outcome, segmented: false};
  const replay = flight.importReplay(input);
  input.actions = "111111";
  config.gravity = 4;
  outcome.ticks = 0;
  assert.equal(replay.actions, actions);
  assert.equal(replay.config.gravity, flight.defaultConfig.gravity);
  assert.deepEqual(flight.outcome(replay.seek(6)), replay.outcome);
});
