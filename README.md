# Coach2Earn (sight-coach)

Coach2Earn connects esports players to credible coaches. It collects payment safely (M-Pesa first) and keeps both sides honest with verified reputation and tracked player progress. It is part of the BARBAH PlayEconomy.

The *Coach2Earn – Master Build Guide* is the single source of truth.

## Repository layout

| Path | Owner | What |
|---|---|---|
| `apps/web/` | Reberatha | Next.js frontend |
| `apps/api/app/{core,users,coaches,players,bookings,sessions,reviews,disputes,admin,notifications,ledger}` | Hope | FastAPI backend core |
| `apps/api/migrations/`, `apps/api/openapi.json` | Hope | Alembic migrations, API contract |
| `apps/api/app/payments/{common,collections}` | Brian | Money in |
| `apps/api/app/payments/{payouts,billing,reconciliation}` | Benjamin | Money out and financial records |
| `apps/api/app/ai/`, `infra/`, `.github/workflows/` | Yasmin | AI, deployment, CI |
| `design/` | Benjamin | Brand, tokens, specs, templates |
| `docs/` | Shared | Change requests, decisions, questions, API changelog |

Each directory has one owner. To change another owner's area, file a Change Request in `docs/change-requests/`.

## Backend local setup (Ubuntu)

Requires [uv](https://docs.astral.sh/uv/). uv installs Python 3.12 for you.

```bash
cd apps/api
uv sync                       # creates .venv with Python 3.12 + all deps
cp .env.example .env
uv run uvicorn app.main:app --reload
```

Open http://localhost:8000/docs to see the API docs.

```bash
uv run pytest                 # tests
uv run ruff check .           # lint
uv run mypy app               # types
uv run alembic upgrade head   # migrations (needs Postgres running)
uv run python scripts/export_openapi.py   # regenerate openapi.json
```

### Local Postgres and Redis

Until Yasmin's `docker compose up` lands in `infra/`:

```bash
docker run -d --name c2e-db -e POSTGRES_PASSWORD=dev -e POSTGRES_DB=coach2earn -p 5432:5432 -v c2e-pgdata:/var/lib/postgresql/data postgres:16
docker run -d --name c2e-redis -p 6379:6379 redis:7
```

After a reboot, run `docker start c2e-db c2e-redis`. The DB tests (`tests/db/`) create and migrate a separate `coach2earn_test` database. They're skipped if Postgres isn't running.

### Logging in locally (dev-only, until real auth ships)

With `ENVIRONMENT=local`, get a token without OTP, then use it as `Authorization: Bearer <token>`
(or paste it into the **Authorize** button at http://localhost:8000/docs):

```bash
curl -s -X POST localhost:8000/api/v1/dev/login \
  -H 'content-type: application/json' \
  -d '{"phone": "0712345678", "role": "player"}'   # role: player | coach | admin
```

The route doesn't exist outside `local` and is excluded from `openapi.json`.
