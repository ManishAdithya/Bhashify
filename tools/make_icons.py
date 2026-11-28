"""Draw the Bhashify icons (orange tile with the Telugu letter అ) at every size needed.

    pip install pillow
    python tools/make_icons.py

Writes the Chrome extension icons (extension/icons/) and the installable web app icons
(static/icons/). Needs a font with Telugu glyphs: Nirmala UI ships with Windows; pass
another .ttf/.ttc otherwise.
"""

import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
FONT = sys.argv[1] if len(sys.argv) > 1 else r"C:\Windows\Fonts\Nirmala.ttc"
ORANGE, AMBER, INK = (255, 122, 47), (255, 181, 71), (11, 12, 15)


def gradient(s: int) -> Image.Image:
    """135° orange-to-amber gradient, like the website's logo (drawn small, then scaled up)."""
    n = 64
    small = Image.new("RGB", (n, n))
    px = small.load()
    for y in range(n):
        for x in range(n):
            t = (x + y) / (2 * (n - 1))
            px[x, y] = tuple(round(a + (b - a) * t) for a, b in zip(ORANGE, AMBER))
    return small.resize((s, s), Image.BICUBIC)


def icon(size: int, rounded: bool = True, glyph: float = 0.62) -> Image.Image:
    """rounded=False gives a full square (maskable / Apple icons: the OS crops it).
    glyph is the letter's size relative to the tile; maskable icons keep it inside the
    central safe zone so no shape the OS cuts can clip it."""
    scale = 8 if size <= 128 else 2               # draw big, then shrink: smooth edges
    s = size * scale
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    mask = Image.new("L", (s, s), 0 if rounded else 255)
    if rounded:
        ImageDraw.Draw(mask).rounded_rectangle((0, 0, s - 1, s - 1), radius=round(s * 0.22), fill=255)
    img.paste(gradient(s), (0, 0), mask)

    draw = ImageDraw.Draw(img)
    font = ImageFont.truetype(FONT, round(s * glyph), index=1 if FONT.endswith(".ttc") else 0)  # bold
    box = draw.textbbox((0, 0), "అ", font=font)
    w, h = box[2] - box[0], box[3] - box[1]
    draw.text(((s - w) / 2 - box[0], (s - h) / 2 - box[1]), "అ", font=font, fill=INK)
    return img.resize((size, size), Image.LANCZOS)


def save(img: Image.Image, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    img.save(path)
    print("wrote", path.relative_to(ROOT))


if __name__ == "__main__":
    for size in (16, 32, 48, 128):                                 # Chrome extension
        save(icon(size), ROOT / "extension" / "icons" / f"icon{size}.png")
    web = ROOT / "static" / "icons"                                # installable web app
    for size in (192, 512):
        save(icon(size), web / f"icon-{size}.png")
    save(icon(512, rounded=False, glyph=0.46), web / "maskable-512.png")
    save(icon(180, rounded=False, glyph=0.58).convert("RGB"), web / "apple-touch-icon.png")
