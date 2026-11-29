from functools import cache

import tenseal as ts

from .config import CKKSProfile, get_profile, load_profiles
from .errors import ContextMismatch, InvalidCiphertext, InvalidContext


def _new_context(profile: CKKSProfile) -> ts.Context:
    ctx = ts.context(
        ts.SCHEME_TYPE.CKKS,
        poly_modulus_degree=profile.poly_modulus_degree,
        coeff_mod_bit_sizes=list(profile.coeff_mod_bit_sizes),
    )
    ctx.global_scale = profile.scale
    return ctx

@cache
def _parms_id(profile: CKKSProfile) -> tuple[int, ...]:
    return tuple(_new_context(profile).seal_context().data.key_parms_id())

class CKKSContext:
    def __init__(self, ctx: ts.Context, profile: CKKSProfile):
        self.ts_ctx = ctx
        self.profile = profile

    @classmethod
    def generate(cls, profile: str | None = None) -> "CKKSContext":
        prof = get_profile(profile)
        ctx = _new_context(prof)
        ctx.generate_relin_keys()
        return cls(ctx, prof)

    @classmethod
    def from_bytes(cls, data: bytes) -> "CKKSContext":
        try:
            ctx = ts.context_from(data)
        except Exception as exc:
            raise InvalidContext("Cannot load context") from exc
        parms_id = tuple(ctx.seal_context().data.key_parms_id())
        for prof in load_profiles().values():
            if parms_id == _parms_id(prof) and ctx.global_scale == prof.scale:
                return cls(ctx, prof)
        raise ContextMismatch("Context parameters match no profile")

    def public_bytes(self) -> bytes:
        return self.ts_ctx.serialize(save_secret_key=False)

    def secret_bytes(self) -> bytes:
        return self.ts_ctx.serialize(save_secret_key=True)

    def vector(self, values: float | list[float]) -> ts.CKKSVector:
        return ts.ckks_vector(self.ts_ctx, values if isinstance(values, list) else [values])

    def encrypt(self, values: float | list[float]) -> bytes:
        return self.vector(values).serialize()

    def load(self, data: bytes) -> ts.CKKSVector:
        try:
            return ts.ckks_vector_from(self.ts_ctx, data)
        except Exception as exc:
            raise InvalidCiphertext("Cannot load ciphertext") from exc

    def decrypt(self, data: bytes) -> list[float]:
        return self.load(data).decrypt()
