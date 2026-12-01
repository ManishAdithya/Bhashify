// Bhashify website: the hero, the live demos, reveals; plus server status and the installable app.
const reduce = matchMedia("(prefers-reduced-motion: reduce)").matches;
const introOn = !document.documentElement.classList.contains("nointro");
const INTRO_MS = introOn ? 6100 : 0;

// ------------------------------------------------------------ opening
// Letters rain while the decoder line scrambles; at the end the "అ Bhashify" mark flies onto
// the real logo in the menu bar, which then takes over.
let introGone;
const introEnded = new Promise((r) => (introGone = r));
if (introOn) {
  const intro = document.querySelector(".intro");
  const timers = [];
  const skip = () => {
    timers.forEach(clearTimeout);
    intro.remove();
    document.documentElement.classList.add("nointro");   // --intro becomes 0: the hero starts now
    removeEventListener("keydown", onKey);
    introGone();
  };
  const onKey = (e) => { if (e.key === "Escape") skip(); };
  intro.querySelector(".skip").addEventListener("click", skip);
  addEventListener("keydown", onKey);
  const abc = "అఆఇఈఉకఖగచజటతదనపబమయరలవసహ";
  const others = abc.replace("అ", "");   // the rain has exactly one అ: the one that gets caught
  const rainBox = intro.querySelector(".rain");
  const count = Math.round(Math.min(130, innerWidth / 11));
  for (let i = 0; i < count; i++) {
    const s = document.createElement("span");
    s.textContent = others[Math.floor(Math.random() * others.length)];
    s.style.left = (Math.random() * 97) + "%";
    s.style.setProperty("--d", (Math.random() * 1.4).toFixed(2) + "s");
    s.style.setProperty("--y", Math.round(innerHeight * (0.74 + Math.random() * 0.3)) + "px");
    rainBox.append(s);
  }
  // The one అ: it falls and lands exactly like the other letters. When they fade (2.6s) it
  // glows and bounces once, then flies to its place and grows into the big అ.
  // Heights are in vh, applied by the browser every frame.
  const caught = document.createElement("span");
  caught.className = "caught"; caught.innerHTML = '<span class="c-in">అ</span>';
  const cIn = caught.firstChild;
  caught.style.left = "48vw";
  intro.append(caught);
  const LAND = "calc(80vh - 6px)";
  caught.animate([                                   // the same fall as the rain (rain-fall in style.css)
    { transform: "translateY(-8vh)", easing: "cubic-bezier(.5,0,.75,0)" },
    { transform: "translateY(80vh)", offset: .85 },
    { transform: `translateY(${LAND})` },
  ], { delay: 700, duration: 1100, fill: "both" });
  timers.push(setTimeout(() => {
    caught.classList.add("lit");
    caught.animate([                                 // one bounce where it landed
      { transform: `translateY(${LAND})`, easing: "cubic-bezier(.2,.7,.3,1)" },
      { transform: "translateY(calc(80vh - 70px))", offset: .45, easing: "cubic-bezier(.6,0,.8,.4)" },
      { transform: `translateY(${LAND})` },
    ], { duration: 520, fill: "forwards" });
  }, 2650));
  timers.push(setTimeout(() => {
    const te = intro.querySelector(".imark .te");
    const from = caught.getBoundingClientRect(), to = te.getBoundingClientRect();
    const s = parseFloat(getComputedStyle(te).fontSize) / parseFloat(getComputedStyle(cIn).fontSize);
    const dx = to.left + to.width / 2 - (from.left + from.width / 2), dy = to.top + to.height / 2 - (from.top + from.height / 2);
    const timing = { duration: 800, easing: "cubic-bezier(.6,0,.2,1)", fill: "forwards" };
    caught.animate([
      { transform: `translateY(${LAND})` },
      { transform: `translate(${dx}px, calc(${LAND} + ${dy - 24}px))`, offset: .8 },
      { transform: `translate(${dx}px, calc(${LAND} + ${dy}px))` },
    ], timing);
    cIn.animate([{ scale: "1" }, { scale: String(s * 1.08), offset: .8 }, { scale: String(s) }], timing);
    // When the flight ends, the big అ takes over, drawn the same and with the same glow.
    timers.push(setTimeout(() => {
      Object.assign(te.style, { opacity: 1, textShadow: "var(--glow)" });
      caught.remove();
    }, 820));
  }, 3180));
  // Settled: as "Bhashify" starts to appear, the glow fades out.
  timers.push(setTimeout(() => {
    const te = intro.querySelector(".imark .te");
    te.style.transition = "text-shadow 1.1s ease";
    te.style.textShadow = "0 0 .35em rgba(255, 122, 47, 0), 0 0 .9em rgba(255, 122, 47, 0)";
  }, 4300));
  // Type the terminal line one character at a time; the cursor follows the text.
  const tline = intro.querySelector(".tline"), line = [...tline.dataset.text];
  line.forEach((_, i) => timers.push(setTimeout(() => (tline.textContent = line.slice(0, i + 1).join("")), 100 + i * 38)));
  const scr = intro.querySelector(".tscr");
  const t0 = performance.now();
  (function scramble(now) {
    const t = now - t0;
    if (t > 500 && t < 2300) scr.textContent = Array.from({ length: 16 }, () => abc[Math.floor(Math.random() * abc.length)]).join("");
    if (t < 2350) requestAnimationFrame(scramble);
  })(t0);
  timers.push(setTimeout(() => {
    const mark = intro.querySelector(".imark-in"), logo = document.querySelector(".logo");
    const from = mark.getBoundingClientRect(), to = logo.getBoundingClientRect();
    // Shrink "Bhashify" to the logo's text size; line up their vertical centres.
    const s = parseFloat(getComputedStyle(logo).fontSize) / parseFloat(getComputedStyle(mark.querySelector(".word")).fontSize);
    const dy = to.top + to.height / 2 - (from.top + (from.height * s) / 2);
    mark.animate([{ transform: "none" }, { transform: `translate(${to.left - from.left}px, ${dy}px) scale(${s})` }],
                 { duration: 700, easing: "cubic-bezier(.7,0,.2,1)", fill: "forwards" });
  }, 5400));
  timers.push(setTimeout(() => { intro.remove(); removeEventListener("keydown", onKey); introGone(); }, 6600));
}

// Telugu letter field behind the hero, lit where the cursor is.
const letters = "అఆఇఈఉఊఋఎఏఐఒఓఔకఖగఘచఛజఝటఠడఢణతథదధనపఫబభమయరలవశషసహళ";
const fill = Array.from({ length: 1400 }, () => letters[Math.floor(Math.random() * letters.length)]).join("");
document.querySelectorAll(".field").forEach((f) => (f.textContent = fill));
const hero = document.getElementById("hero");
let tx = 70, ty = 40, cx = 70, cy = 40;
hero.addEventListener("pointermove", (e) => {
  const r = hero.getBoundingClientRect();
  tx = ((e.clientX - r.left) / r.width) * 100; ty = ((e.clientY - r.top) / r.height) * 100;
});
(function glide(t) {
  if (!hero.matches(":hover")) { tx = 60 + Math.sin(t / 2600) * 25; ty = 45 + Math.cos(t / 3100) * 25; }
  cx += (tx - cx) * 0.08; cy += (ty - cy) * 0.08;
  hero.style.setProperty("--mx", cx + "%"); hero.style.setProperty("--my", cy + "%");
  document.querySelectorAll(".field").forEach((f) => { f.style.setProperty("--mx", cx + "%"); f.style.setProperty("--my", cy + "%"); });
  if (!reduce) requestAnimationFrame(glide);
})(0);

// The decoder: type the Telglish, then scramble into Telugu script, then into English.
const samples = [
  ["repu lab cancel anta, sir mail chesaru", "రేపు ల్యాబ్ క్యాన్సిల్ అంట, సర్ మెయిల్ చేశారు", "Tomorrow's lab is cancelled; sir sent an email."],
  ["fee last date 30th, late aithe 500 fine", "ఫీ లాస్ట్ డేట్ 30th, లేట్ అయితే 500 ఫైన్", "The fee deadline is the 30th; ₹500 fine if late."],
  ["ippudu push cheyaku, nenu db changes chestunna", "ఇప్పుడు పుష్ చేయకు, నేను డీబీ చేంజెస్ చేస్తున్నా", "Don't push now, I'm making database changes."],
  ["madhyanam aina ra, attendance pothadi", "మధ్యాహ్నం అయినా రా, అటెండెన్స్ పోతది", "Come at least by the afternoon, or you'll lose attendance."],
];
const outs = ["d-tg", "d-te", "d-en"].map((id) => document.getElementById(id));
outs.forEach((out, k) => {
  for (const sample of samples) {
    const ghost = document.createElement("span");
    ghost.className = "ghost"; ghost.setAttribute("aria-hidden", "true"); ghost.textContent = sample[k];
    out.append(ghost);
  }
  const live = document.createElement("span"); live.className = "live"; out.append(live);
});
const els = outs.map((out) => out.querySelector(".live"));
const glyphs = { te: "అకగచటతపమరలసహ", en: "abcdefghkmnoprstuy" };
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
async function typeIn(el, text, speed = 34) {
  for (let i = 0; i <= text.length; i++) { el.innerHTML = text.slice(0, i) + '<span class="caret"></span>'; await wait(speed); }
  el.textContent = text;
}
async function decode(el, text, ms = 900, set = glyphs.en) {
  const chars = [...text], start = performance.now();
  return new Promise((res) => {
    (function step(now) {
      const p = Math.min(1, (now - start) / ms), shown = Math.floor(p * chars.length);
      // Revealed text, then a short scrambled run at the front edge. Never longer than the
      // final line, so it can't wrap onto an extra line and push anything around.
      const run = chars.slice(shown, shown + 6).map((c) => (c === " " ? c : set[Math.floor(Math.random() * set.length)]));
      el.textContent = chars.slice(0, shown).join("") + run.join("");
      // A few wide random letters can still tip a nearly full line over: then show the real ones.
      if (el.scrollHeight > el.parentElement.clientHeight + 1) el.textContent = chars.slice(0, shown + 6).join("");
      p < 1 ? requestAnimationFrame(step) : res();
    })(start);
  });
}
async function loop() {
  // Start after the opening, or right after it is skipped.
  if (!reduce) await Promise.race([wait(INTRO_MS + 900), introEnded.then(() => wait(700))]);
  for (let n = 0; ; n = (n + 1) % samples.length) {
    const [tg, te, en] = samples[n];
    if (reduce) { els[0].textContent = tg; els[1].textContent = te; els[2].textContent = en; return; }
    els.forEach((e) => (e.textContent = ""));
    await typeIn(els[0], tg); await wait(250);
    await decode(els[1], te, 900, glyphs.te); await wait(250);
    await decode(els[2], en, 1100);
    await wait(3200);
  }
}
loop();

// Tickers: real Telglish lines and their meaning, two rows going opposite ways.
const pairs = [
  ["sare le", "Okay, never mind"], ["repu class unda?", "Is there class tomorrow?"], ["lite teesko", "Relax, forget it"],
  ["nak petku", "Don't pack any for me"], ["em ledu le", "It's nothing"], ["pakka vasta", "I'll definitely come"],
  ["notes pampu ra", "Send the notes, man"], ["scene ledu", "No chance"], ["super ra nuvvu", "Great job (sarcastic)"],
];
const row = (list) => list.map(([a, b]) => `<span><b>${a}</b>→<i>${b}</i></span>`).join("");
document.getElementById("tk1").innerHTML = row(pairs).repeat(2);
const te = ["సరే లే", "రేపు క్లాస్ ఉందా?", "లైట్ తీస్కో", "పక్కా వస్తా", "నోట్స్ పంపు రా", "ఏం లేదు లే"];
document.getElementById("tk2").innerHTML = (te.map((t) => `<span><span class="te">${t}</span></span>`).join("")).repeat(4);

// Section headings: each word fades in from a blur, one after another.
document.querySelectorAll(".sec-head h2").forEach((h) => {
  let i = 0;
  const parts = [];
  h.childNodes.forEach((node) => {
    if (node.nodeType === Node.TEXT_NODE) {
      node.textContent.split(/(\s+)/).forEach((t) => {
        if (!t) return;
        parts.push(/^\s+$/.test(t) ? document.createTextNode(t) : Object.assign(document.createElement("span"), { className: "w", textContent: t }));
      });
    } else {
      const w = document.createElement("span"); w.className = "w"; w.append(node.cloneNode(true)); parts.push(w);
    }
  });
  h.replaceChildren(...parts);
  h.querySelectorAll(".w").forEach((w) => w.style.setProperty("--i", i++));
});

// Tiles: the border light and a slight tilt follow the cursor.
document.querySelectorAll(".tile").forEach((t) => {
  t.addEventListener("pointermove", (e) => {
    const r = t.getBoundingClientRect(), x = (e.clientX - r.left) / r.width, y = (e.clientY - r.top) / r.height;
    t.style.setProperty("--x", x * 100 + "%"); t.style.setProperty("--y", y * 100 + "%");
    if (!reduce) { t.style.setProperty("--rx", (0.5 - y) * 5 + "deg"); t.style.setProperty("--ry", (x - 0.5) * 6 + "deg"); }
  });
  t.addEventListener("pointerleave", () => { t.style.setProperty("--rx", "0deg"); t.style.setProperty("--ry", "0deg"); });
});

// Summary tile: the period chips switch the summary (and cycle on their own).
const chips = [...document.querySelectorAll(".chips button")], sums = [...document.querySelectorAll(".sum-out span")];
let chipAt = 0, chipTouched = false;
const showChip = (k) => { chipAt = k; chips.forEach((c, i) => c.classList.toggle("on", i === k)); sums.forEach((s, i) => s.classList.toggle("on", i === k)); };
chips.forEach((c, i) => c.addEventListener("click", () => { chipTouched = true; showChip(i); }));
if (!reduce) setInterval(() => { if (!chipTouched) showChip((chipAt + 1) % chips.length); }, 2800);

// Translate tile: the message flips between Telglish and English.
const flipper = document.getElementById("flipper");
if (!reduce) setInterval(() => flipper.classList.toggle("en"), 3200);
flipper.addEventListener("click", () => flipper.classList.toggle("en"));

// 02: one switch flips every message, one after another; the summary builds itself.
const chatwin = document.getElementById("chatwin"), sw = document.getElementById("switch");
const bubs = [...chatwin.querySelectorAll(".bub")];
let english = false;
function setEnglish(on) {
  if (on === english) return;
  english = on;
  sw.classList.toggle("en", on);
  sw.querySelectorAll("button").forEach((b) => b.classList.toggle("on", (b.dataset.en === "1") === on));
  bubs.forEach((b, i) => {
    const t = b.querySelector(".t");
    const swap = () => { t.textContent = on ? t.dataset.en : t.dataset.tg; chatwin.classList.toggle("en-mode", on); };
    if (reduce) { swap(); return; }
    setTimeout(() => { b.classList.add("flip"); setTimeout(() => { swap(); b.classList.remove("flip"); }, 250); }, i * 140);
  });
}
sw.querySelectorAll("button").forEach((b) => b.addEventListener("click", () => setEnglish(b.dataset.en === "1")));
const overview = "Tomorrow's DBMS lab is cancelled, but the record is still due Friday. Fees are due by the 30th.";
async function buildSummary() {
  const o = document.getElementById("overview");
  if (reduce) { o.textContent = overview; document.getElementById("sumcol").classList.add("built"); return; }
  await wait(600);
  for (let i = 0; i <= overview.length; i += 2) { o.textContent = overview.slice(0, i); await wait(14); }
  o.textContent = overview;
  document.getElementById("sumcol").classList.add("built");
}

// Section numbers roll through random digits before settling ("01", "02" ...).
function scrambleNum(b) {
  const final = b.dataset.n, t0 = performance.now();
  (function f(now) {
    const p = (now - t0) / 700;
    b.textContent = p >= 1 ? final : [...final].map((c, i) => (p > 0.5 + i * 0.25 ? c : Math.floor(Math.random() * 10))).join("");
    if (p < 1) requestAnimationFrame(f);
  })(t0);
}

// Count-ups, reveals, and what starts when a section comes into view.
const countUp = (el) => {
  const to = +el.dataset.to, t0 = performance.now();
  (function f(now) { const p = Math.min(1, (now - t0) / 1800); el.textContent = Math.round(to * (1 - Math.pow(1 - p, 3))); if (p < 1) requestAnimationFrame(f); })(t0);
};
const io = new IntersectionObserver((es) => es.forEach((e) => {
  if (!e.isIntersecting) return;
  const el = e.target;
  el.classList.add("in"); io.unobserve(el);
  if (!reduce) el.querySelectorAll(".count").forEach(countUp);
  if (!reduce) el.querySelectorAll(".label b").forEach(scrambleNum);
  if (el === chatwin) { buildSummary(); if (!reduce) setTimeout(() => setEnglish(true), 1600); }
}), { threshold: 0.25 });
document.querySelectorAll(".sec-head, .tile, #chatwin, #timeline").forEach((el) => io.observe(el));
if (reduce) document.querySelectorAll(".count").forEach((c) => (c.textContent = c.dataset.to));

// 04: the rail fills as you scroll and each step lights up when the fill reaches it.
const steps = document.getElementById("steps"), isteps = [...steps.querySelectorAll(".istep")];
function rail() {
  const r = steps.getBoundingClientRect(), p = Math.min(1, Math.max(0, (innerHeight * 0.6 - r.top) / r.height));
  steps.style.setProperty("--p", p.toFixed(3));
  isteps.forEach((s) => s.classList.toggle("on", s.offsetTop <= p * r.height + 10));
}
addEventListener("scroll", rail, { passive: true }); rail();

// Copy button.
document.querySelectorAll(".copy").forEach((b) => b.addEventListener("click", async () => {
  try { await navigator.clipboard.writeText(b.dataset.copy); b.classList.add("done"); b.querySelector("span").textContent = "Copied"; }
  catch { b.querySelector("span").textContent = "Select & copy"; }
  setTimeout(() => { b.classList.remove("done"); b.querySelector("span").textContent = "Copy"; }, 1800);
}));

// ------------------------------------------------------------ server status
async function checkStatus() {
  const status = document.getElementById("status");
  const text = document.getElementById("status-text");
  try {
    const res = await fetch("/api/health", { signal: AbortSignal.timeout(60000) });
    const h = await res.json();
    status.className = h.demo_mode ? "status demo" : "status live";
    text.textContent = h.demo_mode ? "demo mode" : "server online";
  } catch {
    status.className = "status off";
    text.textContent = "server offline";
  }
}

checkStatus();

// ------------------------------------------------------------ installable web app
// The service worker makes the site installable and lets it open offline (static/sw.js).
if ("serviceWorker" in navigator) {
  // A page opened by an older version keeps that version's files. When a new service worker
  // takes over, reload once so returning visitors always get the latest site. (Not on a first
  // visit: then there was no older worker, and the page is already the latest.)
  const hadWorker = !!navigator.serviceWorker.controller;
  navigator.serviceWorker.addEventListener("controllerchange", () => {
    if (!hadWorker || sessionStorage.getItem("bh-updated")) return;
    sessionStorage.setItem("bh-updated", "1");
    location.reload();
  });
  window.addEventListener("load", () => {
    navigator.serviceWorker.register("/sw.js")
      .then((reg) => reg.update())          // check for a new version on every visit
      .catch(() => { /* still works as a website */ });
  });
}

const installBtn = document.getElementById("install-app");
const iosTip = document.getElementById("ios-tip");
const installed = () => window.matchMedia("(display-mode: standalone)").matches || navigator.standalone === true;
let deferredPrompt = null;

// Chrome, Edge, Samsung Internet, Android: the browser says when the app can be installed.
window.addEventListener("beforeinstallprompt", (event) => {
  event.preventDefault();              // show our own button instead of the browser's mini bar
  deferredPrompt = event;
  installBtn.hidden = false;
});

window.addEventListener("appinstalled", () => {
  deferredPrompt = null;
  installBtn.hidden = true;
});

// iPhone/iPad Safari has no install prompt: show how to add it to the home screen instead.
const isIos = /iphone|ipad|ipod/i.test(navigator.userAgent)
  || (navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1);
if (isIos && !installed()) installBtn.hidden = false;

installBtn.addEventListener("click", async () => {
  if (deferredPrompt) {
    deferredPrompt.prompt();
    const { outcome } = await deferredPrompt.userChoice;
    deferredPrompt = null;
    if (outcome === "accepted") installBtn.hidden = true;
  } else if (isIos) {
    iosTip.hidden = !iosTip.hidden;
  }
});
iosTip.querySelector(".ios-close").addEventListener("click", () => { iosTip.hidden = true; });
