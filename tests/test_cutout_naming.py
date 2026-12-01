from __future__ import annotations

import sys
import types
from pathlib import Path

import pytest
from PIL import Image


@pytest.fixture
def cutout(monkeypatch):
    """Import tools/cutout.py with a fake rembg that just makes a centred opaque box (no model download)."""
    fake = types.ModuleType("rembg")
    fake.new_session = lambda name: None

    def remove(im, session=None):
        out = Image.new("RGBA", im.size, (0, 0, 0, 0))
        w, h = im.size
        out.paste(im.crop((w // 4, h // 4, 3 * w // 4, 3 * h // 4)).convert("RGBA"), (w // 4, h // 4))
        return out

    fake.remove = remove
    monkeypatch.setitem(sys.modules, "rembg", fake)
    sys.modules.pop("cutout", None)
    import cutout as mod
    return mod


@pytest.mark.parametrize("name,expected", [("img_3.jpg", "cutout_3.png"), ("photo.png", "cutout_photo.png")])
def test_output_name_never_overwrites_input(cutout, monkeypatch, tmp_path: Path, name, expected):
    src = tmp_path / name
    Image.new("RGB", (200, 100), "red").save(src)
    monkeypatch.setattr(sys, "argv", ["cutout.py", str(src)])
    cutout.main()
    out = tmp_path / expected
    assert out.exists() and src.exists()
    assert Image.open(out).size == (100, 50)  # trimmed to the foreground box
