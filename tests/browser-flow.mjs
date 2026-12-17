import assert from "node:assert/strict";
import {spawn, spawnSync} from "node:child_process";
import {access, mkdir, mkdtemp, readFile, readdir, rename, rm, writeFile} from "node:fs/promises";
import path from "node:path";
import os from "node:os";
import {setTimeout as delay} from "node:timers/promises";
import {fileURLToPath, pathToFileURL} from "node:url";

const root = fileURLToPath(new URL("..", import.meta.url));
const output = path.resolve(process.argv[2]);
const replay = path.resolve(process.argv[3]);
const campaignRequested = process.argv.includes("--campaign");
const entry = pathToFileURL(path.join(root, "web/index.html")).href;
const candidates = [process.env.CHROME, "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
  "/usr/bin/google-chrome", "/usr/bin/chromium", "/usr/bin/microsoft-edge"].filter(Boolean);
let executable;
for (const candidate of candidates) {
  try {
    await access(candidate);
    executable = candidate;
    break;
  } catch {}
}
assert(executable, "Set CHROME to the path of a Chromium executable");
await mkdir(output, {recursive: true});
const profile = await mkdtemp(path.join(os.tmpdir(), "pulse-chrome-"));
const runnerFlags = process.platform === "linux" && process.env.GITHUB_ACTIONS === "true"
  ? ["--disable-dev-shm-usage", "--no-sandbox"]
  : [];
const child = spawn(executable, ["--headless=new", "--remote-debugging-port=0",
  "--no-first-run", "--no-default-browser-check", "--disable-background-networking",
  "--disable-component-update", "--disable-sync", "--no-proxy-server",
  ...runnerFlags, "--user-data-dir=" + profile, "about:blank"], {stdio: ["ignore", "ignore", "pipe"]});
let chromeLog = "";
child.stderr.on("data", data => { chromeLog = (chromeLog + data).slice(-8192); });
let socket;
const steps = [];
const errors = [];
const requests = [];
const started = performance.now();

async function wait(read, reason, ms = 8000) {
  const deadline = performance.now() + ms;
  let last;
  while (performance.now() < deadline) {
    try {
      const value = await read();
      if (value) return value;
    } catch (error) {
      last = error;
    }
    await delay(45);
  }
  throw new Error(reason, {cause: last});
}

try {
  const port = await wait(async () => (await readFile(path.join(profile, "DevToolsActivePort"), "utf8")).split("\n")[0],
                          "Chromium port never appeared (exit " + child.exitCode + ")", 45000);
  const pages = await (await fetch("http://127.0.0.1:" + port + "/json/list")).json();
  socket = new WebSocket(pages.find(tab => tab.type === "page").webSocketDebuggerUrl);
  await new Promise((resolve, reject) => {
    socket.addEventListener("open", resolve, {once: true});
    socket.addEventListener("error", reject, {once: true});
  });
  let sequence = 0;
  const pending = new Map();
  socket.addEventListener("message", ({data}) => {
    const result = JSON.parse(data);
    if (result.method === "Runtime.exceptionThrown") errors.push(result.params.exceptionDetails.text);
    if (result.method === "Network.requestWillBeSent") requests.push(result.params.request.url);
    if (!result.id) return;
    const request = pending.get(result.id);
    if (!request) return;
    pending.delete(result.id);
    clearTimeout(request.timer);
    if (result.error) request.reject(new Error(result.error.message));
    else request.resolve(result.result);
  });
  async function send(method, params = {}) {
    const id = ++sequence;
    return new Promise((resolve, reject) => {
      const timer = setTimeout(() => {
        pending.delete(id);
        reject(new Error(method + " timed out"));
      }, 8000);
      pending.set(id, {resolve, reject, timer});
      socket.send(JSON.stringify({id, method, params}));
    });
  }
  async function evaluate(expression) {
    const result = await send("Runtime.evaluate", {expression, returnByValue: true, awaitPromise: true});
    if (result.exceptionDetails) throw new Error(result.exceptionDetails.exception?.description);
    return result.result.value;
  }
  async function click(selector) {
    const box = await evaluate("(() => { const b = document.querySelector(" + JSON.stringify(selector) +
      "); b.scrollIntoView({block:'nearest'}); const r = b.getBoundingClientRect(); return [r.x+r.width/2,r.y+r.height/2]; })()");
    const [x, y] = box;
    const pointer = {x, y, button: "left", clickCount: 1};
    await send("Input.dispatchMouseEvent", {type: "mousePressed", ...pointer});
    await send("Input.dispatchMouseEvent", {type: "mouseReleased", ...pointer});
  }
  async function space() {
    await evaluate("document.activeElement.blur()");
    const key = {key: " ", code: "Space", windowsVirtualKeyCode: 32, nativeVirtualKeyCode: 32};
    await send("Input.dispatchKeyEvent", {...key, type: "keyDown"});
    await send("Input.dispatchKeyEvent", {...key, type: "keyUp"});
  }
  async function set(selector, value, event = "input") {
    await evaluate("(() => { const el = document.querySelector(" + JSON.stringify(selector) + "); el.value = " +
      JSON.stringify(value) + "; el.dispatchEvent(new Event(" + JSON.stringify(event) + ", {bubbles:true})); })()");
  }
  async function load(file) {
    const {root: base} = await send("DOM.getDocument");
    const {nodeId} = await send("DOM.querySelector", {nodeId: base.nodeId, selector: "#replay-file"});
    await send("DOM.setFileInputFiles", {nodeId, files: [file]});
  }
  async function text(selector) {
    return evaluate("document.querySelector(" + JSON.stringify(selector) + ").textContent");
  }
  async function shot(name) {
    const image = await send("Page.captureScreenshot", {format: "png", captureBeyondViewport: false});
    await writeFile(path.join(output, name), Buffer.from(image.data, "base64"));
  }
  async function size(width, height, mobile = false) {
    await send("Emulation.setDeviceMetricsOverride", {width, height, deviceScaleFactor: 1, mobile});
  }

  await send("Network.enable");
  await send("Runtime.enable");
  await send("Page.enable");
  await send("Network.emulateNetworkConditions", {offline: true, latency: 0, downloadThroughput: 0, uploadThroughput: 0});
  await send("Browser.setDownloadBehavior", {behavior: "allow", downloadPath: output});
  await size(1440, 960);
  await send("Page.navigate", {url: entry});
  await wait(async () => await text("#profile") === "Certified controller parameters", "offline app startup");
  await shot("range.png");
  await click('[data-mode="replay"]');
  const deferredReplay = await readFile(replay, "utf8");
  await evaluate(`(() => {
    const input = document.querySelector("#replay-file");
    const file = new File([${JSON.stringify(deferredReplay)}], "slow-replay.json");
    const contents = ${JSON.stringify(deferredReplay)};
    file.text = () => new Promise(resolve => {
      window.finishReplayRead = () => resolve(contents);
    });
    const transfer = new DataTransfer();
    transfer.items.add(file);
    input.files = transfer.files;
    input.dispatchEvent(new Event("change", {bubbles: true}));
  })()`);
  await click('[data-mode="pilot"]');
  await evaluate("window.finishReplayRead(); delete window.finishReplayRead;");
  assert.equal(await evaluate(`document.querySelector('[data-mode="pilot"]').getAttribute("aria-pressed")`), "true");
  assert.equal(await text("#overlay-title"), "Ready for launch");
  assert.equal(await text("#message"), "");
  steps.push("A slow replay import cannot override a later mode selection");
  await space();
  await wait(async () => await text("#stage-status") === "IN FLIGHT", "keyboard launch");
  await wait(async () => await text("#stage-status") === "CONTACT", "human terminal outcome");
  const terminalTime = await text("#time");
  await space();
  assert.equal(await text("#time"), terminalTime);
  await click("#launch");
  await click("#range");
  await delay(180);
  await click("#end");
  assert.equal(await text("#stage-status"), "ENDED");
  await click("#export");
  const pilotRecord = await wait(async () => (await readdir(output)).find(s => /^pulse-flight-.*\.json$/.test(s)), "pilot export");
  const pilotPath = path.join(output, pilotRecord);
  const pilotExport = JSON.parse(await readFile(pilotPath, "utf8"));
  assert.match(pilotExport.actions, /1/, "pointer pulse was absent from the applied trace");
  await rm(pilotPath);
  steps.push("Offline startup, keyboard launch, terminal state, pointer pulse and explicit end");

  await click('[data-mode="agent"]');
  await set("#objective", "collect");
  await set("#gravity", "3");
  await set("#gap", "112");
  await set("#rate", "4", "change");
  await click("#launch");
  await wait(async () => Number(await text("#gates")) >= 2 && Number(await text("#cells")) >= 2, "frame agent collects");
  assert.match(await text("#altitude"), /\d+–\d+ u/);
  assert.match(await text("#clearance"), /^\d+ u$/);
  await shot("agent.png");
  await click('[data-mode="pilot"]');
  assert.match(await text("#message"), /End the current flight/);
  await click("#pause");
  assert.equal(await text("#stage-status"), "PAUSED");
  const held = await text("#time");
  await delay(120);
  assert.equal(await text("#time"), held);
  await click("#pause");
  await wait(async () => await text("#time") !== held, "resume did not advance");
  await evaluate("(() => { const until = performance.now() + 1250; while (performance.now() < until) {} })()");
  await wait(async () => await text("#stage-status") === "PAUSED" &&
    (await text("#message")).includes("timing interruption"), "blocked frame must interrupt flight");
  await click("#pause");
  await click("#end");
  await click("#export");
  const downloaded = await wait(async () => (await readdir(output)).find(s => /^pulse-flight-.*\.json$/.test(s)), "record download");
  const exportPath = path.join(output, downloaded);
  const exported = JSON.parse(await readFile(exportPath, "utf8"));
  assert(exported.segmented && exported.events.some(e => e.kind === "pause"));
  assert.deepEqual(exported.events.map(e => e.kind), ["launch", "rate", "pause", "resume", "timing", "resume", "end"]);
  await load(exportPath);
  await wait(async () => (await text("#message")).includes("Segment recorded"), "segmented replay import");
  steps.push("Frame-only collection, pause and resume, and recorded interruption after an injected long frame");

  const invalidLifecycle = path.join(output, "invalid-lifecycle.json");
  const altered = {...exported, events: exported.events.filter(e => e.kind !== "timing")};
  await writeFile(invalidLifecycle, JSON.stringify(altered));
  await load(invalidLifecycle);
  await wait(async () => (await text("#message")).includes("lifecycle"), "invalid resume acceptance");
  await rm(invalidLifecycle);
  steps.push("Export and import survived a real interruption; a resume without its pause was rejected");

  await load(replay);
  await wait(async () => await text("#message") === "Replay verified.", "native replay import");
  await set("#seek", "3840");
  assert.equal(await text("#position"), "3840 / 3840");
  assert.equal(await text("#gates"), "30");
  assert.equal(await text("#cells"), "00");
  await set("#seek", "3839");
  await click("#pause");
  await wait(async () => await text("#stage-status") === "COMPLETE", "normal replay completion");
  const corrupt = path.join(output, "invalid-replay.json");
  const bad = JSON.parse(await readFile(replay, "utf8"));
  bad.outcome.cells = 1;
  await writeFile(corrupt, JSON.stringify(bad));
  await load(corrupt);
  await wait(async () => (await text("#message")).includes("Import rejected"), "invalid replay rejection");
  await rm(corrupt);
  steps.push("Cross-runtime avoidance replay, seek, completion and semantic import rejection");

  await click('[data-mode="agent"]');
  await set("#objective", "avoid");
  await click("#launch");
  await wait(async () => Number(await text("#gates")) >= 2, "frame agent avoidance progress");
  assert.equal(await text("#cells"), "00");
  await click("#end");
  if (campaignRequested) {
    const specification = JSON.parse(await readFile(path.join(root, "tests/fixtures/browser-campaign.json"), "utf8"));
    const campaign = path.join(output, "campaign");
    await mkdir(campaign);
    const caseResults = [];
    for (const test of specification.cases) {
      await set("#objective", test.mode);
      await set("#gravity", test.gravity);
      await set("#gap", test.gap);
      await set("#seed", test.seed);
      await set("#sensor", test.sensor);
      await set("#rate", specification.rate, "change");
      const filesBefore = new Set(await readdir(output));
      const started = performance.now();
      await click("#launch");
      await wait(async () => Number(await text("#gates")) >= specification.minimum_passes,
                 test.id + " did not make sufficient progress", 30000);
      await click("#end");
      await click("#export");
      const file = await wait(async () => (await readdir(output)).find(
        name => /^pulse-flight-.*\.json$/.test(name) && !filesBefore.has(name)
      ), test.id + " export missing");
      await rename(path.join(output, file), path.join(campaign, test.id + ".json"));
      caseResults.push({id: test.id, elapsed_ms: Math.round(performance.now() - started)});
    }
    const source = spawnSync("git", ["rev-parse", "HEAD"], {encoding: "utf8"});
    assert.equal(source.status, 0);
    await writeFile(path.join(campaign, "run.json"), JSON.stringify({
      schema: specification.schema, source: source.stdout.trim(), rate: specification.rate,
      browser: (await send("Browser.getVersion")).product, cases: caseResults
    }, null, 2) + "\n");
    steps.push("Six offline rendered-frame cases exported for scalar replay");
  }
  await size(390, 844, true);
  await send("Page.reload");
  await wait(async () => await text("#stage-status") === "STANDBY", "clean reload");
  assert.equal(await evaluate("document.documentElement.scrollWidth"), 390);
  await shot("mobile.png");
  assert.deepEqual(errors, []);
  assert(!requests.some(url => /^https?:/.test(url)), "unexpected network request");
  steps.push("Frame-only avoidance, mobile viewport, clean reload, and zero external network requests");

  const commit = spawnSync("git", ["rev-parse", "HEAD"], {encoding: "utf8"}).stdout.trim();
  await writeFile(path.join(output, "browser-check.json"), JSON.stringify({
    source: commit, browser: await send("Browser.getVersion"), elapsed_ms: Math.round(performance.now() - started),
    demo_source: bad.source, steps, external_requests: [], runtime_errors: []
  }, null, 2) + "\n");
  for (const step of steps) console.log(step);
} catch (error) {
  await writeFile(path.join(output, "chrome-failure.log"), chromeLog);
  console.error(chromeLog);
  throw error;
} finally {
  socket?.close();
  child.kill("SIGTERM");
  for (let i = 0; i < 25 && child.exitCode === null && child.signalCode === null; i++) await delay(50);
  await rm(profile, {recursive: true, force: true, maxRetries: 3});
}
