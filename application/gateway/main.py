from contextlib import asynccontextmanager
import os
from pathlib import Path

import httpx
from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from application.common.telemetry import install_telemetry
from application.common.models import OrderInput

ORDER_URL = os.getenv("ORDER_SERVICE_URL", "http://127.0.0.1:8001").rstrip("/")
STATIC = Path(__file__).parent / "static"


@asynccontextmanager
async def lifespan(app):
    async with httpx.AsyncClient(base_url=ORDER_URL, timeout=8, trust_env=False) as client:
        app.state.client = client
        yield


app = FastAPI(title="OrderHub API Gateway", version="1.0.0", lifespan=lifespan)
install_telemetry(app, "api-gateway")
app.mount("/static", StaticFiles(directory=STATIC), name="static")


async def forward(request, method, path, payload=None):
    try:
        kwargs = {"headers": {"X-Request-ID": request.state.request_id}}
        if payload is not None:
            kwargs["json"] = payload
        response = await request.app.state.client.request(method, path, **kwargs)
        return JSONResponse(response.json(), status_code=response.status_code)
    except (httpx.RequestError, ValueError):
        raise HTTPException(status_code=503, detail="Order service unavailable")


@app.get("/", include_in_schema=False)
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/health")
def health():
    return {"status": "healthy", "service": "api-gateway"}


@app.get("/ready")
async def ready(request: Request):
    try:
        response = await request.app.state.client.get("/ready", timeout=5)
        if response.status_code != 200:
            raise HTTPException(status_code=503, detail="Order service not ready")
        return {"status": "ready", "service": "api-gateway", "database": response.json().get("database")}
    except (httpx.RequestError, ValueError):
        raise HTTPException(status_code=503, detail="Order service unavailable")


@app.get("/products")
async def products(request: Request):
    return await forward(request, "GET", "/products")


@app.get("/orders")
async def orders(request: Request):
    return await forward(request, "GET", "/orders")


@app.post("/orders", status_code=201)
async def create_order(request: Request, payload: OrderInput):
    return await forward(request, "POST", "/orders", payload.model_dump())
