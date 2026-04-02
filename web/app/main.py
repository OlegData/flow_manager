
import logging
import structlog
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from structlog.typing import FilteringBoundLogger
from typing import cast 
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from web.app.create_db import create_db
from web.app.routes import register_routes
from web.app.middleware import request_logger

ORIGINS = [
    "http://localhost",
    "http://localhost:3000",
]

METHODS = ["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"]
HEADERS = ["Authorization", "Content-Type", "X-CSRF-Token", "X-Real-IP", "X-Forwarded-For"]

def log_config():
    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.processors.add_log_level,
            structlog.processors.StackInfoRenderer(),
            structlog.dev.set_exc_info,
            structlog.processors.TimeStamper(fmt="%Y-%m-%d %H:%M:%S", utc=False),
            structlog.dev.ConsoleRenderer(),
        ],
        wrapper_class=structlog.make_filtering_bound_logger(logging.INFO),
        context_class=dict,
        logger_factory=structlog.PrintLoggerFactory(),
        cache_logger_on_first_use=False,
    )


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    await create_db()
    yield


def create_app() -> FastAPI:
    log_config()
    logger = cast(FilteringBoundLogger, structlog.get_logger(__name__))

    logger.info("Starting application")
    logger.info("Application started successfully")

    app: FastAPI = FastAPI(lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=ORIGINS,
        allow_credentials=True,
        allow_methods=METHODS,
        allow_headers=HEADERS,
    )
    _ = app.middleware(middleware_type="http")(request_logger)
    register_routes(app)

    return app


app = create_app()
