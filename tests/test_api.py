import httpx
import respx
from fastapi.testclient import TestClient

from app import db, ingest, main
from tests.conftest import SAMPLE_CSV, fixture_text


def _client(tmp_path, monkeypatch):
    dbp = tmp_path / "api.db"
    monkeypatch.setattr(db.config, "DB_PATH", dbp)
    csv_path = tmp_path / "s.csv"
    csv_path.write_text(SAMPLE_CSV, encoding="utf-8")
    conn = db.connect(dbp)
    db.init_db(conn)
    ingest.run_ingest(conn, csv_path, download=False)
    conn.close()
    return TestClient(main.app)


def test_search_finds_by_name(tmp_path, monkeypatch):
    client = _client(tmp_path, monkeypatch)
    r = client.get("/api/search", params={"q": "ALBARO"})
    assert r.status_code == 200
    codes = [x["code"] for x in r.json()["results"]]
    assert "GEIC86400L" in codes


def test_search_by_code(tmp_path, monkeypatch):
    client = _client(tmp_path, monkeypatch)
    r = client.get("/api/search", params={"q": "AGIC820005"})
    assert r.json()["results"][0]["code"] == "AGIC820005"


@respx.mock
def test_check_green_via_api(tmp_path, monkeypatch):
    respx.get("https://www.icalbaro.edu.it/robots.txt").mock(return_value=httpx.Response(404))
    respx.get("https://www.icalbaro.edu.it/").mock(
        return_value=httpx.Response(200, text=fixture_text("footer_positive.html"))
    )
    client = _client(tmp_path, monkeypatch)
    r = client.get("/api/check/GEIC86400L")
    body = r.json()
    assert body["classification"] == "green"
    assert body["declaration_url"].startswith("https://form.agid.gov.it/view/")


def test_check_unknown_no_site(tmp_path, monkeypatch):
    client = _client(tmp_path, monkeypatch)
    r = client.get("/api/check/AGIC820005")  # no site URL → unknown, no network
    body = r.json()
    assert body["classification"] == "unknown"
    assert body["reason"] == "no_site_url"


def test_check_404_for_unknown_code(tmp_path, monkeypatch):
    client = _client(tmp_path, monkeypatch)
    r = client.get("/api/check/ZZZZ")
    assert r.status_code == 404


def test_export_csv(tmp_path, monkeypatch):
    client = _client(tmp_path, monkeypatch)
    r = client.get("/api/export", params={"fmt": "csv"})
    assert r.status_code == 200
    assert "text/csv" in r.headers["content-type"]
    assert "code" in r.text.splitlines()[0]


def test_healthz(tmp_path, monkeypatch):
    client = _client(tmp_path, monkeypatch)
    assert client.get("/healthz").json()["status"] == "ok"
