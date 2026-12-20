# JOURNAL-003 — Building a Small Shield Against IDOR

Date: 2026-12-20
Focus: a known flaw, rebuilt locally with the defense in place

## What I built

I have seen IDOR before. Someone logged in changes an ID in the
URL — `/orders/7` becomes `/orders/8` — and the app hands over
another person's order. The server knew who was asking. It just
never asked whether the order was theirs.

What I wanted this time was not to rediscover the flaw. I wanted
to build the version where I do not have to remember it. Memory
fails. Structure fails less often, and when it does, it fails in
one place you can test.

So I made a small lab in Python, standard library only. Two
fictional users, alice and bob. One order each. Three versions of
the same route, side by side.

The first is the vulnerable one: alice asks for order 8 and gets
bob's headphones. The second checks ownership after fetching and
answers 403. It works, but it confirms the order exists, and every
new route has to remember the same check.

The third is the one I would keep. It only ever looks among
the owner's orders. So bob's order and a made-up order look
exactly the same to alice: 404, nothing more.

That sameness has a cost. A real user who mistypes an ID gets
the same answer as an attacker, which makes support harder.
And the 404 itself is just the surface. The real control is
where the lookup happens: inside the owner's scope, not after
fetching someone else's record.

Denied attempts are written down, per user, instead of
disappearing. It is a simple in-memory log, last 1000 entries
per user, no timestamp. It says who asked and for which ID. It
does not say whether that ID belonged to someone else or never
existed.

Eighteen tests watch over all of this. Half of them go through
HTTP, the way a real request would: bad IDs, duplicated
identity headers, extra path segments, wrong methods, and the
three routes answering the same request in three different
ways.

The first version of this shield had holes. A hostile review
found them: authentication running after parsing, extra path
segments still resolving to orders, unauthenticated noise able
to push real denials out of the log. I fixed each one and kept
a test for it. Then another reviewer pointed the shielded
route at the vulnerable function, and every test still passed.
The wiring itself was untested. Now it is. If someone breaks
that wiring, or leaks a stranger's order, the tests complain
before a user does.

Code and tests are in `scripts/idor_lab.py` and
`scripts/test_idor_lab.py`.

## Errors and gaps

- Login is simulated with a header. No real session, password or
  database. The ownership check is real logic; identity, storage
  and transport around it are props, so what carries over is the
  shape of the lookup, not this code. In a real system the
  control is the WHERE clause, and that is what regresses.
- IDs are sequential. Opaque IDs would be a separate layer.
- The audit log is a bounded in-memory buffer per user. Entries
  carry no timestamp or source, and it is lossy under load.
- Read-only, one kind of object. Writing, deleting and sharing
  would each need the same care.

## What comes next

Next, I want to look at this same lab the way an auditor would:
a small check that flags routes reading objects by ID without a
scoped lookup or an ownership test.
