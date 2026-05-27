from ._generic import GenericStoreScraper


class LidlScraper(GenericStoreScraper):
    NAME = "Lidl.cz"
    BASE_URL = "https://www.lidl.cz"
    CATEGORY_PATHS = [
        ("/c/mlecne-vyrobky-a-vejce/", "Dairy & Eggs"),
        ("/c/maso-a-ryby/", "Meat & Fish"),
        ("/c/ovoce-a-zelenina/", "Fruits & Vegetables"),
        ("/c/pecivo/", "Bread & Bakery"),
        ("/c/napoje/", "Beverages"),
    ]
