"""
Biedronka.pl scraper — Poland's largest supermarket chain (~3 400 stores).

Biedronka's website lists weekly promotions and product categories. We scrape
category listing pages, trying JSON-LD first then HTML product cards.
"""
import re
import json
from typing import List, Dict, Any, Optional
from bs4 import BeautifulSoup
from .base import BaseScraper


CATEGORY_PATHS: List[tuple] = [
    ("/produkty/nabial-jajka/", "Dairy & Eggs"),
    ("/produkty/mieso-wedliny/", "Meat & Fish"),
    ("/produkty/owoce-warzywa/", "Fruits & Vegetables"),
    ("/produkty/pieczywo/", "Bread & Bakery"),
    ("/produkty/napoje/", "Beverages"),
]


class BiedronkaScraper(BaseScraper):
    NAME = "Biedronka.pl"
    BASE_URL = "https://www.biedronka.pl"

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
            records = self._parse_html_cards(soup, category)
        return records

    def _parse_jsonld(self, soup: BeautifulSoup, category: str) -> List[Dict[str, Any]]:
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
                    pid = str(item.get("sku") or self.slug_id(name))
                    records.append(self.make_record(pid, name, price, category))
        return records

    def _parse_html_cards(self, soup: BeautifulSoup, category: str) -> List[Dict[str, Any]]:
        cards = soup.find_all(
            ["div", "article", "li"],
            class_=re.compile(r"product|tile|card|item", re.I),
        )
        records: List[Dict[str, Any]] = []
        for card in cards[:30]:
            name_el = card.find(class_=re.compile(r"name|title|heading|label", re.I))
            price_el = card.find(class_=re.compile(r"price|cost|amount", re.I))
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
            if 0 < val < 1_000:
                return val
        except ValueError:
            continue
    return None
