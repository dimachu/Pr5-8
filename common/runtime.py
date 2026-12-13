"""Shared infrastructure; each service still owns its own engine/database."""
import logging
import os
import sys
import time
from uuid import uuid4
import httpx
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, DeclarativeBase
from fastapi import FastAPI, HTTPException, Request
from prometheus_fastapi_instrumentator import Instrumentator

class Base(DeclarativeBase):
    pass

def make_sessions(url=None):
    url = url or os.getenv("DATABASE_URL", "sqlite:///./local-dev.db")
    engine = create_engine(url, connect_args={"check_same_thread": False} if url.startswith("sqlite:") else {}, pool_pre_ping=True)
    return engine, sessionmaker(bind=engine, expire_on_commit=False)

def uid():
    return str(uuid4())

def remote_get(url):
    try:
        with httpx.Client(timeout=3.0) as client:
            return client.get(url)
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=503, detail="Зависимый сервис недоступен") from exc

def remote_post(url):
    try:
        with httpx.Client(timeout=3.0) as client:
            return client.post(url)
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=503, detail="Зависимый сервис недоступен") from exc

def ensure_remote_ok(response, label):
    if response.status_code == 404:
        raise HTTPException(404, f"Не найдено: {label}")
    if response.status_code >= 400:
        raise HTTPException(502, f"Ошибка зависимого сервиса: {label}")
    return response.json()

_inprogress_taken = False

def setup_metrics(app: FastAPI) -> None:
    """Подключает сбор HTTP-метрик и эндпоинт /metrics."""
    # Gauge "в обработке" можно зарегистрировать только один раз на процесс
    # (в тестах приложения создаются многократно).
    global _inprogress_taken
    inprogress, _inprogress_taken = not _inprogress_taken, True
    Instrumentator(
        should_group_status_codes=True,  # 2xx / 4xx / 5xx
        should_instrument_requests_inprogress=inprogress,
        excluded_handlers=["/metrics"],
    ).instrument(app).expose(app, endpoint="/metrics", include_in_schema=False)

def setup_logging(service_name: str) -> logging.Logger:
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(logging.Formatter(
        f"%(asctime)s level=%(levelname)s service={service_name} %(message)s"
    ))
    root = logging.getLogger()
    root.handlers = [handler]
    root.setLevel(logging.INFO)
    logging.getLogger("pika").setLevel(logging.WARNING)
    return logging.getLogger(service_name)

def setup_request_logging(app: FastAPI, logger: logging.Logger) -> None:
    @app.middleware("http")
    async def log_requests(request: Request, call_next):
        if request.url.path == "/metrics":  # опрос Prometheus не засоряет логи
            return await call_next(request)
        started = time.perf_counter()
        try:
            response = await call_next(request)
        except Exception:
            logger.exception("unhandled error method=%s path=%s",
                             request.method, request.url.path)
            raise
        logger.info("request method=%s path=%s status=%s duration_ms=%.1f",
                    request.method, request.url.path, response.status_code,
                    (time.perf_counter() - started) * 1000)
        return response
