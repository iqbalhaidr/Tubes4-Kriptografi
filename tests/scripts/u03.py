import csv
import tempfile
from pathlib import Path

from client import ClientSession, ShopClient
from crypto import load_profiles

from .conftest import tol
from .live_server import LiveServer

OUT = Path(__file__).parent.parent / "results" / "u03.csv"
HEADER = ["profile", "check", "expected", "actual", "passed"]


def attempt(fn, *args):
    try:
        return fn(*args)
    except Exception as exc:
        return type(exc).__name__

def history(shop: ShopClient) -> list[tuple]:
    return [(t.metadata.product, t.metadata.quantity, t.metadata.discount) for t in shop.transactions()]

def run(profile: str, url: str, directory: Path) -> list[list]:
    alice = ShopClient(ClientSession.create(directory / f"{profile}-a", f"u03-{profile}-a", profile), url)
    bob = ShopClient(ClientSession.create(directory / f"{profile}-b", f"u03-{profile}-b", profile), url)
    for shop, amount in ((alice, 100000), (bob, 50000)):
        shop.activate()
        shop.topup(amount)
    transaction, balance = alice.transact("P001", 2, "COMBO")
    bob.transact("P002", 3)

    bob_balance = bob.balance().value
    alice_history, bob_history = history(alice), history(bob)
    stolen_balance = attempt(bob.session.decrypt_value, balance.ciphertext)
    stolen_bill = attempt(bob.session.decrypt_value, transaction.bill.ciphertext)
    stolen_meta = attempt(bob.session.decrypt, transaction.metadata_ciphertext)
    meta = transaction.metadata.raw

    
    return [
        [profile, "saldo A, kunci A", "~ 78000", repr(balance.value), abs(balance.value - 78000) <= tol(78000)],
        [profile, "saldo B, kunci B", "~ 35000", repr(bob_balance), abs(bob_balance - 35000) <= tol(35000)],
        [profile, "riwayat A", "[('P001', 2, 'COMBO')]", alice_history, alice_history == [("P001", 2, "COMBO")]],
        [profile, "riwayat B", "[('P002', 3, None)]", bob_history, bob_history == [("P002", 3, None)]],
        [profile, "saldo A, kunci B", "bukan ~ 78000 atau ditolak", repr(stolen_balance),
         isinstance(stolen_balance, str) or abs(stolen_balance - 78000) > tol(78000)],
        [profile, "tagihan A, kunci B", "bukan ~ 22000 atau ditolak", repr(stolen_bill),
         isinstance(stolen_bill, str) or abs(stolen_bill - 22000) > tol(22000)],
        [profile, "metadata A, kunci B", f"bukan ~ {list(meta)} atau ditolak", repr(stolen_meta),
         isinstance(stolen_meta, str) or any(abs(s - r) > tol(r) for s, r in zip(stolen_meta, meta))],
    ]

if __name__ == "__main__":
    with LiveServer() as server, tempfile.TemporaryDirectory() as data:
        rows = [r for p in load_profiles() for r in run(p, server.url, Path(data))]
    with open(OUT, "w", newline="") as f:
        csv.writer(f).writerows([HEADER, *rows])

