# 0001: Auth approach (phone OTP)

- **Status:** proposed
- **Owners:** Hope and Yasmin (guide Section 17, decision #1)
- **Needed by:** week 1
- **Date:** 2026-12-14

## Context
Sign-up is phone-number-first with OTP, plus optional email (guide Sections 3 and 5). The product targets Kenyan users on mobile data. Section 5 calls for JWT access tokens with refresh rotation, implemented in FastAPI "using a managed provider or own code".

Constraints from the guide:
- All authorisation stays in FastAPI. There's no direct client access to the database (Section 5).
- OTP throttling and lockouts, and short-lived JWTs (Section 14).
- Admin accounts need strong auth (2FA) (Section 14).
- Under-18 players need guardian consent before booking, so the user record must stay in our own `users` table (Section 11).

## Options

### A. Our own OTP in FastAPI, with Africa's Talking for SMS
- FastAPI generates a 6-digit code, stores only a hash in Redis with a short TTL, and caps attempts. Africa's Talking sends the SMS.
- Our own JWTs: a 15-minute access token and a rotating refresh token, with refresh-token-family revocation on reuse.
- **Pros:** Africa's Talking is already in the stack for SMS (Section 5) and is built for Kenyan delivery. There's no lock-in and no per-MAU auth fee. The user model and roles stay in one place, and it works the same on Supabase or Neon (decision #2 is still open).
- **Cons:** we have to build it and own the security: OTP brute-force protection, refresh rotation, and session revocation.
- **VERIFY:** the Africa's Talking per-SMS price for Safaricom, Airtel and Telkom, sender-ID registration requirements and timelines, and delivery-receipt support.

### B. A managed provider (for example Supabase Auth, Firebase Auth, Clerk or Auth0)
- The provider handles OTP sending and verification and issues its own JWT. FastAPI verifies that JWT and maps it to our `users` row.
- **Pros:** less security-critical code to write, and built-in refresh handling and MFA.
- **Cons:** the SMS route for Kenya depends on which SMS gateways the provider supports, so delivery quality varies. It's a second source of truth for identity. Pricing is per MAU or per SMS. Lock-in. If it's Supabase Auth, it ties us to Supabase for auth as well as the database.
- **VERIFY, for each provider considered:** free-tier MAU limits, SMS cost to Kenyan numbers, whether Africa's Talking or another local gateway can be plugged in, and data residency and transfer terms under the Kenya Data Protection Act.

## Recommendation
**Option A: our own OTP with Africa's Talking.** Reasons:
1. Kenyan SMS delivery is the deciding factor, and Africa's Talking is already the chosen SMS provider.
2. Authorisation and the user model must live in FastAPI anyway, so a managed provider would still leave most of the work to us.
3. It keeps the database host decision (#2) independent.

The extra security work is mitigated as follows:
- The design below
- Rate limits already built (`app/core/ratelimit.py`)
- Tests for brute force and token reuse
- A security review in Phase 4 (Yasmin)

## If accepted, the Phase 1 work is:
- [ ] OTP: 6 digits, a hash in Redis with a 5-minute TTL, at most 5 verify attempts per code, then a lockout. Resend cooldown of 60 s. Throttled per phone and per IP.
- [ ] `refresh_tokens` table (Hope's migration): `user_id`, `family_id`, `token_hash`, `expires_at`, `revoked_at`, `replaced_by`. Rotate on every refresh. If a revoked token is reused, revoke the whole family.
- [ ] Access JWT: 15 minutes, with claims `sub`, `role`, `type`. The secret lives in the secrets manager (Yasmin) and is rotated on staff changes.
- [ ] Admin 2FA: TOTP. The approach is decided in Phase 4 with Yasmin.
- [ ] Yasmin: an Africa's Talking sandbox account, plus `AT_USERNAME` and `AT_API_KEY` in `infra/env.example`.
- [ ] Mock SMS sender for local development and tests (Section 14: "mock SMS" in Docker Compose).

## Decision
_To be filled in when Hope and Yasmin agree: the chosen option, date and any conditions._
