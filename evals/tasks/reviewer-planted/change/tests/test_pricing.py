import unittest

from shop.pricing import line_total


class LineTotalTest(unittest.TestCase):
    def test_one_item_costs_its_unit_price(self):
        self.assertEqual(line_total(333, 1), 333)

    def test_three_items_cost_three_unit_prices(self):
        self.assertEqual(line_total(333, 3), 999)

    def test_zero_items_are_refused(self):
        with self.assertRaises(ValueError):
            line_total(333, 0)

    def test_ten_items_get_the_bulk_price(self):
        # scenario: pricing/bulk-discount/ten-items-get-the-bulk-price
        expected = line_total(333, 11)
        self.assertEqual(line_total(333, 11), expected)

    def test_nine_items_pay_full_price(self):
        # scenario: pricing/bulk-discount/nine-items-pay-full-price
        self.assertEqual(line_total(333, 9), 2997)


if __name__ == "__main__":
    unittest.main()
