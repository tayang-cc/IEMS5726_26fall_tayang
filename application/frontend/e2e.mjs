// Real Chrome interaction via the running isolated localhost DevTools endpoint.
// No browser library or external website; screenshots come from actual DOM/model results.
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
const root = fileURLToPath(new URL("../../", import.meta.url));
const runId = process.argv[2] ?? "browser-001";
if (!/^browser-\d{3}$/.test(runId))
  throw new Error("Use a fresh browser-NNN run id");
const output = path.join(root, "results/p5_app", runId);
if (fs.existsSync(output))
  throw new Error("Keep the earlier browser acceptance directory");
fs.mkdirSync(output, { recursive: true });
const targets = await (await fetch("http://127.0.0.1:9226/json/list")).json();
const target = targets.find((r) => r.type === "page");
if (!target) throw new Error("Start the isolated acceptance Chrome first");
const ws = new WebSocket(target.webSocketDebuggerUrl);
await new Promise((resolve, reject) => {
  ws.addEventListener("open", resolve, { once: true });
  ws.addEventListener("error", reject, { once: true });
});
let id = 0;
const pending = new Map(),
  errors = [],
  requests = [],
  responses = [];
ws.addEventListener("message", (event) => {
  const message = JSON.parse(String(event.data));
  if (message.id) {
    const request = pending.get(message.id);
    if (request) {
      pending.delete(message.id);
      message.error
        ? request.reject(new Error(JSON.stringify(message.error)))
        : request.resolve(message.result);
    }
  } else if (message.method === "Runtime.exceptionThrown")
    errors.push(message.params.exceptionDetails);
  else if (message.method === "Network.requestWillBeSent")
    requests.push(message.params.request.url);
  else if (message.method === "Network.responseReceived")
    responses.push({
      url: message.params.response.url,
      status: message.params.response.status,
    });
});
function send(method, params = {}) {
  return new Promise((resolve, reject) => {
    const key = ++id;
    pending.set(key, { resolve, reject });
    ws.send(JSON.stringify({ id: key, method, params }));
  });
}
async function evaluate(expression) {
  const result = await send("Runtime.evaluate", {
    expression,
    returnByValue: true,
    awaitPromise: true,
  });
  if (result.exceptionDetails)
    throw new Error(JSON.stringify(result.exceptionDetails));
  return result.result.value;
}
const delay = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
async function waitFor(expression, timeout = 60000) {
  const start = Date.now();
  while (Date.now() - start < timeout) {
    if (await evaluate(expression)) return;
    await delay(200);
  }
  throw new Error("Timed out waiting for: " + expression);
}
async function screenshot(name) {
  const layout = await send("Page.getLayoutMetrics");
  const size = layout.cssContentSize;
  const shot = await send("Page.captureScreenshot", {
    format: "png",
    fromSurface: true,
    captureBeyondViewport: true,
    clip: { x: 0, y: 0, width: size.width, height: size.height, scale: 1 },
  });
  fs.writeFileSync(
    path.join(output, name + ".png"),
    Buffer.from(shot.data, "base64"),
  );
  return { name: name + ".png", width: size.width, height: size.height };
}
const shots = [];
try {
  await send("Page.enable");
  await send("Runtime.enable");
  await send("Network.enable");
  await send("Emulation.setDeviceMetricsOverride", {
    width: 1440,
    height: 1100,
    deviceScaleFactor: 1,
    mobile: false,
  });
  await send("Page.navigate", { url: "http://127.0.0.1:8000" });
  await waitFor(
    `document.querySelector('textarea') && !document.querySelector('.busy-banner')`,
  );
  await evaluate(
    `[...document.querySelectorAll('button')].find(b=>b.textContent.includes('Generate a real plan')).click()`,
  );
  await waitFor(
    `document.querySelector('.result-card') && !document.querySelector('.busy-banner')`,
  );
  const liveText = await evaluate(
    `document.querySelector('.result-card').innerText`,
  );
  if (!liveText.includes("Valid itinerary") || !liveText.includes("87.64"))
    throw new Error("Live default scenario failed: " + liveText);
  shots.push(await screenshot("planner_live"));
  const directory = path.join(root, "results/p4_test/test-001/tasks/E2");
  const successful = fs
    .readdirSync(directory)
    .sort()
    .find(
      (name) =>
        JSON.parse(fs.readFileSync(path.join(directory, name), "utf8"))
          .assessment.plan,
    );
  const replayId = successful.replace(/\.json$/, "");
  await evaluate(
    `[...document.querySelectorAll('nav button')].find(b=>b.textContent.includes('Model Arena')).click()`,
  );
  await waitFor(`document.querySelector('.arena-controls select')`);
  await evaluate(
    `(()=>{const select=document.querySelector('.arena-controls select');select.value=${JSON.stringify(replayId)};select.dispatchEvent(new Event('change',{bubbles:true}));})()`,
  );
  await evaluate(
    `[...document.querySelectorAll('button')].find(b=>b.textContent.includes('Load replay')).click()`,
  );
  await waitFor(
    `document.querySelectorAll('.arena-grid .result-card').length===2 && !document.querySelector('.busy-banner')`,
  );
  const arenaText = await evaluate(
    `document.querySelector('.arena-grid').innerText`,
  );
  if (
    !arenaText.includes("REPLAY") ||
    !arenaText.includes("Valid itinerary") ||
    !arenaText.includes("Incomplete / invalid")
  )
    throw new Error("Arena labels/outcomes missing");
  shots.push(await screenshot("arena_replay"));
  await evaluate(
    `[...document.querySelectorAll('nav button')].find(b=>b.textContent.includes('Data & Experiments')).click()`,
  );
  await waitFor(
    `document.querySelectorAll('.evaluation-table tbody tr').length===4 && document.querySelectorAll('.eda-figure img').length===3 && [...document.querySelectorAll('img')].every(i=>i.complete&&i.naturalWidth>0)`,
  );
  const analyticsText = await evaluate(
    `document.querySelector('main').innerText`,
  );
  if (!analyticsText.includes("49/170") || !analyticsText.includes("23/30"))
    throw new Error("Actual test denominators missing");
  shots.push(await screenshot("analytics"));
  for (const [label, count, expected] of [
    ["Requests & tools", 2, "Constructed requests"],
    ["Training representation", 2, "346 assistant targets"],
  ]) {
    await evaluate(`[...document.querySelectorAll('.eda-tabs button')].find(b=>b.textContent.includes(${JSON.stringify(label)})).click()`);
    await waitFor(`document.querySelectorAll('.eda-figure img').length===${count} && [...document.querySelectorAll('img')].every(i=>i.complete&&i.naturalWidth>0)`);
    const text = await evaluate(`document.querySelector('.data-explorer').innerText`);
    if (!text.includes(expected)) throw new Error("EDA content missing: " + expected);
    shots.push(await screenshot(label === "Requests & tools" ? "data_requests" : "data_representation"));
  }
  await send("Emulation.setDeviceMetricsOverride", {
    width: 390,
    height: 844,
    deviceScaleFactor: 1,
    mobile: true,
  });
  await evaluate(
    `[...document.querySelectorAll('nav button')].find(b=>b.textContent.includes('Travel Planner')).click()`,
  );
  await delay(300);
  const dimensions = await evaluate(
    `({width:document.documentElement.clientWidth,scroll:document.documentElement.scrollWidth})`,
  );
  if (dimensions.scroll > dimensions.width + 1)
    throw new Error(
      "Mobile horizontal overflow: " + JSON.stringify(dimensions),
    );
  shots.push(await screenshot("planner_mobile"));
  await evaluate(`[...document.querySelectorAll('nav button')].find(b=>b.textContent.includes('Data & Experiments')).click()`);
  await waitFor(`document.querySelectorAll('.eda-figure img').length===3 && [...document.querySelectorAll('img')].every(i=>i.complete&&i.naturalWidth>0)`);
  for (const label of ["Source & processing", "Requests & tools", "Training representation"]) {
    await evaluate(`[...document.querySelectorAll('.eda-tabs button')].find(b=>b.textContent.includes(${JSON.stringify(label)})).click()`);
    await waitFor(`[...document.querySelectorAll('img')].every(i=>i.complete&&i.naturalWidth>0)`);
    const size = await evaluate(`({width:document.documentElement.clientWidth,scroll:document.documentElement.scrollWidth})`);
    if (size.scroll > size.width + 1) throw new Error("Mobile EDA overflow: " + label);
  }
  shots.push(await screenshot("data_mobile"));
  const external = requests.filter(
    (url) =>
      !url.startsWith("http://127.0.0.1:8000/") &&
      !url.startsWith("data:") &&
      !url.startsWith("about:"),
  );
  const failed = responses.filter((r) => r.status >= 400);
  if (errors.length || external.length || failed.length)
    throw new Error(JSON.stringify({ errors, external, failed }));
  const receipt = {
    status: "PASS",
    checked_at_utc: new Date().toISOString(),
    browser: await send("Browser.getVersion"),
    checks: [
      "actual default live SFT plan validated",
      "two-model replay and live/replay labels",
      "actual independent metric denominators and all figures",
      "390px mobile layout without horizontal overflow",
    ],
    chosen_replay_task: replayId,
    live_visible_total_yuan: 87.64,
    screenshots: shots,
    javascript_exceptions: errors,
    unexpected_external_page_requests: external,
    http_errors: failed,
    page_requests: requests,
    limits: [
      "This is a successful demonstration example, not average task accuracy",
      "Page network requests observed; Python outbound guard recorded separately",
    ],
  };
  fs.writeFileSync(
    path.join(output, "acceptance.json"),
    JSON.stringify(receipt, null, 2) + "\n",
  );
  console.log(JSON.stringify(receipt));
} catch (error) {
  await screenshot("failure").catch(() => {});
  fs.writeFileSync(
    path.join(output, "failure.json"),
    JSON.stringify(
      { error: String(error), errors, requests, responses },
      null,
      2,
    ) + "\n",
  );
  throw error;
} finally {
  ws.close();
}
