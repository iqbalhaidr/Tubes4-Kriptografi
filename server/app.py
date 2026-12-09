from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.openapi.utils import get_openapi
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from starlette.exceptions import HTTPException as StarletteHTTPException

from crypto import CryptoError, b64decode, b64encode

from . import service
from .service import AccountNotFound, Rejected

USER_ID_PATTERN = r"^[A-Za-z0-9_-]{1,64}$"
CIPHERTEXT = "CgEBEryXGV6hEAQDAgAAvEs...(dipotong)"
CONTEXT = "CgEBEuiRGV6hEAQDAgAA6Eg...(dipotong)"

DESCRIPTION = """
Server toko daring yang menyimpan dan mengolah saldo serta transaksi dalam bentuk ciphertext CKKS
(TenSEAL 0.3.18). Server tidak pernah memegang kunci privat, sehingga tidak dapat membaca saldo,
kuantitas, tagihan, maupun metadata.

**Format data**
- Seluruh ciphertext dan context dikirim sebagai string Base64 standar (RFC 4648).
- Ciphertext saldo, nominal, kuantitas, dan tagihan berisi 1 slot. Metadata berisi 3 slot
  `[ID produk, kuantitas, ID diskon]` yang pemetaannya hanya diketahui klien.
- Context yang dikirim saat Activate memuat parameter CKKS, public key, dan relinearization key,
  tanpa secret key.

**Error**
- Semua error berbentuk `{"error": "<pesan>"}`.
- `400`: JSON atau tipe salah, Base64 tidak valid, nilai kosong, ciphertext atau context gagal dimuat,
  ciphertext tidak kompatibel, produk atau kode diskon tidak dikenal, atau akun sudah diaktifkan.
- `404`: akun belum diaktifkan.
- Request yang ditolak tidak mengubah data apa pun.
"""

app = FastAPI(title="Toko Daring CKKS", version="1.0.0", description=DESCRIPTION)
service.init()


def user_id_field():
    return Field(pattern=USER_ID_PATTERN, description="ID akun: huruf, angka, `_`, atau `-`, 1-64 karakter.",
                 examples=["alice"])

class ActivateRequest(BaseModel):
    user_id: str = user_id_field()
    context: str = Field(description="Context CKKS publik (Base64), tanpa secret key.", examples=[CONTEXT])
    balance: str = Field(description="Ciphertext saldo awal (Base64, 1 slot).", examples=[CIPHERTEXT])

class TopupRequest(BaseModel):
    user_id: str = user_id_field()
    amount: str = Field(description="Ciphertext nominal pengisian saldo (Base64, 1 slot).", examples=[CIPHERTEXT])

class TransactRequest(BaseModel):
    user_id: str = user_id_field()
    product_id: str = Field(description="ID produk pada katalog server (plaintext).", examples=["P001"])
    discount_code: str | None = Field(None, description="Kode diskon (plaintext), atau `null` tanpa diskon.",
                                      examples=["COMBO"])
    quantity: str = Field(description="Ciphertext kuantitas (Base64, 1 slot).", examples=[CIPHERTEXT])
    metadata: str = Field(description="Ciphertext metadata `[ID produk, kuantitas, ID diskon]` (Base64, 3 slot). "
                                      "Disimpan apa adanya tanpa dibuka.", examples=[CIPHERTEXT])

class ActivateResponse(BaseModel):
    user_id: str = Field(examples=["alice"])
    status: str = Field(description="Selalu `activated`.", examples=["activated"])
    balance: str = Field(description="Ciphertext saldo awal yang tersimpan (Base64).", examples=[CIPHERTEXT])

class BalanceResponse(BaseModel):
    user_id: str = Field(examples=["alice"])
    balance: str = Field(description="Ciphertext saldo terkini (Base64, 1 slot).", examples=[CIPHERTEXT])

class TransactResponse(BaseModel):
    transaction_id: int = Field(description="ID transaksi, naik berurutan.", examples=[1])
    bill: str = Field(description="Ciphertext tagihan p × q × (1 − d) − k (Base64, 1 slot).", examples=[CIPHERTEXT])
    balance: str = Field(description="Ciphertext saldo setelah dipotong tagihan (Base64, 1 slot). Dapat bernilai "
                                     "negatif setelah didekripsi.", examples=[CIPHERTEXT])

class Transaction(BaseModel):
    transaction_id: int = Field(examples=[1])
    created_at: str = Field(description="Waktu transaksi (UTC, ISO 8601).", examples=["2026-12-03T10:15:00Z"])
    metadata: str = Field(description="Ciphertext metadata yang dikirim klien (Base64, 3 slot).", examples=[CIPHERTEXT])
    bill: str = Field(description="Ciphertext tagihan (Base64, 1 slot).", examples=[CIPHERTEXT])

class TransactionsResponse(BaseModel):
    user_id: str = Field(examples=["alice"])
    transactions: list[Transaction] = Field(description="Riwayat transaksi, urut menurut `transaction_id`. "
                                                        "Kosong jika belum ada transaksi.")

class ErrorResponse(BaseModel):
    error: str = Field(description="Pesan kesalahan.", examples=["invalid base64"])


def bad_request(description: str) -> dict:
    return {400: {"model": ErrorResponse, "description": description}}

NOT_FOUND = {404: {"model": ErrorResponse, "description": "Akun belum diaktifkan."}}


@app.exception_handler(RequestValidationError)
async def invalid_request(request: Request, exc: RequestValidationError):
    return JSONResponse({"error": "invalid request"}, status_code=400)

@app.exception_handler(StarletteHTTPException)
async def http_error(request: Request, exc: StarletteHTTPException):
    return JSONResponse({"error": exc.detail}, status_code=exc.status_code)

@app.exception_handler(Rejected)
@app.exception_handler(CryptoError)
async def bad_request_error(request: Request, exc: Exception):
    return JSONResponse({"error": str(exc)}, status_code=400)

@app.exception_handler(AccountNotFound)
async def account_not_found(request: Request, exc: AccountNotFound):
    return JSONResponse({"error": str(exc)}, status_code=404)


def decode(text: str) -> bytes:
    try:
        data = b64decode(text)
    except ValueError:
        raise HTTPException(400, "invalid base64")
    if not data:
        raise HTTPException(400, "empty value")
    return data


@app.post("/activate", status_code=201, response_model=ActivateResponse, summary="Activate",
          response_description="Akun berhasil diaktifkan.",
          responses=bad_request("Muatan tidak valid, context berisi secret key atau tidak memuat public key dan "
                                "relinearization key, ciphertext saldo gagal dimuat, atau akun sudah diaktifkan."))
def activate(req: ActivateRequest):
    """Mendaftarkan akun baru beserta context publik dan saldo awal terenkripsi. Hanya dapat dilakukan sekali per
    `user_id`."""
    service.activate(req.user_id, decode(req.context), decode(req.balance))
    return {"user_id": req.user_id, "status": "activated", "balance": req.balance}

@app.get("/balance", response_model=BalanceResponse, summary="CheckBalance",
         response_description="Ciphertext saldo terkini.",
         responses={**bad_request("`user_id` tidak ada atau melanggar pola."), **NOT_FOUND})
def check_balance(user_id: str = Query(pattern=USER_ID_PATTERN, description="ID akun.", examples=["alice"])):
    """Mengembalikan ciphertext saldo terkini. Klien mendekripsinya dengan kunci privat."""
    return {"user_id": user_id, "balance": b64encode(service.get_balance(user_id))}

@app.post("/topup", response_model=BalanceResponse, summary="Topup",
          response_description="Ciphertext saldo setelah ditambah nominal.",
          responses={**bad_request("Muatan tidak valid, atau ciphertext nominal gagal dimuat atau tidak kompatibel "
                                   "dengan saldo."), **NOT_FOUND})
def topup(req: TopupRequest):
    """Menambahkan nominal terenkripsi ke saldo terenkripsi secara homomorfik dan mengembalikan saldo baru."""
    balance = service.topup(req.user_id, decode(req.amount))
    return {"user_id": req.user_id, "balance": b64encode(balance)}

@app.post("/transact", status_code=201, response_model=TransactResponse, summary="Transact",
          response_description="Transaksi dicatat, berisi ID transaksi, tagihan, dan saldo baru.",
          responses={**bad_request("Muatan tidak valid, produk atau kode diskon tidak dikenal, atau ciphertext "
                                   "kuantitas atau metadata gagal dimuat atau tidak kompatibel."), **NOT_FOUND})
def transact(req: TransactRequest):
    """Menghitung tagihan `p × q × (1 − d) − k` atas ciphertext kuantitas, dengan harga `p`, diskon `d`, dan potongan
    `k` diambil dari katalog server. Saldo dipotong tagihan meskipun tidak mencukupi. Saldo baru dan riwayat
    `(metadata, tagihan)` disimpan secara atomik.

    Urutan pemeriksaan: JSON dan tipe (400), Base64 (400), akun (404), produk dan kode diskon (400), lalu ciphertext
    (400)."""
    transaction_id, bill, balance = service.transact(
        req.user_id, req.product_id, req.discount_code, decode(req.quantity), decode(req.metadata)
    )
    return {"transaction_id": transaction_id, "bill": b64encode(bill), "balance": b64encode(balance)}

@app.get("/transactions", response_model=TransactionsResponse, summary="GetTransact",
         response_description="Riwayat transaksi akun.",
         responses={**bad_request("`user_id` tidak ada atau melanggar pola."), **NOT_FOUND})
def get_transactions(user_id: str = Query(pattern=USER_ID_PATTERN, description="ID akun.", examples=["alice"])):
    """Mengembalikan seluruh riwayat transaksi akun dalam bentuk terenkripsi."""
    transactions = [
        {
            "transaction_id": t["transaction_id"],
            "created_at": t["created_at"],
            "metadata": b64encode(t["metadata"]),
            "bill": b64encode(t["bill"]),
        }
        for t in service.list_transactions(user_id)
    ]
    return {"user_id": user_id, "transactions": transactions}


def openapi() -> dict:
    if app.openapi_schema is None:
        schema = get_openapi(title=app.title, version=app.version, description=app.description, routes=app.routes)
        for path in schema["paths"].values():
            for operation in path.values():
                operation["responses"].pop("422", None)
        for name in ("HTTPValidationError", "ValidationError"):
            schema["components"]["schemas"].pop(name, None)
        app.openapi_schema = schema
    return app.openapi_schema

app.openapi = openapi
