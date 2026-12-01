from __future__ import annotations

import json

import pytest
import render
from conftest import edit_spec
from PIL import Image

NBSP = " "

ALL_LAYOUTS = [
    {"layout": "cover", "kicker": "Kicker", "title": "Cover title", "subtitle": "Sub", "product": "widget-pro/cutout_1",
     "swipe": "Swipe →"},
    {"layout": "info", "label": "Week 1", "title": "Info title", "body": "Body text " * 8, "note": "A note.",
     "product": "widget-pro/cutout_1", "big": "1", "timeline": {"steps": ["A", "B", "C"], "active": 1},
     "source": "Source: example.com"},
    {"layout": "info", "title": "Logo slide", "body": "Text", "logo_big": True},
    {"layout": "stat", "label": "Stat", "stat": "25 g", "title": "of protein", "body": "Body",
     "product": "widget-pro/cutout_1", "halo": True},
    {"layout": "checklist", "title": "How to", "items": ["One | detail", "Two", "Three | more"],
     "product": "widget-pro/cutout_1"},
    {"layout": "grid24", "kicker": "Advent", "title": "Pick a number", "subtitle": "1 to 24", "highlight": [1, 24],
     "footer": "Comment below", "product": "widget-pro/cutout_1"},
    {"layout": "tree8", "kicker": "Gift", "title": "Eight flavours",
     "items": ["Fig", "Plum", "Cherry", "Apricot", "Orange peel", "Sour cherry", "Blackberry", "Rosehip"],
     "footer": "Which one?"},
    {"layout": "hero", "kicker": "New", "title": "Hero", "subtitle": "Sub", "product": "widget-pro/cutout_1",
     "chips": ["Tested", "Vegan", "Made in EU"]},
    {"layout": "hero", "title": "Hero without product", "chips": ["Chip"]},
    {"layout": "cta", "title": "Save it", "body": "Link in bio", "price": "Widget Pro", "button": "Shop",
     "product": "widget-pro/cutout_1"},
]


@pytest.mark.parametrize("text,expected", [
    ("3 – 5 g daily", f"3{NBSP}–{NBSP}5{NBSP}g daily"),
    ("take 300 ml now", f"take 300{NBSP}ml now"),
    ("1. - 2. week", f"1.{NBSP}-{NBSP}2. week"),
    ("5 gold stars", "5 gold stars"),  # 'g' only binds as a whole unit
])
def test_protect_keeps_numbers_with_units(text, expected):
    assert render.protect(text) == expected


@pytest.mark.parametrize("text,expected", [
    ("from a single 100 g tin", "FROM A SINGLE 100 g TIN"),
    ("5 ml or 2.5 mg", "5 ml OR 2.5 mg"),
    ("3–4 minutes at 95 °C", "3–4 MINUTES AT 95 °C"),
    ("gold standard", "GOLD STANDARD"),
])
def test_uppercase_titles_keep_units(text, expected):
    assert render.upper_keep_units(text) == expected


def test_all_layouts_render_feed_size(demo_root, post_dir):
    edit_spec(post_dir, lambda s: s.update(slides=ALL_LAYOUTS))
    render.load_brand(demo_root / "brands" / "demo")
    out = render.render_post(post_dir)
    assert len(out) == len(ALL_LAYOUTS)
    for p in out:
        assert Image.open(p).size == (1080, 1350)


def test_reel_renders_9x16_and_4x5_cover(demo_root, post_dir):
    edit_spec(post_dir, lambda s: s.update(size="9:16"))
    render.load_brand(demo_root / "brands" / "demo")
    out = render.render_post(post_dir)
    assert {Image.open(p).size for p in out} == {(1080, 1920)}
    assert Image.open(post_dir / "cover_4x5.png").size == (1080, 1350)


def test_rendering_is_deterministic(demo_root, post_dir):
    render.load_brand(demo_root / "brands" / "demo")
    first = [p.read_bytes() for p in render.render_post(post_dir)]
    second = [p.read_bytes() for p in render.render_post(post_dir)]
    assert first == second


def test_rerender_removes_stale_slides(demo_root, post_dir):
    render.load_brand(demo_root / "brands" / "demo")
    render.render_post(post_dir)
    spec = json.loads((post_dir / "spec.json").read_text())
    spec["slides"] = spec["slides"][:1]
    (post_dir / "spec.json").write_text(json.dumps(spec))
    render.render_post(post_dir)
    assert sorted(p.name for p in post_dir.glob("slide_*.png")) == ["slide_01.png"]


@pytest.mark.parametrize("slide,message", [
    ({"layout": "poster", "title": "x"}, "unknown layout 'poster'"),
    ({"layout": "stat", "title": "x"}, "missing field 'stat'"),
    ({"layout": "tree8", "title": "x", "items": ["a", "b"]}, "tree8 needs exactly 8 items, got 2"),
])
def test_bad_slides_give_clear_errors(demo_root, post_dir, slide, message):
    edit_spec(post_dir, lambda s: s.update(slides=[slide]))
    render.load_brand(demo_root / "brands" / "demo")
    with pytest.raises(render.SpecError, match=message):
        render.render_post(post_dir)


def test_missing_font_role_is_not_reported_as_a_slide_field(demo_root, post_dir):
    kit_path = demo_root / "brands" / "demo" / "brand_kit.json"
    kit = json.loads(kit_path.read_text())
    del kit["fonts"]["display"]
    kit_path.write_text(json.dumps(kit))
    render.load_brand(demo_root / "brands" / "demo")
    with pytest.raises(ValueError, match="no font for role 'display'"):
        render.render_post(post_dir)
