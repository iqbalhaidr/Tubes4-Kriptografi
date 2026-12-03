import csv
import tempfile
from pathlib import Path

from client import ClientSession, ShopClient
from crypto import load_profiles

from .conftest import tol
from .live_server import LiveServer

OUT = Path(__file__).parent.parent / "results" / "u01.csv"
HEADER = ["profile", "step", "action", "input", "expected", "status", "reference", "raw", "abs_err", "within_tol"]


def run(profile: str, url: str, directory: Path) -> list[list]:
    shop = ShopClient(ClientSession.create(directory / profile, f"u01-{profile}", profile), url)
    rows = []
    for step, (action, call, expected) in enumerate([
        ("Activate", shop.activate, "201, saldo ~ 0"),
        ("CheckBalance", shop.balance, "200, saldo ~ 0"),
    ], 1):
        raw = call().value
        err = abs(raw)
        rows.append([profile, step, action, "Enc(0)" if step == 1 else "user_id", expected, shop.last_status,
                     0, repr(raw), err, err <= tol(0)])
    return rows

if __name__ == "__main__":
    with LiveServer() as server, tempfile.TemporaryDirectory() as data:
        rows = [r for p in load_profiles() for r in run(p, server.url, Path(data))]
    with open(OUT, "w", newline="") as f:
        csv.writer(f).writerows([HEADER, *rows])
