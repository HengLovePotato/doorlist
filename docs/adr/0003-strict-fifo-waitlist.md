---
status: accepted
date: 2026-12-07
---

# Strict first-in, first-out waitlist

## Context and problem statement

When a seat frees up, who gets it? Parties have different sizes (a guest plus up to five
plus-ones). If two seats free up and the party at the front of the queue needs three, we can
either wait or let a smaller party behind them in.

## Decision drivers

- Guests should be able to trust their place in line ("you're 2nd").
- Behaviour must be easy to explain on one line in the app.
- Hosts want full rooms.

## Considered options

1. **Strict FIFO**: walk the queue from the front, promote while the next whole party fits,
   stop at the first one that doesn't
2. **First fit**: promote any party that fits, in queue order, skipping big ones
3. **Split parties**: seat part of a party and keep the rest waiting

## Decision outcome

Chosen option: **strict FIFO**, ordered by `waitlisted_at` then `id`
(`domain.plan_promotions`).

### Consequences

- Good: your position only ever moves forward; nobody who joined later gets in before you.
- Good: simple to explain ("first come, first served") and to test.
- Bad: seats can stay empty while a large party waits at the front. Guests can shrink
  their party (allowed at any time) to fit, and hosts can raise capacity.
- Neutral: re-RSVPing after cancelling puts you at the back of the queue with a new
  `waitlisted_at`, while keeping your ticket code.

First fit (option 2) fills rooms better but can starve large parties indefinitely, and the
app could no longer promise a position. Splitting parties (option 3) breaks the idea that a
ticket admits your whole group.
