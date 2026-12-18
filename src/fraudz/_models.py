"""Typed results. Every result also keeps the full JSON in `.raw`, so new API fields are never lost."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class Reason:
    """One reason behind a score, with the points it added."""

    code: str
    points: int
    label: str
    raw: dict[str, Any] = field(repr=False, compare=False, default_factory=dict)

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> Reason:
        return cls(
            code=str(d.get("code", "")), points=int(d.get("points", 0)), label=str(d.get("label", "")), raw=d
        )


def _reasons(items: Any) -> list[Reason]:
    return [Reason.from_dict(r) for r in (items or []) if isinstance(r, dict)]


@dataclass(frozen=True)
class _Verdict:
    score: int
    decision: str
    action: str
    reasons: list[Reason]

    @property
    def blocked(self) -> bool:
        """True when Fraudz says to block (only in Enforce mode; Monitor mode always allows)."""
        return self.action == "block"

    @property
    def needs_review(self) -> bool:
        """True when Fraudz says to hold for review or a challenge."""
        return self.action == "review"

    @property
    def allowed(self) -> bool:
        return self.action == "allow"


@dataclass(frozen=True)
class LeadResult(_Verdict):
    """The result of check_lead() or report_outcome()."""

    lead_id: str
    mode: str
    external_id: str | None = None
    session_id: str | None = None
    email: str | None = None
    phone: str | None = None
    ip: str | None = None
    country: str | None = None
    gclid: str | None = None
    msclkid: str | None = None
    fbclid: str | None = None
    source: str | None = None
    created_at: str | None = None
    outcome: str | None = None
    raw: dict[str, Any] = field(repr=False, compare=False, default_factory=dict)

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> LeadResult:
        return cls(
            score=int(d.get("score", 0)),
            decision=str(d.get("decision", "")),
            action=str(d.get("action", "")),
            reasons=_reasons(d.get("reasons")),
            lead_id=str(d.get("lead_id", "")),
            mode=str(d.get("mode", "")),
            external_id=d.get("external_id"),
            session_id=d.get("session_id"),
            email=d.get("email"),
            phone=d.get("phone"),
            ip=d.get("ip"),
            country=d.get("country"),
            gclid=d.get("gclid"),
            msclkid=d.get("msclkid"),
            fbclid=d.get("fbclid"),
            source=d.get("source"),
            created_at=d.get("created_at"),
            outcome=d.get("outcome"),
            raw=d,
        )


@dataclass(frozen=True)
class IpInfo:
    """What Fraudz knows about an IP address."""

    ip: str | None = None
    country: str | None = None
    asn: int | None = None
    asn_org: str | None = None
    #: residential | hosting | tor | private | unknown
    network_type: str | None = None
    is_tor: bool = False
    is_hosting: bool = False
    #: None when no VPN/proxy data was available
    is_vpn: bool | None = None
    vpn_provider: str | None = None
    raw: dict[str, Any] = field(repr=False, compare=False, default_factory=dict)

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> IpInfo:
        asn = d.get("asn")
        return cls(
            ip=d.get("ip"),
            country=d.get("country"),
            asn=int(asn) if asn is not None else None,
            asn_org=d.get("asn_org"),
            network_type=d.get("network_type"),
            is_tor=bool(d.get("is_tor")),
            is_hosting=bool(d.get("is_hosting")),
            is_vpn=d.get("is_vpn"),
            vpn_provider=d.get("vpn_provider"),
            raw=d,
        )


@dataclass(frozen=True)
class IpCheckResult(_Verdict):
    """The result of check_ip()."""

    mode: str
    ip: IpInfo
    raw: dict[str, Any] = field(repr=False, compare=False, default_factory=dict)

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> IpCheckResult:
        return cls(
            score=int(d.get("score", 0)),
            decision=str(d.get("decision", "")),
            action=str(d.get("action", "")),
            reasons=_reasons(d.get("reasons")),
            mode=str(d.get("mode", "")),
            ip=IpInfo.from_dict(d.get("ip") or {}),
            raw=d,
        )


@dataclass(frozen=True)
class SessionResult(_Verdict):
    """The result of check_session(): the visit scored by the browser tag."""

    session_id: str
    mode: str
    visitor_id: str | None = None
    ip: str | None = None
    country: str | None = None
    network_type: str | None = None
    source: str | None = None
    landing_url: str | None = None
    started_at: str | None = None
    raw: dict[str, Any] = field(repr=False, compare=False, default_factory=dict)

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> SessionResult:
        return cls(
            score=int(d.get("score", 0)),
            decision=str(d.get("decision", "")),
            action=str(d.get("action", "")),
            reasons=_reasons(d.get("reasons")),
            session_id=str(d.get("session_id", "")),
            mode=str(d.get("mode", "")),
            visitor_id=d.get("visitor_id"),
            ip=d.get("ip"),
            country=d.get("country"),
            network_type=d.get("network_type"),
            source=d.get("source"),
            landing_url=d.get("landing_url"),
            started_at=d.get("started_at"),
            raw=d,
        )


@dataclass(frozen=True)
class VisitorSession:
    session_id: str
    score: int
    decision: str
    ip: str | None = None
    started_at: str | None = None


@dataclass(frozen=True)
class Visitor:
    """A browser's history on your site: sessions, IPs, devices and recent scores."""

    visitor_id: str
    sessions: int
    ips: list[str]
    devices: list[Any]
    first_seen_at: str | None
    last_seen_at: str | None
    last_score: int | None
    recent_sessions: list[VisitorSession]
    raw: dict[str, Any] = field(repr=False, compare=False, default_factory=dict)

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> Visitor:
        recent = [
            VisitorSession(
                session_id=str(s.get("session_id", "")),
                score=int(s.get("score", 0)),
                decision=str(s.get("decision", "")),
                ip=s.get("ip"),
                started_at=s.get("started_at"),
            )
            for s in d.get("recent_sessions") or []
        ]
        return cls(
            visitor_id=str(d.get("visitor_id", "")),
            sessions=int(d.get("sessions", 0)),
            ips=list(d.get("ips") or []),
            devices=list(d.get("devices") or []),
            first_seen_at=d.get("first_seen_at"),
            last_seen_at=d.get("last_seen_at"),
            last_score=d.get("last_score"),
            recent_sessions=recent,
            raw=d,
        )
