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


if __name__ == "__main__":
    unittest.main()
