"""
Rohlik.cz scraper.

Rohlik exposes a REST JSON API used by their SPA. We request product listings
per category. The response shape has changed slightly over time; we probe both
known key paths so the scraper survives minor API drift.
"""
from typing import List, Dict, Any, Optional
from .base import BaseScraper


# category_id -> display name
CATEGORIES: Dict[str, str] = {
    "300101000": "Dairy & Eggs",
    "300102000": "Meat & Fish",
    "300103000": "Fruits & Vegetables",
    "300104000": "Bread & Bakery",
    "300105000": "Beverages",
}


class RohlikScraper(BaseScraper):
    NAME = "Rohlik.cz"
    BASE_URL = "https://www.rohlik.cz"
    API_HEADERS = {
        "Accept": "application/json, text/plain, */*",
        "X-Requested-With": "XMLHttpRequest",
        "Referer": "https://www.rohlik.cz/",
    }

    def scrape(self) -> List[Dict[str, Any]]:
        records: List[Dict[str, Any]] = []
        for cat_id, cat_name in CATEGORIES.items():
            try:
                batch = self._scrape_category(cat_id, cat_name)
                records.extend(batch)
                print(f"  {self.NAME}: {cat_name} — {len(batch)} products")
            except Exception as exc:
                print(f"  {self.NAME}: {cat_name} failed — {exc}")
        return records

    def _scrape_category(self, category_id: str, category_name: str) -> List[Dict[str, Any]]:
        url = f"{self.BASE_URL}/api/v1/categories/{category_id}/products"
        params = {
            "offset": 0,
            "limit": 25,
            "sortBy": "RANKING",
            "sortDirection": "DESC",
        }
        resp = self.session.get(
            url,
            params=params,
            headers={**self.HEADERS, **self.API_HEADERS},
            timeout=20,
        )
        resp.raise_for_status()
        data = resp.json()

        # Probe known response shapes
        products = (
            data.get("data", {}).get("products")
            or data.get("data", {}).get("items")
            or data.get("items")
            or data.get("products")
            or []
        )

        records: List[Dict[str, Any]] = []
        for p in products:
            record = self._parse_product(p, category_name)
            if record:
                records.append(record)
        return records

    def _parse_product(self, p: dict, category: str) -> Optional[Dict[str, Any]]:
        try:
            name: str = p.get("name", "").strip()
            pid: str = str(p.get("id", ""))

            price_data = p.get("price") or {}
            if isinstance(price_data, (int, float)):
                price = float(price_data)
            else:
                price = (
                    price_data.get("amount")
                    or price_data.get("full", {}).get("amount")
                    or price_data.get("value")
                )
                if price is None:
                    return None
                price = float(price)

            unit = p.get("unit") or p.get("unitOfMeasure") or p.get("packageInfo", {}).get("unit", "")
            if not name or price <= 0:
                return None

            return self.make_record(pid, name, price, category, unit)
        except (KeyError, TypeError, ValueError):
            return None
