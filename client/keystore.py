from dataclasses import dataclass
from functools import cached_property
from pathlib import Path

from crypto import CKKSContext

from .errors import KeyStoreError

PARAMS, SECRET, PUBLIC, RELIN = "params.bin", "secret.key", "public.key", "relin.key"
KEY_FILES = (PARAMS, SECRET, PUBLIC, RELIN)

_ENC_PARAMS, _PUBLIC_CTX, _PRIVATE_CTX = 1, 2, 3
_PK, _RK, _GK = 1, 4, 5
_SK = 1
_VARINT, _FIXED64, _BYTES = 0, 1, 2


def _read_varint(buf: bytes, i: int) -> tuple[int, int]:
    value = shift = 0
    while i < len(buf):
        byte = buf[i]
        i += 1
        value |= (byte & 0x7F) << shift
        shift += 7
        if byte < 0x80:
            return value, i
    raise KeyStoreError("Truncated varint")

def _write_varint(value: int) -> bytes:
    out = bytearray()
    while value > 0x7F:
        out.append(value & 0x7F | 0x80)
        value >>= 7
    out.append(value)
    return bytes(out)

def _parse(buf: bytes) -> list[tuple[int, int, int | bytes]]:
    fields, i = [], 0
    while i < len(buf):
        key, i = _read_varint(buf, i)
        number, wire = key >> 3, key & 7
        if wire == _VARINT:
            value, i = _read_varint(buf, i)
        elif wire == _FIXED64:
            value, i = buf[i : i + 8], i + 8
        elif wire == _BYTES:
            size, i = _read_varint(buf, i)
            value, i = buf[i : i + size], i + size
        else:
            raise KeyStoreError(f"Unsupported wire type {wire}")
        if i > len(buf):
            raise KeyStoreError("Truncated field")
        fields.append((number, wire, value))
    return fields

def _encode(fields: list[tuple[int, int, int | bytes]]) -> bytes:
    out = bytearray()
    for number, wire, value in sorted(fields, key=lambda f: f[0]):
        out += _write_varint(number << 3 | wire)
        if wire == _VARINT:
            out += _write_varint(value)
        elif wire == _FIXED64:
            out += value
        else:
            out += _write_varint(len(value)) + value
    return bytes(out)

def _take(fields: list, number: int) -> bytes | None:
    return next((v for n, w, v in fields if n == number and w == _BYTES), None)

def _without(fields: list, *numbers: int) -> list:
    return [f for f in fields if f[0] not in numbers]

def _split(ctx: CKKSContext) -> dict[str, bytes]:
    if not ctx.ts_ctx.has_secret_key() or not ctx.ts_ctx.has_relin_keys():
        raise KeyStoreError("Context must hold secret and relin keys")
    top = _parse(ctx.public_bytes())
    public = _parse(_take(top, _PUBLIC_CTX) or b"")
    private = _parse(_take(_parse(ctx.secret_bytes()), _PRIVATE_CTX) or b"")
    params = _without(top, _PUBLIC_CTX) + [(_PUBLIC_CTX, _BYTES, _encode(_without(public, _PK, _RK, _GK)))]
    return {PARAMS: _encode(params), SECRET: _take(private, _SK), PUBLIC: _take(public, _PK), RELIN: _take(public, _RK)}

def _join(params: bytes, pk: bytes, rk: bytes | None = None, sk: bytes | None = None) -> bytes:
    top = _parse(params)
    if not _take(top, _ENC_PARAMS):
        raise KeyStoreError("Missing encryption parameters")
    public = _parse(_take(top, _PUBLIC_CTX) or b"") + [(_PK, _BYTES, pk)]
    if rk is not None:
        public.append((_RK, _BYTES, rk))
    fields = _without(top, _PUBLIC_CTX, _PRIVATE_CTX) + [(_PUBLIC_CTX, _BYTES, _encode(public))]
    if sk is not None:
        fields.append((_PRIVATE_CTX, _BYTES, _encode([(_SK, _BYTES, sk)])))
    return _encode(fields)

def has_keys(directory: str | Path) -> bool:
    return all((Path(directory) / name).is_file() for name in KEY_FILES)


@dataclass(frozen=True)
class LocalKeys:
    params: bytes
    secret: bytes
    public: bytes
    relin: bytes

    @classmethod
    def generate(cls, profile: str | None = None) -> "LocalKeys":
        return cls.from_context(CKKSContext.generate(profile))

    @classmethod
    def from_context(cls, ctx: CKKSContext) -> "LocalKeys":
        parts = _split(ctx)
        return cls(*(parts[name] for name in KEY_FILES))

    @classmethod
    def load(cls, directory: str | Path) -> "LocalKeys":
        directory = Path(directory)
        missing = [name for name in KEY_FILES if not (directory / name).is_file()]
        if missing:
            raise KeyStoreError(f"Missing key files: {', '.join(missing)}")
        keys = cls(*((directory / name).read_bytes() for name in KEY_FILES))
        keys.validate()
        return keys

    def files(self) -> dict[str, bytes]:
        return dict(zip(KEY_FILES, (self.params, self.secret, self.public, self.relin)))

    def save(self, directory: str | Path) -> None:
        directory = Path(directory)
        directory.mkdir(parents=True, exist_ok=True)
        for name, content in self.files().items():
            tmp = directory / f"{name}.tmp"
            tmp.write_bytes(content)
            tmp.replace(directory / name)

    def public_context(self) -> bytes:
        return _join(self.params, self.public, rk=self.relin)

    @cached_property
    def context(self) -> CKKSContext:
        return CKKSContext.from_bytes(_join(self.params, self.public, sk=self.secret))

    def validate(self) -> None:
        server = CKKSContext.from_bytes(self.public_context())
        if server.ts_ctx.has_secret_key() or not server.ts_ctx.has_relin_keys():
            raise KeyStoreError("Malformed public context")
        try:
            value = self.context.decrypt(self.context.encrypt(1234.5))[0]
        except Exception as exc:
            raise KeyStoreError("Secret key cannot decrypt") from exc
        if abs(value - 1234.5) > 1e-2:
            raise KeyStoreError("Secret key and public key are not a pair")
