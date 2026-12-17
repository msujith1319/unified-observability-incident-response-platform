"""Small dependency-free Prometheus exporter and structured request logs."""
import json
import logging
import re
import threading
import time
import uuid
from collections import defaultdict

from fastapi import Request, Response

BUCKETS = (0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5, 10)
REQUEST_ID = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
METHODS = {"GET", "POST", "PUT", "DELETE", "PATCH", "HEAD", "OPTIONS"}


def install_telemetry(app, service):
    lock = threading.Lock()
    requests = defaultdict(int)
    durations = defaultdict(lambda: [0, 0.0, [0] * len(BUCKETS)])
    logger = logging.getLogger("uvicorn.error")

    @app.middleware("http")
    async def observe(request: Request, call_next):
        supplied_id = request.headers.get("x-request-id", "")
        request_id = supplied_id if REQUEST_ID.fullmatch(supplied_id) else uuid.uuid4().hex
        request.state.request_id = request_id
        start = time.perf_counter()
        status = 500
        try:
            response = await call_next(request)
            status = response.status_code
            response.headers["X-Request-ID"] = request_id
            return response
        except Exception:
            logger.exception("Unhandled request failure")
            raise
        finally:
            elapsed = time.perf_counter() - start
            route = getattr(request.scope.get("route"), "path", "unmatched")
            method = request.method if request.method in METHODS else "OTHER"
            if route not in ("/metrics", "/health", "/ready"):
                with lock:
                    requests[(method, route, str(status))] += 1
                    values = durations[(method, route)]
                    values[0] += 1
                    values[1] += elapsed
                    for i, bound in enumerate(BUCKETS):
                        if elapsed <= bound:
                            values[2][i] += 1
                logger.info(json.dumps({
                    "service": service, "request_id": request_id,
                    "method": method, "route": route, "status": status,
                    "duration_ms": round(elapsed * 1000, 2)
                }))

    @app.get("/metrics", include_in_schema=False)
    def metrics():
        lines = [
            "# HELP http_requests_total HTTP requests handled.",
            "# TYPE http_requests_total counter",
        ]
        with lock:
            for (method, route, status), count in sorted(requests.items()):
                lines.append(f'http_requests_total{{service="{service}",method="{method}",route="{route}",status="{status}"}} {count}')
            lines.extend([
                "# HELP http_request_duration_seconds Request duration in seconds.",
                "# TYPE http_request_duration_seconds histogram",
            ])
            for (method, route), (count, total, buckets) in sorted(durations.items()):
                labels = f'service="{service}",method="{method}",route="{route}"'
                for bound, value in zip(BUCKETS, buckets):
                    lines.append(f'http_request_duration_seconds_bucket{{{labels},le="{bound:g}"}} {value}')
                lines.extend([
                    f'http_request_duration_seconds_bucket{{{labels},le="+Inf"}} {count}',
                    f'http_request_duration_seconds_count{{{labels}}} {count}',
                    f'http_request_duration_seconds_sum{{{labels}}} {total:.9f}',
                ])
        return Response("\n".join(lines) + "\n", media_type="text/plain; version=0.0.4; charset=utf-8")
