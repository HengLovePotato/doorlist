# Changelog

All notable changes to this project are documented here. The format is based on
[Keep a Changelog 1.1.0](https://keepachangelog.com/en/1.1.0/), and this project adheres to
[Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.1.0] - 2026-12-07

### Added

- Email sign-up and sign-in with short-lived JWT access tokens and rotating refresh tokens;
  the app refreshes silently and signs out when the refresh token expires.
- Events with venue, time zone, capacity, plus-one limit, optional RSVP deadline and public
  or unlisted (invite-code-only) visibility; hosts can edit or cancel them.
- Per-event teams: co-hosts (edit + door) and door staff (door only).
- RSVPs with plus-ones and a note. Guests get a seat when their whole party fits, otherwise
  they join a strict first-come waitlist and are promoted automatically when seats free up
  (cancellations, smaller parties, raised capacity).
- Six-character ticket codes from an unambiguous alphabet; door check-in by code or from the
  guest list, with duplicate-scan and not-on-the-list warnings and undo. Check-in opens two
  hours before the start.
- Guest list with search (name, email, ticket code), status filters and live counts.
- Append-only RSVP history with the actor (or the system) for every change.
- Expo SDK 58 app with Discover, Tickets, Hosting and Profile tabs, event, door, guest list,
  team and event form screens; runs on iOS, Android and the web.
- Django admin for support lookups (RSVPs read-only).
- Demo seed with four accounts and seven events relative to the current time.
- OpenAPI 3 document generated from the code, Swagger UI at `/api/docs`.
- Tests: 52 API unit tests, 47 API integration tests against PostgreSQL (including a
  parallel last-seat race), 41 Jest/React Native Testing Library tests and a Playwright
  smoke test of the web build.
- Docker Compose stack (PostgreSQL, API, web), GitHub Actions CI, Dependabot, issue and
  pull request templates, architecture docs, ADRs and diagrams.

[Unreleased]: https://github.com/YOUR-USERNAME/doorlist/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/YOUR-USERNAME/doorlist/releases/tag/v0.1.0
