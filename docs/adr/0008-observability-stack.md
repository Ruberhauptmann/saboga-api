# 0008 — Prometheus, Grafana, Loki via django-prometheus

- **Status:** Accepted
- **Date:** 2026-12-14

## Context

Sync jobs and API usage should be observable without adding an APM vendor.

## Decision

- `django-prometheus` is wired as first/last middleware and serves `/metrics`
  (included from `django_prometheus.urls`).
- The optional monitoring overlay (`api-testing/docker-compose.monitoring.yml`)
  adds Prometheus, Grafana (with dashboard files in `api-testing/grafana-dashboard`),
  Loki, and Promtail, all behind the same Traefik hostnames
  (`prometheus.localhost`, `grafana.localhost`).
- Application logs ship to Loki through `api/logger.py`
  (`LokiLoggerHandler`, label `application=Saboga`); management commands use
  this logger instead of printing.

## Consequences

- Logging is push-to-Loki only; there is no local console output from
  `configure_logger()` — when debugging commands, expect logs in Grafana.
- Monitoring is opt-in locally and internal-network only (no published ports
  except through Traefik with TLS).
