// Records the demo video frame by frame.
//
//   node tools/demo/record.cjs record   # run once against the real API (localhost:8000),
//                                        # saving its answers to tools/demo/recording.json
//   node tools/demo/record.cjs render <frames-dir> [fps]
//                                        # replay those answers and screenshot every frame
//
// Needs: `npm i playwright` (Chromium), a static server on :8010 serving the repo root
// (python -m http.server 8010), and for `record` the Bhashify API on :8000.
// Time is Playwright's fake clock, advanced exactly one frame at a time, so the result is
// smooth and identical on every run. Model answers are real, recorded from the API.
const fs = require("fs");
const path = require("path");
const { chromium } = require("playwright");

const [mode = "render", outDir = "frames", fpsArg = "30"] = process.argv.slice(2);
const FPS = Number(fpsArg);
const STAGE = "http://localhost:8010/tools/demo/stage.html";
const API = "http://localhost:8000";
const REC = path.join(__dirname, "recording.json");
const START = new Date("2026-11-28T10:30:00");          // "yesterday" = Fri 27 Nov

// chrome.* stand-ins for the two extension frames (the real code runs on top of them).
const STUBS = () => {
  const ev = () => ({ addListener() {} });
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  if (location.pathname.endsWith("/extension/sidepanel.html")) {
    window.__panelListeners = [];
    window.chrome = {
      storage: {
        sync: { get: async () => ({ server: location.origin }), set: async () => {}, remove: async () => {} },
        session: { get: async () => ({}), set: async () => {}, remove: async () => {}, onChanged: ev() },
      },
      runtime: { onMessage: { addListener: (f) => window.__panelListeners.push(f) } },
      tabs: {
        query: async () => [{ id: 1, url: "https://web.whatsapp.com/", windowId: 1 }],
        sendMessage: (_id, msg) => window.parent.__chatAsk(msg),
        onActivated: ev(), update() {}, create() {},
      },
      permissions: { request: async () => true, contains: async () => true },
      scripting: {},
    };
    // Show the "Summarizing…" state for as long as a typical real request takes.
    const realFetch = window.fetch.bind(window);
    window.fetch = async (url, opts) => {
      if (/summarize/.test(url)) await sleep(1800);
      else if (/translate/.test(url)) await sleep(800);
      return realFetch(url, opts);
    };
  }
  if (location.pathname.endsWith("/tools/demo/chat.html")) {
    const listeners = [];
    window.__ask = (msg) => new Promise((resolve) => {
      for (const f of listeners) if (f(msg, {}, resolve) === true) return;
    });
    window.chrome = {
      runtime: {
        onMessage: { addListener: (f) => listeners.push(f) },
        sendMessage: async (msg) => {
          if (msg.type === "progress") { window.parent.__panelEmit(msg); return; }
          if (msg.type === "translate") {
            await sleep(800);
            const res = await fetch("/api/translate/stream", {
              method: "POST", headers: { "Content-Type": "application/json" },
              body: JSON.stringify({ text: msg.text.slice(0, 1500), mode: "translate" }),
            });
            let english = "", script = null;
            for (const block of (await res.text()).split("\n\n")) {
              const ev = (block.match(/^event: (.*)$/m) || [])[1];
              const data = (block.match(/^data: (.*)$/m) || [])[1];
              if (!data) continue;
              const d = JSON.parse(data);
              if (ev === "token") english += d.text;
              if (ev === "meta") script = d.telugu_script;
            }
            return { ok: true, english: english.trim(), teluguScript: script };
          }
        },
      },
    };
  }
};

(async () => {
  const recording = fs.existsSync(REC) ? JSON.parse(fs.readFileSync(REC, "utf8")) : {};
  const browser = await chromium.launch();
  const context = await browser.newContext({ viewport: { width: 1280, height: 720 }, deviceScaleFactor: 1, locale: "en-US", colorScheme: "dark" });
  await context.clock.install({ time: START });
  await context.addInitScript(STUBS);

  let pending = 0;
  await context.route("**/api/**", async (route) => {
    const req = route.request();
    const url = new URL(req.url());
    const key = `${req.method()} ${url.pathname} ${req.postData() || ""}`;
    pending++;
    try {
      const good = recording[key] && recording[key].status === 200 && !/event: error/.test(recording[key].body);
      if (mode === "record" && !good) {
        // DEMO_MODEL=gemini-flash-lite-latest asks Bhashify for a specific model (e.g. when
        // the default model's free daily quota is used up). The recording key stays the same.
        let postData = req.postData();
        if (process.env.DEMO_MODEL && postData && url.pathname !== "/api/health") {
          postData = JSON.stringify({ ...JSON.parse(postData), model: process.env.DEMO_MODEL });
        }
        const res = await route.fetch({ url: API + url.pathname, postData, timeout: 120000 });
        const body = await res.text();
        recording[key] = { status: res.status(), type: res.headers()["content-type"], body };
        fs.writeFileSync(REC, JSON.stringify(recording, null, 1));
        console.log("recorded", req.method(), url.pathname, res.status());
        await route.fulfill({ status: res.status(), contentType: res.headers()["content-type"], body });
      } else {
        const r = recording[key];
        if (!r) console.error("NOT RECORDED:", key.slice(0, 120));
        await route.fulfill(r ? { status: r.status, contentType: r.type, body: r.body }
                              : { status: 500, contentType: "application/json", body: '{"detail":"not recorded"}' });
      }
    } finally { pending--; }
  });

  const page = await context.newPage();
  page.on("pageerror", (e) => console.error("page error:", e.message));
  console.log("goto");
  await page.goto(STAGE);
  console.log("loaded");
  await page.evaluate(() => document.fonts.ready);
  await context.clock.runFor(3000);                     // let the frames load and settle
  while (pending) await new Promise((r) => setTimeout(r, 50));
  await context.clock.runFor(500);
  console.log("start");
  await page.evaluate(() => window.__start());

  if (mode === "render") fs.mkdirSync(outDir, { recursive: true });
  const dt = 1000 / FPS;
  let frame = 0, tail = Math.round(FPS * 0.4);
  for (;;) {
    const state = await page.evaluate((t) => window.render(t), frame * dt);
    if (state.error) { console.error("story error:", state.error); break; }
    if (mode === "render") await page.screenshot({ path: path.join(outDir, `f${String(frame).padStart(5, "0")}.png`) });
    if (state.done && --tail <= 0) break;
    await context.clock.runFor(dt);
    while (pending) await new Promise((r) => setTimeout(r, 50));   // real API calls take real time
    frame++;
    if (frame % (FPS * 2) === 0) console.log(`${(frame / FPS).toFixed(0)} s`, await page.evaluate(() => window.__where || ""), "pending", pending);
    if (frame > FPS * 120) { console.error("too long, stopping"); break; }
  }
  console.log(`${mode}: ${frame} frames, ${(frame / FPS).toFixed(1)} s`);
  await browser.close();
})();
