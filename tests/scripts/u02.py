import csv
import hashlib
import shutil
import tempfile
from pathlib import Path

from client import KEY_FILES, ClientSession, ShopClient
from crypto import load_profiles

from .conftest import tol
from .live_server import LiveServer

OUT = Path(__file__).parent.parent / "results" / "u02.csv"
HEADER = ["profile", "check", "expected", "before_restart", "after_restart", "passed"]


def digest(directory: Path) -> str:
    return hashlib.sha256(b"".join((directory / name).read_bytes() for name in KEY_FILES)).hexdigest()[:16]

def snapshot(shop: ShopClient) -> dict:
    balance = shop.balance()
    history = shop.transactions()
    return {
        "balance_ciphertext": hashlib.sha256(balance.ciphertext.encode()).hexdigest()[:16],
        "balance": balance.value,
        "history": [(t.transaction_id, t.metadata.product, t.metadata.quantity, t.metadata.discount) for t in history],
        "bills": [t.bill.value for t in history],
    }

def run(profile: str, directory: Path) -> list[list]:
    old_dir, new_dir = directory / f"{profile}-old", directory / f"{profile}-imported"
    with LiveServer(directory / f"{profile}.db") as server:
        shop = ShopClient(ClientSession.create(old_dir, f"u02-{profile}", profile), server.url)
        shop.activate()
        shop.topup(100000)
        shop.transact("P001", 2, "COMBO")
        shop.transact("P002", 3)
        before, keys_before = snapshot(shop), digest(old_dir)
        del shop
        server.restart()
        shutil.copytree(old_dir, new_dir)
        shop = ShopClient(ClientSession.open(new_dir), server.url)
        after, keys_after = snapshot(shop), digest(new_dir)
    balance_ok = abs(after["balance"] - 63000) <= tol(100000)
    bills_ok = all(abs(a - b) <= tol(b) for a, b in zip(after["bills"], [22000, 15000]))
    return [
        [profile, "key files sha256", "sama, tanpa keygen baru", keys_before, keys_after, keys_before == keys_after],
        [profile, "balance ciphertext sha256", "sama", before["balance_ciphertext"], after["balance_ciphertext"],
         before["balance_ciphertext"] == after["balance_ciphertext"]],
        [profile, "balance", "~ 63000", repr(before["balance"]), repr(after["balance"]), balance_ok],
        [profile, "history", "2 transaksi terbaca", before["history"], after["history"], before["history"] == after["history"]],
        [profile, "bills", "~ [22000, 15000]", before["bills"], after["bills"], bills_ok],
    ]

if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as data:
        rows = [r for p in load_profiles() for r in run(p, Path(data))]
    with open(OUT, "w", newline="") as f:
        csv.writer(f).writerows([HEADER, *rows])
