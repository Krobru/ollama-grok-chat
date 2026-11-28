#!/usr/bin/env python3
"""Génère AppIcon.icns (bleu électrique sur noir), style macOS."""
from __future__ import annotations

import math
import struct
import zlib
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

# Types ICNS (PNG compressés, reconnus par macOS moderne)
ICNS_TYPES = [
    ("icp4", 16),
    ("icp5", 32),
    ("icp6", 64),
    ("ic07", 128),
    ("ic08", 256),
    ("ic09", 512),
    ("ic10", 1024),
    ("ic11", 32),   # 16@2x
    ("ic12", 64),   # 32@2x
    ("ic13", 256),  # 128@2x
    ("ic14", 512),  # 256@2x
]


def squircle_mask(size: int) -> Image.Image:
    """Masque « squircle » proche des icônes macOS."""
    # Superellipse |x|^n + |y|^n = r^n, n ≈ 5
    n = 5.0
    img = Image.new("L", (size, size), 0)
    px = img.load()
    r = (size / 2) - 0.5
    cx = cy = size / 2 - 0.5
    for y in range(size):
        for x in range(size):
            nx = (x - cx) / r
            ny = (y - cy) / r
            v = abs(nx) ** n + abs(ny) ** n
            if v <= 0.96:
                px[x, y] = 255
            elif v <= 1.04:
                t = (1.04 - v) / 0.08
                px[x, y] = int(255 * max(0.0, min(1.0, t)))
    # Léger flou anti-alias sur les petites tailles
    if size >= 64:
        img = img.filter(ImageFilter.GaussianBlur(radius=size / 512))
        # renormalize a bit
    return img


def draw_icon(size: int) -> Image.Image:
    # Dessiner en 1024 puis réduire pour un rendu net
    src = 1024
    im = Image.new("RGBA", (src, src), (0, 0, 0, 0))
    draw = ImageDraw.Draw(im)
    mask = squircle_mask(src)

    # Fond noir avec un très léger dégradé
    bg = Image.new("RGBA", (src, src), (5, 5, 6, 255))
    overlay = Image.new("RGBA", (src, src), (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)
    # lueur haute
    od.ellipse((80, -200, 944, 620), fill=(29, 155, 240, 28))
    overlay = overlay.filter(ImageFilter.GaussianBlur(radius=90))
    bg = Image.alpha_composite(bg, overlay)

    # Lueur derrière le symbole
    glow = Image.new("RGBA", (src, src), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.ellipse((300, 300, 724, 724), fill=(29, 155, 240, 90))
    glow = glow.filter(ImageFilter.GaussianBlur(radius=70))
    bg = Image.alpha_composite(bg, glow)

    # Symbole : anneau + cœur + 4 rayons
    cx, cy = 512, 512
    ring_w = 58
    r_out = 210
    # anneau
    ring = Image.new("RGBA", (src, src), (0, 0, 0, 0))
    rd = ImageDraw.Draw(ring)
    rd.ellipse((cx - r_out, cy - r_out, cx + r_out, cy + r_out), outline=(29, 155, 240, 255), width=ring_w)
    # légèrement plus clair à l'intérieur
    rd.ellipse(
        (cx - r_out + ring_w // 3, cy - r_out + ring_w // 3, cx + r_out - ring_w // 3, cy + r_out - ring_w // 3),
        outline=(90, 190, 250, 80),
        width=6,
    )
    bg = Image.alpha_composite(bg, ring)

    # point central
    core_r = 52
    cd = ImageDraw.Draw(bg)
    cd.ellipse((cx - core_r, cy - core_r, cx + core_r, cy + core_r), fill=(29, 155, 240, 255))
    # petit reflet
    cd.ellipse((cx - 18, cy - 26, cx + 6, cy - 2), fill=(180, 225, 255, 90))

    # 4 rayons cardinaux
    ray_len = 118
    ray_w = 28
    inset = r_out + 28
    for ang in (0, 90, 180, 270):
        rad = math.radians(ang)
        dx, dy = math.cos(rad), math.sin(rad)
        x0 = cx + dx * inset
        y0 = cy + dy * inset
        x1 = cx + dx * (inset + ray_len)
        y1 = cy + dy * (inset + ray_len)
        # capsules
        # draw thick line via ellipse ends + rectangle is hard; use line
        rd2 = ImageDraw.Draw(bg)
        rd2.line([(x0, y0), (x1, y1)], fill=(29, 155, 240, 255), width=ray_w)
        cap = ray_w / 2
        rd2.ellipse((x0 - cap, y0 - cap, x0 + cap, y0 + cap), fill=(29, 155, 240, 255))
        rd2.ellipse((x1 - cap, y1 - cap, x1 + cap, y1 + cap), fill=(29, 155, 240, 255))

    # appliquer le masque squircle
    bg.putalpha(mask)

    if size != src:
        bg = bg.resize((size, size), Image.Resampling.LANCZOS)
    return bg


def png_bytes(im: Image.Image) -> bytes:
    buf = BytesIO()
    im.save(buf, format="PNG", optimize=True)
    return buf.getvalue()


def write_icns(path: Path, images: dict[int, Image.Image]) -> None:
    entries = []
    for tag, size in ICNS_TYPES:
        im = images[size]
        data = png_bytes(im)
        entries.append((tag.encode("ascii"), data))
    # fichier : 'icns' + taille totale + entrées (type + len + data)
    payload = b""
    for tag, data in entries:
        # length includes the 8-byte header
        payload += tag + struct.pack(">I", 8 + len(data)) + data
    total = 8 + len(payload)
    path.write_bytes(b"icns" + struct.pack(">I", total) + payload)


def main():
    out_dir = Path(__file__).resolve().parent
    sizes = sorted({s for _, s in ICNS_TYPES} | {1024, 512, 256})
    images = {s: draw_icon(s) for s in sizes}
    # PNG de référence
    images[1024].save(out_dir / "AppIcon-1024.png", "PNG")
    images[256].save(out_dir / "AppIcon-256.png", "PNG")
    write_icns(out_dir / "AppIcon.icns", images)
    print("Wrote", out_dir / "AppIcon.icns", "and PNGs")


if __name__ == "__main__":
    main()
