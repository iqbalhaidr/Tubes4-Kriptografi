from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from starlette.exceptions import HTTPException as StarletteHTTPException

from crypto import CryptoError, b64decode, b64encode

from . import service
from .service import AccountNotFound, Rejected

USER_ID_PATTERN = r"^[A-Za-z0-9_-]{1,64}$"


app = FastAPI()
service.init()

class ActivateRequest(BaseModel):
    user_id: str = Field(pattern=USER_ID_PATTERN)
    context: str
    balance: str


@app.exception_handler(RequestValidationError)
async def invalid_request(request: Request, exc: RequestValidationError):
    return JSONResponse({"error": "invalid request"}, status_code=400)

@app.exception_handler(StarletteHTTPException)
async def http_error(request: Request, exc: StarletteHTTPException):
    return JSONResponse({"error": exc.detail}, status_code=exc.status_code)

@app.exception_handler(Rejected)
@app.exception_handler(CryptoError)
async def bad_request(request: Request, exc: Exception):
    return JSONResponse({"error": str(exc)}, status_code=400)

@app.exception_handler(AccountNotFound)
async def account_not_found(request: Request, exc: AccountNotFound):
    return JSONResponse({"error": str(exc)}, status_code=404)


def decode(text: str) -> bytes:
    try:
        return b64decode(text)
    except ValueError:
        raise HTTPException(400, "invalid base64")


@app.post("/activate", status_code=201)
def activate(req: ActivateRequest):
    service.activate(req.user_id, decode(req.context), decode(req.balance))
    return {"user_id": req.user_id, "status": "activated", "balance": req.balance}

@app.get("/balance")
def check_balance(user_id: str = Query(pattern=USER_ID_PATTERN)):
    return {"user_id": user_id, "balance": b64encode(service.get_balance(user_id))}
