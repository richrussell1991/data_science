"""
Billa.cz scraper (shop.billa.cz online shop).

Billa renders product cards in HTML. We parse the product name and price
from product card elements, with a CSS-selector cascade to handle minor
markup changes.
"""
import re
import json
from typing import List, Dict, Any, Optional
from bs4 import BeautifulSoup
from .base import BaseScraper


CATEGORY_PATHS: List[tuple] = [
    ("/mlecne-vyrobky-a-vejce", "Dairy & Eggs"),
    ("/maso-a-ryby", "Meat & Fish"),
    ("/ovoce-a-zelenina", "Fruits & Vegetables"),
    ("/pecivo-a-cukrarenske", "Bread & Bakery"),
    ("/napoje", "Beverages"),
]


class BillaScraper(BaseScraper):
    NAME = "Billa.cz"
    BASE_URL = "https://shop.billa.cz"

    def scrape(self) -> List[Dict[str, Any]]:
        records: List[Dict[str, Any]] = []
        for path, category in CATEGORY_PATHS:
            try:
                batch = self._scrape_category(path, category)
                records.extend(batch)
                print(f"  {self.NAME}: {category} — {len(batch)} products")
            except Exception as exc:
                print(f"  {self.NAME}: {category} failed — {exc}")
        return records

    def _scrape_category(self, path: str, category: str) -> List[Dict[str, Any]]:
        resp = self.get(f"{self.BASE_URL}{path}")
        soup = BeautifulSoup(resp.text, "lxml")

        # Try JSON-LD first
        records = _parse_jsonld(soup, category, self)
        if records:
            return records

        # Fallback: product card HTML
        cards = soup.find_all(
            ["div", "article", "li"],
            class_=re.compile(r"product.?card|tile|item.?product|product.?item", re.I),
        )
        for card in cards[:30]:
            rec = _parse_card(card, category, self)
            if rec:
                records.append(rec)
        return records


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _parse_jsonld(soup: BeautifulSoup, category: str, scraper: BillaScraper) -> List[Dict[str, Any]]:
    records: List[Dict[str, Any]] = []
    for script in soup.find_all("script", type="application/ld+json"):
        try:
            data = json.loads(script.string or "")
        except (json.JSONDecodeError, TypeError):
            continue
        items = data if isinstance(data, list) else [data]
        for item in items:
            if item.get("@type") != "Product":
                continue
            name = item.get("name", "").strip()
            offers = item.get("offers") or {}
            if isinstance(offers, list):
                offers = offers[0] if offers else {}
            try:
                price = float(offers.get("price", 0))
            except (TypeError, ValueError):
                continue
            if name and price > 0:
                pid = str(item.get("sku") or scraper.slug_id(name))
                records.append(scraper.make_record(pid, name, price, category))
    return records


def _parse_card(card, category: str, scraper: BillaScraper) -> Optional[Dict[str, Any]]:
    name_el = card.find(class_=re.compile(r"name|title|description|heading", re.I))
    price_el = card.find(class_=re.compile(r"price|cost|amount", re.I))
    if not name_el or not price_el:
        return None
    name = name_el.get_text(strip=True)
    price = _extract_price(price_el.get_text())
    if name and price:
        return scraper.make_record(scraper.slug_id(name), name, price, category)
    return None


def _extract_price(text: str) -> Optional[float]:
    nums = re.findall(r"[\d]+[,.]?[\d]*", text.replace("\xa0", ""))
    for n in nums:
        try:
            val = float(n.replace(",", "."))
            if 0 < val < 10_000:
                return val
        except ValueError:
            continue
    return None
