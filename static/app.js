// Bhashify front-end. Plain JavaScript, no framework, so every line is readable.
//
// The interesting part is `sendMessage()`: it POSTs to /api/translate/stream and reads
// the response body as a STREAM, parsing Server-Sent Events as they arrive.
// (The browser's built-in EventSource only supports GET, so we parse SSE by hand.)

const $ = (id) => document.getElementById(id);
const state = { history: [], busy: false, lastUserText: null, modes: [], sources: {} };

const EXAMPLES = [
  { text: "nenu ninna order chesanu kani inka delivery raledu", tag: "complaint" },
  { text: "em chestunnav bey, poddunnunchi phone ethatledu", tag: "Telangana" },
  { text: "meeru ekkada unnaru andi, nenu station daggara wait chestunna", tag: "polite" },
  { text: "repu exam undhi mama inka em chadavaledhu", tag: "slang" },
  { text: "na payment cut ayindi kani order confirm kaledu", tag: "support" },
  { text: "customer care phone number enti?", tag: "support: no guessing" },
  { text: "python nerchukovali ante ekkada start cheyali", tag: "question" },
  { text: "naku aa movie asalu nachaledhu, chala boring ga undhi", tag: "opinion" },
];

// ---------------------------------------------------------------- tiny markdown renderer
function escapeHtml(s) {
  return s.replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}
function inline(s) {
  return s
    // Support mode: "[kb-07]" citations become small markers; hover shows the article title.
    .replace(/\[(kb-\d+)\]/g, (_, id) => `<sup class="cite" title="${escapeHtml(state.sources[id] || id)}">${id}</sup>`)
    .replace(/\s*\[no-source\]/g, "")
    .replace(/`([^`]+)`/g, "<code>$1</code>")
    .replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>")
    .replace(/(^|[\s(])_([^_]+)_(?=[\s.,:;!?)]|$)/g, "$1<em>$2</em>");
}
function renderMarkdown(md) {
  const lines = escapeHtml(md).split("\n");
  let html = "", inList = false, para = [];
  const flush = () => { if (para.length) { html += `<p>${inline(para.join("<br>"))}</p>`; para = []; } };
  for (const line of lines) {
    if (/^\s*[-*]\s+/.test(line)) {
      flush();
      if (!inList) { html += "<ul>"; inList = true; }
      html += `<li>${inline(line.replace(/^\s*[-*]\s+/, ""))}</li>`;
      continue;
    }
    if (inList) { html += "</ul>"; inList = false; }
    if (/^\s*---\s*$/.test(line)) { flush(); html += "<hr>"; }
    else if (line.trim() === "") flush();
    else para.push(line);
  }
  flush();
  if (inList) html += "</ul>";
  return html;
}

// ---------------------------------------------------------------- UI helpers
function addMessage(role, text = "") {
  const empty = document.querySelector(".empty");
  if (empty) empty.remove();
  const el = document.createElement("div");
  el.className = `msg ${role}`;
  const body = document.createElement("div");
  body.className = "body";
  if (role === "user") body.textContent = text; else body.innerHTML = renderMarkdown(text);
  el.appendChild(body);
  $("messages").appendChild(el);
  scrollDown();
  return el;
}
function scrollDown() { const m = $("messages"); m.scrollTop = m.scrollHeight; }
function setBusy(b) { state.busy = b; $("send").disabled = b; $("send").textContent = b ? "…" : "Send"; }

// ---------------------------------------------------------------- SSE parsing
// An SSE stream is text like:  "event: token\ndata: {...}\n\n"  repeated.
// Network chunks can split an event anywhere, so we buffer until we see "\n\n".
async function* readSSE(response) {
  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  while (true) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    let idx;
    while ((idx = buffer.indexOf("\n\n")) !== -1) {
      const raw = buffer.slice(0, idx);
      buffer = buffer.slice(idx + 2);
      let event = "message", data = "";
      for (const line of raw.split("\n")) {
        if (line.startsWith("event:")) event = line.slice(6).trim();
        else if (line.startsWith("data:")) data += line.slice(5).trim();
      }
      yield { event, data: data ? JSON.parse(data) : {} };
    }
  }
}

// ---------------------------------------------------------------- main action
async function sendMessage(text) {
  if (state.busy || !text.trim()) return;
  setBusy(true);
  state.lastUserText = text;
  $("analyze").disabled = false;
  addMessage("user", text);
  const botEl = addMessage("bot", "");
  const body = botEl.querySelector(".body");
  body.classList.add("cursor");
  let full = "";

  try {
    const res = await fetch("/api/translate/stream", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text, mode: $("mode").value, model: $("model").value, history: state.history }),
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(typeof err.detail === "string" ? err.detail : JSON.stringify(err.detail || res.statusText));
    }

    for await (const { event, data } of readSSE(res)) {
      if (event === "meta") {
        $("s-lang").textContent = "detecting…";
        state.lastExamples = data.examples || [];
        state.lastSources = data.sources || [];
        for (const s of state.lastSources) state.sources[s.id] = s.title;
        if (data.telugu_script) {
          // The pivot step: the model first wrote the message in Telugu script.
          const script = document.createElement("div");
          script.className = "script";
          script.textContent = data.telugu_script;
          script.title = "Read as Telugu script first, then translated";
          botEl.insertBefore(script, body);
        }
      } else if (event === "detect") {
        // Arrives from a parallel LLM call, somewhere between the tokens.
        $("s-lang").textContent = data.label || "unknown";
        $("s-lang").title = data.error || "";
      } else if (event === "token") {
        full += data.text;
        body.innerHTML = renderMarkdown(full);   // re-render as text grows
        scrollDown();
      } else if (event === "error") {
        throw new Error(data.message);
      } else if (event === "done") {
        $("s-ttft").textContent = `${data.ttft_ms} ms`;
        $("s-total").textContent = `${data.total_ms} ms`;
        $("s-rate").textContent = data.chunks_per_sec ?? "–";
        addMeta(botEl, full, data);
      }
    }
    // Remember the turn so the next request has context (the API itself is stateless).
    state.history.push({ role: "user", content: text }, { role: "assistant", content: full });
    state.history = state.history.slice(-12);
  } catch (e) {
    botEl.classList.add("error");
    body.textContent = `Error: ${e.message}`;
  } finally {
    body.classList.remove("cursor");
    setBusy(false);
    $("input").focus();
  }
}

function addMeta(el, text, stats) {
  const meta = document.createElement("div");
  meta.className = "meta";
  meta.innerHTML = `<span>${escapeHtml($("model").value)}</span><span>first token ${stats.ttft_ms} ms</span>`;
  const ex = state.lastExamples || [];
  if (ex.length) {
    // Show which pool examples were retrieved for this message (hover for the list).
    const s = document.createElement("span");
    s.textContent = `${ex.length} similar example${ex.length === 1 ? "" : "s"}`;
    s.title = ex.map((e) => `${e.score.toFixed(2)}  ${e.text}`).join("\n");
    s.style.cursor = "help";
    meta.appendChild(s);
  }
  if (stats.cited && (state.lastSources || []).length) addSources(el, text, stats.cited);
  const copy = document.createElement("button");
  copy.className = "ghost";
  copy.textContent = "Copy";
  copy.onclick = async () => {
    try { await navigator.clipboard.writeText(text); copy.textContent = "Copied"; } catch { copy.textContent = "Copy failed"; }
    setTimeout(() => (copy.textContent = "Copy"), 1200);
  };
  meta.appendChild(copy);
  el.appendChild(meta);
}

// Support mode: which help-centre articles the answer came from, or that none did.
function addSources(el, text, cited) {
  const box = document.createElement("div");
  box.className = "sources";
  const title = (id) => escapeHtml(state.sources[id] || id);
  const chips = cited.map((id) => `<span class="src"><b>${id}</b> ${title(id)}</span>`).join("");
  if (text.includes("[no-source]")) {
    box.innerHTML = '<span class="nosrc">Not in the help centre, so the agent did not guess</span>' + chips;
  } else if (!cited.length) {
    box.innerHTML = '<span class="nosrc warn">No source cited</span>';
  } else {
    box.innerHTML = "Sources: " + chips;
  }
  const given = (state.lastSources || []).map((s) => `${s.id}  ${s.title}  (${s.score})`).join("\n");
  box.title = `Articles retrieved for this question:\n${given}`;
  el.insertBefore(box, el.querySelector(".meta"));
}

// ---------------------------------------------------------------- analysis panel
async function analyzeLast() {
  if (!state.lastUserText) return;
  const out = $("analysis");
  out.innerHTML = '<p class="hint">Analyzing…</p>';
  try {
    const res = await fetch("/api/analyze", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text: state.lastUserText, model: $("model").value }),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || res.statusText);
    const a = data.analysis;
    const ents = (a.entities || []).map((e) => `<span class="tag">${escapeHtml(e.type)}: ${escapeHtml(String(e.value))}</span>`).join("") || "–";
    const row = (k, v) => `<div class="k">${k}</div><div>${v}</div>`;
    out.innerHTML = `<div class="kv">
      ${row("Language", escapeHtml(a.is_telugu === false ? "Not Telugu" : `Telugu${a.is_code_mixed ? " + English" : ""}${a.dialect && !["neutral", "unknown"].includes(a.dialect) ? " · " + a.dialect : ""}`))}
      ${row("English", escapeHtml(a.english_translation ?? ""))}
      ${row("Intent", `<span class="tag">${escapeHtml(a.intent ?? "?")}</span>`)}
      ${row("Sentiment", `<span class="tag">${escapeHtml(a.sentiment ?? "?")}</span>`)}
      ${row("Urgency", `<span class="tag">${escapeHtml(a.urgency ?? "?")}</span>`)}
      ${row("Entities", ents)}
      ${row("Reply", escapeHtml(a.suggested_reply ?? ""))}
    </div><p class="hint">${data.latency_ms} ms · ${escapeHtml(data.model)}</p>`;
  } catch (e) {
    out.innerHTML = `<p class="hint" style="color:var(--error)">Error: ${escapeHtml(e.message)}</p>`;
  }
}

// ---------------------------------------------------------------- init
async function init() {
  try {
    const [health, modes] = await Promise.all([fetch("/api/health").then((r) => r.json()), fetch("/api/modes").then((r) => r.json())]);
    $("status").textContent = health.demo_mode ? "demo mode (no API key)" : "live";
    for (const m of health.models) $("model").add(new Option(m, m, m === health.default_model, m === health.default_model));
    state.modes = modes;
    for (const m of modes) $("mode").add(new Option(m.label, m.id));
    $("mode-desc").textContent = modes[0]?.description ?? "";
  } catch {
    $("status").textContent = "server offline";
  }

  for (const ex of EXAMPLES) {
    const chip = document.createElement("button");
    chip.type = "button";
    chip.className = "chip";
    chip.innerHTML = `${escapeHtml(ex.text.length > 38 ? ex.text.slice(0, 36) + "…" : ex.text)}<small>${ex.tag}</small>`;
    chip.title = ex.text;
    chip.onclick = () => sendMessage(ex.text);
    $("examples").appendChild(chip);
  }

  $("mode").onchange = () => { $("mode-desc").textContent = state.modes.find((m) => m.id === $("mode").value)?.description ?? ""; };
  $("form").onsubmit = (e) => { e.preventDefault(); const t = $("input").value; $("input").value = ""; sendMessage(t); };
  $("input").addEventListener("keydown", (e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); $("form").requestSubmit(); } });
  $("analyze").onclick = analyzeLast;
  $("clear").onclick = () => {
    state.history = []; state.lastUserText = null; $("analyze").disabled = true; $("analysis").innerHTML = "";
    $("messages").innerHTML = '<div class="empty"><p>New conversation started.</p></div>';
  };
}
init();
