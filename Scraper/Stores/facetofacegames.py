import re
import requests
import time
import sqlite3
import random
from datetime import datetime


class FTFScraper:
    def __init__(
        self,
        store_url: str,
        db_path: str = "cards.db",
        store_name: str = "Face To Face Games",
        delay: float = 1.0,
    ):
        self.store_url = store_url.rstrip("/")
        self.db_path = db_path
        self.store_name = store_name
        self.delay = delay

        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": "Mozilla/5.0"
        })

        self._init_db()

    # -------------------------
    # SHARED DB (same as Mythic)
    # -------------------------
    def _init_db(self):
        conn = sqlite3.connect(self.db_path)
        cur = conn.cursor()

        cur.execute("""
        CREATE TABLE IF NOT EXISTS FaceToFaceGames (
            id INTEGER PRIMARY KEY AUTOINCREMENT,

            store TEXT NOT NULL,

            card_name TEXT NOT NULL,
            set_name TEXT,

            collector_number TEXT,
            finish TEXT,

            condition TEXT NOT NULL,

            price REAL NOT NULL,
            available INTEGER NOT NULL,

            updated_at TEXT,

            UNIQUE(store, card_name, set_name, collector_number, finish, condition)
        )
        """)

        conn.commit()
        conn.close()

    # -------------------------
    # PARSER (FTF FORMAT)
    # -------------------------
    def _parse_title(self, title: str):
        """
        Example:
        Accursed Marauder [80] [Modern Horizons 3] [Non-Foil]
        """

        card_name = re.sub(r"\s*\[.*?\]", "", title).strip()
        parts = re.findall(r"\[(.*?)\]", title)

        collector_number = parts[0] if len(parts) > 0 else None
        set_name = parts[1] if len(parts) > 1 else None
        finish = parts[2] if len(parts) > 2 else None

        return card_name, set_name, collector_number, finish

    # -------------------------
    # FETCH
    # -------------------------
    def fetch_products(self):
        products = []
        page = 1

        while True:
            url = f"{self.store_url}/products.json?limit=250&page={page}"

            print(f"[FTF] Fetching page {page}")

            r = self.session.get(url, timeout=30)

            if r.status_code == 400:
                break

            r.raise_for_status()

            data = r.json()
            batch = data.get("products", [])

            if not batch:
                break

            products.extend(batch)

            if len(batch) < 250:
                break

            page += 1
            time.sleep(self.delay + random.uniform(0.1, 0.6))

        return products

    # -------------------------
    # SCRAPE → SAME DB FORMAT
    # -------------------------
    def scrape_to_db(self):
        products = self.fetch_products()

        conn = sqlite3.connect(self.db_path)
        cur = conn.cursor()

        now = datetime.utcnow().isoformat()

        inserted = 0

        for product in products:

            raw_title = product.get("title", "")

            card_name, set_name, collector_number, finish = self._parse_title(raw_title)


            for variant in product.get("variants", []):

                try:
                    price = float(variant.get("price", 9999))
                except (TypeError, ValueError):
                    continue

                condition = variant.get("title", "Unknown")
                available = 1 if variant.get("available") else 0

                cur.execute("""
                INSERT OR REPLACE INTO FaceToFaceGames (
                    store,
                    card_name,
                    set_name,
                    collector_number,
                    finish,
                    condition,
                    price,
                    available,
                    updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    self.store_name,
                    card_name,
                    set_name,
                    collector_number,
                    finish,
                    condition,
                    price,
                    available,
                    now
                ))

                inserted += 1

        conn.commit()
        conn.close()

        print(f"[FTF] Upserted {inserted} variants")
        return inserted