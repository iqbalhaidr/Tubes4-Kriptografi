import csv
from pathlib import Path

from tests.scripts.harness import measure, median, p95
from tests.scripts.simd import CUTS, DISCOUNTS, PRICES, QUANTITIES
from crypto import CKKSContext, evaluate_bill, evaluate_bill_batch, load_profiles

OUT = Path(__file__).parent.parent / "results"


def cases(profile: str, n: int) -> tuple[dict, dict]:
    client = CKKSContext.generate(profile)
    server = CKKSContext.from_bytes(client.public_bytes())
    q, p, d, k = QUANTITIES[:n], PRICES[:n], DISCOUNTS[:n], CUTS[:n]
    q_batch = client.encrypt(q)
    q_single = [client.encrypt(x) for x in q]

    def batch(qs):
        return evaluate_bill_batch(server, qs, p, d, k)

    def single(qs):
        return [evaluate_bill(server, qs[i], p[i], d[i], k[i]) for i in range(n)]

    sizes = {
        "batch": (len(q_batch), len(batch(q_batch))),
        "single": (sum(map(len, q_single)), sum(map(len, single(q_single)))),
    }
    timings = {
        "batch": {
            "eval": lambda: batch(q_batch),
            "end_to_end": lambda: client.decrypt(batch(client.encrypt(q))),
        },
        "single": {
            "eval": lambda: single(q_single),
            "end_to_end": lambda: [client.decrypt(b) for b in single([client.encrypt(x) for x in q])],
        },
    }
    return sizes, timings

if __name__ == "__main__":
    raw = [["profile", "n", "mode", "metric", "run", "ms"]]
    summary = [["profile", "n", "mode", "eval_median_ms", "eval_p95_ms", "e2e_median_ms", "e2e_p95_ms",
                "request_bytes", "response_bytes"]]
    for profile in load_profiles():
        for n in (2, 8):
            sizes, timings = cases(profile, n)
            for mode, metrics in timings.items():
                row = [profile, n, mode]
                for metric, fn in metrics.items():
                    samples = measure(fn)
                    raw += [[profile, n, mode, metric, i, s] for i, s in enumerate(samples, 1)]
                    row += [round(median(samples), 3), round(p95(samples), 3)]
                summary.append(row + list(sizes[mode]))
    for file, rows in [("perf_simd_raw.csv", raw), ("perf_simd_summary.csv", summary)]:
        with open(OUT / file, "w", newline="") as f:
            csv.writer(f).writerows(rows)
