# 4. The backend: APIs, FastAPI, validation, secrets

## 4.1 What's an API?

An **API** (Application Programming Interface) is a way for programs to talk to each other. Web APIs use **HTTP**, the same protocol your browser uses:

| Part | Example |
|---|---|
| Method | `GET` (read), `POST` (send data / do something) |
| URL / path | `/api/translate/stream` |
| Headers | `Content-Type: application/json`, `Authorization: Bearer <key>` |
| Body | `{"text": "nenu repu vastanu", "mode": "translate"}` (JSON) |
| Status code | `200` OK · `400` bad request · `401` bad key · `422` invalid data · `429` rate limited · `500`/`502` server error |

Our app is **both**: a *client* of Groq's API and a *server* offering its own API to the browser.

## 4.2 FastAPI in 60 seconds

```python
app = FastAPI()

@app.get("/api/health")          # when someone GETs this path...
def health():                    # ...run this function...
    return {"status": "ok"}      # ...and send this back as JSON
```

Why FastAPI: modern, fast, async-friendly, and it **auto-generates interactive docs**. Run the server and open `http://localhost:8000/docs`. You can try every endpoint from the browser.

## 4.3 Validation with Pydantic

```python
class TranslateRequest(BaseModel):
    text: str = Field(..., min_length=1)
    mode: str = "translate"
    history: list[Turn] = []
```

FastAPI reads the JSON body, checks it against this class, and if it's wrong (missing `text`, `history` not a list…) returns a clear **422** error automatically. Our own `@field_validator` also rejects empty or overly long text (so nobody can send a 1 MB message and burn your token quota). **Never trust input from the outside world.**

## 4.4 Configuration and secrets

`app/config.py` reads settings from **environment variables**, loaded from a `.env` file by `python-dotenv`.

- Your **API key is a password.** Anyone who has it can spend your quota.
- `.env` is in `.gitignore`, so it never gets committed. `.env.example` (no real key) is committed so others know what to set.
- If you ever push a key to GitHub by accident, **revoke it immediately** in the Groq console. Bots scan GitHub for keys within minutes.
- The key lives only on the server. The browser never sees it. That's why we have a backend at all instead of calling Groq straight from JavaScript.

## 4.5 Error handling

LLM APIs fail: bad key, rate limit, model retired, network down. `llm.py → _friendly_error()` turns ugly exceptions into messages a user can act on. A polished project handles the unhappy path, and interviewers notice.

## 4.6 Tests

`tests/test_app.py` uses FastAPI's `TestClient` to call endpoints without a real server, in **demo mode**, so tests are free, fast and don't need internet. We test *our* logic (validation, prompt building, SSE format), not the LLM's quality (that's doc 6).

```bash
pytest -q
```

## 4.7 Exercises

1. Open `/docs`, expand `POST /api/analyze`, click *Try it out*, and send a Telglish complaint. Then send a Hindi one and look at `is_telugu`.
2. Send `{"text": ""}` to `/api/translate/stream`. Read the 422 error message.
3. Add a `GET /api/examples` endpoint returning the example sentences, and make the UI load them from there instead of hard-coding them in `app.js`.
4. Write a new test that checks the `native` mode prompt mentions "తెలుగు".
