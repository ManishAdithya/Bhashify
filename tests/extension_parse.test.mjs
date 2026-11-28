// Tests for extension/parse.js (how the extension reads WhatsApp Web's message times).
// Run with:  node --test tests/extension_parse.test.mjs
import { test } from "node:test";
import assert from "node:assert/strict";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const P = require("../extension/parse.js");

test("parses the data-pre-plain-text attribute", () => {
  assert.deepEqual(P.parsePre("[10:32 pm, 27/11/2026] Ravi Kumar: "),
    { time: "10:32 pm", date: "27/11/2026", sender: "Ravi Kumar" });
  assert.deepEqual(P.parsePre("[09:05, 27.11.2026] +91 98765 43210: "),
    { time: "09:05", date: "27.11.2026", sender: "+91 98765 43210" });
  assert.equal(P.parsePre("no brackets"), null);
});

test("sender names may contain colons and commas", () => {
  assert.equal(P.parsePre("[9:05 AM, 11/27/2026] Priya (CR): Dept, CSE: ").sender, "Priya (CR): Dept, CSE");
});

test("12- and 24-hour times, with WhatsApp's narrow no-break space", () => {
  assert.deepEqual(P.parseTime("10:32 pm"), [22, 32]);
  assert.deepEqual(P.parseTime("10:32 PM"), [22, 32]);
  assert.deepEqual(P.parseTime("12:05 am"), [0, 5]);
  assert.deepEqual(P.parseTime("12:05 p.m."), [12, 5]);
  assert.deepEqual(P.parseTime("23:59"), [23, 59]);
  assert.equal(P.parseTime("25:00"), null);
});

test("date order is decided from all dates in the chat", () => {
  assert.equal(P.dateOrder(["01/02/2026", "27/11/2026"], "en-US"), "dmy");
  assert.equal(P.dateOrder(["01/02/2026", "11/27/2026"], "en-IN"), "mdy");
  assert.equal(P.dateOrder(["2026-11-27"], "en-IN"), "ymd");
  // Ambiguous: fall back to the browser's language.
  assert.equal(P.dateOrder(["01/02/2026"], "en-US"), "mdy");
  assert.equal(P.dateOrder(["01/02/2026"], "en-IN"), "dmy");
});

test("local ISO times like <input type=datetime-local>", () => {
  assert.equal(P.toLocalIso("27/11/2026", "10:32 pm", "dmy"), "2026-11-27T22:32");
  assert.equal(P.toLocalIso("11/27/26", "9:05 am", "mdy"), "2026-11-27T09:05");
  assert.equal(P.toLocalIso("2026-11-27", "09:05", "ymd"), "2026-11-27T09:05");
  assert.equal(P.toLocalIso("31/13/2026", "09:05", "dmy"), null);
});

test("messages are sorted by time and numbered", () => {
  // Older messages are appended later while scrolling up; page order breaks ties.
  const rows = [
    { key: "c", date: "27/11/2026", time: "10:02", sender: "Priya", text: "fee" },
    { key: "d", date: "27/11/2026", time: "10:02", sender: "Kiran", text: "ok" },
    { key: "a", date: "27/11/2026", time: "09:12", sender: "Ravi", text: "lab" },
    { key: "x", date: "bad", time: "09:00", sender: "?", text: "skipped" },
  ];
  const out = P.toMessages(rows, "en-IN");
  assert.deepEqual(out.map((m) => [m.id, m.key, m.time]), [
    ["m1", "a", "2026-11-27T09:12"],
    ["m2", "c", "2026-11-27T10:02"],
    ["m3", "d", "2026-11-27T10:02"],
  ]);
});
