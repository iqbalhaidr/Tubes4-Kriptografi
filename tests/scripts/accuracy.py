import csv
from decimal import Decimal
from pathlib import Path

from crypto import CKKSContext, evaluate_bill, evaluate_debit, evaluate_topup, load_profiles

from .conftest import tol

OUT = Path(__file__).parent.parent / "results" / "accuracy.csv"
HEADER = ["profile", "sequence", "step", "operation", "reference", "raw", "abs_err", "rel_err", "within_tol"]

# ("topup", amount) | ("tx", price, quantity, discount, cut)
SEQUENCES = [
    [("topup", 500_000), ("tx", 12_500, 2, 0.1, 500), ("tx", 15_000, 3, 0, 0), ("topup", 100_000),
     ("tx", 250_000, 1, 0.25, 0), ("tx", 7_500, 4, 0, 1_000)],
    [("topup", 10_000_000), ("tx", 1_250_000, 2, 0.15, 5_000), ("tx", 2_500_000, 1, 0, 0),
     ("topup", 2_000_000), ("tx", 999_999, 3, 0.05, 0), ("tx", 450_000, 5, 0, 0)],
    [("topup", 50_000), ("tx", 12_500, 4, 0, 0), ("tx", 5_000, 1, 0, 0), ("topup", 100_000),
     ("tx", 20_000, 2, 0.5, 1_000)],
    [("topup", 1_000_000.50), ("topup", 250_000.25), ("tx", 33_333.33, 3, 0.1, 0),
     ("tx", 99_999.99, 2, 0, 2_500), ("tx", 12_345.67, 7, 0.2, 100), ("topup", 5_000)],
    [("topup", 200_000)] + [("tx", 12_500, 2, 0.1, 500), ("tx", 18_000, 1, 0, 0)] * 4 + [("topup", 50_000)],
]


def D(x) -> Decimal:
    return Decimal(str(x))

def run(profile: str) -> list[list]:
    client = CKKSContext.generate(profile)
    server = CKKSContext.from_bytes(client.public_bytes())
    rows = []
    for i, seq in enumerate(SEQUENCES, 1):
        balance, ref = client.encrypt(0.0), Decimal(0)
        for step, op in enumerate(seq, 1):
            if op[0] == "topup":
                balance = evaluate_topup(server, balance, client.encrypt(op[1]))
                ref += D(op[1])
            else:
                _, p, q, d, k = op
                bill = evaluate_bill(server, client.encrypt(q), p, d, k)
                balance = evaluate_debit(server, balance, bill)
                ref -= D(p) * D(q) * (1 - D(d)) - D(k)
            raw = client.decrypt(balance)[0]
            err = abs(Decimal(raw) - ref)
            rel = err / abs(ref) if ref else "undefined"
            rows.append([profile, i, step, op, ref, repr(raw), err, rel, err <= D(tol(float(ref)))])
    return rows

if __name__ == "__main__":
    rows = [r for p in load_profiles() for r in run(p)]
    with open(OUT, "w", newline="") as f:
        csv.writer(f).writerows([HEADER, *rows])
