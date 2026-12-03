import pytest
import tenseal as ts

from crypto import evaluate_bill, evaluate_debit, evaluate_topup, CKKSContext, ContextMismatch, InvalidCiphertext, InvalidContext, b64decode, b64encode

from .conftest import tol


def test_transact(client, server):
    bill = evaluate_bill(server, client.encrypt(2.0), 12500, 0.1, 500)
    balance = evaluate_debit(server, client.encrypt(100000.0), bill)
    assert client.decrypt(bill)[0] == pytest.approx(22000, abs=tol(22000))
    assert client.decrypt(balance)[0] == pytest.approx(78000, abs=tol(100000))

def test_topup(client, server):
    balance = evaluate_topup(server, client.encrypt(1000.5), client.encrypt(250.25))
    assert client.decrypt(balance)[0] == pytest.approx(1250.75, abs=tol(1250))

def test_has_keys(client, server):
    assert client.ts_ctx.has_secret_key()
    assert not server.ts_ctx.has_secret_key()
    assert server.ts_ctx.has_public_key() and server.ts_ctx.has_relin_keys()
    with pytest.raises(ValueError):
        server.decrypt(client.encrypt(1.0))

def test_invalid_context():
    with pytest.raises(InvalidContext):
        CKKSContext.from_bytes(b"not a context")

def test_context_mismatch():
    ctx = ts.context(ts.SCHEME_TYPE.CKKS, 8192, coeff_mod_bit_sizes=[60, 40, 40, 60])
    ctx.global_scale = 2**40
    with pytest.raises(ContextMismatch):
        CKKSContext.from_bytes(ctx.serialize(save_secret_key=False))

def test_invalid_ciphertext(server):
    with pytest.raises(InvalidCiphertext):
        server.load(b"not a ciphertext")

def test_incompatible_ciphertext(client, server):
    one, three = client.encrypt(1.0), client.encrypt([1.0, 2.0, 3.0])
    used = evaluate_bill(server, one, 12500)
    with pytest.raises(InvalidCiphertext):
        evaluate_topup(server, one, three)
    with pytest.raises(InvalidCiphertext):
        evaluate_debit(server, one, three)
    for quantity in (three, used):
        with pytest.raises(InvalidCiphertext):
            evaluate_bill(server, quantity, 12500, 0.1, 500)
