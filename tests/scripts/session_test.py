import pytest

from client import AccountError, ClientSession
from crypto import CKKSContext, InvalidCiphertext, b64decode, b64encode, evaluate_bill, evaluate_debit, evaluate_topup

from .conftest import tol


@pytest.fixture(params=["p8192", "p16384"])
def session(request, tmp_path) -> ClientSession:
    return ClientSession.create(tmp_path / "alice", "alice", request.param)

def test_create_writes_account(session):
    assert sorted(p.name for p in session.directory.iterdir()) == sorted(
        ["account.json", "params.bin", "secret.key", "public.key", "relin.key"]
    )

def test_reopen_keeps_keys(session):
    reopened = ClientSession.open(session.directory)
    assert reopened.user_id == "alice" and reopened.profile == session.profile
    assert reopened.keys.files() == session.keys.files()
    assert reopened.decrypt_value(session.encrypt(4321.5)) == pytest.approx(4321.5, abs=tol(4321.5))

def test_open_or_create_does_not_regenerate(session):
    reopened = ClientSession.open_or_create(session.directory, "alice")
    assert reopened.keys.files() == session.keys.files()

def test_create_twice_rejected(session):
    with pytest.raises(AccountError):
        ClientSession.create(session.directory, "alice")

def test_open_missing_account(tmp_path):
    with pytest.raises(AccountError):
        ClientSession.open(tmp_path / "nobody")

def test_encrypt_decrypt_vector(session):
    values = [12.0, 3.0, 7.0]
    assert session.decrypt(session.encrypt(values))[:3] == pytest.approx(values, abs=tol(12))

def test_public_context_has_no_secret(session):
    server = CKKSContext.from_bytes(b64decode(session.public_context()))
    assert not server.ts_ctx.has_secret_key() and server.ts_ctx.has_relin_keys()

def test_server_round_trip(session):
    server = CKKSContext.from_bytes(b64decode(session.public_context()))
    balance = evaluate_topup(server, b64decode(session.encrypt(0.0)), b64decode(session.encrypt(100000.0)))
    bill = evaluate_bill(server, b64decode(session.encrypt(2.0)), 12500, 0.1, 500)
    balance = b64encode(evaluate_debit(server, balance, bill))
    assert session.decrypt_value(b64encode(bill)) == pytest.approx(22000, abs=tol(22000))
    assert session.decrypt_value(balance) == pytest.approx(78000, abs=tol(100000))

def test_negative_balance(session):
    server = CKKSContext.from_bytes(b64decode(session.public_context()))
    bill = evaluate_bill(server, b64decode(session.encrypt(1.0)), 12500)
    balance = b64encode(evaluate_debit(server, b64decode(session.encrypt(10000.0)), bill))
    assert session.decrypt_value(balance) == pytest.approx(-2500, abs=tol(12500))

def test_invalid_base64(session):
    with pytest.raises(InvalidCiphertext):
        session.decrypt("not base64!")

def test_invalid_ciphertext(session):
    with pytest.raises(InvalidCiphertext):
        session.decrypt(b64encode(b"not a ciphertext"))
