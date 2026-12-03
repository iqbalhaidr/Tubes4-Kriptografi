from decimal import Decimal

PRODUCTS = {"P001": Decimal("12500"), "P002": Decimal("5000"), "P003": Decimal("75000")}
DISCOUNTS = {
    "DISKON10": (Decimal("0.1"), Decimal("0")),
    "POTONG500": (Decimal("0"), Decimal("500")),
    "COMBO": (Decimal("0.1"), Decimal("500")),
}


def expected_bill(product: str, quantity: int, discount: str | None = None) -> Decimal:
    percent, fixed = DISCOUNTS[discount] if discount else (Decimal("0"), Decimal("0"))
    return PRODUCTS[product] * quantity * (1 - percent) - fixed
