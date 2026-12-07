# API reference

The Doorlist REST API serves the mobile app and the web build. This page is the
human-friendly overview; the full machine-readable contract is
[openapi.yaml](openapi.yaml) (OpenAPI 3.0, generated from the code with
`make openapi`). A running API also serves:

- `GET /api/v1/openapi.yaml`: the same document, live
- `GET /api/docs`: Swagger UI for trying requests in the browser

## Basics

| | |
| --- | --- |
| Base URL | `http://localhost:8000/api/v1` |
| Format | JSON in and out (`Content-Type: application/json`), camelCase field names |
| Auth | `Authorization: Bearer <access token>` on everything except sign-up, sign-in and refresh |
| Tokens | access token: 30 minutes; refresh token: 14 days, rotated on every refresh |
| Times | ISO 8601 with offset; the API stores and returns UTC (`Z`) |
| IDs | UUIDs |
| Rate limit | sign-up, sign-in and refresh share `AUTH_THROTTLE_RATE` (default 20/min per IP) |

Health probes live outside the versioned prefix: `GET /healthz` (process up) and
`GET /readyz` (database reachable, `503` if not).

## Errors

Every non-2xx response has the same shape:

```json
{
  "error": {
    "code": "not_enough_seats",
    "message": "Only 1 more seat(s) are free right now.",
    "seatsAvailable": 1
  }
}
```

`code` is stable and safe to branch on; `message` is written for people. Validation errors
add `fields`, a map of field name to messages:

```json
{ "error": { "code": "validation_error", "message": "Some fields are invalid.",
             "fields": { "startsAt": ["Start time must be in the future."] } } }
```

| HTTP | `code` | When | Extra fields |
| --- | --- | --- | --- |
| 400 | `validation_error` | a field is missing, malformed or out of range | `fields` |
| 400 | `too_many_plus_ones` | party is bigger than the event allows | `maxPlusOnes` |
| 400 | `bad_request` | body is not valid JSON | |
| 401 | `unauthenticated` | no token | |
| 401 | `invalid_token` | token malformed or expired (refresh, then retry) | |
| 401 | `invalid_credentials` | wrong email or password | |
| 403 | `forbidden` | your role on this event doesn't allow it | |
| 404 | `not_found` | no such resource, or an unlisted event you aren't connected to | |
| 404 | `ticket_not_found` | no ticket with that code for this event | |
| 409 | `already_rsvped` | you already have an active RSVP (use PATCH) | `status` |
| 409 | `rsvp_closed` | past the RSVP deadline (or the start) | |
| 409 | `event_cancelled` | the event was cancelled | |
| 409 | `event_ended` | the event is over | |
| 409 | `not_enough_seats` | growing a seated party needs more free seats | `seatsAvailable` |
| 409 | `capacity_below_seated` | new capacity is below confirmed seats | `seatsTaken` |
| 409 | `invalid_transition` | e.g. cancelling an already-cancelled RSVP | `current`, `target` |
| 409 | `rsvp_not_active` | changing a cancelled or checked-in RSVP | `status` |
| 409 | `already_checked_in` | duplicate scan, or cancelling after arriving | `guest`, `checkedInAt` |
| 409 | `not_on_list` | ticket belongs to a waitlisted or cancelled RSVP | `guest`, `status` |
| 409 | `not_checked_in` | undoing a check-in that didn't happen | `status` |
| 409 | `check_in_not_open` | more than two hours before the start | `opensAt` |
| 409 | `check_in_closed` | the event has ended | |
| 409 | `already_host` | adding the host as staff | |
| 429 | `rate_limited` | too many auth requests | |

## Endpoints

### Auth

| Method | Path | Body | Success |
| --- | --- | --- | --- |
| POST | `/auth/signup` | `{email, displayName, password}` | `201 {access, refresh, user}` |
| POST | `/auth/login` | `{email, password}` | `200 {access, refresh, user}` |
| POST | `/auth/refresh` | `{refresh}` | `200 {access, refresh}` |
| GET | `/me` | | `200 User` |

### Events

| Method | Path | Who | Notes |
| --- | --- | --- | --- |
| GET | `/events?limit=` | anyone signed in | upcoming **public** published events, soonest first |
| POST | `/events` | anyone signed in | you become the host; start must be in the future |
| GET | `/events/hosting?past=` | anyone signed in | events you host or staff |
| GET | `/events/by-code/{code}` | anyone signed in | finds unlisted events too; code is case- and dash-insensitive |
| GET | `/events/{id}` | visible to you | public, or you're the host, staff or have an RSVP |
| PATCH | `/events/{id}` | host, co-host | partial update; raising `capacity` promotes waitlisted guests (`promoted` in the response) |
| POST | `/events/{id}/cancel` | host | cancels every going/waitlisted RSVP |

`Event` responses include computed fields for the viewer:

| Field | Meaning |
| --- | --- |
| `seats` | `{capacity, taken, available, waitlisted, checkedIn}`; `taken` and `checkedIn` count people, `waitlisted` counts parties |
| `myRole` | `host`, `cohost`, `door` or `null` |
| `myRsvp` | your RSVP (with ticket code) or `null` |
| `rsvpOpen`, `rsvpClosesAt` | whether you can RSVP now, and until when |
| `checkInWindow` | `{opensAt, closesAt}`: two hours before the start until the end |
| `inviteCode` | always for public events; for unlisted events only for the team |

### Team

| Method | Path | Who | Notes |
| --- | --- | --- | --- |
| GET | `/events/{id}/staff` | host, co-host, door | |
| POST | `/events/{id}/staff` | host | `{email, role: cohost \| door}`; adding an existing member changes their role |
| DELETE | `/events/{id}/staff/{userId}` | host | `204` |

### RSVPs

| Method | Path | Who | Notes |
| --- | --- | --- | --- |
| GET | `/events/{id}/rsvp` | you | your RSVP for the event |
| POST | `/events/{id}/rsvp` | you | `{plusOnes?, note?, inviteCode?}`: `going` if the whole party fits, else `waitlisted`; `inviteCode` is needed the first time for an unlisted event |
| PATCH | `/events/{id}/rsvp` | you | `{plusOnes?, note?}`: growing needs free seats (and an open deadline); shrinking promotes the waitlist |
| DELETE | `/events/{id}/rsvp` | you | `200 {rsvp, promoted}`; allowed until the event ends, not after check-in |
| GET | `/me/rsvps?scope=upcoming\|past` | you | your tickets, with an event summary |
| GET | `/events/{id}/rsvps/{rsvpId}/history` | the guest, or event staff | audit trail |

`Rsvp` fields: `id, eventId, user{id, displayName, email?}, status, plusOnes, partySize,
ticketCode, note, waitlistPosition, checkedInAt, createdAt, updatedAt`. `ticketCode` and
`email` are only included for the guest themself and for event staff.

### Door

| Method | Path | Who | Notes |
| --- | --- | --- | --- |
| GET | `/events/{id}/rsvps?status=&q=` | host, co-host, door | guest list with `counts`; `q` matches name, email or ticket code |
| POST | `/events/{id}/check-ins` | host, co-host, door | `{ticketCode}` or `{rsvpId}`; `201` with the RSVP |
| DELETE | `/events/{id}/check-ins/{rsvpId}` | host, co-host, door | undo; RSVP goes back to `going` |

Guest-list `counts`: `going` and `checkedIn` (parties), `waitlisted`, `cancelled`,
`expectedPeople` (people holding seats) and `arrivedPeople` (people checked in).

## Walkthrough with curl

Start the stack with demo data (`docker compose up --build`, or see the README), then:

```bash
API=http://localhost:8000/api/v1

# Sign in as the guest demo account and keep the access token.
TOKEN=$(curl -s -X POST $API/auth/login -H 'content-type: application/json' \
  -d '{"email":"sam@doorlist.test","password":"doorlist-demo"}' | python3 -c 'import sys,json;print(json.load(sys.stdin)["access"])')
AUTH="Authorization: Bearer $TOKEN"

# Upcoming public events.
curl -s $API/events -H "$AUTH" | python3 -m json.tool | head -40

# Find the unlisted AGM by its invite code, then RSVP with the code.
EVENT=$(curl -s $API/events/by-code/desa-agm7 -H "$AUTH" | python3 -c 'import sys,json;print(json.load(sys.stdin)["id"])')
curl -s -X POST $API/events/$EVENT/rsvp -H "$AUTH" -H 'content-type: application/json' \
  -d '{"plusOnes":0,"inviteCode":"DESAAGM7","note":"Bringing the minutes"}'

# Your tickets.
curl -s $API/me/rsvps -H "$AUTH" | python3 -m json.tool | head -30

# Cancel: the response says how many waitlisted parties were promoted.
curl -s -X DELETE $API/events/$EVENT/rsvp -H "$AUTH"
```

Door staff (`dev@doorlist.test`) can then check a guest in at tonight's street party:

```bash
curl -s -X POST $API/events/<street-party-id>/check-ins -H "Authorization: Bearer <dev token>" \
  -H 'content-type: application/json' -d '{"ticketCode":"k7q-2m9"}'
```

## Versioning

Paths are prefixed with `/api/v1`. Additive changes (new fields, new endpoints) stay in v1;
removing or renaming fields would mean `/api/v2`. The OpenAPI `info.version` follows the
app version in [CHANGELOG.md](../CHANGELOG.md).
