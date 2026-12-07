<p align="center">
  <img src="docs/assets/logo.svg" width="96" height="96" alt="Doorlist logo">
</p>

<h1 align="center">Doorlist</h1>

<p align="center">
  <strong>Event RSVPs with a fair waitlist and fast door check-in, in your pocket.</strong>
</p>

<p align="center">
  <a href="https://github.com/YOUR-USERNAME/doorlist/actions/workflows/ci.yml"><img src="https://github.com/YOUR-USERNAME/doorlist/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-blue.svg" alt="MIT license"></a>
  <img src="https://img.shields.io/badge/Expo-SDK%2058-000020?logo=expo&logoColor=white" alt="Expo SDK 58">
  <img src="https://img.shields.io/badge/React%20Native-0.88-61DAFB?logo=react&logoColor=black" alt="React Native 0.88">
  <img src="https://img.shields.io/badge/Django-6.1-092E20?logo=django&logoColor=white" alt="Django 6.1">
  <img src="https://img.shields.io/badge/PostgreSQL-16-4169E1?logo=postgresql&logoColor=white" alt="PostgreSQL 16">
</p>

Doorlist is a mobile app for the people who run community events: street parties,
residents' meetings, park runs, club nights. Guests RSVP with plus-ones and get a ticket
code. When it's full they join a first-come waitlist that promotes them automatically
when someone drops out. At the venue, door staff type the code and see straight away
whether the guest is in, already in, or not on the list.

## Contents

[Why](#why) · [Features](#features) · [Screenshots](#screenshots) · [Tech stack](#tech-stack) ·
[Architecture](#architecture) · [Quick start](#quick-start) · [Demo accounts](#demo-accounts) ·
[Configuration](#configuration) · [Scripts](#scripts) · [Project structure](#project-structure) ·
[Testing](#testing) · [Deployment](#deployment) · [Roadmap](#roadmap) ·
[Contributing](#contributing) · [License](#license)

## Why

Free community events run on group chats and spreadsheets. The usual problems:

- **Overbooking.** Forty "I'm in!" replies for a hall that fits thirty, and no idea who
  brings a partner.
- **Unfair waitlists.** When someone drops out, the spot goes to whoever happens to see the
  message first.
- **Slow doors.** Somebody scrolls a printed list while a queue builds up, and nobody
  knows how many people are still coming.

Doorlist counts plus-ones against capacity, runs the waitlist for you in strict order,
and turns the door into a five-second job.

## Features

**For guests**

- Browse upcoming public events, or open an invite-only event with its 8-character code.
- RSVP with up to five plus-ones and a note for the host. You get a seat only if your whole
  party fits; otherwise you join the waitlist and see your place ("2nd in line").
- Automatic promotion, first come first served, when seats free up.
- A ticket with a 6-character code from an alphabet with no look-alike characters
  (no 0/O or 1/I/L).
- Change your party size or cancel until the event ends. Your ticket code survives a
  cancel-and-rejoin.

**For hosts and co-hosts**

- Create events with venue, time, capacity, plus-one limit, an optional RSVP deadline and
  public or invite-only visibility. Times are shown in the event's own time zone.
- Live seat bar: taken, free, waiting and arrived.
- Raise capacity and the waitlist is promoted immediately. Lowering it below confirmed
  seats is refused.
- Add co-hosts (can edit) and door staff (can check in) by email.
- Cancel an event: every RSVP is cancelled and recorded.

**At the door**

- Type a code in any format (`k7q-2m9`, `K7Q2M9`) and get *in*, *already in (at 7:05 pm)*,
  *not on the list (waitlisted)* or *no such ticket*. Undo is one tap away.
- Guest list with search by name, email or code, status filters and arrival counts.
- Check-in opens two hours before the start and closes at the end.

**Under the hood**

- A row lock on the event serializes every seat change, so the last seat can't be sold
  twice. A test fires twelve simultaneous RSVPs at five seats.
- An explicit RSVP state machine, plus an append-only history of every change and who made
  it (or "system" for promotions).
- PostgreSQL check constraints back up the rules, e.g. `waitlisted_at` is set exactly when
  an RSVP is waitlisted.
- The OpenAPI 3 document is generated from the code. CI fails if the committed copy drifts.

## Screenshots

Captured by the Playwright smoke test from the real web build at a 390 × 844 phone viewport.

| Sign in | Discover | RSVP and ticket |
| :-: | :-: | :-: |
| <img src="docs/screenshots/sign-in.png" width="240" alt="Sign-in screen with demo account shortcuts"> | <img src="docs/screenshots/discover.png" width="240" alt="Discover tab listing upcoming events with seat bars"> | <img src="docs/screenshots/event-ticket.png" width="240" alt="Event page after RSVPing, showing the ticket code"> |
| **Tickets (waitlist place)** | **Door check-in** | **Guest list** |
| <img src="docs/screenshots/tickets.png" width="240" alt="Tickets tab with a waitlisted ticket in 2nd place"> | <img src="docs/screenshots/door-check-in.png" width="240" alt="Door screen confirming a guest is in"> | <img src="docs/screenshots/guest-list.png" width="240" alt="Guest list with check-in buttons and statuses"> |
| **Hosting** | **New event** | **Host tools** |
| <img src="docs/screenshots/hosting.png" width="240" alt="Hosting tab with arrivals on the seat bar"> | <img src="docs/screenshots/new-event.png" width="240" alt="New event form"> | <img src="docs/screenshots/host-event.png" width="240" alt="Event page for the host with invite code and tools"> |

## Tech stack

| Layer | Technology |
| --- | --- |
| Mobile app | Expo SDK 58, React Native 0.88, React 19, TypeScript 6, Expo Router, TanStack Query 5, expo-secure-store |
| API | Python 3.13, Django 6.1, Django REST Framework 3.18, SimpleJWT, drf-spectacular, gunicorn, WhiteNoise |
| Database | PostgreSQL 16 (psycopg 3), Django migrations |
| Testing | pytest + pytest-django (real PostgreSQL), Jest 30 + React Native Testing Library 14, Playwright |
| Quality | ruff, mypy + django-stubs, ESLint (eslint-config-expo), Prettier, TypeScript strict |
| Delivery | Docker, Docker Compose, nginx, GitHub Actions, Dependabot |

## Architecture

```mermaid
flowchart LR
    app["Expo app<br/>(iOS · Android · web)"] -- "JSON + Bearer JWT" --> api["Django REST API<br/>views → services → domain"]
    api -- "SQL, row lock per event" --> db[("PostgreSQL 16")]
    admin["Django admin"] --- api
```

The app talks to a stateless REST API. Inside the API, views parse requests, the
**service layer** (`events/services.py`) runs each use case in a transaction that locks
the event row, and the **domain module** (`events/domain.py`) holds the pure rules: the
state machine, the strict-FIFO promotion plan, the check-in window and code generation.
Read more in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) (C4 diagrams, flows, security)
and the [decision records](docs/adr/README.md).

## Quick start

### With Docker (one command)

```bash
git clone https://github.com/YOUR-USERNAME/doorlist.git
cd doorlist
docker compose up --build
```

| Service | URL |
| --- | --- |
| App (web build) | <http://localhost:8080> |
| API | <http://localhost:8000/api/v1> |
| Swagger UI | <http://localhost:8000/api/docs> |
| Django admin | <http://localhost:8000/admin/> (create a superuser first, see below) |

Demo data is loaded on first start (`SEED_DEMO=true`) and never again once users exist. To
use the admin site: `docker compose exec api python manage.py createsuperuser`.

### Local development (without Docker)

Prerequisites: Python 3.13, Node 22, PostgreSQL 16.

```bash
# 1. Database
psql -U postgres -c "CREATE ROLE doorlist LOGIN PASSWORD 'doorlist' CREATEDB;"
createdb -U postgres -O doorlist doorlist

# 2. API on http://localhost:8000
cd api
python3.13 -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
cp .env.example .env && set -a && source .env && set +a
python manage.py migrate
python manage.py seed_demo
python manage.py runserver

# 3. App (new terminal)
cd mobile
npm ci
cp .env.example .env
npm run web          # opens http://localhost:8081
```

### Running on a phone

Native iOS/Android builds were **not** run in CI or while building this project. The same
code is exercised through the web export in Jest and Playwright. To try it on a device:

1. Install **Expo Go** from the App Store or Google Play.
2. Point the app at your computer's LAN address, e.g. `EXPO_PUBLIC_API_URL=http://192.168.1.20:8000`
   in `mobile/.env`, and allow that host in the API (`DJANGO_ALLOWED_HOSTS=...,192.168.1.20`).
   Run the API with `python manage.py runserver 0.0.0.0:8000`.
3. `cd mobile && npm start`, then scan the QR code with Expo Go (Android) or the Camera app (iOS).

Simulators work the same way (`npm run ios` / `npm run android`; the Android emulator
reaches your machine at `http://10.0.2.2:8000`). For store builds use EAS:
`npx eas-cli@latest build`.

## Demo accounts

All demo accounts use the password **`doorlist-demo`**. The sign-in screen has one-tap
shortcuts.

| Role | Email | Try this |
| --- | --- | --- |
| Host | `maya@doorlist.test` | Hosting tab → *Sunday Park Run & Kopi* → raise capacity and watch the waitlist move |
| Door staff | `dev@doorlist.test` | Hosting → *Jalan Mawar Street Party* (starts within the hour) → Door check-in |
| Guest | `sam@doorlist.test` | Tickets tab: going to two events, 2nd on a waitlist |
| Second host | `aisha@doorlist.test` | Hosts the coding club and the cancelled durian feast |

The invite-only *Residents' Association AGM* uses the code **`DESAAGM7`**. Thirty more
neighbours (`*@neighbours.test`) fill the guest lists. A guided walk-through is in
[docs/README.md](docs/README.md#tutorial-a-ten-minute-tour).

## Configuration

API (`api/.env.example`):

| Variable | Default | Purpose |
| --- | --- | --- |
| `DJANGO_DEBUG` | `false` | development mode; allows a built-in dev secret key |
| `DJANGO_SECRET_KEY` | (none) | **required** when not in debug; signs JWTs unless `JWT_SIGNING_KEY` is set |
| `DJANGO_ALLOWED_HOSTS` | `localhost,127.0.0.1,[::1]` | hosts the API answers to |
| `DATABASE_URL` | `postgres://doorlist:doorlist@localhost:5432/doorlist` | PostgreSQL connection |
| `CORS_ALLOWED_ORIGINS` | `http://localhost:8081,http://localhost:8080,http://localhost:19006` | browser origins allowed to call `/api/*` |
| `JWT_ACCESS_MINUTES` | `30` | access token lifetime |
| `JWT_REFRESH_DAYS` | `14` | refresh token lifetime (rotated on use) |
| `JWT_SIGNING_KEY` | (secret key) | separate key for JWTs |
| `AUTH_THROTTLE_RATE` | `20/min` | per-IP limit for sign-up, sign-in and refresh |
| `LOG_LEVEL` | `INFO` | root log level |
| `SECURE_COOKIES`, `SECURE_SSL_REDIRECT`, `SECURE_HSTS_SECONDS` | off | HTTPS hardening for production |
| `SEED_DEMO` | `false` (`true` in compose) | Docker entrypoint loads demo data into an empty database |

App (`mobile/.env.example`):

| Variable | Default | Purpose |
| --- | --- | --- |
| `EXPO_PUBLIC_API_URL` | `http://localhost:8000` | API base URL, baked into the bundle at build time |

## Scripts

| Where | Command | Does |
| --- | --- | --- |
| `api/` | `make install` | install runtime and dev dependencies |
| `api/` | `make run` | dev server on :8000 |
| `api/` | `make migrate` / `make seed` | apply migrations / reset and load demo data |
| `api/` | `make lint` / `make format` | ruff check + format check / auto-fix |
| `api/` | `make typecheck` | mypy |
| `api/` | `make check` | Django deploy checks and migration drift |
| `api/` | `make test` | all tests with coverage (`test-unit`, `test-integration` for subsets) |
| `api/` | `make openapi` | regenerate `docs/openapi.yaml` |
| `mobile/` | `npm start` / `npm run web` | Expo dev server / in the browser |
| `mobile/` | `npm run ios` / `npm run android` | open in a simulator |
| `mobile/` | `npm run build:web` | static web export to `dist/` |
| `mobile/` | `npm run lint` / `npm run format:check` / `npm run typecheck` | quality checks |
| `mobile/` | `npm test` | Jest + React Native Testing Library |
| `e2e/` | `npm run smoke` / `npm run screenshots` | Playwright smoke test / and refresh README screenshots |
| root | `docker compose up --build` | the whole stack |

## Project structure

```text
doorlist/
├── api/                      Django REST API
│   ├── accounts/             user model, auth endpoints
│   ├── config/               settings, URLs, error envelope, OpenAPI helpers
│   ├── events/               models, domain rules, services, serializers, views, seed
│   ├── tests/                unit/ (no DB) · integration/ (HTTP + PostgreSQL)
│   ├── Dockerfile · Makefile · pyproject.toml · requirements*.txt
├── mobile/                   Expo app
│   ├── src/app/              Expo Router screens (auth, tabs, event/[id]/…)
│   ├── src/components/       UI kit, EventCard, TicketStub, RsvpPanel, DoorCheckIn, EventForm
│   ├── src/api/ · auth/ · lib/   client + hooks, session, formatting and validation
│   ├── src/__tests__/        Jest + RNTL tests
│   └── Dockerfile · nginx.conf · app.json
├── e2e/                      Playwright smoke test and a tiny static server
├── docs/                     architecture, API, database, ADRs, diagrams, screenshots, openapi.yaml
├── .github/                  CI workflow, Dependabot, issue and PR templates
├── docker-compose.yml
└── CHANGELOG.md · CONTRIBUTING.md · SECURITY.md · PUSHING.md · LICENSE
```

## Testing

| Suite | Count | Command |
| --- | --- | --- |
| API unit (domain rules, OpenAPI completeness) | 52 | `cd api && pytest tests/unit` |
| API integration (HTTP + PostgreSQL, incl. a 12-thread last-seat race) | 47 | `cd api && pytest -m integration` |
| App (Jest + React Native Testing Library) | 41 | `cd mobile && npm test` |
| Browser smoke (Playwright, 390 × 844, fails on console errors) | 1 flow, 9 steps | see below |

API line coverage is 96 % (`make test`). Integration tests need PostgreSQL;
pytest-django creates and migrates a `test_doorlist` database (the role needs `CREATEDB`).

The smoke test signs in as the guest, RSVPs, checks the waitlist place, opens an invite-only
event, checks a guest in as door staff (including a duplicate scan) and creates an event as
the host:

```bash
# API with fresh demo data
cd api && python manage.py seed_demo --reset && python manage.py runserver &
# Web build served on :8080
cd mobile && EXPO_PUBLIC_API_URL=http://localhost:8000 npm run build:web
cd ../e2e && npm ci && npx playwright install chromium
node serve.mjs ../mobile/dist 8080 &
npm run smoke            # SCREENSHOTS=1 (npm run screenshots) refreshes docs/screenshots
```

Set `CORS_ALLOWED_ORIGINS=http://localhost:8080` for the API when serving the build on 8080
(it's in the defaults). Set `CHROME_PATH` to use an installed Chrome instead of Playwright's
Chromium.

## Deployment

- **Single host:** `docker compose up -d --build` behind a TLS proxy (Caddy, Traefik,
  nginx). Set a real `DJANGO_SECRET_KEY`, `DJANGO_ALLOWED_HOSTS`, `CORS_ALLOWED_ORIGINS`,
  `SEED_DEMO=false` and the `SECURE_*` variables.
- **Managed platforms:** the API image runs anywhere that runs containers (Fly.io, Render,
  Railway, Cloud Run) with a managed PostgreSQL. The entrypoint applies migrations on start.
  Health checks: `/healthz` and `/readyz`.
- **Web build:** any static host. Build with `EXPO_PUBLIC_API_URL` set to the public API and
  configure SPA fallback to `index.html`, as `mobile/nginx.conf` does.
- **Mobile:** `npx eas-cli@latest build --platform all`, then `eas submit`.

The Docker images weren't built while creating this project (the build environment
couldn't reach Docker Hub). `docker compose config` validated the compose file and the API
was run under gunicorn with production settings. CI builds both images on every push.

## Roadmap

- [ ] Push notifications when you're promoted off the waitlist (Expo Notifications)
- [ ] QR codes on tickets and camera scanning at the door (expo-camera)
- [ ] Time-zone picker for events created away from home
- [ ] Offline door mode: cache the guest list and sync check-ins later
- [ ] Recurring events and series
- [ ] CSV export of the guest list for hosts
- [ ] Server-side refresh-token revocation

## Contributing

Contributions are welcome! Read [CONTRIBUTING.md](CONTRIBUTING.md) for setup, checks and
commit conventions, and follow the [Code of Conduct](CODE_OF_CONDUCT.md). Report security
issues privately as described in [SECURITY.md](SECURITY.md). To publish your own copy of this
repository, see [PUSHING.md](PUSHING.md).

## License

[MIT](LICENSE) © 2026 Doorlist contributors
