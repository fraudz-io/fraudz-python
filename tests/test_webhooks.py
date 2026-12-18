import hashlib
import hmac
import json

import pytest

from fraudz import SignatureVerificationError, verify_webhook

SECRET = "whsec_test"
BODY = json.dumps(
    {"id": "evt_1", "type": "lead.scored", "created": 1000, "data": {"lead_id": "ld_1", "score": 90}},
    separators=(",", ":"),
).encode()


def header(ts: int, body: bytes = BODY, secret: str = SECRET) -> str:
    mac = hmac.new(secret.encode(), f"{ts}.".encode() + body, hashlib.sha256).hexdigest()
    return f"t={ts},v1={mac}"


def test_valid_webhook():
    e = verify_webhook(BODY, header(1000), SECRET, now=1010)
    assert e.type == "lead.scored" and e.data["score"] == 90 and e.id == "evt_1"
    assert verify_webhook(BODY.decode(), header(1000), SECRET, now=1010).id == "evt_1"  # str body works too


@pytest.mark.parametrize(
    "sig,now,secret,body",
    [
        (None, 1010, SECRET, BODY),  # missing header
        ("garbage", 1010, SECRET, BODY),  # malformed
        ("t=1000", 1010, SECRET, BODY),  # no signature
        ("HEADER", 2000, SECRET, BODY),  # too old (replay)
        ("HEADER", 1010, "whsec_other", BODY),  # wrong secret
        ("HEADER", 1010, SECRET, BODY + b" "),  # body changed
    ],
)
def test_invalid_webhooks(sig, now, secret, body):
    if sig == "HEADER":
        sig = header(1000)
    with pytest.raises(SignatureVerificationError):
        verify_webhook(body, sig, secret, now=now)


def test_matches_the_server_signing_code():
    """The same signing as backend/app/services/webhooks.py: HMAC-SHA256 of "<t>.<raw body>"."""
    ts = 1_700_000_000
    mac = hmac.new(SECRET.encode(), f"{ts}.".encode() + BODY, hashlib.sha256).hexdigest()
    assert verify_webhook(BODY, f"t={ts},v1={mac}", SECRET, now=ts).type == "lead.scored"
