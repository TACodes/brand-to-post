#!/usr/bin/env python3
"""Deterministic QA for a post: every number/price must be traceable to the fetched sources.

Usage:
    python tools/check_post.py <brand> <post_dir> [<post_dir> ...]

Checks
  NUM   every number in slide text + caption appears in the referenced products' facts.md
        or in runs/<brand>/02_facts.json (formatting-insensitive)
  PRICE every amount in €, $ or £ (or EUR/USD/GBP) equals a current offer price or an amount quoted
        in one of the post's facts (e.g. "free delivery over 60 EUR"); no amounts on slides unless
        allow_prices: true
  WORD  forbidden claim words (medical/guarantee language) are absent
  SRC   slides that state numbers carry a "source" line
  WARN  product warnings from 02_facts.json appear in full in the caption
  CAP   caption length <= 2200 chars, 3-15 hashtags
  DATE  every "<weekday> D. M. [YYYY.]" in caption.md, spec.json and 03_plan.json names the right weekday
  FILE  referenced product folders (product.json + facts.md) exist

The forbidden words and weekday names come from LANGUAGES, chosen by the brief's "language" field
(runs/<brand>/01_brief.json). Add a language by adding an entry there.
Exit code 1 if any check fails.
"""
from __future__ import annotations

import datetime
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TEXT_FIELDS = ["kicker", "title", "subtitle", "label", "stat", "body", "note", "footer", "price", "button"]
NUM_RE = re.compile(r"\d+(?:[.,]\d+)?")
_AMOUNT = r"\d+(?:[.,]\d{1,2})?"
# "19,95 €", "19.95 EUR", "€19.95", "$5", "£ 9.99"
PRICE_RE = re.compile(rf"(?:[€$£]\s?({_AMOUNT})|({_AMOUNT})\s?(?:[€$£]|\b(?:EUR|USD|GBP)\b))")
CURRENCY_RE = re.compile(r"[€$£]|\b(?:EUR|USD|GBP)\b")
CAPTION_HEADING = "## Caption"
ALT_HEADING = "## Alt text"

# Per-language data. "weekdays" lists every form of each weekday (index = Python weekday(), Monday = 0);
# dates are matched in the numeric "D. M. [YYYY.]" style (e.g. "Sunday 6. 12." / "nedjelja 6. 12. 2026.").
LANGUAGES: dict[str, dict] = {
    "hr": {
        "forbidden": ["liječi", "izliječi", "lijek za", "garantira", "zajamčen", "100 % učinkovit",
                      "100% učinkovit", "bez nuspojava", "čudotvor", "najbolji na svijetu",
                      "spaljuje masnoću", "detoks"],
        "weekdays": [
            ["ponedjeljak", "ponedjeljka", "pon"],
            ["utorak", "utorka", "uto"],
            ["srijeda", "srijede", "srijedu", "sri"],
            ["četvrtak", "četvrtka", "čet"],
            ["petak", "petka", "pet"],
            ["subota", "subote", "subotu", "sub"],
            ["nedjelja", "nedjelje", "nedjelju", "ned"],
        ],
    },
    "en": {
        "forbidden": ["cures", "cure for", "heals", "guaranteed", "100% effective", "100 % effective",
                      "no side effects", "miracle", "best in the world", "burns fat", "detox"],
        "weekdays": [
            ["monday", "mon"], ["tuesday", "tue", "tues"], ["wednesday", "wed"], ["thursday", "thu", "thurs"],
            ["friday", "fri"], ["saturday", "sat"], ["sunday", "sun"],
        ],
    },
}
DEFAULT_LANGUAGE = "en"


def norm_num(s: str) -> str:
    return s.replace(",", ".").lstrip("0") or "0"


def numbers(text: str) -> set[str]:
    text = re.sub(r"#\w+", " ", text)  # ignore hashtags
    text = re.sub(r"\d\ufe0f?\u20e3", " ", text)  # ignore keycap emoji list markers (1️⃣ 2️⃣ 3️⃣)
    return {norm_num(n) for n in NUM_RE.findall(text)}


def rel(p: Path, root: Path) -> str:
    """Path for messages: relative to the repo when possible (never leak absolute home paths)."""
    try:
        return str(Path(p).resolve().relative_to(root.resolve()))
    except ValueError:
        return str(p)


def date_regex(lang: dict) -> tuple[re.Pattern, dict[str, int]]:
    index = {form: i for i, forms in enumerate(lang["weekdays"]) for form in forms}
    names = "|".join(sorted(index, key=len, reverse=True))
    pattern = re.compile(r"\b(" + names + r")\b\.?,?\s+"
                         r"(\d{1,2})\.\s*(\d{1,2})\.(?:\s*(\d{4})\.?)?", re.IGNORECASE)
    return pattern, index


def date_issues(text: str, where: str, default_year: int, language: str = DEFAULT_LANGUAGE) -> list[str]:
    """Flag '<weekday> D. M.' pairs whose weekday does not match the calendar."""
    lang = LANGUAGES.get(language, LANGUAGES[DEFAULT_LANGUAGE])
    pattern, index = date_regex(lang)
    out = []
    for m in pattern.finditer(text):
        day, month = int(m.group(2)), int(m.group(3))
        year = int(m.group(4)) if m.group(4) else default_year
        try:
            real = datetime.date(year, month, day).weekday()
        except ValueError:
            out.append(f"DATE  {where}: '{m.group(0).strip()}' is not a valid date")
            continue
        if index[m.group(1).lower()] != real:
            out.append(f"DATE  {where}: '{m.group(0).strip()}' — {day}. {month}. {year}. is "
                       f"{lang['weekdays'][real][0]}, not {m.group(1)}")
    return out


def caption_body(caption: str) -> str:
    """The posted text: between '## Caption' and '## Alt text' (the whole file if the headings are missing)."""
    body = caption.split(CAPTION_HEADING, 1)[-1]
    return body.split(ALT_HEADING, 1)[0]


def words(text: str) -> set[str]:
    return {w.lower() for w in re.findall(r"\w{4,}", text)}


def check_post(post_dir: Path, brand_dir: Path, facts: list[dict], lang: dict, default_year: int,
               language: str) -> tuple[list[str], set[str]]:
    spec = json.loads((post_dir / "spec.json").read_text())
    issues: list[str] = []
    caption = ""
    if (post_dir / "caption.md").exists():
        caption = (post_dir / "caption.md").read_text()
        if CAPTION_HEADING not in caption:
            issues.append(f"CAP   caption.md has no '{CAPTION_HEADING}' section; checked the whole file instead")
    else:
        issues.append("FILE  caption.md is missing")
    body = caption_body(caption)

    slugs = {s["product"].split("/")[0] for s in spec["slides"] if s.get("product")}
    slugs |= set(spec.get("products", []))
    corpus, prices = "", set()
    for slug in sorted(slugs):
        p = brand_dir / "products" / slug
        if not (p / "facts.md").exists() or not (p / "product.json").exists():
            issues.append(f"FILE  product '{slug}': {p / 'facts.md'} or product.json is missing "
                          "(run tools/fetch_product.py)")
            continue
        corpus += (p / "facts.md").read_text()
        for o in json.loads((p / "product.json").read_text()).get("offers", []):
            try:
                prices.add(f"{float(o['price']):.2f}")
            except (KeyError, TypeError, ValueError):
                pass  # offer without a usable price
    corpus += json.dumps(facts, ensure_ascii=False)
    corpus_nums = numbers(corpus)

    for i, s in enumerate(spec["slides"], 1):
        fields = [s.get(k, "") for k in TEXT_FIELDS] + list(s.get("items", [])) + list(s.get("chips", []))
        txt = " ".join(str(f) for f in fields if f)
        nums = numbers(txt)
        if s.get("timeline"):  # step labels ("1st-2nd week") are structure, not facts
            nums -= numbers(" ".join(s["timeline"].get("steps", [])))
        missing = sorted(n for n in nums if n not in corpus_nums)
        if missing:
            issues.append(f"NUM   slide {i}: {missing} not found in sources")
        fact_nums = [n for n in nums if n not in {"1", "2", "3", "4", "5"} or "%" in txt]
        if fact_nums and not s.get("source") and s.get("layout") not in ("cover", "cta", "grid24"):
            issues.append(f"SRC   slide {i}: states numbers {sorted(fact_nums)} but has no source line")
        for low in lang["forbidden"]:
            if low in txt.lower():
                issues.append(f"WORD  slide {i}: forbidden phrase '{low}'")

    missing_cap = sorted(n for n in numbers(body) if n not in corpus_nums)
    if missing_cap:
        issues.append(f"NUM   caption: {missing_cap} not found in sources")
    for low in lang["forbidden"]:
        if low in body.lower():
            issues.append(f"WORD  caption: forbidden phrase '{low}'")

    if not spec.get("allow_prices"):
        for i, s in enumerate(spec["slides"], 1):
            if CURRENCY_RE.search(json.dumps(s, ensure_ascii=False)):
                issues.append(f"PRICE slide {i}: price on an image (prices change after posting; "
                              "set allow_prices: true in spec.json only if the brief asks for it)")
    def amount(m: re.Match) -> str:
        return f"{float((m.group(1) or m.group(2)).replace(',', '.')):.2f}"

    # amounts the shop states in a fact of this post (thresholds, fees) are sourced, like offer prices
    fact_amounts = {amount(m) for f in facts if f.get("product") in slugs for m in PRICE_RE.finditer(f["quote"])}
    all_text = body + " " + json.dumps(spec, ensure_ascii=False)
    for m in PRICE_RE.finditer(all_text):
        if amount(m) not in prices | fact_amounts:
            issues.append(f"PRICE '{m.group(0).strip()}' is not a current offer price {sorted(prices)} "
                          "or an amount in this post's facts")

    # WARN: product warnings (facts whose id ends in "-warning") must appear in full in the caption
    cap_words = words(body)
    for f in facts:
        if f.get("product") in slugs and f["id"].endswith("-warning"):
            need = words(f["quote"])
            if need and len(need & cap_words) / len(need) < 0.8:
                issues.append(f"WARN  caption: product warning '{f['id']}' missing or shortened "
                              f"(expected: \"{f['quote']}\")")

    if len(body.strip()) > 2200:
        issues.append(f"CAP   caption is {len(body.strip())} chars (> 2200)")
    tags = re.findall(r"#\w+", body)
    if not 3 <= len(tags) <= 15:
        issues.append(f"CAP   {len(tags)} hashtags (expected 3-15)")

    issues += date_issues(caption, "caption.md", default_year, language)
    issues += date_issues(json.dumps(spec, ensure_ascii=False), "spec.json", default_year, language)
    return issues, slugs


def check(brand: str, post_dirs: list[Path], root: Path = ROOT) -> tuple[bool, list[str]]:
    """Run all checks for a brand's posts. Returns (ok, report lines)."""
    brand_dir = root / "brands" / brand
    run_dir = root / "runs" / brand
    facts_json = run_dir / "02_facts.json"
    facts = json.loads(facts_json.read_text()) if facts_json.exists() else []
    brief_path = run_dir / "01_brief.json"
    brief_text = brief_path.read_text() if brief_path.exists() else "{}"
    language = (json.loads(brief_text).get("language") or DEFAULT_LANGUAGE).lower()
    lang = LANGUAGES.get(language, LANGUAGES[DEFAULT_LANGUAGE])
    yrs = re.findall(r"\b(20\d\d)\b", brief_text)
    default_year = int(max(yrs)) if yrs else datetime.date.today().year

    lines: list[str] = []
    ok = True
    if language not in LANGUAGES:
        lines.append(f"[note] no language pack for '{language}'; using '{DEFAULT_LANGUAGE}' word lists")
    plan = run_dir / "03_plan.json"
    if plan.exists():
        plan_issues = date_issues(plan.read_text(), "03_plan.json", default_year, language)
        lines.append(f"== {rel(plan, root)}  [{'FAIL' if plan_issues else 'PASS'}]")
        lines += ["   " + it for it in plan_issues]
        ok &= not plan_issues

    for post_dir in map(Path, post_dirs):
        issues, slugs = check_post(post_dir, brand_dir, facts, lang, default_year, language)
        ok &= not issues
        lines.append(f"== {rel(post_dir, root)}  [{'PASS' if not issues else 'FAIL'}]  products={sorted(slugs)}")
        lines += ["   " + it for it in issues]
    return ok, lines


def main() -> None:
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    ok, lines = check(sys.argv[1], [Path(p) for p in sys.argv[2:]])
    print("\n".join(lines))
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
