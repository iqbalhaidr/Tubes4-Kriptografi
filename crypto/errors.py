class CryptoError(Exception):
    pass

class InvalidContext(CryptoError):
    pass

class ContextMismatch(CryptoError):
    pass

class InvalidCiphertext(CryptoError):
    pass

class BatchTooLarge(CryptoError):
    pass
