# Architecture decision records

Significant decisions are written down as short records in the
[MADR](https://adr.github.io/madr/) format: the context, the options we looked at, what we
chose and what it costs us. Records are never edited after they're accepted; a new record
supersedes an old one instead.

| # | Decision | Status | Date |
| --- | --- | --- | --- |
| [0001](0001-django-drf-api-and-expo-mobile-app.md) | Django + DRF API and an Expo mobile app | Accepted | 2026-12-07 |
| [0002](0002-serialize-seat-changes-with-an-event-row-lock.md) | Serialize seat changes with an event row lock | Accepted | 2026-12-07 |
| [0003](0003-strict-fifo-waitlist.md) | Strict first-in, first-out waitlist | Accepted | 2026-12-07 |
| [0004](0004-store-utc-display-in-the-event-time-zone.md) | Store instants in UTC, display in the event's time zone | Accepted | 2026-12-07 |

To add one, copy the newest file, bump the number, and link it in this table.
