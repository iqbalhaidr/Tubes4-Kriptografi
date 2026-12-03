import csv
import json
import tempfile
import urllib.error
import urllib.request
from pathlib import Path

from client import ClientSession, ShopClient
from crypto import b64decode, b64encode, load_profiles

from .conftest import tol
from .live_server import LiveServer

OUT = Path(__file__).parent.parent / "results" / "u08.csv"
OUT_TAMPER = Path(__file__).parent.parent / "results" / "u08_tamper.csv"
HEADER = ["profile", "category", "case", "endpoint", "expected_status", "status", "detail", "data_unchanged", "passed"]
HEADER_TAMPER = ["profile", "byte_position", "ciphertext_bytes", "status", "detail", "decrypted_balance",
                 "expected_balance", "outcome"]


def call(url: str, method: str, path: str, body=None) -> tuple[int, str]:
    data = body if isinstance(body, bytes) or body is None else json.dumps(body).encode()
    request = urllib.request.Request(url + path, data, {"Content-Type": "application/json"}, method=method)
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            return response.status, response.read().decode()
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read().decode()

def detail(text: str) -> str:
    try:
        return json.loads(text)["error"]
    except (ValueError, KeyError, TypeError):
        return text[:60]

def state(url: str, user_id: str) -> list[tuple[int, str]]:
    return [call(url, "GET", f"/{path}?user_id={user_id}") for path in ("balance", "transactions")]

def cases(session: ClientSession, user_id: str, new_id: str) -> list[tuple]:
    amount, quantity = session.encrypt(1000.0), session.encrypt(2.0)
    metadata, balance = session.encrypt_metadata("P001", 2), session.encrypt(0.0)
    context, slots = session.public_context(), session.encrypt([1.0, 2.0, 3.0])
    secret_context = b64encode(session.keys.context.secret_bytes())
    raw = b64decode(amount)
    cut, junk, bad = b64encode(raw[: len(raw) // 2]), b64encode(b"bukan ciphertext"), "***bukan-base64***"
    topup = {"user_id": user_id, "amount": amount}
    transact = {"user_id": user_id, "product_id": "P001", "discount_code": None, "quantity": quantity, "metadata": metadata}
    activate = {"user_id": new_id, "context": context, "balance": balance}
    return [
        ("JSON/tipe", "JSON rusak", "POST", "/topup", b"{amount:", user_id),
        ("JSON/tipe", "field amount hilang", "POST", "/topup", {"user_id": user_id}, user_id),
        ("JSON/tipe", "amount bukan string", "POST", "/topup", {**topup, "amount": 1000}, user_id),
        ("JSON/tipe", "user_id melanggar pola", "POST", "/topup", {**topup, "user_id": "a b!"}, user_id),
        ("JSON/tipe", "quantity null", "POST", "/transact", {**transact, "quantity": None}, user_id),
        ("JSON/tipe", "discount_code bukan string", "POST", "/transact", {**transact, "discount_code": 123}, user_id),
        ("JSON/tipe", "product_id hilang", "POST", "/transact",
         {k: v for k, v in transact.items() if k != "product_id"}, user_id),
        ("JSON/tipe", "GET tanpa user_id", "GET", "/balance", None, user_id),
        ("Base64", "amount bukan base64", "POST", "/topup", {**topup, "amount": bad}, user_id),
        ("Base64", "quantity bukan base64", "POST", "/transact", {**transact, "quantity": bad}, user_id),
        ("Base64", "metadata bukan base64", "POST", "/transact", {**transact, "metadata": bad}, user_id),
        ("Base64", "context bukan base64", "POST", "/activate", {**activate, "context": bad}, new_id),
        ("Base64", "balance bukan base64", "POST", "/activate", {**activate, "balance": bad}, new_id),
        ("Biner gagal dimuat", "amount sampah", "POST", "/topup", {**topup, "amount": junk}, user_id),
        ("Biner gagal dimuat", "amount terpotong", "POST", "/topup", {**topup, "amount": cut}, user_id),
        ("Biner gagal dimuat", "amount kosong", "POST", "/topup", {**topup, "amount": ""}, user_id),
        ("Biner gagal dimuat", "quantity sampah", "POST", "/transact", {**transact, "quantity": junk}, user_id),
        ("Biner gagal dimuat", "metadata sampah", "POST", "/transact", {**transact, "metadata": junk}, user_id),
        ("Biner gagal dimuat", "context sampah", "POST", "/activate", {**activate, "context": junk}, new_id),
        ("Biner gagal dimuat", "balance sampah", "POST", "/activate", {**activate, "balance": junk}, new_id),
        ("Valid tetapi tidak cocok", "amount 3 slot", "POST", "/topup", {**topup, "amount": slots}, user_id),
        ("Valid tetapi tidak cocok", "quantity 3 slot", "POST", "/transact", {**transact, "quantity": slots}, user_id),
        ("Validasi context", "context berisi sk", "POST", "/activate", {**activate, "context": secret_context}, new_id),
    ]

def tamper(profile: str, url: str, session: ClientSession) -> list[list]:
    raw = b64decode(session.encrypt(1000.0))
    rows = []
    for index, position in enumerate([0, len(raw) // 4, len(raw) // 2, 3 * len(raw) // 4, len(raw) - 1]):
        user_id = f"u08-{profile}-t{index}"
        call(url, "POST", "/activate", {"user_id": user_id, "context": session.public_context(),
                                        "balance": session.encrypt(10000.0)})
        mutated = bytearray(raw)
        mutated[position] ^= 0xFF
        status, text = call(url, "POST", "/topup", {"user_id": user_id, "amount": b64encode(bytes(mutated))})
        value, outcome = None, f"ditolak ({status})"
        if status == 200:
            try:
                value = session.decrypt_value(json.loads(text)["balance"])
                correct = abs(value - 11000) <= tol(11000)
                outcome = "diterima, hasil benar" if correct else "diterima, hasil salah"
            except Exception as exc:
                value, outcome = type(exc).__name__, "diterima, gagal didekripsi"
        rows.append([profile, position, len(raw), status, detail(text), repr(value), 11000, outcome])
    return rows

def run(profile: str, url: str, directory: Path) -> tuple[list[list], list[list]]:
    user_id, new_id = f"u08-{profile}", f"u08-{profile}-new"
    session = ClientSession.create(directory / user_id, user_id, profile)
    shop = ShopClient(session, url)
    shop.activate()
    shop.topup(10000)
    shop.transact("P001", 1)

    rows = []
    for category, name, method, path, body, target in cases(session, user_id, new_id):
        print(profile, name, flush=True)
        before = state(url, target)
        status, text = call(url, method, path, body)
        unchanged = before == state(url, target)
        rows.append([profile, category, name, f"{method} {path}", 400, status, detail(text), unchanged,
                     status == 400 and unchanged])
    return rows, tamper(profile, url, session)

if __name__ == "__main__":
    rows, tampered = [], []
    with LiveServer() as server, tempfile.TemporaryDirectory() as data:
        for p in load_profiles():
            r, t = run(p, server.url, Path(data))
            rows += r
            tampered += t
    with open(OUT, "w", newline="") as f:
        csv.writer(f).writerows([HEADER, *rows])
    with open(OUT_TAMPER, "w", newline="") as f:
        csv.writer(f).writerows([HEADER_TAMPER, *tampered])
