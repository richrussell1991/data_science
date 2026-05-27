#!/usr/bin/env python3
"""
Polish Grocery Price Tracker
==============================
Scrapes grocery prices from Polish supermarkets (Biedronka, Frisco, Kaufland),
stores them in SQLite, and generates an HTML report with DoD/WoW/MoM/YoY metrics.

Usage:
  python main.py --seed                     # populate DB with 400 days of demo data
  python main.py --scrape                   # scrape live prices
  python main.py --report                   # generate report.html
  python main.py --seed --report            # seed + report in one step
  python main.py --scrape --report --output out.html
"""
import argparse
import math
import random
import hashlib
from datetime import datetime, timedelta
from typing import List, Dict, Any

from database import Database
from scrapers import FriscoScraper, BiedronkaScraper, KauflandScraper, LidlScraper, AuchanScraper, CarrefourScraper
from metrics import calculate_metrics, get_store_summary, calculate_price_index, calculate_basket_cost
from report import generate_report


# ---------------------------------------------------------------------------
# Demo product catalogue — realistic Polish grocery basket, prices in PLN
# ---------------------------------------------------------------------------

DEMO_PRODUCTS: List[tuple] = [
    # (name, category, unit, base_price_PLN, store)
    # --- Biedronka ---
    ("Mleko UHT 3.2% 1L",              "Dairy & Eggs",        "1 l",    3.49, "Biedronka.pl"),
    ("Jajka L 10szt",                  "Dairy & Eggs",        "10 szt", 9.99, "Biedronka.pl"),
    ("Masło 82% 200g",                 "Dairy & Eggs",        "200 g",  7.49, "Biedronka.pl"),
    ("Jogurt naturalny 400g",          "Dairy & Eggs",        "400 g",  3.99, "Biedronka.pl"),
    ("Pierś z kurczaka 500g",          "Meat & Fish",         "500 g", 14.99, "Biedronka.pl"),
    ("Łosoś filet 300g",               "Meat & Fish",         "300 g", 22.99, "Biedronka.pl"),
    ("Banany 1kg",                     "Fruits & Vegetables", "1 kg",   3.99, "Biedronka.pl"),
    ("Pomidory malinowe 500g",         "Fruits & Vegetables", "500 g",  7.99, "Biedronka.pl"),
    ("Bułka kajzerka",                 "Bread & Bakery",      "szt",    0.69, "Biedronka.pl"),
    ("Chleb żytni 500g",               "Bread & Bakery",      "500 g",  5.49, "Biedronka.pl"),
    ("Coca-Cola 2L",                   "Beverages",           "2 l",    7.99, "Biedronka.pl"),
    ("Woda Żywiec 1.5L",               "Beverages",           "1.5 l",  2.49, "Biedronka.pl"),
    # --- Frisco.pl ---
    ("Mleko świeże 3.2% 1L",           "Dairy & Eggs",        "1 l",    3.99, "Frisco.pl"),
    ("Jajka L 10szt ekologiczne",      "Dairy & Eggs",        "10 szt",14.99, "Frisco.pl"),
    ("Masło extra 82% 200g",           "Dairy & Eggs",        "200 g",  8.49, "Frisco.pl"),
    ("Jogurt grecki 400g",             "Dairy & Eggs",        "400 g",  5.99, "Frisco.pl"),
    ("Filet z kurczaka bio 500g",      "Meat & Fish",         "500 g", 18.99, "Frisco.pl"),
    ("Łosoś norweski 300g",            "Meat & Fish",         "300 g", 26.99, "Frisco.pl"),
    ("Banany Chiquita 1kg",            "Fruits & Vegetables", "1 kg",   4.99, "Frisco.pl"),
    ("Truskawki 500g",                 "Fruits & Vegetables", "500 g",  9.99, "Frisco.pl"),
    ("Bagietka pszenna 250g",          "Bread & Bakery",      "250 g",  4.99, "Frisco.pl"),
    ("Chleb razowy 500g",              "Bread & Bakery",      "500 g",  6.99, "Frisco.pl"),
    ("Sprite 2L",                      "Beverages",           "2 l",    7.49, "Frisco.pl"),
    ("Sok pomarańczowy NFC 1L",        "Beverages",           "1 l",    8.99, "Frisco.pl"),
    # --- Kaufland.pl ---
    ("Mleko świeże 2% 1L",             "Dairy & Eggs",        "1 l",    3.29, "Kaufland.pl"),
    ("Jajka M 10szt",                  "Dairy & Eggs",        "10 szt", 8.99, "Kaufland.pl"),
    ("Śmietana 30% 200ml",             "Dairy & Eggs",        "200 ml", 4.49, "Kaufland.pl"),
    ("Karkówka wieprzowa 500g",        "Meat & Fish",         "500 g", 16.99, "Kaufland.pl"),
    ("Udka z kurczaka 1kg",            "Meat & Fish",         "1 kg",  17.99, "Kaufland.pl"),
    ("Jabłka Golden 1kg",              "Fruits & Vegetables", "1 kg",   4.99, "Kaufland.pl"),
    ("Ogórek sałatkowy",               "Fruits & Vegetables", "szt",    2.49, "Kaufland.pl"),
    ("Bułka sezamowa",                 "Bread & Bakery",      "szt",    1.99, "Kaufland.pl"),
    ("Croissant maślany",              "Bread & Bakery",      "szt",    3.49, "Kaufland.pl"),
    ("Pepsi 2L",                       "Beverages",           "2 l",    6.99, "Kaufland.pl"),
    ("Sok jabłkowy 1L",                "Beverages",           "1 l",    5.99, "Kaufland.pl"),
    # --- Lidl.pl ---
    ("Mleko UHT 1L",               "Dairy & Eggs",        "1 l",    3.19, "Lidl.pl"),
    ("Jajka M 10szt",              "Dairy & Eggs",        "10 szt", 8.49, "Lidl.pl"),
    ("Masło 200g",                 "Dairy & Eggs",        "200 g",  6.99, "Lidl.pl"),
    ("Jogurt naturalny 400g",      "Dairy & Eggs",        "400 g",  3.49, "Lidl.pl"),
    ("Pierś z kurczaka 500g",      "Meat & Fish",         "500 g", 13.99, "Lidl.pl"),
    ("Polędwica łososia 300g",     "Meat & Fish",         "300 g", 21.99, "Lidl.pl"),
    ("Banany 1kg",                 "Fruits & Vegetables", "1 kg",   3.49, "Lidl.pl"),
    ("Ziemniaki 1kg",              "Fruits & Vegetables", "1 kg",   4.49, "Lidl.pl"),
    ("Chleb 500g",                 "Bread & Bakery",      "500 g",  4.99, "Lidl.pl"),
    ("Woda 1.5L",                  "Beverages",           "1.5 l",  1.99, "Lidl.pl"),
    ("Sok jabłkowy 1L",            "Beverages",           "1 l",    4.49, "Lidl.pl"),
    # --- Auchan.pl ---
    ("Mleko świeże 1L",            "Dairy & Eggs",        "1 l",    3.79, "Auchan.pl"),
    ("Jajka L 10szt",              "Dairy & Eggs",        "10 szt",10.99, "Auchan.pl"),
    ("Masło extra 200g",           "Dairy & Eggs",        "200 g",  8.29, "Auchan.pl"),
    ("Śmietana 18% 400ml",         "Dairy & Eggs",        "400 ml", 5.49, "Auchan.pl"),
    ("Łosoś filet 300g",           "Meat & Fish",         "300 g", 24.99, "Auchan.pl"),
    ("Wołowina mielona 500g",      "Meat & Fish",         "500 g", 19.99, "Auchan.pl"),
    ("Jabłka 1kg",                 "Fruits & Vegetables", "1 kg",   5.49, "Auchan.pl"),
    ("Papryka czerwona",           "Fruits & Vegetables", "szt",    3.49, "Auchan.pl"),
    ("Bagietka 250g",              "Bread & Bakery",      "250 g",  4.49, "Auchan.pl"),
    ("Woda 1.5L",                  "Beverages",           "1.5 l",  2.29, "Auchan.pl"),
    ("Sok pomarańczowy 1L",        "Beverages",           "1 l",    7.99, "Auchan.pl"),
    # --- Carrefour.pl ---
    ("Mleko 1L",                   "Dairy & Eggs",        "1 l",    3.59, "Carrefour.pl"),
    ("Jajka L 10szt",              "Dairy & Eggs",        "10 szt",10.49, "Carrefour.pl"),
    ("Ser żółty 100g",             "Dairy & Eggs",        "100 g",  4.49, "Carrefour.pl"),
    ("Jogurt grecki 150g",         "Dairy & Eggs",        "150 g",  3.99, "Carrefour.pl"),
    ("Kurczak cały 1kg",           "Meat & Fish",         "1 kg",  12.99, "Carrefour.pl"),
    ("Schab wieprzowy 500g",       "Meat & Fish",         "500 g", 17.49, "Carrefour.pl"),
    ("Banany 1kg",                 "Fruits & Vegetables", "1 kg",   4.49, "Carrefour.pl"),
    ("Pomidory 500g",              "Fruits & Vegetables", "500 g",  6.99, "Carrefour.pl"),
    ("Chleb 500g",                 "Bread & Bakery",      "500 g",  5.99, "Carrefour.pl"),
    ("Pepsi 2L",                   "Beverages",           "2 l",    6.49, "Carrefour.pl"),
    ("Woda 1.5L",                  "Beverages",           "1.5 l",  2.19, "Carrefour.pl"),
]


def seed_demo_data(db: Database, days: int = 400):
    """Generate realistic price history with trend, seasonality, noise, and promotions."""
    random.seed(99)
    today = datetime.now().date()
    records: List[Dict[str, Any]] = []

    for name, category, unit, base_price, store in DEMO_PRODUCTS:
        pid = hashlib.md5(f"{store}:{name}".encode()).hexdigest()[:12]
        price = base_price

        for offset in range(days, -1, -1):
            date = today - timedelta(days=offset)

            # Inflation: higher for meat/dairy (~10% pa), lower for others (~6%)
            inflation_pa = 0.10 if category in ("Meat & Fish", "Dairy & Eggs") else 0.06
            price *= 1 + inflation_pa / 365

            # Seasonal variation (±6%)
            doy = date.timetuple().tm_yday
            seasonal = 1 + 0.06 * math.sin(2 * math.pi * doy / 365)

            # Random daily noise ±1%
            noise = random.gauss(1.0, 0.009)

            # Promotions (3% chance) / price hikes (1% chance)
            promo = 1.0
            r = random.random()
            if r < 0.03:
                promo = random.uniform(0.78, 0.93)
            elif r < 0.04:
                promo = random.uniform(1.05, 1.16)

            daily_price = max(0.10, price * seasonal * noise * promo)
            records.append(
                {
                    "store": store,
                    "product_id": pid,
                    "name": name,
                    "category": category,
                    "price": round(daily_price, 2),
                    "unit": unit,
                    "scraped_at": f"{date} 09:00:00",
                }
            )

    db.save_prices(records)
    n_stores = len({p[4] for p in DEMO_PRODUCTS})
    print(
        f"Seeded {len(records)} price records "
        f"({len(DEMO_PRODUCTS)} products × {days + 1} days across {n_stores} stores)"
    )


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

SCRAPER_MAP = {
    "frisco":    FriscoScraper,
    "biedronka": BiedronkaScraper,
    "kaufland":  KauflandScraper,
    "lidl":      LidlScraper,
    "auchan":    AuchanScraper,
    "carrefour": CarrefourScraper,
}


def main():
    parser = argparse.ArgumentParser(
        description="Polish Grocery Price Tracker",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    parser.add_argument("--seed",   action="store_true", help="Seed DB with 400 days of demo data")
    parser.add_argument("--scrape", action="store_true", help="Scrape live prices from Polish supermarkets")
    parser.add_argument("--report", action="store_true", help="Generate HTML report")
    parser.add_argument("--output", default="report.html", metavar="FILE",
                        help="HTML report output path (default: report.html)")
    parser.add_argument("--db", default="prices.db", metavar="FILE",
                        help="SQLite database path (default: prices.db)")
    parser.add_argument(
        "--stores", nargs="+",
        choices=list(SCRAPER_MAP),
        default=list(SCRAPER_MAP),
        help="Which stores to scrape (default: all)",
    )
    args = parser.parse_args()

    if not any([args.seed, args.scrape, args.report]):
        parser.print_help()
        return

    db = Database(args.db)

    if args.seed:
        print("Seeding demo data…")
        seed_demo_data(db)

    if args.scrape:
        print("Scraping live prices…")
        for store_key in args.stores:
            scraper = SCRAPER_MAP[store_key]()
            print(f"  → {scraper.NAME}")
            try:
                records = scraper.scrape()
                if records:
                    db.save_prices(records)
                    print(f"    Saved {len(records)} records")
                else:
                    print(f"    No records returned (scraper may be blocked)")
            except Exception as exc:
                print(f"    Failed: {exc}")

    if args.report:
        print("Calculating metrics…")
        df = db.get_dataframe()
        if df.empty:
            print("No data in database. Run --seed or --scrape first.")
            db.close()
            return
        metrics_df    = calculate_metrics(df)
        store_summary = get_store_summary(metrics_df)
        basket_df     = calculate_basket_cost(df)
        price_idx_df  = calculate_price_index(df)
        generate_report(df, metrics_df, store_summary, basket_df, price_idx_df, args.output)
        print(f"Open {args.output} in your browser to view the report.")

    db.close()


if __name__ == "__main__":
    main()
