"""Draw the app icons (gold kolam rosette on midnight indigo). Run: python scripts/make_icons.py"""
import math
from pathlib import Path

from PIL import Image, ImageDraw

OUT = Path(__file__).parent.parent / "frontend"
BG, GOLD = (10, 14, 36), (242, 195, 91)


def petal(cx, cy, angle, inner, outer, width, steps=40):
    """Leaf shape from radius inner to outer, pointing at angle (degrees)."""
    pts = []
    for side in (1, -1):
        for i in range(steps + 1):
            t = i / steps if side == 1 else 1 - i / steps
            r = inner + (outer - inner) * t
            w = side * width * math.sin(math.pi * t)
            a = math.radians(angle)
            pts.append((cx + r * math.sin(a) + w * math.cos(a), cy - r * math.cos(a) + w * math.sin(a)))
    return pts


def icon(size, maskable=False):
    s = 4  # draw large, then shrink for smooth edges
    n = size * s
    img = Image.new("RGB", (n, n), BG)
    d = ImageDraw.Draw(img)
    c, scale = n / 2, (0.36 if maskable else 0.46) * n
    line = max(2, int(n * 0.018))
    for i in range(8):
        d.line(petal(c, c, i * 45, 0.28 * scale, scale, 0.22 * scale) + [petal(c, c, i * 45, 0.28 * scale, scale, 0.22 * scale)[0]], fill=GOLD, width=line, joint="curve")
    for i in range(8):
        d.line(petal(c, c, i * 45 + 22.5, 0.24 * scale, 0.62 * scale, 0.12 * scale) + [petal(c, c, i * 45 + 22.5, 0.24 * scale, 0.62 * scale, 0.12 * scale)[0]], fill=GOLD, width=line, joint="curve")
    r = 0.2 * scale
    d.ellipse((c - r, c - r, c + r, c + r), outline=GOLD, width=line)
    r = 0.06 * scale
    d.ellipse((c - r, c - r, c + r, c + r), fill=GOLD)
    return img.resize((size, size), Image.LANCZOS)


if __name__ == "__main__":
    icon(192).save(OUT / "icon-192.png")
    icon(512).save(OUT / "icon-512.png")
    icon(512, maskable=True).save(OUT / "icon-maskable.png")
    print("icons written to", OUT)
