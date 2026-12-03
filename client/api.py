import json
import urllib.error
import urllib.request
from dataclasses import dataclass
from urllib.parse import urlencode

from .errors import ApiError
from .metadata import Metadata
from .session import ClientSession

DEFAULT_URL = "http://127.0.0.1:8000"


@dataclass(frozen=True)
class Encrypted:
    value: float
    ciphertext: str

@dataclass(frozen=True)
class Transaction:
    transaction_id: int
    created_at: str | None
    metadata: Metadata
    metadata_ciphertext: str
    bill: Encrypted


class ShopClient:
    def __init__(self, session: ClientSession, base_url: str = DEFAULT_URL, timeout: float = 60):
        self.session = session
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.last_request: dict | None = None
        self.last_response: dict | None = None
        self.last_status: int | None = None

    def _request(self, method: str, path: str, body: dict | None = None) -> dict:
        if body is None:
            url, data = f"{self.base_url}{path}?{urlencode({'user_id': self.session.user_id})}", None
        else:
            url, data = f"{self.base_url}{path}", json.dumps(body).encode()
        request = urllib.request.Request(url, data, {"Content-Type": "application/json"}, method=method)
        self.last_request = body
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                self.last_status = response.status
                self.last_response = json.loads(response.read())
        except urllib.error.HTTPError as exc:
            self.last_status = exc.code
            self.last_response = _error_body(exc)
            raise ApiError(exc.code, self.last_response.get("error", exc.reason)) from exc
        except urllib.error.URLError as exc:
            raise ApiError(0, f"Server unreachable: {exc.reason}") from exc
        return self.last_response

    def _decrypt(self, ciphertext: str) -> Encrypted:
        return Encrypted(self.session.decrypt_value(ciphertext), ciphertext)

    def activate(self) -> Encrypted:
        body = {"user_id": self.session.user_id, "context": self.session.public_context(), "balance": self.session.encrypt(0.0)}
        return self._decrypt(self._request("POST", "/activate", body)["balance"])

    def balance(self) -> Encrypted:
        return self._decrypt(self._request("GET", "/balance")["balance"])

    def topup(self, amount: float) -> Encrypted:
        body = {"user_id": self.session.user_id, "amount": self.session.encrypt(float(amount))}
        return self._decrypt(self._request("POST", "/topup", body)["balance"])

    def transact(self, product: str, quantity: int, discount: str | None = None) -> tuple[Transaction, Encrypted]:
        metadata = self.session.encrypt_metadata(product, quantity, discount)
        body = {
            "user_id": self.session.user_id,
            "product_id": product,
            "discount_code": discount,
            "quantity": self.session.encrypt(float(quantity)),
            "metadata": metadata,
        }
        result = self._request("POST", "/transact", body)
        meta = self.session.decrypt_metadata(metadata)
        transaction = Transaction(result["transaction_id"], None, meta, metadata, self._decrypt(result["bill"]))
        return transaction, self._decrypt(result["balance"])

    def transactions(self) -> list[Transaction]:
        return [
            Transaction(
                t["transaction_id"],
                t["created_at"],
                self.session.decrypt_metadata(t["metadata"]),
                t["metadata"],
                self._decrypt(t["bill"]),
            )
            for t in self._request("GET", "/transactions")["transactions"]
        ]


def _error_body(exc: urllib.error.HTTPError) -> dict:
    try:
        return json.loads(exc.read())
    except ValueError:
        return {"error": exc.reason}
