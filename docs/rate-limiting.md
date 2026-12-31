# Rate limiting

Rate limiting is enforced in two layers: an edge middleware in Traefik for API
traffic in Docker Compose deployments, and an application-level moving-window
limiter in FastAPI for sensitive auth and research endpoints.

## Overview

```mermaid
flowchart LR
  Client["Client"] --> Proxy["Traefik proxy<br/>/api/ → backend-ratelimit<br/>300 req/min, burst 100"]
  Proxy -->|"X-Forwarded-For"| API["FastAPI backend<br/>(4 workers in container)<br/>FORWARDED_ALLOW_IPS"]
  Proxy -->|"non-/api/ (SPA assets)"| API
  API --> AppLimit["App limiter (limits)<br/>MovingWindowRateLimiter"]
  AppLimit --> Store["Storage backend<br/>redis://redis:6379/0 (Compose)<br/>memory:// (direct local runs)"]
```

- **Traefik edge layer** (`compose.yml`, `compose.deploy.yml`): Protects
  `/api/` routes forwarded to the backend service across all backend workers
  without throttling static SPA assets.
- **FastAPI application layer** (`backend/app/core/rate_limit.py`): Applies
  tighter per-IP or per-user limits to specific endpoints and emits
  `X-RateLimit-*` headers.

## Traefik edge limiting

In Docker Compose deployments, the `backend-ratelimit` middleware is defined on
the `backend` service in `compose.yml` and attached to dedicated `/api/`
routers:

| Setting | Value | Source |
| --- | --- | --- |
| `average` | `300` | `compose.yml` |
| `period` | `1m` | `compose.yml` |
| `burst` | `100` | `compose.yml` |
| `sourcecriterion.ipstrategy.depth` | `${TRAEFIK_RATELIMIT_IP_DEPTH:-0}` | `compose.yml` |

- Attached to `backend-api-http` (`Host(...) && PathPrefix('/api/')`) in
  `compose.yml`.
- Attached to `backend-api-https` (`Host(...) && PathPrefix('/api/')`) in
  `compose.deploy.yml`.
- Frontend/non-API routes (`backend-http` / `backend-https`) and `adminer` do
  not pass through `backend-ratelimit`.
- `TRAEFIK_RATELIMIT_IP_DEPTH` defaults to `0` (direct remote address). Set it
  to the number of trusted proxy hops when Traefik sits behind a CDN or load
  balancer.
- Direct requests that bypass Traefik (for example local `fastapi dev` or port
  `8000` in `compose.override.yml`) do not pass through this middleware.

## Application-level limiting

The backend implements rate limiting with the `limits[redis]` package
(`limits[redis]>=5.0.0,<6.0.0`) using `MovingWindowRateLimiter` and a
synchronous storage backend created via `storage_from_string`.

### Rate-limited endpoints

All paths below are prefixed with `/api/v1`:

| Method | Path | Limit | Scope | Key | Additional guard | Source |
| --- | --- | --- | --- | --- | --- | --- |
| `POST` | `/login/access-token` | `10/minute` | `auth-login` | Client IP | Turnstile | `backend/app/modules/auth/routes.py` |
| `POST` | `/password-recovery/{email}` | `5/hour` | `auth-password-recovery` | Client IP | — | `backend/app/modules/auth/routes.py` |
| `POST` | `/reset-password/` | `10/hour` | `auth-reset-password` | Client IP | — | `backend/app/modules/auth/routes.py` |
| `POST` | `/users/signup` | `5/hour` | `auth-signup` | Client IP | Turnstile | `backend/app/modules/users/routes.py` |
| `POST` | `/research/watchlists/{watchlist_id}/jobs` | `20/hour` | `research-jobs` | `user:{current_user.id}` | Auth | `backend/app/modules/research/routes.py` |

Endpoints that are not listed above (such as standard CRUD/read endpoints,
Google OAuth routes, the SSE stream `/research/jobs/{job_id}/events`, SQLAdmin,
and health checks) do not have per-endpoint application limits and rely on
Traefik's edge limit when deployed behind Traefik. Upstream calls to Google
News RSS and the optional LLM provider are not separately rate-limited.

### How it works

- `rate_limit_by_ip(rule, scope=...)` creates a FastAPI dependency that calls
  `check_rate_limit()` keyed by `get_client_ip(request)`.
- `get_client_ip(request)` returns `request.client.host` (or `"unknown"` if
  unavailable). In Docker Compose, `FORWARDED_ALLOW_IPS` is configured so
  Uvicorn trusts forwarded client IP headers from private proxy networks (such
  as Traefik on the Docker bridge).
- `check_rate_limit()` checks `settings.RATE_LIMIT_ENABLED` first; when
  `False`, it is a no-op and does not add rate-limit headers.
- For `start_research_job`, `check_rate_limit()` runs at the start of the route
  handler before looking up the watchlist, so requests that later fail with
  `404` or `409` still count toward the user's quota.
- The `attach_rate_limit_headers` HTTP middleware in `backend/app/main.py`
  copies `request.state.rate_limit_headers` onto the outgoing response with
  `setdefault`. This preserves headers when a route returns a custom `Response`
  (for example `auth_backend.login(...)`) or raises an `HTTPException` after
  the check has passed (for example `400` on invalid login credentials).
- `_parse_limit(rule)` caches parsed `limits` rules with `@lru_cache(maxsize=64)`.
- Both `/login/access-token` and `/users/signup` enforce Cloudflare Turnstile
  via `require_turnstile_verification()` in
  `backend/app/modules/auth/turnstile.py` whenever `TURNSTILE_SECRET_KEY` is
  set or `FASTAPI_ENV != "development"`.

### Frontend polling behavior

In `frontend/src/features/news/hooks/useNewsWorkspace.ts`, active research jobs
use the SSE stream (`/api/v1/research/jobs/{job_id}/events`) as the primary
update mechanism. Periodic polling (`5s` interval) only runs as a fallback if
the SSE stream errors or disconnects before the job reaches a terminal state
(or if another job is active while a non-active job is selected). Findings are
refreshed when SSE reports progress batches (`progress > 45`) and on job
completion.

### Response headers and 429 behavior

When application-level rate limiting is enabled, responses include:

| Header | Description |
| --- | --- |
| `X-RateLimit-Limit` | Maximum requests allowed in the window |
| `X-RateLimit-Remaining` | Remaining requests in the current window (floored at `0`) |
| `X-RateLimit-Reset` | Unix timestamp (seconds, rounded up) when the window resets |
| `Retry-After` | Seconds until retry (at least `1`), sent on `429` responses only |

When a request exceeds the limit, the API raises HTTP `429 Too Many Requests`:

```json
{
  "detail": "Too many requests. Please try again later."
}
```

## Configuration

Settings live in `backend/app/core/config.py`, `compose.yml`, and
`.env.example`:

| Variable | Default | Description |
| --- | --- | --- |
| `RATE_LIMIT_ENABLED` | `true` | Enables or disables the FastAPI application-level limiter |
| `RATE_LIMIT_STORAGE_URI` | `redis://redis:6379/0` (Compose) / `memory://` (direct local runs) | Synchronous storage URI passed to `limits.storage.storage_from_string` |
| `FORWARDED_ALLOW_IPS` | `127.0.0.1,::1,10.0.0.0/8,172.16.0.0/12,192.168.0.0/16` (Compose) | Comma-separated proxy IPs/CIDRs trusted by Uvicorn for `X-Forwarded-For` |
| `TRAEFIK_RATELIMIT_IP_DEPTH` | `0` (Compose) | `ipStrategy.depth` for Traefik's `backend-ratelimit` middleware |

Environment-specific defaults:

- **`compose.yml` / `compose.deploy.yml`**: Runs a `redis:7-alpine` service
  (ephemeral in-memory, `--save "" --appendonly no`) so counters are shared
  across all 4 Uvicorn workers in `backend/Dockerfile`.
- **`compose.override.yml`**: Sets `RATE_LIMIT_ENABLED=false` so local
  development and Playwright E2E logins from one IP do not hit `429` errors.
- **`backend/tests/conftest.py`**: Disables `RATE_LIMIT_ENABLED` for the test
  session via an `autouse` fixture.

## Deployment caveats

- If port `8000` is reachable from untrusted private networks, or if another
  untrusted proxy sits in an RFC1918 range, narrow `FORWARDED_ALLOW_IPS` to
  Traefik's exact IP or subnet.
- If Traefik sits behind a CDN or load balancer, set
  `TRAEFIK_RATELIMIT_IP_DEPTH` to match the number of trusted hops in front of
  Traefik.
- `RATE_LIMIT_STORAGE_URI` must use a **synchronous** `limits` storage backend;
  `rate_limit.py` raises `ValueError` otherwise.
- Moving research jobs off in-process `BackgroundTasks` to a durable worker
  queue (noted in `backend/README.md`) remains a separate follow-up for
  provider-specific RSS/LLM rate limiting.

## Testing

Rate-limit tests live in `backend/tests/core/test_rate_limit.py`. They use the
local `enable_rate_limiting` fixture to turn `RATE_LIMIT_ENABLED` back on, force
`RATE_LIMIT_STORAGE_URI = "memory://"`, and clear counters before and after each
test with `reset_rate_limiter()`.

Current coverage:

- `test_rate_limit_by_ip_returns_429_and_headers`: verifies `200`/`429` status
  codes, `X-RateLimit-*` headers, `Retry-After`, and the error body.
- `test_login_endpoint_is_rate_limited`: verifies `POST /api/v1/login/access-token`
  allows 10 requests (even returning `400`) and blocks the 11th with `429`.
- `test_research_job_endpoint_is_rate_limited_per_user`: verifies
  `POST /api/v1/research/watchlists/{watchlist_id}/jobs` allows 20 requests per
  user and blocks the 21st with `429`.

Run them from `backend/`:

```sh
uv run pytest tests/core/test_rate_limit.py
```

## Adding a rate limit to a new endpoint

For an **IP-based** limit, attach `rate_limit_by_ip` as a route dependency:

```python
from fastapi import Depends
from app.core.rate_limit import rate_limit_by_ip


@router.post(
    "/example",
    dependencies=[Depends(rate_limit_by_ip("10/minute", scope="example-action"))],
)
def example() -> dict[str, str]:
    return {"status": "ok"}
```

For a **user-based** (or other custom-key) limit, call `check_rate_limit` inside
the handler and pass both `request` and `response` so headers are preserved on
custom responses and `HTTPException`s:

```python
from fastapi import Request, Response
from app.core.rate_limit import check_rate_limit


@router.post("/example")
def example(
    current_user: CurrentUser,
    request: Request,
    response: Response,
) -> dict[str, str]:
    check_rate_limit(
        key=f"user:{current_user.id}",
        rule="20/hour",
        scope="example-user-action",
        response=response,
        request=request,
    )
    return {"status": "ok"}
```

Use a unique `scope` per endpoint/policy so counters do not collide across
routes.
