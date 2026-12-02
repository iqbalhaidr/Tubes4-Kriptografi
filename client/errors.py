class ClientError(Exception):
    pass

class KeyStoreError(ClientError):
    pass

class AccountError(ClientError):
    pass
