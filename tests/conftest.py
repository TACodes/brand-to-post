"""Shared fixtures: a small, fully synthetic brand ("demo") so tests need no network and no third-party assets."""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

import pytest
from PIL import Image, ImageDraw, ImageFont

REPO = Path(__file__).resolve().parent.parent
TOOLS = REPO / "tools"
FONT = REPO / "examples" / "demo" / "fonts" / "Inter-Variable.ttf"  # OFL font shared with the offline demo
sys.path.insert(0, str(TOOLS))

FACTS_MD = """# Widget Pro

- Source: https://shop.example.com/widget-pro
- Fetched: 2026-12-01T10:00:00+00:00
- Category: Demo

## Short description (verbatim from shop)
Widget Pro gives you 25 g of protein per serving. Mix 2 scoops with 300 ml of water.

## Long description (verbatim from shop)
Not intended for children. Pregnant women should consult a doctor.

## Offers (price at fetch time)
- 500 g: 19.95 EUR (InStock)
"""

FACTS = [
    {"id": "w-protein", "product": "widget-pro", "type": "spec", "claim": "25 g protein per serving",
     "quote": "Widget Pro gives you 25 g of protein per serving."},
    {"id": "w-mix", "product": "widget-pro", "type": "spec", "claim": "2 scoops in 300 ml water",
     "quote": "Mix 2 scoops with 300 ml of water."},
    {"id": "w-warning", "product": "widget-pro", "type": "regulatory", "claim": "warning",
     "quote": "Not intended for children. Pregnant women should consult a doctor."},
]

CAPTION = """# Post 1 — carousel
**Goal:** saves · **Format:** carousel · **When:** Tuesday 1. 12. 2026. 19:00

## Caption
How much protein is in one serving? 25 g! 💪
Mix 2 scoops with 300 ml of water.

Not intended for children. Pregnant women should consult a doctor.

#demo #widget #protein

## Alt text
1. Orange cover with the Widget Pro pack.

## Facts used
- w-protein — https://shop.example.com/widget-pro
"""

SPEC = {
    "post": 1,
    "format": "carousel",
    "products": ["widget-pro"],
    "slides": [
        {"layout": "cover", "kicker": "Save for later", "title": "Protein, simply",
         "subtitle": "What is in one serving.", "product": "widget-pro/cutout_1", "swipe": "Swipe →"},
        {"layout": "stat", "label": "Per serving", "stat": "25 g", "title": "of protein",
         "body": "Mix 2 scoops with 300 ml of water.", "source": "Source: shop.example.com/widget-pro"},
        {"layout": "cta", "title": "Save it. Share it.", "body": "Link in bio.", "product": "widget-pro/cutout_1",
         "button": "Link in bio"},
    ],
}


def _logo(path: Path, colour: str) -> None:
    im = Image.new("RGBA", (400, 100), (0, 0, 0, 0))
    ImageDraw.Draw(im).text((10, 20), "DEMO", font=ImageFont.truetype(str(FONT), 60), fill=colour)
    im.save(path)


def _cutout(path: Path) -> None:
    """A plain rounded box standing in for a product cutout (transparent background)."""
    im = Image.new("RGBA", (300, 420), (0, 0, 0, 0))
    ImageDraw.Draw(im).rounded_rectangle((20, 20, 280, 400), radius=30, fill=(40, 90, 200, 255))
    im.save(path)


@pytest.fixture
def demo_root(tmp_path: Path) -> Path:
    """A repo-like root with brands/demo and runs/demo (brief, facts, one finished post)."""
    brand = tmp_path / "brands" / "demo"
    (brand / "assets" / "fonts").mkdir(parents=True)
    shutil.copy(FONT, brand / "assets" / "fonts" / FONT.name)
    kit = json.loads((REPO / "brands" / "_template" / "brand_kit.json").read_text())
    kit["brand"] = "Demo"
    for role, wght in {"display": 900, "display_medium": 700, "body": 400, "body_bold": 700}.items():
        kit["fonts"][role] = {"file": f"assets/fonts/{FONT.name}", "axes": {"wght": wght}}
    (brand / "brand_kit.json").write_text(json.dumps(kit, indent=2))
    _logo(brand / "assets" / "logo_on_light.png", "#1b1b1b")
    _logo(brand / "assets" / "logo_on_dark.png", "#ffffff")

    prod = brand / "products" / "widget-pro"
    prod.mkdir(parents=True)
    (prod / "facts.md").write_text(FACTS_MD)
    (prod / "product.json").write_text(json.dumps({
        "url": "https://shop.example.com/widget-pro", "fetched_at": "2026-12-01T10:00:00+00:00",
        "name": "Widget Pro", "offers": [{"variant": "500 g", "price": 19.95, "currency": "EUR"},
                                          {"variant": "sample", "price": None, "currency": "EUR"}],
    }))
    _cutout(prod / "cutout_1.png")

    run = tmp_path / "runs" / "demo"
    post = run / "04_posts" / "post_1"
    post.mkdir(parents=True)
    (run / "01_brief.json").write_text(json.dumps({"brand": "Demo", "language": "en", "date": "2026-12-01"}))
    (run / "02_facts.json").write_text(json.dumps(FACTS, indent=1))
    (post / "spec.json").write_text(json.dumps(SPEC, indent=2))
    (post / "caption.md").write_text(CAPTION)
    return tmp_path


@pytest.fixture
def post_dir(demo_root: Path) -> Path:
    return demo_root / "runs" / "demo" / "04_posts" / "post_1"


def edit_spec(post_dir: Path, fn) -> None:
    spec = json.loads((post_dir / "spec.json").read_text())
    fn(spec)
    (post_dir / "spec.json").write_text(json.dumps(spec))
