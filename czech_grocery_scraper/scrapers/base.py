import time
import hashlib
import requests
from abc import ABC, abstractmethod
from datetime import datetime
from typing import List, Dict, Any


class BaseScraper(ABC):
    NAME = "base"
    BASE_URL = ""

    HEADERS = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/120.0.0.0 Safari/537.36"
        ),
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "cs-CZ,cs;q=0.9,en;q=0.8",
        "Accept-Encoding": "gzip, deflate, br",
    }

    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update(self.HEADERS)

    def get(self, url: str, **kwargs) -> requests.Response:
        time.sleep(1.5)
        resp = self.session.get(url, timeout=20, **kwargs)
        resp.raise_for_status()
        return resp

    @abstractmethod
    def scrape(self) -> List[Dict[str, Any]]:
        pass

    def make_record(
        self,
        product_id: str,
        name: str,
        price: float,
        category: str = "",
        unit: str = "",
    ) -> Dict[str, Any]:
        return {
            "store": self.NAME,
            "product_id": product_id,
            "name": name,
            "category": category,
            "price": round(price, 2),
            "unit": unit,
            "scraped_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        }

    @staticmethod
    def slug_id(text: str) -> str:
        return hashlib.md5(text.encode()).hexdigest()[:12]
