from Stores.themythicstore import TMScraper

tmsScraper = TMScraper(
    store_url="https://themythicstore.com/collections/magic-the-gathering",
    store_name="Mythic Store",
    max_price=0.75,
    db_path="mtg_cards.db"
)

tmsScraper.scrape_to_db()