# 8. Code walkthrough: follow one request end to end

Let's follow the user typing **"naa delivery inka raledhu, tracking lo delivered ani undi"** in *Translate* mode and pressing Enter.

### Step 1: Browser (`static/app.js`)

On Enter, `sendMessage(text)`:
- adds your bubble and an empty bot bubble with a blinking cursor
- calls `fetch("/api/translate/stream", {method: "POST", body: {text, mode, model, history}})`
- loops over `readSSE(res)`, which yields events as they arrive. The browser's built-in `EventSource` only supports GET, so SSE is parsed by hand.

### Step 2: FastAPI receives it (`app/main.py → translate_stream`)

1. **Rate limit first** (`app/ratelimit.py`): has this visitor sent too many messages this minute or today, or has the whole demo hit its daily cap? If so, a `429` error with a `Retry-After` header. (Skipped in demo mode, which costs nothing.)
2. FastAPI parses the JSON into a `TranslateRequest`. Pydantic validates it (non-empty, ≤1500 characters, history shape). Bad input gets a `422` before our code runs.
3. `mode` and `model` are checked against the allowed lists (`400` if not).
4. History is trimmed to the last N turns.
5. Inside the stream, `prepare(...)` (`app/pipeline.py`) does **retrieval**, then in Translate mode the **Telugu-script pivot**, then builds the prompt. The CLI and the eval call the same function, so all three behave identically.
7. We return a `StreamingResponse` wrapping the `event_stream()` async generator. FastAPI starts sending as soon as the generator yields.

### Step 3: Retrieval (`app/retrieval.py`)

The message is normalised (`raledhu` → `raledu`), cut into character pieces (` ra`, `ral`, `ale`, `led`…), and turned into a TF-IDF vector. Its cosine similarity with every pool sentence is computed in under a millisecond, and the top 4 are returned. Only the **pool** split is ever loaded, never the test split.

### Step 4: Building the prompt (`app/prompts.py → build_messages`)

```
[system]    BASE_PERSONA (Telugu rules: spelling, dialects, slang, safety) + translate TASK + OUTPUT FORMAT
[user]      nenu ninna order chesanu kani inka delivery raledu      ← fixed example 1
[assistant] I placed an order yesterday, but it still hasn't been delivered.
  … 5 more fixed examples (Telangana slang, polite Andhra, short, spelling variants) …
[user]      inka raledu                                             ← retrieved example (similar)
[assistant] It hasn't come yet.
  … 3 more retrieved examples …
(… previous chat turns, if any …)
[user]      naa delivery inka raledhu, tracking lo delivered ani undi   ← the real input
```

Retrieved examples go **last**, closest to the real input, where they influence the model most. In other modes (explain, support…) the output format differs, so retrieved pairs go into the system prompt as a meaning reference instead.

### Step 4b: The Telugu-script pivot (`app/pipeline.py`, Translate mode only)

Before the translation, one extra model call runs in **native** mode and returns `నా డెలివరీ ఇంకా రాలేదు, ట్రాకింగ్ లో డెలివర్డ్ అని ఉంది`. That line is added to the translation's system prompt: *"The same message in Telugu script (auto-generated, may contain mistakes): …"*.

Why: error analysis showed most wrong translations were everyday verbs misread in English letters, and models know Telugu script far better. In the experiment it fixed 13 of 37 failing sentences and broke none of 10 correct ones.

It's skipped when the message is already in Telugu script, in demo mode, and in other modes. If the call fails, `prepare` catches the error and the app translates directly instead. Accuracy degrades a little, but the user still gets an answer (tested in `tests/test_pipeline.py`). The script is sent to the browser in the `meta` event and shown above the answer.

### Step 5: Two model calls at once (`event_stream` in `main.py`)

```python
yield sse("meta", {model, mode, demo_mode, examples})        # instantly
detect_task = asyncio.create_task(safe_detect(text))         # starts detection in the background
async for piece in stream_chat(messages, model):             # the answer, token by token
    yield sse("token", {"text": piece})
    if detect_task.done() and not sent:                      # detection finished? slip it in
        yield sse("detect", detect_task.result())
yield sse("done", {ttft_ms, total_ms, chunks, text})
```

- `stream_chat` (`app/llm.py`) calls Groq with `stream=True` and yields each chunk's text. Any provider error becomes an `LLMError` with a friendly message, such as "Daily limit of the free API tier is used up".
- `safe_detect` (`app/detect.py`) asks the model for JSON: language, `is_telugu`, code-mixing, dialect. It **never raises**: if detection fails, the UI shows "unknown" and the answer still arrives. A test checks exactly this.
- If the client disconnects, the `finally` block cancels the detection task so it doesn't leak.

### Step 6: Browser renders

- `meta` → stores the retrieved examples; *Detected* shows "detecting…"
- each `token` → appended to the text and re-rendered as Markdown
- `detect` → *Detected (LLM)* shows e.g. "Telglish · Telangana"
- `done` → shows timings, the model name, "4 similar examples" (hover to see them) and a Copy button
- `{user, assistant}` goes into `state.history`, because the API is stateless and the next message needs context

### Step 7 (optional): "Analyze last message"

`POST /api/analyze` → `build_analyze_messages` (JSON schema in the system prompt) → `complete_json` with `response_format={"type": "json_object"}` → `json.loads` → the Insights panel shows intent, sentiment, urgency and entities.

## Map of responsibilities

| File | Responsibility | Talks to |
|---|---|---|
| `static/app.js` | UI, SSE parsing, chat history | `main.py` over HTTP |
| `app/main.py` | Endpoints, validation, SSE, timing, parallel detection | everything below |
| `app/ratelimit.py` | Per-visitor and global limits | nothing (in-memory) |
| `app/retrieval.py` | Similar-example search over the pool | `data/telglish.jsonl` |
| `app/detect.py` | Language, script and dialect detection | `llm.py` |
| `app/prompts.py` | All prompt text and message building | nothing (pure functions) |
| `app/llm.py` | Provider calls, streaming, JSON mode, demo mode, errors | Groq / any OpenAI-compatible API |
| `app/config.py` | Settings from environment variables | `.env` |

This separation (UI / API / logic / external service / config) is called **separation of concerns**. It's why switching from Llama to GPT-OSS, when the provider retired Llama mid-project, only meant changing two default values in `config.py`.
