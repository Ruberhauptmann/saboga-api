# 0010 — Tooling: uv, ruff, ty, pre-commit, scriv changelogs

- **Status:** Accepted
- **Date:** 2026-12-14

## Context

A single-person project needs fast, low-friction QA gates that CI can mirror.

## Decision

- **uv** is the only package manager (Python `>=3.13,<3.14`, locked in
  `uv.lock`; dev setup via `just environment`).
- **just** is the task runner (`justfile`): `just qa` = lint + type + test,
  `just lint`, `just format`, `just type`, `just test`, and
  `just django-makemigrations` (runs `makemigrations` in a throwaway Docker
  container and copies migrations out — the host may not have a database).
- **ruff** (`ruff.toml`) with an extended rule set: no `print`/`breakpoint`
  (`T20`), flake8-django (`DJ`), type-checking imports (`TC`), naming (`N`),
  private-access (`SLF`), returns (`RET`), and more. Migrations are ignored.
- **ty** for type checking (`just type`).
- **pre-commit** (`.pre-commit-config.yaml`): hygiene hooks plus
  `no-commit-to-branch` blocking direct commits to `main`.
- **scriv** changelog fragments live in `changelog.d/` and are compiled into
  `CHANGELOG.rst` per release.

## Consequences

- All commands assume `uv run`; do not pip-install.
- Because commits to `main` are blocked, work happens on feature branches.
- `ruff check --fix` may reformat; run `just lint` and `just format` before
  pushing.
