"""Polite async crawler.

For each school with a site URL: respect robots.txt, fetch the home page once
(low concurrency, per-host delay, retry-with-backoff), and look for an AgID
``form.agid.gov.it/view/<uuid>`` link. That link is the single per-school signal
for the MVP (see SPEC §5). Unreachable/disallowed → ``unknown`` outcome, never red.
"""

from __future__ import annotations

import asyncio
import time
from collections import defaultdict
from urllib.parse import urlsplit

import httpx
from protego import Protego
from selectolax.parser import HTMLParser

from . import config
from .models import CrawlOutcome
from .url_utils import find_agid_links, legacy_edu_fallback, registrable_host


class _HostThrottle:
    """Serializes the per-host delay so we never hammer one server."""

    def __init__(self, delay: float) -> None:
        self.delay = delay
        self._locks: dict[str, asyncio.Lock] = defaultdict(asyncio.Lock)
        self._last: dict[str, float] = {}

    async def wait(self, host: str) -> None:
        async with self._locks[host]:
            now = time.monotonic()
            elapsed = now - self._last.get(host, 0.0)
            if elapsed < self.delay:
                await asyncio.sleep(self.delay - elapsed)
            self._last[host] = time.monotonic()


_ALLOW_ALL = Protego.parse("")  # empty robots → everything allowed


class RobotsCache:
    """One robots.txt fetch per host, cached. Uses Protego (spec-compliant:
    honors ``$`` anchors and the longest-match Allow/Disallow rule — stdlib
    ``robotparser`` does NOT, and would wrongly block the ``Allow: /$`` homepage
    that the standard PA-school template explicitly permits). Fail-open on fetch
    error (robots unreachable shouldn't block an otherwise-allowed check)."""

    def __init__(self, client: httpx.AsyncClient) -> None:
        self.client = client
        self._cache: dict[str, Protego] = {}
        self._locks: dict[str, asyncio.Lock] = defaultdict(asyncio.Lock)

    async def allowed(self, url: str) -> bool:
        parts = urlsplit(url)
        host = parts.netloc.lower()
        async with self._locks[host]:
            rp = self._cache.get(host)
            if rp is None:
                robots_url = f"{parts.scheme}://{parts.netloc}/robots.txt"
                try:
                    resp = await self.client.get(robots_url, timeout=10.0)
                    rp = Protego.parse(resp.text) if resp.status_code == 200 else _ALLOW_ALL
                except Exception:
                    # Any robots fetch/parse error → fail open (don't block an
                    # otherwise-allowed check on a flaky/malformed robots.txt).
                    rp = _ALLOW_ALL
                self._cache[host] = rp
        return rp.can_fetch(url, config.USER_AGENT)


async def fetch_one(
    client: httpx.AsyncClient,
    url: str,
    *,
    retries: int = config.CRAWL_RETRIES,
) -> tuple[int | None, str | None, str | None]:
    """Return ``(http_status, html, error)``. Retries transient failures."""
    backoff = 1.0
    last_err: str | None = None
    for attempt in range(retries + 1):
        try:
            resp = await client.get(url, timeout=config.CRAWL_TIMEOUT)
            if resp.status_code >= 500 and attempt < retries:
                last_err = f"http_{resp.status_code}"
                await asyncio.sleep(backoff)
                backoff *= 2
                continue
            return resp.status_code, resp.text, None
        except httpx.TimeoutException:
            last_err = "timeout"
        except httpx.ConnectError:
            last_err = "connect"
        except httpx.HTTPError as exc:
            last_err = type(exc).__name__.lower()
        except Exception as exc:
            # Catch-all: a mass crawler hits arbitrary servers; a single weird
            # site (e.g. a malformed redirect target → httpx.InvalidURL, which
            # is NOT an HTTPError) must never escape and abort the whole batch.
            last_err = type(exc).__name__.lower()
        if attempt < retries:
            await asyncio.sleep(backoff)
            backoff *= 2
    return None, None, last_err


def extract_links(html: str) -> tuple[str | None, str | None, list[str]]:
    """Pull AgID links out of page HTML.

    Prefer links inside ``<footer>`` (where the law requires them) but fall back
    to the whole document — an AgID /view/uuid link anywhere still proves the
    declaration is published and linked.
    """
    tree = HTMLParser(html)
    footer_html = "".join(node.html or "" for node in tree.css("footer"))
    links = find_agid_links(footer_html) or find_agid_links(html)
    declaration = links[0] if links else None
    objectives = links[1] if len(links) > 1 else None
    return declaration, objectives, links


async def crawl_school(
    client: httpx.AsyncClient,
    site_url: str | None,
    *,
    robots: RobotsCache,
    throttle: _HostThrottle,
) -> CrawlOutcome:
    if not site_url:
        return CrawlOutcome(checked_url=None, error="no_site")

    if not await robots.allowed(site_url):
        return CrawlOutcome(checked_url=site_url, error="robots_disallow")

    await throttle.wait(registrable_host(site_url))
    status, html, err = await fetch_one(client, site_url)
    checked_url = site_url

    # Legacy fallback: a dead .gov.it host (connection failure) → retry the
    # .edu.it equivalent, which is where the school actually lives now.
    if html is None and err == "connect":
        alt = legacy_edu_fallback(site_url)
        if alt and await robots.allowed(alt):
            await throttle.wait(registrable_host(alt))
            alt_status, alt_html, alt_err = await fetch_one(client, alt)
            if alt_html is not None:
                status, html, err, checked_url = alt_status, alt_html, None, alt

    if html is None:
        return CrawlOutcome(checked_url=checked_url, http_status=status, error=err or "unreachable")

    declaration, objectives, links = extract_links(html)
    return CrawlOutcome(
        checked_url=checked_url,
        http_status=status,
        declaration_url=declaration,
        objectives_url=objectives,
        agid_links=links,
    )


OnResult = "Callable[[str, CrawlOutcome], None] | None"


async def crawl_batch(
    sites: list[tuple[str, str | None]],
    *,
    concurrency: int = config.CRAWL_CONCURRENCY,
    on_result=None,
) -> dict[str, CrawlOutcome]:
    """Crawl ``[(code, site_url), ...]`` politely. Returns ``{code: outcome}``.

    If ``on_result`` is given, it's invoked as ``on_result(code, outcome)`` the
    moment each site finishes — this is how callers persist incrementally
    instead of waiting for the whole batch (progress visibility + crash safety).
    It must be a fast, non-blocking sync callable: it runs inside the event loop
    between awaits, so a quick SQLite write is fine but heavy work is not.
    """
    results: dict[str, CrawlOutcome] = {}
    sem = asyncio.Semaphore(concurrency)
    throttle = _HostThrottle(config.CRAWL_PER_HOST_DELAY)
    limits = httpx.Limits(max_connections=concurrency, max_keepalive_connections=concurrency)
    async with httpx.AsyncClient(
        headers={"User-Agent": config.USER_AGENT},
        follow_redirects=True,
        limits=limits,
    ) as client:
        robots = RobotsCache(client)

        async def worker(code: str, url: str | None) -> None:
            try:
                async with sem:
                    outcome = await crawl_school(
                        client, url, robots=robots, throttle=throttle
                    )
            except Exception as exc:
                # Last line of defense: one school's failure is recorded as an
                # error outcome (→ unknown), never propagated to abort the batch.
                outcome = CrawlOutcome(checked_url=url, error=type(exc).__name__.lower())
            results[code] = outcome
            if on_result is not None:
                on_result(code, outcome)

        await asyncio.gather(*(worker(code, url) for code, url in sites))
    return results
