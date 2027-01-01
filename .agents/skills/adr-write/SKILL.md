---
name: adr-write
description: Capture an architecture or design decision as a lightweight ADR in docs/adr/ using ordnung's ADR template. Only for decisions a competent newcomer would not re-derive.
user-invocable: true
allowed-tools:
  - read_file
  - write_file
  - edit
  - glob
  - bash
---

# ADR write

Record a decision while its context is fresh.

## When to write an ADR

Write one when the decision has a rejected alternative worth naming: library
or tool choices, data models, schema and public API surface, anything that
would surprise a competent newcomer. Do not write one for obvious defaults
("we use pytest") or anything the README already makes plain.

## Procedure

1. Read existing ADRs (`docs/adr/`). If this decision supersedes or
   contradicts one, mark that one "superseded by ADR NNNN" instead of
   leaving the contradiction silent.
2. Find the next free number (NNNN, sequential from 0001).
3. Create `docs/adr/NNNN-short-title.md` from the template in ordnung's
   `templates/adr.md`: Status, Context (the forces at play, 3-5 lines),
   Decision (imperative voice, why the alternatives lost, 1-3 lines),
   Consequences (costs, what it forbids, 1-3 lines).
4. Keep it under ~30 lines. If it needs more, it is probably two decisions.
5. Reference it from code ("ADR NNNN") only where a reader of that code would
   otherwise act against the decision.
