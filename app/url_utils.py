"""URL helpers.

Two jobs:
1. Normalize the messy ``SitoWebScuola`` values from the MIUR CSV into something
   fetchable. The raw data contains bare domains, the recurring ``https//`` typo
   (missing colon), legacy ``.gov.it`` hosts, trailing junk and the literal
   ``"Non Disponibile"`` placeholder.
2. Extract AgID declaration links (``form.agid.gov.it/view/<uuid>``) from HTML.
"""

from __future__ import annotations

import re
from urllib.parse import urlsplit, urlunsplit

# Placeholder used by the MIUR CSV for empty optional fields.
MISSING_MARKERS = {"", "non disponibile", "n.d.", "nd", "-"}

# AgID declaration / objectives links share this shape; the UUID is random and
# NOT derivable from any school code (see FAILURES F-001).
_UUID = r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}"
AGID_VIEW_RE = re.compile(
    r"https?://form\.agid\.gov\.it/view/(" + _UUID + r")", re.IGNORECASE
)
# Loose form for matching hrefs that omit the scheme.
AGID_VIEW_LOOSE_RE = re.compile(
    r"(?:https?:)?(?://)?form\.agid\.gov\.it/view/(" + _UUID + r")", re.IGNORECASE
)

# Fixes the recurring "https//host" / "http//host" typo (colon dropped).
_MISSING_COLON_RE = re.compile(r"^(https?)//", re.IGNORECASE)


def normalize_site_url(raw: str | None) -> str | None:
    """Turn a raw ``SitoWebScuola`` value into a fetchable absolute URL.

    Returns ``None`` when the value is missing/unusable (caller treats that as
    ``unknown``, never red — no false accusations).
    """
    if raw is None:
        return None
    value = raw.strip().strip('"').strip()
    if value.lower() in MISSING_MARKERS:
        return None

    # Drop surrounding whitespace inside the string and obvious mailto/tel.
    value = value.split()[0] if value.split() else value
    if value.lower().startswith(("mailto:", "tel:")):
        return None

    # Repair the "https//" / "http//" typo before anything else.
    value = _MISSING_COLON_RE.sub(r"\1://", value)

    # If still no scheme, assume https.
    if "://" not in value:
        value = "https://" + value

    parts = urlsplit(value)
    if parts.scheme not in ("http", "https") or not parts.netloc:
        return None
    # Lowercase the host (the MIUR data has UPPERCASE hosts; case-fold for
    # consistency + dedup). Drop fragments; keep path/query (some schools point
    # at a subpage).
    return urlunsplit(
        (parts.scheme, parts.netloc.lower(), parts.path or "/", parts.query, "")
    )


def legacy_edu_fallback(url: str) -> str | None:
    """Italian state schools migrated from ``.gov.it`` to ``.edu.it`` years ago,
    but the MIUR dataset still carries dead legacy ``.gov.it`` URLs. If ``url``
    is a ``.gov.it`` host, return the ``.edu.it`` equivalent to retry on
    connection failure; otherwise ``None``. (Measured: recovers ~79% of the
    Campania ``.gov.it`` unreachables.)"""
    parts = urlsplit(url)
    host = parts.netloc.lower()
    if not host.endswith(".gov.it"):
        return None
    alt_host = host[: -len(".gov.it")] + ".edu.it"
    return urlunsplit((parts.scheme, alt_host, parts.path or "/", parts.query, ""))


def registrable_host(url: str) -> str:
    """Lowercased host without ``www.`` — used as the per-host throttle key."""
    host = urlsplit(url).netloc.lower()
    if "@" in host:
        host = host.split("@", 1)[1]
    if ":" in host:
        host = host.split(":", 1)[0]
    return host[4:] if host.startswith("www.") else host


def find_agid_links(html: str) -> list[str]:
    """Return the distinct AgID ``/view/<uuid>`` URLs found in ``html``.

    Normalized to ``https://form.agid.gov.it/view/<uuid>`` (lowercased uuid),
    order-preserving and de-duplicated.
    """
    seen: dict[str, None] = {}
    for match in AGID_VIEW_LOOSE_RE.finditer(html):
        uuid = match.group(1).lower()
        seen.setdefault(f"https://form.agid.gov.it/view/{uuid}", None)
    return list(seen.keys())
