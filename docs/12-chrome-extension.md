# 12. The WhatsApp extension: how a Chrome extension works, and how the summaries are made

Code: `extension/` (the extension) and `app/summarize.py` (the server side).

## 12.1 The idea in one paragraph

A student from another state sits in a class group where everyone types Telglish. They open WhatsApp
Web, click the Bhashify icon, pick "yesterday" and get an English summary: what was discussed, the
important details, who said what, and what they need to do. The extension reads the messages already
on their screen; the server turns them into a summary with an LLM.

## 12.2 The parts of a Chrome extension (Manifest V3)

| Part | File | Runs where | Can do |
|---|---|---|---|
| **Manifest** | `manifest.json` | — | Declares everything: name, icons, permissions, which scripts run where. "V3" is the current version Chrome requires. |
| **Content script** | `parse.js`, `content.js`, `content.css` | *Inside* the WhatsApp Web page | Read and change the page's DOM. Can't call most `chrome.*` APIs, and is subject to the page's CORS rules. |
| **Side panel** | `sidepanel.html/.js/.css` | A panel next to the page, like a normal web page owned by the extension | All extension APIs, and `fetch` to any server listed in `host_permissions` without CORS problems. |
| **Background service worker** | `background.js` | In the background, no page; Chrome starts and stops it as needed | Context menus, opening the side panel, network calls for the content script. |

**Why this split matters:** the content script is the only part that can see WhatsApp's messages, but
it's the worst place to make network calls (it runs with the page's origin). So it reads, and hands
the data to the side panel or the background worker, which talk to the server.

## 12.3 How the parts talk: message passing

```
side panel ──chrome.tabs.sendMessage(tab, {type: "collect", start, end})──▶ content script
side panel ◀──────────── sendResponse({messages, earliest, reachedStart}) ─┘
side panel ◀──chrome.runtime.sendMessage({type: "progress", loaded}) ────── content script (while scrolling)
content script ──chrome.runtime.sendMessage({type: "translate", text})──▶ background ──fetch──▶ server
```

A listener that answers later must `return true`, which tells Chrome to keep the reply channel open.
Forgetting it is the classic extension bug: the caller gets `undefined`.

## 12.4 Reading WhatsApp Web

- Every text message has an attribute like `data-pre-plain-text="[10:32 pm, 27/11/2026] Ravi: "`.
  It's the most stable thing on the page (WhatsApp's CSS class names are randomised), so the
  extension relies on it.
- **Dates follow the computer's locale**: `27/11/2026`, `11/27/2026`, `27.11.26`, `2026-11-27`; times
  are 24-hour or am/pm (with an invisible "narrow no-break space" before "pm"). `parse.js` decides
  day/month order from *all* dates in the chat at once: if any first part is above 12, it must be the
  day. Only if every date is ambiguous does it fall back to the browser's language.
- **Older messages aren't in the page** until you scroll up. The content script scrolls the message
  list to the top, waits, reads again, and stops once it reaches the start time, or after three tries
  with nothing new. Then it scrolls back to where you were.
- Tested with `node --test tests/extension_parse.test.mjs` (pure functions, no browser needed).

## 12.5 Permissions and privacy

- `host_permissions` lists the sites the extension may read (`web.whatsapp.com`) and the server it
  may call. The zip downloaded from the website adds that website's own address, so a copy hosted on
  Vercel or Render calls itself.
- `optional_host_permissions` lets a user point the extension at another server from Settings;
  Chrome asks them first.
- Nothing is read until a click. Only the open chat, only the chosen period. The server keeps
  messages in memory for the length of the request and doesn't log them.
- Interview point: **names of group members are personal data.** The website says so plainly and
  suggests not using it where the group would mind.

## 12.6 How a summary is made (`app/summarize.py`)

1. **Filter** to the chosen period, drop empty messages, sort by time.
2. **Render** each message as `[m12 | Fri 27 Nov 2026 09:30] Ramya: text`. The weekday is there so
   the model can turn "repu" (tomorrow) into "Saturday 28 Nov".
3. **Split into parts** if it's too long (map-reduce). Gemini's huge context window usually fits a
   day in one part; on Groq's free tier (8,000 tokens a minute) the parts are about 12,000 characters
   and run one after another. More than 3 parts → "pick a shorter period" instead of a timeout.
4. **Ask for JSON** (JSON mode): overview, important details with `kind` and message `refs`, who said
   what, action items, and the skipped messages grouped by topic (`left_out`, each group with its
   message ids). The panel adds any message mentioned nowhere as "Other messages", so the reader
   can always see everything the summary left out.
5. **Clean the JSON** (`_clean`): unknown kinds become "other", refs to message ids that don't exist
   are dropped, at most 3 points per person. Never trust model output's shape.
6. **Merge** part summaries with a second prompt if there was more than one part.

**Prompt lessons from testing:** the first version listed a payment only under "important", not under
"For you", and said "the link was shared" without the link. Adding explicit rules ("every deadline
that applies to the reader MUST also be an action item", "put the link itself in the detail") fixed
both in 3 out of 3 runs. The model still sometimes writes "today" next to the date.

## 12.7 Likely questions

1. *Why an extension and not a WhatsApp bot?* WhatsApp's official API is for businesses, not personal
   groups, and bots need to be added to the group. An extension works for one person, on their own
   screen, with nothing added to the group.
2. *What happens when WhatsApp changes its page?* Reading breaks. Relying on one attribute instead of
   class names makes that less likely; the parser is unit-tested, so a fix is quick to check.
3. *How do you know the summary is right?* Every detail links back to the original messages, so the
   reader can check. Measuring it properly needs a labelled set of real chats: count missed details
   (recall) and invented ones (hallucinations). That's on the roadmap.
4. *Why does the model cite message ids?* Grounding. It makes hallucinations visible and lets the UI
   show the source, the same idea as the support agent's `[kb-..]` citations.
5. *What's map-reduce summarization?* Summarize chunks separately (map), then summarize the summaries
   (reduce). It works around context limits; the cost is that details spanning two chunks can be
   split, which the merge prompt has to stitch together.
