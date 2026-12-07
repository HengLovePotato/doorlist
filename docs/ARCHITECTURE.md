# Architecture

This document explains how Doorlist is put together and why. It follows the
[C4 model](https://c4model.com/) (context → containers → components) and ends with the
cross-cutting rules every change should respect.

- [Goals and non-goals](#goals-and-non-goals)
- [System context (C4 level 1)](#system-context-c4-level-1)
- [Containers (C4 level 2)](#containers-c4-level-2)
- [API components (C4 level 3)](#api-components-c4-level-3)
- [Mobile app structure](#mobile-app-structure)
- [Key flows](#key-flows)
- [Data flow](#data-flow)
- [Cross-cutting concerns](#cross-cutting-concerns)
- [Deployment](#deployment)
- [Known limitations](#known-limitations)

## Goals and non-goals

**Goals**

1. **Never oversell.** A guest only holds a seat if their whole party fits, even when many
   people RSVP for the last seat at the same moment.
2. **A waitlist people can trust.** First come, first served, promoted automatically when a
   seat frees up, with an audit trail of every change.
3. **Fast at the door.** One screen, one text box: type the code, see "in", "already in" or
   "not on the list".
4. **One app for every role.** The same account can host one event, staff another and RSVP
   to a third; permissions are per event.
5. **Boring to run.** One database, one API process type, a static web build; `docker compose up`.

**Non-goals (for 0.1)**

- Payments or paid tickets.
- Push notifications and email (guests see promotions when they open the app).
- QR scanning (codes are typed; see the roadmap in the README).
- Multi-tenant organisations, recurring events.

## System context (C4 level 1)

```mermaid
%% C4 level 1: system context.
flowchart TB
    guest["<b>Guest</b><br/>[Person]<br/>Finds events, RSVPs,<br/>shows a ticket code"]
    host["<b>Host / co-host</b><br/>[Person]<br/>Creates events, watches<br/>seats, manages the team"]
    door["<b>Door staff</b><br/>[Person]<br/>Checks guests in<br/>on arrival"]
    admin["<b>Support admin</b><br/>[Person]<br/>Looks up records"]

    doorlist["<b>Doorlist</b><br/>[Software system]<br/>Events, RSVPs with plus-ones,<br/>a strict first-come waitlist<br/>and ticket-code check-in"]

    stores["<b>App Store / Play Store / Expo Go</b><br/>[External system]<br/>Distributes the mobile app"]

    guest -- "Uses (phone or browser)" --> doorlist
    host -- "Uses" --> doorlist
    door -- "Uses at the venue" --> doorlist
    admin -- "Uses Django admin" --> doorlist
    stores -. "installs the app on phones" .-> guest

    classDef person fill:#1E1B2E,stroke:#1E1B2E,color:#FFFFFF
    classDef system fill:#D9480F,stroke:#A83A10,color:#FFFFFF
    classDef external fill:#E6E0D6,stroke:#6B6578,color:#1E1B2E
    class guest,host,door,admin person
    class doorlist system
    class stores external
```

Rendered: [diagrams/c4-context.svg](diagrams/c4-context.svg)

## Containers (C4 level 2)

```mermaid
%% C4 level 2: containers.
flowchart TB
    people["<b>Guests, hosts, door staff</b><br/>[People]"]
    admin["<b>Support admin</b><br/>[Person]"]

    subgraph boundary["Doorlist"]
        direction TB
        app["<b>Mobile app</b><br/>[Expo SDK 58 · React Native · TypeScript]<br/>Expo Router screens, TanStack Query,<br/>tokens in SecureStore"]
        web["<b>Web build</b><br/>[Expo web export · nginx]<br/>Same app as a static SPA"]
        api["<b>REST API</b><br/>[Django 6 · DRF · gunicorn]<br/>Auth, events, RSVPs, waitlist,<br/>check-in; OpenAPI at /api/v1/openapi.yaml"]
        adminui["<b>Admin site</b><br/>[Django admin]<br/>Read-mostly support views"]
        db[("<b>Database</b><br/>[PostgreSQL 16]<br/>users, events, event_staff,<br/>rsvps, rsvp_history")]
    end

    people -- "Uses on iOS / Android" --> app
    people -- "Uses in a browser" --> web
    admin -- "HTTPS" --> adminui
    app -- "JSON over HTTPS<br/>Bearer JWT" --> api
    web -- "JSON over HTTPS<br/>Bearer JWT (CORS)" --> api
    adminui -- "in-process" --- api
    api -- "SQL (psycopg 3)<br/>row locks on events" --> db

    classDef person fill:#1E1B2E,stroke:#1E1B2E,color:#FFFFFF
    classDef container fill:#D9480F,stroke:#A83A10,color:#FFFFFF
    classDef store fill:#1F6F5C,stroke:#1F6F5C,color:#FFFFFF
    class people,admin person
    class app,web,api,adminui container
    class db store
    style boundary fill:#F6F3EE,stroke:#A83A10,stroke-dasharray: 6 4
```

Rendered: [diagrams/c4-container.svg](diagrams/c4-container.svg)

| Container | Technology | Responsibility |
| --- | --- | --- |
| Mobile app | Expo SDK 58, React Native 0.88, Expo Router, TanStack Query | All screens for guests, hosts and door staff. Keeps the token pair in the OS keychain (SecureStore). |
| Web build | `expo export --platform web`, served by nginx | The same code as a static single-page app; used for the browser demo and the Playwright smoke test. |
| REST API | Django 6.1, Django REST Framework 3.18, SimpleJWT, drf-spectacular, gunicorn | Validation, authorization, business rules, persistence, OpenAPI document. Stateless; scale by adding workers. |
| Admin site | Django admin | Support staff can look up users, events and RSVP histories. RSVP rows are read-only there so the waitlist rules can't be bypassed. |
| Database | PostgreSQL 16 | Single source of truth. Constraints back up the rules in code (see [DATABASE.md](DATABASE.md)). |

## API components (C4 level 3)

```mermaid
%% C4 level 3: components inside the REST API.
flowchart TB
    client["Mobile / web app"]

    subgraph api["REST API (Django + DRF)"]
        direction TB
        auth["<b>Auth views</b><br/>accounts/views.py<br/>signup · login · refresh · me"]
        jwt["<b>JWT authentication</b><br/>SimpleJWT (HS256, rotating refresh)"]
        views["<b>Event views</b><br/>events/views.py<br/>parse → call service → serialize"]
        ser["<b>Serializers</b><br/>events/serializers.py<br/>camelCase validation and shapes"]
        svc["<b>Service layer</b><br/>events/services.py<br/>transactions · SELECT … FOR UPDATE<br/>authorization · history"]
        domain["<b>Domain rules</b><br/>events/domain.py<br/>state machine · strict-FIFO plan<br/>check-in window · codes"]
        models["<b>Models / ORM</b><br/>events/models.py · accounts/models.py<br/>constraints and indexes"]
        errors["<b>Error envelope</b><br/>config/errors.py"]
        schema["<b>OpenAPI generator</b><br/>drf-spectacular"]
    end

    db[("PostgreSQL 16")]

    client --> auth
    client --> views
    jwt -.-> views
    views --> ser
    views --> svc
    svc --> domain
    svc --> models
    auth --> models
    models --> db
    svc -. "ApiError" .-> errors
    views -. "schema from views and serializers" .-> schema

    classDef comp fill:#FFFFFF,stroke:#A83A10,stroke-width:1.5px,color:#1E1B2E
    classDef core fill:#FDE8DC,stroke:#A83A10,stroke-width:2px,color:#1E1B2E
    classDef ext fill:#1E1B2E,stroke:#1E1B2E,color:#FFFFFF
    class auth,jwt,views,ser,models,errors,schema comp
    class svc,domain core
    class client,db ext
    style api fill:#F6F3EE,stroke:#A83A10,stroke-dasharray: 6 4
```

Rendered: [diagrams/c4-component.svg](diagrams/c4-component.svg)

The layering rule is simple and enforced by review:

| Layer | May import | Must not |
| --- | --- | --- |
| `views.py` | serializers, services | contain business rules or touch the ORM for writes |
| `services.py` | domain, models | know about HTTP or serializers |
| `domain.py` | models' enums, `config.errors` | touch the database or the clock |

Because `domain.py` is pure, the rules have 49 fast unit tests
([`tests/unit/test_domain.py`](../api/tests/unit/test_domain.py)); the services are covered
through the HTTP API against a real PostgreSQL database
([`tests/integration/`](../api/tests/integration)).

### Folder layout (API)

```text
api/
├── config/          settings, URLs, error envelope, OpenAPI helpers, test settings
├── accounts/        custom User (email login), sign-up / sign-in / refresh / me
├── events/
│   ├── models.py        Event, EventStaff, Rsvp, RsvpHistory (+ constraints)
│   ├── domain.py        pure rules
│   ├── services.py      use cases (transactions, locks, authorization)
│   ├── serializers.py   request/response shapes
│   ├── views.py, urls.py
│   ├── admin.py
│   └── management/commands/seed_demo.py
└── tests/           unit/ (no DB) and integration/ (HTTP + PostgreSQL)
```

## Mobile app structure

```text
mobile/src/
├── app/                         Expo Router: every file is a screen
│   ├── _layout.tsx              providers: SafeArea, React Query, Session
│   ├── index.tsx                redirect by session state
│   ├── (auth)/sign-in, sign-up
│   └── (app)/                   requires a session
│       ├── (tabs)/discover, tickets, hosting, profile
│       ├── event/[id]/index     details + RSVP panel + host tools
│       ├── event/[id]/door      door check-in
│       ├── event/[id]/guests    guest list with search and filters
│       ├── event/[id]/team      co-hosts and door staff
│       ├── event/[id]/edit      edit form (modal)
│       └── event-new            create form (modal)
├── api/        client.ts (fetch + refresh), hooks.ts (React Query), types.ts
├── auth/       session.tsx (token storage, restore on launch)
├── components/ ui kit, EventCard, TicketStub, SeatBar, RsvpPanel, DoorCheckIn, EventForm
├── lib/        format.ts (dates in the event's zone), validation.ts, storage.ts
└── theme.ts
```

- **Server state** lives in TanStack Query. Any mutation that can change seats invalidates
  `events`, `tickets` and `guests` so every list stays consistent.
- **Session state** lives in a small React context. Tokens are stored with
  `expo-secure-store` on devices and `localStorage` on the web build.
- **Time zones**: events carry an IANA zone; the app formats times in that zone with
  `Intl.DateTimeFormat`, so a guest abroad still sees the local start time.
  The create/edit form takes wall-clock times in the device's zone (ADR 0004 explains why).

## Key flows

### Sign-in and silent refresh

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant App as Mobile app
    participant Store as SecureStore / localStorage
    participant API as Doorlist API
    participant DB as PostgreSQL

    U->>App: Email + password
    App->>API: POST /api/v1/auth/login
    API->>DB: Find user by lower(email), verify PBKDF2 hash
    alt wrong credentials
        API-->>App: 401 invalid_credentials
        App-->>U: "Email or password is incorrect."
    else ok
        API-->>App: 200 {access (30 min), refresh (14 days), user}
        App->>Store: Save token pair
        App-->>U: Discover tab
    end

    Note over App,API: Later, the access token has expired
    App->>API: GET /api/v1/me/rsvps (Bearer old access)
    API-->>App: 401 invalid_token
    App->>API: POST /api/v1/auth/refresh {refresh}
    alt refresh still valid
        API-->>App: 200 {access, refresh} (rotated)
        App->>Store: Save new pair
        App->>API: Retry GET /api/v1/me/rsvps
        API-->>App: 200 tickets
    else refresh expired
        API-->>App: 401 invalid_token
        App->>Store: Clear tokens
        App-->>U: Back to sign-in
    end
```

Concurrent 401s share a single refresh request (`refreshing` promise in
[`client.ts`](../mobile/src/api/client.ts)).

### Cancelling frees a seat and promotes the waitlist (core flow)

```mermaid
sequenceDiagram
    autonumber
    actor G as Guest A (going)
    participant App as Mobile app
    participant API as Views + services
    participant Rules as domain.py
    participant DB as PostgreSQL
    actor W as Guest B (1st on waitlist)

    G->>App: "Can't make it" (tap twice to confirm)
    App->>API: DELETE /api/v1/events/{id}/rsvp
    API->>DB: BEGIN · SELECT … FROM events WHERE id = … FOR UPDATE
    Note over API,DB: Every seat-changing request for this event now queues behind this lock
    API->>Rules: assert_transition(going → cancelled)
    API->>DB: UPDATE rsvps SET status = 'cancelled' · INSERT rsvp_history
    API->>DB: SUM(1 + plus_ones) of going + checked_in · waitlist ordered by waitlisted_at, id
    API->>Rules: plan_promotions(capacity, taken, queue)
    Rules-->>API: [B] (stop at the first party that doesn't fit)
    API->>DB: UPDATE B → going, waitlisted_at = NULL · INSERT history (actor NULL, reason promoted)
    API->>DB: COMMIT
    API-->>App: 200 {rsvp: cancelled, promoted: 1}
    App-->>G: "Your spot went to the next person in line."
    W->>App: Pull to refresh Tickets
    App->>API: GET /api/v1/me/rsvps
    API-->>App: B is going, ticket active
```

The same promotion step runs after a party shrinks and after a host raises capacity.

### Door check-in

```mermaid
sequenceDiagram
    autonumber
    actor D as Door staff
    participant App as Door screen
    participant API as Doorlist API
    participant DB as PostgreSQL

    D->>App: Types "k7q-2m9"
    App->>App: Normalise to K7Q2M9
    App->>API: POST /api/v1/events/{id}/check-ins {ticketCode}
    API->>DB: Lock event row · check role (host / cohost / door)
    API->>API: Window open? (starts_at − 2 h ≤ now < ends_at)
    API->>DB: Find RSVP by (event_id, ticket_code)
    alt going
        API->>DB: status = checked_in, checked_in_at, checked_in_by · history
        API-->>App: 201 RSVP (checked_in)
        App-->>D: "Sam Lee is in · Guest + 1" (Undo available)
    else already checked in
        API-->>App: 409 already_checked_in {guest, checkedInAt}
        App-->>D: "Sam Lee is already in · Checked in at 7:05 pm"
    else waitlisted or cancelled
        API-->>App: 409 not_on_list {guest, status}
        App-->>D: "Wendy isn't on the list"
    else unknown code
        API-->>App: 404 ticket_not_found
    end
```

### RSVP lifecycle

```mermaid
stateDiagram-v2
    direction LR
    [*] --> going: RSVP and the whole party fits
    [*] --> waitlisted: RSVP when full (joins the back)
    waitlisted --> going: promoted (system, strict FIFO)
    going --> cancelled: guest cancels / event cancelled
    waitlisted --> cancelled: guest cancels / event cancelled
    cancelled --> going: re-RSVP, fits
    cancelled --> waitlisted: re-RSVP, full
    going --> checked_in: door staff check-in (window open)
    checked_in --> going: undo check-in

    note right of going
        Holds 1 + plus_ones seats.
        Growing the party needs free seats;
        shrinking frees seats and promotes.
    end note
    note right of checked_in
        Still holds seats.
        Cannot be cancelled.
    end note
```

The transition table lives in `TRANSITIONS` in [`domain.py`](../api/events/domain.py);
anything not in it fails with `409 invalid_transition`.

## Data flow

Level 0 shows Doorlist as one process; level 1 opens it up.

```mermaid
%% DFD level 0 (context): Doorlist as a single process and the people around it.
flowchart LR
    guest["Guest"]
    host["Host / co-host"]
    door["Door staff"]
    admin["Support admin"]
    system(("0<br/>Doorlist"))

    guest -- "sign-up, RSVPs, party changes, invite codes" --> system
    system -- "events, tickets, waitlist place" --> guest
    host -- "event details, capacity, team, cancellations" --> system
    system -- "seat counts, guest list, invite code" --> host
    door -- "ticket codes, check-ins, undo" --> system
    system -- "check-in result, arrivals, guest search" --> door
    admin -- "support lookups" --> system
    system -- "records (read-mostly)" --> admin

    classDef ext fill:#FDE8DC,stroke:#A83A10,color:#1E1B2E
    classDef proc fill:#FFFFFF,stroke:#1E1B2E,stroke-width:2px,color:#1E1B2E
    class guest,host,door,admin ext
    class system proc
```

```mermaid
%% DFD level 1: the main processes inside Doorlist and the data stores they use.
%% Read top to bottom: people → processes → data stores. Labels show "in / out".
flowchart TB
    guest["Guest"]
    host["Host / co-host"]
    door["Door staff"]

    p1(("1<br/>Authenticate"))
    p4(("4<br/>RSVP and<br/>waitlist"))
    p2(("2<br/>Manage<br/>events"))
    p3(("3<br/>Manage<br/>team"))
    p5(("5<br/>Door<br/>check-in"))

    d1[("D1 users")]
    d4[("D4 rsvps")]
    d5[("D5 rsvp_history")]
    d2[("D2 events")]
    d3[("D3 event_staff")]

    guest -- "credentials / JWT pair" --> p1
    guest -- "RSVP, party, cancel /<br/>ticket, place in line" --> p4
    host -- "details, capacity /<br/>seat counts" --> p2
    host -- "email + role" --> p3
    door -- "ticket code / in,<br/>already in, not on list" --> p5

    p2 -- "capacity raised:<br/>promote" --> p4

    p1 --- d1
    p3 -- "look up email" --> d1
    p4 --- d4
    p4 --> d5
    p4 -- "lock row,<br/>read capacity" --> d2
    p2 --- d2
    p3 --> d3
    p5 -- "role check" --> d3
    p5 --- d4
    p5 --> d5

    classDef ext fill:#FDE8DC,stroke:#A83A10,color:#1E1B2E
    classDef proc fill:#FFFFFF,stroke:#1E1B2E,stroke-width:2px,color:#1E1B2E
    classDef store fill:#DDF1EA,stroke:#1F6F5C,color:#1E1B2E
    class guest,host,door ext
    class p1,p2,p3,p4,p5 proc
    class d1,d2,d3,d4,d5 store
```

Rendered: [diagrams/dfd-level0.svg](diagrams/dfd-level0.svg),
[diagrams/dfd-level1.svg](diagrams/dfd-level1.svg)

## Cross-cutting concerns

**Concurrency.** Every operation that can change seat usage (RSVP, party change, cancel,
capacity edit, event cancellation, check-in) runs in a transaction that first locks the
event row with `SELECT … FOR UPDATE`. Requests for different events never block each
other. A test fires twelve simultaneous RSVPs at a five-seat event and asserts exactly
five get seats ([ADR 0002](adr/0002-serialize-seat-changes-with-an-event-row-lock.md)).

**Authorization.** Roles are per event: `host` (the creator), `cohost` and `door` (in
`event_staff`). Services call `require_role()` with the roles an action needs. Unlisted
events answer `404`, not `403`, to people who aren't connected to them so their existence
doesn't leak. PATCH authorizes *before* validating input.

| Action | Host | Co-host | Door | Guest |
| --- | :-: | :-: | :-: | :-: |
| See guest list, check in, undo | ✓ | ✓ | ✓ | |
| Edit details and capacity | ✓ | ✓ | | |
| Manage team, cancel event | ✓ | | | |
| RSVP / change / cancel own RSVP | ✓ | ✓ | ✓ | ✓ |

**Validation** happens twice: serializers check shapes and ranges; services/domain check
rules that need context (deadline, plus-one limit, capacity vs seats). PostgreSQL check
constraints are the last line of defence.

**Errors** always use one envelope (`{"error": {"code", "message", ...}}`) with stable codes
listed in [API.md](API.md#errors). The app shows `message` and branches on `code`.

**Auditing.** `rsvp_history` gets a row for every status or party change, including the
actor (`NULL` when the system promoted someone).

**Security.** PBKDF2 password hashing with Django's validators (length, common, numeric,
similarity), JWT access tokens of 30 minutes and rotating 14-day refresh tokens, rate
limiting on auth endpoints (`AUTH_THROTTLE_RATE`), CORS restricted to configured origins,
no secrets in the repo, non-root API container, security headers in production mode.
See [SECURITY.md](../SECURITY.md).

**Observability.** Plain-text logs to stdout (gunicorn access log + Django), `/healthz`
(process up) and `/readyz` (database reachable) for orchestrators.

**API contract.** The OpenAPI document is generated from the views and serializers
(`make openapi`), committed at [openapi.yaml](openapi.yaml), and CI fails if it drifts.

## Deployment

```mermaid
%% Deployment: docker compose on one host (the default); phones talk to the same API.
flowchart LR
    spa["<b>Laptop browser</b><br/>Web build (SPA)"]
    expo["<b>Phone</b><br/>Doorlist app<br/>(Expo Go or store build)"]

    subgraph host["Docker host · docker compose"]
        nginx["<b>web</b> · nginx:1.29-alpine<br/>static Expo export<br/>:80 → host :8080"]
        gunicorn["<b>api</b> · python:3.13-slim<br/>gunicorn config.wsgi (3 workers)<br/>:8000 → host :8000<br/>entrypoint: migrate, seed_demo --if-empty"]
        pg[("<b>db</b> · postgres:16-alpine<br/>:5432, volume doorlist-db")]
    end

    spa -- "GET / (HTML, JS)" --> nginx
    spa -- "HTTPS JSON /api/v1" --> gunicorn
    expo -- "HTTPS JSON /api/v1" --> gunicorn
    gunicorn -- "TCP 5432" --> pg

    classDef box fill:#FFFFFF,stroke:#A83A10,color:#1E1B2E
    classDef client fill:#1E1B2E,stroke:#1E1B2E,color:#FFFFFF
    classDef data fill:#DDF1EA,stroke:#1F6F5C,color:#1E1B2E
    class nginx,gunicorn box
    class spa,expo client
    class pg data
    style host fill:#F6F3EE,stroke:#A83A10,stroke-dasharray: 6 4
```

Rendered: [diagrams/deployment.svg](diagrams/deployment.svg)

For production put a TLS-terminating proxy (Caddy, nginx, a cloud load balancer) in front
of the API, set `DJANGO_SECRET_KEY`, `DJANGO_ALLOWED_HOSTS`, `CORS_ALLOWED_ORIGINS`,
`SECURE_COOKIES=true`, `SECURE_SSL_REDIRECT=true` and `SECURE_HSTS_SECONDS`, and use a
managed PostgreSQL with backups. Native apps are built with EAS (`npx eas-cli build`) with
`EXPO_PUBLIC_API_URL` pointing at the public API.

## Known limitations

- **No push notifications.** A promoted guest finds out next time they open the app.
- **Typed codes, no QR scanning yet.** Codes use an unambiguous 31-character alphabet to
  keep typing quick.
- **Strict FIFO can leave seats empty** when the party at the front is larger than the free
  seats; this is deliberate ([ADR 0003](adr/0003-strict-fifo-waitlist.md)).
- **Single-region, single database.** The row lock serializes seat changes per event, which
  is plenty for community-sized events but would need rethinking for stadium-scale drops.
- **Event times are entered in the device's time zone**, not an arbitrary zone (ADR 0004).
- **Native builds aren't exercised in CI**; the web export runs the same code paths in
  Playwright, and iOS/Android are run manually with Expo Go.
- **Refresh tokens aren't revocable server-side** (no blacklist table); signing out clears
  them on the device and they expire after 14 days.
