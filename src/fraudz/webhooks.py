"""Verify Fraudz webhooks.

Fraudz signs every webhook with your site's webhook secret (whsec_..., under Settings → Webhook):

    Fraudz-Signature: t=<unix time>,v1=<hex HMAC-SHA256 of "<t>.<raw body>">

Always verify against the raw request body (bytes), before parsing it.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import time
from dataclasses import dataclass, field
from typing import Any

from ._errors import SignatureVerificationError

DEFAULT_TOLERANCE = 300  # seconds


@dataclass(frozen=True)
class WebhookEvent:
    """A verified webhook: `type` is "lead.scored" or "session.high_risk"; `data` is the lead or session."""

    id: str
    type: str
    created: int
    data: dict[str, Any]
    raw: dict[str, Any] = field(repr=False, compare=False, default_factory=dict)


def verify_webhook(
    payload: bytes | str,
    signature_header: str | None,
    secret: str,
    *,
    tolerance: int = DEFAULT_TOLERANCE,
    now: float | None = None,
) -> WebhookEvent:
    """Check a webhook's signature and age, and return the parsed event.

    Raises SignatureVerificationError if the header is missing or malformed, the signature doesn't match,
    or the timestamp is more than `tolerance` seconds from now (replay protection).
    """
    if not secret:
        raise SignatureVerificationError("No webhook secret given")
    if not signature_header:
        raise SignatureVerificationError("Missing Fraudz-Signature header")
    body = payload.encode() if isinstance(payload, str) else payload
    parts: dict[str, list[str]] = {}
    for item in signature_header.split(","):
        key, _, value = item.strip().partition("=")
        if key and value:
            parts.setdefault(key, []).append(value)
    try:
        ts = int(parts["t"][0])
    except (KeyError, ValueError):
        raise SignatureVerificationError("Malformed Fraudz-Signature header") from None
    signatures = parts.get("v1") or []
    if not signatures:
        raise SignatureVerificationError("No v1 signature in Fraudz-Signature header")
    if abs((now if now is not None else time.time()) - ts) > tolerance:
        raise SignatureVerificationError("Webhook timestamp is outside the allowed tolerance")
    expected = hmac.new(secret.encode(), f"{ts}.".encode() + body, hashlib.sha256).hexdigest()
    if not any(hmac.compare_digest(expected, sig) for sig in signatures):
        raise SignatureVerificationError("Webhook signature doesn't match")
    try:
        event = json.loads(body)
    except ValueError:
        raise SignatureVerificationError("Webhook body isn't valid JSON") from None
    return WebhookEvent(
        id=str(event.get("id", "")),
        type=str(event.get("type", "")),
        created=int(event.get("created", 0)),
        data=event.get("data") or {},
        raw=event,
    )
