import io
import json
import urllib.error
import urllib.request
import zipfile

import pytest

from .conftest import tol
from .live_server import LiveServer


def call(base: str, method: str, path: str, body: dict | bytes | None = None) -> tuple[int, dict | bytes]:
    data = body if isinstance(body, bytes) or body is None else json.dumps(body).encode()
    request = urllib.request.Request(base + path, data, {"Content-Type": "application/json"}, method=method)
    try:
        with urllib.request.urlopen(request, timeout=120) as response:
            raw = response.read()
            return response.status, json.loads(raw) if response.headers.get_content_type() == "application/json" else raw
    except urllib.error.HTTPError as exc:
        return exc.code, json.loads(exc.read())

@pytest.fixture(scope="module")
def server():
    with LiveServer() as live:
        yield live

def local_service(server, path):
    return LiveServer(app="client.web:app", env={"CLIENT_DATA": str(path), "SHOP_URL": server.url})

@pytest.fixture(scope="module")
def web(server, tmp_path_factory):
    with local_service(server, tmp_path_factory.mktemp("data")) as live:
        yield live.url

def test_config(web):
    status, body = call(web, "GET", "/api/config")
    assert status == 200 and body["accounts"] == []
    assert body["products"]["P001"] == 12500 and "COMBO" in body["discounts"]

def test_requires_account(web):
    status, body = call(web, "GET", "/api/balance")
    assert status == 400 and body["source"] == "client"

def test_create_account(web):
    status, body = call(web, "POST", "/api/account", {"user_id": "alice", "profile": "p8192"})
    assert status == 201 and body["user_id"] == "alice" and body["profile"] == "p8192"
    assert set(body["files"]) == {"params.bin", "secret.key", "public.key", "relin.key"}
    assert call(web, "POST", "/api/account", {"user_id": "alice"})[0] == 400
    assert call(web, "POST", "/api/account", {"user_id": "../evil"})[0] == 422

def test_inactive_account_from_server(web):
    status, body = call(web, "GET", "/api/balance")
    assert status == 404 and body["source"] == "server"

def test_activate_and_topup(web):
    status, body = call(web, "POST", "/api/activate")
    assert status == 201 and body["balance"]["value"] == pytest.approx(0, abs=tol(0))
    status, body = call(web, "POST", "/api/topup", {"amount": 30000.5})
    assert status == 200 and body["balance"]["value"] == pytest.approx(30000.5, abs=tol(30000))
    assert len(body["amount"]["preview"]) == 49 and body["amount"]["length"] > 100000

def test_transact_and_history(web):
    status, body = call(web, "POST", "/api/transact", {"product": "P001", "quantity": 2, "discount": "COMBO"})
    assert status == 201 and body["transaction"]["bill"]["value"] == pytest.approx(22000, abs=tol(22000))
    _, body = call(web, "POST", "/api/transact", {"product": "P003", "quantity": 1})
    assert body["balance"]["value"] == pytest.approx(30000.5 - 22000 - 75000, abs=tol(75000))
    status, body = call(web, "GET", "/api/transactions")
    assert status == 200
    assert [(t["product"], t["quantity"], t["discount"]) for t in body["transactions"]] == [
        ("P001", 2, "COMBO"), ("P003", 1, None),
    ]

def test_rejected_by_server(web):
    status, body = call(web, "POST", "/api/transact", {"product": "P999", "quantity": 1})
    assert status == 400 and body["source"] == "server"

def test_export_import(web, server, tmp_path):
    status, archive = call(web, "GET", "/api/keys/export")
    assert status == 200
    names = set(zipfile.ZipFile(io.BytesIO(archive)).namelist())
    assert names == {"params.bin", "secret.key", "public.key", "relin.key", "account.json", "ids.json"}
    assert call(web, "POST", "/api/keys/import", archive)[0] == 400
    with local_service(server, tmp_path) as other:
        status, body = call(other.url, "POST", "/api/keys/import", archive)
        assert status == 201 and body["user_id"] == "alice"
        _, body = call(other.url, "GET", "/api/balance")
        assert body["balance"]["value"] == pytest.approx(30000.5 - 97000, abs=tol(97000))
        _, body = call(other.url, "GET", "/api/transactions")
        assert len(body["transactions"]) == 2

def test_import_rejects_bad_archive(web):
    assert call(web, "POST", "/api/keys/import", b"not a zip")[0] == 400
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("account.json", json.dumps({"user_id": "x", "profile": "p8192"}))
    assert call(web, "POST", "/api/keys/import", buffer.getvalue())[0] == 400
