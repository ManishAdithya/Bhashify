"""Draw the extension icons (orange tile with the Telugu letter అ) at every size Chrome needs.

    pip install pillow
    python tools/make_icons.py

Needs a font with Telugu glyphs: Nirmala UI ships with Windows; pass another .ttf/.ttc otherwise.
"""

import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

OUT = Path(__file__).resolve().parent.parent / "extension" / "icons"
FONT = sys.argv[1] if len(sys.argv) > 1 else r"C:\Windows\Fonts\Nirmala.ttc"
ORANGE, AMBER, INK = (255, 122, 47), (255, 181, 71), (11, 12, 15)


def icon(size: int) -> Image.Image:
    scale = 8                                    # draw big, then shrink: smooth edges
    s = size * scale
    grad = Image.new("RGB", (s, s))
    px = grad.load()
    for y in range(s):
        for x in range(s):
            t = (x + y) / (2 * s)                # 135° gradient, like the website's logo
            px[x, y] = tuple(round(a + (b - a) * t) for a, b in zip(ORANGE, AMBER))
    mask = Image.new("L", (s, s), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, s - 1, s - 1), radius=round(s * 0.22), fill=255)
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    img.paste(grad, (0, 0), mask)

    draw = ImageDraw.Draw(img)
    font = ImageFont.truetype(FONT, round(s * 0.62), index=1 if FONT.endswith(".ttc") else 0)  # bold
    box = draw.textbbox((0, 0), "అ", font=font)
    w, h = box[2] - box[0], box[3] - box[1]
    draw.text(((s - w) / 2 - box[0], (s - h) / 2 - box[1]), "అ", font=font, fill=INK)
    return img.resize((size, size), Image.LANCZOS)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    for size in (16, 32, 48, 128):
        icon(size).save(OUT / f"icon{size}.png")
        print("wrote", OUT / f"icon{size}.png")
