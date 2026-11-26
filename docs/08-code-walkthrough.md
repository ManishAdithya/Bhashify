# 8. Code walkthrough: follow one request end to end

Let's follow the user typing **"nenu ninna order chesanu kani inka delivery raledu"** in *Translate* mode and pressing Enter.

### Step 1: Browser (`static/app.js`)

1. While typing, `liveDetect()` waits until you pause for 300 ms (**debouncing**, so we don't call the server on every keystroke), then calls `POST /api/detect` and shows "Looks like: Telugu".
2. On Enter, `sendMessage(text)`:
   - adds your bubble and an empty bot bubble with a blinking cursor
   - `fetch("/api/translate/stream", {method: "POST", body: {text, mode, model, history}})`
   - loops over `readSSE(res)`, which yields events as they arrive

### Step 2: FastAPI receives it (`app/main.py → translate_stream`)

1. FastAPI parses the JSON into a `TranslateRequest`. Pydantic validates it (non-empty, ≤1500 chars, history shape). Bad input → 422 before our code even runs.
2. We check `mode` and `model` are allowed (400 if not).
3. `detect_language(text)` → `Detection(language="Telugu", confidence=1.0, …)`.
4. History is trimmed to the last N turns.
5. `build_messages(...)` builds the prompt.
6. We return a `StreamingResponse` wrapping the `event_stream()` async generator. FastAPI starts sending as soon as the generator yields.

### Step 3: The detector (`app/detect.py`)

`tokenize` → `["nenu", "ninna", "order", "chesanu", "kani", "inka", "delivery", "raledu"]`. Telugu markers found: nenu, ninna, chesanu, kani, inka, raledu = 6. Others = 0. Confidence = 6 / (6 + 0) = 1.0. English hints: order, delivery → english_ratio = 0.25.

### Step 4: Building the prompt (`app/prompts.py → build_messages`)

```
[system]    BASE_PERSONA + translate TASK + OUTPUT FORMAT + "Hint: looks like romanized Telugu"
[user]      nenu ninna order chesanu kani inka delivery raledu      ← few-shot example 1
[assistant] I placed an order yesterday, but it still hasn't been delivered.
[user]      bhai kal ka plan cancel kar de ...                       ← example 2
[assistant] Bro, cancel tomorrow's plan ...
[user]      enna da ivlo late ...                                    ← example 3
[assistant] Why are you so late? ...
(... previous chat turns, if any ...)
[user]      nenu ninna order chesanu kani inka delivery raledu       ← the real input
```

(Funny detail: the real input here is identical to example 1. In real life that's fine. In evaluation it would be **leakage**, see doc 6!)

### Step 5: Calling the LLM (`app/llm.py → stream_chat`)

- If `DEMO_MODE` (no key): yields a fake answer word by word with small sleeps.
- Else: `AsyncOpenAI(base_url=Groq).chat.completions.create(model=..., messages=..., temperature=0.3, max_tokens=700, stream=True)`, then `async for chunk` → `yield chunk.choices[0].delta.content`.
- Any exception becomes an `LLMError` with a friendly message.

### Step 6: Streaming back (`event_stream` in `main.py`)

```
yield sse("meta",  {detection, model, mode, demo_mode})   # instantly
for each piece from stream_chat:
    yield sse("token", {"text": piece})                    # as fast as Groq produces them
yield sse("done",  {ttft_ms, total_ms, chunks, chunks_per_sec, text})
```

If `LLMError` happens mid-way: `yield sse("error", {...})`.

### Step 7: Browser renders

- `meta` → *Performance → Detected* shows "Telugu (100%)".
- each `token` → append to `full`, re-render Markdown, scroll down.
- `done` → show TTFT/total/rate, add model name + Copy button.
- Push `{user, assistant}` into `state.history` so the next message has context.

### Step 8 (optional): "Analyze last message"

`POST /api/analyze` → `build_analyze_messages` (JSON schema in the system prompt) → `complete_json` with `response_format={"type": "json_object"}` → `json.loads` → the Insights panel renders intent / sentiment / urgency / entities as tags.

## Map of responsibilities

| File | Responsibility | Talks to |
|---|---|---|
| `static/app.js` | UI, SSE parsing, chat history | `main.py` over HTTP |
| `app/main.py` | HTTP endpoints, validation, SSE formatting, timing | detect, prompts, llm |
| `app/detect.py` | Fast rule-based language guess | nothing (pure function) |
| `app/prompts.py` | All prompt text and message building | nothing (pure function) |
| `app/llm.py` | Provider calls, streaming, JSON mode, demo mode, errors | Groq / any OpenAI-compatible API |
| `app/config.py` | Settings from env | `.env` |

This separation (UI / API / business logic / external service / config) is called **separation of concerns**. It's why switching providers or adding a mode touches only one file.
