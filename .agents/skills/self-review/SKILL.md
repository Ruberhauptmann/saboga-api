---
name: self-review
description: Re-read your own diff hunk by hunk against the slop rules before reporting done, fix what fails, and write the handover summary (what changed, why, how tested).
user-invocable: true
allowed-tools:
  - bash
  - read_file
  - write_file
  - edit
  - glob
  - grep
---

# Self-review

Before reporting a task done, review your own work as a hostile reviewer would.

## Procedure

1. Get the full diff of your changes (`git diff` for the working tree, or
   against the task's base branch). Read it hunk by hunk. For each hunk ask:
   - Which task requirement does this serve? If none, it is diff noise: revert it.
   - Does it follow the existing style of the file, or introduce mixing?
   - Is it dead on arrival: unused symbols, commented-out code, "for later" stubs?
2. Run the project's checks (format, lint, types, tests). All green, or not done.
3. Re-read the touched files top to bottom: do budgets still hold, or did the
   change balloon a file that was already large?
4. Check documentation truth: commands in AGENTS.md and README still run, and
   no accepted ADR is contradicted. If a change invalidates an ADR, propose
   superseding it; do not code around it.
5. Fix everything you found, then repeat from step 1 until a clean pass.
6. Write the handover, in this order:
   - **What changed**: files grouped logically, one line each.
   - **Why**: the requirement or decision each group serves; write an ADR if a
     decision emerged (use the adr-write skill).
   - **How tested**: which checks ran, what they cover, and what they do not.
   - **Leftovers**: anything intentionally not done, with the reason.
