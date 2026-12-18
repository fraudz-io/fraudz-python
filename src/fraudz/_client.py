"""Fraudz (synchronous) and AsyncFraudz clients for the server API (https://fraudz.io/docs/#server-api)."""

from __future__ import annotations

import asyncio
import os
import random
import time
from collections.abc import Mapping
from typing import Any, TypeVar
from urllib.parse import quote

import httpx
from typing_extensions import Self

from ._errors import APIConnectionError, AuthenticationError, FraudzError, error_for_status
from ._models import IpCheckResult, LeadResult, SessionResult, Visitor
from ._version import __version__

DEFAULT_BASE_URL = "https://fraudz.io"
DEFAULT_TIMEOUT = 5.0
DEFAULT_MAX_RETRIES = 2
# Retried statuses: the request didn't reach Fraudz's application, so retrying can't score a lead twice.
RETRY_STATUSES = {502, 503, 504}
OUTCOMES = ("genuine", "fraud")

T = TypeVar("T")
Json = dict[str, Any]


def _clean(d: Mapping[str, Any]) -> Json:
    return {k: v for k, v in d.items() if v is not None}


def _message(resp: httpx.Response) -> tuple[str, Any]:
    try:
        body = resp.json()
    except ValueError:
        return (resp.text[:200] or resp.reason_phrase or "error"), resp.text
    detail = body.get("detail") if isinstance(body, dict) else None
    if isinstance(detail, list):  # FastAPI validation errors
        detail = "; ".join(str(e.get("msg", e)) for e in detail if isinstance(e, dict)) or str(detail)
    return str(detail or resp.reason_phrase or "error"), body


def _delay(attempt: int) -> float:
    return min(2.0, 0.25 * (2**attempt)) + random.uniform(0, 0.1)


class _Base:
    def __init__(
        self, secret_key: str | None, base_url: str | None, timeout: float, max_retries: int
    ) -> None:
        key = secret_key or os.environ.get("FRAUDZ_SECRET_KEY")
        if not key:
            raise AuthenticationError(
                "No secret API key: pass secret_key=... or set FRAUDZ_SECRET_KEY. "
                "Find it under your site's Settings in the Fraudz dashboard.",
                status_code=401,
            )
        if not key.startswith("fz_sk_"):
            raise AuthenticationError(
                "The secret API key starts with fz_sk_. Check you copied the secret key.", status_code=401
            )
        self._key = key
        self.base_url = (base_url or os.environ.get("FRAUDZ_BASE_URL") or DEFAULT_BASE_URL).rstrip("/")
        self.timeout = timeout
        self.max_retries = max(0, max_retries)
        self._headers = {
            "Authorization": f"Bearer {key}",
            "Accept": "application/json",
            "User-Agent": f"fraudz-python/{__version__}",
        }

    def __repr__(self) -> str:  # never print the key
        return f"{type(self).__name__}(base_url={self.base_url!r}, key='{self._key[:10]}…')"

    @staticmethod
    def _raise_for(resp: httpx.Response) -> Json:
        if resp.is_success:
            data = resp.json()
            if not isinstance(data, dict):
                raise FraudzError(f"Unexpected response from Fraudz: {str(data)[:100]}")
            return data
        message, body = _message(resp)
        raise error_for_status(resp.status_code, message, body)

    # Request bodies, shared by both clients.
    @staticmethod
    def _lead_body(
        email: str | None,
        phone: str | None,
        session_id: str | None,
        ip: str | None,
        user_agent: str | None,
        external_id: str | None,
        value: float | None,
    ) -> Json:
        if not email and not phone:
            raise ValueError("check_lead needs an email or a phone number")
        return _clean(
            {
                "email": email,
                "phone": phone,
                "session_id": session_id,
                "ip": ip,
                "user_agent": user_agent,
                "external_id": external_id,
                "value": value,
            }
        )

    @staticmethod
    def _outcome(outcome: str) -> str:
        if outcome not in OUTCOMES:
            raise ValueError("outcome must be 'genuine' or 'fraud'")
        return outcome


class Fraudz(_Base):
    """Synchronous client.

    Args:
        secret_key: the site's secret API key (fz_sk_...). Defaults to the FRAUDZ_SECRET_KEY environment variable.
        base_url: defaults to https://fraudz.io (or FRAUDZ_BASE_URL).
        timeout: seconds per request. The default (5 s) keeps a slow network from holding up your sign-up form.
        max_retries: retries for network errors and 502/503/504 only (never for answers from the API).
        http_client: your own httpx.Client, e.g. for proxies or custom transports.
    """

    def __init__(
        self,
        secret_key: str | None = None,
        *,
        base_url: str | None = None,
        timeout: float = DEFAULT_TIMEOUT,
        max_retries: int = DEFAULT_MAX_RETRIES,
        http_client: httpx.Client | None = None,
    ) -> None:
        super().__init__(secret_key, base_url, timeout, max_retries)
        self._owns_client = http_client is None
        self._http = http_client or httpx.Client(timeout=timeout)

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    def close(self) -> None:
        if self._owns_client:
            self._http.close()

    def _request(self, method: str, path: str, json: Json | None = None) -> Json:
        url = f"{self.base_url}/api/v1{path}"
        for attempt in range(self.max_retries + 1):
            try:
                resp = self._http.request(method, url, json=json, headers=self._headers, timeout=self.timeout)
            except httpx.TransportError as exc:
                if attempt < self.max_retries:
                    time.sleep(_delay(attempt))
                    continue
                raise APIConnectionError(f"Couldn't reach Fraudz: {exc}") from exc
            if resp.status_code in RETRY_STATUSES and attempt < self.max_retries:
                time.sleep(_delay(attempt))
                continue
            return self._raise_for(resp)
        raise APIConnectionError("Couldn't reach Fraudz")  # pragma: no cover

    def check_lead(
        self,
        *,
        email: str | None = None,
        phone: str | None = None,
        session_id: str | None = None,
        ip: str | None = None,
        user_agent: str | None = None,
        external_id: str | None = None,
        value: float | None = None,
    ) -> LeadResult:
        """Score a lead (form submission) from your server.

        Pass session_id (from Fraudz.sessionId() in the browser) to combine the visit's behaviour with the lead's
        details. Without it, pass the visitor's ip and user_agent. external_id makes the call idempotent: repeating
        it returns the stored result instead of scoring again.
        """
        body = self._lead_body(email, phone, session_id, ip, user_agent, external_id, value)
        return LeadResult.from_dict(self._request("POST", "/check/lead", body))

    def check_ip(self, ip: str) -> IpCheckResult:
        """Score an IP address: network type, Tor, hosting, VPN and your site's rules."""
        return IpCheckResult.from_dict(self._request("POST", "/check/ip", {"ip": ip}))

    def check_session(self, session_id: str) -> SessionResult:
        """Get the score of a visit recorded by the browser tag."""
        return SessionResult.from_dict(self._request("POST", "/check/session", {"session_id": session_id}))

    def track_event(
        self, type: str, *, session_id: str | None = None, properties: Mapping[str, Any] | None = None
    ) -> None:
        """Record a custom event (e.g. "signup", "purchase") against a visit. Email and phone are never stored."""
        self._request(
            "POST",
            "/events",
            _clean({"type": type, "session_id": session_id, "properties": dict(properties or {})}),
        )

    def report_outcome(self, lead_id: str, outcome: str) -> LeadResult:
        """Tell Fraudz whether a lead turned out "genuine" or "fraud". Genuine leads feed ad platform conversions."""
        body = {"outcome": self._outcome(outcome)}
        return LeadResult.from_dict(self._request("POST", f"/leads/{quote(lead_id, safe='')}/outcome", body))

    def get_visitor(self, visitor_id: str) -> Visitor:
        """A browser's history on your site: sessions, IPs, devices and recent scores."""
        return Visitor.from_dict(self._request("GET", f"/visitors/{quote(visitor_id, safe='')}"))


class AsyncFraudz(_Base):
    """Asynchronous client, with the same methods as Fraudz (awaitable)."""

    def __init__(
        self,
        secret_key: str | None = None,
        *,
        base_url: str | None = None,
        timeout: float = DEFAULT_TIMEOUT,
        max_retries: int = DEFAULT_MAX_RETRIES,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        super().__init__(secret_key, base_url, timeout, max_retries)
        self._owns_client = http_client is None
        self._http = http_client or httpx.AsyncClient(timeout=timeout)

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(self, *exc: object) -> None:
        await self.aclose()

    async def aclose(self) -> None:
        if self._owns_client:
            await self._http.aclose()

    async def _request(self, method: str, path: str, json: Json | None = None) -> Json:
        url = f"{self.base_url}/api/v1{path}"
        for attempt in range(self.max_retries + 1):
            try:
                resp = await self._http.request(
                    method, url, json=json, headers=self._headers, timeout=self.timeout
                )
            except httpx.TransportError as exc:
                if attempt < self.max_retries:
                    await asyncio.sleep(_delay(attempt))
                    continue
                raise APIConnectionError(f"Couldn't reach Fraudz: {exc}") from exc
            if resp.status_code in RETRY_STATUSES and attempt < self.max_retries:
                await asyncio.sleep(_delay(attempt))
                continue
            return self._raise_for(resp)
        raise APIConnectionError("Couldn't reach Fraudz")  # pragma: no cover

    async def check_lead(
        self,
        *,
        email: str | None = None,
        phone: str | None = None,
        session_id: str | None = None,
        ip: str | None = None,
        user_agent: str | None = None,
        external_id: str | None = None,
        value: float | None = None,
    ) -> LeadResult:
        body = self._lead_body(email, phone, session_id, ip, user_agent, external_id, value)
        return LeadResult.from_dict(await self._request("POST", "/check/lead", body))

    async def check_ip(self, ip: str) -> IpCheckResult:
        return IpCheckResult.from_dict(await self._request("POST", "/check/ip", {"ip": ip}))

    async def check_session(self, session_id: str) -> SessionResult:
        return SessionResult.from_dict(
            await self._request("POST", "/check/session", {"session_id": session_id})
        )

    async def track_event(
        self, type: str, *, session_id: str | None = None, properties: Mapping[str, Any] | None = None
    ) -> None:
        await self._request(
            "POST",
            "/events",
            _clean({"type": type, "session_id": session_id, "properties": dict(properties or {})}),
        )

    async def report_outcome(self, lead_id: str, outcome: str) -> LeadResult:
        body = {"outcome": self._outcome(outcome)}
        return LeadResult.from_dict(
            await self._request("POST", f"/leads/{quote(lead_id, safe='')}/outcome", body)
        )

    async def get_visitor(self, visitor_id: str) -> Visitor:
        return Visitor.from_dict(await self._request("GET", f"/visitors/{quote(visitor_id, safe='')}"))
