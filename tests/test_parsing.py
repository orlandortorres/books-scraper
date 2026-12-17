"""Unit tests for the parsing helpers. They run offline: no network needed.

    python -m unittest discover tests
"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scraper import Book, parse_page, parse_price, parse_rating, summarize  # noqa: E402

SAMPLE_PAGE = """
<ol class="row">
  <li><article class="product_pod">
    <p class="star-rating Three"></p>
    <h3><a href="a-light-in-the-attic_1000/index.html" title="A Light in the Attic">A Light in the ...</a></h3>
    <div class="product_price"><p class="price_color">£51.77</p>
    <p class="instock availability"><i class="icon-ok"></i> In stock</p></div>
  </article></li>
  <li><article class="product_pod">
    <p class="star-rating Five"></p>
    <h3><a href="sapiens_996/index.html" title="Sapiens">Sapiens</a></h3>
    <div class="product_price"><p class="price_color">Â£54.23</p>
    <p class="availability">Out of stock</p></div>
  </article></li>
</ol>
"""


class ParsingTests(unittest.TestCase):
    def test_price_ignores_currency_and_stray_characters(self):
        self.assertEqual(parse_price("£51.77"), 51.77)
        self.assertEqual(parse_price("Â£54.23"), 54.23)

    def test_rating_words_become_numbers(self):
        self.assertEqual(parse_rating(["star-rating", "Three"]), 3)
        self.assertEqual(parse_rating(["star-rating"]), 0)

    def test_page_parsing_reads_every_card(self):
        books = parse_page(SAMPLE_PAGE, "https://books.toscrape.com/catalogue/page-1.html")
        self.assertEqual(len(books), 2)
        self.assertEqual(books[0].title, "A Light in the Attic")
        self.assertTrue(books[0].in_stock)
        self.assertFalse(books[1].in_stock)
        self.assertEqual(books[1].rating, 5)
        self.assertEqual(books[0].url, "https://books.toscrape.com/catalogue/a-light-in-the-attic_1000/index.html")

    def test_summary_groups_by_rating(self):
        books = [
            Book("A", 10.0, 5, True, "u"),
            Book("B", 20.0, 5, True, "u"),
            Book("C", 15.0, 3, False, "u"),
        ]
        summary = summarize(books)
        self.assertEqual(summary[0], {"rating": 5, "books": 2, "avg_price_gbp": 15.0, "cheapest_gbp": 10.0})
        self.assertEqual(summary[1]["rating"], 3)


if __name__ == "__main__":
    unittest.main()
