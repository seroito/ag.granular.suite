#!/usr/bin/env python3
"""Draw the package's logo: a waveform cut into grains, each with its envelope (Cycling '74's icons: 500 x 500 PNG).

Usage:  make_logo.py OUT.png        (committed result: scripts/assets/ag.granular.suite.logo.png; needs Pillow)
"""
import math
import sys


def main(argv):
    if len(argv) != 1 or argv[0].startswith('-') or not argv[0].endswith('.png'):
        print(__doc__)
        return 2
    from PIL import Image, ImageDraw
    k, n = 4, 500
    img = Image.new('RGBA', (n * k, n * k), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([8 * k, 8 * k, (n - 8) * k, (n - 8) * k], 70 * k, fill=(58, 60, 66, 255))
    # grains: centre x, centre y, width, height, colour (the suite's orange and light greys)
    for cx, cy, w, h, c in ((118, 300, 130, 150, (200, 202, 206)), (205, 215, 150, 220, (255, 150, 40)),
                            (300, 290, 140, 180, (235, 236, 238)), (385, 205, 120, 150, (255, 190, 110))):
        x = -w / 2
        while x <= w / 2:
            env = 0.5 + 0.5 * math.cos(2 * math.pi * x / w)         # Hann window
            a = env * (0.55 + 0.45 * abs(math.cos(x * 0.33))) * h / 2
            r = 3.2
            if a > r:
                d.rounded_rectangle([(cx + x - r) * k, (cy - a) * k, (cx + x + r) * k, (cy + a) * k], r * k,
                                    fill=c + (255,))
            x += 10
    img.resize((n, n), Image.LANCZOS).save(argv[0], optimize=True)
    print(f'wrote {argv[0]}')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
