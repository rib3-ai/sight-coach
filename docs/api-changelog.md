# API changelog

Any change to a published `/api/v1` endpoint shape needs a version bump and an entry here.

## Unreleased

### v1 draft skeleton (Phase 0, 2026-12-14)
- Declared every Section 7 route Hope owns: 46 operations under `/api/v1`, plus health. Every stub returns `501 not_implemented` in the standard `{data, error, meta}` envelope. **Shapes are a draft and may change until Phase 1 ships.** After that, changes need a version bump and an entry here.
- Auth: Bearer JWT. Guarded routes return `401 not_authenticated` / `invalid_token`, `403 account_inactive` / `forbidden_role` / `not_owner`.
- Lists: `?limit=1..100&offset=`, with `meta = {limit, offset, total}`.
- Money-creating routes (`POST /bookings`, `/admin/refunds/{id}/approve`, `/admin/disputes/{id}/resolve`) require an `Idempotency-Key` header. A replay returns the stored response, and a reused key with a different request returns `409 idempotency_key_reused`.
- Rate limits return `429 rate_limited` with `details.retry_after_s`.
- Validation errors return `422 validation_error`, with `details` listing the field errors.
- Phone numbers are accepted in Kenyan local formats and returned as E.164 (`+2547…`).
- Payment routes (`/payments/*`, `/webhooks/*`) are Brian's and appear once `app/payments/collections/router.py` exists.

- Initial scaffold: `GET /api/v1/health`.
