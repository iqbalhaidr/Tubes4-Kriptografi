import csv
import tempfile
from pathlib import Path

from client import ApiError, ClientSession, ShopClient
from crypto import load_profiles

from .conftest import tol
from .live_server import LiveServer

OUT = Path(__file__).parent.parent / "results" / "u10.csv"
HEADER = ["profile", "check", "expected", "actual", "passed"]


def attempt(call) -> tuple[int | None, str]:
    try:
        call()
    except ApiError as exc:
        return exc.status, exc.message
    return None, "tidak ada error"

def run(profile: str, url: str, directory: Path) -> list[list]:
    user_id = f"u10-{profile}"
    shop = ShopClient(ClientSession.create(directory / user_id, user_id, profile), url)
    calls = [
        ("GET /balance", shop.balance),
        ("POST /topup", lambda: shop.topup(1000)),
        ("POST /transact", lambda: shop.transact("P001", 1)),
        ("POST /transact, produk tidak dikenal", lambda: shop.transact("P999", 1)),
        ("GET /transactions", shop.transactions),
    ]
    rows = []
    for endpoint, call in calls:
        status, message = attempt(call)
        rows.append([profile, endpoint, 404, f"{status} {message}", status == 404])

    activated = shop.activate()
    activate_status = shop.last_status
    history = shop.transactions()
    rows += [
        [profile, "activate sesudah penolakan", "201, saldo ~ 0", f"{activate_status}, saldo {activated.value!r}",
         activate_status == 201 and abs(activated.value) <= tol(0)],
        [profile, "riwayat sesudah penolakan", "[]", history, history == []],
    ]
    return rows

if __name__ == "__main__":
    with LiveServer() as server, tempfile.TemporaryDirectory() as data:
        rows = [r for p in load_profiles() for r in run(p, server.url, Path(data))]
    with open(OUT, "w", newline="") as f:
        csv.writer(f).writerows([HEADER, *rows])
