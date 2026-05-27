from ._generic import GenericStoreScraper


class CarrefourScraper(GenericStoreScraper):
    NAME = "Carrefour.pl"
    BASE_URL = "https://www.carrefour.pl"
    CATEGORY_PATHS = [
        ("/c/nabial-i-jajka/", "Dairy & Eggs"),
        ("/c/mieso-i-ryby/", "Meat & Fish"),
        ("/c/owoce-i-warzywa/", "Fruits & Vegetables"),
        ("/c/pieczywo/", "Bread & Bakery"),
        ("/c/napoje/", "Beverages"),
    ]
