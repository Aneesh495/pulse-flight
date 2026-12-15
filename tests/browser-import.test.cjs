const assert = require("node:assert/strict");
const {readFileSync} = require("node:fs");
const {test} = require("node:test");
const vm = require("node:vm");
const Flight = require("../web/flight.js");
const app = readFileSync(require.resolve("../web/app.js"), "utf8");

function harness() {
  const nodes = new Map();
  const get = id => {
    if (!nodes.has(id)) nodes.set(id, {
      handlers: {}, value: "", valueAsNumber: 0, firstChild: {},
      addEventListener(name, fn) { this.handlers[name] = fn; }
    });
    return nodes.get(id);
  };
  Object.assign(get("seed"), {valueAsNumber: Flight.defaultConfig.seed});
  Object.assign(get("gravity"), {valueAsNumber: Flight.defaultConfig.gravity});
  Object.assign(get("gap"), {valueAsNumber: Flight.defaultConfig.gap});
  get("objective").value = Flight.defaultConfig.mode;
  get("sensor").value = Flight.defaultConfig.sensor;
  vm.runInNewContext(app, {
    Flight, FlightView: {create: () => ({})}, requestAnimationFrame() {},
    document: {getElementById: get, querySelectorAll: () => [], addEventListener() {}}
  });
  return {
    pick: file => get("replay-file").handlers.change({target: {files: [file]}}),
    get
  };
}

function replay(ticks) {
  const config = Flight.defaultConfig;
  const state = Flight.start();
  const actions = "0".repeat(ticks);
  for (const _ of actions) Flight.step(config, state, false);
  return JSON.stringify({
    schema: "pulse-replay-1", config, actions, outcome: Flight.outcome(state), segmented: false
  });
}

for (const stale of [() => replay(2), () => "{"]) {
  test("late replay reads cannot replace a more recently selected replay or its status", async () => {
    const {pick, get} = harness();
    let release;
    const previous = pick({size: 100, text: () => new Promise(resolve => { release = resolve; })});
    await pick({size: 100, text: async () => replay(5)});
    assert.equal(get("position").textContent, "0 / 5");
    assert.equal(get("message").textContent, "Replay verified.");
    release(stale());
    await previous;
    assert.equal(get("position").textContent, "0 / 5");
    assert.equal(get("message").textContent, "Replay verified.");
  });
}

test("a rejected newer file does not let an older read commit afterward", async () => {
  const {pick, get} = harness();
  let release;
  const previous = pick({size: 100, text: () => new Promise(resolve => { release = resolve; })});
  await pick({size: 100, text: async () => "{"});
  const rejection = get("message").textContent;
  assert.match(rejection, /Import rejected/);
  release(replay(2));
  await previous;
  assert.equal(get("seek-row").hidden, true);
  assert.equal(get("message").textContent, rejection);
});
