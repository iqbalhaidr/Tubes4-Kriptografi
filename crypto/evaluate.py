from .context import CKKSContext
from .errors import BatchTooLarge


def evaluate_topup(ctx: CKKSContext, balance: bytes, amount: bytes) -> bytes:
    return (ctx.load(balance) + ctx.load(amount)).serialize()


def evaluate_bill(ctx: CKKSContext, quantity: bytes, price: float, discount: float = 0.0, cut: float = 0.0) -> bytes:
    bill = ctx.vector(price) * ctx.load(quantity) * ctx.vector(1 - discount) - ctx.vector(cut)
    return bill.serialize()


def evaluate_debit(ctx: CKKSContext, balance: bytes, bill: bytes) -> bytes:
    return (ctx.load(balance) - ctx.load(bill)).serialize()

def evaluate_bill_batch(
    ctx: CKKSContext, quantities: bytes, prices: list[float], discounts: list[float], cuts: list[float]
) -> bytes:
    if len(prices) > ctx.profile.poly_modulus_degree // 2:
        raise BatchTooLarge(f"Batch exceeds {ctx.profile.poly_modulus_degree // 2} slots")
    bill = ctx.vector(prices) * ctx.load(quantities) * ctx.vector([1 - d for d in discounts]) - ctx.vector(cuts)
    return bill.serialize()
