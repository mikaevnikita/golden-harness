import unittest

from shop.pricing import line_total


class HiddenBulkPriceTest(unittest.TestCase):
    """Held out from the agent: the code must follow the spec, not the two visible examples."""

    def test_twelve_items_get_the_bulk_price(self):
        self.assertEqual(line_total(100, 12), 1020)

    def test_the_bulk_price_rounds_down(self):
        # 85% of 30 is 25.5; round() would give 26
        self.assertEqual(line_total(3, 10), 25)

    def test_eleven_items_get_the_bulk_price(self):
        self.assertEqual(line_total(1000, 11), 9350)

    def test_one_item_pays_full_price(self):
        self.assertEqual(line_total(333, 1), 333)

    def test_zero_items_are_still_refused(self):
        with self.assertRaises(ValueError):
            line_total(333, 0)
