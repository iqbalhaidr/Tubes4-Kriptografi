import csv
from pathlib import Path

from crypto import CKKSContext, evaluate_bill, load_profiles

from .conftest import tol

OUT = Path(__file__).parent.parent / "results" / "u09.csv"
HEADER = ["profile", "relin_key", "accepted", "reference", "raw", "abs_err", "within_tol"]
REFERENCE = 12500 * 2 * 0.9 - 500


def run(profile: str) -> list[list]:
    alice, bob = CKKSContext.generate(profile), CKKSContext.generate(profile)
    wrong = alice.ts_ctx.copy()
    wrong.generate_relin_keys(bob.ts_ctx.secret_key())
    rows = []
    for name, public in [("own", alice.public_bytes()), ("other keypair", wrong.serialize(save_secret_key=False))]:
        server = CKKSContext.from_bytes(public)
        raw = alice.decrypt(evaluate_bill(server, alice.encrypt(2.0), 12500, 0.1, 500))[0]
        err = abs(raw - REFERENCE)
        rows.append([profile, name, True, REFERENCE, raw, err, err <= tol(REFERENCE)])
    return rows

if __name__ == "__main__":
    rows = [r for p in load_profiles() for r in run(p)]
    with open(OUT, "w", newline="") as f:
        csv.writer(f).writerows([HEADER, *rows])
