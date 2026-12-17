FROM python:3.12-slim

WORKDIR /apps

RUN groupadd -g 10001 testuser && \
    useradd --no-log-init -m -u 10001 -g testuser testuser

COPY requirements.txt ./

RUN pip install --no-cache-dir -r requirements.txt

COPY application/ ./application/

RUN mkdir -p /apps/data && \
    chown testuser:testuser /apps/data

USER 10001:10001

EXPOSE 8000 8001

CMD ["python", "-m", "uvicorn", "application.order_service.main:app", "--host", "0.0.0.0", "--port", "8001"]

