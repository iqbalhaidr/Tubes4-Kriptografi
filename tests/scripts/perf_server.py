import csv
import platform
from pathlib import Path

import tenseal as ts
import tenseal.sealapi as sealapi

from tests.scripts.harness import measure, median, p95
from crypto import CKKSContext, evaluate_bill, evaluate_debit, evaluate_topup, load_profiles

OUT = Path(__file__).parent.parent / "results"


def operations(profile: str) -> dict:
    client = CKKSContext.generate(profile)
    server = CKKSContext.from_bytes(client.public_bytes())
    ev = sealapi.Evaluator(server.ts_ctx.seal_context().data)
    rk = server.ts_ctx.relin_keys().data
    a = server.vector(12500.0).ciphertext()[0]
    b = server.vector(2.0).ciphertext()[0]
    product, relined, out = sealapi.Ciphertext(), sealapi.Ciphertext(), sealapi.Ciphertext()
    ev.multiply(a, b, product)
    ev.relinearize(product, rk, relined)
    balance, amount, quantity = client.encrypt(100_000.0), client.encrypt(50_000.0), client.encrypt(2.0)
    return {
        "Add": lambda: ev.add(a, b, out),
        "Sub": lambda: ev.sub(a, b, out),
        "Mult": lambda: ev.multiply(a, b, out),
        "Relin": lambda: ev.relinearize(product, rk, out),
        "Rescale": lambda: ev.rescale_to_next(relined, out),
        "Topup": lambda: evaluate_topup(server, balance, amount),
        "Transact": lambda: evaluate_debit(server, balance, evaluate_bill(server, quantity, 12500, 0.1, 500)),
    }

if __name__ == "__main__":
    cpu = next((l.split(":")[1].strip() for l in open("/proc/cpuinfo") if l.startswith("model name")), "")
    env = f"{cpu} | {platform.platform()} | Python {platform.python_version()} | TenSEAL {ts.__version__}"
    raw, summary = [["profile", "operation", "run", "ms"]], [["profile", "operation", "median_ms", "p95_ms"]]
    for profile in load_profiles():
        for name, fn in operations(profile).items():
            samples = measure(fn)
            raw += [[profile, name, i, s] for i, s in enumerate(samples, 1)]
            summary.append([profile, name, round(median(samples), 4), round(p95(samples), 4)])
    for file, rows in [("perf_server_raw.csv", raw), ("perf_server_summary.csv", summary)]:
        with open(OUT / file, "w", newline="") as f:
            csv.writer(f).writerows(rows)
    (OUT / "perf_server_env.txt").write_text(env + "\n")
