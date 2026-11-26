"""Rate limiting, tested with a fake clock so no test has to wait a real minute."""

import os

os.environ["DEMO_MODE"] = "1"

from fastapi.testclient import TestClient  # noqa: E402

from app import config, ratelimit  # noqa: E402
from app.main import app  # noqa: E402
from app.ratelimit import RateLimiter  # noqa: E402


class FakeClock:
    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now


def test_per_minute_limit_and_recovery():
    clock = FakeClock()
    rl = RateLimiter(per_minute=2, per_day=100, global_per_day=100, clock=clock)
    assert rl.check("a")[0] and rl.check("a")[0]
    allowed, retry, reason = rl.check("a")
    assert not allowed and 0 < retry <= 60 and "minute" in reason
    assert rl.check("b")[0]                     # other visitors are unaffected
    clock.now += 61
    assert rl.check("a")[0]                     # window has moved on


def test_per_day_limit():
    clock = FakeClock()
    rl = RateLimiter(per_minute=100, per_day=3, global_per_day=100, clock=clock)
    for _ in range(3):
        assert rl.check("a")[0]
        clock.now += 61
    allowed, retry, reason = rl.check("a")
    assert not allowed and "today" in reason and retry > 23 * 3600
    clock.now += 24 * 3600
    assert rl.check("a")[0]


def test_global_cap_applies_to_everyone():
    rl = RateLimiter(per_minute=100, per_day=100, global_per_day=2, clock=FakeClock())
    assert rl.check("a")[0] and rl.check("b")[0]
    allowed, _, reason = rl.check("c")
    assert not allowed and "all visitors" in reason


def test_rejected_requests_do_not_count():
    clock = FakeClock()
    rl = RateLimiter(per_minute=1, per_day=100, global_per_day=100, clock=clock)
    assert rl.check("a")[0]
    for _ in range(5):
        assert not rl.check("a")[0]             # hammering while blocked doesn't extend the block
    clock.now += 61
    assert rl.check("a")[0]


def test_api_returns_429_with_retry_after(monkeypatch):
    monkeypatch.setattr(config, "DEMO_MODE", False)         # limits only apply to real API calls
    monkeypatch.setattr(ratelimit, "limiter", RateLimiter(1, 100, 100, clock=FakeClock()))
    monkeypatch.setattr("app.main.detect", _fake_detect)
    client = TestClient(app)
    assert client.post("/api/detect", json={"text": "nenu vastanu"}).status_code == 200
    r = client.post("/api/detect", json={"text": "nenu vastanu"})
    assert r.status_code == 429 and int(r.headers["retry-after"]) > 0


def test_forwarded_ip_only_trusted_behind_proxy(monkeypatch):
    class Req:
        headers = {"x-forwarded-for": "1.2.3.4, 10.0.0.1"}

        class client:
            host = "10.0.0.1"
    monkeypatch.setattr(config, "TRUST_PROXY", False)
    assert ratelimit.client_ip(Req()) == "10.0.0.1"         # header could be faked: ignore it
    monkeypatch.setattr(config, "TRUST_PROXY", True)
    assert ratelimit.client_ip(Req()) == "1.2.3.4"


async def _fake_detect(text):
    from app.detect import _demo_detect
    return _demo_detect(text)
