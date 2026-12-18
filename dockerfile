FROM python:3.12-slim

WORKDIR /apps

RUN groupadd --gid 10001 testgroup && \
    useradd --no-log-init -m --uid 10001 --gid testgroup testuser

COPY requirements.txt ./

RUN pip install --no-cache-dir -r requirements.txt

COPY application/ ./application/

RUN mkdir -p /apps/data && \
    chown testuser:testgroup /apps/data

USER testuser:testgroup

EXPOSE 8001

CMD ["python", "-m", "uvicorn", "application.order_service.main:app", "--host", "0.0.0.0", "--port", "8001"]

