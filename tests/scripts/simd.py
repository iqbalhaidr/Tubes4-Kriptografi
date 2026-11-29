import csv
from pathlib import Path

from crypto import BatchTooLarge, CKKSContext, evaluate_bill, evaluate_bill_batch, load_profiles

from .conftest import tol

OUT = Path(__file__).parent.parent / "results" / "simd.csv"
HEADER = ["profile", "n", "slot", "n_ciphertexts", "reference", "batch_raw", "single_raw",
          "batch_abs_err", "single_abs_err", "within_tol", "error"]
QUANTITIES = [2.0, 1.0, 3.0, 5.0, 4.0, 2.0, 7.0, 1.0]
PRICES = [12_500, 15_000, 250_000, 7_500, 99_999.99, 1_250_000, 3_333.33, 50_000]
DISCOUNTS = [0.1, 0, 0.25, 0.05, 0.5, 0.15, 0, 0.2]
CUTS = [500, 0, 1_000, 0, 2_500, 5_000, 0, 100]


def run(profile: str) -> list[list]:
    client = CKKSContext.generate(profile)
    server = CKKSContext.from_bytes(client.public_bytes())
    rows = []
    for n in (2, 8):
        q, p, d, k = QUANTITIES[:n], PRICES[:n], DISCOUNTS[:n], CUTS[:n]
        out = evaluate_bill_batch(server, client.encrypt(q), p, d, k)
        n_ct = len(server.load(out).ciphertext())
        batch = client.decrypt(out)
        for i in range(n):
            ref = p[i] * q[i] * (1 - d[i]) - k[i]
            single = client.decrypt(evaluate_bill(server, client.encrypt(q[i]), p[i], d[i], k[i]))[0]
            be, se = abs(batch[i] - ref), abs(single - ref)
            rows.append([profile, n, i, n_ct, ref, batch[i], single, be, se, max(be, se) <= tol(ref), ""])
    n = client.profile.poly_modulus_degree // 2 + 1
    try:
        evaluate_bill_batch(server, client.encrypt([1.0]), [1.0] * n, [0.0] * n, [0.0] * n)
    except BatchTooLarge as exc:
        rows.append([profile, n, "", "", "", "", "", "", "", False, str(exc)])
    return rows

if __name__ == "__main__":
    rows = [r for p in load_profiles() for r in run(p)]
    with open(OUT, "w", newline="") as f:
        csv.writer(f).writerows([HEADER, *rows])
