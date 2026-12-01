#!/usr/bin/env python3
"""Tile images into one labelled contact sheet so an AI (or a human) can review many at once.

Usage:
    python tools/contact_sheet.py <out.jpg> <img> [<img> ...] [--cols N] [--cell PX]
"""
from __future__ import annotations

import argparse
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("out", type=Path, help="output image (.jpg)")
    ap.add_argument("images", type=Path, nargs="+", help="images to tile")
    ap.add_argument("--cols", type=int, default=4, help="tiles per row (default 4)")
    ap.add_argument("--cell", type=int, default=360, help="tile size in px (default 360)")
    args = ap.parse_args()

    cols, cell, label_h = args.cols, args.cell, 28
    rows = (len(args.images) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * cell, rows * (cell + label_h)), "white")
    draw = ImageDraw.Draw(sheet)
    try:
        font = ImageFont.truetype("DejaVuSans.ttf", 14)
    except OSError:
        font = ImageFont.load_default()
    for n, p in enumerate(args.images):
        im = ImageOps.contain(Image.open(p).convert("RGB"), (cell - 8, cell - 8))
        x, y = (n % cols) * cell, (n // cols) * (cell + label_h)
        sheet.paste(im, (x + (cell - im.width) // 2, y + (cell - im.height) // 2))
        draw.text((x + 6, y + cell + 4), f"{n + 1}. {p.parent.name}/{p.name}"[:48], fill="black", font=font)
    sheet.save(args.out, quality=88)
    print(args.out)


if __name__ == "__main__":
    main()
