// Talks to the Bhashify server. Used by the side panel and the background worker.
// Extension pages may call any server listed in host_permissions without CORS.
import { DEFAULT_SERVER } from "./config.js";

export class ApiError extends Error {}

export async function getServer() {
  const { server } = await chrome.storage.sync.get("server");
  return (server || DEFAULT_SERVER).replace(/\/+$/, "");
}

async function errorMessage(res) {
  try {
    const body = await res.json();
    if (typeof body.detail === "string") return body.detail;
    if (Array.isArray(body.detail)) return body.detail.map((d) => d.msg).join("; ");
  } catch { /* not JSON */ }
  if (res.status === 429) return "Too many requests. Please wait a bit and try again.";
  return `Server error (HTTP ${res.status}).`;
}

async function call(path, options = {}, timeoutMs = 90000) {
  const server = await getServer();
  let res;
  try {
    res = await fetch(server + path, { ...options, signal: AbortSignal.timeout(timeoutMs) });
  } catch (err) {
    if (err.name === "TimeoutError") throw new ApiError("The server took too long to answer. Try again.");
    throw new ApiError(`Can't reach ${server}. Check your internet or the server address in Settings.`);
  }
  if (!res.ok) throw new ApiError(await errorMessage(res));
  return res;
}

// Free hosting sleeps when idle; the first request can take ~50 s to wake it.
export async function health(timeoutMs = 70000) {
  return (await call("/api/health", {}, timeoutMs)).json();
}

export async function summarizeChat({ chat, start, end, messages }) {
  const res = await call("/api/summarize", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ chat, start, end, messages }),
  }, 180000);
  return res.json();
}

// Translate one message. The server streams Server-Sent Events: "meta" (incl. the
// Telugu-script reading), "token" (pieces of the English), "detect", "done" or "error".
// `context`: the messages just before it ("A: ..."), so short replies like "sare" and
// shortened words can be understood.
export async function translate(text, onProgress, context = []) {
  const res = await call("/api/translate/stream", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ text: text.slice(0, 1500), mode: "translate", context: context.slice(-6) }),
  });
  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  const result = { english: "", teluguScript: null, language: null };
  let buffer = "";
  for (;;) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    let cut;
    while ((cut = buffer.indexOf("\n\n")) >= 0) {
      const raw = buffer.slice(0, cut);
      buffer = buffer.slice(cut + 2);
      let event = "message";
      let data = "";
      for (const line of raw.split("\n")) {
        if (line.startsWith("event:")) event = line.slice(6).trim();
        else if (line.startsWith("data:")) data += line.slice(5).trim();
      }
      const payload = data ? JSON.parse(data) : {};
      if (event === "meta") result.teluguScript = payload.telugu_script || null;
      else if (event === "token") result.english += payload.text;
      else if (event === "detect") result.language = payload.label || null;
      else if (event === "error") throw new ApiError(payload.message || "Translation failed.");
      if (onProgress) onProgress({ ...result });
    }
  }
  result.english = result.english.trim();
  return result;
}
