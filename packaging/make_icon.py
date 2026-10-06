"""Draw the app icon: trade routes radiating from Alberta across distance rings.

Writes packaging/icon.png (1024 px), icon.icns (macOS) and icon.ico (Windows).
Usage:  python packaging/make_icon.py        (needs Pillow; .icns needs macOS)
"""
import math
import platform
import shutil
import subprocess
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
SIZE, SCALE = 1024, 4                      # drawn at 4x and reduced, for smooth edges
NAVY_TOP, NAVY_BOTTOM = (22, 37, 61), (10, 18, 32)
GOLD, SKY, INK, RING = (237, 161, 0), (85, 152, 231), (245, 242, 234), (58, 78, 110)
# (bearing in degrees clockwise from north, length, width, colour)
ROUTES = [(100, 300, 96, GOLD), (318, 400, 34, GOLD), (296, 350, 20, GOLD),
          (38, 470, 26, SKY), (58, 400, 16, SKY), (165, 330, 16, GOLD)]


def draw():
    n = SIZE * SCALE
    pad, radius = 100 * SCALE, 185 * SCALE     # macOS-style rounded tile with a margin
    tile = Image.new("RGB", (n, n))
    px = ImageDraw.Draw(tile)
    for y in range(n):                         # vertical gradient
        t = y / n
        px.line([(0, y), (n, y)], fill=tuple(round(a + (b - a) * t) for a, b in zip(NAVY_TOP, NAVY_BOTTOM)))
    cx, cy = 0.47 * n, 0.56 * n
    for r in (150, 290, 430):
        r *= SCALE
        px.ellipse([cx - r, cy - r, cx + r, cy + r], outline=RING, width=5 * SCALE)
    for bearing, length, width, colour in ROUTES:
        a = math.radians(bearing)
        x, y = cx + length * SCALE * math.sin(a), cy - length * SCALE * math.cos(a)
        w = width * SCALE
        px.line([(cx, cy), (x, y)], fill=colour, width=w)
        px.ellipse([x - w / 2, y - w / 2, x + w / 2, y + w / 2], fill=colour)      # round cap
        d = w * 0.5 + 16 * SCALE
        px.ellipse([x - d, y - d, x + d, y + d], fill=colour, outline=NAVY_BOTTOM, width=8 * SCALE)
    h = 46 * SCALE
    px.ellipse([cx - h, cy - h, cx + h, cy + h], fill=INK, outline=NAVY_BOTTOM, width=12 * SCALE)

    mask = Image.new("L", (n, n), 0)
    ImageDraw.Draw(mask).rounded_rectangle([pad, pad, n - pad, n - pad], radius=radius, fill=255)
    icon = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    icon.paste(tile, (0, 0), mask)
    return icon.resize((SIZE, SIZE), Image.LANCZOS)


def main():
    icon = draw()
    icon.save(HERE / "icon.png")
    icon.save(HERE / "icon.ico", sizes=[(s, s) for s in (16, 24, 32, 48, 64, 128, 256)])
    if platform.system() == "Darwin" and shutil.which("iconutil"):
        with tempfile.TemporaryDirectory() as tmp:
            iconset = Path(tmp) / "icon.iconset"
            iconset.mkdir()
            for s in (16, 32, 128, 256, 512):
                icon.resize((s, s), Image.LANCZOS).save(iconset / "icon_{0}x{0}.png".format(s))
                icon.resize((2 * s, 2 * s), Image.LANCZOS).save(iconset / "icon_{0}x{0}@2x.png".format(s))
            subprocess.run(["iconutil", "-c", "icns", str(iconset), "-o", str(HERE / "icon.icns")], check=True)
    print("wrote icon.png, icon.ico" + (", icon.icns" if (HERE / "icon.icns").exists() else ""))


if __name__ == "__main__":
    main()
