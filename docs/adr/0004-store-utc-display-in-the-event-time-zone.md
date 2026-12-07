---
status: accepted
date: 2026-12-07
---

# Store instants in UTC, display in the event's time zone

## Context and problem statement

Events happen at a place, so "7 pm" means 7 pm where the event is, even for a guest who is
travelling. Deadlines, the check-in window and "upcoming" filters, on the other hand, are
comparisons between instants. How do we store and show times?

## Decision drivers

- Correct comparisons regardless of server or phone time zone.
- Guests see the local start time of the event.
- No date library in the app bundle if we can avoid it.

## Considered options

1. Store `timestamptz` instants plus an IANA `timezone` per event; format with
   `Intl.DateTimeFormat({timeZone})` in the app
2. Store local wall-clock times (`timestamp without time zone`) plus a zone
3. Store UTC only and show times in each viewer's own zone

## Decision outcome

Chosen option: **option 1**. The API validates the zone name with `zoneinfo`; the app
formats every displayed time in the event's zone and labels it ("Kuala Lumpur time").

For **entering** times, the create/edit form uses the device's own zone and records it as
the event's zone. Hosts almost always create events where they live, and this avoids
shipping a time-zone database to convert arbitrary wall-clock times on the phone.

### Consequences

- Good: all rule checks (deadline, check-in window, upcoming lists) are simple instant
  comparisons in PostgreSQL and Python.
- Good: a guest abroad sees "Sat 12 Dec · 7:00 pm, Kuala Lumpur time".
- Bad: a host can't yet create an event in a different zone from their phone's. Adding a
  zone picker plus a small conversion library is on the roadmap.
- Bad: devices without full `Intl` time-zone data fall back to local time (handled in
  `lib/format.ts`).
