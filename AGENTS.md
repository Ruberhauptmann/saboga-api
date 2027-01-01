# AGENTS.md: saboga-api

> Composed by `ordnung compose` from the ordnung sources. Do not hand-edit; change core, templates, or the project delta instead.

## How you work

- Read before you write. Inspect the files you will touch, and their neighbors,
  before changing anything.
- The task is the contract. Every hunk in your diff must serve it. No drive-by
  refactors, no "while I'm here" fixes; if you notice something unrelated, note
  it in your final message and move on.
- Existing style wins. The conventions of the file you are editing beat your
  personal preferences, every time.
- Small steps. Land one working increment, run the checks, then continue.
- Behavior changes get their failing test first when feasible: write the test,
  watch it fail for the expected reason, then implement (see the tdd-loop
  skill). A test that has never failed proves nothing.
- When you break a rule, say so and why, in one sentence.
- Decisions with a rejected alternative worth naming get an ADR in `docs/adr/`
  (see the adr-write skill). If your change contradicts an accepted ADR, stop
  and propose superseding it; never quietly code around it.

## Code quality, non-negotiable

- No dead code: no commented-out blocks, no unused imports, exports, or
  parameters, nothing "kept for later".
- No speculative generality: no parameters, flags, abstractions, or
  configuration that nothing uses yet.
- Files stay focused. If a file exceeds its budget (see the slop rules), propose
  a split; do not keep appending.
- Delete rather than disable. Remove a feature together with its tests, docs,
  and references.
- Green before done: format, lint, type checks, and tests all pass before you
  report completion. Never mark a test skipped to get there.

## Definition of done

A change is done when:

1. All checks pass.
2. The diff is minimal, and each hunk is explainable in one line.
3. Nothing is half-finished: no TODOs without a stated follow-up, no stubs
   without a note.
4. Documentation the change touches is still true, including every command
   referenced in `AGENTS.md`.

If any of these fail, you are not done. Say what is missing instead of claiming
completion.

## Banned

- Expanding scope beyond the task.
- Rewriting working code for taste.
- Adding a dependency without saying what it replaces.
- Empty changes: renames, reformat-only or "modernization" hunks.
- Weakening a test to make it pass.

Slop is quality drift: code that keeps working while quietly getting worse.
These budgets make drift visible and reviewable. Numbers are defaults; a project
may override them in its own section, with a reason.

## Budgets

| Thing | Default budget | Over budget |
|---|---|---|
| Source file length | <= 400 lines | Split by responsibility; never keep appending |
| Function length | <= 60 lines | Extract until it reads top to bottom |
| Parameters per function | <= 4 | Introduce one options object |
| Nesting depth | <= 4 | Guards and early returns |
| Behavior change without test change | never | A change that alters behavior must touch its tests |

## Red flags

- **Style mixing**: two quote styles, two naming schemes, or drift from the
  project's conventions inside one file or module.
- **Dead code**: functions, exports, or parameters nothing calls; commented-out
  blocks; feature flags permanently false.
- **Ballooning files**: one module absorbing every new feature because it is
  easiest to append to.
- **Diff noise**: unrelated renames, reformatting, or import reordering mixed
  into a functional change.
- **Ghost docs**: README or AGENTS.md commands that no longer exist.
- **Test theater**: tests that restate the implementation, assert nothing, or
  were never seen failing.

## Reviewing for slop

When reviewing a diff: check every hunk serves the task, budgets hold, no style
mixing, no dead code introduced, and docs still truthful. For whole repositories
or branches, use the `slop-audit` skill.

## Language: Python

Overridden from the python template: commands run through `just` and
type-checking uses `ty` (not mypy).

Commands:

- QA gate: `just qa` (lint + format + type + test); tests alone: `just test`
- Migrations: `just django-makemigrations`
- Local stack: `make dev` (docker compose: Traefik + Postgres + API)

- Python 3.13 via uv. No print/breakpoint (ruff T20): use the Loki logger
  from `api/logger.py`; typing imports under `if TYPE_CHECKING:`.

## This project

Saboga: a Django + DRF API over BoardGameGeek data — historical rank/rating
data for ranked games plus co-occurrence graphs. ADRs live in `docs/adr/`.

### Repository map

- `api/` — the single Django app: `models.py`, `serializers.py`, `views/` (one
  file per resource), `urls.py` router, `uploads/` (BGG ingestion), `graphs/`
  (networkx), `management/commands/` (sync_bgg, build_graphs)
- `saboga_project/` — Django project (settings, root urls)
- `api-testing/` — docker-compose stacks, Traefik/Prometheus/Grafana config;
  `Makefile` is legacy (conda/MongoDB) — prefer the `justfile`
- `docs/adr/` — architecture decisions; `changelog.d/` — scriv fragments

### Invariants

- One app (`api`). New resources: model → serializer → view in `api/views/` →
  route in `api/urls.py`; non-router endpoints in `SabogaAPIRootView.extra_links`.
- Every endpoint carries `@extend_schema` (drf-spectacular); pagination is
  Link-header based project-wide.
- URLs carry an `/api` prefix (`FORCE_SCRIPT_NAME`); Traefik strips it. Config via env vars (POSTGRES_PASSWORD, BGG_*), set in `api-testing/.env`.
- `DEBUG = True` and a hardcoded `SECRET_KEY` sit in `settings.py`: do not
  rely on env-based settings (known debt).

### Testing philosophy

- Django's own test framework: `just test` runs `manage.py test tests` with
  `saboga_project/settings_test.py` (coverage over `api/`).
- Test DB: in-memory SQLite by default; `SABOGA_TEST_DB=<name>` (e.g. from the
  `saboga-manage` container) targets the dockerized Postgres — the test runner
  creates/drops `test_<name>` (never the seeded `saboga` dev DB; ADR 0011).
- TDD scope: every new endpoint and every bug fix starts with a failing test; `sync_bgg` changes always get one.

### Git conventions

- Commits to `main` are blocked by pre-commit: work on feature branches.
- User-visible changes get a changelog fragment in `changelog.d/`.
- Releases: bump `pyproject.toml` on `release/*`; the GitHub release triggers the GHCR image build.

### Escalation list

Ask before: new dependencies, Django model or migration changes, touching the
release flow or the Traefik/docker stack, changing documented API output.
