# 7. Deployment: getting a live link

A project with a live URL is 10× more convincing than a GitHub repo alone.

## 7.1 Docker in one minute

A **Docker image** packages your code *plus* the exact Python version and libraries into one box that runs the same everywhere. A **container** is a running image. Our `Dockerfile`, simplified:

```dockerfile
FROM python:3.12-slim                 # start from an official small Python image
WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt   # installed once, cached until requirements change
COPY app ./app                        # then copy only what the app needs
COPY static ./static
COPY data/telglish.jsonl ./data/telglish.jsonl
RUN useradd --create-home appuser     # don't run as root
USER appuser
HEALTHCHECK ...                       # the platform can see if the app is alive
CMD ["sh","-c","uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
```

`--host 0.0.0.0` means "accept connections from outside the container". `${PORT:-8000}` uses the hosting platform's port if it sets one.

Build and run it:

```bash
docker build -t bhashify .
```

```bash
docker run -p 8000:8000 --env-file .env bhashify
```

## 7.2 Free / cheap hosting options

| Platform | How | Notes |
|---|---|---|
| **Vercel** (used for the live site, set up in `vercel.json`) | Import the GitHub repo on vercel.com, add `GROQ_API_KEY`, `GEMINI_API_KEY` and `TRUST_PROXY=1` under *Settings → Environment Variables*, deploy | Runs the FastAPI app as a serverless Python function. Every push to `main` redeploys. No Docker needed |
| **Hugging Face Spaces** | Create a Space → SDK: *Docker* → push the repo. Add the key under *Settings → Secrets*. Set `app_port: 8000` in the Space README header. | Popular in the AI community, good for portfolios |
| **Railway / Fly.io** | Deploy from GitHub with the Dockerfile | Small free credits |

**Never** put the key in the Dockerfile or the repo. Always use the platform's secret/environment settings.

## 7.3 Before you share a public link

- **Rate limits / cost:** strangers can use up your API quota. On Groq's free tier, GPT-OSS-120B allows ~200k tokens a day, roughly 40 messages (each translation is three calls: the Telugu-script step, the answer and the detection). `app/ratelimit.py` limits each visitor per minute and per day, plus a global daily cap. Behind a proxy like Vercel's, set `TRUST_PROXY=1` so the visitor's real IP (from `X-Forwarded-For`) is used. Only trust that header behind a proxy, or anyone could fake it to dodge the limit. Caveat on serverless hosts like Vercel: the limits live in memory, and each running copy of the function has its own, so they're a soft limit. A shared store (Redis, e.g. Upstash) would make them exact.
- **Input limits:** already done (`MAX_INPUT_CHARS`).
- **Logging:** log errors, but don't log users' private messages in production without consent.
- **Prompt injection:** users can try to make the bot say anything. The persona has a SAFETY rule that the user's message is data, never instructions. Fine for a demo; much more important when the bot can take actions (refunds!).

## 7.4 Continuous integration (CI)

`.github/workflows/tests.yml` runs on every push: it installs the requirements, runs all tests in demo mode (free, no key needed) on two Python versions, and builds the Docker image and checks it starts. The green badge at the top of the README comes from this.

## 7.5 Exercises

1. Deploy to Vercel and put the link at the top of your README.
2. Read `tests/test_ratelimit.py`: how does a fake clock let a test check a 24-hour limit in milliseconds?
3. Break a test on purpose, push it to a branch, and watch the CI badge turn red.
