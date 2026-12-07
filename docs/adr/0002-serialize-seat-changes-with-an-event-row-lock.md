---
status: accepted
date: 2026-12-07
---

# Serialize seat changes with an event row lock

## Context and problem statement

Seats taken is `SUM(1 + plus_ones)` over RSVPs that are `going` or `checked_in`. Two
guests RSVPing for the last seat at the same moment would both read "1 free" and both be
seated. Waitlist promotions have the same race: two cancellations could promote the same
person twice, or skip someone. How do we keep seat accounting correct?

## Decision drivers

- Never seat more people than `capacity`.
- Promotions happen exactly once and in order.
- Simple enough to reason about and test.

## Considered options

1. `SELECT … FOR UPDATE` on the event row at the start of every seat-changing transaction
2. A denormalised `seats_taken` counter with a `CHECK (seats_taken <= capacity)` constraint
3. `SERIALIZABLE` isolation with retry on serialization failure
4. An advisory lock keyed on the event id

## Decision outcome

Chosen option: **lock the event row with `SELECT … FOR UPDATE`** (`_lock_event()` in
`services.py`) in every operation that can change seat usage: RSVP, party change, cancel,
capacity edit, event cancellation and check-in.

The event row is a natural mutex: requests for the same event queue behind each other
while requests for different events run in parallel. Inside the lock we can read seat usage
and the waitlist with plain queries and apply `domain.plan_promotions()`.

### Consequences

- Good: correctness doesn't depend on getting every counter update right.
- Good: easy to test; `test_parallel_rsvps_never_oversell` fires twelve concurrent RSVPs at a
  five-seat event and expects exactly five seats taken.
- Bad: all seat changes for one event are serialized. Each transaction is a handful of
  indexed queries, so this is far below the rate any community event sees, but a
  ticket drop for tens of thousands of people would need a different design.
- Bad: every new seat-changing operation must remember to take the lock. Code review and the
  service-layer convention (`_lock_event` first) cover this.

Option 2 would make the constraint enforce capacity in the database but needs every path to
update the counter, including promotions. Option 3 moves complexity into retry loops on
every endpoint. Option 4 works but is invisible in the schema and easy to forget.
