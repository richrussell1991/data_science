"""
Reusable HTML scraper base: tries JSON-LD Product markup first,
falls back to CSS-selected product tiles. Subclass and set NAME,
BASE_URL, CATEGORY_PATHS, and optionally MAX_PRICE.
"""
import re
import json
from typing import List, Dict, Any, Optional
from bs4 import BeautifulSoup
from .base import BaseScraper


class GenericStoreScraper(BaseScraper):
    CATEGORY_PATHS: List[tuple] = []
    MAX_PRICE: float = 10_000  # upper sanity bound (CZK); override in PLN stores

    def scrape(self) -> List[Dict[str, Any]]:
        records: List[Dict[str, Any]] = []
        for path, category in self.CATEGORY_PATHS:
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
            records = self._parse_tiles(soup, category)
        return records

    def _parse_jsonld(self, soup: BeautifulSoup, category: str) -> List[Dict[str, Any]]:
        records: List[Dict[str, Any]] = []
        for script in soup.find_all("script", type="application/ld+json"):
            try:
                data = json.loads(script.string or "")
            except (json.JSONDecodeError, TypeError):
                continue
            items: list = []
            if isinstance(data, list):
                items = data
            elif isinstance(data, dict):
                if data.get("@type") == "Product":
                    items = [data]
                else:
                    items = [el.get("item", {}) for el in data.get("itemListElement", [])]
            for item in items:
                if item.get("@type") != "Product":
                    continue
                name = item.get("name", "").strip()
                pid = str(item.get("sku") or item.get("productID") or self.slug_id(name))
                offers = item.get("offers") or {}
                if isinstance(offers, list):
                    offers = offers[0] if offers else {}
                try:
                    price = float(offers.get("price", 0))
                except (TypeError, ValueError):
                    continue
                if name and 0 < price < self.MAX_PRICE:
                    records.append(self.make_record(pid, name, price, category))
        return records

    def _parse_tiles(self, soup: BeautifulSoup, category: str) -> List[Dict[str, Any]]:
        tiles = soup.find_all(
            ["div", "article", "li"],
            class_=re.compile(r"product|tile|offer|card|item", re.I),
        )
        records: List[Dict[str, Any]] = []
        for tile in tiles[:25]:
            name_el = tile.find(class_=re.compile(r"name|title|heading|label", re.I))
            price_el = tile.find(class_=re.compile(r"price|cost|amount", re.I))
            if not name_el or not price_el:
                continue
            name = name_el.get_text(strip=True)
            price = self._extract_price(price_el.get_text())
            if name and price:
                records.append(self.make_record(self.slug_id(name), name, price, category))
        return records

    def _extract_price(self, text: str) -> Optional[float]:
        nums = re.findall(r"[\d]+[,.]?[\d]*", text.replace("\xa0", ""))
        for n in nums:
            try:
                val = float(n.replace(",", "."))
                if 0 < val < self.MAX_PRICE:
                    return val
            except ValueError:
                continue
        return None
