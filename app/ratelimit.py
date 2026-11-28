"""
Rate limiting — protects the API quota (and your wallet) once the app is public.

Every translation costs real tokens: the Telugu-script step, the answer AND the
parallel language detection.
On Groq's free tier GPT-OSS-120B allows ~200k tokens/day, i.e. roughly 40
translations per day for EVERYONE combined (3 calls each). Without limits, one visitor (or a bot)
could use it all up in minutes and the demo would break for every recruiter after.

Two layers:
  * per visitor (by IP): a few messages per minute and a daily allowance
  * global: a hard cap on all messages per day, whoever sends them

Implementation: a "sliding window log" — we keep the timestamps of recent requests
and count how many fall inside the window. Simple and exact; memory is tiny at this
scale. It lives in process memory, so it resets on restart and isn't shared between
several server processes. A multi-server deployment would keep these counters in
Redis instead.
"""

from __future__ import annotations

import math
import threading
import time
from collections import defaultdict, deque

from fastapi import HTTPException, Request

from . import config

MINUTE, DAY = 60, 24 * 60 * 60


class RateLimiter:
    def __init__(self, per_minute: int, per_day: int, global_per_day: int, clock=time.monotonic):
        self.per_minute, self.per_day, self.global_per_day = per_minute, per_day, global_per_day
        self.clock = clock                                   # injectable, so tests don't have to wait
        self.visitors: dict[str, deque[float]] = defaultdict(deque)
        self.everyone: deque[float] = deque()
        self.lock = threading.Lock()

    @staticmethod
    def _trim(log: deque[float], now: float, window: float) -> None:
        while log and log[0] <= now - window:
            log.popleft()

    def check(self, key: str) -> tuple[bool, int, str]:
        """Record one request for `key`. Returns (allowed, retry_after_seconds, reason)."""
        with self.lock:
            now = self.clock()
            log = self.visitors[key]
            self._trim(log, now, DAY)
            self._trim(self.everyone, now, DAY)

            if len(self.everyone) >= self.global_per_day:
                wait = self.everyone[0] + DAY - now
                return False, math.ceil(wait), "The demo has reached today's limit for all visitors."
            if len(log) >= self.per_day:
                wait = log[0] + DAY - now
                return False, math.ceil(wait), "You've reached today's message limit for this demo."
            recent = sum(1 for t in log if t > now - MINUTE)
            if recent >= self.per_minute:
                oldest_recent = next(t for t in log if t > now - MINUTE)
                wait = oldest_recent + MINUTE - now
                return False, math.ceil(wait), "Too many messages in a minute. Please slow down."

            log.append(now)
            self.everyone.append(now)
            if len(self.visitors) > 10_000:                   # forget idle visitors, bound memory
                for k in [k for k, v in self.visitors.items() if not v]:
                    del self.visitors[k]
            return True, 0, ""


limiter = RateLimiter(config.RATE_LIMIT_PER_MINUTE, config.RATE_LIMIT_PER_DAY, config.GLOBAL_DAILY_LIMIT)


def client_ip(request: Request) -> str:
    """Behind a hosting proxy (Vercel, Fly, ...), every request comes FROM the proxy, and
    the visitor's real IP is the first entry of X-Forwarded-For. Only trust that header
    when TRUST_PROXY=1: otherwise anyone could send a fake one to dodge the limit."""
    if config.TRUST_PROXY:
        forwarded = request.headers.get("x-forwarded-for", "")
        if forwarded:
            return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def enforce_rate_limit(request: Request) -> None:
    """FastAPI dependency for the endpoints that call the model."""
    if config.DEMO_MODE or not config.RATE_LIMIT_ENABLED:
        return                                               # demo mode makes no paid calls
    allowed, retry_after, reason = limiter.check(client_ip(request))
    if not allowed:
        raise HTTPException(429, reason, headers={"Retry-After": str(retry_after)})
