import sqlite3
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
import time


class GodsArenaImporter:
    API_URL = "https://www.godsarena.com/api/v1/products"

    def __init__(self, db_path="godsarena.db"):
        self.conn = sqlite3.connect(db_path)
        self.cursor = self.conn.cursor()

        self._create_tables()
        self.session = self._make_session()

    # ----------------------------
    # SESSION STABLE (fix SSL + retry)
    # ----------------------------
    def _make_session(self):
        session = requests.Session()

        retry = Retry(
            total=5,
            backoff_factor=1,
            status_forcelist=[429, 500, 502, 503, 504],
            allowed_methods=["GET"]
        )

        adapter = HTTPAdapter(max_retries=retry)
        session.mount("https://", adapter)

        return session

    # ----------------------------
    # DB
    # ----------------------------
    def _create_tables(self):
        self.cursor.execute("""
        CREATE TABLE IF NOT EXISTS cards (
            variant_id INTEGER PRIMARY KEY,
            product_id INTEGER,
            name TEXT,
            set_name TEXT,
            condition TEXT,
            finish TEXT,
            price REAL,
            quantity INTEGER
        )
        """)
        self.conn.commit()

    # ----------------------------
    # FINISH DETECTION
    # ----------------------------
    @staticmethod
    def determine_finish(product_name, short_info):
        text = f"{product_name} {short_info or ''}".lower()

        if "cold foil" in text:
            return "Cold Foil"
        if "surge foil" in text:
            return "Surge Foil"
        if "foil" in text:
            return "Foil"

        return "Normal"

    # ----------------------------
    # FETCH PAGE
    # ----------------------------
    def fetch_page(self, page, per_page=100):
        response = self.session.get(
            self.API_URL,
            params={
                "page": page,
                "per_page": per_page,
                "_": int(time.time())
            },
            headers={
                "Accept": "application/json",
                "User-Agent": "Mozilla/5.0",
                "Cache-Control": "no-cache",
                "Pragma": "no-cache",
                "If-None-Match": "",
                "If-Modified-Since": ""
            },
            timeout=30
        )

        response.raise_for_status()
        print(response.json())
        return response.json()

    # ----------------------------
    # SAVE PRODUCT
    # ----------------------------
    def save_product(self, product):
        product_id = product["id"]
        product_name = product["name"]
        set_name = product.get("set")

        for variant in product.get("variants", []):
            variant_id = variant["id"]

            finish = self.determine_finish(
                product_name,
                variant.get("short_info")
            )

            self.cursor.execute("""
            INSERT INTO cards (
                variant_id,
                product_id,
                name,
                set_name,
                condition,
                finish,
                price,
                quantity
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(variant_id) DO UPDATE SET
                product_id=excluded.product_id,
                name=excluded.name,
                set_name=excluded.set_name,
                condition=excluded.condition,
                finish=excluded.finish,
                price=excluded.price,
                quantity=excluded.quantity
            """, (
                variant_id,
                product_id,
                product_name,
                set_name,
                variant.get("condition"),
                finish,
                variant.get("price"),
                variant.get("qty", 0)
            ))

    # ----------------------------
    # SINGLE PAGE IMPORT
    # ----------------------------
    def import_page(self, page, per_page=100):
        data = self.fetch_page(page, per_page)

        for product in data.get("products", []):
            self.save_product(product)

        self.conn.commit()
        return data

    # ----------------------------
    # FULL IMPORT
    # ----------------------------
    def import_all(self, per_page=100):
        page = 1
        page_count = None

        while True:
            try:
                data = self.import_page(page, per_page)

                page_count = data.get("page_count", page_count)

                print(
                    f"Page {page}/{page_count} "
                    f"({len(data.get('products', []))} produits)"
                )

                if page_count and page >= page_count:
                    break

                page += 1

            except Exception as e:
                print(f"Erreur page {page}: {e}")
                break

    # ----------------------------
    # CLOSE
    # ----------------------------
    def close(self):
        self.conn.close()