from .context import CKKSContext


def evaluate_topup(ctx: CKKSContext, balance: bytes, amount: bytes) -> bytes:
    return (ctx.load(balance) + ctx.load(amount)).serialize()

def evaluate_bill(ctx: CKKSContext, quantity: bytes, price: float, discount: float = 0.0, cut: float = 0.0) -> bytes:
    bill = ctx.vector(price) * ctx.load(quantity) * ctx.vector(1 - discount) - ctx.vector(cut)
    return bill.serialize()

def evaluate_debit(ctx: CKKSContext, balance: bytes, bill: bytes) -> bytes:
    return (ctx.load(balance) - ctx.load(bill)).serialize()
