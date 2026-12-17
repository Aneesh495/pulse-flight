(function () {
  "use strict";

  const $ = (id) => document.getElementById(id);
  const view = FlightView.create($("range"));
  const modes = [...document.querySelectorAll("[data-mode]")];
  const modeNames = {pilot: "Pilot", agent: "Agent", replay: "Replay"};
  const blank = "–";
  const session = {
    mode: "pilot", status: "ready", cfg: Flight.defaultConfig, state: Flight.start(),
    actions: [], events: [], replay: null, sensor: null, reading: null,
    pulse: false, pending: false, next: null, needsDraw: true
  };

  let latestImport = 0;

  function params() {
    return Flight.config({
      seed: $("seed").valueAsNumber, gravity: $("gravity").valueAsNumber,
      gap: $("gap").valueAsNumber, mode: $("objective").value, sensor: $("sensor").value, scroll: 7
    });
  }

  function message(text) {
    $("message").textContent = text;
  }

  function event(kind) {
    session.events.push({kind, tick: session.state.tick});
  }

  function help() {
    const agent = session.mode === "agent";
    const elapsed = session.state.tick / Flight.RATE;
    $("gates").textContent = String(session.state.passes).padStart(2, "0");
    $("cells").textContent = session.cfg.mode === "transit" ? "N/A" : String(session.state.cells).padStart(2, "0");
    $("time").textContent = Math.floor(elapsed / 60).toString().padStart(2, "0") + ":" +
      (elapsed % 60).toFixed(1).padStart(4, "0");
    $("velocity").textContent = (session.reading?.speed ?? session.state.velocity) + " u/t";
    $("altitude").textContent = session.reading ? session.reading.low + "–" + session.reading.high + " u" : blank;
    $("clearance").textContent = session.reading?.margin == null ? blank : session.reading.margin + " u";
    const g = Flight.gate(session.cfg, Math.floor(session.state.tick / Flight.PERIOD), session.state.tick % Flight.PERIOD);
    $("aperture").textContent = g.center + " u";
    $("key-help").textContent = session.mode === "pilot" ? "Pulse thruster" : "Pause or resume";
    $("gravity-value").textContent = $("gravity").value + " u/t²";
    $("gap-value").textContent = $("gap").valueAsNumber * 2 + " u";
    const certified = [2, 3].includes(session.cfg.gravity) && session.cfg.gap >= 110;
    $("profile").textContent = certified ? "Certified controller parameters" : "Experimental controller parameters";
    if (agent && Flight.isSegmented(session.events)) $("profile").textContent += " · Segmented flight";
  }

  function update() {
    const live = ["running", "paused"].includes(session.status);
    const replaying = session.mode === "replay";
    const hasReplay = Boolean(session.replay);
    $("stage-status").textContent = {
      ready: "STANDBY", running: "IN FLIGHT", paused: "PAUSED",
      dead: "CONTACT", ended: "COMPLETE", stopped: "ENDED"
    }[session.status];
    $("overlay").hidden = session.status === "running" || (replaying && hasReplay && session.status === "paused");
    const stateCopy = {
      ready: replaying ? (hasReplay
        ? ["Replay ready", "Play the verified flight or move the playhead.", "Play replay"]
        : ["Load a flight record", "Import a Pulse Flight replay to inspect each pulse.", "Import replay"])
        : session.mode === "agent" ? ["Agent on standby", "Watch the controller read the visible craft marker and fire pulses.", "Watch agent"]
        : ["Ready for launch", "Pulse the thruster to clear the aperture.", "Launch"],
      paused: ["Flight paused", "Resuming will continue a segmented flight.", "Resume"],
      dead: ["Contact detected", session.state.cause === 1 ? "The craft crossed the range boundary." : "The craft contacted an aperture wall.", "New flight"],
      ended: replaying ? ["Replay complete", "Every pulse has been reproduced.", "Replay again"]
        : ["Flight complete", "Export this run to replay it.", "New flight"],
      stopped: ["Flight ended", "Export this run or start a new flight.", "New flight"]
    }[session.status];
    if (stateCopy) {
      $("overlay-label").textContent = modeNames[session.mode].toUpperCase() + " CONTROL";
      $("overlay-title").textContent = stateCopy[0];
      $("overlay-copy").textContent = stateCopy[1];
      $("launch").firstChild.textContent = stateCopy[2] + " ";
    }
    $("pause").disabled = !live;
    $("pause").textContent = session.status === "paused" ? "Resume" : "Pause";
    $("end").disabled = !live || replaying;
    $("course").disabled = live || replaying;
    $("rate").disabled = session.mode === "pilot";
    $("export").disabled = !session.actions.length || replaying;
    $("seek-row").hidden = !replaying || !hasReplay;
    if (hasReplay && replaying) {
      $("seek").max = session.replay.outcome.ticks;
      $("seek").value = session.state.tick;
      $("position").textContent = session.state.tick + " / " + session.replay.outcome.ticks;
    }
    for (const tab of modes) tab.setAttribute("aria-pressed", tab.dataset.mode === session.mode);
    help();
  }

  function reconfigure() {
    if (session.status !== "ready" || session.mode === "replay") return;
    try {
      session.cfg = params();
      message("");
      session.needsDraw = true;
    } catch (error) {
      message(error.message);
    }
    update();
  }

  function reset() {
    Object.assign(session, {
      state: Flight.start(), actions: [], events: [], status: "ready",
      pulse: false, pending: false, reading: null, next: null, needsDraw: true
    });
  }

  function select(mode, manual = true) {
    if (mode === session.mode) return;
    if (["running", "paused"].includes(session.status) && session.mode !== "replay") {
      message("End the current flight before switching modes.");
      return;
    }
    // A completed manual mode switch supersedes any pending file read.
    if (manual) latestImport++;
    reset();
    session.mode = mode;
    if (mode === "replay" && session.replay) session.cfg = session.replay.config;
    else reconfigure();
    message("");
    update();
  }

  function pause(kind = "pause") {
    if (session.status !== "running") return;
    session.status = "paused";
    session.pending = false;
    if (session.mode !== "replay") event(kind);
    update();
  }

  function launch(pulse = false) {
    if (session.status === "running") return;
    if (session.mode === "replay" && !session.replay) {
      $("replay-file").click();
      return;
    }
    if (session.status !== "paused") {
      let cfg;
      try {
        cfg = session.mode === "replay" ? session.replay.config : params();
      } catch (error) {
        message(error.message);
        return;
      }
      reset();
      session.cfg = cfg;
      session.sensor = session.mode === "agent" ? Flight.sensor(cfg) : null;
      if (session.mode !== "replay") {
        event("launch");
        if (session.mode === "agent" && $("rate").value !== "1") event("rate");
      }
    } else if (session.mode !== "replay") {
      event("resume");
    }
    session.status = "running";
    session.pending = pulse;
    session.next = null;
    message("");
    update();
  }

  function advance() {
    let pulse = session.pending;
    if (session.mode === "agent") {
      session.reading = session.sensor(view.readMarker());
      pulse = session.reading.pulse;
    } else if (session.mode === "replay") {
      pulse = session.replay.actions[session.state.tick] === "1";
    }
    if (session.mode === "replay" && session.state.tick === session.replay.outcome.ticks) {
      session.status = "ended";
      update();
      return;
    }
    Flight.step(session.cfg, session.state, pulse);
    if (session.mode !== "replay") session.actions.push(pulse ? "1" : "0");
    session.pulse = pulse;
    session.pending = false;
    session.needsDraw = true;
    if (session.mode === "replay" && session.state.tick === session.replay.outcome.ticks) session.status = "ended";
    else if (session.state.cause) session.status = "dead";
    else if (session.state.tick === Flight.LIMIT) session.status = "ended";
    if (session.mode !== "replay" && session.status !== "running") event(session.status);
    update();
  }

  function draw() {
    if (session.needsDraw) {
      view.draw(session.cfg, session.state, session.pulse);
      session.needsDraw = false;
    }
  }

  function frame(now) {
    draw();
    if (session.status === "running") {
      const speed = session.mode === "pilot" ? 1 : Number($("rate").value);
      const period = 1000 / (speed * Flight.RATE);
      session.next ??= now + period;
      if (now - session.next > Math.max(1000, period * 6)) {
        pause("timing");
        message("Playback paused after a timing interruption.");
      }
      try {
        for (let i = 0; i < 5 && now >= session.next && session.status === "running"; i++) {
          advance();
          draw();
          session.next += period;
        }
      } catch (error) {
        pause("disconnect");
        message(error.message);
      }
    }
    requestAnimationFrame(frame);
  }

  function pulse() {
    if (session.status === "running") session.pending = true;
    else if (["ready", "paused"].includes(session.status)) launch(true);
  }

  function dump() {
    const doc = {
      schema: "pulse-replay-2", actions: session.actions.join(""), config: session.cfg,
      outcome: Flight.outcome(session.state), segmented: Flight.isSegmented(session.events), events: session.events,
      controller: session.mode === "agent" ? "rendered-marker" : "human"
    };
    const url = URL.createObjectURL(new Blob([JSON.stringify(doc) + "\n"], {type: "application/json"}));
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = "pulse-flight-" + doc.outcome.digest + ".json";
    anchor.click();
    setTimeout(() => URL.revokeObjectURL(url), 3000);
    message("Flight record exported.");
  }

  async function load(file) {
    if (!file) return;
    const request = ++latestImport;
    if (["running", "paused"].includes(session.status) && session.mode !== "replay") {
      message("End the current flight before importing a replay.");
      return;
    }
    try {
      if (file.size > 160000) throw new Error("Replay exceeds the file size limit.");
      const raw = await file.text();
      if (request !== latestImport) return;
      const replay = Flight.importReplay(JSON.parse(raw));
      if (["running", "paused"].includes(session.status) && session.mode !== "replay") {
        throw new Error("End the current flight before importing a replay.");
      }
      session.replay = replay;
      select("replay", false);
      reset();
      session.cfg = session.replay.config;
      message("Replay verified" + (session.replay.segmented ? " · Segment recorded" : "") + ".");
      update();
    } catch (error) {
      if (request === latestImport) message("Import rejected. " + error.message);
    }
  }

  for (const tab of modes) tab.addEventListener("click", () => select(tab.dataset.mode));
  $("course").addEventListener("input", reconfigure);
  $("launch").addEventListener("click", () => launch());
  $("pause").addEventListener("click", () => session.status === "paused" ? launch() : pause());
  $("end").addEventListener("click", () => {
    event("end");
    session.status = "stopped";
    update();
  });
  $("rate").addEventListener("change", () => {
    if (session.mode === "agent" && ["running", "paused"].includes(session.status)) event("rate");
    session.next = null;
    update();
  });
  $("import").addEventListener("click", () => $("replay-file").click());
  $("export").addEventListener("click", dump);
  $("replay-file").addEventListener("change", async (ev) => {
    const file = ev.target.files[0];
    ev.target.value = "";
    await load(file);
  });
  $("seek").addEventListener("input", () => {
    if (!session.replay) return;
    session.status = "paused";
    session.state = session.replay.seek($("seek").valueAsNumber);
    session.pulse = false;
    session.needsDraw = true;
    update();
  });
  $("range").addEventListener("pointerdown", (ev) => {
    if (session.mode === "pilot" && ev.isPrimary && ev.button === 0) pulse();
  });
  document.addEventListener("keydown", (ev) => {
    if (ev.code !== "Space" || ev.repeat || ev.altKey || ev.ctrlKey || ev.metaKey ||
        ev.target.closest("button, input, select, a")) return;
    ev.preventDefault();
    if (session.mode === "pilot") pulse();
    else if (session.status === "running") pause();
    else launch();
  });
  document.addEventListener("visibilitychange", () => {
    if (document.hidden) pause("disconnect");
  });

  reconfigure();
  requestAnimationFrame(frame);
}());
