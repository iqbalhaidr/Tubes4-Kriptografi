import base64


def b64encode(data: bytes) -> str:
    return base64.b64encode(data).decode()

def b64decode(text: str) -> bytes:
    return base64.b64decode(text, validate=True)
