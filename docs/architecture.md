# Project architecture

Stock Market Tracking is a single-page React application backed by a FastAPI
service. The backend owns authentication, user data, watchlists, and news
research; the frontend calls its versioned API and displays research progress
and findings.

## System overview

```mermaid
flowchart LR
  subgraph Browser["Browser"]
    UI["React + TypeScript SPA"]
    Router["TanStack Router"]
    Query["TanStack Query"]
    SDK["Generated OpenAPI client"]
    UI --> Router
    UI --> Query
    Query --> SDK
  end

  subgraph API["FastAPI application"]
    HTTP["/api/v1"]
    Auth["Auth and users"]
    Watchlists["Watchlist API"]
    Research["Research API"]
    Admin["SQLAdmin"]
    Worker["Research job<br/>FastAPI BackgroundTasks"]
    HTTP --> Auth
    HTTP --> Watchlists
    HTTP --> Research
    Research --> Worker
  end

  DB[("PostgreSQL")]
  RSS["Google News RSS"]
  LLM["Optional OpenAI-compatible<br/>summarization API"]
  SMTP["Optional SMTP server"]
  Google["Optional Google OAuth"]
  Sentry["Optional Sentry<br/>(frontend + backend projects)"]

  SDK -->|"JSON over HTTP<br/>Bearer token"| HTTP
  Research -->|"SSE job events"| Query
  Auth --> DB
  Watchlists --> DB
  Worker -->|"read and persist"| DB
  Worker --> RSS
  Worker -.->|"when configured"| LLM
  Auth -.-> SMTP
  Auth -.-> Google
  Admin --> DB
  Browser -.->|"errors, traces, logs,<br/>Session Replay"| Sentry
  API -.->|"errors, traces, logs"| Sentry
```

In development, Vite serves the frontend separately from the API. In the
production container, the frontend build is copied into the backend image and
served by FastAPI from the same origin. Docker Compose supplies PostgreSQL and
the application services; the development override adds local ports, Mailpit,
and Playwright.

## Backend

`backend/app/main.py` creates the FastAPI app, initializes Sentry (errors,
traces, and logs at `SENTRY_LOG_LEVEL`, default `INFO`, via
`LoggingIntegration`) when `SENTRY_DSN` is configured, installs CORS, mounts
the API under `/api/v1`, serves the built frontend, and configures the admin
UI.
`backend/app/api/main.py` combines feature routers.

| Area | Responsibility |
| --- | --- |
| `core/` | Settings, SQLModel database sessions, password security, email, and shared utilities |
| `modules/auth/` | JWT login, optional Google OAuth, password recovery, and auth dependencies |
| `modules/users/` | Registration, profiles, and user-management endpoints |
| `modules/watchlists/` | User-owned search watchlists and default watchlists for new users |
| `modules/research/` | Research jobs, findings, RSS search, summaries, and SSE status events |
| `modules/admin/` | SQLAdmin setup, views, and access control |

Database tables are managed with SQLModel and Alembic migrations. The main
relationships are:

```mermaid
erDiagram
  USER ||--o{ OAUTH_ACCOUNT : connects
  USER ||--o{ WATCHLIST : owns
  USER ||--o{ RESEARCH_JOB : starts
  USER ||--o{ NEWS_FINDING : owns
  WATCHLIST ||--o{ RESEARCH_JOB : tracks
  WATCHLIST ||--o{ NEWS_FINDING : collects
  RESEARCH_JOB ||--o{ NEWS_FINDING : produces
```

Starting research creates a queued job and schedules work in the API process.
The worker queries Google News RSS, deduplicates results, optionally requests
LLM summaries, stores findings, and updates job status. The API streams status
changes to the frontend over server-sent events (SSE). Jobs are in-process,
not a durable queue; a process restart does not automatically retry them.

Email delivery, Google OAuth, and Sentry monitoring are optional integrations.
LLM summaries are also optional: when the provider is not configured or fails,
the backend uses an extractive summary.

## Frontend

`frontend/src/main.tsx` initializes the router, query cache, generated API
client, auth handling, theme, notifications, and optional Sentry monitoring
(`@sentry/react` with error handlers, TanStack Router browser tracing, console
warn/error logs, Session Replay, and privacy-safe `dataCollection` settings
when `VITE_SENTRY_DSN` is set). When building with `VITE_SENTRY_DSN`,
`frontend/vite.config.ts` uses `@sentry/bundler-plugins/vite` to upload hidden
source maps to Sentry and delete them from the build output (requiring
`SENTRY_ORG`, `SENTRY_PROJECT`, and `SENTRY_AUTH_TOKEN`).

- `routes/` defines public auth pages and authenticated app pages.
- `features/news/` implements the watchlist and research workspace.
- `features/news/api.ts` wraps generated API calls and the authenticated SSE
  stream; `useNewsWorkspace` coordinates queries, mutations, and live updates.
- `components/` contains shared UI, navigation, admin, and account settings.
- `client/` is generated from the backend OpenAPI schema; regenerate it when
  documented backend endpoints change.

The Items API (`/api/v1/items`) and frontend `/items` route
(`features/items/`) are active and covered by backend and Playwright tests.

## Running and checking

From the repository root, start the database and local mail server:

```sh
docker compose up -d db mailpit
```

Then from `backend/`, prepare the database and run the API:

```sh
uv sync
uv run bash scripts/prestart.sh
uv run fastapi dev
```

From the repository root, start the Vite frontend with `bun install` and
`bun run dev`. Backend tests run with `uv run bash scripts/tests-start.sh`;
frontend production builds run with `bun run --filter frontend build`.
