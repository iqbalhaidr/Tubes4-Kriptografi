import base64
import binascii

from .errors import InvalidEncoding


def b64encode(data: bytes) -> str:
    if not isinstance(data, (bytes, bytearray, memoryview)):
        raise TypeError("Data must be bytes")
    return base64.b64encode(bytes(data)).decode("ascii")

def b64decode(text: str) -> bytes:
    if not isinstance(text, str):
        raise InvalidEncoding(f"Base64 must be str, got {type(text).__name__}")
    
    try:
        raw = text.encode("ascii")
    except UnicodeEncodeError as exc:
        raise InvalidEncoding("Base64 can only consist ASCII characters") from exc
    
    if not raw:
        raise InvalidEncoding("Base64 empty")
    
    try:
        return base64.b64decode(raw, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise InvalidEncoding(f"Invalid Base64: {exc}") from exc
