---
name: slop-audit
description: Audit a repository, branch, or diff for quality drift (slop): ballooning files, dead code, style inconsistency, diff noise, stale docs. Produces a prioritized report with concrete fixes. Never auto-fixes.
user-invocable: true
allowed-tools:
  - read_file
  - glob
  - grep
  - bash
---

# Slop audit

Produce a slop report for the requested scope, applying the budgets and red
flags from ordnung's slop rules (file <= 400 lines, function <= 60 lines,
<= 4 parameters, nesting <= 4; style mixing, dead code, ballooning files,
diff noise, ghost docs).

## Procedure

1. Establish the scope: a diff (default: against the merge base of the default
   branch), a directory, or the whole repository.
2. Collect signals, preferring fast shell commands over reading everything:
   - Size: the largest source files; flag every one over its budget.
   - Ballooning: files that are both large and high-churn (git log for
     recent history) are absorbing features; name them.
   - Dead code: exported symbols with no references, commented-out blocks,
     unreferenced modules.
   - Style mixing: sampled inconsistencies inside single files or modules:
     quotes, naming, formatting drift.
   - Diff discipline (when scoped to a diff): hunks unrelated to the stated
     goal of the change.
   - Doc truth: do the commands in AGENTS.md and README actually run?
3. Write a prioritized report:
   - **Critical**: active rot, e.g. recently introduced dead code, documented
     commands that fail, hot files still ballooning.
   - **Warning**: budget breaches, style mixing.
   - **Note**: structural trends worth watching.
   For each finding give: location, which rule it violates and why, and the
   minimal fix.
4. Stop. Present the report. Do not change any files unless explicitly asked
   to fix specific findings.
