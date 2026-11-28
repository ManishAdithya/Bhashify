"""Turn rendered frames into the demo MP4 (website) and GIF (README).

    python tools/demo/make_video.py <frames-dir> [--fps 30]

Needs `pip install imageio-ffmpeg` (a full ffmpeg build). Writes:
    static/demo.mp4         1280x720 H.264, plays inline on the website
    static/demo-poster.jpg  the first frame of the summary, shown before the video loads
    docs/demo.gif           smaller and lower frame rate, for the README
"""

import argparse
import subprocess
from pathlib import Path

import imageio_ffmpeg

ROOT = Path(__file__).resolve().parents[2]
FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()


def run(*args: str) -> None:
    subprocess.run([FFMPEG, "-y", "-loglevel", "error", *args], check=True)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("frames")
    ap.add_argument("--fps", type=int, default=30)
    ap.add_argument("--gif-width", type=int, default=720)
    ap.add_argument("--gif-fps", type=int, default=10)
    ap.add_argument("--poster", type=int, default=0, help="frame number for the poster image")
    args = ap.parse_args()
    pattern = str(Path(args.frames) / "f%05d.png")

    mp4 = ROOT / "static" / "demo.mp4"
    run("-framerate", str(args.fps), "-i", pattern, "-c:v", "libx264", "-preset", "slow", "-crf", "24",
        "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(mp4))

    poster = ROOT / "static" / "demo-poster.jpg"
    run("-i", str(Path(args.frames) / f"f{args.poster:05d}.png"), "-q:v", "3", str(poster))

    # GIF: one palette for the whole video, then dither with it. Lower fps and width keep the
    # file small enough for a README.
    gif = ROOT / "docs" / "demo.gif"
    palette = Path(args.frames) / "palette.png"
    scale = f"fps={args.gif_fps},scale={args.gif_width}:-1:flags=lanczos"
    run("-framerate", str(args.fps), "-i", pattern, "-vf", f"{scale},palettegen=max_colors=128:stats_mode=diff", str(palette))
    run("-framerate", str(args.fps), "-i", pattern, "-i", str(palette), "-lavfi",
        f"{scale}[x];[x][1:v]paletteuse=dither=bayer:bayer_scale=4:diff_mode=rectangle", "-loop", "0", str(gif))

    for f in (mp4, poster, gif):
        print(f"{f.relative_to(ROOT)}  {f.stat().st_size / 1e6:.2f} MB")


if __name__ == "__main__":
    main()
