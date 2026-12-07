# Contributing to Doorlist

Thanks for helping! This guide gets you from a fresh clone to a merged pull request.

## Ground rules

- Be kind; see the [Code of Conduct](CODE_OF_CONDUCT.md).
- Report security problems privately ([SECURITY.md](SECURITY.md)), not in issues.
- Open an issue before large changes so we can agree on the approach.

## Set up

You need Python 3.13, Node 22, PostgreSQL 16 (or Docker) and git.

```bash
# Database (or: docker compose up -d db)
psql -U postgres -c "CREATE ROLE doorlist LOGIN PASSWORD 'doorlist' CREATEDB;"
createdb -U postgres -O doorlist doorlist

# API
cd api
python3.13 -m venv .venv && source .venv/bin/activate
make install            # pip install -r requirements-dev.txt
cp .env.example .env    # then: set -a; source .env; set +a
make migrate seed run   # http://localhost:8000

# Mobile app (another terminal)
cd mobile
npm ci
cp .env.example .env
npm run web             # or: npm start, then scan the QR code with Expo Go
```

## Before you push

| Where | Command | What it checks |
| --- | --- | --- |
| `api/` | `make lint` | ruff lint + format |
| `api/` | `make typecheck` | mypy with django-stubs |
| `api/` | `make check` | Django system checks, migrations in sync |
| `api/` | `make test` | unit + integration tests (needs PostgreSQL) with coverage |
| `api/` | `make openapi` | regenerate `docs/openapi.yaml` after API changes |
| `mobile/` | `npm run lint && npm run format:check && npm run typecheck && npm test` | ESLint, Prettier, TypeScript, Jest |
| `e2e/` | see the README's *Testing* section | Playwright smoke test on the web build |

CI runs all of these on every pull request.

## Where things go

- **Business rules** go in `api/events/domain.py` as pure functions with unit tests.
- **Use cases** (transactions, locks, permissions) go in `api/events/services.py`. Anything
  that can change seat usage must call `_lock_event()` first (ADR 0002).
- **Views** only parse, call a service and serialize.
- **Screens** live in `mobile/src/app/` (Expo Router); reusable pieces in `components/`,
  data hooks in `api/hooks.ts`.
- **Schema changes**: edit `models.py`, run `python manage.py makemigrations`, update
  [docs/DATABASE.md](docs/DATABASE.md).
- **Big decisions**: add an ADR in [docs/adr/](docs/adr/README.md).

## Commits and pull requests

We use [Conventional Commits](https://www.conventionalcommits.org/):

```text
feat(rsvp): let guests leave a note for the host
fix(door): accept ticket codes typed with spaces
docs(api): document the not_on_list error
```

Common types: `feat`, `fix`, `docs`, `test`, `refactor`, `build`, `ci`, `chore`, `style`.
Keep pull requests focused, fill in the template, add tests for new behaviour and a line
under *Unreleased* in [CHANGELOG.md](CHANGELOG.md) for anything users will notice.

## Style

- Python: ruff (line length 100), type hints everywhere, f-strings, no bare `except`.
- TypeScript: strict mode, Prettier (single quotes, width 100), no `any` without a comment.
- Copy: short, friendly, specific ("Only 2 spots left", not "Insufficient capacity").
