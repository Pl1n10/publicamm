"""Central configuration. Override via environment variables."""

from __future__ import annotations

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(exist_ok=True)

# Storage
DB_PATH = Path(os.getenv("DICHIARA_DB", DATA_DIR / "dichiara.db"))

# MIUR source (a.s. 2025/26, see FIXTURES.md). Excludes TN/BZ/AO.
MIUR_CSV_URL = os.getenv(
    "DICHIARA_MIUR_CSV_URL",
    "https://dati.istruzione.it/opendata/opendata/catalogo/elements1/leaf/"
    "SCUANAGRAFESTAT20252620250901.csv",
)
MIUR_CSV_PATH = Path(os.getenv("DICHIARA_MIUR_CSV", DATA_DIR / "scuanagrafestat.csv"))

# Polite crawl identity (must carry a real contact — see CLAUDE.md guardrails).
# Default points at the public repo (a real reachable channel) so no personal
# email is baked into public git history; override with DICHIARA_CONTACT.
CRAWL_CONTACT = os.getenv("DICHIARA_CONTACT", "https://github.com/Pl1n10/publicamm")
USER_AGENT = os.getenv(
    "DICHIARA_UA",
    f"dichiara-check/0.1 (+accessibility declaration checker; contact: {CRAWL_CONTACT})",
)

# Polite crawl knobs (start low — see guardrails).
CRAWL_CONCURRENCY = int(os.getenv("DICHIARA_CONCURRENCY", "6"))
CRAWL_PER_HOST_DELAY = float(os.getenv("DICHIARA_HOST_DELAY", "1.0"))  # seconds
CRAWL_TIMEOUT = float(os.getenv("DICHIARA_TIMEOUT", "20.0"))  # seconds
CRAWL_RETRIES = int(os.getenv("DICHIARA_RETRIES", "2"))
CRAWL_CACHE_TTL_DAYS = int(os.getenv("DICHIARA_CACHE_TTL_DAYS", "14"))

# The single observable signal for the MVP: the AgID declaration link form.
# UUID example: 03385f60-987f-11f0-a09e-291112af4f6e
AGID_VIEW_HOST = "form.agid.gov.it"
