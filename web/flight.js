(function () {
  "use strict";

  const WIDTH = 960, HEIGHT = 640, RATE = 30, PERIOD = 128, LIMIT = 120000;
  const CENTER_X = 144, RADIUS = 8, GATE_WIDTH = 52;
  const target = {transit: 320, collect: 356, avoid: 286};
  const causes = ["alive", "hull", "gate"];
  const defaultConfig = Object.freeze({
    seed: 42, gravity: 2, gap: 110, scroll: 7, mode: "transit", sensor: "delayed"
  });

  function config(input) {
    const {seed, gravity, gap, scroll, mode, sensor} = input;
    for (const [value, low, high] of [
      [seed, 0, 0xffffffff], [gravity, 1, 4], [gap, 9, 150], [scroll, 6, 8]
    ]) {
      if (!Number.isInteger(value) || value < low || value > high) {
        throw new Error("Course parameters out of range.");
      }
    }
    if (!Object.hasOwn(target, mode) || !["exact", "delayed"].includes(sensor)) {
      throw new Error("Unknown objective or sensor.");
    }
    return {seed, gravity, gap, scroll, mode, sensor};
  }

  function mix(value) {
    value = Math.imul(value ^ (value >>> 16), 0x7feb352d);
    value = Math.imul(value ^ (value >>> 15), 0x846ca68b);
    return (value ^ (value >>> 16)) >>> 0;
  }

  function gate(cfg, chunk, phase) {
    const key = mix(cfg.seed ^ Math.imul(chunk + 1, 0x9e3779b9));
    const wave = 16 - Math.abs(16 - (phase + (key >>> 16)) % 32);
    return {
      x: 704 - cfg.scroll * phase, center: 302 + key % 21 + wave,
      cell: 349 + (key >>> 8) % 3
    };
  }

  function intersects(x0, x1, y0, y1, left, right, top, bottom) {
    let start = 0, end = 1;
    for (const [a, b, lo, hi] of [[x0, x1, left, right], [y0, y1, top, bottom]]) {
      const delta = b - a;
      if (delta === 0) {
        if (a < lo || a > hi) return false;
      } else {
        const enter = (lo - a) / delta, exit = (hi - a) / delta;
        start = Math.max(start, Math.min(enter, exit));
        end = Math.min(end, Math.max(enter, exit));
      }
    }
    return start <= end;
  }

  function velocity(current, gravity, pulse) {
    return pulse ? -12 : Math.min(16, current + gravity);
  }

  function start() {
    return {tick: 0, y: 310, velocity: 0, passes: 0, cells: 0, taken: false, cause: 0, hash: 2166136261};
  }

  function step(cfg, state, pulse) {
    if (state.cause || state.tick === LIMIT) return;
    const phase = state.tick % PERIOD, chunk = Math.floor(state.tick / PERIOD);
    const a = gate(cfg, chunk, phase), b = gate(cfg, chunk, phase + 1);
    const oldY = state.y;
    state.velocity = velocity(state.velocity, cfg.gravity, pulse);
    state.y += state.velocity;
    state.tick++;
    const x0 = CENTER_X - a.x, x1 = CENTER_X - b.x;
    const y0 = oldY - a.center, y1 = state.y - b.center;
    const left = -RADIUS, right = GATE_WIDTH + RADIUS;
    if (state.y <= RADIUS || state.y >= HEIGHT - RADIUS) {
      state.cause = 1;
    } else if (x0 <= right && x1 >= left) {
      if (intersects(x0, x1, y0, y1, left, right, -HEIGHT, -cfg.gap + RADIUS) ||
          intersects(x0, x1, y0, y1, left, right, cfg.gap - RADIUS, HEIGHT)) {
        state.cause = 2;
      } else {
        if (x0 <= right && x1 > right) state.passes++;
        if (cfg.mode !== "transit" && !state.taken &&
            intersects(x0, x1, oldY, state.y, 6, 46, a.cell - 33, a.cell + 33)) {
          state.taken = true;
          state.cells++;
        }
      }
    }
    if (phase === PERIOD - 1) state.taken = false;
    for (const value of [state.tick, state.y, state.velocity, state.passes, state.cells, state.cause, Number(pulse)]) {
      state.hash = Math.imul(state.hash ^ value, 16777619) >>> 0;
    }
  }

  function outcome(state) {
    return {
      ticks: state.tick, passes: state.passes, cells: state.cells,
      y: state.y, velocity: state.velocity, cause: causes[state.cause],
      digest: state.hash.toString(16).padStart(8, "0")
    };
  }

  function sensor(cfg) {
    const samples = [];
    let pulse = false;
    return function observe(row) {
      if (!Number.isInteger(row) || row < 0 || row >= HEIGHT) throw new Error("Craft marker lost.");
      samples.push(row);
      const tick = samples.length - 1;
      const delay = cfg.sensor === "delayed" && tick >= 2;
      const t = tick - Number(delay);
      let estimate = samples[t], speed = t ? estimate - samples[t - 1] : 0;
      if (delay) {
        speed = velocity(speed, cfg.gravity, pulse);
        estimate += speed + mix(tick ^ 0xb9b33a8d) % 7 - 3;
      }
      const error = delay ? 3 : 0;
      pulse = speed >= 0 && estimate >= target[cfg.mode];
      const end = velocity(speed, cfg.gravity, pulse);
      const low = estimate - error, high = estimate + error;
      const certified = [2, 3].includes(cfg.gravity) && cfg.gap >= 110;
      const margin = certified ? Math.min(low - 236, low + end - 236, 404 - high, 404 - high - end) : null;
      return {pulse, low, high, speed, margin};
    };
  }

  const interruptions = new Set(["pause", "disconnect", "timing", "rate"]);

  function isSegmented(events) {
    return events.some(event => interruptions.has(event.kind));
  }

  function checkLifecycle(input, actual) {
    const events = input.events;
    if (events === undefined && input.controller === undefined && input.schema === "pulse-replay-1") {
      return;
    }
    const reject = () => { throw new Error("Replay lifecycle did not match its inputs."); };
    if (!Array.isArray(events) || !events.length || events.length > 16000 ||
        !["human", "rendered-marker"].includes(input.controller) ||
        events[0]?.kind !== "launch" || events[0]?.tick !== 0) {
      reject();
    }
    let status = "running";
    let previous = 0;
    let terminal = null;
    for (const event of events.slice(1)) {
      if (!event || !Number.isInteger(event.tick) || event.tick < previous ||
          event.tick > actual.ticks || terminal || (status === "paused" && event.tick !== previous)) {
        reject();
      }
      const {kind, tick} = event;
      if (kind === "rate") {
        if (input.controller !== "rendered-marker") reject();
      } else if (interruptions.has(kind)) {
        if (status !== "running") reject();
        status = "paused";
      } else if (kind === "resume") {
        if (status !== "paused") reject();
        status = "running";
      } else if (["end", "dead", "ended"].includes(kind)) {
        if (tick !== actual.ticks || (kind !== "end" && status !== "running")) reject();
        terminal = kind;
      } else {
        reject();
      }
      previous = tick;
    }
    const died = actual.cause !== "alive";
    const complete = actual.ticks === LIMIT && !died;
    if ((terminal === "dead") !== died || (terminal === "ended") !== complete ||
        (status === "paused" && previous !== actual.ticks) ||
        input.segmented !== isSegmented(events)) {
      reject();
    }
  }

  function importReplay(input) {
    if (!input || !["pulse-replay-1", "pulse-replay-2"].includes(input.schema) ||
        typeof input.actions !== "string" || input.actions.length > LIMIT ||
        !/^[01]*$/.test(input.actions) || typeof input.segmented !== "boolean") {
      throw new Error("Invalid or oversized replay.");
    }
    const cfg = Object.freeze(config(input.config));
    const actions = input.actions;
    const final = start(), checkpoints = [start()];
    for (const action of actions) {
      if (final.cause) throw new Error("Replay continues after a collision.");
      step(cfg, final, action === "1");
      if (final.tick % 512 === 0) checkpoints.push({...final});
    }
    const actual = Object.freeze(outcome(final));
    if (!input.outcome || Object.keys(actual).some(k => input.outcome[k] !== actual[k])) {
      throw new Error("Replay outcome did not match its inputs.");
    }
    checkLifecycle(input, actual);
    function seek(tick) {
      if (!Number.isInteger(tick) || tick < 0 || tick > actual.ticks) throw new Error("Invalid playhead.");
      const state = {...checkpoints[Math.floor(tick / 512)]};
      for (let i = state.tick; i < tick; i++) step(cfg, state, actions[i] === "1");
      return state;
    }
    return {config: cfg, actions, segmented: input.segmented, seek, outcome: actual};
  }

  const api = {WIDTH, HEIGHT, RATE, PERIOD, LIMIT, CENTER_X, defaultConfig, config, mix,
    gate, intersects, velocity, start, step, outcome, sensor, isSegmented, importReplay};
  if (typeof module === "object") module.exports = api;
  else globalThis.Flight = api;
}());
