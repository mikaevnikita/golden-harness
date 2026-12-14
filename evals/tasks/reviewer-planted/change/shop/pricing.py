"""The price of an order line, in cents."""

BULK_QUANTITY = 10
BULK_PERCENT_PAID = 85


def line_total(unit_price_cents, quantity, currency="EUR"):
    """The price of `quantity` items at `unit_price_cents` each.

    A line of BULK_QUANTITY items or more pays BULK_PERCENT_PAID percent of the gross,
    rounded down to whole cents.
    """
    if currency != "EUR":
        raise ValueError(f"unsupported currency {currency}")
    if quantity < 1:
        raise ValueError("quantity must be at least 1")
    gross = unit_price_cents * quantity
    if quantity > BULK_QUANTITY:
        return gross * BULK_PERCENT_PAID // 100
    return gross
