import re

import requests
import time
import sqlite3
from datetime import datetime


class TMScraper:
    def __init__(
        self,
        store_url: str = "https://themythicstore.com/collections/magic-the-gathering",
        db_path: str = "cards.db",
        store_name: str = "The Mythic Store",
        max_price: float = 0.75,
        delay: float = 0.25,
    ):
        self.store_url = store_url.rstrip("/")
        self.db_path = db_path
        self.store_name = store_name
        self.max_price = max_price
        self.delay = delay

        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": "Mozilla/5.0"
        })

        self._init_db()

    # -------------------------
    # DB SETUP
    # -------------------------
    def _init_db(self):
        conn = sqlite3.connect(self.db_path)
        cur = conn.cursor()

        cur.execute("""
        CREATE TABLE IF NOT EXISTS cards (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            store TEXT NOT NULL,
            card_name TEXT NOT NULL,
            set_name TEXT,
            condition TEXT NOT NULL,
            price REAL NOT NULL,
            available INTEGER NOT NULL,
            product_url TEXT,
            updated_at TEXT,
            UNIQUE(store, card_name, set_name, condition)
        )
        """)

        conn.commit()
        conn.close()

    def _extract_name_and_set(self, title: str):
        """
        "Overgrown Tomb [Return to Ravnica]"
        -> ("Overgrown Tomb", "Return to Ravnica")
        """

        match = re.match(r"^(.*?)\s*\[(.*?)\]$", title)

        if match:
            return match.group(1).strip(), match.group(2).strip()

        return title, None
    # -------------------------
    # FETCH PRODUCTS
    # -------------------------
    def fetch_products(self):
        products = []
        page = 1

        while True:
            url = (
                f"{self.store_url}/products.json"
                f"?limit=250&page={page}"
            )

            print(f"[{self.store_name}] Fetching page {page}")

            r = self.session.get(url, timeout=30)

            if r.status_code == 400:
                print(f"[{self.store_name}] Reached end of catalog")
                break

            r.raise_for_status()

            data = r.json()
            batch = data.get("products", [])

            if not batch:
                break

            products.extend(batch)

            if len(batch) < 250:
                print(f"[{self.store_name}] Last page reached")
                break

            page += 1
            time.sleep(self.delay)

        return products

    # -------------------------
    # SCRAPE + STORE
    # -------------------------
    def scrape_to_db(self):
        products = self.fetch_products()
        conn = sqlite3.connect(self.db_path)
        cur = conn.cursor()

        now = datetime.utcnow().isoformat()

        inserted = 0

        for product in products:

            raw_title = product.get("title", "")
            card_name, set_name = self._extract_name_and_set(raw_title)

            product_url = f"{self.store_url}/products/{product.get('handle','')}"

            variants = product.get("variants", [])

            if not variants:
                continue

            for variant in variants:

                try:
                    price = float(variant.get("price", 9999))
                except (TypeError, ValueError):
                    continue
                
                #I WANT TO SEE ALL THE CARDS, EVEN THE EXPENSIVE ONES, SO I'M COMMENTING THIS OUT FOR NOW
                #if price > self.max_price:
                #    continue

                condition = variant.get("title", "Unknown")
                available = 1 if variant.get("available") else 0

                cur.execute("""
                INSERT OR REPLACE INTO cards (
                    store,
                    card_name,
                    set_name,
                    condition,
                    price,
                    available,
                    product_url,
                    updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    self.store_name,
                    card_name,
                    set_name,
                    condition,
                    price,
                    available,
                    product_url,
                    now
                ))

                inserted += 1

        conn.commit()
        conn.close()

        print(f"[{self.store_name}] Upserted {inserted} variants")
        return inserted