import math
import time
from collections.abc import Callable
from functools import lru_cache

from fastapi import HTTPException, Request, Response, status
from limits import RateLimitItem, parse
from limits.storage import Storage, storage_from_string
from limits.strategies import MovingWindowRateLimiter

from app.core.config import settings

_storage: Storage | None = None
_storage_uri: str | None = None
_limiter: MovingWindowRateLimiter | None = None


def _get_limiter() -> MovingWindowRateLimiter:
    global _storage, _storage_uri, _limiter
    uri = settings.RATE_LIMIT_STORAGE_URI
    if _limiter is None or _storage_uri != uri:
        storage = storage_from_string(uri)
        if not isinstance(storage, Storage):
            raise ValueError(
                f"RATE_LIMIT_STORAGE_URI must use a synchronous storage backend: {uri}"
            )
        _storage = storage
        _storage_uri = uri
        _limiter = MovingWindowRateLimiter(storage)
    return _limiter


@lru_cache(maxsize=64)
def _parse_limit(rule: str) -> RateLimitItem:
    return parse(rule)


def reset_rate_limiter() -> None:
    """Clear rate-limit counters (intended for test isolation)."""
    if _storage is not None:
        _storage.reset()


def get_client_ip(request: Request) -> str:
    """Return the client IP as resolved by ASGI / trusted proxy headers."""
    if request.client is not None and request.client.host:
        return request.client.host
    return "unknown"


def check_rate_limit(
    *,
    key: str,
    rule: str,
    scope: str,
    response: Response,
    request: Request | None = None,
) -> None:
    """Enforce a moving-window rate limit and attach standard headers."""
    if not settings.RATE_LIMIT_ENABLED:
        return

    limiter = _get_limiter()
    item = _parse_limit(rule)
    allowed = limiter.hit(item, scope, key)
    stats = limiter.get_window_stats(item, scope, key)

    reset_at = math.ceil(stats.reset_time)
    remaining = max(0, stats.remaining)
    headers = {
        "X-RateLimit-Limit": str(item.amount),
        "X-RateLimit-Remaining": str(remaining),
        "X-RateLimit-Reset": str(reset_at),
    }

    if not allowed:
        retry_after = max(1, math.ceil(stats.reset_time - time.time()))
        headers["Retry-After"] = str(retry_after)
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many requests. Please try again later.",
            headers=headers,
        )

    for header_name, header_value in headers.items():
        response.headers[header_name] = header_value
    if request is not None:
        request.state.rate_limit_headers = headers


def rate_limit_by_ip(rule: str, *, scope: str) -> Callable[[Request, Response], None]:
    """Build a FastAPI dependency that rate-limits requests by client IP."""

    def _enforce(request: Request, response: Response) -> None:
        check_rate_limit(
            key=get_client_ip(request),
            rule=rule,
            scope=scope,
            response=response,
            request=request,
        )

    return _enforce
