from app import scorer
from app.models import CrawlOutcome


def test_green_when_declaration_found():
    o = CrawlOutcome(
        checked_url="https://s.edu.it/",
        http_status=200,
        declaration_url="https://form.agid.gov.it/view/03385f60-987f-11f0-a09e-291112af4f6e",
        agid_links=["https://form.agid.gov.it/view/03385f60-987f-11f0-a09e-291112af4f6e"],
    )
    r = scorer.score("X", o)
    assert r.classification == scorer.GREEN
    assert r.footer_link_present is True
    assert r.reason == "footer_link_found"


def test_red_when_reachable_but_no_link():
    o = CrawlOutcome(checked_url="https://s.edu.it/", http_status=200)
    r = scorer.score("X", o)
    assert r.classification == scorer.RED
    assert r.reason == "no_footer_link"
    assert r.footer_link_present is False


def test_unknown_when_no_site():
    r = scorer.score("X", CrawlOutcome(checked_url=None, error="no_site"))
    assert r.classification == scorer.UNKNOWN
    assert r.reason == "no_site_url"


def test_unreachable_is_unknown_never_red():
    for err in ("timeout", "connect", "http_503"):
        r = scorer.score("X", CrawlOutcome(checked_url="https://s.edu.it/", error=err))
        assert r.classification == scorer.UNKNOWN
        assert r.reason == "site_unreachable"


def test_robots_disallow_is_unknown():
    r = scorer.score("X", CrawlOutcome(checked_url="https://s.edu.it/", error="robots_disallow"))
    assert r.classification == scorer.UNKNOWN
    assert r.reason == "robots_disallow"


def test_persist_roundtrip(conn):
    conn.execute("INSERT INTO schools(code,name) VALUES('X','Test')")
    r = scorer.score("X", CrawlOutcome(checked_url="https://s.edu.it/", http_status=200))
    scorer.persist(conn, r)
    row = conn.execute("SELECT * FROM check_results WHERE code='X'").fetchone()
    assert row["classification"] == "red"
    assert row["footer_link_present"] == 0
