# Changelog

## 0.1.1 (2026-12-19)

- Package details only: a clearer summary, keywords, classifiers (supported Python versions, asyncio, typed),
  and links to the docs, API reference, issues, changelog and pricing. README badges. No code changes.

## 0.1.0 (2026-12-18)

First release.

- `Fraudz` and `AsyncFraudz` clients for the server API: `check_lead`, `check_ip`, `check_session`,
  `track_event`, `report_outcome`, `get_visitor`.
- Typed results with `blocked`, `needs_review` and `allowed` helpers; full JSON in `.raw`.
- Exceptions per status (401, 402, 404, 422, 429), connection errors, safe retries (network errors and
  502/503/504 only).
- `verify_webhook` for `Fraudz-Signature` headers, with replay protection.
