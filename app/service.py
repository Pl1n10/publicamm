"""Glue layer: query the universe, crawl, score, cache. Used by CLI and API."""

from __future__ import annotations

import asyncio
import json
import sqlite3
from datetime import datetime, timedelta, timezone

from . import config, crawler, scorer
from .models import CheckResult, CrawlOutcome


def _row_to_dict(row: sqlite3.Row) -> dict:
    d = dict(row)
    if d.get("evidence"):
        try:
            d["evidence"] = json.loads(d["evidence"])
        except (TypeError, json.JSONDecodeError):
            pass
    return d


def find_schools(conn: sqlite3.Connection, query: str, limit: int = 20) -> list[dict]:
    """Search by exact code or name substring (never match on name for scoring —
    this is only for the human picking a school in the UI)."""
    q = query.strip()
    rows = conn.execute(
        """
        SELECT * FROM schools
        WHERE code = ? COLLATE NOCASE OR name LIKE ?
        ORDER BY (code = ? COLLATE NOCASE) DESC, name
        LIMIT ?
        """,
        (q, f"%{q}%", q, limit),
    ).fetchall()
    return [dict(r) for r in rows]


def get_school(conn: sqlite3.Connection, code: str) -> dict | None:
    row = conn.execute("SELECT * FROM schools WHERE code = ?", (code,)).fetchone()
    return dict(row) if row else None


def get_cached_result(
    conn: sqlite3.Connection, code: str, *, max_age_days: int = config.CRAWL_CACHE_TTL_DAYS
) -> dict | None:
    row = conn.execute("SELECT * FROM check_results WHERE code = ?", (code,)).fetchone()
    if not row:
        return None
    checked_at = row["checked_at"]
    try:
        ts = datetime.fromisoformat(checked_at)
        if ts.tzinfo is None:
            ts = ts.replace(tzinfo=timezone.utc)
    except (TypeError, ValueError):
        return None
    if datetime.now(timezone.utc) - ts > timedelta(days=max_age_days):
        return None
    return _row_to_dict(row)


async def check_school(
    conn: sqlite3.Connection, code: str, *, use_cache: bool = True
) -> dict | None:
    """Return the scored result for one school, crawling if not freshly cached."""
    school = get_school(conn, code)
    if school is None:
        return None
    if use_cache:
        cached = get_cached_result(conn, code)
        if cached:
            cached["cached"] = True
            return {**school, **cached}

    outcomes = await crawler.crawl_batch([(code, school["site_url"])])
    outcome = outcomes.get(code, CrawlOutcome(checked_url=school["site_url"], error="no_site"))
    result = scorer.score(code, outcome)
    scorer.persist(conn, result)
    merged = {**school, **_result_to_dict(result)}
    merged["cached"] = False
    return merged


def _result_to_dict(result: CheckResult) -> dict:
    d = result.__dict__.copy()
    d["footer_link_present"] = int(result.footer_link_present)
    return d


def run_batch(
    conn: sqlite3.Connection,
    *,
    limit: int | None = None,
    skip_fresh: bool = True,
    only_missing_site: bool = False,
    region: str | None = None,
) -> dict:
    """Crawl the universe (or a capped sample) and store results.

    ``limit`` is the hard cap for first/dry runs (see guardrails — never launch
    the full ~7.5k on the first go). ``skip_fresh`` honors the cache TTL.
    ``region`` restricts to one MIUR ``REGIONE`` (case-insensitive).
    """
    if region:
        rows = conn.execute(
            "SELECT code, site_url FROM schools WHERE regione = ? COLLATE NOCASE ORDER BY code",
            (region,),
        ).fetchall()
    else:
        rows = conn.execute("SELECT code, site_url FROM schools ORDER BY code").fetchall()
    todo: list[tuple[str, str | None]] = []
    for r in rows:
        code = r["code"]
        if skip_fresh and get_cached_result(conn, code) is not None:
            continue
        if only_missing_site and r["site_url"]:
            continue
        todo.append((code, r["site_url"]))
        if limit and len(todo) >= limit:
            break

    counts = {"green": 0, "red": 0, "unknown": 0}

    def _store(code: str, outcome) -> None:
        # Runs as each site finishes → results land in SQLite incrementally,
        # so an interrupted run keeps everything crawled so far.
        result = scorer.score(code, outcome)
        scorer.persist(conn, result)
        counts[result.classification] = counts.get(result.classification, 0) + 1

    outcomes = asyncio.run(crawler.crawl_batch(todo, on_result=_store))
    return {"checked": len(outcomes), **counts}


def export_rows(conn: sqlite3.Connection) -> list[dict]:
    rows = conn.execute(
        """
        SELECT s.code, s.ref_code, s.name, s.regione, s.provincia, s.comune,
               s.grado, s.site_url, s.pec, s.email,
               r.classification, r.footer_link_present, r.declaration_url,
               r.objectives_url, r.reason, r.http_status, r.checked_at
        FROM schools s LEFT JOIN check_results r ON r.code = s.code
        ORDER BY s.regione, s.name
        """
    ).fetchall()
    return [dict(r) for r in rows]


def stats(conn: sqlite3.Connection) -> dict:
    total = conn.execute("SELECT COUNT(*) c FROM schools").fetchone()["c"]
    with_site = conn.execute(
        "SELECT COUNT(*) c FROM schools WHERE site_url IS NOT NULL"
    ).fetchone()["c"]
    by_class = {
        r["classification"]: r["c"]
        for r in conn.execute(
            "SELECT classification, COUNT(*) c FROM check_results GROUP BY classification"
        ).fetchall()
    }
    checked = conn.execute("SELECT COUNT(*) c FROM check_results").fetchone()["c"]
    return {
        "schools": total,
        "with_site": with_site,
        "checked": checked,
        "by_class": by_class,
    }
