import csv
import math
from pathlib import Path

from crypto import CKKSContext, load_profiles

from .conftest import tol

OUT = Path(__file__).parent.parent / "results" / "u07.csv"
HEADER = ["profile", "mult", "primes_left", "scale_bits", "reference", "raw", "abs_err", "within_tol", "error"]


def run(profile: str) -> list[list]:
    ctx = CKKSContext.generate(profile)
    x, ref = ctx.vector(12500.0), 12500.0
    rows = []
    for mult in range(1, 10):
        try:
            x = x * ctx.vector(2.0)
        except ValueError as exc:
            rows.append([profile, mult, "", "", ref * 2, "", "", False, str(exc)])
            return rows
        ref *= 2
        ct = x.ciphertext()[0]
        raw = x.decrypt()[0]
        err = abs(raw - ref)
        rows.append([profile, mult, ct.coeff_modulus_size(), math.log2(ct.scale), ref, raw, err, err <= tol(ref), ""])
    return rows

if __name__ == "__main__":
    rows = [r for p in load_profiles() for r in run(p)]
    with open(OUT, "w", newline="") as f:
        csv.writer(f).writerows([HEADER, *rows])
