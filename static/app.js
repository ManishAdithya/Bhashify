// Bhashify front-end. Plain JavaScript, no framework, so every line is readable.
//
// The interesting part is `sendMessage()`: it POSTs to /api/translate/stream and reads
// the response body as a STREAM, parsing Server-Sent Events as they arrive.
// (The browser's built-in EventSource only supports GET, so we parse SSE by hand.)
// The "Pipeline" card follows those events, so you can watch each step happen.

const $ = (id) => document.getElementById(id);
const state = { history: [], busy: false, lastUserText: null, modes: [], mode: "translate", sources: {} };

// Small stroke icons for the mode tabs.
const ICONS = {
  translate: '<path d="M4 5h9M8.5 3v2M6 5c0 4 3 7 6 8M11 5c-.5 3-3 6-7 8"/><path d="M13 21l4-9 4 9M14.5 18h5"/>',
  explain: '<path d="M4 19V5a2 2 0 0 1 2-2h12v16H6a2 2 0 0 0-2 2zM8 7h6M8 11h6"/>',
  native: '<path d="M4 17c3 0 4-3 4-6s1-6 4-6 4 3 4 6-1 6-4 6M16 17h4"/>',
  assistant: '<path d="M21 12a8 8 0 0 1-11.8 7L4 20l1.1-4.6A8 8 0 1 1 21 12z"/>',
  support: '<path d="M12 3l8 3v6c0 4.5-3.4 8-8 9-4.6-1-8-4.5-8-9V6z"/><path d="M8.5 12l2.5 2.5L15.5 10"/>',
};
const SHORT = { translate: "Translate", explain: "Explain", native: "తెలుగు script", assistant: "Chat", support: "Support agent" };
const BADGE = { support: "grounded" };

const EXAMPLES = {
  translate: [
    { text: "nenu ninna order chesanu kani inka delivery raledu", tag: "complaint" },
    { text: "em chestunnav bey, poddunnunchi phone ethatledu", tag: "Telangana" },
    { text: "repu exam undhi mama inka em chadavaledhu", tag: "slang" },
    { text: "baabu, konchem ee sanchi pattuko", tag: "Andhra" },
  ],
  explain: [
    { text: "meeru ekkada unnaru andi", tag: "polite" },
    { text: "pani aipoyinanka call jey", tag: "Telangana" },
    { text: "vaanni nenu bagane yerugudu", tag: "Rayalaseema" },
  ],
  native: [
    { text: "nenu repu vastanu", tag: "simple" },
    { text: "naa order inka raledhu", tag: "mixed" },
    { text: "bro exam ki prepare avuthunna", tag: "English words" },
  ],
  assistant: [
    { text: "python nerchukovali ante ekkada start cheyali", tag: "learning" },
    { text: "repu interview undi, konchem tips cheppu", tag: "advice" },
    { text: "hyderabad lo weekend ki em cheyochu", tag: "ideas" },
  ],
  support: [
    { text: "dabbulu cut ayyayi kani order place avvaledu", tag: "payment" },
    { text: "OTP raavatledu login avvadaniki", tag: "login" },
    { text: "kotha phone konna, nachaledu, return cheyocha?", tag: "returns" },
    { text: "customer care phone number enti?", tag: "no guessing" },
    { text: "US ki parcel pampistara?", tag: "not in docs" },
  ],
};

const EMPTY = {
  translate: ["Say it in Telglish.", "Any spelling, any dialect. In Translate mode it's first read as Telugu script, then translated."],
  explain: ["Learn what it really means.", "Word by word, with the dialect and the tone."],
  native: ["English letters in, తెలుగు out.", "Standard Telugu spelling, even when yours isn't."],
  assistant: ["Ask anything, in your own style.", "It answers back the way you write: Telglish in, Telglish out."],
  support: ["A support agent that doesn't make things up.", "It answers only from ShopKart's help centre (a fictional shop), cites every fact, and says so when the answer isn't there."],
};

// Steps shown in the Pipeline card, per mode. They light up as server events arrive.
const PIPELINES = {
  translate: [["detect", "Detect language", "runs in parallel"], ["examples", "Find similar examples", "spelling-tolerant search"], ["script", "Read as Telugu script", "first model call"], ["answer", "Translate", "streamed word by word"]],
  explain: [["detect", "Detect language", "runs in parallel"], ["examples", "Find similar examples", "spelling-tolerant search"], ["answer", "Explain word by word", "streamed"]],
  native: [["detect", "Detect language", "runs in parallel"], ["examples", "Find similar examples", "spelling-tolerant search"], ["answer", "Write in Telugu script", "streamed"]],
  assistant: [["detect", "Detect language", "runs in parallel"], ["examples", "Find similar examples", "spelling-tolerant search"], ["answer", "Reply in your style", "streamed"]],
  support: [["detect", "Detect language", "runs in parallel"], ["search", "Search the help centre", "Telglish → English articles"], ["answer", "Answer from the articles only", "every fact cited"], ["check", "Check the sources", "cited, or “not in the docs”"]],
};
const CHECK = '<svg viewBox="0 0 24 24"><path d="M5 12.5l4.5 4.5L19 7.5"/></svg>';

// ---------------------------------------------------------------- tiny markdown renderer
function escapeHtml(s) {
  return String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}
function inline(s) {
  return s
    // Support mode: "[kb-07]" citations become small markers; hover shows the article title.
    .replace(/\[(kb-\d+)\]/g, (_, id) => `<span class="cite" title="${escapeHtml(state.sources[id] || id)}">${id}</span>`)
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
function modeLabel(id) { return SHORT[id] || id; }

function showEmpty() {
  const [title, text] = EMPTY[state.mode] || EMPTY.translate;
  $("messages").innerHTML = `<div class="empty"><div class="glyph">అ</div><h3>${escapeHtml(title)}</h3><p>${escapeHtml(text)}</p></div>`;
}

function addUserMessage(text) {
  document.querySelector(".empty")?.remove();
  const el = document.createElement("div");
  el.className = "msg user";
  el.textContent = text;
  $("messages").appendChild(el);
  scrollDown();
}

function addBotMessage() {
  const el = document.createElement("div");
  el.className = "msg bot";
  el.innerHTML = `<div class="msg-head"><span class="avatar">అ</span>Bhashify · ${escapeHtml(modeLabel(state.mode))}</div>
    <div class="bubble"><div class="body"><span class="thinking"><i></i><i></i><i></i></span></div></div>`;
  $("messages").appendChild(el);
  scrollDown();
  return el;
}

function scrollDown() { const m = $("messages"); m.scrollTop = m.scrollHeight; }

function setBusy(b) {
  state.busy = b;
  $("send").disabled = b;
  $("send").classList.toggle("busy", b);
}

function renderTabs() {
  $("tabs").innerHTML = "";
  for (const m of state.modes) {
    const tab = document.createElement("button");
    tab.type = "button";
    tab.className = "tab";
    tab.setAttribute("role", "tab");
    tab.setAttribute("aria-selected", String(m.id === state.mode));
    tab.title = m.label;
    tab.innerHTML = `<svg viewBox="0 0 24 24" aria-hidden="true">${ICONS[m.id] || ICONS.assistant}</svg>${escapeHtml(modeLabel(m.id))}`
      + (BADGE[m.id] ? `<span class="tab-badge">${BADGE[m.id]}</span>` : "");
    tab.onclick = () => setMode(m.id);
    $("tabs").appendChild(tab);
  }
}

function setMode(id) {
  if (state.busy) return;
  const changed = id !== state.mode;
  state.mode = id;
  renderTabs();
  $("mode-desc").textContent = state.modes.find((m) => m.id === id)?.description ?? "";
  renderExamples();
  resetPipeline();
  // Each mode is its own conversation: mixing a translation history into the
  // support agent's context would only confuse it.
  if (changed) { state.history = []; showEmpty(); }
}

function renderExamples() {
  $("examples").innerHTML = "";
  for (const ex of EXAMPLES[state.mode] || []) {
    const chip = document.createElement("button");
    chip.type = "button";
    chip.className = "chip";
    chip.innerHTML = `${escapeHtml(ex.text.length > 42 ? ex.text.slice(0, 40) + "…" : ex.text)}<small>${escapeHtml(ex.tag)}</small>`;
    chip.title = ex.text;
    chip.onclick = () => sendMessage(ex.text);
    $("examples").appendChild(chip);
  }
}

// ---------------------------------------------------------------- pipeline card
function resetPipeline() {
  $("pipeline").innerHTML = (PIPELINES[state.mode] || []).map(([id, title, sub]) =>
    `<li class="step" data-step="${id}"><span class="ico">${CHECK}</span><div><b>${escapeHtml(title)}</b><span data-sub>${escapeHtml(sub)}</span></div></li>`
  ).join("");
}
function step(id, status, sub) {
  const el = document.querySelector(`.step[data-step="${id}"]`);
  if (!el) return;
  el.classList.remove("active", "done", "skipped");
  if (status) el.classList.add(status);
  if (sub !== undefined) el.querySelector("[data-sub]").textContent = sub;
}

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
  addUserMessage(text);
  const botEl = addBotMessage();
  const bubble = botEl.querySelector(".bubble");
  const body = botEl.querySelector(".body");
  let full = "";

  resetPipeline();
  step("detect", "active");
  step("examples", "active");
  step("search", "active");
  if (state.mode === "translate") step("script", "active");

  try {
    const res = await fetch("/api/translate/stream", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text, mode: state.mode, model: $("model").value, history: state.history }),
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(typeof err.detail === "string" ? err.detail : (err.detail?.[0]?.msg || res.statusText));
    }

    for await (const { event, data } of readSSE(res)) {
      if (event === "meta") {
        $("s-lang").textContent = "detecting…";
        state.lastExamples = data.examples || [];
        state.lastSources = data.sources || [];
        for (const s of state.lastSources) state.sources[s.id] = s.title;
        const n = state.lastExamples.length;
        step("examples", "done", `${n} similar example${n === 1 ? "" : "s"} found`);
        if (state.mode === "support") {
          const top = state.lastSources[0];
          step("search", "done", top ? `${state.lastSources.length} articles · ${data.retrieval} search` : "no article matched");
        }
        if (data.telugu_script) {
          // The pivot step: the model first wrote the message in Telugu script.
          step("script", "done", "done");
          const script = document.createElement("div");
          script.className = "script";
          script.textContent = data.telugu_script;
          bubble.insertBefore(script, body);
        } else {
          step("script", "skipped", data.pivot_error ? "failed, translated directly" : "not needed");
        }
        step("answer", "active");
      } else if (event === "detect") {
        // Arrives from a parallel LLM call, somewhere between the tokens.
        $("s-lang").textContent = data.label || "unknown";
        $("s-lang").title = data.error || "";
        step("detect", data.error ? "skipped" : "done", data.label || "unknown");
      } else if (event === "token") {
        if (!full) body.classList.add("cursor");
        full += data.text;
        body.innerHTML = renderMarkdown(full);   // re-render as text grows
        scrollDown();
      } else if (event === "error") {
        throw new Error(data.message);
      } else if (event === "done") {
        $("s-ttft").textContent = `${data.ttft_ms} ms`;
        $("s-total").textContent = `${data.total_ms} ms`;
        $("s-rate").textContent = data.chunks_per_sec ?? "–";
        step("answer", "done", `first word after ${data.ttft_ms} ms`);
        if (state.mode === "support") {
          const declined = full.includes("[no-source]");
          step("check", "done", declined ? "not in the docs: no guessing" : data.cited?.length ? `cited ${data.cited.join(", ")}` : "no source cited");
          addSources(bubble, full, data.cited || []);
        }
        addMeta(botEl, full, data);
      }
    }
    // Remember the turn so the next request has context (the API itself is stateless).
    state.history.push({ role: "user", content: text }, { role: "assistant", content: full });
    state.history = state.history.slice(-12);
  } catch (e) {
    botEl.classList.add("error");
    body.textContent = `Error: ${e.message}`;
    document.querySelectorAll(".step.active").forEach((s) => s.classList.remove("active"));
  } finally {
    body.classList.remove("cursor");
    setBusy(false);
    $("input").focus();
  }
}

function addMeta(el, text, stats) {
  const meta = document.createElement("div");
  meta.className = "meta";
  meta.innerHTML = `<span>${escapeHtml($("model").value)}</span><span>${stats.ttft_ms} ms to first word</span>`;
  const ex = state.lastExamples || [];
  if (ex.length) {
    // Which pool examples were retrieved for this message (hover for the list).
    const s = document.createElement("span");
    s.textContent = `${ex.length} similar example${ex.length === 1 ? "" : "s"}`;
    s.title = ex.map((e) => `${e.score.toFixed(2)}  ${e.text}`).join("\n");
    s.style.cursor = "help";
    meta.appendChild(s);
  }
  const copy = document.createElement("button");
  copy.className = "chip-btn";
  copy.type = "button";
  copy.textContent = "Copy";
  copy.onclick = async () => {
    const clean = text.replace(/\s*\[no-source\]/g, "");
    try { await navigator.clipboard.writeText(clean); copy.textContent = "Copied"; } catch { copy.textContent = "Copy failed"; }
    setTimeout(() => (copy.textContent = "Copy"), 1200);
  };
  meta.appendChild(copy);
  el.appendChild(meta);
}

// Support mode: which help-centre articles the answer came from, or that none did.
function addSources(bubble, text, cited) {
  const box = document.createElement("div");
  box.className = "sources";
  const title = (id) => escapeHtml(state.sources[id] || id);
  const chips = cited.map((id) => `<span class="src"><b>${id}</b>${title(id)}</span>`).join("");
  if (text.includes("[no-source]")) {
    box.innerHTML = '<span class="nosrc">Not in the help centre, so the agent didn\'t guess</span>' + chips;
  } else if (!cited.length) {
    box.innerHTML = '<span class="nosrc warn">No source cited</span>';
  } else {
    box.innerHTML = '<span class="sources-label">Sources</span>' + chips;
  }
  const given = (state.lastSources || []).map((s) => `${s.id}  ${s.title}  (${s.score})`).join("\n");
  box.title = `Articles retrieved for this question:\n${given}`;
  bubble.appendChild(box);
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
    $("status").className = `status ${health.demo_mode ? "demo" : "live"}`;
    $("status-text").textContent = health.demo_mode ? "demo mode" : "live";
    $("status").title = health.demo_mode ? "No API key set: answers come from an offline demo model" : `Default model: ${health.default_model}`;
    for (const m of health.models) $("model").add(new Option(m, m, m === health.default_model, m === health.default_model));
    state.modes = modes;
  } catch {
    $("status").className = "status off";
    $("status-text").textContent = "offline";
    state.modes = Object.keys(SHORT).map((id) => ({ id, label: SHORT[id], description: "" }));
  }
  setMode("translate");
  showEmpty();

  const input = $("input");
  const grow = () => {
    input.style.height = "auto";
    input.style.height = Math.min(input.scrollHeight, 180) + "px";
    $("count").textContent = `${input.value.length} / 1500`;
  };
  input.addEventListener("input", grow);
  $("form").onsubmit = (e) => { e.preventDefault(); const t = input.value; input.value = ""; grow(); sendMessage(t); };
  input.addEventListener("keydown", (e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); $("form").requestSubmit(); } });
  $("analyze").onclick = analyzeLast;
  $("clear").onclick = () => {
    if (state.busy) return;
    state.history = []; state.lastUserText = null; $("analyze").disabled = true; $("analysis").innerHTML = "";
    resetPipeline(); showEmpty();
  };
}
init();
