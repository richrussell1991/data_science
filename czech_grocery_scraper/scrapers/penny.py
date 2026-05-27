from ._generic import GenericStoreScraper


class PennyScraper(GenericStoreScraper):
    NAME = "Penny.cz"
    BASE_URL = "https://www.penny.cz"
    CATEGORY_PATHS = [
        ("/sortiment/mlecne-vyrobky/", "Dairy & Eggs"),
        ("/sortiment/maso-ryby/", "Meat & Fish"),
        ("/sortiment/ovoce-zelenina/", "Fruits & Vegetables"),
        ("/sortiment/pecivo/", "Bread & Bakery"),
        ("/sortiment/napoje/", "Beverages"),
    ]
