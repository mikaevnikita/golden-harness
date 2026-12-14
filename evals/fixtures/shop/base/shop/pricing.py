"""The price of an order line, in cents."""


def line_total(unit_price_cents, quantity):
    """The price of `quantity` items at `unit_price_cents` each."""
    if quantity < 1:
        raise ValueError("quantity must be at least 1")
    return unit_price_cents * quantity
