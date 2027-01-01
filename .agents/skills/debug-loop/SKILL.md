---
name: debug-loop
description: Structured debugging. Reproduce, isolate, fix the cause, add a regression test, clean up debug leftovers. Prevents band-aid fixes.
user-invocable: true
allowed-tools:
  - bash
  - read_file
  - write_file
  - edit
  - grep
  - glob
---

# Debug loop

Fix causes, not symptoms. Never end a debugging session with a patch that
merely makes the failing case pass.

## Procedure

1. **Reproduce.** Build a minimal, mechanical reproducer: a command, a failing
   test, or a script. If you cannot reproduce it, say so; do not fix what you
   cannot see.
2. **Isolate.** Narrow to the smallest unit that still fails. Read the code
   around the failure and find the actual cause, not the nearest place a patch
   would silence the symptom.
3. **Hypothesize.** State the cause in one sentence. If you cannot, you are
   still at step 2.
4. **Fix the cause** with the smallest change that removes it.
5. **Regression test.** Add a test that fails before the fix and passes after.
   Without it, the bug will return unnoticed.
6. **Clean up.** Remove every debug leftover: prints, temporary scripts,
   commented experiments. A reproducer worth keeping becomes a named test;
   everything else goes.
7. Run the project's checks, then self-review the diff.
