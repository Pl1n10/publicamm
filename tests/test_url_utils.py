import pytest

from app.url_utils import (
    find_agid_links,
    legacy_edu_fallback,
    normalize_site_url,
    registrable_host,
)


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("www.icvolpiano.edu.it", "https://www.icvolpiano.edu.it/"),
        # the recurring missing-colon typo from the real CSV
        ("https//www.3circolodidatticoaversa.edu.it/", "https://www.3circolodidatticoaversa.edu.it/"),
        ("http//icmanzoni-re.edu.it", "http://icmanzoni-re.edu.it/"),
        ("https://www.icalbaro.edu.it/", "https://www.icalbaro.edu.it/"),
        ("www.icsassuolo1centroest.gov.it", "https://www.icsassuolo1centroest.gov.it/"),
        ("  www.spaced.edu.it  ", "https://www.spaced.edu.it/"),
    ],
)
def test_normalize_valid(raw, expected):
    assert normalize_site_url(raw) == expected


@pytest.mark.parametrize(
    "raw",
    ["Non Disponibile", "non disponibile", "", "   ", None, "mailto:x@y.it", "n.d."],
)
def test_normalize_missing(raw):
    assert normalize_site_url(raw) is None


def test_normalize_lowercases_host():
    # the MIUR data has UPPERCASE hosts (e.g. WWW.ICSUGOFOSCOLO.GOV.IT)
    assert normalize_site_url("WWW.ICSUGOFOSCOLO.GOV.IT") == "https://www.icsugofoscolo.gov.it/"


@pytest.mark.parametrize(
    "url,expected",
    [
        ("https://www.iccaposele.gov.it/", "https://www.iccaposele.edu.it/"),
        ("https://istitutocomprensivocervinara.gov.it/", "https://istitutocomprensivocervinara.edu.it/"),
        ("https://www.school.edu.it/", None),  # already edu.it
        ("https://www.comune.it/", None),  # not a school migration
    ],
)
def test_legacy_edu_fallback(url, expected):
    assert legacy_edu_fallback(url) == expected


def test_registrable_host_strips_www():
    assert registrable_host("https://www.icalbaro.edu.it/") == "icalbaro.edu.it"
    assert registrable_host("https://icmanzoni-re.edu.it") == "icmanzoni-re.edu.it"


def test_find_agid_links_dedup_and_normalize():
    html = """
      <a href="https://form.agid.gov.it/view/03385f60-987f-11f0-a09e-291112af4f6e">dich</a>
      <a href="//form.agid.gov.it/view/A5168E20-0BCF-11F0-854A-D7C72D6A97FB">obiett</a>
      <a href="https://form.agid.gov.it/view/03385f60-987f-11f0-a09e-291112af4f6e">dup</a>
    """
    links = find_agid_links(html)
    assert links == [
        "https://form.agid.gov.it/view/03385f60-987f-11f0-a09e-291112af4f6e",
        "https://form.agid.gov.it/view/a5168e20-0bcf-11f0-854a-d7c72d6a97fb",
    ]


def test_find_agid_links_none():
    assert find_agid_links("<footer>no link here</footer>") == []
