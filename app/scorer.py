"""Scoring (MVP).

Maps a ``CrawlOutcome`` to a classification. Per CLAUDE.md decision 3 the MVP is
binary on the footer link only:

* green   — an AgID declaration link is present in the footer.
* red     — site reachable but no declaration link.
* unknown — no site URL, or site unreachable / robots-disallowed. NEVER red.

Yellow (stale / non-conforme / missing objectives) is phase 2 and requires
parsing the JS-rendered AgID page — deliberately not implemented here.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone

from .models import (
    REASON_LINK_FOUND,
    REASON_NO_LINK,
    REASON_NO_SITE,
    REASON_ROBOTS,
    REASON_UNREACHABLE,
    CheckResult,
    CrawlOutcome,
)

GREEN = "green"
RED = "red"
UNKNOWN = "unknown"

# Outcome.error values that map to "unknown" (never an accusation).
_UNKNOWN_ERRORS = {
    "no_site": REASON_NO_SITE,
    "robots_disallow": REASON_ROBOTS,
}


def score(code: str, outcome: CrawlOutcome, *, now: datetime | None = None) -> CheckResult:
    checked_at = (now or datetime.now(timezone.utc)).isoformat()
    evidence: dict = {
        "checked_url": outcome.checked_url,
        "agid_links": outcome.agid_links,
        "http_status": outcome.http_status,
        "error": outcome.error,
    }

    if outcome.error:
        # Distinguish "definitely no signal possible" from "couldn't reach".
        reason = _UNKNOWN_ERRORS.get(outcome.error, REASON_UNREACHABLE)
        return _result(code, outcome, UNKNOWN, reason, evidence, checked_at)

    if outcome.declaration_url:
        return _result(code, outcome, GREEN, REASON_LINK_FOUND, evidence, checked_at)

    # Reachable, parsed, no link → the strong red hook.
    return _result(code, outcome, RED, REASON_NO_LINK, evidence, checked_at)


def _result(code, outcome, classification, reason, evidence, checked_at) -> CheckResult:
    return CheckResult(
        code=code,
        checked_url=outcome.checked_url,
        footer_link_present=bool(outcome.declaration_url),
        declaration_url=outcome.declaration_url,
        objectives_url=outcome.objectives_url,
        classification=classification,
        reason=reason,
        evidence=evidence,
        http_status=outcome.http_status,
        checked_at=checked_at,
    )


def persist(conn, result: CheckResult) -> None:
    conn.execute(
        """
        INSERT INTO check_results
            (code, checked_url, footer_link_present, declaration_url, objectives_url,
             classification, reason, evidence, http_status, checked_at)
        VALUES (?,?,?,?,?,?,?,?,?,?)
        ON CONFLICT(code) DO UPDATE SET
            checked_url=excluded.checked_url,
            footer_link_present=excluded.footer_link_present,
            declaration_url=excluded.declaration_url,
            objectives_url=excluded.objectives_url,
            classification=excluded.classification,
            reason=excluded.reason,
            evidence=excluded.evidence,
            http_status=excluded.http_status,
            checked_at=excluded.checked_at
        """,
        (
            result.code,
            result.checked_url,
            int(result.footer_link_present),
            result.declaration_url,
            result.objectives_url,
            result.classification,
            result.reason,
            json.dumps(result.evidence, ensure_ascii=False),
            result.http_status,
            result.checked_at,
        ),
    )
    conn.commit()
