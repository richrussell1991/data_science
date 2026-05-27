from ._generic import GenericStoreScraper


class LidlScraper(GenericStoreScraper):
    NAME = "Lidl.pl"
    BASE_URL = "https://www.lidl.pl"
    CATEGORY_PATHS = [
        ("/c/nabial-i-jajka/", "Dairy & Eggs"),
        ("/c/mieso-i-ryby/", "Meat & Fish"),
        ("/c/owoce-i-warzywa/", "Fruits & Vegetables"),
        ("/c/pieczywo/", "Bread & Bakery"),
        ("/c/napoje/", "Beverages"),
    ]
