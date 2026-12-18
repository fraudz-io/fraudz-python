"""Official Python client for the Fraudz API (https://fraudz.io/docs/).

import fraudz

client = fraudz.Fraudz()                      # reads FRAUDZ_SECRET_KEY
result = client.check_lead(email="jane@acme.com", session_id=sid)
if result.blocked:
    ...
"""

from ._client import AsyncFraudz, Fraudz
from ._errors import (
    APIConnectionError,
    APIError,
    AuthenticationError,
    FraudzError,
    NotFoundError,
    PlanLimitError,
    RateLimitError,
    SignatureVerificationError,
    ValidationError,
)
from ._models import IpCheckResult, IpInfo, LeadResult, Reason, SessionResult, Visitor, VisitorSession
from ._version import __version__
from .webhooks import WebhookEvent, verify_webhook

__all__ = [
    "APIConnectionError",
    "APIError",
    "AsyncFraudz",
    "AuthenticationError",
    "Fraudz",
    "FraudzError",
    "IpCheckResult",
    "IpInfo",
    "LeadResult",
    "NotFoundError",
    "PlanLimitError",
    "RateLimitError",
    "Reason",
    "SessionResult",
    "SignatureVerificationError",
    "ValidationError",
    "Visitor",
    "VisitorSession",
    "WebhookEvent",
    "__version__",
    "verify_webhook",
]
