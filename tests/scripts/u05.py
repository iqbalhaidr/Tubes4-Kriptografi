import csv
import tempfile
from decimal import Decimal
from pathlib import Path

from client import ClientSession, ShopClient, expected_bill
from crypto import load_profiles

from .conftest import tol
from .live_server import LiveServer

OUT = Path(__file__).parent.parent / "results" / "u05.csv"
HEADER = ["profile", "step", "product", "quantity", "discount", "status", "expected_bill", "raw_bill", "bill_err",
          "expected_balance", "raw_balance", "balance_err", "in_history", "passed"]
TOPUP = 200000
CASES = [("P001", 2, None), ("P001", 2, "DISKON10"), ("P002", 3, "POTONG500"), ("P001", 2, "COMBO"), ("P003", 1, "COMBO")]


def run(profile: str, url: str, directory: Path) -> list[list]:
    user_id = f"u05-{profile}"
    shop = ShopClient(ClientSession.create(directory / user_id, user_id, profile), url)
    shop.activate()
    shop.topup(TOPUP)
    results = []
    for product, quantity, discount in CASES:
        transaction, balance = shop.transact(product, quantity, discount)
        results.append((shop.last_status, transaction, balance))
    history = shop.transactions()
    complete = len(history) == len(CASES)

    rows, ref_balance = [], Decimal(TOPUP)
    for step, ((product, quantity, discount), (status, transaction, balance)) in enumerate(zip(CASES, results), 1):
        bill = expected_bill(product, quantity, discount)
        ref_balance -= bill
        bill_err = abs(Decimal(transaction.bill.value) - bill)
        balance_err = abs(Decimal(balance.value) - ref_balance)
        recorded = history[step - 1] if complete else None
        in_history = recorded is not None and (
            recorded.transaction_id == transaction.transaction_id
            and (recorded.metadata.product, recorded.metadata.quantity, recorded.metadata.discount) == (product, quantity, discount)
            and recorded.bill.ciphertext == transaction.bill.ciphertext
        )
        passed = (status == 201 and bill_err <= Decimal(tol(float(bill)))
                  and balance_err <= Decimal(tol(TOPUP)) and in_history)
        rows.append([profile, step, product, quantity, discount, status, bill, repr(transaction.bill.value), bill_err,
                     ref_balance, repr(balance.value), balance_err, in_history, passed])
    return rows

if __name__ == "__main__":
    with LiveServer() as server, tempfile.TemporaryDirectory() as data:
        rows = [r for p in load_profiles() for r in run(p, server.url, Path(data))]
    with open(OUT, "w", newline="") as f:
        csv.writer(f).writerows([HEADER, *rows])
