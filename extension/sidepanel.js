import { DEFAULT_SERVER } from "./config.js";
import { ApiError, getServer, health, summarizeChat, translate } from "./api.js";

const $ = (id) => document.getElementById(id);
const WA_URL = "https://web.whatsapp.com/";

// Build DOM safely: chat text is never inserted as HTML.
function el(tag, attrs = {}, ...children) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (k === "class") node.className = v;
    else if (k.startsWith("on")) node.addEventListener(k.slice(2), v);
    else node.setAttribute(k, v);
  }
  for (const c of children.flat()) if (c != null && c !== false) node.append(c);
  return node;
}

// Text with clickable links (http/https only, opened in a new tab).
function linked(text) {
  const parts = text.split(/(https?:\/\/[^\s<>"')]+)/g);
  return parts.map((p, i) => (i % 2
    ? el("a", { href: p, target: "_blank", rel: "noopener noreferrer" }, p)
    : p));
}

// ------------------------------------------------------------ time helpers
const pad = (n) => String(n).padStart(2, "0");
const toInput = (d) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
const startOfDay = (d) => new Date(d.getFullYear(), d.getMonth(), d.getDate());
const pretty = (iso) => iso ? new Date(iso).toLocaleString(undefined, { weekday: "short", day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" }) : "";

const PRESETS = [
  ["Last hour", () => [new Date(Date.now() - 3600e3), new Date()]],
  ["Today", () => [startOfDay(new Date()), new Date()]],
  ["Yesterday", () => { const t = startOfDay(new Date()); return [new Date(t - 864e5), new Date(+t - 60e3)]; }],
  ["Last 24 h", () => [new Date(Date.now() - 864e5), new Date()]],
  ["Last 7 days", () => [new Date(Date.now() - 7 * 864e5), new Date()]],
];

function setRange(start, end) {
  $("start").value = toInput(start);
  $("end").value = toInput(end);
}

function renderPresets() {
  PRESETS.forEach(([label, range], i) => {
    const chip = el("button", { class: "chip", type: "button", "aria-pressed": i === 1 ? "true" : "false" }, label);
    chip.addEventListener("click", () => {
      setRange(...range());
      document.querySelectorAll(".chip").forEach((c) => c.setAttribute("aria-pressed", String(c === chip)));
    });
    $("presets").append(chip);
  });
  setRange(...PRESETS[1][1]());
  for (const id of ["start", "end"]) {
    $(id).addEventListener("input", () => document.querySelectorAll(".chip").forEach((c) => c.setAttribute("aria-pressed", "false")));
  }
}

// ------------------------------------------------------------ tabs
function showTab(name) {
  document.querySelectorAll(".tab").forEach((t) => t.setAttribute("aria-selected", String(t.dataset.tab === name)));
  document.querySelectorAll(".pane").forEach((p) => { p.hidden = p.id !== `tab-${name}`; });
}
document.querySelectorAll(".tab").forEach((t) => t.addEventListener("click", () => showTab(t.dataset.tab)));

// ------------------------------------------------------------ the WhatsApp tab
async function whatsappTab() {
  const [active] = await chrome.tabs.query({ active: true, currentWindow: true });
  if (active?.url?.startsWith(WA_URL)) return active;
  const tabs = await chrome.tabs.query({ url: WA_URL + "*" });
  return tabs[0] || null;
}

async function sendToTab(tab, msg) {
  try {
    return await chrome.tabs.sendMessage(tab.id, msg);
  } catch {
    // WhatsApp was open before the extension was installed: add the script now.
    await chrome.scripting.insertCSS({ target: { tabId: tab.id }, files: ["content.css"] });
    await chrome.scripting.executeScript({ target: { tabId: tab.id }, files: ["parse.js", "content.js"] });
    return chrome.tabs.sendMessage(tab.id, msg);
  }
}

let currentChat = null;
async function refreshChat() {
  const tab = await whatsappTab();
  const name = $("chat-name");
  $("open-wa").hidden = !!tab;
  if (!tab) {
    currentChat = null;
    name.textContent = "WhatsApp Web isn't open.";
    name.className = "chat-name none";
    return;
  }
  let chat = null;
  try { chat = (await sendToTab(tab, { type: "ping" }))?.chat || null; } catch { /* page still loading */ }
  currentChat = chat;
  name.textContent = chat || "Open a chat in WhatsApp Web.";
  name.className = chat ? "chat-name" : "chat-name none";
}
$("open-wa").addEventListener("click", async () => {
  const tab = await whatsappTab();
  if (tab) chrome.tabs.update(tab.id, { active: true });
  else chrome.tabs.create({ url: WA_URL });
});

// ------------------------------------------------------------ server status
async function checkServer() {
  const status = $("status");
  const text = $("status-text");
  status.className = "status";
  text.textContent = "checking…";
  const slow = setTimeout(() => { status.className = "status waking"; text.textContent = "waking up…"; }, 2500);
  try {
    const h = await health();
    status.className = h.demo_mode ? "status demo" : "status live";
    text.textContent = h.demo_mode ? "demo mode" : "online";
    return true;
  } catch {
    status.className = "status off";
    text.textContent = "offline";
    return false;
  } finally {
    clearTimeout(slow);
  }
}

// ------------------------------------------------------------ summary
let lastMessages = new Map();

function progress(html) {
  const p = $("progress");
  p.replaceChildren(...(html ? [el("span", { class: "spinner" }), html] : []));
}

chrome.runtime.onMessage.addListener((msg) => {
  if (msg?.type === "progress") {
    progress(`Loading older messages… ${msg.loaded} found` + (msg.earliest ? `, back to ${pretty(msg.earliest)}` : ""));
  }
});

async function runSummary() {
  const start = $("start").value;
  const end = $("end").value;
  const result = $("result");
  if (!start || !end || start >= end) {
    result.replaceChildren(el("div", { class: "card error-box" }, "Pick a start time that is before the end time."));
    return;
  }
  const tab = await whatsappTab();
  if (!tab) {
    result.replaceChildren(el("div", { class: "card error-box" }, "Open WhatsApp Web and a chat first."));
    return;
  }
  $("go").disabled = true;
  result.replaceChildren();
  try {
    progress("Reading messages…");
    const read = await sendToTab(tab, { type: "collect", start, end });
    if (!read?.ok) throw new ApiError(read?.error || "Couldn't read the chat.");
    if (!read.messages.length) {
      progress("");
      result.replaceChildren(el("div", { class: "card" },
        el("p", { class: "overview" }, "No text messages in this period."),
        !read.reachedStart && read.earliest ? el("p", { class: "muted" }, `Messages loaded back to ${pretty(read.earliest)} only.`) : null));
      return;
    }
    progress(`Summarizing ${read.messages.length} messages…`);
    lastMessages = new Map(read.messages.map((m) => [m.id, m]));
    const summary = await summarizeChat({ chat: read.chat, start, end, messages: read.messages });
    progress("");
    renderSummary(summary, read);
  } catch (err) {
    progress("");
    const message = /Receiving end|context invalidated/i.test(err.message)
      ? "Reload the WhatsApp Web tab, then try again."
      : err.message;
    result.replaceChildren(el("div", { class: "card error-box" }, message));
  } finally {
    $("go").disabled = false;
  }
}
$("go").addEventListener("click", runSummary);

function originals(refs) {
  const box = el("div", { class: "originals" });
  for (const id of refs) {
    const m = lastMessages.get(id);
    if (!m) continue;
    const tr = el("div", { class: "tr", hidden: "" });
    const btn = el("button", { class: "linkish", type: "button" }, "translate");
    btn.addEventListener("click", async () => {
      tr.hidden = false;
      tr.textContent = "Translating…";
      try {
        const r = await translate(m.text);
        tr.textContent = r.english;
      } catch (err) {
        tr.textContent = err.message;
      }
      btn.remove();
    });
    box.append(el("div", { class: "orig" },
      el("div", { class: "who" }, el("span", {}, `${m.sender} · ${pretty(m.time)}`), btn),
      el("div", {}, linked(m.text)), tr));
  }
  return box;
}

function summaryText(s) {
  const lines = [s.overview, ""];
  if (s.important.length) lines.push("Important:", ...s.important.map((i) => `- ${i.detail}${i.who ? ` (${i.who}${i.when ? ", " + i.when : ""})` : ""}`), "");
  if (s.who_said_what.length) lines.push("Who said what:", ...s.who_said_what.map((p) => `- ${p.sender}: ${p.points.join(" ")}`), "");
  if (s.action_items.length) lines.push("For you:", ...s.action_items.map((a) => `- ${a}`));
  return lines.join("\n").trim();
}

function renderSummary(s, read) {
  const cards = [];
  if (!read.reachedStart) {
    cards.push(el("div", { class: "card warn" },
      `WhatsApp only had messages back to ${pretty(read.earliest)} loaded, so the summary starts there.`));
  }
  cards.push(el("div", { class: "card" }, el("h3", {}, "Overview"), el("p", { class: "overview" }, s.overview || "—")));

  if (s.important.length) {
    cards.push(el("div", { class: "card" },
      el("h3", {}, "Important", el("span", { class: "count" }, String(s.important.length))),
      el("ul", { class: "items" }, s.important.map((item) => {
        const li = el("li", { class: "item" }, el("p", { class: "detail" }, linked(item.detail)));
        const meta = el("div", { class: "meta" }, el("span", { class: `kind ${item.kind}` }, item.kind),
          item.who ? el("span", {}, item.who) : null, item.when ? el("span", {}, item.when) : null);
        if (item.refs.length) {
          const toggle = el("button", { class: "linkish", type: "button" }, item.refs.length > 1 ? "original messages" : "original message");
          toggle.addEventListener("click", () => {
            const open = li.querySelector(".originals");
            if (open) open.remove(); else li.append(originals(item.refs));
          });
          meta.append(toggle);
        }
        li.append(meta);
        return li;
      }))));
  }

  if (s.who_said_what.length) {
    cards.push(el("div", { class: "card" }, el("h3", {}, "Who said what"),
      s.who_said_what.map((p) => el("div", { class: "person" }, el("b", {}, p.sender),
        el("ul", {}, p.points.map((pt) => el("li", {}, pt)))))));
  }

  if (s.action_items.length) {
    cards.push(el("div", { class: "card" }, el("h3", {}, "For you"),
      el("ul", { class: "todo" }, s.action_items.map((a) => el("li", {}, a)))));
  }

  const leftOut = leftOutCard(s);
  if (leftOut) cards.push(leftOut);

  const copy = el("button", { class: "linkish", type: "button" }, "copy");
  copy.addEventListener("click", async () => {
    await navigator.clipboard.writeText(summaryText(s));
    copy.textContent = "copied";
    setTimeout(() => { copy.textContent = "copy"; }, 1500);
  });
  cards.push(el("div", { class: "footer-meta" },
    el("span", {}, `${s.messages} messages · ${s.senders} people`),
    copy));
  $("result").replaceChildren(...cards);
}

// The messages the summary skipped (laughs, greetings, small talk), grouped by topic,
// plus any message the summary didn't mention at all, so nothing is hidden from the reader.
function leftOutCard(s) {
  const used = new Set();
  for (const item of s.important) item.refs.forEach((r) => used.add(r));
  const groups = (s.left_out || []).map((g) => {
    const refs = g.refs.filter((r) => !used.has(r));
    refs.forEach((r) => used.add(r));
    return { topic: g.topic, refs };
  }).filter((g) => g.refs.length);
  const others = [...lastMessages.keys()].filter((id) => !used.has(id));
  if (others.length) groups.push({ topic: "Other messages not mentioned above", refs: others, other: true });
  if (!groups.length) return null;

  const total = groups.reduce((n, g) => n + g.refs.length, 0);
  const rows = groups.map((g) => {
    const row = el("li", { class: "group" + (g.other ? " other" : "") });
    const toggle = el("button", { class: "group-toggle", type: "button", "aria-expanded": "false" },
      el("span", { class: "group-topic" }, g.topic),
      el("span", { class: "group-count" }, `${g.refs.length} ${g.refs.length === 1 ? "message" : "messages"}`));
    toggle.addEventListener("click", () => {
      const open = row.querySelector(".originals");
      toggle.setAttribute("aria-expanded", String(!open));
      if (open) open.remove(); else row.append(originals(g.refs));
    });
    row.append(toggle);
    return row;
  });

  const showAll = el("button", { class: "linkish", type: "button" }, "show all");
  showAll.addEventListener("click", () => {
    const opening = showAll.textContent === "show all";
    rows.forEach((row) => {
      const open = !!row.querySelector(".originals");
      if (open !== opening) row.querySelector(".group-toggle").click();
    });
    showAll.textContent = opening ? "hide all" : "show all";
  });

  return el("div", { class: "card leftout" },
    el("h3", {}, "Left out", el("span", { class: "count" }, String(total)), el("span", { class: "spacer" }), showAll),
    el("p", { class: "muted" }, s.chatter || "Messages the summary skipped. Open a topic to read them."),
    el("ul", { class: "groups" }, rows));
}

// ------------------------------------------------------------ translate tab
async function runTranslate(text) {
  text = (text ?? $("tr-input").value).trim();
  if (!text) return;
  $("tr-input").value = text;
  const out = $("tr-out");
  const english = el("div", { class: "english" }, el("span", { class: "spinner" }), "Translating…");
  const script = el("div", { class: "script", hidden: "" });
  out.replaceChildren(el("div", { class: "card translation" }, script, english));
  $("tr-go").disabled = true;
  try {
    const r = await translate(text, (partial) => {
      if (partial.teluguScript) { script.hidden = false; script.textContent = partial.teluguScript; }
      if (partial.english) english.textContent = partial.english;
    });
    english.textContent = r.english || "—";
  } catch (err) {
    out.replaceChildren(el("div", { class: "card error-box" }, err.message));
  } finally {
    $("tr-go").disabled = false;
  }
}
$("tr-go").addEventListener("click", () => runTranslate());
$("tr-input").addEventListener("keydown", (e) => {
  if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) runTranslate();
});

// Right-click "Translate with Bhashify" in WhatsApp leaves the text here.
async function takePending() {
  const { pendingTranslate } = await chrome.storage.session.get("pendingTranslate");
  if (!pendingTranslate) return;
  await chrome.storage.session.remove("pendingTranslate");
  showTab("translate");
  runTranslate(pendingTranslate.text);
}
chrome.storage.session.onChanged.addListener((changes) => {
  if (changes.pendingTranslate?.newValue) takePending();
});

// ------------------------------------------------------------ settings
async function loadSettings() {
  $("server").value = await getServer();
}
$("save-server").addEventListener("click", async () => {
  const msg = $("server-msg");
  let url;
  try {
    url = new URL($("server").value.trim());
  } catch {
    msg.textContent = "That isn't a valid address.";
    return;
  }
  const origin = url.origin;
  // A new server needs permission to be called from the extension (Chrome asks you).
  const granted = await chrome.permissions.request({ origins: [origin + "/*"] }).catch(() => false);
  if (!granted && !(await chrome.permissions.contains({ origins: [origin + "/*"] }))) {
    msg.textContent = "Permission for that server was not given.";
    return;
  }
  await chrome.storage.sync.set({ server: origin });
  $("server").value = origin;
  msg.textContent = "Testing…";
  msg.textContent = (await checkServer()) ? "Saved. The server is online." : "Saved, but the server didn't answer.";
});
$("reset-server").addEventListener("click", async () => {
  await chrome.storage.sync.remove("server");
  $("server").value = DEFAULT_SERVER;
  $("server-msg").textContent = "Back to the default server.";
  checkServer();
});

// ------------------------------------------------------------ start
renderPresets();
loadSettings();
checkServer();
refreshChat();
takePending();
setInterval(refreshChat, 2500);
chrome.tabs.onActivated.addListener(refreshChat);
