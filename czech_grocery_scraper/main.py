#!/usr/bin/env python3
"""
Czech Grocery Price Tracker
============================
Scrapes grocery prices from Czech supermarkets (Rohlik, Kaufland, Billa),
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
from scrapers import RohlikScraper, KauflandScraper, BillaScraper
from metrics import calculate_metrics, get_store_summary
from report import generate_report


# ---------------------------------------------------------------------------
# Demo product catalogue (realistic Czech grocery basket)
# ---------------------------------------------------------------------------

DEMO_PRODUCTS: List[tuple] = [
    # (name, category, unit, base_price_CZK, store)
    # Rohlik
    ("Mléko plnotučné 1L",         "Dairy & Eggs",        "1 l",   28.90, "Rohlik.cz"),
    ("Vejce L 10ks",                "Dairy & Eggs",        "10 ks", 79.90, "Rohlik.cz"),
    ("Máslo 250g",                  "Dairy & Eggs",        "250 g", 59.90, "Rohlik.cz"),
    ("Jogurt bílý 150g",            "Dairy & Eggs",        "150 g", 14.90, "Rohlik.cz"),
    ("Kuřecí prsa 500g",            "Meat & Fish",         "500 g", 129.0, "Rohlik.cz"),
    ("Losos filé 300g",             "Meat & Fish",         "300 g", 149.0, "Rohlik.cz"),
    ("Banány 1kg",                  "Fruits & Vegetables", "1 kg",  29.90, "Rohlik.cz"),
    ("Rajčata cherry 250g",         "Fruits & Vegetables", "250 g", 39.90, "Rohlik.cz"),
    ("Rohlík tukový",               "Bread & Bakery",      "ks",     3.50, "Rohlik.cz"),
    ("Chleba kmínový 500g",         "Bread & Bakery",      "500 g", 42.90, "Rohlik.cz"),
    ("Coca-Cola 2L",                "Beverages",           "2 l",   49.90, "Rohlik.cz"),
    ("Minerální voda Mattoni 1.5L", "Beverages",           "1.5 l", 18.90, "Rohlik.cz"),
    # Kaufland
    ("Mléko plnotučné 1L",          "Dairy & Eggs",        "1 l",   24.90, "Kaufland.cz"),
    ("Vejce M 10ks",                "Dairy & Eggs",        "10 ks", 71.90, "Kaufland.cz"),
    ("Sýr Eidam 45% 100g",          "Dairy & Eggs",        "100 g", 22.90, "Kaufland.cz"),
    ("Vepřová krkovice 500g",       "Meat & Fish",         "500 g", 109.0, "Kaufland.cz"),
    ("Kuřecí stehna 1kg",           "Meat & Fish",         "1 kg",  119.0, "Kaufland.cz"),
    ("Jablka Golden 1kg",           "Fruits & Vegetables", "1 kg",  39.90, "Kaufland.cz"),
    ("Okurka salátová",             "Fruits & Vegetables", "ks",    19.90, "Kaufland.cz"),
    ("Bageta 250g",                 "Bread & Bakery",      "250 g", 28.90, "Kaufland.cz"),
    ("Croissant",                   "Bread & Bakery",      "ks",    12.90, "Kaufland.cz"),
    ("Pepsi 2L",                    "Beverages",           "2 l",   44.90, "Kaufland.cz"),
    ("Džus pomerančový 1L",         "Beverages",           "1 l",   59.90, "Kaufland.cz"),
    # Billa
    ("Mléko polotučné 1L",          "Dairy & Eggs",        "1 l",   26.90, "Billa.cz"),
    ("Vejce L 6ks",                 "Dairy & Eggs",        "6 ks",  52.90, "Billa.cz"),
    ("Smetana ke šlehání 250ml",    "Dairy & Eggs",        "250 ml",34.90, "Billa.cz"),
    ("Hovězí mleté 500g",           "Meat & Fish",         "500 g", 139.0, "Billa.cz"),
    ("Krevety vařené 200g",         "Meat & Fish",         "200 g", 129.0, "Billa.cz"),
    ("Pomeranče 1kg",               "Fruits & Vegetables", "1 kg",  49.90, "Billa.cz"),
    ("Paprika červená",             "Fruits & Vegetables", "ks",    16.90, "Billa.cz"),
    ("Housky 4ks",                  "Bread & Bakery",      "4 ks",  17.90, "Billa.cz"),
    ("Chléb celozrnný 500g",        "Bread & Bakery",      "500 g", 48.90, "Billa.cz"),
    ("Red Bull 250ml",              "Beverages",           "250 ml",44.90, "Billa.cz"),
    ("Voda Korunní 1.5L",           "Beverages",           "1.5 l", 15.90, "Billa.cz"),
]


def seed_demo_data(db: Database, days: int = 400):
    """Generate realistic price history with trend, seasonality, noise, and promotions."""
    random.seed(42)
    today = datetime.now().date()
    records: List[Dict[str, Any]] = []

    for name, category, unit, base_price, store in DEMO_PRODUCTS:
        pid = hashlib.md5(f"{store}:{name}".encode()).hexdigest()[:12]
        price = base_price

        for offset in range(days, -1, -1):
            date = today - timedelta(days=offset)

            # Slow inflation (+6–9% pa depending on category)
            inflation_pa = 0.09 if category in ("Meat & Fish", "Dairy & Eggs") else 0.06
            price *= 1 + inflation_pa / 365

            # Seasonal variation (±5%)
            doy = date.timetuple().tm_yday
            seasonal = 1 + 0.05 * math.sin(2 * math.pi * doy / 365)

            # Random daily noise ±1%
            noise = random.gauss(1.0, 0.008)

            # Occasional promotion (2% chance, -10 to -20%) or price hike (1%)
            promo = 1.0
            r = random.random()
            if r < 0.02:
                promo = random.uniform(0.80, 0.92)
            elif r < 0.03:
                promo = random.uniform(1.06, 1.14)

            daily_price = max(0.50, price * seasonal * noise * promo)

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
    print(
        f"Seeded {len(records)} price records "
        f"({len(DEMO_PRODUCTS)} products × {days + 1} days across 3 stores)"
    )


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

SCRAPER_MAP = {
    "rohlik":   RohlikScraper,
    "kaufland": KauflandScraper,
    "billa":    BillaScraper,
}


def main():
    parser = argparse.ArgumentParser(
        description="Czech Grocery Price Tracker",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    parser.add_argument("--seed",   action="store_true", help="Seed DB with 400 days of demo data")
    parser.add_argument("--scrape", action="store_true", help="Scrape live prices from Czech supermarkets")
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
        metrics_df   = calculate_metrics(df)
        store_summary = get_store_summary(metrics_df)
        generate_report(df, metrics_df, store_summary, args.output)
        print(f"Open {args.output} in your browser to view the report.")

    db.close()


if __name__ == "__main__":
    main()
