import pytest

from crypto import CKKSContext, load_profiles


def tol(reference: float) -> float:
    return 1e-2 + 1e-6 * abs(reference)

@pytest.fixture(scope="session", params=sorted(load_profiles()))
def client(request) -> CKKSContext:
    return CKKSContext.generate(request.param)

@pytest.fixture(scope="session")
def server(client) -> CKKSContext:
    return CKKSContext.from_bytes(client.public_bytes())
