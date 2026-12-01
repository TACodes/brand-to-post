from __future__ import annotations

import json

import check_post
import pytest
from conftest import edit_spec


def run(demo_root, post_dir):
    ok, lines = check_post.check("demo", [post_dir], root=demo_root)
    return ok, "\n".join(lines)


def test_numbers_are_formatting_insensitive():
    assert check_post.numbers("3,5 g and 03 and #tag2026") == {"3.5", "3"}


def test_keycap_emoji_are_not_numbers():
    assert check_post.numbers("1\ufe0f\u20e3 Measure 2\u20e3 Heat 25 g") == {"25"}


def test_date_issues_croatian():
    assert check_post.date_issues("nedjelja 29. 11. 2026.", "x", 2026, "hr") == []
    bad = check_post.date_issues("petak 29. 11.", "x", 2026, "hr")
    assert len(bad) == 1 and "nedjelja" in bad[0]
    assert "not a valid date" in check_post.date_issues("utorak 31. 11.", "x", 2026, "hr")[0]


def test_date_issues_english_and_fallback():
    assert check_post.date_issues("Tuesday 1. 12. 2026.", "x", 2026, "en") == []
    assert check_post.date_issues("Monday 1. 12.", "x", 2026, "en")
    assert check_post.date_issues("Monday 1. 12.", "x", 2026, "xx")  # unknown language -> English


def test_valid_post_passes(demo_root, post_dir):
    ok, out = run(demo_root, post_dir)
    assert ok, out
    assert "runs/demo/04_posts/post_1  [PASS]" in out
    assert str(demo_root) not in out  # never print absolute paths


def test_unknown_number_fails(demo_root, post_dir):
    edit_spec(post_dir, lambda s: s["slides"][1].update(stat="42 g"))
    ok, out = run(demo_root, post_dir)
    assert not ok and "NUM   slide 2: ['42']" in out


def test_price_on_slide_fails_unless_allowed(demo_root, post_dir):
    edit_spec(post_dir, lambda s: s["slides"][2].update(price="19,95 €"))
    ok, out = run(demo_root, post_dir)
    assert not ok and "PRICE slide 3" in out
    edit_spec(post_dir, lambda s: s.update(allow_prices=True))
    assert run(demo_root, post_dir)[0]


def test_wrong_price_fails(demo_root, post_dir):
    def f(s):
        s["allow_prices"] = True
        s["slides"][2]["price"] = "9,95 €"
    edit_spec(post_dir, f)
    ok, out = run(demo_root, post_dir)
    assert not ok and "PRICE '9,95 €' is not a current offer price ['19.95']" in out


@pytest.mark.parametrize("price,ok", [("$19.95", True), ("19.95 USD", True), ("£ 9.99", False), ("€5", False)])
def test_prices_in_other_currencies(demo_root, post_dir, price, ok):
    def f(s):
        s["allow_prices"] = True
        s["slides"][2]["price"] = price
    edit_spec(post_dir, f)
    assert run(demo_root, post_dir)[0] is ok


def test_dollar_price_on_slide_needs_allow_prices(demo_root, post_dir):
    edit_spec(post_dir, lambda s: s["slides"][2].update(price="$19.95"))
    ok, out = run(demo_root, post_dir)
    assert not ok and "PRICE slide 3: price on an image" in out


def test_forbidden_word_fails(demo_root, post_dir):
    edit_spec(post_dir, lambda s: s["slides"][0].update(subtitle="A miracle in a jar."))
    ok, out = run(demo_root, post_dir)
    assert not ok and "WORD  slide 1: forbidden phrase 'miracle'" in out


def test_missing_source_line_fails(demo_root, post_dir):
    edit_spec(post_dir, lambda s: s["slides"][1].pop("source"))
    ok, out = run(demo_root, post_dir)
    assert not ok and "SRC   slide 2" in out


def test_shortened_warning_fails(demo_root, post_dir):
    cap = (post_dir / "caption.md").read_text().replace(" Pregnant women should consult a doctor.", "")
    (post_dir / "caption.md").write_text(cap)
    ok, out = run(demo_root, post_dir)
    assert not ok and "WARN  caption: product warning 'w-warning'" in out


def test_hashtag_count(demo_root, post_dir):
    cap = (post_dir / "caption.md").read_text().replace("#demo #widget #protein", "#demo")
    (post_dir / "caption.md").write_text(cap)
    ok, out = run(demo_root, post_dir)
    assert not ok and "CAP   1 hashtags" in out


def test_wrong_weekday_in_caption(demo_root, post_dir):
    cap = (post_dir / "caption.md").read_text().replace("Tuesday 1. 12.", "Friday 1. 12.")
    (post_dir / "caption.md").write_text(cap)
    ok, out = run(demo_root, post_dir)
    assert not ok and "DATE  caption.md" in out


def test_timeline_without_layout_key_and_missing_product(demo_root, post_dir):
    def f(s):
        s["slides"].append({"layout": "info", "title": "Week by week", "body": "",
                            "timeline": {"steps": ["1-2", "3-4", "5+"], "active": 0}})
        s["products"].append("ghost")
    edit_spec(post_dir, f)
    ok, out = run(demo_root, post_dir)
    assert not ok
    assert "FILE  product 'ghost'" in out
    assert "slide 4" not in out  # timeline step numbers are not treated as facts


def test_plan_dates_are_checked(demo_root, post_dir):
    plan = demo_root / "runs" / "demo" / "03_plan.json"
    plan.write_text(json.dumps([{"timing": "Wednesday 1. 12. 2026. 19:00"}]))
    ok, out = run(demo_root, post_dir)
    assert not ok and "runs/demo/03_plan.json  [FAIL]" in out


def test_missing_caption_file_and_heading(demo_root, post_dir):
    cap = post_dir / "caption.md"
    cap.write_text(cap.read_text().replace("## Caption", "## Opis"))
    ok, out = run(demo_root, post_dir)
    assert not ok and "has no '## Caption' section" in out
    cap.unlink()
    ok, out = run(demo_root, post_dir)
    assert not ok and "FILE  caption.md is missing" in out


def test_amount_backed_by_a_fact_is_accepted_in_caption(demo_root, post_dir):
    facts_path = demo_root / "runs" / "demo" / "02_facts.json"
    facts = json.loads(facts_path.read_text())
    facts.append({"id": "w-delivery", "product": "widget-pro", "quote": "Free delivery on orders over 50 EUR."})
    facts_path.write_text(json.dumps(facts))
    cap = post_dir / "caption.md"
    original = cap.read_text()
    cap.write_text(original.replace("#demo", "Free delivery over 50 EUR. #demo"))
    ok, out = run(demo_root, post_dir)
    assert ok, out
    cap.write_text(original.replace("#demo", "Free delivery over 40 EUR. #demo"))
    ok, out = run(demo_root, post_dir)
    assert not ok and "PRICE '40 EUR' is not a current offer price" in out


def test_fact_amount_on_a_slide_still_needs_allow_prices(demo_root, post_dir):
    facts_path = demo_root / "runs" / "demo" / "02_facts.json"
    facts = json.loads(facts_path.read_text())
    facts.append({"id": "w-delivery", "product": "widget-pro", "quote": "Free delivery on orders over 50 EUR."})
    facts_path.write_text(json.dumps(facts))
    edit_spec(post_dir, lambda s: s["slides"][2].update(body="Free delivery over 50 EUR."))
    ok, out = run(demo_root, post_dir)
    assert not ok and "PRICE slide 3: price on an image" in out
