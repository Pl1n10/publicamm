"""Ingest the MIUR ``SCUANAGRAFESTAT`` CSV into SQLite.

Keeps only ``INDICAZIONESEDEDIRETTIVO = SI`` (the ~7.5k head institutes that own
a site and file the declaration), normalizes the site URL, and upserts.
"""

from __future__ import annotations

import csv
import sqlite3
from pathlib import Path

import httpx

from . import config, db
from .models import School
from .url_utils import normalize_site_url

# CSV is comma-separated, UTF-8, CRLF (verified on the real file).
_MISSING = {"", "non disponibile", "n.d.", "nd", "-"}

# Map the (UPPERCASE, no-separator) CSV headers to our School fields.
COLUMNS = {
    "code": "CODICESCUOLA",
    "ref_code": "CODICEISTITUTORIFERIMENTO",
    "name": "DENOMINAZIONESCUOLA",
    "comune": "DESCRIZIONECOMUNE",
    "provincia": "PROVINCIA",
    "regione": "REGIONE",
    "grado": "DESCRIZIONETIPOLOGIAGRADOISTRUZIONESCUOLA",
    "email": "INDIRIZZOEMAILSCUOLA",
    "pec": "INDIRIZZOPECSCUOLA",
    "site_url_raw": "SITOWEBSCUOLA",
}
SEDE_COLUMN = "INDICAZIONESEDEDIRETTIVO"


def _clean(value: str | None) -> str | None:
    if value is None:
        return None
    v = value.strip()
    return None if v.lower() in _MISSING else v


def download_csv(dest: Path | None = None, *, force: bool = False) -> Path:
    """Download the MIUR CSV unless a local copy already exists."""
    dest = dest or config.MIUR_CSV_PATH
    if dest.exists() and not force:
        return dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    with httpx.stream(
        "GET", config.MIUR_CSV_URL, timeout=120.0,
        headers={"User-Agent": config.USER_AGENT}, follow_redirects=True,
    ) as resp:
        resp.raise_for_status()
        with dest.open("wb") as fh:
            for chunk in resp.iter_bytes():
                fh.write(chunk)
    return dest


def iter_head_schools(csv_path: Path) -> "list[School]":
    """Parse the CSV, yield only sede-direttivo schools as normalized ``School``."""
    out: list[School] = []
    with csv_path.open(encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        for row in reader:
            if (row.get(SEDE_COLUMN) or "").strip().upper() != "SI":
                continue
            raw = _clean(row.get(COLUMNS["site_url_raw"]))
            out.append(
                School(
                    code=(row.get(COLUMNS["code"]) or "").strip(),
                    ref_code=_clean(row.get(COLUMNS["ref_code"])),
                    name=(_clean(row.get(COLUMNS["name"])) or "").strip('"'),
                    comune=_clean(row.get(COLUMNS["comune"])),
                    provincia=_clean(row.get(COLUMNS["provincia"])),
                    regione=_clean(row.get(COLUMNS["regione"])),
                    grado=_clean(row.get(COLUMNS["grado"])),
                    email=_clean(row.get(COLUMNS["email"])),
                    pec=_clean(row.get(COLUMNS["pec"])),
                    site_url_raw=raw,
                    site_url=normalize_site_url(raw),
                )
            )
    return out


def upsert_schools(conn: sqlite3.Connection, schools: "list[School]") -> int:
    db.init_db(conn)
    conn.executemany(
        """
        INSERT INTO schools
            (code, ref_code, name, comune, provincia, regione, grado,
             email, pec, site_url_raw, site_url)
        VALUES (:code,:ref_code,:name,:comune,:provincia,:regione,:grado,
                :email,:pec,:site_url_raw,:site_url)
        ON CONFLICT(code) DO UPDATE SET
            ref_code=excluded.ref_code, name=excluded.name, comune=excluded.comune,
            provincia=excluded.provincia, regione=excluded.regione, grado=excluded.grado,
            email=excluded.email, pec=excluded.pec,
            site_url_raw=excluded.site_url_raw, site_url=excluded.site_url
        """,
        [s.__dict__ for s in schools if s.code],
    )
    conn.commit()
    return len([s for s in schools if s.code])


def run_ingest(
    conn: sqlite3.Connection, csv_path: Path | None = None, *, download: bool = True
) -> dict:
    """End-to-end: (download) → parse → upsert. Returns summary stats."""
    path = Path(csv_path) if csv_path else config.MIUR_CSV_PATH
    if download:
        path = download_csv(path)
    schools = iter_head_schools(path)
    n = upsert_schools(conn, schools)
    with_site = sum(1 for s in schools if s.site_url)
    return {
        "sede_direttivo": len(schools),
        "ingested": n,
        "with_site": with_site,
        "fill_rate": round(with_site / len(schools), 4) if schools else 0.0,
    }
