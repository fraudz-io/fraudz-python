import json

import httpx
import pytest

import fraudz
from fraudz import AsyncFraudz, Fraudz

KEY = "fz_sk_test_1234567890"
LEAD = {
    "lead_id": "ld_1",
    "external_id": "order-7",
    "session_id": "s_1",
    "email": "x@mailinator.com",
    "phone": None,
    "score": 85,
    "decision": "block",
    "action": "block",
    "mode": "enforce",
    "reasons": [
        {"code": "disposable_email", "points": 45, "label": "Disposable email"},
        {"code": "fast_submit", "points": 30, "label": "Form filled too fast"},
    ],
    "ip": "3.5.140.50",
    "country": "US",
    "gclid": None,
    "msclkid": None,
    "fbclid": None,
    "source": "api",
    "created_at": "2026-12-18T10:00:00Z",
}


def client_with(handler, **kw):
    return Fraudz(
        KEY,
        base_url="https://api.test",
        max_retries=kw.pop("max_retries", 2),
        http_client=httpx.Client(transport=httpx.MockTransport(handler)),
        **kw,
    )


def test_check_lead_sends_auth_and_body_and_parses_result():
    seen = {}

    def handler(req: httpx.Request) -> httpx.Response:
        seen["url"], seen["auth"], seen["ua"] = (
            str(req.url),
            req.headers["authorization"],
            req.headers["user-agent"],
        )
        seen["body"] = json.loads(req.content)
        return httpx.Response(200, json=LEAD)

    r = client_with(handler).check_lead(email="x@mailinator.com", session_id="s_1", external_id="order-7")
    assert seen["url"] == "https://api.test/api/v1/check/lead"
    assert seen["auth"] == f"Bearer {KEY}" and seen["ua"].startswith("fraudz-python/")
    assert seen["body"] == {
        "email": "x@mailinator.com",
        "session_id": "s_1",
        "external_id": "order-7",
    }  # no None values
    assert r.score == 85 and r.blocked and not r.allowed and r.mode == "enforce"
    assert [x.code for x in r.reasons] == ["disposable_email", "fast_submit"] and r.reasons[0].points == 45
    assert r.raw["source"] == "api"


def test_check_lead_needs_email_or_phone():
    with pytest.raises(ValueError):
        client_with(lambda req: httpx.Response(200, json=LEAD)).check_lead(ip="1.2.3.4")


@pytest.mark.parametrize(
    "status,exc",
    [
        (401, fraudz.AuthenticationError),
        (402, fraudz.PlanLimitError),
        (404, fraudz.NotFoundError),
        (422, fraudz.ValidationError),
        (429, fraudz.RateLimitError),
        (500, fraudz.APIError),
    ],
)
def test_errors_map_to_exceptions(status, exc):
    c = client_with(lambda req: httpx.Response(status, json={"detail": "nope"}), max_retries=0)
    with pytest.raises(exc) as e:
        c.check_ip("1.2.3.4")
    assert e.value.status_code == status and e.value.message == "nope"


def test_validation_detail_list_is_readable():
    detail = [{"loc": ["body", "ip"], "msg": "String should have at most 45 characters"}]
    c = client_with(lambda req: httpx.Response(422, json={"detail": detail}))
    with pytest.raises(fraudz.ValidationError, match="at most 45"):
        c.check_ip("x" * 50)


def test_retries_gateway_errors_but_not_api_errors(monkeypatch):
    monkeypatch.setattr("fraudz._client.time.sleep", lambda s: None)
    calls = {"n": 0}

    def flaky(req):
        calls["n"] += 1
        return (
            httpx.Response(503)
            if calls["n"] < 3
            else httpx.Response(
                200,
                json={
                    "score": 0,
                    "decision": "allow",
                    "action": "allow",
                    "reasons": [],
                    "ip": {"ip": "1.1.1.1"},
                    "mode": "monitor",
                },
            )
        )

    assert client_with(flaky).check_ip("1.1.1.1").allowed and calls["n"] == 3

    calls["n"] = 0

    def server_error(req):
        calls["n"] += 1
        return httpx.Response(500, json={"detail": "boom"})

    with pytest.raises(fraudz.APIError):
        client_with(server_error).check_ip("1.1.1.1")
    assert calls["n"] == 1  # a 500 came from the API itself: never retried (it could score twice)


def test_network_error_raises_connection_error(monkeypatch):
    monkeypatch.setattr("fraudz._client.time.sleep", lambda s: None)

    def down(req):
        raise httpx.ConnectError("refused", request=req)

    with pytest.raises(fraudz.APIConnectionError):
        client_with(down).check_session("s_1")


def test_key_required_and_never_printed(monkeypatch):
    monkeypatch.delenv("FRAUDZ_SECRET_KEY", raising=False)
    with pytest.raises(fraudz.AuthenticationError):
        Fraudz()
    with pytest.raises(fraudz.AuthenticationError):
        Fraudz("pk_wrong")
    monkeypatch.setenv("FRAUDZ_SECRET_KEY", KEY)
    c = Fraudz()
    assert KEY not in repr(c) and c.base_url == "https://fraudz.io"


def test_outcome_visitor_event_and_ip():
    def handler(req):
        path = req.url.path
        if path.endswith("/outcome"):
            assert json.loads(req.content) == {"outcome": "genuine"} and "ld%2F1" in str(req.url)
            return httpx.Response(200, json=LEAD | {"outcome": "genuine"})
        if path.startswith("/api/v1/visitors/"):
            return httpx.Response(
                200,
                json={
                    "visitor_id": "v_1",
                    "sessions": 3,
                    "ips": ["1.1.1.1"],
                    "devices": [],
                    "first_seen_at": None,
                    "last_seen_at": None,
                    "last_score": 20,
                    "recent_sessions": [
                        {
                            "session_id": "s_1",
                            "score": 20,
                            "decision": "monitor",
                            "ip": "1.1.1.1",
                            "started_at": None,
                        }
                    ],
                },
            )
        if path == "/api/v1/events":
            assert json.loads(req.content) == {
                "type": "signup",
                "session_id": "s_1",
                "properties": {"plan": "pro"},
            }
            return httpx.Response(202, json={"ok": True})
        if path == "/api/v1/check/ip":
            return httpx.Response(
                200,
                json={
                    "score": 35,
                    "decision": "monitor",
                    "action": "allow",
                    "mode": "monitor",
                    "reasons": [{"code": "hosting_ip", "points": 35, "label": "Hosting"}],
                    "ip": {
                        "ip": "3.5.140.50",
                        "country": "US",
                        "asn": 16509,
                        "asn_org": "AMAZON",
                        "network_type": "hosting",
                        "is_tor": False,
                        "is_hosting": True,
                        "is_vpn": None,
                        "vpn_provider": None,
                    },
                },
            )
        return httpx.Response(404, json={"detail": "not found"})

    c = client_with(handler)
    with pytest.raises(ValueError):
        c.report_outcome("ld_1", "maybe")
    assert c.report_outcome("ld/1", "genuine").outcome == "genuine"
    v = c.get_visitor("v_1")
    assert v.sessions == 3 and v.recent_sessions[0].score == 20
    assert c.track_event("signup", session_id="s_1", properties={"plan": "pro"}) is None
    ipr = c.check_ip("3.5.140.50")
    assert ipr.ip.is_hosting and ipr.ip.asn == 16509 and ipr.ip.network_type == "hosting" and ipr.allowed


async def test_async_client():
    async def handler(req):
        return httpx.Response(200, json=LEAD)

    async with AsyncFraudz(
        KEY,
        base_url="https://api.test",
        http_client=httpx.AsyncClient(transport=httpx.MockTransport(handler)),
    ) as c:
        r = await c.check_lead(email="x@mailinator.com")
    assert r.blocked and r.lead_id == "ld_1"
