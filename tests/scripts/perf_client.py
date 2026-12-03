import csv
import platform
import tempfile
from pathlib import Path

import tenseal as ts

from tests.scripts.harness import measure, median, p95
from tests.scripts.live_server import LiveServer
from client import ClientSession, LocalKeys, ShopClient
from crypto import CKKSContext, b64decode, b64encode, load_profiles

OUT = Path(__file__).parent.parent / "results"


def operations(profile: str, shop: ShopClient) -> dict:
    ctx = shop.session.keys.context
    ciphertext = ctx.encrypt(12500.0)
    ctx_full = CKKSContext.generate(profile)
    return {
        "Keygen": lambda: CKKSContext.generate(profile),
        "Key export": lambda: LocalKeys.from_context(ctx_full),
        "Encrypt": lambda: ctx.encrypt(12500.0),
        "Decrypt": lambda: ctx.decrypt(ciphertext),
        "Topup E2E": lambda: shop.topup(1000),
        "Transact E2E": lambda: shop.transact("P001", 2, "COMBO"),
    }

def sizes(profile: str, shop: ShopClient) -> list[list]:
    session = shop.session
    transaction, balance = shop.transact("P001", 2, "COMBO")
    artifacts = {
        **session.keys.files(),
        "public context": session.keys.public_context(),
        "ciphertext balance": b64decode(balance.ciphertext),
        "ciphertext amount": b64decode(session.encrypt(1000.0)),
        "ciphertext quantity": b64decode(session.encrypt(2.0)),
        "ciphertext metadata": b64decode(transaction.metadata_ciphertext),
        "ciphertext bill": b64decode(transaction.bill.ciphertext),
    }
    return [
        [profile, name, len(data), len(b64encode(data)), round(len(b64encode(data)) / len(data), 4)]
        for name, data in artifacts.items()
    ]

if __name__ == "__main__":
    env = f"{platform.processor()} | {platform.platform()} | Python {platform.python_version()} | TenSEAL {ts.__version__}"
    raw, summary = [["profile", "operation", "run", "ms"]], [["profile", "operation", "median_ms", "p95_ms"]]
    size_rows = [["profile", "artifact", "binary_bytes", "base64_bytes", "ratio"]]
    with LiveServer() as server, tempfile.TemporaryDirectory() as data:
        for profile in load_profiles():
            shop = ShopClient(ClientSession.create(Path(data) / profile, f"bench-{profile}", profile), server.url)
            shop.activate()
            for name, fn in operations(profile, shop).items():
                samples = measure(fn)
                raw += [[profile, name, i, s] for i, s in enumerate(samples, 1)]
                summary.append([profile, name, round(median(samples), 4), round(p95(samples), 4)])
            size_rows += sizes(profile, shop)
    for file, rows in [("perf_client_raw.csv", raw), ("perf_client_summary.csv", summary), ("perf_client_sizes.csv", size_rows)]:
        with open(OUT / file, "w", newline="") as f:
            csv.writer(f).writerows(rows)
    (OUT / "perf_client_env.txt").write_text(env + "\n")
