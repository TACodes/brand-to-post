#!/usr/bin/env python3
"""Render Instagram slides from a JSON post spec + the brand kit.

Usage:
    python tools/render.py <brand_dir> <post_dir>          # reads <post_dir>/spec.json
    python tools/render.py <brand_dir> runs/<brand>/04_posts/*   # several posts

The AI writes spec.json (layout + copy + which official packshot to use); this script only
does deterministic typesetting, so product images and logo are never redrawn by a model.

Layouts: cover, info, stat, checklist, grid24, tree8, hero, cta  (see LAYOUTS at the bottom)
Brand-kit options (all optional; the defaults give a bold sans, upper-case, pill-label look):
  style.big_numeral "grey" (default) | "tint";  slide option "logo_big" (info) shows the logo large
  style.title_case "upper" (default) | "as_written";  style.kicker "pill" (default) | "spaced";
  dark_backgrounds [colour names that get white text]
Colour roles (keys of brand_kit "colors"): accent, accent_dark, ink, muted, light, line, white,
  festive, festive_gold, festive_pink (the last three are used by the grid24/tree8 layouts)
Output: <post_dir>/slide_01.png ... (1080x1350, 4:5 feed format)
"""
from __future__ import annotations

import json
import re
import sys
import unicodedata
from functools import cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H = 1080, 1350
M = 84  # outer margin
TOP, BOT = 0, 0  # extra top/bottom safe-zone margins (used for 9:16 reels)

BRAND: dict = {}
BRAND_DIR = Path(".")


# ---------------------------------------------------------------- helpers
def C(name: str) -> str:
    return BRAND["colors"].get(name, name)


@cache
def font(role: str, size: int) -> ImageFont.FreeTypeFont:
    if role not in BRAND.get("fonts", {}):
        raise ValueError(f"brand_kit.json has no font for role {role!r} (needed: display, display_medium, "
                         "body, body_bold)")
    spec = BRAND["fonts"][role]
    f = ImageFont.truetype(str(BRAND_DIR / spec["file"]), size)
    axes = spec.get("axes")
    if axes:
        names = [a["name"].decode() if isinstance(a["name"], bytes) else a["name"] for a in f.get_variation_axes()]
        vals = []
        for n in names:
            key = {"Weight": "wght", "Optical size": "opsz"}.get(n, n)
            vals.append(axes.get(key, size if key == "opsz" else 400))
        f.set_variation_by_axes(vals)
    return f


# ---------------------------------------------------------------- missing glyphs
MISSING: dict[str, set[str]] = {}  # font name -> characters it can't draw (filled while a slide renders)
_SKIP_CATEGORIES = {"Zs", "Cc", "Cf", "Mn"}  # spaces, controls, format chars, combining marks


@cache
def _glyph_bitmap(f: ImageFont.FreeTypeFont, ch: str) -> bytes:
    im = Image.new("L", (f.size * 2, f.size * 2))
    ImageDraw.Draw(im).text((f.size // 2, f.size // 2), ch, font=f, fill=255)
    return im.tobytes()


def note_missing_glyphs(text: str, f: ImageFont.FreeTypeFont) -> None:
    """Record characters the font has no glyph for (they would render as an empty box or nothing)."""
    notdef = _glyph_bitmap(f, "\U0010fffd")  # a private-use code point no brand font defines
    for ch in set(text):
        if unicodedata.category(ch) not in _SKIP_CATEGORIES and _glyph_bitmap(f, ch) == notdef:
            MISSING.setdefault(" ".join(f.getname()), set()).add(ch)


def checked_draw(canvas: Image.Image) -> ImageDraw.ImageDraw:
    """An ImageDraw whose text() also records missing glyphs."""
    draw = ImageDraw.Draw(canvas)
    plain_text = draw.text

    def text(xy, txt, *args, **kwargs):
        if kwargs.get("font") is not None and isinstance(txt, str):
            note_missing_glyphs(txt, kwargs["font"])
        return plain_text(xy, txt, *args, **kwargs)

    draw.text = text
    return draw


NBSP = "\u00a0"  # non-breaking space
# units kept on the same line as their number (English + Croatian abbreviations; extend per language)
UNITS = r"(kg|g|mg|mcg|µg|ml|l|kcal|min|%|IU|€|\$|£|s|caps\.|pcs\.|tj\.|kaps\.|kapsula)"


UNIT_AFTER_NUMBER = re.compile(rf"(\d[\d.,]*[\s{NBSP}]?){UNITS}(?=\W|$)")


def upper_keep_units(text: str) -> str:
    """Upper-case a headline but keep units after numbers as written (100 g, not 100 G; 5 ml, not 5 ML)."""
    out, last = [], 0
    for m in UNIT_AFTER_NUMBER.finditer(text):
        out += [text[last:m.start(2)].upper(), m.group(2)]
        last = m.end(2)
    return "".join(out) + text[last:].upper()


def protect(text: str) -> str:
    """Keep number ranges and number+unit pairs on one line (Croatian typographic convention)."""
    text = re.sub(r"(\d)\s([–-])\s(\d)", rf"\1{NBSP}\2{NBSP}\3", text)
    text = re.sub(rf"(\d)\s{UNITS}(?=\W|$)", rf"\1{NBSP}\2", text)
    text = re.sub(r"(\d\.)\s([–-])\s", rf"\1{NBSP}\2{NBSP}", text)
    return text


def wrap(draw: ImageDraw.ImageDraw, text: str, f: ImageFont.FreeTypeFont, max_w: int) -> list[str]:
    lines: list[str] = []
    for para in protect(text).split("\n"):
        words, cur = [w for w in para.split(" ") if w], ""
        for w in words:
            trial = f"{cur} {w}".strip()
            if draw.textlength(trial, font=f) <= max_w or not cur:
                cur = trial
            else:
                lines.append(cur)
                cur = w
        lines.append(cur)
    return lines


def text_block(draw, xy, text, role, size, fill, max_w, max_h=None, min_size=None,
               leading=1.18, upper=False, align="left") -> int:
    """Draw wrapped text, shrinking the font until it fits max_h. Returns the bottom y."""
    if not text:
        return xy[1]
    if upper and BRAND.get("style", {}).get("title_case", "upper") == "upper":
        text = upper_keep_units(text)
    min_size = min_size or int(size * 0.6)
    while True:
        f = font(role, size)
        lines = wrap(draw, text, f, max_w)
        lh = int(size * leading)
        total = lh * len(lines)
        too_wide = any(draw.textlength(ln, font=f) > max_w for ln in lines)
        if ((max_h is None or total <= max_h) and not too_wide) or size <= min_size:
            break
        size -= 2
    # Position by baseline so fonts with tall ascenders sit exactly at y.
    cap = f.getbbox("HÁ", anchor="ls")
    cap_h = -cap[1]  # height above baseline of accented capitals
    x, y = xy
    base = y + cap_h
    for ln in lines:
        lx = x
        if align == "center":
            lx = x + (max_w - draw.textlength(ln, font=f)) / 2
        draw.text((lx, base), ln, font=f, fill=fill, anchor="ls")
        base += lh
    return int(base - lh + size * 0.28)


def pill(draw, xy, text, role, size, fg, bg, pad=(22, 10)) -> tuple[int, int]:
    f = font(role, size)
    tw = draw.textlength(text, font=f)
    x, y = xy
    asc, desc = f.getmetrics()
    h = asc + desc + pad[1] * 2
    draw.rounded_rectangle((x, y, x + tw + pad[0] * 2, y + h), radius=h // 2, fill=bg)
    draw.text((x + pad[0], y + pad[1]), text, font=f, fill=fg)
    return int(x + tw + pad[0] * 2), int(y + h)


def kicker(draw, xy, text, role, size, fg, bg, pad=(22, 10), dark=True) -> tuple[int, int]:
    """Small label above a title: a pill (default) or letter-spaced caps (style.kicker = "spaced")."""
    if BRAND.get("style", {}).get("kicker", "pill") != "spaced":
        return pill(draw, xy, text, role, size, fg, bg, pad)
    f = font("body_bold", 27)
    x, y = xy
    col = C("white") if dark else C("ink")
    for ch in text.upper():
        draw.text((x, y), ch, font=f, fill=col)
        x += draw.textlength(ch, font=f) + 27 * 0.22
    asc, desc = f.getmetrics()
    return int(x), int(y + asc + desc)


def product(ref: str) -> Image.Image:
    """ref = '<slug>/cutout_3' -> RGBA image from the brand's products folder."""
    return Image.open(BRAND_DIR / "products" / f"{ref}.png").convert("RGBA")


def paste_product(canvas: Image.Image, ref: str, box: tuple[int, int, int, int], shadow=True, anchor="bottom",
                  halo=False):
    im = product(ref)
    # drop faint mask noise from the segmentation model (otherwise it shows as a grey box/shadow)
    im.putalpha(im.getchannel("A").point(lambda v: 0 if v < 24 else v))
    bw, bh = box[2] - box[0], box[3] - box[1]
    scale = min(bw / im.width, bh / im.height)
    im = im.resize((int(im.width * scale), int(im.height * scale)), Image.LANCZOS)
    x = box[0] + (bw - im.width) // 2
    y = box[3] - im.height if anchor == "bottom" else box[1] + (bh - im.height) // 2
    if halo:  # soft light disc behind the pack (brand graphics do this so dark packs stand out)
        r = int(max(im.width, im.height) * 0.62)
        cx, cy = x + im.width // 2, y + im.height // 2
        disc = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
        ImageDraw.Draw(disc).ellipse((cx - r, cy - r, cx + r, cy + r), fill=(255, 255, 255, 34))
        canvas.alpha_composite(disc)
    if shadow:
        pad = 70  # room for the blur, otherwise the shadow is clipped into a hard-edged box
        a = Image.new("L", (im.width + 2 * pad, im.height + 2 * pad), 0)
        a.paste(im.getchannel("A").point(lambda v: int(v * 0.30)), (pad, pad))
        sh = Image.new("RGBA", a.size, (0, 0, 0, 0))
        sh.putalpha(a.filter(ImageFilter.GaussianBlur(24)))
        sx, sy = x + 16 - pad, y + 24 - pad
        cx, cy = max(0, -sx), max(0, -sy)  # alpha_composite needs non-negative offsets
        canvas.alpha_composite(sh.crop((cx, cy, sh.width, sh.height)), (sx + cx, sy + cy))
    canvas.alpha_composite(im, (x, y))


def logo_path(dark_bg: bool) -> Path:
    key = "on_dark" if dark_bg else "on_light"
    if key not in BRAND.get("logo", {}):
        raise ValueError(f"brand_kit.json has no logo.{key}")
    return BRAND_DIR / BRAND["logo"][key]


def logo(canvas: Image.Image, dark_bg: bool, xy=None, width=230):
    xy = xy or (M, TOP + M - 10)
    lg = Image.open(logo_path(dark_bg)).convert("RGBA")
    lg = lg.resize((width, int(lg.height * width / lg.width)), Image.LANCZOS)
    canvas.alpha_composite(lg, xy)


def chrome(canvas, draw, s, idx, total, dark_bg):
    """Logo, page counter and optional source footnote shared by all layouts."""
    logo(canvas, dark_bg)
    fg = C("white") if dark_bg else C("ink")
    if total > 1:
        t = f"{idx}/{total}"
        f = font("body_bold", 26)
        draw.text((W - M - draw.textlength(t, font=f), TOP + M - 4), t, font=f, fill=fg)
    if s.get("source"):
        text_block(draw, (M, H - BOT - 62), s["source"], "body", 21,
                   C("white") if dark_bg else "#6b6b6b", W - 2 * M)  # >= 4.5:1 on light backgrounds


def bg_fill(canvas, draw, name):
    draw.rectangle((0, 0, W, H), fill=C(name))
    if name == "accent":  # subtle diagonal light band for depth
        band = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        bd = ImageDraw.Draw(band)
        bd.polygon([(0, H * 0.78), (W, H * 0.55), (W, H * 0.66), (0, H * 0.89)], fill=(255, 255, 255, 22))
        canvas.alpha_composite(band)


DARK = {"accent", "ink", "accent_dark", "festive"}


def big_colour(bg: str, dark: bool):
    """Colour of the oversized background numeral: fixed greys (default) or a tint of the slide colour."""
    if BRAND.get("style", {}).get("big_numeral") != "tint":
        return "#e6e6e6" if not dark else "#2a2a2a"
    from PIL import ImageColor
    base = ImageColor.getrgb(C(bg))
    mix, a = ((255, 255, 255), 0.13) if dark else (ImageColor.getrgb(C("ink")), 0.07)
    return tuple(int(b * (1 - a) + m * a) for b, m in zip(base, mix, strict=False))


# ---------------------------------------------------------------- layouts
def l_cover(canvas, draw, s):
    bg = s.get("bg", "accent")
    dark = bg in DARK
    fg = C("white") if dark else C("ink")
    y = TOP + 200
    if s.get("kicker"):
        _, y = kicker(draw, (M, y), s["kicker"].upper(), "body_bold", 26,
                      C("accent") if dark else C("white"), C("white") if dark else C("accent"), dark=dark)
        y += 30
    y = text_block(draw, (M, y), s["title"], "display", 128, fg, W - 2 * M, max_h=480, upper=True, leading=1.02)
    y += 18
    if s.get("subtitle"):
        y = text_block(draw, (M, y), s["subtitle"], "body", 38, fg, W - 2 * M, max_h=260)
    if s.get("product"):
        paste_product(canvas, s["product"], (int(W * 0.34), max(y + 10, int(H * 0.45)), W - 30, H - BOT - 90),
                      halo=s.get("halo", False))
    if s.get("swipe"):
        pill(draw, (M, H - BOT - 170), s["swipe"], "body_bold", 28, C("accent") if dark else C("white"),
             C("white") if dark else C("ink"), pad=(26, 14))


def l_info(canvas, draw, s):
    bg = s.get("bg", "light")
    dark = bg in DARK
    fg = C("white") if dark else C("ink")
    text_w = W - 2 * M  # width available to body text and note
    if s.get("big"):  # oversized background numeral, echoing the brand's big-number graphics
        size = 560  # shrink wide strings ("1–2", "4+") so the numeral stays in the right half
        while size > 200 and draw.textlength(s["big"], font=font("display", size)) > W * 0.42:
            size -= 20
        f = font("display", size)
        draw.text((W - 50, H - BOT - 360), s["big"], font=f, fill=big_colour(bg, dark), anchor="rs")
        text_w = int(W - 50 - draw.textlength(s["big"], font=f) - 40 - M)  # keep text clear of the numeral
    y = TOP + 210
    if s.get("label"):
        _, y = kicker(draw, (M, y), s["label"].upper(), "display_medium", 34, C("white"), C("accent"), pad=(24, 8),
                      dark=dark)
        y += 36
    y = text_block(draw, (M, y), s["title"], "display", 92, fg, W - 2 * M, max_h=320, upper=True, leading=1.05)
    y += 28
    body_w = min(int(W * 0.58), text_w) if s.get("product") else text_w
    bottom_reserved = 360 if s.get("timeline") else 200
    y = text_block(draw, (M, y), s.get("body", ""), "body", 44, fg, body_w, max_h=H - y - bottom_reserved,
                   leading=1.38)
    if s.get("note"):
        y += 30
        draw.rectangle((M, y, M + 8, y + 10), fill=C("accent"))
        ny = text_block(draw, (M + 30, y), s["note"], "body_bold", 32, fg, body_w - 30, leading=1.32)
        draw.rectangle((M, y - 4, M + 8, ny), fill=C("accent"))
    if s.get("product"):  # with a timeline, the product sits higher and ends above it
        top, bottom = (int(H * 0.42), H - BOT - 340) if s.get("timeline") else (int(H * 0.50), H - BOT - 110)
        paste_product(canvas, s["product"], (int(W * 0.62), top, W - 50, bottom), halo=s.get("halo", False))
    if s.get("logo_big"):  # the brand's own logo, unchanged, as the slide's image (e.g. a founder portrait)
        lw = W - 2 * M - 80
        lg = Image.open(logo_path(dark))
        logo(canvas, dark, xy=((W - lw) // 2, H - BOT - 150 - int(lg.height * lw / lg.width)), width=lw)
    if s.get("timeline"):
        timeline(draw, s["timeline"], H - BOT - 300, dark)


def timeline(draw, tl, y, dark):
    """Horizontal progress bar with labelled steps; tl = {"steps": [...], "active": i}."""
    steps, active = tl["steps"], tl.get("active", 0)
    x0, x1 = M, W - M
    n = len(steps)
    draw.rounded_rectangle((x0, y, x1, y + 14), radius=7, fill=C("line") if not dark else "#3a3a3a")
    seg = (x1 - x0) / n
    draw.rounded_rectangle((x0, y, x0 + seg * (active + 1), y + 14), radius=7, fill=C("accent"))
    f = font("body_bold", 28)
    for i, st in enumerate(steps):
        cx = x0 + seg * i + seg / 2
        r = 22 if i == active else 14
        col = C("accent") if i <= active else (C("line") if not dark else "#3a3a3a")
        draw.ellipse((cx - r, y + 7 - r, cx + r, y + 7 + r), fill=col,
                     outline=C("white") if i == active else None, width=5)
        tc = (C("ink") if not dark else C("white")) if i == active else C("muted")
        draw.text((cx, y + 50), st, font=f, fill=tc, anchor="ma")


def l_stat(canvas, draw, s):
    bg = s.get("bg", "ink")
    dark = bg in DARK
    fg = C("white") if dark else C("ink")
    acc = C("accent") if bg != "accent" else C("white")
    y = TOP + 210
    if s.get("label"):
        _, y = kicker(draw, (M, y), s["label"].upper(), "display_medium", 34, C("white"),
                      C("accent") if bg != "accent" else C("ink"), pad=(24, 8), dark=dark)
        y += 40
    y = text_block(draw, (M, y), s["stat"], "display", s.get("stat_size", 250), acc, W - 2 * M, max_h=360, leading=1.0)
    y += 10
    y = text_block(draw, (M, y), s["title"], "display", 72, fg, W - 2 * M, max_h=260, upper=True, leading=1.08)
    y += 26
    col_w = int(W * 0.5) if s.get("product") else W - 2 * M
    y = text_block(draw, (M, y), s.get("body", ""), "body", 38, fg, col_w, max_h=H - y - 160, leading=1.35)
    if s.get("product"):
        paste_product(canvas, s["product"], (int(W * 0.56), max(y - 40, int(H * 0.55)), W - 50, H - BOT - 110),
                      halo=s.get("halo", False))


def l_checklist(canvas, draw, s):
    bg = s.get("bg", "white")
    dark = bg in DARK
    fg = C("white") if dark else C("ink")
    y = TOP + 200
    y = text_block(draw, (M, y), s["title"], "display", 90, fg, W - 2 * M, max_h=300, upper=True, leading=1.05)
    y += 50
    text_w = int(W * 0.56) if s.get("product") else W - 2 * M - 80
    for item in s["items"]:
        draw.ellipse((M, y + 2, M + 56, y + 58), fill=C("accent"))
        # check mark
        draw.line([(M + 15, y + 31), (M + 25, y + 42), (M + 42, y + 18)], fill=C("white"), width=7, joint="curve")
        head, _, rest = item.partition("|")
        ny = text_block(draw, (M + 84, y + 4), head.strip(), "body_bold", 42, fg, text_w, leading=1.25)
        if rest:
            ny = text_block(draw, (M + 84, ny + 6), rest.strip(), "body", 34, "#5f5f5f" if not dark else C("white"),
                            text_w, leading=1.3)
        y = ny + 52
    if s.get("product"):
        paste_product(canvas, s["product"], (int(W * 0.66), int(H * 0.52), W - 40, H - BOT - 110),
                      halo=s.get("halo", False))


def l_grid24(canvas, draw, s):
    """Advent-door grid: 24 numbered tiles; 'highlight' numbers get the accent colour."""
    bg = s.get("bg", "festive")
    dark = bg in DARK
    fg = C("white") if dark else C("ink")
    y = TOP + 190
    if s.get("kicker"):
        _, y = kicker(draw, (M, y), s["kicker"].upper(), "body_bold", 26, C("festive"), C("festive_gold"), dark=dark)
        y += 26
    y = text_block(draw, (M, y), s["title"], "display", 104, fg, W - 2 * M, max_h=250, upper=True, leading=1.02)
    y += 12
    if s.get("subtitle"):
        y = text_block(draw, (M, y), s["subtitle"], "body", 34, fg, W - 2 * M, max_h=140, leading=1.3)
    y += 30
    cols, rows, gap = 6, 4, 14
    grid_w = W - 2 * M
    tile = (grid_w - gap * (cols - 1)) // cols
    palette = [C("accent"), C("festive_pink"), C("white"), C("festive_gold")]
    hi = set(s.get("highlight", []))
    f = font("display", 56)
    for n in range(24):
        r, c = divmod(n, cols)
        x0, y0 = M + c * (tile + gap), y + r * (tile + gap)
        col = palette[(r * 3 + c * 2 + n) % len(palette)]
        if hi and (n + 1) not in hi:
            col = "#2c6a42"
        draw.rounded_rectangle((x0, y0, x0 + tile, y0 + tile), radius=18, fill=col)
        num = str(n + 1)
        tc = C("festive") if col in (C("white"), C("festive_pink"), C("festive_gold")) else C("white")
        draw.text((x0 + tile / 2, y0 + tile / 2 + 4), num, font=f, fill=tc, anchor="mm")
    gy = y + rows * (tile + gap)
    if s.get("product"):
        paste_product(canvas, s["product"], (W - M - 300, gy - 40, W - M + 20, H - BOT - 70), halo=s.get("halo", False))
    if s.get("footer"):
        pill(draw, (M, gy + 26), s["footer"], "body_bold", 40, C("festive"), C("festive_gold"), pad=(34, 18))


def l_tree8(canvas, draw, s):
    """8 tiles stacked 1-2-2-3 into a Christmas-tree shape (e.g. 8 flavours); s["items"] = 8 short names."""
    bg = s.get("bg", "festive")
    dark = bg in DARK
    fg = C("white") if dark else C("ink")
    y = TOP + 190
    if s.get("kicker"):
        _, y = kicker(draw, (M, y), s["kicker"].upper(), "body_bold", 26, C("festive"), C("festive_gold"), dark=dark)
        y += 26
    y = text_block(draw, (M, y), s["title"], "display", 92, fg, W - 2 * M, max_h=230, upper=True, leading=1.04)
    y += 8
    if s.get("subtitle"):
        y = text_block(draw, (M, y), s["subtitle"], "body", 32, fg, W - 2 * M, max_h=120, leading=1.3)
    rows, gap, th = [1, 2, 2, 3], 16, 104
    tw = (W - 2 * M - 2 * gap) // 3
    palette = [C(c) for c in s.get("palette", [])] or [C("accent"), C("festive_pink"), C("white"), C("festive_gold")]
    star_y = y + 34
    sx, r1, r2 = W // 2, 30, 12  # five-pointed star on top
    import math
    pts = [(sx + (r1 if k % 2 == 0 else r2) * math.sin(k * math.pi / 5),
            star_y - (r1 if k % 2 == 0 else r2) * math.cos(k * math.pi / 5)) for k in range(10)]
    draw.polygon(pts, fill=C("festive_gold"))
    ty = star_y + 44
    items, n = s["items"], 0
    if len(items) != 8:
        raise SpecError(f"tree8 needs exactly 8 items, got {len(items)}")
    for ri, cnt in enumerate(rows):
        row_w = cnt * tw + (cnt - 1) * gap
        x = (W - row_w) // 2
        for _ in range(cnt):
            col = palette[(n + ri) % len(palette)]
            draw.rounded_rectangle((x, ty, x + tw, ty + th), radius=20, fill=col)
            light_tile = col in (C("white"), C("festive_pink"), C("festive_gold"), C("light"))
            tc = C(bg) if light_tile else C("white")
            size = 34
            tile_words = items[n].split()
            while size > 22 and max(draw.textlength(w, font=font("body_bold", size)) for w in tile_words) > tw - 30:
                size -= 2
            f = font("body_bold", size)
            lines = wrap(draw, items[n], f, tw - 30)
            lh = int(size * 1.15)
            by = ty + th / 2 - lh * len(lines) / 2 + lh * 0.78
            for ln in lines:
                draw.text((x + tw / 2, by), ln, font=f, fill=tc, anchor="ms")
                by += lh
            x += tw + gap
            n += 1
        ty += th + gap
    draw.rounded_rectangle((W // 2 - 34, ty, W // 2 + 34, ty + 46), radius=8, fill=C("festive_gold"))  # trunk
    if s.get("footer"):
        f = font("body_bold", 38)
        fw = draw.textlength(s["footer"], font=f) + 68
        pill(draw, (int((W - fw) / 2), ty + 74), s["footer"], "body_bold", 38, C(bg), C("festive_pink"), pad=(34, 16))


def l_hero(canvas, draw, s):
    bg = s.get("bg", "light")
    dark = bg in DARK
    fg = C("white") if dark else C("ink")
    y = TOP + 190
    if s.get("kicker"):
        _, y = kicker(draw, (M, y), s["kicker"].upper(), "body_bold", 26, C("white"), C("accent"), dark=dark)
        y += 26
    y = text_block(draw, (M, y), s["title"], "display", 112, fg, W - 2 * M, max_h=270, upper=True, leading=1.02)
    if s.get("subtitle"):
        y = text_block(draw, (M, y + 10), s["subtitle"], "body", 34, fg, W - 2 * M, max_h=130, leading=1.3)
    chips = s.get("chips", [])
    chip_y = H - BOT - 140 - 74 * ((len(chips) + 1) // 2)
    # product sits between title and chips
    if s.get("product"):
        paste_product(canvas, s["product"], (M, y + 30, W - M, chip_y - 30), anchor="center", halo=s.get("halo", False))
    cx, cy = M, chip_y
    for i, ch in enumerate(chips):
        if i and i % 2 == 0:
            cx, cy = M, cy + 74
        ex, _ = pill(draw, (cx, cy), ch, "body_bold", 28, C("white") if not dark else C("ink"),
                     C("ink") if not dark else C("white"), pad=(24, 12))
        cx = ex + 14


def l_cta(canvas, draw, s):
    bg = s.get("bg", "accent")
    dark = bg in DARK
    fg = C("white") if dark else C("ink")
    y = TOP + 210
    y = text_block(draw, (M, y), s["title"], "display", 112, fg, W - 2 * M, max_h=380, upper=True, leading=1.02)
    title_bottom = y
    y += 30
    col_w = int(W * 0.48)
    if s.get("body"):
        y = text_block(draw, (M, y), s["body"], "body", 38, fg, col_w, max_h=380, leading=1.35)
    if s.get("price"):
        y += 26
        text_block(draw, (M, y), s["price"], "body_bold", 36, fg, col_w, leading=1.3)
    if s.get("product"):
        top = max(title_bottom + 30, int(H * 0.40))
        paste_product(canvas, s["product"], (M + col_w + 30, top, W - 40, H - BOT - 110), halo=s.get("halo", False))
    if s.get("button"):
        pill(draw, (M, H - BOT - 230), s["button"], "body_bold", 34, C("accent") if dark else C("white"),
             C("white") if dark else C("accent"), pad=(34, 18))


LAYOUTS = {"cover": l_cover, "info": l_info, "stat": l_stat, "checklist": l_checklist,
           "grid24": l_grid24, "tree8": l_tree8, "hero": l_hero, "cta": l_cta}
DEFAULT_BG = {"cover": "accent", "info": "light", "stat": "ink", "checklist": "white",
              "grid24": "festive", "tree8": "festive", "hero": "light", "cta": "accent"}


class SpecError(ValueError):
    """A slide in spec.json can't be rendered (unknown layout or missing field)."""


def render_slide(s: dict, i: int, total: int, size: tuple[int, int], margins: tuple[int, int]) -> Image.Image:
    global W, H, TOP, BOT
    (W, H), (TOP, BOT) = size, margins
    layout = s.get("layout")
    if layout not in LAYOUTS:
        raise SpecError(f"slide {i}: unknown layout {layout!r}; use one of {', '.join(LAYOUTS)}")
    canvas = Image.new("RGBA", (W, H))
    draw = checked_draw(canvas)
    MISSING.clear()
    bg = s.setdefault("bg", DEFAULT_BG[layout])
    bg_fill(canvas, draw, bg)
    try:
        LAYOUTS[layout](canvas, draw, s)
    except KeyError as e:
        raise SpecError(f"slide {i} ({layout}): missing field {e}") from None
    except SpecError as e:
        raise SpecError(f"slide {i} ({layout}): {e}") from None
    chrome(canvas, draw, s, i, total, bg in DARK)
    if MISSING:
        found = "; ".join(f"{name}: " + " ".join(f"'{c}' (U+{ord(c):04X})" for c in sorted(chars))
                          for name, chars in sorted(MISSING.items()))
        raise SpecError(f"slide {i} ({layout}): the brand font can't draw {found}. Rewrite the text without "
                        "these characters (they would render as empty boxes).")
    return canvas.convert("RGB")


FEED = ((1080, 1350), (0, 0))
# Reels: 1080x1920; keep text out of Instagram's header (top) and caption/buttons zone (bottom).
REEL = ((1080, 1920), (150, 330))


def render_post(post_dir: Path) -> list[Path]:
    spec = json.loads((post_dir / "spec.json").read_text())
    slides = spec["slides"]
    reel = spec.get("size") == "9:16"
    out = []
    for old in list(post_dir.glob("slide_*.png")) + list(post_dir.glob("cover_*.png")):
        old.unlink()
    for i, s in enumerate(slides, 1):
        total = 1 if reel else len(slides)  # no page counter on reels
        img = render_slide(dict(s), i, total, *(REEL if reel else FEED))
        p = post_dir / f"slide_{i:02d}.png"
        img.save(p, optimize=True)
        out.append(p)
    if reel:  # 4:5 cover shown in the profile grid
        cover = dict(slides[0])
        render_slide(cover, 1, 1, *FEED).save(post_dir / "cover_4x5.png", optimize=True)
    print(f"[ok] {post_dir}: {len(out)} slide(s)")
    return out


DEFAULT_DARK = frozenset(DARK)


def load_brand(brand_dir: Path) -> None:
    """Select the brand kit used by all following render calls."""
    global BRAND, BRAND_DIR, DARK
    BRAND_DIR = Path(brand_dir)
    BRAND = json.loads((BRAND_DIR / "brand_kit.json").read_text())
    DARK = set(BRAND.get("dark_backgrounds", DEFAULT_DARK))
    font.cache_clear()  # fonts are cached per role/size, so a new brand needs a fresh cache


def main() -> None:
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    load_brand(Path(sys.argv[1]))
    for d in sys.argv[2:]:
        try:
            render_post(Path(d))
        except (ValueError, FileNotFoundError) as e:  # SpecError, brand-kit errors, missing files
            sys.exit(f"[error] {Path(d)}: {e}")


if __name__ == "__main__":
    main()
