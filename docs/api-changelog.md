# API changelog

Any change to a published `/api/v1` endpoint shape needs a version bump and an entry here.

## Unreleased

### Players live (Phase 1, 2026-12-16)
- `GET /me` now works. It returns the logged-in user's account (`MeOut`).
- **Local only:** `POST /api/v1/dev/login` with `{"phone": "07…", "role": "player|coach|admin"}` returns an access token without OTP and creates the user if the phone is new. It exists only when `ENVIRONMENT=local`, isn't in `openapi.json`, and will be removed when real auth ships. Don't build production screens against it.
- `GET/PATCH /players/me`, `POST /players/me/games`, `/players/me/passport-entries`, `/players/me/coachability` and `GET /players/{player_id}` now work. They no longer return 501.
- The first `PATCH /players/me` creates the profile and needs `display_name` (otherwise `422 display_name_required`). Before that, `GET /players/me` returns `404 player_profile_not_found`, and so do the other `/players/me/*` routes.
- `date_of_birth` can't be in the future. Once set, changing it returns `409 date_of_birth_locked`.
- `PlayerProfileOut` changed:
  - `is_minor` is now `bool | null` (null until a date of birth is set).
  - New fields: `can_book`, `games`, `passport_entries`, `latest_coachability`.
- `POST /players/me/games` lowercases `platform`. It returns `422 unknown_game` for an unknown or inactive game, and `409 game_already_added` for a duplicate game and platform.
- Passport entries are always stored as `source: "self"`, unverified. `evidence_url` must be https.
- `GET /players/{player_id}` returns `404 player_not_found`. It shows only verified (coach or organiser) passport entries, and hides `county` for minors and for players with no date of birth.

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
