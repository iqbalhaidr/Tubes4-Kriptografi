import uuid

import pytest

from client import ApiError, ClientSession, ShopClient, expected_bill

from .conftest import tol
from .live_server import LiveServer


@pytest.fixture(scope="module")
def server():
    with LiveServer() as live:
        yield live

@pytest.fixture(params=["p8192", "p16384"])
def shop(request, server, tmp_path) -> ShopClient:
    user_id = f"{request.param}-{uuid.uuid4().hex[:12]}"
    return ShopClient(ClientSession.create(tmp_path / user_id, user_id, request.param), server.url)

def test_activate_zero_balance(shop):
    assert shop.activate().value == pytest.approx(0, abs=tol(0))
    assert shop.balance().value == pytest.approx(0, abs=tol(0))

def test_inactive_account(shop):
    with pytest.raises(ApiError) as exc:
        shop.balance()
    assert exc.value.status == 404

def test_activate_twice(shop):
    shop.activate()
    with pytest.raises(ApiError) as exc:
        shop.activate()
    assert exc.value.status == 400

def test_topup(shop):
    shop.activate()
    shop.topup(10000)
    balance = shop.topup(2500.75)
    assert balance.value == pytest.approx(12500.75, abs=tol(12500))
    assert shop.balance().ciphertext == balance.ciphertext

@pytest.mark.parametrize("product, quantity, discount", [
    ("P001", 2, None), ("P001", 2, "DISKON10"), ("P002", 3, "POTONG500"), ("P001", 2, "COMBO"),
])
def test_transact(shop, product, quantity, discount):
    shop.activate()
    shop.topup(100000)
    transaction, balance = shop.transact(product, quantity, discount)
    bill = float(expected_bill(product, quantity, discount))
    assert transaction.bill.value == pytest.approx(bill, abs=tol(bill))
    assert balance.value == pytest.approx(100000 - bill, abs=tol(100000))
    assert (transaction.metadata.product, transaction.metadata.quantity) == (product, quantity)
    assert transaction.metadata.discount == discount

def test_insufficient_balance_goes_negative(shop):
    shop.activate()
    shop.topup(10000)
    _, balance = shop.transact("P003", 1)
    assert balance.value == pytest.approx(-65000, abs=tol(75000))

def test_history(shop):
    shop.activate()
    shop.topup(200000)
    shop.transact("P001", 2, "COMBO")
    shop.transact("P003", 1)
    history = shop.transactions()
    assert [(t.metadata.product, t.metadata.quantity, t.metadata.discount) for t in history] == [
        ("P001", 2, "COMBO"), ("P003", 1, None),
    ]
    assert history[0].bill.value == pytest.approx(22000, abs=tol(22000))
    assert all(t.created_at for t in history)

def test_rejected_transaction_keeps_balance(shop):
    shop.activate()
    before = shop.topup(5000)
    with pytest.raises(ApiError) as exc:
        shop.transact("P999", 1)
    assert exc.value.status == 400
    assert shop.balance().ciphertext == before.ciphertext
    assert shop.transactions() == []

def test_server_unreachable(tmp_path):
    shop = ShopClient(ClientSession.create(tmp_path / "x", "x"), "http://127.0.0.1:9")
    with pytest.raises(ApiError) as exc:
        shop.balance()
    assert exc.value.status == 0
