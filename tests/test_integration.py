"""Exercise actual HTTP traffic across gateway and order service in SQLite mode."""
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time
import unittest

import httpx


def get(url, **kwargs):
    return httpx.get(url, trust_env=False, **kwargs)


def post(url, **kwargs):
    return httpx.post(url, trust_env=False, **kwargs)

ROOT = Path(__file__).resolve().parents[1]


def free_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


class IntegrationTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.directory = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.directory.cleanup)
        cls.order_port = free_port()
        cls.gateway_port = free_port()
        cls.order_url = f"http://127.0.0.1:{cls.order_port}"
        cls.base = f"http://127.0.0.1:{cls.gateway_port}"
        env = os.environ | {
            "DB_MODE": "sqlite",
            "SQLITE_PATH": str(Path(cls.directory.name) / "orders.db"),
            "ORDER_SERVICE_URL": cls.order_url,
        }
        for name, port in [("order_service", cls.order_port), ("gateway", cls.gateway_port)]:
            process = subprocess.Popen(
                [sys.executable, "-m", "uvicorn", f"application.{name}.main:app",
                 "--host", "127.0.0.1", "--port", str(port), "--no-access-log"],
                cwd=ROOT, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
            cls.addClassCleanup(cls.stop, process)
            deadline = time.monotonic() + 15
            while time.monotonic() < deadline:
                if process.poll() is not None:
                    raise RuntimeError(f"{name} terminated during startup")
                try:
                    if get(f"http://127.0.0.1:{port}/ready", timeout=1).status_code == 200:
                        break
                except httpx.RequestError:
                    pass
                time.sleep(.2)
            else:
                raise RuntimeError(f"{name} did not become ready")

    @staticmethod
    def stop(process):
        if process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()

    def test_01_health_readiness_and_frontend(self):
        self.assertEqual(get(self.base + "/health").json()["status"], "healthy")
        self.assertEqual(get(self.base + "/ready").json()["database"], "sqlite")
        self.assertIn("OrderHub", get(self.base + "/").text)
        self.assertIn("renderOrders", get(self.base + "/static/app.js").text)

    def test_02_products(self):
        response = get(self.base + "/products")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.json()), 6)

    def test_03_order_create_list_price(self):
        response = post(self.base + "/orders", json={
            "customer": "Test Customer", "product_id": "P1001", "quantity": 2,
        }, headers={"X-Request-ID": "test-id"})
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.headers["X-Request-ID"], "test-id")
        order = response.json()
        self.assertEqual(order["total_pence"], 11998)
        self.assertIn(order["id"], [o["id"] for o in get(self.base + "/orders").json()])

    def test_04_validation_and_unknown_product(self):
        for quantity in (0, 101, "2"):
            self.assertEqual(post(self.base + "/orders", json={
                "customer": "Test", "product_id": "P1001", "quantity": quantity,
            }).status_code, 422)
        self.assertEqual(post(self.base + "/orders", json={
            "customer": "  ", "product_id": "P1001", "quantity": 1,
        }).status_code, 422)
        self.assertEqual(post(self.base + "/orders", json={
            "customer": "Test", "product_id": "UNKNOWN", "quantity": 1,
        }).status_code, 404)

    def test_05_metrics_from_both_services(self):
        for url in (self.base, self.order_url):
            get(url + "/products")
            response = get(url + "/metrics")
            self.assertEqual(response.status_code, 200)
            self.assertIn("# TYPE http_requests_total counter", response.text)
            self.assertIn("http_request_duration_seconds_bucket", response.text)
            self.assertIn('route="/products"', response.text)


if __name__ == "__main__":
    unittest.main()
