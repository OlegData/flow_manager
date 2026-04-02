from collections.abc import Awaitable, Callable
from typing import cast

import structlog
from structlog.typing import FilteringBoundLogger

from fastapi import Request, Response




logger = cast(FilteringBoundLogger, structlog.get_logger(__name__))



async def check_permission(request: Request):
    token = request.cookies.get("access_token")
    if not token:
        return None


async def request_logger(request: Request, call_next: Callable[[Request], Awaitable[Response]]) -> Response:
    user_agent = request.headers.get("User-Agent", "")
    host = request.headers.get("Host", "")
    xff = request.headers.get("X-Forwarded-For", "")
    ip_address = xff.split(sep=",")[0].strip() if xff else (request.client.host if request.client else "")
    logger.info(
        "Incoming request",
        method=request.method,
        path=request.url.path,
        user_agent=user_agent,
        host=host,
        ip_address=ip_address,
    )

    response: Response = await call_next(request)
    return response
