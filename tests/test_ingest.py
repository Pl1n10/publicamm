from app import ingest


def test_filters_sede_direttivo_only(conn, sample_csv):
    summary = ingest.run_ingest(conn, sample_csv, download=False)
    # 3 rows are SI, the SCUOLA INFANZIA plesso (NO) must be dropped.
    assert summary["sede_direttivo"] == 3
    assert summary["ingested"] == 3
    codes = {r["code"] for r in conn.execute("SELECT code FROM schools").fetchall()}
    assert "GEAA859012" not in codes  # the NO plesso


def test_url_normalization_and_missing(ingested_conn):
    rows = {r["code"]: dict(r) for r in ingested_conn.execute("SELECT * FROM schools").fetchall()}
    assert rows["GEIC86400L"]["site_url"] == "https://www.icalbaro.edu.it/"
    # missing-colon typo repaired
    assert rows["AGIC83600P"]["site_url"] == "https://www.icsantibivona.edu.it/"
    # "Non Disponibile" → NULL site + NULL pec
    assert rows["AGIC820005"]["site_url"] is None
    assert rows["AGIC83600P"]["pec"] is None


def test_fill_rate(ingested_conn):
    # 2 of 3 sede-direttivo rows have a usable site.
    summary = ingest.run_ingest(ingested_conn, None, download=False) if False else None
    n = ingested_conn.execute(
        "SELECT COUNT(*) c FROM schools WHERE site_url IS NOT NULL"
    ).fetchone()["c"]
    assert n == 2


def test_upsert_is_idempotent(conn, sample_csv):
    ingest.run_ingest(conn, sample_csv, download=False)
    ingest.run_ingest(conn, sample_csv, download=False)
    total = conn.execute("SELECT COUNT(*) c FROM schools").fetchone()["c"]
    assert total == 3
