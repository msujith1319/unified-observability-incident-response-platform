from contextlib import asynccontextmanager
from datetime import datetime, timezone
import logging
from uuid import uuid4

from fastapi import FastAPI, HTTPException
from application.common.models import OrderInput

from application.common.telemetry import install_telemetry
from application.order_service import database as db

logger = logging.getLogger("uvicorn.error")


@asynccontextmanager
async def lifespan(app):
    db.initialize()
    yield


app = FastAPI(title="Order Service", version="1.0.0", lifespan=lifespan)
install_telemetry(app, "order-service")


@app.get("/health")
def health():
    return {"status": "healthy", "service": "order-service"}


@app.get("/ready")
def ready():
    try:
        with db.connect() as conn:
            conn.execute("SELECT 1").fetchone()
    except Exception:
        raise HTTPException(status_code=503, detail="Database unavailable")
    return {"status": "ready", "service": "order-service", "database": db.MODE}


@app.get("/products")
def products():
    try:
        with db.connect() as conn:
            return [dict(row) for row in conn.execute(
                "SELECT id, name, category, price_pence FROM products ORDER BY id"
            ).fetchall()]
    except Exception:
        logger.error("Product query failed", exc_info=True)
        raise HTTPException(status_code=503, detail="Database unavailable")


@app.get("/orders")
def orders():
    try:
        with db.connect() as conn:
            rows = conn.execute("SELECT * FROM orders ORDER BY created_at DESC, id DESC LIMIT 200").fetchall()
            return [dict(row) | {"total_pence": row["quantity"] * row["unit_price_pence"]} for row in rows]
    except Exception:
        logger.error("Order query failed", exc_info=True)
        raise HTTPException(status_code=503, detail="Database unavailable")


@app.post("/orders", status_code=201)
def create_order(payload: OrderInput):
    try:
        with db.connect() as conn:
            product = conn.execute(db.statement(
                "SELECT * FROM products WHERE id=?"
            ), (payload.product_id,)).fetchone()
            if product is None:
                raise HTTPException(status_code=404, detail="Product not found")
            record = {
                "id": str(uuid4()),
                "customer": payload.customer,
                "product_id": product["id"],
                "product_name": product["name"],
                "quantity": payload.quantity,
                "unit_price_pence": product["price_pence"],
                "status": "confirmed",
                "created_at": datetime.now(timezone.utc).isoformat(),
            }
            conn.execute(db.statement("""
                INSERT INTO orders (id,customer,product_id,product_name,quantity,unit_price_pence,status,created_at)
                VALUES (?,?,?,?,?,?,?,?)
            """), tuple(record.values()))
            return record | {"total_pence": payload.quantity * product["price_pence"]}
    except HTTPException:
        raise
    except Exception:
        logger.error("Order creation failed", exc_info=True)
        raise HTTPException(status_code=503, detail="Database unavailable")
