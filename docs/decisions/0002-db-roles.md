# 0002: Least-privilege database roles

- **Status:** proposed
- **Proposed by:** Hope (schema owner)
- **Applies:** Yasmin (environments, secrets, Supabase or Neon)
- **Guide:** Section 14, "least-privilege database roles (the payments module cannot read evidence files, for example)"
- **Date:** 2026-12-14

## Context
Every module currently connects as one database user. The guide wants each kind of access limited to what it needs. Schema v1 (`migrations/versions/09c57c82ea00_schema_v1.py`) already enforces some rules inside the database:
- Ledger transactions must balance.
- `ledger_entries`, `ledger_transactions` and `audit_logs` are append-only.

Roles add the second layer: who can touch which tables at all.

## Proposed roles
| Role | Used by | Access |
|---|---|---|
| `app_migrator` | Alembic in the release step only | Owns the schema. Runs DDL. Never used by the running app. |
| `app_api` | The FastAPI web service and workers | Read and write on the application tables. On `ledger_entries`, `ledger_transactions` and `audit_logs` only `SELECT, INSERT` (append-only). No DDL. |
| `app_payments` | Payment webhooks and workers, if deployed as a separate service | Read and write on `payments`, `webhook_events`, `refunds`, `payouts` and `idempotency_keys`. `SELECT, INSERT` on the ledger tables (it writes through `LedgerService`). `SELECT` on `bookings`. **No access** to `gameplay_submissions`, `skills_passport_entries`, `coach_credentials`, `guardian_consents` or `disputes`, which hold evidence and identity data. |
| `app_reconciliation_ro` | Benjamin's daily reconciliation job | `SELECT` only on `payments`, `webhook_events`, `payouts`, `refunds`, `ledger_accounts`, `ledger_transactions` and `ledger_entries`. |

Evidence files (uploads, ID documents) live in a private R2 bucket with signed URLs (Section 14). Database roles protect the references to them, and bucket policies protect the files.

## Sketch (Yasmin to adapt for the chosen host)
```sql
CREATE ROLE app_api LOGIN PASSWORD :'pw_api';
GRANT USAGE ON SCHEMA public TO app_api;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO app_api;
REVOKE UPDATE, DELETE ON ledger_entries, ledger_transactions, audit_logs FROM app_api;

CREATE ROLE app_reconciliation_ro LOGIN PASSWORD :'pw_recon';
GRANT USAGE ON SCHEMA public TO app_reconciliation_ro;
GRANT SELECT ON payments, webhook_events, payouts, refunds,
                ledger_accounts, ledger_transactions, ledger_entries TO app_reconciliation_ro;
-- app_payments: explicit per-table grants as in the table above.
-- ALTER DEFAULT PRIVILEGES for future tables so new migrations don't silently widen access.
```

## Open points
- Will payments run as a separate service (so `app_payments` is needed in MVP), or inside the API process? If it's inside the API process, `app_api` covers it for now. Brian and Yasmin to decide.
- **VERIFY:** how Supabase (or Neon) manages custom login roles and connection pooling (pooler user mapping).

## Decision
_To be filled in when Yasmin applies it on staging._
