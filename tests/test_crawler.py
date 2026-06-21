import httpx
import pytest
import respx

from app import crawler
from tests.conftest import fixture_text

ROBOTS_PA = """User-agent: *
Allow: /$
Disallow: /albo-online
Disallow: /
"""


def test_extract_links_positive_fixture():
    decl, obj, links = crawler.extract_links(fixture_text("footer_positive.html"))
    assert decl == "https://form.agid.gov.it/view/03385f60-987f-11f0-a09e-291112af4f6e"
    assert obj == "https://form.agid.gov.it/view/a5168e20-0bcf-11f0-854a-d7c72d6a97fb"
    assert len(links) == 2


def test_extract_links_negative_fixture():
    decl, obj, links = crawler.extract_links(fixture_text("footer_negative.html"))
    assert decl is None and obj is None and links == []


@respx.mock
async def test_robots_allows_home_but_blocks_subpage():
    """The PA template uses Allow: /$ + Disallow: / — the home MUST be allowed."""
    respx.get("https://www.s.edu.it/robots.txt").mock(
        return_value=httpx.Response(200, text=ROBOTS_PA)
    )
    async with httpx.AsyncClient() as client:
        rc = crawler.RobotsCache(client)
        assert await rc.allowed("https://www.s.edu.it/") is True
        assert await rc.allowed("https://www.s.edu.it/albo-online") is False


@respx.mock
async def test_robots_fail_open_on_missing():
    respx.get("https://www.s.edu.it/robots.txt").mock(return_value=httpx.Response(404))
    async with httpx.AsyncClient() as client:
        rc = crawler.RobotsCache(client)
        assert await rc.allowed("https://www.s.edu.it/") is True


@respx.mock
async def test_fetch_one_retries_then_succeeds():
    route = respx.get("https://www.s.edu.it/")
    route.side_effect = [
        httpx.Response(503),
        httpx.Response(200, text="<html>ok</html>"),
    ]
    async with httpx.AsyncClient() as client:
        status, html, err = await crawler.fetch_one(client, "https://www.s.edu.it/", retries=2)
    assert status == 200 and "ok" in html and err is None


@respx.mock
async def test_fetch_one_timeout_returns_error():
    respx.get("https://www.s.edu.it/").mock(side_effect=httpx.TimeoutException("t"))
    async with httpx.AsyncClient() as client:
        status, html, err = await crawler.fetch_one(client, "https://www.s.edu.it/", retries=1)
    assert html is None and err == "timeout"


@respx.mock
async def test_crawl_batch_green_and_unknown():
    respx.get("https://www.green.edu.it/robots.txt").mock(return_value=httpx.Response(404))
    respx.get("https://www.green.edu.it/").mock(
        return_value=httpx.Response(200, text=fixture_text("footer_positive.html"))
    )
    respx.get("https://www.dead.edu.it/robots.txt").mock(return_value=httpx.Response(404))
    respx.get("https://www.dead.edu.it/").mock(side_effect=httpx.ConnectError("x"))

    results = await crawler.crawl_batch(
        [("G", "https://www.green.edu.it/"),
         ("D", "https://www.dead.edu.it/"),
         ("N", None)],
    )
    assert results["G"].declaration_url is not None
    assert results["D"].error == "connect"
    assert results["N"].error == "no_site"


@respx.mock
async def test_legacy_gov_it_fallback_to_edu_it():
    # .gov.it host is dead (connection error) → crawler retries .edu.it.
    respx.get("https://www.s.gov.it/robots.txt").mock(side_effect=httpx.ConnectError("x"))
    respx.get("https://www.s.gov.it/").mock(side_effect=httpx.ConnectError("x"))
    respx.get("https://www.s.edu.it/robots.txt").mock(return_value=httpx.Response(404))
    respx.get("https://www.s.edu.it/").mock(
        return_value=httpx.Response(200, text=fixture_text("footer_positive.html"))
    )
    async with httpx.AsyncClient() as client:
        rc = crawler.RobotsCache(client)
        th = crawler._HostThrottle(0.0)
        out = await crawler.crawl_school(
            client, "https://www.s.gov.it/", robots=rc, throttle=th
        )
    assert out.checked_url == "https://www.s.edu.it/"
    assert out.declaration_url is not None
    assert out.error is None


@respx.mock
async def test_no_fallback_for_edu_it_failure():
    # an .edu.it host that fails stays unreachable — no fallback to invent.
    respx.get("https://www.s.edu.it/robots.txt").mock(return_value=httpx.Response(404))
    respx.get("https://www.s.edu.it/").mock(side_effect=httpx.ConnectError("x"))
    async with httpx.AsyncClient() as client:
        rc = crawler.RobotsCache(client)
        th = crawler._HostThrottle(0.0)
        out = await crawler.crawl_school(
            client, "https://www.s.edu.it/", robots=rc, throttle=th
        )
    assert out.error == "connect"
    assert out.checked_url == "https://www.s.edu.it/"


@respx.mock
async def test_one_bad_site_does_not_abort_batch():
    # A site raising a non-HTTPError (e.g. httpx.InvalidURL from a malformed
    # redirect) must not kill the whole gather — the good site still completes.
    respx.get("https://www.bad.edu.it/robots.txt").mock(return_value=httpx.Response(404))
    respx.get("https://www.bad.edu.it/").mock(side_effect=httpx.InvalidURL("bad redirect"))
    respx.get("https://www.green.edu.it/robots.txt").mock(return_value=httpx.Response(404))
    respx.get("https://www.green.edu.it/").mock(
        return_value=httpx.Response(200, text=fixture_text("footer_positive.html"))
    )
    results = await crawler.crawl_batch(
        [("BAD", "https://www.bad.edu.it/"), ("G", "https://www.green.edu.it/")],
    )
    assert set(results) == {"BAD", "G"}
    assert results["BAD"].error is not None  # recorded, not raised
    assert results["G"].declaration_url is not None


@respx.mock
async def test_crawl_batch_calls_on_result_incrementally():
    respx.get("https://www.green.edu.it/robots.txt").mock(return_value=httpx.Response(404))
    respx.get("https://www.green.edu.it/").mock(
        return_value=httpx.Response(200, text=fixture_text("footer_positive.html"))
    )
    seen: list[str] = []
    results = await crawler.crawl_batch(
        [("G", "https://www.green.edu.it/"), ("N", None)],
        on_result=lambda code, outcome: seen.append(code),
    )
    # callback fired once per site, and the returned dict matches.
    assert sorted(seen) == ["G", "N"]
    assert set(results) == {"G", "N"}


@pytest.mark.parametrize("delay", [0.0])
async def test_no_site_short_circuits(delay):
    import httpx as _httpx
    async with _httpx.AsyncClient() as client:
        rc = crawler.RobotsCache(client)
        th = crawler._HostThrottle(delay)
        out = await crawler.crawl_school(client, None, robots=rc, throttle=th)
    assert out.error == "no_site" and out.checked_url is None
