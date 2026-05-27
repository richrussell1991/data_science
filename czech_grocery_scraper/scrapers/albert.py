from ._generic import GenericStoreScraper


class AlbertScraper(GenericStoreScraper):
    NAME = "Albert.cz"
    BASE_URL = "https://www.albert.cz"
    CATEGORY_PATHS = [
        ("/produkty/mlecne-vyrobky-a-vejce/", "Dairy & Eggs"),
        ("/produkty/maso-a-ryby/", "Meat & Fish"),
        ("/produkty/ovoce-a-zelenina/", "Fruits & Vegetables"),
        ("/produkty/pecivo/", "Bread & Bakery"),
        ("/produkty/napoje/", "Beverages"),
    ]
