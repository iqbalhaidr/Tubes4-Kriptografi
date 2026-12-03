class ClientError(Exception):
    pass

class KeyStoreError(ClientError):
    pass

class AccountError(ClientError):
    pass

class MetadataError(ClientError):
    pass

class ApiError(ClientError):
    def __init__(self, status: int, message: str):
        super().__init__(f"{status}: {message}")
        self.status = status
        self.message = message
