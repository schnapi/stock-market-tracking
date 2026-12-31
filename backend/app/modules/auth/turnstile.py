import logging
from collections.abc import Awaitable, Callable

import httpx
from fastapi import HTTPException, Request

from app.core.config import settings

TURNSTILE_VERIFY_URL = "https://challenges.cloudflare.com/turnstile/v0/siteverify"
logger = logging.getLogger(__name__)


class TurnstileVerificationError(Exception):
    pass


async def verify_turnstile_token(response_token: str, secret_key: str) -> bool:
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            response = await client.post(
                TURNSTILE_VERIFY_URL,
                data={"secret": secret_key, "response": response_token},
            )
            response.raise_for_status()
            payload = response.json()
    except (httpx.HTTPError, ValueError) as error:
        raise TurnstileVerificationError from error

    return isinstance(payload, dict) and payload.get("success") is True


async def require_turnstile_verification(
    request: Request,
    *,
    unavailable_detail: str,
    unconfigured_detail: str,
    verifier: Callable[[str, str], Awaitable[bool]] = verify_turnstile_token,
) -> None:
    """Enforce Cloudflare Turnstile verification when configured or outside dev."""
    secret_key = settings.TURNSTILE_SECRET_KEY
    if secret_key:
        turnstile_token = request.headers.get("X-Turnstile-Token")
        if not turnstile_token:
            raise HTTPException(
                status_code=400,
                detail="Please complete the security check",
            )
        try:
            verified = await verifier(turnstile_token, secret_key)
        except TurnstileVerificationError as error:
            logger.exception("Turnstile verification is unavailable")
            raise HTTPException(
                status_code=503,
                detail=unavailable_detail,
            ) from error
        if not verified:
            raise HTTPException(
                status_code=400,
                detail="Security check failed",
            )
    elif settings.FASTAPI_ENV != "development":
        raise HTTPException(
            status_code=503,
            detail=unconfigured_detail,
        )
