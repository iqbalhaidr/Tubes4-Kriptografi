import pytest

from client import KEY_FILES, KeyStoreError, LocalKeys, has_keys
from client.keystore import _PUBLIC_CTX, _RK, _parse, _take
from crypto import CKKSContext, ContextMismatch, InvalidContext, evaluate_bill, evaluate_debit

from .conftest import tol


@pytest.fixture(scope="module", params=["p8192", "p16384"])
def keys(request) -> LocalKeys:
    return LocalKeys.generate(request.param)

def test_save_creates_four_files(keys, tmp_path):
    keys.save(tmp_path)
    assert has_keys(tmp_path)
    assert sorted(p.name for p in tmp_path.iterdir()) == sorted(KEY_FILES)

def test_reload_keeps_keys(keys, tmp_path):
    keys.save(tmp_path)
    reloaded = LocalKeys.load(tmp_path)
    assert reloaded.files() == keys.files()
    assert reloaded.public_context() == keys.public_context()
    assert reloaded.context.profile == keys.context.profile

def test_reload_decrypts_old_ciphertext(keys, tmp_path):
    ciphertext = keys.context.encrypt(12345.67)
    keys.save(tmp_path)
    assert LocalKeys.load(tmp_path).context.decrypt(ciphertext)[0] == pytest.approx(12345.67, abs=tol(12345.67))

def test_server_evaluates_with_public_context(keys):
    server = CKKSContext.from_bytes(keys.public_context())
    assert not server.ts_ctx.has_secret_key()
    assert server.ts_ctx.has_public_key() and server.ts_ctx.has_relin_keys()
    bill = evaluate_bill(server, keys.context.encrypt(2.0), 12500, 0.1, 500)
    balance = evaluate_debit(server, keys.context.encrypt(100000.0), bill)
    assert keys.context.decrypt(bill)[0] == pytest.approx(22000, abs=tol(22000))
    assert keys.context.decrypt(balance)[0] == pytest.approx(78000, abs=tol(100000))

def test_public_context_keeps_relin_key(keys):
    server = CKKSContext.from_bytes(keys.public_context())
    assert _take(_parse(_take(_parse(server.public_bytes()), _PUBLIC_CTX)), _RK) == keys.relin

def test_params_has_no_key(keys):
    assert len(keys.params) < 1024
    for blob in (keys.secret, keys.public, keys.relin):
        assert blob[16:80] not in keys.params

def test_missing_file(keys, tmp_path):
    keys.save(tmp_path)
    (tmp_path / "secret.key").unlink()
    assert not has_keys(tmp_path)
    with pytest.raises(KeyStoreError):
        LocalKeys.load(tmp_path)

def test_secret_from_other_account(keys, tmp_path):
    keys.save(tmp_path / "mine")
    LocalKeys.generate(keys.context.profile.name).save(tmp_path / "other")
    (tmp_path / "mine" / "secret.key").write_bytes((tmp_path / "other" / "secret.key").read_bytes())
    with pytest.raises(KeyStoreError):
        LocalKeys.load(tmp_path / "mine")

def test_corrupt_params(keys, tmp_path):
    keys.save(tmp_path)
    (tmp_path / "params.bin").write_bytes(b"garbage")
    with pytest.raises((KeyStoreError, InvalidContext, ContextMismatch)):
        LocalKeys.load(tmp_path)

def test_public_context_cannot_be_exported(keys):
    with pytest.raises(KeyStoreError):
        LocalKeys.from_context(CKKSContext.from_bytes(keys.public_context()))
