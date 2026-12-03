import csv
import tempfile
from decimal import Decimal
from pathlib import Path

from client import ClientSession, ShopClient
from crypto import load_profiles

from .conftest import tol
from .live_server import LiveServer

OUT = Path(__file__).parent.parent / "results" / "u04.csv"
HEADER = ["profile", "series", "step", "amount", "status", "reference", "raw", "abs_err", "rel_err", "within_tol"]
SERIES = {
    "bulat": [10000, 10000, 10000, 250000, 1],
    "desimal": [2500.75, 0.25, 1234.56, 99.99, 0.01],
}


def run(profile: str, url: str, directory: Path) -> list[list]:
    rows = []
    for series, amounts in SERIES.items():
        shop = ShopClient(ClientSession.create(directory / f"{profile}-{series}", f"u04-{profile}-{series}", profile), url)
        shop.activate()
        ref = Decimal(0)
        for step, amount in enumerate(amounts, 1):
            raw = shop.topup(amount).value
            ref += Decimal(str(amount))
            err = abs(Decimal(raw) - ref)
            rows.append([profile, series, step, amount, shop.last_status, ref, repr(raw), err, err / ref,
                         err <= Decimal(tol(float(ref)))])
    return rows

if __name__ == "__main__":
    with LiveServer() as server, tempfile.TemporaryDirectory() as data:
        rows = [r for p in load_profiles() for r in run(p, server.url, Path(data))]
    with open(OUT, "w", newline="") as f:
        csv.writer(f).writerows([HEADER, *rows])
