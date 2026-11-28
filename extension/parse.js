// Parsing of WhatsApp Web's message metadata. Pure functions, no DOM, so they can be
// tested on their own (tests/extension_parse.test.mjs).
//
// Every text message in WhatsApp Web carries an attribute like
//   data-pre-plain-text="[10:32 pm, 28/11/2026] Ravi Kumar: "
// The time and date follow the computer's locale: 24-hour or am/pm, and the date can be
// day/month/year, month/day/year or year-month-day, with "/", "." or "-".
(function (root) {
  const PRE = /^\[([^,\]]+),\s*([^\]]+)\]\s*([\s\S]*?):\s*$/;

  function parsePre(attr) {
    const m = (attr || "").match(PRE);
    if (!m) return null;
    return { time: m[1].trim(), date: m[2].trim(), sender: m[3].trim() };
  }

  function dateParts(date) {
    const parts = date.split(/[./-]/).map((x) => x.trim());
    if (parts.length !== 3 || parts.some((x) => !/^\d{1,4}$/.test(x))) return null;
    return parts;
  }

  // Which order the date parts are in, decided from ALL dates in the chat:
  // a first part above 12 can only be a day, a second part above 12 only a day too.
  function dateOrder(dates, locale) {
    const all = dates.map(dateParts).filter(Boolean);
    if (all.some((p) => p[0].length === 4)) return "ymd";
    if (all.some((p) => +p[0] > 12)) return "dmy";
    if (all.some((p) => +p[1] > 12)) return "mdy";
    return /^en-us$/i.test(locale || "") ? "mdy" : "dmy";
  }

  function parseTime(time) {
    const m = time.toLowerCase().replace(/\s+/g, " ").match(/^(\d{1,2})[:.](\d{2})(?:[:.]\d{2})?\s?([ap])?\.?\s?m?\.?$/);
    if (!m) return null;
    let h = +m[1];
    const min = +m[2];
    if (m[3] === "p" && h < 12) h += 12;
    if (m[3] === "a" && h === 12) h = 0;
    if (h > 23 || min > 59) return null;
    return [h, min];
  }

  const pad = (n) => String(n).padStart(2, "0");

  // -> "YYYY-MM-DDTHH:MM" (local time, the same format as <input type="datetime-local">)
  function toLocalIso(date, time, order) {
    const p = dateParts(date);
    const t = parseTime(time);
    if (!p || !t) return null;
    let [y, mo, d] = order === "ymd" ? p : order === "mdy" ? [p[2], p[0], p[1]] : [p[2], p[1], p[0]];
    y = +y < 100 ? 2000 + +y : +y;
    if (+mo < 1 || +mo > 12 || +d < 1 || +d > 31) return null;
    return `${y}-${pad(mo)}-${pad(d)}T${pad(t[0])}:${pad(t[1])}`;
  }

  // Raw rows ({time, date, sender, text, key}) in page order -> sorted messages with ids m1, m2, ...
  function toMessages(rows, locale) {
    const order = dateOrder(rows.map((r) => r.date), locale);
    const out = [];
    rows.forEach((r, i) => {
      const iso = toLocalIso(r.date, r.time, order);
      if (iso) out.push({ key: r.key, time: iso, sender: r.sender, text: r.text, _i: i });
    });
    out.sort((a, b) => (a.time < b.time ? -1 : a.time > b.time ? 1 : a._i - b._i));
    return out.map(({ _i, ...m }, i) => ({ id: `m${i + 1}`, ...m }));
  }

  const api = { parsePre, dateOrder, parseTime, toLocalIso, toMessages };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.BhashifyParse = api;
})(typeof globalThis !== "undefined" ? globalThis : this);
