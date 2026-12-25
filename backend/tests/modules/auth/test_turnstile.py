import asyncio
from collections.abc import Callable

import httpx
import pytest

from app.modules.auth.turnstile import (
    TURNSTILE_VERIFY_URL,
    TurnstileVerificationError,
    verify_turnstile_token,
)


class MockResponse:
    def __init__(
        self,
        payload: object,
        raise_for_status: Exception | None = None,
    ) -> None:
        self.payload = payload
        self.status_error = raise_for_status

    def raise_for_status(self) -> None:
        if self.status_error:
            raise self.status_error

    def json(self) -> object:
        if isinstance(self.payload, Exception):
            raise self.payload
        return self.payload


class MockAsyncClient:
    def __init__(
        self, response: MockResponse | None = None, error: Exception | None = None
    ) -> None:
        self.response = response
        self.error = error
        self.request: tuple[str, dict[str, str]] | None = None

    async def __aenter__(self) -> MockAsyncClient:
        return self

    async def __aexit__(self, *_: object) -> None:
        return None

    async def post(self, url: str, *, data: dict[str, str]) -> MockResponse:
        self.request = (url, data)
        if self.error:
            raise self.error
        assert self.response is not None
        return self.response


def install_client(
    monkeypatch: pytest.MonkeyPatch,
    client_factory: Callable[..., MockAsyncClient],
) -> None:
    monkeypatch.setattr(
        "app.modules.auth.turnstile.httpx.AsyncClient",
        lambda *, timeout: client_factory(),
    )


def test_verify_turnstile_token_posts_and_accepts_success(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client = MockAsyncClient(MockResponse({"success": True}))
    install_client(monkeypatch, lambda: client)

    assert asyncio.run(verify_turnstile_token("response-token", "secret-key"))
    assert client.request == (
        TURNSTILE_VERIFY_URL,
        {"secret": "secret-key", "response": "response-token"},
    )


@pytest.mark.parametrize("payload", [{"success": False}, [], None])
def test_verify_turnstile_token_rejects_unsuccessful_responses(
    monkeypatch: pytest.MonkeyPatch,
    payload: object,
) -> None:
    install_client(monkeypatch, lambda: MockAsyncClient(MockResponse(payload)))

    assert not asyncio.run(verify_turnstile_token("response-token", "secret-key"))


@pytest.mark.parametrize(
    "error",
    [
        httpx.ConnectError("connection failed"),
        ValueError("invalid JSON"),
    ],
)
def test_verify_turnstile_token_wraps_provider_errors(
    monkeypatch: pytest.MonkeyPatch,
    error: Exception,
) -> None:
    if isinstance(error, httpx.HTTPError):
        install_client(monkeypatch, lambda: MockAsyncClient(error=error))
    else:
        install_client(
            monkeypatch,
            lambda: MockAsyncClient(MockResponse(error)),
        )

    with pytest.raises(TurnstileVerificationError):
        asyncio.run(verify_turnstile_token("response-token", "secret-key"))
