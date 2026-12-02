import pytest

from client import ClientSession, IdMap, MetadataError, recover_int
from crypto import b64decode


@pytest.fixture(scope="module", params=["p8192", "p16384"])
def session(request, tmp_path_factory) -> ClientSession:
    return ClientSession.create(tmp_path_factory.mktemp("alice"), "alice", request.param)

def test_ids_are_stable_and_persisted(tmp_path):
    ids = IdMap(tmp_path / "ids.json")
    assert ids.encode("KOPI-250G", 2, "HEMAT10") == [1.0, 2.0, 1.0]
    assert ids.encode("TEH-100G", 1) == [2.0, 1.0, 0.0]
    assert ids.encode("KOPI-250G", 3, "POTONG500") == [1.0, 3.0, 2.0]
    reloaded = IdMap(tmp_path / "ids.json")
    assert reloaded.products == {"KOPI-250G": 1, "TEH-100G": 2}
    assert reloaded.discounts == {"HEMAT10": 1, "POTONG500": 2}

@pytest.mark.parametrize("value, expected", [(3.0, 3), (2.9999993, 3), (4.0000008, 4), (-0.0000004, 0), (1.09, 1)])
def test_recover_int(value, expected):
    assert recover_int(value) == expected

@pytest.mark.parametrize("value", [2.5, 3.4, 0.11])
def test_recover_int_out_of_tolerance(value):
    with pytest.raises(MetadataError):
        recover_int(value)

def test_decode_with_noise(tmp_path):
    ids = IdMap(tmp_path / "ids.json")
    ids.encode("KOPI-250G", 2, "HEMAT10")
    meta = ids.decode([1.0000002, 1.9999997, 0.9999991])
    assert (meta.product, meta.quantity, meta.discount) == ("KOPI-250G", 2, "HEMAT10")
    assert meta.raw == (1.0000002, 1.9999997, 0.9999991)

def test_decode_rejects_unknown_id(tmp_path):
    ids = IdMap(tmp_path / "ids.json")
    ids.encode("KOPI-250G", 1)
    with pytest.raises(MetadataError):
        ids.decode([7.0, 1.0, 0.0])
    with pytest.raises(MetadataError):
        ids.decode([1.0, 1.0, 5.0])

@pytest.mark.parametrize("quantity", [0, -1, 1.5, True])
def test_encode_rejects_invalid_quantity(tmp_path, quantity):
    with pytest.raises(MetadataError):
        IdMap(tmp_path / "ids.json").encode("KOPI-250G", quantity)

def test_encrypted_round_trip(session):
    ciphertext = session.encrypt_metadata("KOPI-250G", 2, "HEMAT10")
    assert b64decode(ciphertext)
    meta = session.decrypt_metadata(ciphertext)
    assert (meta.product, meta.quantity, meta.discount) == ("KOPI-250G", 2, "HEMAT10")
    assert all(abs(r - round(r)) < 1e-3 for r in meta.raw)

def test_encrypted_without_discount(session):
    meta = session.decrypt_metadata(session.encrypt_metadata("TEH-100G", 5))
    assert (meta.product, meta.quantity, meta.discount) == ("TEH-100G", 5, None)

def test_mapping_survives_reopen(session):
    ciphertext = session.encrypt_metadata("GULA-1KG", 4, "POTONG500")
    reopened = ClientSession.open(session.directory)
    meta = reopened.decrypt_metadata(ciphertext)
    assert (meta.product, meta.quantity, meta.discount) == ("GULA-1KG", 4, "POTONG500")

def test_tampered_metadata_rejected(session):
    with pytest.raises(MetadataError):
        session.decrypt_metadata(session.encrypt([1.4, 2.0, 0.0]))
