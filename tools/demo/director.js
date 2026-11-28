// Director for the demo video. tools/demo/record.cjs calls window.render(t) once per frame
// (t in ms, on Playwright's fake clock), so camera moves, the cursor and captions are
// exact functions of time and every take is identical. The extension itself (side panel +
// content script) is the real code, running in the two iframes.
(() => {
  const W = 1280, H = 720;
  const $ = (id) => document.getElementById(id);
  const scene = $("scene"), cursorEl = $("cursor"), ripple = $("ripple"), caption = $("caption");
  const chatFrame = $("chat"), panelFrame = $("panel"), side = $("side");
  const chatWin = () => chatFrame.contentWindow, chatDoc = () => chatFrame.contentDocument;
  const panelDoc = () => panelFrame.contentDocument;

  // ------------------------------------------------------------ state + tweens
  const st = { camX: W / 2, camY: H / 2, camS: 1, curX: 760, curY: 560, curA: 0, panel: 0,
               title: 0, outro: 0, cap: 0, ripple: -1e9 };
  let now = 0;
  const tweens = [];
  const waiters = [];
  const ease = (x) => (x < 0.5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2);   // easeInOutCubic

  function tween(apply, from, to, dur) {
    return new Promise((resolve) => tweens.push({ apply, from, to, t0: now, dur: Math.max(dur, 1), resolve }));
  }
  const prop = (key) => (v) => { st[key] = v; };
  const to = (key, value, dur) => tween(prop(key), st[key], value, dur);
  const wait = (ms) => new Promise((resolve) => waiters.push({ due: now + ms, resolve }));
  const until = (fn, timeout = 20000) => new Promise((resolve, reject) =>
    waiters.push({ check: fn, resolve, due: now + timeout, reject }));

  // ------------------------------------------------------------ geometry (scene coordinates)
  function offsetIn(el) {
    let x = 0, y = 0;
    for (let n = el; n && n !== scene; n = n.offsetParent) { x += n.offsetLeft + (n.clientLeft || 0); y += n.offsetTop + (n.clientTop || 0); }
    return { x, y };
  }
  function rectIn(frame, el) {
    const o = offsetIn(frame);
    const r = el.getBoundingClientRect();
    return { x: o.x + r.left, y: o.y + r.top, w: r.width, h: r.height };
  }
  const center = (r) => ({ x: r.x + r.w / 2, y: r.y + r.h / 2 });

  function clampCam(x, y, s) {
    const hw = W / 2 / s, hh = H / 2 / s;
    return { x: Math.min(Math.max(x, hw), W - hw), y: Math.min(Math.max(y, hh), H - hh) };
  }
  // Zoom so the rect fills `fill` of the screen (capped by maxS), centred on it.
  // The bottom CAP pixels of the screen hold the caption, so zooms frame the target above it.
  const CAP = 120;
  function camOn(r, { maxS = 2, fill = 0.8, dur = 1100, dy = 0 } = {}) {
    const s = Math.min(maxS, (W * fill) / r.w, ((H - CAP) * fill) / r.h);
    const c = clampCam(r.x + r.w / 2, r.y + r.h / 2 + dy + CAP / 2 / s, s);
    return Promise.all([to("camX", c.x, dur), to("camY", c.y, dur), to("camS", s, dur)]);
  }
  const camWide = (dur = 1000) => Promise.all([to("camX", W / 2, dur), to("camY", H / 2, dur), to("camS", 1, dur)]);

  // ------------------------------------------------------------ cursor + captions
  async function moveTo(p, dur = 800) {
    if (st.curA < 1) await to("curA", 1, 200);
    await Promise.all([to("curX", p.x, dur), to("curY", p.y, dur)]);
  }
  async function clickAt(frame, el, dur = 800) {
    await moveTo(center(rectIn(frame, el)), dur);
    st.ripple = now;
    await wait(120);
    el.click();
    await wait(260);
  }
  let step = 0;
  async function say(html, { numbered = true } = {}) {
    if (st.cap > 0) await to("cap", 0, 220);
    caption.querySelector(".txt").innerHTML = html;
    window.__where = html.replace(/<[^>]+>/g, "");
    const badge = caption.querySelector(".step");
    badge.style.display = numbered ? "" : "none";
    if (numbered) badge.textContent = String(++step);
    await to("cap", 1, 320);
  }
  const hush = () => to("cap", 0, 260);

  // ------------------------------------------------------------ render one frame
  function apply() {
    const s = st.camS;
    scene.style.transform = `translate(${W / 2}px, ${H / 2}px) scale(${s}) translate(${-st.camX}px, ${-st.camY}px)`;
    // panel slides in: the chat narrows, the side panel appears from the right
    const pw = Math.round(400 * st.panel);
    chatFrame.style.width = `${1200 - pw}px`;
    side.style.left = `${1200 - pw}px`;
    side.style.opacity = st.panel > 0 ? 1 : 0;
    // cursor and ripple live in screen space, so they keep their size while zooming
    const sx = (st.curX - st.camX) * s + W / 2, sy = (st.curY - st.camY) * s + H / 2;
    cursorEl.style.transform = `translate(${sx - 4}px, ${sy - 3}px)`;
    cursorEl.style.opacity = st.curA;
    const rp = (now - st.ripple) / 520;
    if (rp >= 0 && rp <= 1) {
      ripple.style.left = `${sx}px`; ripple.style.top = `${sy}px`;
      ripple.style.opacity = String(1 - rp);
      ripple.style.transform = `scale(${0.35 + rp * 0.9})`;
    } else ripple.style.opacity = "0";
    caption.style.opacity = st.cap;
    caption.style.transform = `translateX(-50%) translateY(${(1 - st.cap) * 14}px)`;
    $("title").style.opacity = st.title;
    $("outro").style.opacity = st.outro;
    const o = st.outro;
    $("outro").querySelector(".inner").style.transform = `scale(${0.96 + 0.04 * o})`;
  }

  window.render = (t) => {
    now = t;
    for (let i = tweens.length - 1; i >= 0; i--) {
      const tw = tweens[i];
      const p = Math.min(1, (now - tw.t0) / tw.dur);
      tw.apply(tw.from + (tw.to - tw.from) * ease(p));
      if (p >= 1) { tweens.splice(i, 1); tw.resolve(); }
    }
    for (let i = waiters.length - 1; i >= 0; i--) {
      const w = waiters[i];
      let done = false;
      try { done = w.check ? !!w.check() : now >= w.due; } catch { done = false; }
      if (done) { waiters.splice(i, 1); w.resolve(); }
      else if (w.check && now >= w.due) { waiters.splice(i, 1); w.reject(new Error("timed out waiting")); }
    }
    apply();
    return { done: !!window.__done, error: window.__error || null };
  };

  // ------------------------------------------------------------ wiring between the frames
  // (record.cjs injects chrome.* stand-ins; these connect panel <-> chat like Chrome would)
  window.__chatAsk = (msg) => chatWin().__ask(msg);
  window.__panelEmit = (msg) => (panelFrame.contentWindow.__panelListeners || []).forEach((f) => f(msg, {}, () => {}));

  // Smoothly scroll the side panel so `el` sits near the top.
  async function panelScrollTo(el, offset = 70, dur = 900) {
    const se = panelDoc().scrollingElement;
    const target = Math.max(0, Math.min(se.scrollHeight - se.clientHeight, se.scrollTop + el.getBoundingClientRect().top - offset));
    await tween((v) => { se.scrollTop = v; }, se.scrollTop, target, dur);
  }
  const q = (doc, sel) => doc.querySelector(sel);
  const byText = (doc, sel, re) => [...doc.querySelectorAll(sel)].find((n) => re.test(n.textContent));

  // ------------------------------------------------------------ the story
  async function story() {
    st.title = 1;
    // Start with the exam announcement in view (behind the title card).
    byText(chatDoc(), ".message-in", /mid exam/).scrollIntoView({ block: "center" });
    await wait(1700);
    await to("title", 0, 600);

    // 1. the problem
    const pane = q(chatDoc(), "#pane");
    await say("A class group where everyone types <b>Telugu in English letters</b>", { numbered: false });
    const examMsg = byText(chatDoc(), ".message-in", /mid exam/);
    await camOn(rectIn(chatFrame, examMsg), { maxS: 1.75, fill: 0.9, dur: 1200, dy: 40 });
    await wait(1300);
    await say("You don't speak Telugu. <b>What did you miss yesterday?</b>", { numbered: false });
    await wait(1500);
    await Promise.all([camWide(900), hush()]);

    // 2. open the extension
    await say("Open <b>Bhashify</b> next to the chat");
    const icon = $("exticon");
    const ic = offsetIn(icon);
    await camOn({ x: ic.x - 140, y: ic.y - 60, w: 320, h: 180 }, { maxS: 1.6, dur: 800 });
    await moveTo({ x: ic.x + 13, y: ic.y + 13 }, 700);
    st.ripple = now;
    await wait(250);
    await Promise.all([camWide(900), to("panel", 1, 800)]);
    await until(() => q(panelDoc(), "#chat-name") && /ECE-A/.test(q(panelDoc(), "#chat-name").textContent));

    // 3. pick a period and summarize
    await say("Pick a period: <b>yesterday</b>, the last hour, or exact times");
    const presets = q(panelDoc(), "#presets");
    const go = q(panelDoc(), "#go");
    const pr = rectIn(panelFrame, presets), gr = rectIn(panelFrame, go);
    await camOn({ x: pr.x - 10, y: pr.y - 70, w: 420, h: gr.y + gr.h - pr.y + 90 }, { maxS: 1.75, dur: 1000 });
    await clickAt(panelFrame, byText(panelDoc(), ".chip", /^Yesterday$/), 800);
    await wait(450);
    await clickAt(panelFrame, go, 600);
    await Promise.all([say("It scrolls back to the start time <b>by itself</b>", { numbered: false }), camWide(1000)]);
    await until(() => /Summarizing/.test(q(panelDoc(), "#progress").textContent) || q(panelDoc(), "#result .card"));
    await say("…and summarizes everything <b>in English</b>", { numbered: false });
    await until(() => q(panelDoc(), "#result .card"), 30000);
    await to("curA", 0, 300);

    // 4. the summary
    const overview = q(panelDoc(), "#result .card");
    await camOn(rectIn(panelFrame, overview), { maxS: 1.85, fill: 0.85, dur: 900 });
    await wait(2000);
    const important = byText(panelDoc(), "#result .card", /^Important/);
    await say("The important details, with <b>real dates</b>: “repu… monday” → Monday 30 Nov");
    await panelScrollTo(important, 20, 700);
    const firstItems = [...important.querySelectorAll(".item")].slice(0, 2);
    const a = rectIn(panelFrame, firstItems[0]), b = rectIn(panelFrame, firstItems[firstItems.length - 1]);
    await camOn({ x: a.x, y: a.y - 30, w: a.w, h: b.y + b.h - a.y + 30 }, { maxS: 2, fill: 0.85, dur: 850 });
    await wait(2600);

    const forYou = byText(panelDoc(), "#result .card", /^For you/);
    if (forYou) {
      await say("What <b>you</b> need to do", { numbered: false });
      await panelScrollTo(forYou, 120, 700);
      await camOn(rectIn(panelFrame, forYou), { maxS: 2, fill: 0.85, dur: 800 });
      await wait(2200);
    }

    // 5. left-out messages
    const leftOut = q(panelDoc(), ".leftout");
    if (leftOut) {
      await say("Laughs and small talk aren't lost: <b>open and translate</b> them");
      await camWide(700);
      await panelScrollTo(leftOut, 60, 700);
      await camOn(rectIn(panelFrame, leftOut), { maxS: 1.6, fill: 0.85, dur: 900 });
      const toggle = [...leftOut.querySelectorAll(".group-toggle")].find((t) => /laugh|joke|reliev|react|thank/i.test(t.textContent))
        || leftOut.querySelector(".group-toggle");
      await clickAt(panelFrame, toggle, 800);
      await wait(400);
      const tr = toggle.parentElement.querySelector(".originals .linkish");
      if (tr) {
        const box = toggle.parentElement.querySelector(".originals");
        await camOn(rectIn(panelFrame, box), { maxS: 2, fill: 0.7, dur: 800 });
        await clickAt(panelFrame, tr, 600);
        await until(() => { const t = box.querySelector(".tr"); return t && !t.hidden && !/Translating/.test(t.textContent); });
        await wait(2000);
      }
      await to("curA", 0, 250);
    }

    // 6. translate inside the chat
    await say("Or translate any message <b>right in the chat</b>");
    await camWide(1000);
    const payMsg = byText(chatDoc(), ".message-in", /750 rupees/);
    payMsg.scrollIntoView({ block: "center" });
    await wait(200);
    const btn = payMsg.querySelector(".bhashify-btn");
    const bubble = payMsg.querySelector(".bubble");
    await camOn(rectIn(chatFrame, bubble), { maxS: 1.9, fill: 0.75, dur: 850, dy: 30 });
    await moveTo(center(rectIn(chatFrame, bubble)), 700);
    btn.style.opacity = "1";                    // the button appears on hover
    await wait(400);
    await clickAt(chatFrame, btn, 500);
    await until(() => { const r = payMsg.querySelector(".bhashify-result"); return r && !r.classList.contains("loading"); });
    await camOn(rectIn(chatFrame, bubble), { maxS: 1.9, fill: 0.75, dur: 600, dy: 20 });
    await wait(2400);
    await Promise.all([to("curA", 0, 300), hush()]);

    // 7. outro
    await camWide(900);
    await to("outro", 1, 700);
    await wait(2600);
    window.__done = true;
  }

  // Don't return the promise: the caller must not wait for the story (render() drives it).
  window.__start = () => { story().catch((err) => { window.__error = String(err && err.stack || err); }); };
})();
