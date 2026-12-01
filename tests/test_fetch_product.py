from __future__ import annotations

import json

import fetch_product as fp
import pytest
from bs4 import BeautifulSoup


def soup_with_ld(*docs) -> BeautifulSoup:
    scripts = "".join(f'<script type="application/ld+json">{json.dumps(d)}</script>' for d in docs)
    return BeautifulSoup(f"<html><head>{scripts}</head><body><h1>Name</h1></body></html>", "html.parser")


def test_finds_product_in_graph_list_and_typed_list():
    graph = {"@context": "https://schema.org", "@graph": [{"@type": "WebPage"}, {"@type": "Product", "name": "A"}]}
    assert fp.find_product_ld(soup_with_ld(graph))["name"] == "A"
    listed = [{"@type": "Organization"}, {"@type": "Product", "name": "B"}]
    assert fp.find_product_ld(soup_with_ld(listed))["name"] == "B"
    assert fp.find_product_ld(soup_with_ld({"@type": ["Product", "Thing"], "name": "C"}))["name"] == "C"


def test_ignores_broken_json_and_missing_product():
    s = BeautifulSoup('<script type="application/ld+json">{not json</script>'
                      '<script type="application/ld+json"></script>', "html.parser")
    assert fp.find_product_ld(s) == {}


def test_offer_shapes():
    assert fp.ld_offers({"offers": {"@type": "Offer", "price": "9.99"}}) == [{"@type": "Offer", "price": "9.99"}]
    assert len(fp.ld_offers({"offers": [{"price": 1}, {"price": 2}]})) == 2
    agg = {"offers": {"@type": "AggregateOffer", "offers": [{"price": 3}, {"price": 4}]}}
    assert [o["price"] for o in fp.ld_offers(agg)] == [3, 4]
    assert fp.ld_offers({"offers": {"@type": "AggregateOffer", "lowPrice": 5}})[0]["price"] == 5
    assert fp.ld_offers({}) == []


def test_brand_and_images():
    assert fp.ld_brand({"brand": "Acme"}) == "Acme"
    assert fp.ld_brand({"brand": {"@type": "Brand", "name": "Acme"}}) == "Acme"
    assert fp.ld_brand({}) is None
    assert fp.ld_images({"image": "a.jpg"}) == ["a.jpg"]
    assert fp.ld_images({"image": ["a.jpg", {"@type": "ImageObject", "url": "b.jpg"}]}) == ["a.jpg", "b.jpg"]


def test_to_price():
    assert fp.to_price("12,50") == 12.5
    assert fp.to_price(3) == 3.0
    assert fp.to_price(None) is None


def test_html_fallback_description_images_and_price():
    html = """<html><head><meta property="og:image" content="/og.jpg"></head><body>
      <div class="product-description">Organic fig jam. Cijena: 3,58 €</div></body></html>"""
    desc, images, offers = fp.html_fallback(BeautifulSoup(html, "html.parser"), "https://shop.example.com/p/fig/")
    assert desc.startswith("Organic fig jam")
    assert images == ["https://shop.example.com/og.jpg"]
    assert offers[0]["price"] == 3.58


def test_to_markdown_lists_offers_and_images():
    md = fp.to_markdown({"name": "X", "url": "u", "fetched_at": "t", "category": None, "short_description": "",
                         "ld_description": "short", "long_description": "", "tables": [[["a", "b"]]],
                         "offers": [{"variant": "1 kg", "price": 9.5, "currency": "EUR", "availability": "InStock"}],
                         "images": [{"file": "img_1.jpg", "source": "https://x/1.jpg"}]})
    assert "## Short description (verbatim from shop)\nshort" in md
    assert "- 1 kg: 9.5 EUR (InStock)" in md
    assert "a | b" in md and "- img_1.jpg <- https://x/1.jpg" in md


@pytest.mark.parametrize("text,price,currency", [
    ("Price: $12.50", 12.5, "USD"), ("Preis: 9,99 EUR", 9.99, "EUR"), ("Price £7", 7.0, "GBP"),
])
def test_html_fallback_currencies(text, price, currency):
    html = f'<div class="product-description">Nice. {text}</div>'
    _, _, offers = fp.html_fallback(BeautifulSoup(html, "html.parser"), "https://shop.example.com/x")
    assert (offers[0]["price"], offers[0]["priceCurrency"]) == (price, currency)


def test_html_fallback_ignores_price_without_currency():
    html = '<div class="product-description">Price: 42</div>'
    assert fp.html_fallback(BeautifulSoup(html, "html.parser"), "https://shop.example.com/x")[2] == []


def offline_client(pages: dict[str, str] | None = None):
    """An httpx client that serves the given URL -> HTML and fails everything else (no network)."""
    import httpx

    def handler(request):
        html = (pages or {}).get(str(request.url))
        return httpx.Response(200, text=html) if html else httpx.Response(404)
    return httpx.Client(transport=httpx.MockTransport(handler))


JS_SHELL = '<html lang="hr"><head><title>Shop</title><script src="/app.js"></script></head><body></body></html>'


def test_javascript_shell_is_detected(tmp_path):
    url = "https://shop.example.com/ski-helmet-123"
    with offline_client({url: JS_SHELL}) as client, pytest.raises(fp.JavaScriptPage):
        fp.fetch(tmp_path, url, client)
    assert not (tmp_path / "products").exists()  # nothing half-written


def make_saved_page(tmp_path, head_extra=""):
    from PIL import Image
    files = tmp_path / "Ski Helmet_files"
    files.mkdir()
    Image.new("RGB", (400, 300), "navy").save(files / "helmet 1.jpg")
    page = tmp_path / "Ski Helmet.html"
    page.write_text(f"""<html><head>{head_extra}</head><body><nav>Menu Sale</nav>
      <main><h1>Ski Helmet Pro</h1><div class="product-gallery"><img src="./Ski%20Helmet_files/helmet%201.jpg"></div>
      <p>The visor lets you wear prescription glasses. Price: 189,99 €</p></main>
      <footer>Imprint</footer></body></html>""")
    return page


def test_saved_page_with_canonical_url(tmp_path):
    page = make_saved_page(tmp_path, '<link rel="canonical" href="https://shop.example.com/ski-helmet-123">')
    brand = tmp_path / "brand"
    with offline_client() as client:
        out = fp.fetch(brand, str(page), client)
    assert out.name == "ski-helmet-123"
    product = json.loads((out / "product.json").read_text())
    assert product["url"] == "https://shop.example.com/ski-helmet-123"
    assert product["fetched_from"] == "saved page Ski Helmet.html"
    assert product["name"] == "Ski Helmet Pro"
    assert product["offers"][0]["price"] == 189.99
    assert (out / "img_1.jpg").exists() and product["images"][0]["file"] == "img_1.jpg"
    facts = (out / "facts.md").read_text()
    assert "The visor lets you wear prescription glasses." in facts
    assert "Menu" not in facts and "Imprint" not in facts  # navigation and footer are not facts


def test_saved_page_url_from_argument_or_error(tmp_path):
    page = make_saved_page(tmp_path)
    with offline_client() as client:
        with pytest.raises(ValueError, match="no product URL"):
            fp.fetch(tmp_path / "b", str(page), client)
        out = fp.fetch(tmp_path / "b", f"{page}=https://shop.example.com/helmet-9", client)
    assert out.name == "helmet-9"


def test_chrome_saved_from_comment():
    html = "<!-- saved from url=(0040)https://shop.example.com/p/jacket-77 -->\n<html></html>"
    assert fp.saved_page_url(html, BeautifulSoup(html, "html.parser")) == "https://shop.example.com/p/jacket-77"
