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
