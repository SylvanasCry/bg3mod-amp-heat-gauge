"""Dims everything outside the regions of interest on the raw game screenshots.

Usage: python -I art/highlight_screenshots.py <raw dir> <out dir>

The raw files are 2560x1600 Steam (F12) screenshots. Each output keeps the full frame;
everything outside the listed rectangles gets a black overlay with soft edges.
"""
import os
import sys

from PIL import Image, ImageDraw, ImageFilter

# Output name -> (raw file, [(left, top, right, bottom), ...]) in raw pixel coordinates.
SHOTS = {
    '01-shout-tooltip.jpg': ('20261121121832_1.jpg', [(1716, 1068, 2416, 1524)]),
    '02-pick-rarity.jpg': ('20261121121845_1.jpg', [(1060, 1104, 1896, 1476)]),
    # Portrait with its status row, then the tooltip: one box would light up the next portrait.
    '03-cold-gauge.jpg': ('20261121121903_1.jpg', [(12, 532, 306, 702), (306, 556, 962, 834)]),
    '04-heated-gauge.jpg': ('20261121122004_1.jpg', [(12, 532, 306, 702), (306, 556, 962, 834)]),
}

# Overlay opacity outside the regions, corner radius and edge softness, in pixels.
DIM = 0.6
RADIUS = 24
FEATHER = 18


def highlight(src, rects):
    im = Image.open(src).convert('RGB')
    mask = Image.new('L', im.size, int(255 * DIM))
    draw = ImageDraw.Draw(mask)
    for r in rects:
        draw.rounded_rectangle(r, radius=RADIUS, fill=0)
    mask = mask.filter(ImageFilter.GaussianBlur(FEATHER))
    black = Image.new('RGB', im.size, (0, 0, 0))
    return Image.composite(black, im, mask)


def main(raw_dir, out_dir):
    os.makedirs(out_dir, exist_ok=True)
    for name, (raw, rects) in SHOTS.items():
        highlight(os.path.join(raw_dir, raw), rects).save(
            os.path.join(out_dir, name), quality=90, subsampling=0, optimize=True)
        print(name)


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
