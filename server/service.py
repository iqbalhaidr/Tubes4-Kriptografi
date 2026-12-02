from crypto import CKKSContext, evaluate_bill, evaluate_debit, evaluate_topup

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

def topup(user_id: str, amount: bytes) -> bytes:
    with db.transaction() as store:
        account = _require_account(store, user_id)
        ctx = CKKSContext.from_bytes(account["context"])
        balance = evaluate_topup(ctx, account["balance"], amount)
        store.set_balance(user_id, balance)

    return balance

def transact(
    user_id: str, product_id: str, discount_code: str | None, quantity: bytes, metadata: bytes
) -> tuple[int, bytes, bytes]:
    with db.transaction() as store:
        account = _require_account(store, user_id)
        product = store.get_product(product_id)
        if product is None:
            raise Rejected("unknown product")

        discount = {"percent": 0.0, "fixed": 0.0}
        if discount_code is not None:
            discount = store.get_discount(discount_code)
            if discount is None:
                raise Rejected("unknown discount code")

        ctx = CKKSContext.from_bytes(account["context"])
        ctx.load(metadata)
        bill = evaluate_bill(ctx, quantity, product["price"], discount["percent"], discount["fixed"])
        balance = evaluate_debit(ctx, account["balance"], bill)
        store.set_balance(user_id, balance)
        transaction_id = store.add_transaction(user_id, metadata, bill)

        return transaction_id, bill, balance

def list_transactions(user_id: str) -> list[dict]:
    with db.session() as store:
        _require_account(store, user_id)
        return store.list_transactions(user_id)




