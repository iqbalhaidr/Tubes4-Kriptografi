import csv
import tempfile
from decimal import Decimal
from pathlib import Path

from client import ClientSession, ShopClient, expected_bill
from crypto import load_profiles

from .conftest import tol
from .live_server import LiveServer

OUT = Path(__file__).parent.parent / "results" / "u06.csv"
HEADER = ["profile", "case", "initial_balance", "product", "quantity", "discount", "status", "expected_bill", "raw_bill",
          "expected_balance", "raw_balance", "abs_err", "within_tol", "negative_detected"]
CASES = [(10000, "P003", 1, None), (5000, "P001", 1, "POTONG500"), (20000, "P001", 2, "COMBO")]


def run(profile: str, url: str, directory: Path) -> list[list]:
    rows = []
    for case, (initial, product, quantity, discount) in enumerate(CASES, 1):
        user_id = f"u06-{profile}-{case}"
        shop = ShopClient(ClientSession.create(directory / user_id, user_id, profile), url)
        shop.activate()
        shop.topup(initial)
        transaction, balance = shop.transact(product, quantity, discount)
        bill = expected_bill(product, quantity, discount)
        ref = Decimal(initial) - bill
        err = abs(Decimal(balance.value) - ref)
        rows.append([profile, case, initial, product, quantity, discount, shop.last_status, bill,
                     repr(transaction.bill.value), ref, repr(balance.value), err, err <= Decimal(tol(float(max(initial, bill)))),
                     balance.value < 0])
    return rows

if __name__ == "__main__":
    with LiveServer() as server, tempfile.TemporaryDirectory() as data:
        rows = [r for p in load_profiles() for r in run(p, server.url, Path(data))]
    with open(OUT, "w", newline="") as f:
        csv.writer(f).writerows([HEADER, *rows])
