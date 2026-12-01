from crypto import CKKSContext

from . import db


class AccountNotFound(Exception):
    pass

class Rejected(Exception):
    pass


def init() -> None:
    db.init_db()

def _require_account(store: db.Store, user_id: str) -> dict:
    account = store.get_account(user_id)
    if account is None:
        raise AccountNotFound("account not activated")
    return account

def activate(user_id: str, context: bytes, balance: bytes) -> None:
    ctx = CKKSContext.from_bytes(context)
    
    if ctx.ts_ctx.has_secret_key():
        raise Rejected("context must not contain a secret key")
    if not (ctx.ts_ctx.has_public_key() and ctx.ts_ctx.has_relin_keys()):
        raise Rejected("context must contain public and relinearization keys")
    ctx.load(balance)

    with db.session() as store:
        if not store.create_account(user_id, context, balance):
            raise Rejected("account already activated")

def get_balance(user_id: str) -> bytes:
    with db.session() as store:
        return _require_account(store, user_id)["balance"]
