#!/usr/bin/env python3
"""Fetch verified product facts + official packshots from a webshop product page.

Usage:
    python tools/fetch_product.py <brand_dir> <product_url> [<product_url> ...]

Writes, per product, to <brand_dir>/products/<slug>/:
    product.json   - name, url, fetched_at, short/long description, spec tables,
                     offers (variant, price, currency, GTIN), image URLs
    facts.md       - the same, human-readable; this is the ONLY allowed source of
                     product claims in later phases
    img_N.jpg      - official product images from the shop (downscaled to max 1600 px)

Works with any page exposing schema.org Product JSON-LD (Magento, Shopify, WooCommerce...).
The `data-test` selectors for short/long descriptions are optional site-specific extras.
Pages WITHOUT JSON-LD (e.g. small CMS shops) fall back to plain HTML: description from a common
product-description container, packshots from the product gallery (or og:image), price from a
"Price/Preis/Cijena: 9.99 €" label (€, $ or £). Everything is still verbatim page content.
"""
from __future__ import annotations

import io
import json
import re
import sys
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import urljoin, urlparse

import httpx
from bs4 import BeautifulSoup
from PIL import Image, UnidentifiedImageError

UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130 Safari/537.36"


def _is_product(node: object) -> bool:
    if not isinstance(node, dict):
        return False
    t = node.get("@type")
    return t == "Product" or (isinstance(t, list) and "Product" in t)


def _ld_nodes(data: object) -> list:
    """Flatten a JSON-LD document (object, list, or @graph container) into a list of nodes."""
    if isinstance(data, list):
        return [n for item in data for n in _ld_nodes(item)]
    if isinstance(data, dict):
        return _ld_nodes(data["@graph"]) if "@graph" in data else [data]
    return []


def find_product_ld(soup: BeautifulSoup) -> dict:
    for tag in soup.find_all("script", type="application/ld+json"):
        try:
            data = json.loads(tag.string or "")
        except json.JSONDecodeError:
            continue
        for node in _ld_nodes(data):
            if _is_product(node):
                return node
    return {}


def ld_offers(ld: dict) -> list[dict]:
    """schema.org `offers` may be one Offer, a list of Offers, or an AggregateOffer with nested offers."""
    offers = ld.get("offers") or []
    out: list[dict] = []
    for o in offers if isinstance(offers, list) else [offers]:
        if not isinstance(o, dict):
            continue
        nested = o.get("offers")
        if nested:
            out += [n for n in (nested if isinstance(nested, list) else [nested]) if isinstance(n, dict)]
        elif o.get("price") is not None:
            out.append(o)
        elif o.get("lowPrice") is not None:  # AggregateOffer without individual offers
            out.append({**o, "price": o["lowPrice"]})
    return out


def ld_brand(ld: dict) -> str | None:
    b = ld.get("brand")
    if isinstance(b, list):
        b = b[0] if b else None
    return b.get("name") if isinstance(b, dict) else b


def ld_images(ld: dict) -> list[str]:
    """schema.org `image` may be a URL, a list of URLs, or ImageObject dicts."""
    imgs = ld.get("image") or []
    out = []
    for im in imgs if isinstance(imgs, list) else [imgs]:
        url = (im.get("url") or im.get("contentUrl")) if isinstance(im, dict) else im
        if isinstance(url, str) and url:
            out.append(url)
    return out


def to_price(v: object) -> float | None:
    try:
        return float(str(v).replace(",", "."))
    except (TypeError, ValueError):
        return None


READ_MORE = ["Pročitaj više", "Read more", "Weiterlesen"]  # "read more" toggles left in description text


def text_of(soup: BeautifulSoup, selector: str, limit: int = 6000) -> str:
    el = soup.select_one(selector)
    if not el:
        return ""
    txt = el.get_text(" ", strip=True)
    txt = re.sub(r"\s+([.,;:%])", r"\1", txt)
    for label in READ_MORE:
        txt = txt.replace(f" {label}", "")
    return txt[:limit]


def tables_of(soup: BeautifulSoup) -> list[list[list[str]]]:
    out = []
    for t in soup.find_all("table"):
        rows = []
        for tr in t.find_all("tr"):
            cells = [c.get_text(" ", strip=True) for c in tr.find_all(["th", "td"])]
            # some shops duplicate the label cell for mobile; drop exact duplicates in a row
            dedup = []
            for c in cells:
                if not dedup or dedup[-1] != c:
                    dedup.append(c)
            if any(dedup):
                rows.append(dedup)
        if rows:
            out.append(rows)
    return out


# HTML fallback (no JSON-LD): first selector that matches wins
DESC_SELECTORS = [".product-description", "#description", "[itemprop='description']",
                  ".product-info", ".product-details", ".content-inner", "main article", "article"]
GALLERY_SELECTORS = [".product-image-wrapper img", ".product-gallery img", ".woocommerce-product-gallery img",
                     "[itemprop='image']"]
PRICE_RE = re.compile(r"(?:Cijena|Price|Preis)\s*:?\s*(?P<pre>[€$£])?\s*(?P<amount>\d+(?:[.,]\d{1,2})?)\s*"
                      r"(?P<post>€|\$|£|EUR|USD|GBP)?", re.IGNORECASE)
CURRENCY = {"€": "EUR", "$": "USD", "£": "GBP"}


def html_fallback(soup: BeautifulSoup, url: str) -> tuple[str, list[str], list[dict]]:
    """Description, image URLs and offers for pages without schema.org Product data."""
    desc = next((t for t in (text_of(soup, sel) for sel in DESC_SELECTORS) if t), "")
    images: list[str] = []
    for sel in GALLERY_SELECTORS:
        for img in soup.select(sel):
            src = img.get("data-src") or img.get("src") or img.get("content")
            if src and not src.startswith("data:"):
                full = urljoin(url, src)
                if full not in images:
                    images.append(full)
        if images:
            break
    og = soup.find("meta", property="og:image")
    if not images and og and og.get("content"):
        images.append(urljoin(url, og["content"]))
    offers = []
    m = PRICE_RE.search(desc) or PRICE_RE.search(soup.get_text(" "))
    if m and (m["pre"] or m["post"]):  # a bare number after "Price" is too ambiguous to trust
        cur = (m["pre"] or m["post"]).upper()
        offers.append({"name": None, "price": float(m["amount"].replace(",", ".")),
                       "priceCurrency": CURRENCY.get(cur, cur), "availability": ""})
    return desc, images, offers


MAX_PX = 1600  # shop images can be 4000 px; slides never need more than ~1000 px


def save_image(data: bytes, dest: Path) -> None:
    """Save a downloaded image as JPEG, downscaled to MAX_PX (keeps the repo and the slides light)."""
    im = Image.open(io.BytesIO(data))
    if im.mode in ("RGBA", "LA", "P"):  # transparent PNG packshot -> flatten onto white, not black
        im = im.convert("RGBA")
        bg = Image.new("RGB", im.size, "white")
        bg.paste(im, mask=im.split()[-1])
        im = bg
    im = im.convert("RGB")
    im.thumbnail((MAX_PX, MAX_PX), Image.LANCZOS)
    im.save(dest, quality=90, optimize=True, progressive=True)


def fetch(brand_dir: Path, url: str, client: httpx.Client) -> Path:
    parsed = urlparse(url)
    slug = Path(parsed.path).stem or parsed.netloc.replace(".", "-")  # site root -> domain name
    out = brand_dir / "products" / slug
    out.mkdir(parents=True, exist_ok=True)

    r = client.get(url)
    r.raise_for_status()
    soup = BeautifulSoup(r.text, "html.parser")
    ld = find_product_ld(soup)
    fb_desc, fb_images, fb_offers = ("", [], []) if ld else html_fallback(soup, url)

    offer_list = ld_offers(ld) if ld else fb_offers
    product = {
        "url": url,
        "fetched_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "name": ld.get("name") or text_of(soup, "h1"),
        "brand": ld_brand(ld),
        "category": ld.get("category"),
        "ld_description": ld.get("description"),
        "short_description": text_of(soup, "[data-test='pdp-product-description-short']"),
        "long_description": text_of(soup, "[data-test='pdp-product-description-long']")
        or text_of(soup, "#description") or fb_desc,
        "tables": tables_of(soup),
        "offers": [
            {
                "variant": o.get("name"),
                "price": to_price(o.get("price")),
                "currency": o.get("priceCurrency"),
                "gtin13": o.get("gtin13"),
                "availability": (o.get("availability") or "").rsplit("/", 1)[-1],
            }
            for o in offer_list
        ],
        "images": [],
    }

    for i, img_url in enumerate((ld_images(ld) or fb_images)[:6], 1):
        img_url = urljoin(url, img_url)
        dest = out / f"img_{i}.jpg"
        if not dest.exists():
            try:
                ir = client.get(img_url)
                ir.raise_for_status()
                save_image(ir.content, dest)
            except (httpx.HTTPError, UnidentifiedImageError, OSError) as e:
                print(f"[skip] image {img_url}: {e}")
                continue
        product["images"].append({"file": dest.name, "source": img_url})

    (out / "product.json").write_text(json.dumps(product, ensure_ascii=False, indent=2))
    (out / "facts.md").write_text(to_markdown(product))
    print(f"[ok] {product['name']} -> {out}")
    return out


def to_markdown(p: dict) -> str:
    lines = [
        f"# {p['name']}",
        "",
        f"- Source: {p['url']}",
        f"- Fetched: {p['fetched_at']}",
        f"- Category: {p['category']}",
        "",
        "## Short description (verbatim from shop)",
        p["short_description"] or p["ld_description"] or "-",
        "",
        "## Long description (verbatim from shop)",
        p["long_description"] or "-",
        "",
        "## Offers (price at fetch time)",
    ]
    for o in p["offers"]:
        lines.append(f"- {o['variant']}: {o['price']} {o['currency']} ({o['availability']})")
    for t in p["tables"]:
        lines += ["", "## Table"]
        lines += [" | ".join(r) for r in t]
    lines += ["", "## Images"] + [f"- {i['file']} <- {i['source']}" for i in p["images"]]
    return "\n".join(lines) + "\n"


def main() -> None:
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    brand_dir = Path(sys.argv[1])
    with httpx.Client(headers={"User-Agent": UA}, follow_redirects=True, timeout=30) as client:
        for url in sys.argv[2:]:
            fetch(brand_dir, url, client)


if __name__ == "__main__":
    main()
