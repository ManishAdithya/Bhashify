# 3. Streaming: making it *feel* instant

## 3.1 The problem

A 70B model might take 1.5 seconds to write a full answer. Without streaming:

```
user clicks Send ... 1.5 s of nothing ... whole answer appears
```

With streaming:

```
user clicks Send ... 0.2 s ... "I" " placed" " an" " order" ... (finishes at 1.5 s)
```

**Same total time, but it feels 7× faster**, because the user starts reading almost immediately. The key metric is **TTFT: Time To First Token**. The UI's *Performance* card shows it, and you can quote it on your resume.

## 3.2 Layer 1: model → our server

In `app/llm.py`:

```python
stream = await client.chat.completions.create(..., stream=True)
async for chunk in stream:
    delta = chunk.choices[0].delta.content   # a few characters of new text
    if delta:
        yield delta
```

- `stream=True` tells the provider to send pieces as they're generated.
- `async for` loops over pieces as they arrive over the network.
- `yield` makes our function a **generator**: it hands out values one at a time instead of building one big result. `async def` + `yield` is an **async generator**.

### Quick primer: `async` / `await`

A web server handles many users at once. Waiting for the LLM is mostly *waiting on the network*. `await` means "pause me here and let the server do other work until the data arrives". That's how one Python process can stream to dozens of users at the same time without threads. Learn more in [10-resources.md](10-resources.md) (Real Python's async guide).

## 3.3 Layer 2: our server → browser (Server-Sent Events)

**SSE** is a dead-simple standard for a server to push a stream of messages over one normal HTTP response. The format is plain text:

```
event: meta
data: {"model": "openai/gpt-oss-120b", "examples": [...]}

event: token
data: {"text": "I placed"}

event: detect
data: {"label": "Telglish · Telangana", "is_telugu": true, ...}

event: token
data: {"text": " an order"}

event: done
data: {"ttft_ms": 210, "total_ms": 1400, ...}

```

Each event is `event:` + `data:` lines followed by a **blank line**. In `app/main.py`, `sse()` formats one event, and `StreamingResponse(event_stream(), media_type="text/event-stream")` sends them as they're yielded.

Our event design:
- `meta` first: the model and the retrieved examples, so the UI updates instantly
- `token` for every piece of text
- `detect` whenever the parallel language-detection call finishes, slipped in between tokens
- `error` if the LLM fails mid-stream (the HTTP status is already 200 by then, so errors must be sent *inside* the stream)
- `done` with timing stats

**Why not WebSockets?** WebSockets are two-way and more complex. We only need server → client after one request, so SSE is simpler and works through most proxies. (ChatGPT-style apps commonly use SSE too.)

## 3.4 Layer 3: the browser

The browser's built-in `EventSource` only supports GET requests, but we need POST (to send text, mode and history). So `static/app.js → readSSE()` reads the raw stream with `fetch` + `response.body.getReader()` and splits on `"\n\n"`.

One subtle point: **network chunks don't line up with events.** One chunk may contain half an event, or three events. So we keep a `buffer` and only process complete events. This "buffer until delimiter" pattern shows up everywhere in networking.

Each token re-renders the Markdown of the full text so far, which is why you see bold text and bullet lists form live.

## 3.5 Exercises

1. Run `python cli.py` and watch tokens appear. Then in `cli.py` remove `flush=True` from `print`. What changes? (Output gets buffered and appears in bursts.)
2. Use `curl` to see the raw SSE stream (`-N` disables buffering):
   ```bash
   curl -N -X POST localhost:8000/api/translate/stream -H "Content-Type: application/json" -d '{"text":"nenu repu vastanu"}'
   ```
3. Add a **Stop** button: in `app.js`, create an `AbortController`, pass `signal` to `fetch`, and call `controller.abort()` on click.
