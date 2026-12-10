"""Draws the AMP Heat Gauge icons.

Style follows PingDot: a vertical-gradient disc with a dark rim on a translucent
halo, rendered with 4x4 supersampling. The disc is split in two halves: left =
salvage state, right = dust state. Each half is green (the best chance there
is), yellow (50% or more) or red (below 50%). The seam between the halves is
softened by a smoothstep blend of width `blend` and an optional dark `seam` line.

Usage:
    python make_icons.py preview <out.png>            divider variants + all 9 icons
    python make_icons.py export <out dir> [variant]   9 PNGs at 144 and 380 px
"""
import sys

import numpy as np
from PIL import Image, ImageDraw

COLORS = {
    "G": (40, 190, 70),
    "Y": (235, 190, 40),
    "R": (225, 55, 50),
    # Neutral grey for "off" / AMP heat data not found.
    "N": (150, 150, 150),
}

# Divider variants: blend = smoothstep half-width and seam = dark line width,
# both as a fraction of the disc diameter; depth = how dark the seam gets.
VARIANTS = {
    "hard": dict(blend=0.0, seam=0.0, depth=0.0),
    "soft": dict(blend=0.06, seam=0.0, depth=0.0),
    "softer": dict(blend=0.14, seam=0.0, depth=0.0),
    "seam": dict(blend=0.03, seam=0.035, depth=0.45),
    "soft_seam": dict(blend=0.08, seam=0.05, depth=0.30),
}


def render(size, left, right, blend, seam, depth, ss=4):
    """Returns an RGBA uint8 array of one icon."""
    n = size * ss
    idx = (np.arange(n) + 0.5) / ss
    x, y = np.meshgrid(idx, idx)
    c = size / 2.0
    fx, fy = x - c, y - c
    d = np.hypot(fx, fy)
    halo_r = size / 2.0
    core_r = size * 0.38
    rim = max(size / 16.0, 1.0)

    a_col, b_col = np.array(COLORS[left], float), np.array(COLORS[right], float)
    # Horizontal mix between the halves.
    if blend > 0:
        t = np.clip((fx / (2 * core_r * blend) + 1) / 2, 0, 1)
        t = t * t * (3 - 2 * t)
    else:
        t = (fx >= 0).astype(float)
    base = a_col * (1 - t)[..., None] + b_col * t[..., None]

    white = np.array([255.0, 255.0, 255.0])
    top = base + (white - base) * 0.35
    bottom = base * 0.8
    g = np.clip((fy + core_r) / (2 * core_r), 0, 1)[..., None]
    body = top + (bottom - top) * g
    rim_col = base * 0.55

    rgb = np.where((d <= core_r - rim)[..., None], body,
                   np.where((d <= core_r)[..., None], rim_col, base))
    if seam > 0:
        k = 1 - depth * np.exp(-(fx / (2 * core_r * seam)) ** 2)
        inside = (d <= core_r)[..., None]
        rgb = np.where(inside, rgb * k[..., None], rgb)
    alpha = np.where(d <= core_r, 1.0, np.where(d <= halo_r, 0.3, 0.0))

    # Box-filter the supersamples with alpha weighting, like PingDot.
    a4 = alpha.reshape(size, ss, size, ss).sum(axis=(1, 3))
    prem = (rgb * alpha[..., None]).reshape(size, ss, size, ss, 3).sum(axis=(1, 3))
    out = np.zeros((size, size, 4), np.uint8)
    nz = a4 > 0
    out[..., :3][nz] = np.clip(prem[nz] / a4[nz][..., None] + 0.5, 0, 255).astype(np.uint8)
    out[..., 3] = np.clip(a4 / (ss * ss) * 255 + 0.5, 0, 255).astype(np.uint8)
    return out


def icon(size, left, right, variant):
    return Image.fromarray(render(size, left, right, **VARIANTS[variant]), "RGBA")


def preview(path):
    bg = (26, 23, 20, 255)
    cell, small, pad = 144, 40, 16
    names = list(VARIANTS)
    combos = [(l, r) for l in "GYR" for r in "GYR"]
    w = pad + len(names) * (cell + pad)
    h = 40 + cell + pad + small + 40 + 3 * (cell + pad) + small + 3 * pad
    sheet = Image.new("RGBA", (max(w, pad + 9 * (small + pad)), h), bg)
    dr = ImageDraw.Draw(sheet)
    y = 12
    dr.text((pad, y), "Divider variants (red | green), 144 px and game size ~40 px", fill=(220, 210, 190, 255))
    y = 40
    for i, nm in enumerate(names):
        x = pad + i * (cell + pad)
        sheet.alpha_composite(icon(cell, "R", "G", nm), (x, y))
        sheet.alpha_composite(icon(cell, "R", "G", nm).resize((small, small), Image.LANCZOS),
                              (x + (cell - small) // 2, y + cell + 8))
        dr.text((x, y + cell + small + 14), nm, fill=(220, 210, 190, 255))
    y += cell + small + 40
    dr.text((pad, y), "All 9 states (left = salvage, right = dust), variant 'soft_seam'", fill=(220, 210, 190, 255))
    y += 24
    for k, (l, r) in enumerate(combos):
        x = pad + (k % 3) * (cell + pad)
        yy = y + (k // 3) * (cell + pad)
        sheet.alpha_composite(icon(cell, l, r, "soft_seam"), (x, yy))
    xs = pad + 3 * (cell + pad) + pad
    for k, (l, r) in enumerate(combos):
        sheet.alpha_composite(icon(small, l, r, "soft_seam"), (xs + (k % 3) * (small + 8), y + (k // 3) * (small + 8)))
    sheet.convert("RGB").save(path)


def export(out_dir, variant="soft_seam"):
    import os
    os.makedirs(out_dir, exist_ok=True)
    for l in "GYR":
        for r in "GYR":
            for size in (144, 380):
                icon(size, l, r, variant).save(os.path.join(out_dir, f"heat_{l}{r}_{size}.png"))


if __name__ == "__main__":
    if sys.argv[1] == "preview":
        preview(sys.argv[2])
    else:
        export(sys.argv[2], *(sys.argv[3:4]))
