# Database

PostgreSQL 16, managed through Django migrations. Table names are set explicitly
(`db_table`) so they read well in SQL and in this document.

- [Entity-relationship diagram](#entity-relationship-diagram)
- [Tables](#tables)
- [Constraints that encode business rules](#constraints-that-encode-business-rules)
- [Indexes](#indexes)
- [Migrations](#migrations)
- [Seed data](#seed-data)

## Entity-relationship diagram

```mermaid
erDiagram
    users ||--o{ events : "hosts"
    users ||--o{ event_staff : "helps as"
    events ||--o{ event_staff : "has team"
    events ||--o{ rsvps : "receives"
    users ||--o{ rsvps : "makes"
    rsvps ||--o{ rsvp_history : "audited by"
    users |o--o{ rsvp_history : "acted (null = system)"

    users {
        uuid id PK
        varchar email UK "unique on lower(email)"
        varchar display_name
        varchar password "PBKDF2 hash"
        bool is_active
        bool is_staff "Django admin access"
        timestamptz created_at
    }
    events {
        uuid id PK
        uuid host_id FK
        varchar title
        text description
        varchar venue
        timestamptz starts_at
        timestamptz ends_at "CHECK ends_at > starts_at"
        varchar timezone "IANA name"
        int capacity "1..10000"
        smallint max_plus_ones "0..5"
        timestamptz rsvp_deadline "NULL or <= starts_at"
        varchar visibility "public | unlisted"
        varchar invite_code UK "8 chars"
        varchar status "published | cancelled"
        timestamptz cancelled_at
    }
    event_staff {
        bigint id PK
        uuid event_id FK
        uuid user_id FK
        varchar role "cohost | door"
        timestamptz added_at
    }
    rsvps {
        uuid id PK
        uuid event_id FK
        uuid user_id FK "UNIQUE(event_id, user_id)"
        varchar status "going | waitlisted | cancelled | checked_in"
        smallint plus_ones "0..5"
        varchar ticket_code "UNIQUE(event_id, ticket_code)"
        varchar note
        timestamptz waitlisted_at "set iff waitlisted"
        timestamptz checked_in_at "set iff checked_in"
        uuid checked_in_by FK
    }
    rsvp_history {
        bigint id PK
        uuid rsvp_id FK
        varchar from_status "NULL on creation"
        varchar to_status
        smallint plus_ones
        uuid actor_id FK
        varchar reason
        timestamptz created_at
    }
```

Rendered: [diagrams/erd.svg](diagrams/erd.svg)

Django's own tables (`django_migrations`, `django_session`, `django_admin_log`,
`auth_group`, `auth_permission` and the user ↔ group/permission link tables) also exist;
they are used only by the admin site.

## Tables

### `users`

Custom user model (`accounts.User`); email is the login.

| Column | Type | Notes |
| --- | --- | --- |
| `id` | `uuid` PK | generated in Python (`uuid4`) |
| `email` | `varchar(254)` | stored lower-case; `UNIQUE` plus `users_email_lower_key` on `lower(email)` |
| `display_name` | `varchar(60)` | what hosts and door staff see |
| `password` | `varchar(128)` | Django PBKDF2 hash |
| `last_login` | `timestamptz` NULL | Django field (not updated by JWT sign-in) |
| `is_active`, `is_staff`, `is_superuser` | `boolean` | `is_staff` = may use the Django admin |
| `created_at` | `timestamptz` | |

### `events`

| Column | Type | Notes |
| --- | --- | --- |
| `id` | `uuid` PK | |
| `host_id` | `uuid` FK → `users` | `ON DELETE PROTECT`: a host with events can't be deleted |
| `title` | `varchar(100)` | 3–100 characters (validated in the API) |
| `description` | `text` | up to 2000 characters, may be empty |
| `venue` | `varchar(160)` | |
| `starts_at`, `ends_at` | `timestamptz` | instants in UTC |
| `timezone` | `varchar(64)` | IANA name used for display, e.g. `Asia/Kuala_Lumpur` |
| `capacity` | `integer` | people, plus-ones included |
| `max_plus_ones` | `smallint` | per guest, 0–5 |
| `rsvp_deadline` | `timestamptz` NULL | NULL = RSVPs close at the start |
| `visibility` | `varchar(10)` | `public` (listed in Discover) or `unlisted` (invite code only) |
| `invite_code` | `varchar(8)` UNIQUE | 8 characters from `ABCDEFGHJKMNPQRSTUVWXYZ23456789` |
| `status` | `varchar(10)` | `published` or `cancelled` |
| `cancelled_at` | `timestamptz` NULL | set together with `status = cancelled` |
| `created_at`, `updated_at` | `timestamptz` | |

### `event_staff`

| Column | Type | Notes |
| --- | --- | --- |
| `id` | `bigint` PK | |
| `event_id` | `uuid` FK → `events` | `ON DELETE CASCADE` |
| `user_id` | `uuid` FK → `users` | `ON DELETE CASCADE` |
| `role` | `varchar(10)` | `cohost` (edit + door) or `door` (door only) |
| `added_at` | `timestamptz` | |

The host is **not** stored here; `events.host_id` is the host.

### `rsvps`

One row per (event, guest). Cancelling keeps the row (and its ticket code) so a
re-RSVP reuses it and the history stays attached.

| Column | Type | Notes |
| --- | --- | --- |
| `id` | `uuid` PK | |
| `event_id` | `uuid` FK → `events` | `ON DELETE CASCADE` |
| `user_id` | `uuid` FK → `users` | `ON DELETE CASCADE` |
| `status` | `varchar(12)` | `going`, `waitlisted`, `cancelled`, `checked_in` |
| `plus_ones` | `smallint` | 0–5; party size is `1 + plus_ones` |
| `ticket_code` | `varchar(6)` | unique within the event |
| `note` | `varchar(280)` | note for the host |
| `waitlisted_at` | `timestamptz` NULL | queue position; set only while waitlisted |
| `checked_in_at` | `timestamptz` NULL | set only while checked in |
| `checked_in_by` | `uuid` FK → `users` NULL | `ON DELETE SET NULL` |
| `created_at`, `updated_at` | `timestamptz` | |

### `rsvp_history`

Append-only audit trail; the API never updates or deletes rows.

| Column | Type | Notes |
| --- | --- | --- |
| `id` | `bigint` PK | |
| `rsvp_id` | `uuid` FK → `rsvps` | `ON DELETE CASCADE` |
| `from_status` | `varchar(12)` NULL | NULL when the RSVP was created |
| `to_status` | `varchar(12)` | |
| `plus_ones` | `smallint` | party size after the change |
| `actor_id` | `uuid` FK → `users` NULL | NULL = the system (waitlist promotion) |
| `reason` | `varchar(20)` | `rsvp`, `party_changed`, `cancelled`, `promoted`, `checked_in`, `check_in_undone`, `event_cancelled` |
| `created_at` | `timestamptz` | |

## Constraints that encode business rules

The service layer enforces every rule first; these constraints make sure a bug or a manual
SQL fix can't leave the data in an impossible state.

| Constraint | Table | Rule |
| --- | --- | --- |
| `users_email_lower_key` | users | one account per email, case-insensitively |
| `events_ends_after_start` | events | `ends_at > starts_at` |
| `events_capacity_range` | events | `1 ≤ capacity ≤ 10000` |
| `events_max_plus_ones_range` | events | `max_plus_ones ≤ 5` |
| `events_deadline_before_start` | events | `rsvp_deadline IS NULL OR rsvp_deadline ≤ starts_at` |
| `events_cancelled_at_matches_status` | events | `cancelled_at` is set exactly when `status = 'cancelled'` |
| `event_staff_event_user_key` | event_staff | one role per person per event |
| `rsvps_event_user_key` | rsvps | one RSVP per person per event |
| `rsvps_event_ticket_key` | rsvps | ticket codes are unique within an event |
| `rsvps_plus_ones_range` | rsvps | `plus_ones ≤ 5` |
| `rsvps_waitlisted_at_matches_status` | rsvps | `waitlisted_at` is set exactly when waitlisted |
| `rsvps_checked_in_at_matches_status` | rsvps | `checked_in_at` is set exactly when checked in |

Not expressible as a constraint (enforced in `services.py` under the event row lock):
seats taken (`SUM(1 + plus_ones)` over `going` and `checked_in`) never exceed `capacity`.

## Indexes

| Index | Columns | Why |
| --- | --- | --- |
| `events_upcoming_public_idx` | `events(starts_at)` WHERE `status='published' AND visibility='public'` | Discover list |
| `events_host_idx` | `events(host_id, starts_at)` | Hosting tab |
| `events_invite_code_key` (unique) | `events(invite_code)` | join by code |
| `event_staff_user_idx` | `event_staff(user_id)` | "events I staff" |
| `rsvps_waitlist_queue_idx` | `rsvps(event_id, waitlisted_at)` WHERE `status='waitlisted'` | queue order and position |
| `rsvps_user_status_idx` | `rsvps(user_id, status)` | Tickets tab |
| `rsvp_history_rsvp_idx` | `rsvp_history(rsvp_id, created_at)` | history per RSVP |
| unique constraints above | | lookups by (event, user) and (event, ticket code) |

## Migrations

Migrations live in `api/accounts/migrations/` and `api/events/migrations/`.

```bash
cd api
python manage.py migrate                         # apply
python manage.py makemigrations                  # after changing models.py
python manage.py makemigrations --check --dry-run  # CI: fails if models and migrations drift
python manage.py sqlmigrate events 0001          # see the SQL Django will run
```

| Migration | What it does |
| --- | --- |
| `accounts.0001_initial` | `users` table and the lower-case email constraint |
| `events.0001_initial` | `events`, `event_staff`, `rsvps`, `rsvp_history`, all constraints and indexes |

Guidelines: one migration per logical change, never edit a migration that has shipped,
add columns as nullable or with a default, and backfill in a separate data migration.

## Seed data

`python manage.py seed_demo` creates four demo accounts (password `doorlist-demo`),
thirty neighbours and seven events whose times are relative to "now" in Kuala Lumpur:

| Event | What it demonstrates |
| --- | --- |
| Jalan Mawar Street Party | starts within the hour: check-in open, people already arrived, a waitlist |
| Sunday Park Run & Kopi | full, three parties waiting (Sam is 2nd), RSVP deadline |
| Kids' Coding Club Open Day | another host's event with free seats |
| Residents' Association AGM | unlisted, invite code `DESAAGM7` |
| Board Game Night at The Hive | hosted by the door-staff account |
| Durian Feast | cancelled by its host |
| Year-End Gotong-Royong | in the past, with attendance |

`--reset` wipes events and non-admin users first; `--if-empty` does nothing when any user
exists (used by the Docker entrypoint so restarts never touch real data).
