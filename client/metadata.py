import json
from dataclasses import dataclass
from pathlib import Path

from .errors import MetadataError

IDS_FILE = "ids.json"
NO_DISCOUNT = 0
TOLERANCE = 0.1


@dataclass(frozen=True)
class Metadata:
    product: str
    quantity: int
    discount: str | None
    raw: tuple[float, ...]

def recover_int(value: float, tolerance: float = TOLERANCE) -> int:
    rounded = round(value)
    if abs(value - rounded) > tolerance:
        raise MetadataError(f"{value} is not within {tolerance} of an integer")
    return rounded


class IdMap:
    def __init__(self, path: str | Path):
        self.path = Path(path)
        data = json.loads(self.path.read_text()) if self.path.exists() else {}
        self.products: dict[str, int] = data.get("products", {})
        self.discounts: dict[str, int] = data.get("discounts", {})

    def _assign(self, table: dict[str, int], code: str) -> int:
        if code not in table:
            table[code] = max(table.values(), default=0) + 1
            self.save()
        return table[code]

    def product_id(self, code: str) -> int:
        return self._assign(self.products, code)

    def discount_id(self, code: str | None) -> int:
        return NO_DISCOUNT if code is None else self._assign(self.discounts, code)

    def product_code(self, value: int) -> str:
        return self._lookup(self.products, value, "product")

    def discount_code(self, value: int) -> str | None:
        return None if value == NO_DISCOUNT else self._lookup(self.discounts, value, "discount")

    def _lookup(self, table: dict[str, int], value: int, kind: str) -> str:
        code = next((c for c, i in table.items() if i == value), None)
        if code is None:
            raise MetadataError(f"Unknown {kind} id {value}")
        return code

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_name(self.path.name + ".tmp")
        tmp.write_text(json.dumps({"products": self.products, "discounts": self.discounts}, indent=2))
        tmp.replace(self.path)

    def encode(self, product: str, quantity: int, discount: str | None = None) -> list[float]:
        if isinstance(quantity, bool) or not isinstance(quantity, int) or quantity <= 0:
            raise MetadataError("Quantity must be a positive integer")
        return [float(self.product_id(product)), float(quantity), float(self.discount_id(discount))]

    def decode(self, values: list[float], tolerance: float = TOLERANCE) -> Metadata:
        if len(values) < 3:
            raise MetadataError("Metadata vector needs 3 slots")
        product, quantity, discount = (recover_int(v, tolerance) for v in values[:3])
        if quantity <= 0:
            raise MetadataError(f"Invalid quantity {quantity}")
        return Metadata(self.product_code(product), quantity, self.discount_code(discount), tuple(values[:3]))
