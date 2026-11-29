import tomllib
from dataclasses import dataclass
from functools import cache
from pathlib import Path

CONFIG_PATH = Path(__file__).resolve().parent.parent / "config" / "ckks_profiles.toml"


@dataclass(frozen=True)
class CKKSProfile:
    name: str
    poly_modulus_degree: int
    coeff_mod_bit_sizes: tuple[int, ...]
    scale_bits: int

    @property
    def scale(self) -> float:
        return 2.0**self.scale_bits

@cache
def _load() -> tuple[dict[str, CKKSProfile], str]:
    data = tomllib.loads(CONFIG_PATH.read_text())
    profiles = {
        name: CKKSProfile(name, p["poly_modulus_degree"], tuple(p["coeff_mod_bit_sizes"]), p["scale_bits"])
        for name, p in data["profiles"].items()
    }
    return profiles, data["default"]

def load_profiles() -> dict[str, CKKSProfile]:
    return _load()[0]

def get_profile(name: str | None = None) -> CKKSProfile:
    profiles, default = _load()
    return profiles[name or default]
