// Runs inside web.whatsapp.com. Reads the messages of the open chat (only when the side
// panel asks), scrolls up to load older ones, and adds a small "Translate" button to
// incoming messages. Nothing is sent anywhere from here: the side panel or the
// background worker makes the server calls.
(() => {
  if (globalThis.__bhashifyLoaded) return;
  globalThis.__bhashifyLoaded = true;

  const P = globalThis.BhashifyParse;
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

  // ------------------------------------------------------------ reading the chat
  function chatName() {
    const header = document.querySelector("#main header");
    if (!header) return null;
    const el = header.querySelector('span[dir="auto"]') || header.querySelector("[title]");
    return (el?.textContent || el?.getAttribute("title") || "").trim() || null;
  }

  // Sent or received? WhatsApp's message ids start with "true_" for messages you sent and
  // "false_" for ones you received; that has been stable for years, unlike class names
  // (".message-in" / ".message-out" stopped matching for some users). Classes stay as a fallback.
  // WhatsApp changes its internal names, so several signals are tried in turn; the last one
  // (which side of the chat the bubble is on) doesn't depend on any of them.
  function isMine(el) {
    const row = el.closest("[data-id]");
    const id = row?.getAttribute("data-id") || "";
    if (id.startsWith("true_")) return true;
    if (id.startsWith("false_")) return false;
    if (el.closest(".message-out")) return true;
    if (el.closest(".message-in")) return false;
    // Only your own messages carry delivery ticks (or the clock while sending).
    if ((row || el).querySelector('[data-icon^="msg-check"], [data-icon^="msg-dblcheck"], [data-icon="msg-time"], [aria-label=" Read "], [aria-label=" Delivered "], [aria-label=" Sent "]')) return true;
    // Your messages sit on the right half of the chat.
    const chat = document.querySelector("#main")?.getBoundingClientRect();
    const box = el.getBoundingClientRect();
    if (chat && box.width) return box.left + box.width / 2 > chat.left + chat.width / 2;
    return false;
  }

  function messageText(el) {
    // The quoted message of a reply sits in a clickable block: skip it.
    const spans = [...el.querySelectorAll("span.selectable-text")].filter((s) => !s.closest('[role="button"]'));
    const node = spans[spans.length - 1] || el;
    return (node.innerText || "").trim();
  }

  function readRows() {
    const rows = [];
    for (const el of document.querySelectorAll("#main [data-pre-plain-text]")) {
      const meta = P.parsePre(el.getAttribute("data-pre-plain-text"));
      if (!meta) continue;
      const text = messageText(el);
      if (!text) continue;
      const row = el.closest("[data-id]");
      const mine = isMine(el);
      rows.push({
        key: row?.getAttribute("data-id") || `${meta.date} ${meta.time} ${meta.sender} ${text.slice(0, 40)}`,
        time: meta.time,
        date: meta.date,
        sender: mine ? "You" : meta.sender,
        text,
      });
    }
    return rows;
  }

  function scrollableIn(start) {
    for (let el = start; el && el !== document.body; el = el.parentElement) {
      const style = getComputedStyle(el);
      if (/(auto|scroll)/.test(style.overflowY) && el.scrollHeight > el.clientHeight + 10) return el;
    }
    return null;
  }

  function findScroller() {
    const first = document.querySelector("#main [data-pre-plain-text], #main [data-id]");
    const found = first && scrollableIn(first);
    if (found) return found;
    let best = null;
    for (const el of document.querySelectorAll("#main div")) {
      if (el.scrollHeight > el.clientHeight + 10 && /(auto|scroll)/.test(getComputedStyle(el).overflowY)) {
        if (!best || el.scrollHeight > best.scrollHeight) best = el;
      }
    }
    return best;
  }

  // Load older messages until we reach `start` (or WhatsApp has nothing older loaded).
  async function collect({ start, end, max = 3000 }) {
    if (!document.querySelector("#main")) throw new Error("Open a chat in WhatsApp Web first.");
    const seen = new Map();
    const add = () => { for (const r of readRows()) if (!seen.has(r.key)) seen.set(r.key, r); };
    add();

    const scroller = findScroller();
    const fromBottom = scroller ? scroller.scrollHeight - scroller.scrollTop : 0;
    let stale = 0;
    for (let round = 0; scroller && round < 120 && seen.size < max; round++) {
      const earliest = P.toMessages([...seen.values()], navigator.language)[0];
      if (earliest && earliest.time <= start) break;
      const before = seen.size;
      const height = scroller.scrollHeight;
      scroller.scrollTop = 0;
      await sleep(1200);
      add();
      chrome.runtime.sendMessage({ type: "progress", loaded: seen.size, earliest: earliest?.time || null }).catch(() => {});
      if (seen.size === before && scroller.scrollHeight === height) {
        if (++stale >= 3) break;      // nothing new three times in a row: top of the chat
      } else {
        stale = 0;
      }
    }
    if (scroller) scroller.scrollTop = scroller.scrollHeight - fromBottom;   // back where the user was

    const all = P.toMessages([...seen.values()], navigator.language);
    const inRange = all.filter((m) => m.time >= start && m.time <= end);
    return {
      chat: chatName(),
      messages: inRange.map(({ id, time, sender, text }) => ({ id, time, sender, text })),
      loaded: all.length,
      earliest: all[0]?.time || null,
      reachedStart: !!(all[0] && all[0].time <= start),
    };
  }

  chrome.runtime.onMessage.addListener((msg, _sender, sendResponse) => {
    if (msg?.type === "ping") {
      sendResponse({ ok: true, chat: chatName() });
      return false;
    }
    if (msg?.type === "collect") {
      collect(msg)
        .then((r) => sendResponse({ ok: true, ...r }))
        .catch((err) => sendResponse({ ok: false, error: err.message || String(err) }));
      return true;
    }
    return false;
  });

  // ------------------------------------------------------------ "Translate" buttons
  // The few messages just above `el`, so the server can tell what a short reply
  // ("sare", "vaddu") answers. Senders become letters (A, B, ...): the model only needs
  // to know who is who, not their names.
  function earlierMessages(el, n = 5) {
    const all = [...document.querySelectorAll("#main [data-pre-plain-text]")];
    const before = all.slice(0, all.indexOf(el)).slice(-n);
    const letters = new Map();
    const label = (sender) => {
      if (!letters.has(sender)) letters.set(sender, String.fromCharCode(65 + letters.size));
      return letters.get(sender);
    };
    const lines = [];
    for (const m of before) {
      const meta = P.parsePre(m.getAttribute("data-pre-plain-text"));
      const text = messageText(m);
      if (!meta || !text) continue;
      const who = isMine(m) ? "Me" : label(meta.sender);
      lines.push(`${who}: ${text.slice(0, 300)}`);
    }
    return lines;
  }

  function addButton(el) {
    el.dataset.bhashify = "1";
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "bhashify-btn";
    btn.textContent = "Translate";
    btn.title = "Translate this message to English (Bhashify)";
    btn.addEventListener("click", async (e) => {
      e.preventDefault();
      e.stopPropagation();
      let box = el.querySelector(":scope > .bhashify-result");
      if (box) { box.remove(); btn.textContent = "Translate"; return; }
      box = document.createElement("div");
      box.className = "bhashify-result loading";
      box.textContent = "Translating…";
      el.appendChild(box);
      btn.textContent = "Hide";
      try {
        const r = await chrome.runtime.sendMessage({
          type: "translate", text: messageText(el), context: earlierMessages(el),
        });
        box.classList.remove("loading");
        box.textContent = "";
        if (!r?.ok) throw new Error(r?.error || "Translation failed.");
        if (r.teluguScript) {
          const script = document.createElement("div");
          script.className = "bhashify-script";
          script.textContent = r.teluguScript;
          box.appendChild(script);
        }
        const english = document.createElement("div");
        english.textContent = r.english;
        box.appendChild(english);
      } catch (err) {
        box.classList.remove("loading");
        box.classList.add("error");
        box.textContent = /context invalidated/i.test(err.message)
          ? "Bhashify was updated. Reload this page to use it."
          : err.message;
      }
    });
    el.appendChild(btn);
  }

  let queued = false;
  function scan() {
    queued = false;
    for (const el of document.querySelectorAll("#main [data-pre-plain-text]:not([data-bhashify])")) {
      if (!isMine(el) && messageText(el)) addButton(el);
    }
  }
  new MutationObserver(() => {
    if (!queued) { queued = true; setTimeout(scan, 400); }
  }).observe(document.body, { childList: true, subtree: true });
  scan();
})();
