---
status: accepted
date: 2026-12-07
---

# Django + DRF API and an Expo mobile app

## Context and problem statement

Doorlist is used on phones: guests RSVP and show a ticket, door staff check people in while
standing at an entrance. We need a mobile app, a backend with real transactions, an admin
view for support, and an API contract the app can rely on. The project should be easy for
one developer to run with `docker compose up`.

## Decision drivers

- Correct seat accounting under concurrent requests (row locks, constraints).
- Fast to build CRUD, auth, validation and an admin UI without hand-rolling them.
- A generated, testable OpenAPI document.
- One mobile codebase for iOS, Android and a browser build we can test with Playwright.
- A different backend stack from the previous portfolio app in this series (Fastify + Drizzle).

## Considered options

1. **Django 6 + Django REST Framework + PostgreSQL**, Expo (React Native) app
2. Go (chi + pgx + goose), Expo app
3. Node (Express + Prisma), Expo app
4. Supabase-style PostgREST with database functions, Expo app

## Decision outcome

Chosen option: **Django + DRF + PostgreSQL with an Expo SDK 58 app**.

- Django's ORM has `select_for_update()`, check constraints, partial indexes and
  migrations built in; the admin site is free.
- DRF serializers give consistent validation; drf-spectacular generates the OpenAPI
  document from the same views, and a test keeps it complete.
- SimpleJWT provides short-lived access tokens with rotating refresh tokens, which suits a
  mobile client that can't rely on cookies.
- Expo Router gives file-based navigation; `expo export --platform web` lets CI drive the
  real app in Chromium.

Go was the first choice for variety, but its module proxy wasn't reachable from the build
environment used to create this project, so it could not be built and tested end to end.
Prisma needs downloaded engine binaries for the same reason. PostgREST would push the
waitlist logic into SQL functions, which is harder to unit test.

### Consequences

- Good: business rules in plain Python are easy to unit test (`events/domain.py`).
- Good: one language for the API, seed script and tests.
- Bad: synchronous Django; each request holds a worker. Fine for community-sized events;
  scale with more gunicorn workers.
- Bad: two toolchains (Python and Node) for contributors.

### Confirmation

CI runs ruff, mypy (django-stubs), `makemigrations --check`, pytest against PostgreSQL,
the OpenAPI drift check, the app's ESLint/TypeScript/Jest suite and a Playwright smoke test.
