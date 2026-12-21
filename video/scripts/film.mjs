// Records the live game on AWS in three windows at once (phone, projector, admin)
// through the Chrome DevTools protocol, and acts like a person: types, clicks, holds fire.
// Every click is logged with its position and time so the video can draw a cursor on it.
//
// Needs Chrome started with --remote-debugging-port=9222 and an admin logged in there.
// Usage: node scripts/film.mjs <base-url> <kubeconfig>
import fs from "node:fs";
import path from "node:path";
import {execFile} from "node:child_process";

const [BASE, KUBECONFIG] = process.argv.slice(2);
const OUT = path.resolve("rec-raw");
const ver = await (await fetch("http://127.0.0.1:9222/json/version")).json();
const ws = new WebSocket(ver.webSocketDebuggerUrl);
await new Promise((r) => (ws.onopen = r));

let id = 0;
const waiting = new Map();
const handlers = new Map(); // sessionId -> fn(method, params)
ws.onmessage = (m) => {
  const d = JSON.parse(m.data);
  if (d.id && waiting.has(d.id)) {
    waiting.get(d.id)(d);
    waiting.delete(d.id);
  } else if (d.method && d.sessionId && handlers.has(d.sessionId)) {
    handlers.get(d.sessionId)(d.method, d.params);
  }
};
const send = (method, params = {}, sessionId) =>
  new Promise((res, rej) => {
    const n = ++id;
    waiting.set(n, (d) => (d.error ? rej(new Error(method + ": " + d.error.message)) : res(d.result)));
    ws.send(JSON.stringify({id: n, method, params, ...(sessionId ? {sessionId} : {})}));
  });
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

const T0 = Date.now();
const now = () => (Date.now() - T0) / 1000;
const events = [];
const log = (cam, kind, extra = {}) => {
  events.push({cam, kind, t: +now().toFixed(3), ...extra});
  console.log(now().toFixed(1).padStart(6), cam, kind, extra.label || "");
};

async function camera(name, url, w, h, mobile, contextId) {
  const {targetId} = await send("Target.createTarget", {
    url: "about:blank", newWindow: true, ...(contextId ? {browserContextId: contextId} : {}),
  });
  const {sessionId} = await send("Target.attachToTarget", {targetId, flatten: true});
  const dir = path.join(OUT, name);
  fs.rmSync(dir, {recursive: true, force: true});
  fs.mkdirSync(dir, {recursive: true});
  const frames = [];
  handlers.set(sessionId, (method, p) => {
    if (method !== "Page.screencastFrame") return;
    const file = `f${String(frames.length).padStart(5, "0")}.jpg`;
    fs.writeFileSync(path.join(dir, file), Buffer.from(p.data, "base64"));
    frames.push({file, t: (Date.now() - T0) / 1000});
    send("Page.screencastFrameAck", {sessionId: p.sessionId}, sessionId).catch(() => {});
  });
  await send("Page.enable", {}, sessionId);
  await send("Runtime.enable", {}, sessionId);
  await send("Emulation.setDeviceMetricsOverride",
    {width: w, height: h, deviceScaleFactor: mobile ? 2 : 1, mobile}, sessionId);
  await send("Emulation.setFocusEmulationEnabled", {enabled: true}, sessionId);
  await send("Page.navigate", {url}, sessionId);
  await sleep(2500);
  const cam = {name, sessionId, frames, dir, w, h};
  cam.start = () => send("Page.startScreencast",
    {format: "jpeg", quality: 82, maxWidth: w * (mobile ? 2 : 1), maxHeight: h * (mobile ? 2 : 1)},
    sessionId);
  cam.stop = () => send("Page.stopScreencast", {}, sessionId);
  cam.eval = async (expr) =>
    (await send("Runtime.evaluate", {expression: expr, returnByValue: true, awaitPromise: true},
      sessionId)).result.value;
  cam.center = async (sel) => cam.eval(`(()=>{const e=document.querySelector(${JSON.stringify(sel)});
    if(!e) return null; e.scrollIntoView({block:'center'}); const r=e.getBoundingClientRect();
    return {x:r.left+r.width/2,y:r.top+r.height/2,w:r.width,h:r.height};})()`);
  cam.mouse = (type, x, y) => send("Input.dispatchMouseEvent",
    {type, x, y, button: "left", clickCount: type === "mouseMoved" ? 0 : 1}, sessionId);
  cam.click = async (sel, label) => {
    const c = await cam.center(sel);
    if (!c) throw new Error(name + ": no element " + sel);
    log(name, "click", {x: c.x, y: c.y, w: cam.w, h: cam.h, label});
    await cam.mouse("mouseMoved", c.x, c.y);
    await cam.mouse("mousePressed", c.x, c.y);
    await sleep(90);
    await cam.mouse("mouseReleased", c.x, c.y);
    return c;
  };
  cam.hold = async (sel, label) => {
    const c = await cam.center(sel);
    log(name, "holdStart", {x: c.x, y: c.y, w: cam.w, h: cam.h, label});
    await cam.mouse("mouseMoved", c.x, c.y);
    await cam.mouse("mousePressed", c.x, c.y);
    return async () => {
      await cam.mouse("mouseReleased", c.x, c.y);
      log(name, "holdEnd", {x: c.x, y: c.y, w: cam.w, h: cam.h});
    };
  };
  cam.type = async (text) => {
    for (const ch of text) {
      await send("Input.insertText", {text: ch}, sessionId);
      await sleep(85 + Math.random() * 70);
    }
  };
  cam.selectAll = () => cam.eval("document.activeElement && document.activeElement.select && document.activeElement.select()");
  return cam;
}

function kubectl(args) {
  return new Promise((res) =>
    execFile("kubectl", args, {env: {...process.env, KUBECONFIG}}, (e, out, err) =>
      res((out || "") + (err || ""))));
}

// --- set up the three cameras -------------------------------------------------
const {browserContextId: fresh} = await send("Target.createBrowserContext", {});
const phone = await camera("phone", BASE + "/play", 390, 844, true, fresh);
const board = await camera("board", BASE + "/board", 1920, 1080, false);
const admin = await camera("admin", BASE + "/admin", 1600, 900, false);
if (!(await admin.eval("!!document.getElementById('bStart')"))) {
  console.error("admin is not logged in in this Chrome profile");
  process.exit(2);
}
// a clean start: the last round's result must not linger on the projector
await admin.eval("document.getElementById('bReset') && !document.getElementById('bReset').disabled && document.getElementById('bReset').click()");
await sleep(2500);

await Promise.all([phone.start(), board.start(), admin.start()]);
log("all", "recording");

// --- the scene ---------------------------------------------------------------
await sleep(2500);
await phone.click("#name", "Name field");
await sleep(300);
await phone.type("Ayesha");
await sleep(500);
await phone.click("#joinBtn", "Join the fight");
await sleep(3000);

await admin.click("#botCount", "How many bots");
await admin.selectAll();
await admin.type("12");
await sleep(400);
await admin.click("#botSet", "Set bots");
await sleep(2500);

await admin.click("#msg", "Announcement");
await admin.type("Welcome to Tap Storm! Phones out.");
await sleep(400);
await admin.click("#msgForm button[type=submit]", "Send");
await sleep(4000);

await admin.click("#bStart", "Start round");
log("all", "roundStart");
await sleep(2000);

let release = await phone.hold("#fire", "Hold to fire");
await sleep(24000); // warm-up and the first part of the battle
await release();
await sleep(300);
await phone.click("#power", "Power-up x5");
await sleep(400);
release = await phone.hold("#fire", "Hold to fire");

await sleep(8000);
// self-healing on camera: remove one API pod in the middle of the battle
const pods = (await kubectl(["-n", "storm", "get", "pods", "-l", "app=storm-api",
  "-o", "jsonpath={range .items[*]}{.metadata.name}{\"\\n\"}{end}"])).trim().split("\n").filter(Boolean);
if (pods.length) {
  const victim = pods[pods.length - 1];
  log("all", "podDeleted", {label: victim});
  console.log(await kubectl(["-n", "storm", "delete", "pod", victim, "--wait=false"]));
}
await sleep(14000);
await admin.click("#msg", "Announcement");
await admin.type("Final 20 seconds, push!");
await admin.click("#msgForm button[type=submit]", "Send");
await sleep(26000);
await release();

// wait for OVER, then save
for (let i = 0; i < 40; i++) {
  if (await admin.eval("!document.getElementById('bSave').disabled")) break;
  await sleep(1000);
}
log("all", "roundOver");
await sleep(5000);
await admin.click("#bSave", "Save results to S3");
await sleep(3000);
await phone.eval("window.scrollTo({top: 400, behavior: 'smooth'})");
await sleep(4000);
await phone.eval("window.scrollTo({top: 0, behavior: 'smooth'})");
await sleep(3000);

await Promise.all([phone.stop(), board.stop(), admin.stop()]);
log("all", "stopped");
await sleep(800);

for (const cam of [phone, board, admin]) {
  fs.writeFileSync(path.join(cam.dir, "frames.json"), JSON.stringify(cam.frames));
  console.log(cam.name, cam.frames.length, "frames");
}
fs.writeFileSync(path.join(OUT, "events.json"), JSON.stringify(events, null, 1));
await send("Target.disposeBrowserContext", {browserContextId: fresh}).catch(() => {});
process.exit(0);
