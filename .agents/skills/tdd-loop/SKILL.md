---
name: tdd-loop
description: Red-green-refactor for behavior changes. Write the failing test, verify it fails for the expected reason, implement minimally, refactor with the suite green. Scoped guidance for bug fixes, refactors, and spikes.
user-invocable: true
allowed-tools:
  - bash
  - read_file
  - write_file
  - edit
  - glob
  - grep
---

# TDD loop

Red-green-refactor, for changes that add or fix behavior. Not for refactors
(a green suite stays green), docs, or spikes.

## Procedure

1. **Red.** Write the smallest test that encodes the missing behavior. Run it.
   It must fail, and for the expected reason: the assertion you wrote, not an
   import error, a fixture problem, or a typo. A test that has never failed
   proves nothing.
2. **Green.** Write the minimal implementation that makes it pass. Add
   nothing the test does not demand.
3. **Verify green for the right reason.** Run the full suite, not just the new
   test. If unrelated tests broke, you changed more than you knew: fix or
   revert before continuing.
4. **Refactor.** Improve names and structure with the suite green. No new
   behavior in this step.
5. Repeat for the next slice of behavior. Self-review the diff when done.

## Scope

- **Bug fixes**: loop from step 1; the regression test is the red. Never fix a
  bug without one.
- **New behavior, pure logic, parsers, protocols, public API**: loop by slice,
  one test at a time.
- **Refactors**: no new red. The existing suite is the safety net; keep it
  green.
- **Spikes**: no tests while the approach is unsettled. Then either commit to
  it and loop, or delete the spike entirely.
- **DB-backed endpoints**: the suite has a database (SQLite by default, docker
  Postgres via `SABOGA_TEST_DB`) — see [db-tests.md](db-tests.md) before writing
  fixtures.
