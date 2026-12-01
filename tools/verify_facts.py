#!/usr/bin/env python3
"""Check that every fact in runs/<brand>/02_facts.json is quoted verbatim from its fetched source,
and stamp each fact with its source URL + fetch time.

Usage:
    python tools/verify_facts.py <brand>
Exit code 1 if any quote is not found verbatim (whitespace-insensitive).
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def norm(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()


def main() -> None:
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    sys.exit(verify(sys.argv[1]))


def verify(brand: str, root: Path = ROOT) -> int:
    """Check and stamp all facts; returns the exit code (0 = all verbatim)."""
    path = root / "runs" / brand / "02_facts.json"
    if not path.exists():
        print(f"[missing] {path.relative_to(root)}: write the fact base first (phase 2)")
        return 1
    facts = json.loads(path.read_text())
    bad = 0
    for f in facts:
        pdir = root / "brands" / brand / "products" / f["product"]
        if not (pdir / "product.json").exists() or not (pdir / "facts.md").exists():
            bad += 1
            print(f"[NO SOURCE] {f['id']}: {pdir.relative_to(root)} has no product.json/facts.md")
            continue
        product = json.loads((pdir / "product.json").read_text())
        f["source"], f["fetched"] = product["url"], product["fetched_at"]
        if norm(f["quote"]) not in norm((pdir / "facts.md").read_text()):
            bad += 1
            print(f"[NOT VERBATIM] {f['id']}: {f['quote'][:90]}")
    path.write_text(json.dumps(facts, ensure_ascii=False, indent=1) + "\n")
    print(f"{len(facts)} facts checked, {bad} not verbatim")
    return 1 if bad else 0


if __name__ == "__main__":
    main()
