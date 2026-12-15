import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException
from . import database as db
from .routes import router

@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        await db.orders.create_index("orderId", unique=True)
        await db.orders.create_index("status")
        await db.users.create_index("username", unique=True)
    except Exception as e:  # API still starts if the database is down
        logging.error("Index setup failed: %s", e)
    yield

app = FastAPI(title="Warehouse Order Tracker API", lifespan=lifespan)
app.include_router(router)

def reply(code, message, **extra):
    return JSONResponse({"message": message, **extra}, status_code=code)

@app.exception_handler(RequestValidationError)
async def invalid(request: Request, exc: RequestValidationError):
    return reply(400, "Validation failed", errors=[f"{e['loc'][-1]}: {e['msg']}" for e in exc.errors()])

@app.exception_handler(HTTPException)
async def http_error(request: Request, exc: HTTPException):
    return reply(exc.status_code, exc.detail)

@app.exception_handler(Exception)
async def server_error(request: Request, exc: Exception):
    logging.error("Server error: %s", exc)
    return reply(500, "Server or database error. Please try again.")
