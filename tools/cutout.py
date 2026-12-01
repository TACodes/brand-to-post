#!/usr/bin/env python3
"""Cut official packshots out of their background with an AI segmentation model (rembg / IS-Net).

The product pixels are NOT regenerated - only an alpha mask is added - so logo, label
and packaging stay 100 % identical to the shop image.

Usage:
    python tools/cutout.py <brand_dir>/products/<slug>/img_N.jpg [...]
Writes <same dir>/cutout_N.png for img_N.* (cutout_<name>.png for any other file name),
trimmed to the product's bounding box.
"""
from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image
from rembg import new_session, remove

MODEL = "isnet-general-use"  # ~180 MB, downloaded once to ~/.rembg on first run


def main() -> None:
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    session = new_session(MODEL)
    for p in map(Path, sys.argv[1:]):
        stem = p.stem
        out = p.with_name(("cutout_" + stem[4:] if stem.startswith("img_") else f"cutout_{stem}") + ".png")
        if out.exists():
            print(f"[skip] {out} exists")
            continue
        im = Image.open(p).convert("RGB")
        cut = remove(im, session=session)
        # trim to the visible product, ignoring faint mask noise
        bbox = cut.getchannel("A").point(lambda v: 255 if v > 20 else 0).getbbox()
        if bbox is None:
            print(f"[warn] {p}: the model found no foreground; check this packshot (kept uncropped)")
        else:
            cut = cut.crop(bbox)
        cut.thumbnail((1200, 1200), Image.LANCZOS)  # slides show products at <= ~912 px
        cut.save(out, optimize=True)
        print(f"[ok] {out} {cut.size}")


if __name__ == "__main__":
    main()
