<<<<<<< HEAD
# OrderHub — application source only

A small e-commerce order management workload for the Unified Observability & Incident Response Platform. This exercise deliberately includes no Dockerfile, Compose file, .dockerignore, Kubernetes manifests, Terraform, or CI/CD configuration. Write those yourself.

## Architecture

Browser -> API gateway (8000) -> Order service (8001) -> Database.

The frontend is served by the gateway. The order service owns the product catalogue and orders. PostgreSQL is the default database; explicit SQLite mode is available for native development and smoke testing. This training app has no payments or authentication and should not be exposed publicly.

## Native smoke test (no Docker)

Use Python 3.10 or later. Open the extracted folder in VS Code or a terminal.

Terminal 1:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-local.txt
DB_MODE=sqlite python -m uvicorn application.order_service.main:app --host 127.0.0.1 --port 8001
```

Keep terminal 1 running. Open a second terminal in the same folder:

```bash
source .venv/bin/activate
python -m uvicorn application.gateway.main:app --host 127.0.0.1 --port 8000
```

Open http://localhost:8000, choose a product, create an order, and verify order history. Native data persists in data/orders.db. Stop servers with Ctrl+C in each terminal.

## API reference

- GET /health: service liveness
- GET /ready: readiness and dependency status
- GET /products: catalogue
- GET /orders: recent orders
- POST /orders: JSON customer, product_id, quantity
- GET /metrics: Prometheus-compatible metrics
- GET /docs: API documentation

## PostgreSQL configuration for later phases

The order service supports DB_MODE=postgres (default), DB_HOST, DB_PORT, DB_NAME, DB_USER and DB_PASSWORD. The gateway accepts ORDER_SERVICE_URL. Use requirements.txt for PostgreSQL support and keep credentials out of Git. Tables and sample products initialize on service startup.

## Automated tests

With the native virtual environment active:

```bash
python -m unittest discover -s tests -v
```

Tests use temporary SQLite storage and actual local HTTP processes. They do not test PostgreSQL or containers.

Once the native app works, your next exercise is writing a Dockerfile from scratch. No containerization solution is supplied.
=======
# unified-observability-incident-response-platform
Cloud-native observability and incident response platform using Docker, Kubernetes, Prometheus, Grafana, Loki and Jaeger.
>>>>>>> 6837013cb504ece88d2250ff912dba2fb2cbba4a
