"""
Kaufland.cz scraper.

Kaufland embeds JSON-LD Product markup on category pages. We try that first;
if it yields nothing we fall back to CSS-based HTML parsing of product tiles.
"""
import re
import json
from typing import List, Dict, Any, Optional
from bs4 import BeautifulSoup
from .base import BaseScraper


CATEGORY_PATHS: List[tuple] = [
    ("/products/mlecne-vyrobky-vejce/", "Dairy & Eggs"),
    ("/products/maso-ryby-lahudky/", "Meat & Fish"),
    ("/products/ovoce-zelenina/", "Fruits & Vegetables"),
    ("/products/pecivo/", "Bread & Bakery"),
    ("/products/napoje/", "Beverages"),
]


class KauflandScraper(BaseScraper):
    NAME = "Kaufland.cz"
    BASE_URL = "https://www.kaufland.cz"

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

        records = self._parse_jsonld(soup, category)
        if not records:
            records = self._parse_html_tiles(soup, category)
        return records

    # -- JSON-LD -----------------------------------------------------------

    def _parse_jsonld(self, soup: BeautifulSoup, category: str) -> List[Dict[str, Any]]:
        records: List[Dict[str, Any]] = []
        for script in soup.find_all("script", type="application/ld+json"):
            try:
                data = json.loads(script.string or "")
            except (json.JSONDecodeError, TypeError):
                continue

            items = []
            if isinstance(data, list):
                items = data
            elif isinstance(data, dict):
                if data.get("@type") == "Product":
                    items = [data]
                else:
                    items = [el.get("item", {}) for el in data.get("itemListElement", [])]

            for item in items:
                rec = self._parse_jsonld_product(item, category)
                if rec:
                    records.append(rec)
        return records

    def _parse_jsonld_product(self, item: dict, category: str) -> Optional[Dict[str, Any]]:
        if item.get("@type") != "Product":
            return None
        name = item.get("name", "").strip()
        pid = str(item.get("sku") or item.get("productID") or self.slug_id(name))
        offers = item.get("offers") or {}
        if isinstance(offers, list):
            offers = offers[0] if offers else {}
        try:
            price = float(offers.get("price", 0))
        except (TypeError, ValueError):
            return None
        if not name or price <= 0:
            return None
        return self.make_record(pid, name, price, category)

    # -- HTML fallback -----------------------------------------------------

    def _parse_html_tiles(self, soup: BeautifulSoup, category: str) -> List[Dict[str, Any]]:
        tiles = soup.find_all(
            ["div", "article", "li"],
            class_=re.compile(r"product|tile|offer", re.I),
        )
        records: List[Dict[str, Any]] = []
        for tile in tiles[:25]:
            name_el = tile.find(class_=re.compile(r"name|title", re.I))
            price_el = tile.find(class_=re.compile(r"price", re.I))
            if not name_el or not price_el:
                continue
            name = name_el.get_text(strip=True)
            price = _extract_price(price_el.get_text())
            if name and price:
                records.append(self.make_record(self.slug_id(name), name, price, category))
        return records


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
