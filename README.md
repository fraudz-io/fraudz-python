# fraudz-python

[![PyPI](https://img.shields.io/pypi/v/fraudz)](https://pypi.org/project/fraudz/)
[![Python versions](https://img.shields.io/pypi/pyversions/fraudz)](https://pypi.org/project/fraudz/)
[![CI](https://github.com/fraudz-io/fraudz-python/actions/workflows/ci.yml/badge.svg)](https://github.com/fraudz-io/fraudz-python/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue)](https://github.com/fraudz-io/fraudz-python/blob/main/LICENSE)

The official Python client for [Fraudz](https://fraudz.io), which detects **AI bots, fake leads and click fraud**.
Score leads, IPs and visits from your server from 0 to 100 with a reason for every point, report which leads
were real, and verify Fraudz webhooks.

Typical uses: screening sign-up and contact forms, keeping fake leads out of your CRM, sending only real leads
to Google, Microsoft and Meta Ads, and spotting bot and AI-agent traffic.

```bash
pip install fraudz
```

Python 3.9+. One dependency ([httpx](https://www.python-httpx.org/)). Sync and async clients, fully typed.

## Quick start

Find your site's **secret API key** (`fz_sk_...`) under **Settings** in the [Fraudz dashboard](https://fraudz.io/app/),
and keep it on your server only.

```python
import fraudz

client = fraudz.Fraudz()            # reads FRAUDZ_SECRET_KEY from the environment

result = client.check_lead(
    email=form["email"],
    phone=form.get("phone"),
    session_id=form.get("fraudz_session"),   # from Fraudz.sessionId() in the browser, if you use the tag
    ip=request_ip,                            # without a session, pass the visitor's IP and user agent
    user_agent=request_user_agent,
    external_id=f"signup-{form_id}",          # makes the call safe to repeat
)

print(result.score, result.decision)       # 0-100, allow | monitor | review | block
for reason in result.reasons:
    print(f"+{reason.points} {reason.label}")

if result.blocked:
    reject()
elif result.needs_review:
    hold_for_review(result.lead_id)
else:
    accept()
```

### `decision` and `action`

- **`decision`** is Fraudz's verdict from the score and your thresholds: `allow`, `monitor`, `review` or `block`.
- **`action`** is what your code should do, and depends on the site's mode. In **Monitor** mode (the default for
  new sites) it is always `allow`, so nothing is blocked while you check the results. In **Enforce** mode
  (plans from 100K visits) it follows the decision.

`result.blocked`, `result.needs_review` and `result.allowed` read `action`, so switching a site to Enforce in the
dashboard starts blocking without a code change.

## All methods

| Method | What it does |
|---|---|
| `check_lead(email=, phone=, session_id=, ip=, user_agent=, external_id=, value=)` | Score a lead (form submission). Needs `email` or `phone`. |
| `check_ip(ip)` | Score an IP: hosting, Tor, VPN, country, network and your rules. `result.ip` has the details. |
| `check_session(session_id)` | The score of a visit recorded by the browser tag. |
| `track_event(type, session_id=, properties=)` | Record a custom event such as `"signup"` or `"purchase"`. |
| `report_outcome(lead_id, "genuine" \| "fraud")` | Tell Fraudz how a lead turned out. Genuine leads feed Google, Microsoft and Meta Ads conversions. |
| `get_visitor(visitor_id)` | A browser's sessions, IPs, devices and recent scores on your site. |

Every result keeps the full JSON response in `.raw`.

## Async

```python
async with fraudz.AsyncFraudz() as client:
    result = await client.check_lead(email="jane@acme.com", ip="81.2.69.160")
```

## Errors

All errors inherit from `fraudz.FraudzError`.

| Exception | When |
|---|---|
| `AuthenticationError` | 401: missing or wrong secret key |
| `PlanLimitError` | 402: the plan's monthly visits are used up |
| `NotFoundError` | 404: unknown lead, session or visitor |
| `ValidationError` | 422: invalid input, e.g. no email or phone |
| `RateLimitError` | 429: too many requests |
| `APIError` | any other error status (`.status_code`, `.message`, `.body`) |
| `APIConnectionError` | Fraudz couldn't be reached (network error or timeout) |

Network errors and 502/503/504 responses are retried (2 retries by default, `max_retries=`). Errors returned by
the API itself are never retried, so a lead is never scored twice by accident.

**Fail open on your sign-up form.** A fraud check shouldn't stop real customers if the network has a problem:

```python
try:
    result = client.check_lead(email=email, ip=ip)
except fraudz.APIConnectionError:
    result = None   # accept the lead, and check it later
```

## Webhooks

Fraudz sends `lead.scored` and `session.high_risk` events, signed with your site's webhook secret (`whsec_...`).
Verify them against the **raw** request body:

```python
from fraudz import verify_webhook, SignatureVerificationError

# Flask
@app.post("/webhooks/fraudz")
def fraudz_webhook():
    try:
        event = verify_webhook(request.get_data(), request.headers.get("Fraudz-Signature"), WEBHOOK_SECRET)
    except SignatureVerificationError:
        return "", 400
    if event.type == "lead.scored" and event.data["score"] >= 80:
        flag_lead(event.data["lead_id"])
    return "", 200
```

Events older than 5 minutes are rejected (`tolerance=` to change), which stops replayed requests.

## Configuration

| Option | Default |
|---|---|
| `secret_key` | `FRAUDZ_SECRET_KEY` environment variable |
| `base_url` | `https://fraudz.io` (or `FRAUDZ_BASE_URL`) |
| `timeout` | 5 seconds |
| `max_retries` | 2 |
| `http_client` | your own `httpx.Client` / `httpx.AsyncClient` (proxies, custom transports) |

Reuse one client for the life of your app: it keeps connections open.

## Links

- API reference: https://fraudz.io/docs/#server-api
- OpenAPI description: https://fraudz.io/openapi.json
- Support: hello@fraudz.io · Security reports: security@fraudz.io

## Development

```bash
uv sync
uv run pytest
uv run ruff check src tests && uv run mypy
```

## Releasing

1. Update `src/fraudz/_version.py`, `pyproject.toml` and `CHANGELOG.md`.
2. Commit, then tag and push: `git tag v0.1.1 && git push origin v0.1.1`.
3. The Release workflow tests, builds and publishes to PyPI (trusted publishing, environment `pypi`).

MIT licensed. Made by [Fraudz](https://fraudz.io) · hello@fraudz.io
