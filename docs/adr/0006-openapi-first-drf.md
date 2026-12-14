# 0006 — OpenAPI schema with drf-spectacular, Link-header pagination

- **Status:** Accepted
- **Date:** 2026-12-14

## Context

The API is meant to be consumed without reading Django source, and several
endpoints are plain `APIView`s whose shape would otherwise be undocumented.

## Decision

Document every endpoint with `drf-spectacular` (`@extend_schema` on all
APIView methods and actions); the schema is served at `/api/schema/`.
Pagination uses `drf-link-header-pagination` (`LinkHeaderPagination`,
page size 10) project-wide. The DRF router is customised
(`SabogaRouter`/`SabogaAPIRootView` in `api/urls.py`) so the API root also
links endpoints living outside the router (search, stats, graphs, import).

## Consequences

- New endpoints must carry `@extend_schema` annotations, including plain
  APIViews, or the schema understates the API.
- Pagination is uniform (RFC 5988 `Link` headers), not page-number bodies.
- The root endpoint is the discovery surface; register non-router endpoints
  in `SabogaAPIRootView.extra_links`.
