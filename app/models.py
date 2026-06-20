"""Plain dataclasses shared across ingest / crawler / scorer / api."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class School:
    code: str
    name: str
    ref_code: str | None = None
    comune: str | None = None
    provincia: str | None = None
    regione: str | None = None
    grado: str | None = None
    email: str | None = None
    pec: str | None = None
    site_url_raw: str | None = None
    site_url: str | None = None


@dataclass
class CrawlOutcome:
    """Result of fetching one school's site, before scoring."""

    checked_url: str | None
    http_status: int | None = None
    declaration_url: str | None = None
    objectives_url: str | None = None
    agid_links: list[str] = field(default_factory=list)
    error: str | None = None  # e.g. "timeout", "dns", "robots_disallow", "no_site"


# Classification reason codes (machine-readable, used in evidence + tests).
REASON_NO_SITE = "no_site_url"
REASON_UNREACHABLE = "site_unreachable"
REASON_ROBOTS = "robots_disallow"
REASON_LINK_FOUND = "footer_link_found"
REASON_NO_LINK = "no_footer_link"


@dataclass
class CheckResult:
    code: str
    checked_url: str | None
    footer_link_present: bool
    declaration_url: str | None
    objectives_url: str | None
    classification: str  # red | green | unknown
    reason: str
    evidence: dict
    http_status: int | None
    checked_at: str
