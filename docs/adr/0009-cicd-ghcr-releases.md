# 0009 — CI/CD: lint + type checks, GHCR image on GitHub releases

- **Status:** Accepted
- **Date:** 2026-12-14

## Context

The API is published as a Docker image to GHCR
(`ghcr.io/ruberhauptmann/saboga-api`) and consumed by external frontends.

## Decision

GitHub Actions in `.github/workflows/`:

- **lint.yml** — `just lint` (ruff) on PRs and pushes to `main`.
- **typechecking.yml** — `just type` (ty) on PRs.
- **check_version.yml** — on PRs from `release/*` branches, runs
  `check_version.sh`, which fails unless `pyproject.toml`'s version differs
  from the published image's OCI version label.
- **build.yml** — on a published GitHub release, builds and pushes the Docker
  image to GHCR with metadata-action tags/labels.

## Consequences

- Releases are version-driven: bump the version in `pyproject.toml` on a
  `release/*` branch, publish a GitHub release, and the image goes out.
- There is no test job (no tests exist yet, see `docs/adr/README.md`).
- The published image is built from the root `Dockerfile`; the dev image from
  `api-testing/Dockerfile` is separate.
