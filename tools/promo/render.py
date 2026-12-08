"""Render tools/promo/promo.html to frames, make the soundtrack, and encode the promo MP4.

    python tools/promo/render.py                 # everything -> tools/promo/out/bhashify-promo.mp4
    python tools/promo/render.py --stills 3 15 24 # only screenshots at those seconds (for checking)
    python tools/promo/render.py --from 30 --to 40  # re-render part of the frames

Every frame is drawn by the page's renderAt(t) and screenshotted through Chrome's DevTools
protocol, so the video is frame-exact no matter how fast the machine is. Needs Chrome,
`pip install websockets imageio-ffmpeg`, and internet for the web fonts.
"""

from __future__ import annotations

import argparse
import asyncio
import base64
import json
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import imageio_ffmpeg
import websockets

HERE = Path(__file__).resolve().parent
OUT = HERE / "out"
CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
PORT = 9351


async def session():
    proc = subprocess.Popen([CHROME, "--headless=new", f"--remote-debugging-port={PORT}", f"--user-data-dir={OUT / 'chrome'}",
                             "--no-first-run", "--hide-scrollbars", "--force-device-scale-factor=1", "--window-size=1920,1080", "about:blank"],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(100):
        try:
            page = next(t for t in json.load(urllib.request.urlopen(f"http://127.0.0.1:{PORT}/json")) if t["type"] == "page")
            break
        except Exception:
            time.sleep(0.1)
    ws = await websockets.connect(page["webSocketDebuggerUrl"], max_size=50_000_000)
    n = 0

    async def call(method, **params):
        nonlocal n
        n += 1
        i = n
        await ws.send(json.dumps({"id": i, "method": method, "params": params}))
        while True:
            r = json.loads(await ws.recv())
            if r.get("id") == i:
                if "error" in r:
                    raise RuntimeError(f"{method}: {r['error']}")
                return r.get("result", {})

    async def ev(expr):
        r = await call("Runtime.evaluate", expression=expr, awaitPromise=True, returnByValue=True)
        if "exceptionDetails" in r:
            raise RuntimeError(json.dumps(r["exceptionDetails"])[:800])
        return r.get("result", {}).get("value")

    await call("Emulation.setDeviceMetricsOverride", width=1920, height=1080, deviceScaleFactor=1, mobile=False)
    await call("Page.enable")
    await call("Page.navigate", url=(HERE / "promo.html").as_uri() + "?render")
    for _ in range(200):
        try:
            if await ev("window.ready ? window.ready.then(() => true) : false"):
                break
        except RuntimeError:
            pass
        await asyncio.sleep(0.1)
    await asyncio.sleep(0.5)
    return proc, ws, call, ev


async def shoot(call, ev, t: float, path: Path, fmt="jpeg"):
    await ev(f"renderAt({t})")
    shot = await call("Page.captureScreenshot", format=fmt, quality=94, optimizeForSpeed=True) if fmt == "jpeg" else await call("Page.captureScreenshot", format="png")
    path.write_bytes(base64.b64decode(shot["data"]))


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stills", nargs="*", type=float)
    ap.add_argument("--from", dest="t0", type=float, default=0)
    ap.add_argument("--to", dest="t1", type=float)
    ap.add_argument("--no-encode", action="store_true")
    args = ap.parse_args()
    OUT.mkdir(exist_ok=True)
    proc, ws, call, ev = await session()
    try:
        dur, fps = await ev("DURATION"), await ev("FPS")
        if args.stills is not None:
            (OUT / "stills").mkdir(exist_ok=True)
            for t in args.stills:
                await shoot(call, ev, t, OUT / "stills" / f"t{t:06.2f}.png", "png")
                print("still", t)
            return
        frames = OUT / "frames"
        frames.mkdir(exist_ok=True)
        f0, f1 = int(args.t0 * fps), int((args.t1 or dur) * fps)
        t_start = time.time()
        for f in range(f0, f1):
            await shoot(call, ev, f / fps, frames / f"f{f:05d}.jpg")
            if f % 150 == 0:
                print(f"frame {f}/{f1}  {time.time() - t_start:.0f}s", flush=True)
    finally:
        await ws.close()
        proc.kill()
    if args.no_encode or args.stills is not None:
        return
    subprocess.run([sys.executable, str(HERE / "soundtrack.py"), str(OUT / "soundtrack.wav")], check=True)
    ff = imageio_ffmpeg.get_ffmpeg_exe()
    mp4 = OUT / "bhashify-promo.mp4"
    subprocess.run([ff, "-y", "-loglevel", "error", "-framerate", str(fps), "-i", str(OUT / "frames" / "f%05d.jpg"), "-i", str(OUT / "soundtrack.wav"),
                    "-c:v", "libx264", "-preset", "slow", "-crf", "21", "-tune", "grain", "-vf", "scale=out_range=tv,format=yuv420p", "-color_range", "tv", "-maxrate", "14M", "-bufsize", "28M", "-c:a", "aac", "-b:a", "192k",
                    "-shortest", "-movflags", "+faststart", str(mp4)], check=True)
    print(mp4, f"{mp4.stat().st_size / 1e6:.1f} MB")


if __name__ == "__main__":
    asyncio.run(main())
