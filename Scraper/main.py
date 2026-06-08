from Stores.godsarena import GodsArenaImporter
from Stores.themythicstore import TMScraper
from Stores.facetofacegames import FTFScraper

tmsScraper = TMScraper(
    store_url="https://themythicstore.com/collections/magic-the-gathering",
    store_name="Mythic Store",
    max_price=0.75,
    db_path="mtg_cards.db"
)

#tmsScraper.scrape_to_db()

ftfScraper = FTFScraper(
    store_url="https://facetofacegames.com/fr/collections/magic-the-gathering-singles",
    store_name="Face to Face Games",
    db_path="mtg_cards.db"
)
#ftfScraper.scrape_to_db()

importer = GodsArenaImporter()

try:
    importer.import_all()
finally:
    importer.close()