# 7. Deployment: getting a live link

A project with a live URL is 10× more convincing than a GitHub repo alone.

## 7.1 Docker in one minute

A **Docker image** packages your code *plus* the exact Python version and libraries into one box that runs the same everywhere. A **container** is a running image. Our `Dockerfile`:

```dockerfile
FROM python:3.12-slim          # start from an official small Python image
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt   # installed once, cached
COPY . .                       # then copy the code
CMD ["sh","-c","uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
```

`--host 0.0.0.0` means "accept connections from outside the container". `${PORT:-8000}` uses the hosting platform's port if it sets one.

Build and run it:

```bash
docker build -t airomanizer .
```

```bash
docker run -p 8000:8000 --env-file .env airomanizer
```

## 7.2 Free / cheap hosting options

| Platform | How | Notes |
|---|---|---|
| **Render** | New → Web Service → connect GitHub repo → it detects the Dockerfile. Add `GROQ_API_KEY` under *Environment*. | Free tier sleeps when idle (first request is slow) |
| **Hugging Face Spaces** | Create a Space → SDK: *Docker* → push the repo. Add the key under *Settings → Secrets*. Set `app_port: 8000` in the Space README header. | Popular in the AI community, good for portfolios |
| **Railway / Fly.io** | Deploy from GitHub with the Dockerfile | Small free credits |

**Never** put the key in the Dockerfile or the repo. Always use the platform's secret/environment settings.

## 7.3 Before you share a public link

- **Rate limits / cost:** strangers can use up your free Groq quota. Add basic rate limiting (e.g. the `slowapi` package: N requests per minute per IP), or keep the link for recruiters only.
- **Input limits:** already done (`MAX_INPUT_CHARS`).
- **Logging:** log errors, but don't log users' private messages in production without consent.
- **Prompt injection:** users can try to make the bot say anything. Fine for a demo; matters a lot when the bot can take actions (refunds!).

## 7.4 Exercises

1. Deploy to Render or Hugging Face Spaces and put the link at the top of your README.
2. Add `slowapi` rate limiting to `/api/translate/stream` (10 requests/minute/IP).
3. Add a GitHub Actions workflow that runs `pytest` on every push (search "GitHub Actions Python starter workflow"). The green ✅ badge looks great on a repo.
