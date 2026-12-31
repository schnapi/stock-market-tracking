# FastAPI Project - Backend

## Requirements

* [Docker](https://www.docker.com/).
* [uv](https://docs.astral.sh/uv/) for Python package and environment management.

## Local Development

From the repository root, copy the safe template to your local environment file:

```console
$ cp .env.example .env
```

Replace the placeholder passwords and secret key for local use. The root
`.env` is ignored by Git; CI workflows use disposable test-only values.

### Login and sign-up verification

The login and sign-up pages support Cloudflare Turnstile. To enable it, set
`VITE_TURNSTILE_SITE_KEY` to the public site key and `TURNSTILE_SECRET_KEY` to
the secret key. Keep the secret in the backend environment only. The site key
is embedded in the frontend when it is built, so rebuild the backend image
after changing it. For direct Vite development, set the public site key in
`frontend/.env.local`; Docker Compose reads it from the root `.env`.

Turnstile is enforced in development too when both keys are set. For local
testing, use Cloudflare's [test keys](https://developers.cloudflare.com/turnstile/troubleshooting/testing/):

```dotenv
# Root .env
TURNSTILE_SECRET_KEY=1x0000000000000000000000000000000AA

# frontend/.env.local
VITE_TURNSTILE_SITE_KEY=1x00000000000000000000AA
```

These keys are for testing only; do not use them in production. If keys are
omitted, development login and sign-up remain available without Turnstile.
Outside development, password login and sign-up fail closed until
`TURNSTILE_SECRET_KEY` is configured.

Run the backend locally and connect it to PostgreSQL in Docker Compose.

From the project root, start PostgreSQL and Mailpit:

```console
$ docker compose up -d db mailpit
```

Then, from `./backend/`, install the dependencies, prepare the database, and start the development server:

```console
$ uv sync
$ uv run bash scripts/prestart.sh
$ uv run fastapi dev
```

The API is available at `http://localhost:8000`, with automatic interactive docs at `http://localhost:8000/docs`.

## News tracking API

The backend includes a user-owned watchlist and news research workflow. Users
create a watchlist with a search query, start a research job, and read the
discovered news findings with source links and short summaries.

New users receive default watchlists for Nvidia, Google, Meta, Apple, and
Amazon. A database migration adds any missing defaults for existing users.

### How research works

1. An authenticated user creates a watchlist, for example `TSMC supply chain`.
2. The API creates a research job and starts it using FastAPI background tasks.
3. The research provider searches Google News RSS and stores up to 20 results.
4. Each result includes its headline, source, publication date, source link,
   summary, and a simple query-term relevance score.
5. The job status and progress are available through the API and an SSE stream.

Summaries use an OpenAI-compatible chat-completions API when configured. Without
LLM settings, the backend uses a short extractive summary from the RSS
description (or headline). If the LLM provider fails, it falls back to the
extractive summary.

### Configuration

Set these optional environment variables to enable LLM-generated summaries:

```dotenv
NEWS_LLM_API_KEY=your-provider-api-key
NEWS_LLM_BASE_URL=https://api.openai.com/v1
NEWS_LLM_MODEL=gpt-4o-mini
```

`NEWS_LLM_BASE_URL` should be the provider's API base URL; the application
appends `/chat/completions`. If either the key or base URL is missing, no LLM
request is made.

### Endpoints

All endpoints below are prefixed with `/api/v1` and require a bearer access
token.

| Method | Path | Purpose |
| --- | --- | --- |
| `POST` | `/watchlists/` | Create a watchlist |
| `GET` | `/watchlists/` | List the current user's watchlists |
| `GET` | `/watchlists/{watchlist_id}` | Get one owned watchlist |
| `PATCH` | `/watchlists/{watchlist_id}` | Update an owned watchlist |
| `DELETE` | `/watchlists/{watchlist_id}` | Delete an owned watchlist |
| `POST` | `/research/watchlists/{watchlist_id}/jobs` | Start research |
| `GET` | `/research/jobs` | List the current user's research jobs |
| `GET` | `/research/jobs/{job_id}` | Get job status and progress |
| `GET` | `/research/jobs/{job_id}/findings` | List findings for a job |
| `GET` | `/research/jobs/{job_id}/events` | Stream job updates using SSE |

Use `/docs` for the request and response schemas. A typical watchlist body is:

```json
{
  "name": "Semiconductors",
  "query": "TSMC semiconductor supply chain",
  "description": "Track company and industry news",
  "is_active": true
}
```

Start a job with:

```http
POST /api/v1/research/watchlists/{watchlist_id}/jobs
Authorization: Bearer <access-token>
```

The response contains a `job_id` and an initial status of `queued`. The job
statuses are `queued`, `running`, `completed`, and `failed`. The SSE endpoint
emits `job` events containing the current status, progress percentage, result
count, and any error. Since the API uses bearer-token authentication, browser
clients should use `fetch()` streaming or another SSE client that can send an
`Authorization` header; native `EventSource` cannot set that header.

### Current MVP limits

- Research uses Google News RSS; it does not crawl arbitrary websites or fetch
  full article text.
- RSS results and descriptions are summarized; source links lead readers to
  the original story.
- Jobs run in the API process using FastAPI background tasks. They are not a
  durable queue and are not automatically retried after a process restart.
- Refreshes are user-triggered; scheduled monitoring is not implemented yet.
- The relevance score is a simple query-term match, not a financial signal.
- Summaries and links are informational, not investment advice.

For production-scale or scheduled work, move job execution to a durable worker
queue and add provider-specific rate limits, retries, and monitoring.

### Database

The watchlist, research-job, and news-finding tables are included in the
centralized Alembic migration history. For an existing database, back it up and
apply pending migrations from `./backend/`:

```console
$ uv run alembic upgrade head
```

Startup `create_all()` creates missing tables for a fresh database but does not
alter existing tables.

## General workflow

Run backend commands from `./backend/` with `uv run`. Make sure your editor uses
the Python interpreter at `.venv/bin/python` in the project root.

Backend domain code is organized by feature under
`./backend/app/modules/` (for example `users`, `items`, `watchlists`, and
`research`). Each module owns its models, API routes, and application services.
Shared infrastructure such as configuration, database sessions, and email
transport lives under `./backend/app/core/`. API composition is in
`./backend/app/api/main.py`.

## VS Code

There are already configurations in place to run the backend through the VS Code debugger, so that you can use breakpoints, pause and explore variables, etc.

The setup is also already configured so you can run the tests through the VS Code Python tests tab.

## Full Stack with Docker Compose

To run the backend and built frontend in Docker Compose:

```console
$ docker compose run --rm backend bash scripts/prestart.sh
$ docker compose watch
```

The application is available at `http://localhost:8000`.

### Docker Compose Override

The `compose.override.yml` file contains local settings for published ports, source synchronization, automatic image rebuilds, and backend reloads. Docker Compose applies it automatically when you run `docker compose` without an explicit file list.

To open a shell in the backend container:

```console
$ docker compose exec backend bash
```

## Backend Tests

To test the backend from the `backend` directory, run:

```console
$ uv run bash scripts/test.sh
```

The tests run with Pytest. Modify existing tests or add new ones in `./backend/tests/`.

If you use GitHub Actions, the tests will run automatically.

### Test a Running Stack

If your stack is already up and you just want to run the tests, you can use:

```bash
docker compose exec backend bash scripts/tests-start.sh
```

The `/app/backend/scripts/tests-start.sh` script calls `pytest`. If you need to pass extra arguments to `pytest`, you can pass them to that command and they will be forwarded.

For example, to stop on first error:

```bash
docker compose exec backend bash scripts/tests-start.sh -x
```

### Test Coverage

When the tests run, they generate `htmlcov/index.html`. Open it in your browser to inspect the test coverage.

## Database schema

`scripts/prestart.sh` runs `app/initial_data.py`, which creates missing tables
from the current SQLModel definitions and then initializes the first
superuser. Alembic migrations are not run automatically. If you add new model
tables to an existing development database, rerun the prestart script before
using their API endpoints:

```console
$ uv run bash scripts/prestart.sh
```

`SQLModel.metadata.create_all()` creates missing tables; it does not alter
existing tables or columns. For schema changes to existing tables, use a
matching Alembic migration. If Alembic reports that it cannot locate the
database's current revision, the migration history in this checkout does not
match that database; restore the matching migration history before upgrading.

## Email Templates

The email templates are written with [React Email](https://react.email) in `./packages/react-email/`. The `emails` directory holds one component per email and the `ui` directory holds the shared components (layout, heading, button, link, callout).

The rendered HTML in `./backend/app/email-templates/` is generated from those components. It is what the application sends and should not be edited by hand.

To preview the emails while editing them, start the dev server from the root of the project:

```console
$ bun run email:dev
```

Values coming from the backend are declared as Jinja placeholders in the component props, for example `username = "{{ username }}"`. The context for each email is built by feature-owned helpers under `./backend/app/modules/users/` and `./backend/app/modules/auth/`, so a new placeholder needs to be added to the relevant helper too.

Once you are done, regenerate the templates used by the application:

```console
$ bun run email:export
```
