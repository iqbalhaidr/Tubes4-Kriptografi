import io
import os
import re
import shutil
import tempfile
import zipfile
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from crypto import CryptoError, get_profile, load_profiles

from .api import DEFAULT_URL, Encrypted, ShopClient, Transaction
from .catalog import DISCOUNTS, PRODUCTS
from .errors import AccountError, ApiError, ClientError
from .keystore import KEY_FILES
from .metadata import IDS_FILE
from .session import ACCOUNT_FILE, ClientSession

ROOT = Path(__file__).resolve().parent
DATA_DIR = Path(os.environ.get("CLIENT_DATA", ROOT.parent / "client_data"))
SERVER_URL = os.environ.get("SHOP_URL", DEFAULT_URL)
USER_ID_PATTERN = r"^[A-Za-z0-9_-]{1,64}$"
PREVIEW = 48

app = FastAPI()
state: dict[str, ShopClient | None] = {"shop": None}


class AccountRequest(BaseModel):
    user_id: str = Field(pattern=USER_ID_PATTERN)
    profile: str | None = None

class TopupRequest(BaseModel):
    amount: float

class TransactRequest(BaseModel):
    product: str
    quantity: int = Field(gt=0)
    discount: str | None = None


@app.exception_handler(ApiError)
async def api_error(request: Request, exc: ApiError):
    return JSONResponse({"error": exc.message, "source": "server"}, status_code=exc.status or 502)

@app.exception_handler(ClientError)
@app.exception_handler(CryptoError)
async def client_error(request: Request, exc: Exception):
    return JSONResponse({"error": str(exc), "source": "client"}, status_code=400)


@app.middleware("http")
async def no_cache(request: Request, call_next):
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-cache"
    return response


def shop() -> ShopClient:
    if state["shop"] is None:
        raise AccountError("No account selected")
    return state["shop"]

def select(session: ClientSession) -> dict:
    state["shop"] = ShopClient(session, SERVER_URL)
    return account_info()

def preview(text: str) -> str:
    return f"{text[:PREVIEW // 2]}…{text[-PREVIEW // 2:]}"

def encrypted(value: Encrypted) -> dict:
    return {"value": value.value, "preview": preview(value.ciphertext), "length": len(value.ciphertext)}

def transaction(t: Transaction) -> dict:
    return {
        "transaction_id": t.transaction_id,
        "created_at": t.created_at,
        "product": t.metadata.product,
        "quantity": t.metadata.quantity,
        "discount": t.metadata.discount,
        "metadata_raw": t.metadata.raw,
        "metadata_preview": preview(t.metadata_ciphertext),
        "metadata_length": len(t.metadata_ciphertext),
        "bill": encrypted(t.bill),
    }


@app.get("/api/config")
def config():
    return {
        "server_url": SERVER_URL,
        "profiles": sorted(load_profiles()),
        "default_profile": get_profile().name,
        "products": {k: float(v) for k, v in PRODUCTS.items()},
        "discounts": {k: {"percent": float(p), "fixed": float(f)} for k, (p, f) in DISCOUNTS.items()},
        "accounts": sorted(p.parent.name for p in DATA_DIR.glob(f"*/{ACCOUNT_FILE}")),
    }

@app.get("/api/account")
def account_info():
    session = shop().session
    return {
        "user_id": session.user_id,
        "profile": session.profile,
        "directory": str(session.directory),
        "files": {name: len(data) for name, data in session.keys.files().items()},
    }

@app.post("/api/account", status_code=201)
def create_account(req: AccountRequest):
    return select(ClientSession.create(DATA_DIR / req.user_id, req.user_id, req.profile))

@app.post("/api/account/open")
def open_account(req: AccountRequest):
    return select(ClientSession.open(DATA_DIR / req.user_id))

@app.post("/api/activate", status_code=201)
def activate():
    return {"balance": encrypted(shop().activate())}

@app.get("/api/balance")
def balance():
    return {"balance": encrypted(shop().balance())}

@app.post("/api/topup")
def topup(req: TopupRequest):
    current = shop()
    result = current.topup(req.amount)
    amount = current.last_request["amount"]
    return {"amount": {"value": req.amount, "preview": preview(amount), "length": len(amount)}, "balance": encrypted(result)}

@app.post("/api/transact", status_code=201)
def transact(req: TransactRequest):
    result, balance = shop().transact(req.product, req.quantity, req.discount)
    return {"transaction": transaction(result), "balance": encrypted(balance)}

@app.get("/api/transactions")
def transactions():
    return {"transactions": [transaction(t) for t in shop().transactions()]}

@app.get("/api/keys/export")
def export_keys():
    session = shop().session
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for name in (*KEY_FILES, ACCOUNT_FILE, IDS_FILE):
            if (session.directory / name).is_file():
                archive.write(session.directory / name, name)
    headers = {"Content-Disposition": f'attachment; filename="{session.user_id}-keys.zip"'}
    return Response(buffer.getvalue(), media_type="application/zip", headers=headers)

@app.post("/api/keys/import", status_code=201)
async def import_keys(request: Request):
    allowed = {*KEY_FILES, ACCOUNT_FILE, IDS_FILE}
    with tempfile.TemporaryDirectory() as tmp:
        try:
            with zipfile.ZipFile(io.BytesIO(await request.body())) as archive:
                for name in set(archive.namelist()) & allowed:
                    (Path(tmp) / name).write_bytes(archive.read(name))
        except zipfile.BadZipFile as exc:
            raise AccountError("Invalid zip file") from exc
        user_id = ClientSession.open(tmp).user_id
        if not re.fullmatch(USER_ID_PATTERN, user_id):
            raise AccountError("Invalid user_id in account.json")
        target = DATA_DIR / user_id
        if target.exists():
            raise AccountError(f"Account {user_id} already exists")
        shutil.copytree(tmp, target)
    return select(ClientSession.open(target))

@app.post("/api/logout")
def logout():
    state["shop"] = None
    return {"status": "logged out"}

app.mount("/", StaticFiles(directory=ROOT / "static", html=True, check_dir=False), name="static")
