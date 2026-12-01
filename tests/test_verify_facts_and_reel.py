from __future__ import annotations

import json
import subprocess
import sys

import render
import verify_facts
from conftest import TOOLS, edit_spec


def test_verbatim_facts_pass_and_are_stamped(demo_root):
    assert verify_facts.verify("demo", root=demo_root) == 0
    facts = json.loads((demo_root / "runs" / "demo" / "02_facts.json").read_text())
    assert all(f["source"] == "https://shop.example.com/widget-pro" for f in facts)
    assert all(f["fetched"] == "2026-12-01T10:00:00+00:00" for f in facts)


def test_changed_quote_fails(demo_root, capsys):
    path = demo_root / "runs" / "demo" / "02_facts.json"
    facts = json.loads(path.read_text())
    facts[0]["quote"] = "Widget Pro gives you 30 g of protein per serving."
    path.write_text(json.dumps(facts))
    assert verify_facts.verify("demo", root=demo_root) == 1
    assert "[NOT VERBATIM] w-protein" in capsys.readouterr().out


def test_missing_product_folder_fails_cleanly(demo_root, capsys):
    path = demo_root / "runs" / "demo" / "02_facts.json"
    path.write_text(json.dumps([{"id": "x", "product": "ghost", "quote": "q"}]))
    assert verify_facts.verify("demo", root=demo_root) == 1
    assert "[NO SOURCE] x" in capsys.readouterr().out


def test_make_reel_produces_mp4(demo_root, post_dir):
    edit_spec(post_dir, lambda s: s.update({"size": "9:16", "seconds_per_slide": 0.5, "slides": s["slides"][:2]}))
    render.load_brand(demo_root / "brands" / "demo")
    render.render_post(post_dir)
    r = subprocess.run([sys.executable, str(TOOLS / "make_reel.py"), str(post_dir)], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    assert (post_dir / "reel.mp4").stat().st_size > 1000


def test_make_reel_without_slides_fails(tmp_path):
    (tmp_path / "spec.json").write_text("{}")
    r = subprocess.run([sys.executable, str(TOOLS / "make_reel.py"), str(tmp_path)], capture_output=True, text=True)
    assert r.returncode != 0 and "No slide_*.png" in r.stderr


def test_offline_demo_builds_and_passes_all_checks(tmp_path):
    """examples/demo/make_demo.py must always produce a demo that passes verify_facts and check_post."""
    import shutil

    import check_post
    from conftest import REPO

    sys.path.insert(0, str(REPO / "examples" / "demo"))
    import make_demo

    shutil.copytree(REPO / "brands" / "_template", tmp_path / "brands" / "_template")
    make_demo.build(tmp_path)
    assert verify_facts.verify("demo", root=tmp_path) == 0
    render.load_brand(tmp_path / "brands" / "demo")
    posts = sorted((tmp_path / "runs" / "demo" / "04_posts").iterdir())
    for p in posts:
        render.render_post(p)
    ok, lines = check_post.check("demo", posts, root=tmp_path)
    assert ok, "\n".join(lines)
