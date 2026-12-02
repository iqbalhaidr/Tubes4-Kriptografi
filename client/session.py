import binascii
import json
from pathlib import Path

from crypto import InvalidCiphertext, b64decode, b64encode

from .errors import AccountError
from .keystore import LocalKeys, has_keys
from .metadata import IDS_FILE, IdMap, Metadata

ACCOUNT_FILE = "account.json"


class ClientSession:
    def __init__(self, directory: Path, user_id: str, keys: LocalKeys):
        self.directory = directory
        self.user_id = user_id
        self.keys = keys
        self.ids = IdMap(directory / IDS_FILE)

    @classmethod
    def create(cls, directory: str | Path, user_id: str, profile: str | None = None) -> "ClientSession":
        directory = Path(directory)
        if has_keys(directory) or (directory / ACCOUNT_FILE).exists():
            raise AccountError(f"Account already exists in {directory}")
        keys = LocalKeys.generate(profile)
        keys.save(directory)
        (directory / ACCOUNT_FILE).write_text(json.dumps({"user_id": user_id, "profile": keys.context.profile.name}))
        return cls(directory, user_id, keys)

    @classmethod
    def open(cls, directory: str | Path) -> "ClientSession":
        directory = Path(directory)
        try:
            account = json.loads((directory / ACCOUNT_FILE).read_text())
        except (OSError, ValueError) as exc:
            raise AccountError(f"No account in {directory}") from exc
        keys = LocalKeys.load(directory)
        if keys.context.profile.name != account.get("profile"):
            raise AccountError("Key profile does not match account")
        return cls(directory, account["user_id"], keys)

    @classmethod
    def open_or_create(cls, directory: str | Path, user_id: str, profile: str | None = None) -> "ClientSession":
        if (Path(directory) / ACCOUNT_FILE).exists():
            return cls.open(directory)
        return cls.create(directory, user_id, profile)

    @property
    def profile(self) -> str:
        return self.keys.context.profile.name

    def public_context(self) -> str:
        return b64encode(self.keys.public_context())

    def encrypt(self, values: float | list[float]) -> str:
        return b64encode(self.keys.context.encrypt(values))

    def decrypt(self, ciphertext: str) -> list[float]:
        try:
            data = b64decode(ciphertext)
        except (binascii.Error, ValueError) as exc:
            raise InvalidCiphertext("Invalid Base64") from exc
        return self.keys.context.decrypt(data)

    def decrypt_value(self, ciphertext: str) -> float:
        return self.decrypt(ciphertext)[0]

    def encrypt_metadata(self, product: str, quantity: int, discount: str | None = None) -> str:
        return self.encrypt(self.ids.encode(product, quantity, discount))

    def decrypt_metadata(self, ciphertext: str) -> Metadata:
        return self.ids.decode(self.decrypt(ciphertext))
