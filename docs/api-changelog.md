# API changelog

Any change to a published `/api/v1` endpoint shape needs a version bump and an entry here.

## Unreleased

### Coach directory live (Phase 1, 2026-12-16)
- `GET /coaches` (search) and `GET /coaches/{coach_id}` (public profile) now work. Both are public, with no token needed. Search is limited to 120 requests per minute per IP (`429 rate_limited`).
- **Who's listed:** coaches whose account is active, who aren't suspended, and who have at least one active service matching the filters. Unverified coaches are listed. `verified=true` narrows to identity-verified coaches (tier 1 or higher).
- **Filters:**
  - `game` is a slug. `role` is case-insensitive.
  - `min_price` and `max_price` are minor units in `currency`, a new parameter that defaults to `KES`. `min_price` above `max_price` returns `422 invalid_price_range`.
  - Also available: `delivery`, `language`, and `available_on`. A coach matches `available_on` if they have a weekly rule or an open slot that day (Nairobi time). A past date returns `422 available_on_in_past`.
- **Results:**
  - `from_price_minor` is the cheapest matching service in `currency`.
  - `rating_avg` stays `null` until a coach has 3 published reviews (show a "new" badge, not 5.0).
  - `verified_bookings_count` counts completed bookings.
  - `meta` has `{limit, offset, total}`.
- **Sorting:**
  - `relevance` (the default) goes by verification tier, then review count, then completed bookings.
  - `price_asc` and `price_desc` go by price.
  - `rating` lists rated coaches first.
- **`CoachPublicOut`:** gains `availability`. It shows only active services and admin-approved credentials. An unknown or suspended coach returns `404 coach_not_found`.
- `roles_coached` on `PATCH /coaches/me` is now saved lowercased, with duplicates removed.

### Coaches live (Phase 1, 2026-12-16)
- `GET/PATCH /coaches/me`, `POST /coaches/me/services`, `/coaches/me/credentials` and `/coaches/me/availability` now work. They no longer return 501.
- **Profile:**
  - The first `PATCH /coaches/me` creates the profile and needs `display_name`. Before that, every `/coaches/me*` route returns `404 coach_profile_not_found`.
  - `games`, when sent, replaces the coach's games list. Removing a game that has active services gives `409 game_in_use`.
  - `languages` are lowercase ISO codes (`en`, `sw`), with duplicates removed.
  - The coach must offer online, in-person or both (`422 no_delivery_mode`). They can't stop offering a mode while they have active services of it (`409 active_services_conflict`).
- **`CoachProfileOut` changed:** it now includes `can_take_paid_bookings`, `games`, `services`, `credentials` (every review status) and `availability`. `CoachPublicOut` no longer inherits these fields.
- **Services:**
  - Types are limited to the MVP set: `discovery_call`, `single_session`, `gameplay_review`, `weekly_package`. Anything else returns 422.
  - Only discovery calls and pro bono services can be free.
  - Single-session types need `session_count = 1`, and weekly packages at least 2.
  - `deposit_percent` is allowed only for paid in-person services.
  - The game must be on the coach's profile (`422 game_not_in_profile`), and the delivery mode must be offered (`422 delivery_not_offered`).
- **Credentials:**
  - Always created as `pending`. An unverified or rejected coach moves to `verification_status: pending`. The verification tier changes only by admin.
  - `evidence_url` must be https.
  - Each submission emits `coach.verification_submitted`.
  - Suspended coaches get `403 coach_suspended`.
- **Availability:**
  - The POST replaces the weekly rules and upcoming slots, and returns `{rules, slots}`.
  - Rule times are local to `timezone`, which must be an IANA name and defaults to `Africa/Nairobi`.
  - Slot datetimes must include an offset, be in the future, and be at most 24h long.
  - Overlapping rules or slots return 422.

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
