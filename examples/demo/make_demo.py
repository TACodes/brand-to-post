#!/usr/bin/env python3
"""Create the offline demo brand "Lumen Tea Co." so you can see the tools work without an agent or internet.

Usage:
    .venv/bin/python examples/demo/make_demo.py      # writes brands/demo/ and runs/demo/
    ./reproduce.sh demo                              # verify facts, render slides + reel, run checks

Everything here is fictional: the brand, the logo (plain text), the "packshot" (a drawn tin) and the
shop page (example.com). In a real run these come from the brand's website via the recipe.
"""
from __future__ import annotations

import json
import shutil
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
FONT = HERE / "fonts" / "Inter-Variable.ttf"
URL = "https://example.com/shop/earl-grey-tin"
FETCHED = "2026-12-01T10:00:00+00:00"

FACTS_MD = f"""# Earl Grey Classic, loose leaf tea, 100 g tin

- Source: {URL}
- Fetched: {FETCHED}
- Category: Tea > Black tea

## Short description (verbatim from shop)
Our Earl Grey Classic blends black tea from Assam with natural bergamot oil. One 100 g tin makes about 40 cups.

## Long description (verbatim from shop)
Use 2.5 g of tea (one teaspoon) per 250 ml cup. Brew with water at 95 °C for 3–4 minutes. Store in a cool, dry place and use within 12 months of opening. Contains caffeine. Not recommended for children and pregnant or breastfeeding women.

## Offers (price at fetch time)
- 100 g tin: 8.90 EUR (InStock)

## Images
- img_1.jpg <- {URL}/tin.jpg
"""

FACTS = [
    {"id": "eg-blend", "product": "earl-grey-tin", "type": "spec", "claim": "Assam black tea + bergamot oil",
     "quote": "Our Earl Grey Classic blends black tea from Assam with natural bergamot oil."},
    {"id": "eg-cups", "product": "earl-grey-tin", "type": "spec", "claim": "100 g = about 40 cups",
     "quote": "One 100 g tin makes about 40 cups."},
    {"id": "eg-dose", "product": "earl-grey-tin", "type": "spec", "claim": "2.5 g per 250 ml",
     "quote": "Use 2.5 g of tea (one teaspoon) per 250 ml cup."},
    {"id": "eg-brew", "product": "earl-grey-tin", "type": "spec", "claim": "95 °C, 3–4 min",
     "quote": "Brew with water at 95 °C for 3–4 minutes."},
    {"id": "eg-store", "product": "earl-grey-tin", "type": "spec", "claim": "use within 12 months",
     "quote": "Store in a cool, dry place and use within 12 months of opening."},
    {"id": "eg-warning", "product": "earl-grey-tin", "type": "regulatory", "claim": "caffeine warning",
     "quote": "Contains caffeine. Not recommended for children and pregnant or breastfeeding women."},
]

SRC = "Source: example.com/shop/earl-grey-tin"
TIN = "earl-grey-tin/cutout_1"
POSTS = {
    "post_1": {
        "spec": {"post": 1, "format": "carousel", "products": ["earl-grey-tin"], "slides": [
            {"layout": "cover", "kicker": "Save for later", "title": "The perfect cup in 3 steps",
             "subtitle": "Earl Grey, brewed the way it should be.", "product": TIN, "swipe": "Swipe →"},
            {"layout": "stat", "label": "One tin", "stat": "40 cups", "title": "from a single 100 g tin",
             "body": "Black tea from Assam with natural bergamot oil.", "source": SRC},
            {"layout": "info", "label": "First", "title": "Measure", "big": "1",
             "body": "Use 2.5 g of tea, about one teaspoon, for every 250 ml cup.",
             "timeline": {"steps": ["Measure", "Heat", "Steep"], "active": 0}, "source": SRC},
            {"layout": "info", "label": "Then", "title": "Heat the water", "big": "2",
             "body": "Bring the water to 95 °C, just off the boil.",
             "timeline": {"steps": ["Measure", "Heat", "Steep"], "active": 1}, "source": SRC},
            {"layout": "info", "label": "Finally", "title": "Steep and enjoy", "big": "3",
             "body": "Brew for 3–4 minutes, then remove the leaves.", "note": "Longer means stronger, not better.",
             "timeline": {"steps": ["Measure", "Heat", "Steep"], "active": 2}, "source": SRC},
            {"layout": "checklist", "title": "Keep it fresh", "product": TIN, "source": SRC,
             "items": ["Cool and dry | away from the stove", "Lid on | after every cup",
                       "Within 12 months | of opening"]},
            {"layout": "cta", "title": "Save it. Share it. Sip it.", "body": "Send this to the friend who "
             "always over-steeps.", "product": TIN, "button": "Link in bio"},
        ]},
        "caption": """# Post 1 — carousel
**Goal:** saves · **Format:** carousel, 7 slides · **When:** Thursday 3. 12. 2026. 19:00

## Caption
Is your Earl Grey bitter? It's probably the water, not the tea. ☕️

1️⃣ Use 2.5 g of tea (one teaspoon) per 250 ml cup.
2️⃣ Heat the water to 95 °C.
3️⃣ Brew for 3–4 minutes, then take the leaves out.

One 100 g tin makes about 40 cups. Save this for your next pot and send it to a friend who needs it. 🫖

Contains caffeine. Not recommended for children and pregnant or breastfeeding women.

#lumentea #earlgrey #looseleaftea #teatime #howtobrew

## Alt text
1. Cover "The perfect cup in 3 steps" with the Earl Grey Classic tin.
2. "40 cups from a single 100 g tin".
3. Step 1: measure 2.5 g per 250 ml cup.
4. Step 2: heat the water to 95 °C.
5. Step 3: brew for 3–4 minutes.
6. Storage checklist next to the tin.
7. Closing slide "Save it. Share it. Sip it." with the tin.

## Facts used
- eg-blend, eg-cups, eg-dose, eg-brew, eg-store, eg-warning — {url}
""",
    },
    "post_2": {
        "spec": {"post": 2, "format": "carousel", "products": ["earl-grey-tin"], "slides": [
            {"layout": "grid24", "kicker": "Advent game", "title": "Pick a window",
             "subtitle": "Comment any window number and we'll pair it with a tea moment.",
             "highlight": [3, 8, 12, 17, 24], "footer": "Comment your number"},
            {"layout": "hero", "kicker": "Earl Grey Classic", "title": "Our winter favourite",
             "subtitle": "Assam black tea with natural bergamot oil.", "product": TIN,
             "chips": ["Loose leaf", "100 g tin", "About 40 cups"], "source": SRC},
        ]},
        "caption": """# Post 2 — carousel
**Goal:** comments · **Format:** carousel, 2 slides · **When:** Sunday 6. 12. 2026. 18:00

## Caption
Advent game! 🎄 Comment any window number and we'll reply with the tea moment behind it.

Our winter favourite is Earl Grey Classic: black tea from Assam with natural bergamot oil, about 40 cups in every 100 g tin.

Contains caffeine. Not recommended for children and pregnant or breastfeeding women.

#lumentea #advent #earlgrey #teatime

## Alt text
1. Advent grid with 24 numbered windows and the text "Pick a window".
2. The Earl Grey Classic tin with the labels "Loose leaf", "100 g tin" and "About 40 cups".

## Facts used
- eg-blend, eg-cups, eg-warning — {url}
""",
    },
    "post_3": {
        "spec": {"post": 3, "format": "reel", "size": "9:16", "seconds_per_slide": 3.0, "products": ["earl-grey-tin"],
                 "slides": [
            {"layout": "cover", "bg": "ink", "kicker": "Tea tip", "title": "Stop boiling your tea",
             "subtitle": "Earl Grey likes it just off the boil.", "product": TIN},
            {"layout": "stat", "bg": "accent", "label": "The sweet spot", "stat": "95 °C", "title": "water temperature",
             "source": SRC, "stat_size": 300},
            {"layout": "hero", "kicker": "Then", "title": "3–4 minutes", "product": TIN,
             "chips": ["2.5 g per 250 ml"], "source": SRC},
            {"layout": "cta", "title": "Brew better tonight", "body": "Earl Grey Classic, link in bio.",
             "product": TIN, "button": "Link in bio"},
        ]},
        "caption": """# Post 3 — reel
**Goal:** product interest · **Format:** reel, 4 frames, 12 s · **When:** Wednesday 9. 12. 2026. 19:00

## Caption
Boiling water is the fastest way to a bitter cup. 🔥 Earl Grey likes 95 °C and 3–4 minutes, that's it.

Our Earl Grey Classic is in the link in bio. ☕️

Contains caffeine. Not recommended for children and pregnant or breastfeeding women.

#lumentea #earlgrey #teatips #teatime

## Alt text
1. "Stop boiling your tea" with the tin.
2. "95 °C water temperature".
3. "3–4 minutes" with the tin and the label "2.5 g per 250 ml".
4. "Brew better tonight" with the tin.

## Facts used
- eg-brew, eg-dose, eg-warning — {url}
""",
    },
}


def font(size: int, weight: int = 800) -> ImageFont.FreeTypeFont:
    f = ImageFont.truetype(str(FONT), size)
    f.set_variation_by_axes([size if a["name"] in (b"Optical size", "Optical size") else weight
                             for a in f.get_variation_axes()])
    return f


def make_logo(path: Path, colour: str) -> None:
    """A plain text wordmark; real brands use their official logo file instead."""
    f = font(80, 800)
    box = f.getbbox("LUMEN TEA")
    im = Image.new("RGBA", (box[2] + 20, box[3] + 20), (0, 0, 0, 0))
    ImageDraw.Draw(im).text((10, 10), "LUMEN TEA", font=f, fill=colour)
    im.save(path)


def make_tin(path: Path) -> None:
    """A drawn tea tin on a transparent background, standing in for a packshot cut out by tools/cutout.py."""
    w, h = 520, 760
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((20, 60, w - 20, h - 10), radius=40, fill="#1d3b5c")       # body
    d.rounded_rectangle((10, 10, w - 10, 120), radius=30, fill="#c9a24a")          # lid
    d.rectangle((20, 300, w - 20, 560), fill="#f4efe3")                           # label
    for text, size, y, colour in [("LUMEN TEA", 44, 330, "#1d3b5c"), ("EARL GREY", 70, 400, "#1d3b5c"),
                                  ("CLASSIC · 100 g", 34, 495, "#8a6a1f")]:
        f = font(size, 800)
        d.text(((w - d.textlength(text, font=f)) / 2, y), text, font=f, fill=colour)
    im.save(path)


def build(root: Path = ROOT) -> None:
    brand, run = root / "brands" / "demo", root / "runs" / "demo"
    for d in (brand, run):
        shutil.rmtree(d, ignore_errors=True)
    (brand / "assets" / "fonts").mkdir(parents=True)
    shutil.copy(FONT, brand / "assets" / "fonts" / FONT.name)
    shutil.copy(HERE / "fonts" / "OFL.txt", brand / "assets" / "fonts" / "Inter-OFL.txt")
    kit = json.loads((root / "brands" / "_template" / "brand_kit.json").read_text())
    kit.update(brand="Lumen Tea Co. (fictional demo)", handle="@lumentea", website="https://example.com")
    kit["colors"].update(accent="#c9a24a", accent_dark="#8a6a1f", ink="#1d3b5c", light="#f4efe3", line="#e3dccb")
    for role, wght in {"display": 800, "display_medium": 700, "body": 400, "body_bold": 700}.items():
        kit["fonts"][role] = {"file": f"assets/fonts/{FONT.name}", "axes": {"wght": wght}}
    kit["sources"] = {"note": "Fictional demo brand generated by examples/demo/make_demo.py"}
    (brand / "brand_kit.json").write_text(json.dumps(kit, indent=2, ensure_ascii=False) + "\n")
    make_logo(brand / "assets" / "logo_on_light.png", "#1d3b5c")
    make_logo(brand / "assets" / "logo_on_dark.png", "#ffffff")

    prod = brand / "products" / "earl-grey-tin"
    prod.mkdir(parents=True)
    (prod / "facts.md").write_text(FACTS_MD)
    (prod / "product.json").write_text(json.dumps({
        "url": URL, "fetched_at": FETCHED, "name": "Earl Grey Classic, loose leaf tea, 100 g tin",
        "brand": "Lumen Tea Co.", "offers": [{"variant": "100 g tin", "price": 8.9, "currency": "EUR"}],
        "images": [{"file": "img_1.jpg", "source": f"{URL}/tin.jpg"}]}, indent=2) + "\n")
    make_tin(prod / "cutout_1.png")

    run.mkdir(parents=True)
    (run / "01_brief.json").write_text(json.dumps({
        "brand": "Lumen Tea Co. (fictional demo)", "website": "https://example.com", "language": "en",
        "products": [{"name": "Earl Grey Classic", "url": URL}], "date": "2026-12-01"}, indent=2) + "\n")
    (run / "02_facts.json").write_text(json.dumps(FACTS, indent=1, ensure_ascii=False) + "\n")
    for name, post in POSTS.items():
        d = run / "04_posts" / name
        d.mkdir(parents=True)
        (d / "spec.json").write_text(json.dumps(post["spec"], indent=2, ensure_ascii=False) + "\n")
        (d / "caption.md").write_text(post["caption"].replace("{url}", URL))
    print(f"[ok] demo brand in {brand.relative_to(root)}/ and run in {run.relative_to(root)}/")
    print("Next: ./reproduce.sh demo")


if __name__ == "__main__":
    build()
