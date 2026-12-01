#!/usr/bin/env python3
"""Fetch verified product facts + official packshots from a webshop product page.

Usage:
    python tools/fetch_product.py <brand_dir> <product_url> [<product_url> ...]
    python tools/fetch_product.py <brand_dir> <saved_page.html>[=<product_url>] [...]

A saved page is one the user saved from the browser with Ctrl+S → "Web Page, complete". Use it for shops
whose pages are built by JavaScript (the live HTML is then an empty shell, and this tool says so). The
product URL is read from the saved page (canonical link, og:url or the browser's "saved from" note);
add "=<product_url>" if it can't be found. Images are taken from the page's "_files" folder.

Writes, per product, to <brand_dir>/products/<slug>/:
    product.json   - name, url, fetched_at, short/long description, spec tables,
                     offers (variant, price, currency, GTIN), image URLs
    facts.md       - the same, human-readable; this is the ONLY allowed source of
                     product claims in later phases
    img_N.jpg      - official product images from the shop (downscaled to max 1600 px)

Works with any page exposing schema.org Product JSON-LD (Magento, Shopify, WooCommerce...).
The `data-test` selectors for short/long descriptions are optional site-specific extras.
Pages WITHOUT JSON-LD (e.g. small CMS shops) fall back to plain HTML: description from a common
product-description container (or else the page's main text), packshots from the product gallery
(or og:image), price from a "Price/Preis/Cijena: 9.99 €" label (€, $ or £). Everything is still verbatim
page content.
"""
from __future__ import annotations

import io
import json
import re
import sys
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import unquote, urljoin, urlparse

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


NOISE_TAGS = ["script", "style", "noscript", "svg", "nav", "header", "footer", "form", "button", "iframe"]


def page_text(soup: BeautifulSoup, limit: int = 6000) -> str:
    """The page's main visible text (last-resort description), without menus, scripts and footers."""
    root = BeautifulSoup(str(soup.select_one("main") or soup.body or soup), "html.parser")
    for tag in root.find_all(NOISE_TAGS):
        tag.decompose()
    return re.sub(r"\s+", " ", root.get_text(" ", strip=True))[:limit]


def html_fallback(soup: BeautifulSoup, url: str) -> tuple[str, list[str], list[dict]]:
    """Description, image URLs and offers for pages without schema.org Product data."""
    desc = next((t for t in (text_of(soup, sel) for sel in DESC_SELECTORS) if t), "") or page_text(soup)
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


class JavaScriptPage(Exception):
    """The live HTML has no product content: the shop builds the page in the browser."""


SAVED_FROM_RE = re.compile(r"<!--\s*saved from url=\(\d+\)(\S+?)\s*-->", re.IGNORECASE)


def saved_page_url(html: str, soup: BeautifulSoup) -> str | None:
    """The product URL of a page saved from a browser: canonical link, og:url, or Chrome's "saved from" note."""
    link = soup.find("link", rel="canonical")
    og = soup.find("meta", property="og:url")
    m = SAVED_FROM_RE.search(html[:2000])
    for cand in (link and link.get("href"), og and og.get("content"), m and m.group(1)):
        if cand and cand.startswith("http"):
            return cand
    return None


def has_product_content(soup: BeautifulSoup, ld: dict) -> bool:
    return bool(ld or text_of(soup, "h1") or any(text_of(soup, sel) for sel in DESC_SELECTORS))


def parse_source(arg: str) -> tuple[Path | None, str | None]:
    """'<url>' -> (None, url);  '<file.html>[=<url>]' -> (path, url or None)."""
    if arg.startswith(("http://", "https://")):
        return None, arg
    path, _, url = arg.partition("=")
    return Path(path), url or None


def load_image(src: str, page_url: str, saved: Path | None, client: httpx.Client) -> tuple[bytes, str]:
    """Image bytes + a source label: from the saved page's _files folder when possible, else from the web."""
    if saved is not None and not src.startswith(("http://", "https://", "//")):
        local = (saved.parent / unquote(src.split("?")[0])).resolve()
        return local.read_bytes(), f"{saved.name}: {src}"
    full = urljoin(page_url, src)
    r = client.get(full)
    r.raise_for_status()
    return r.content, full


def fetch(brand_dir: Path, source: str, client: httpx.Client) -> Path:
    saved, url = parse_source(source)
    if saved is not None:
        html = saved.read_text(encoding="utf-8", errors="replace")
        soup = BeautifulSoup(html, "html.parser")
        url = url or saved_page_url(html, soup)
        if not url:
            raise ValueError(f"{saved}: no product URL found in the saved page; run it as {saved}=<product_url>")
    else:
        r = client.get(url)
        r.raise_for_status()
        soup = BeautifulSoup(r.text, "html.parser")

    ld = find_product_ld(soup)
    if saved is None and not has_product_content(soup, ld):
        raise JavaScriptPage(url)
    parsed = urlparse(url)
    slug = Path(parsed.path).stem or parsed.netloc.replace(".", "-")  # site root -> domain name
    out = brand_dir / "products" / slug
    out.mkdir(parents=True, exist_ok=True)
    # saved pages keep their image paths relative, so they are read from the local "_files" folder
    fb_desc, fb_images, fb_offers = ("", [], []) if ld else html_fallback(soup, "" if saved else url)

    offer_list = ld_offers(ld) if ld else fb_offers
    product = {
        "url": url,
        "fetched_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "fetched_from": f"saved page {saved.name}" if saved is not None else "live page",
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

    for i, img_src in enumerate((ld_images(ld) or fb_images)[:6], 1):
        dest = out / f"img_{i}.jpg"
        label = img_src
        if not dest.exists():
            try:
                data, label = load_image(img_src, url, saved, client)
                save_image(data, dest)
            except (httpx.HTTPError, UnidentifiedImageError, OSError) as e:
                print(f"[skip] image {img_src}: {e}")
                continue
        product["images"].append({"file": dest.name, "source": label})

    (out / "product.json").write_text(json.dumps(product, ensure_ascii=False, indent=2))
    (out / "facts.md").write_text(to_markdown(product))
    print(f"[ok] {product['name']} -> {out}")
    return out


def to_markdown(p: dict) -> str:
    lines = [
        f"# {p['name']}",
        "",
        f"- Source: {p['url']}",
        f"- Fetched: {p['fetched_at']} ({p.get('fetched_from', 'live page')})",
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
    failed = False
    with httpx.Client(headers={"User-Agent": UA}, follow_redirects=True, timeout=30) as client:
        for source in sys.argv[2:]:
            try:
                fetch(brand_dir, source, client)
            except JavaScriptPage as e:
                failed = True
                print(f"[js] {e}: the page has no product content in its HTML (the shop builds it with "
                      "JavaScript). Open it in a browser, wait until it has loaded, save it with Ctrl+S → "
                      "'Web Page, complete', then run:\n"
                      f"     fetch_product.py {brand_dir} <saved_page.html>={e}")
            except (ValueError, OSError, httpx.HTTPError) as e:
                failed = True
                print(f"[error] {source}: {e}")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
