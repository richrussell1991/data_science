"""
Frisco.pl scraper — Poland's largest online grocery delivery service.

Frisco exposes a REST JSON API consumed by their SPA. We request products
per category using their v1 search endpoint. Multiple response key paths
are probed so the scraper survives minor API changes.
"""
from typing import List, Dict, Any, Optional
from .base import BaseScraper


CATEGORIES: Dict[str, str] = {
    "nabial-i-jajka":        "Dairy & Eggs",
    "mieso-i-ryby":          "Meat & Fish",
    "owoce-i-warzywa":       "Fruits & Vegetables",
    "pieczywo":              "Bread & Bakery",
    "napoje":                "Beverages",
}


class FriscoScraper(BaseScraper):
    NAME = "Frisco.pl"
    BASE_URL = "https://www.frisco.pl"
    API_HEADERS = {
        "Accept": "application/json, text/plain, */*",
        "X-Requested-With": "XMLHttpRequest",
        "Referer": "https://www.frisco.pl/",
    }

    def scrape(self) -> List[Dict[str, Any]]:
        records: List[Dict[str, Any]] = []
        for slug, cat_name in CATEGORIES.items():
            try:
                batch = self._scrape_category(slug, cat_name)
                records.extend(batch)
                print(f"  {self.NAME}: {cat_name} — {len(batch)} products")
            except Exception as exc:
                print(f"  {self.NAME}: {cat_name} failed — {exc}")
        return records

    def _scrape_category(self, slug: str, category: str) -> List[Dict[str, Any]]:
        # Frisco API v1 product search endpoint
        url = f"{self.BASE_URL}/api/v1/products/query"
        params = {
            "category": slug,
            "page": 0,
            "pageSize": 25,
            "sortBy": "popularity",
        }
        resp = self.session.get(
            url,
            params=params,
            headers={**self.HEADERS, **self.API_HEADERS},
            timeout=20,
        )
        resp.raise_for_status()
        data = resp.json()

        products = (
            data.get("products")
            or data.get("items")
            or data.get("data", {}).get("products")
            or data.get("data", {}).get("items")
            or []
        )

        records: List[Dict[str, Any]] = []
        for p in products:
            rec = self._parse_product(p, category)
            if rec:
                records.append(rec)
        return records

    def _parse_product(self, p: dict, category: str) -> Optional[Dict[str, Any]]:
        try:
            name: str = p.get("name", "").strip()
            pid: str = str(p.get("id") or p.get("productId") or "")

            price_raw = p.get("price") or p.get("currentPrice") or p.get("regularPrice")
            if isinstance(price_raw, dict):
                price = price_raw.get("amount") or price_raw.get("value")
            else:
                price = price_raw

            if price is None or not name:
                return None

            unit = (
                p.get("unit")
                or p.get("unitOfMeasure")
                or p.get("grammage", {}).get("unit", "")
                if isinstance(p.get("grammage"), dict) else ""
            )
            return self.make_record(pid or self.slug_id(name), name, float(price), category, unit or "")
        except (KeyError, TypeError, ValueError):
            return None
