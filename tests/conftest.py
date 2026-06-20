import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
FIXTURES = Path(__file__).resolve().parent / "fixtures"

from app import db, ingest  # noqa: E402

# A tiny in-memory-ish CSV mirroring the real SCUANAGRAFESTAT schema, including
# the quirks we must survive: messy URLs and the "Non Disponibile" placeholder.
SAMPLE_CSV = """ANNOSCOLASTICO,AREAGEOGRAFICA,REGIONE,PROVINCIA,CODICEISTITUTORIFERIMENTO,DENOMINAZIONEISTITUTORIFERIMENTO,CODICESCUOLA,DENOMINAZIONESCUOLA,INDIRIZZOSCUOLA,CAPSCUOLA,CODICECOMUNESCUOLA,DESCRIZIONECOMUNE,DESCRIZIONECARATTERISTICASCUOLA,DESCRIZIONETIPOLOGIAGRADOISTRUZIONESCUOLA,INDICAZIONESEDEDIRETTIVO,INDICAZIONESEDEOMNICOMPRENSIVO,INDIRIZZOEMAILSCUOLA,INDIRIZZOPECSCUOLA,SITOWEBSCUOLA,SEDESCOLASTICA
202526,NORD OVEST,LIGURIA,GENOVA,GEIC86400L,I.C. ALBARO,GEIC86400L,I.C. ALBARO,VIA X,16100,D969,GENOVA,NORMALE,ISTITUTO COMPRENSIVO,SI,Non Disponibile,GEIC86400L@istruzione.it,geic86400l@pec.istruzione.it,www.icalbaro.edu.it,SI
202526,SUD,SICILIA,AGRIGENTO,AGIC83600P,IC S. BIVONA,AGIC83600P,IC - S. BIVONA,VIA Y,92010,X,BIVONA,NORMALE,ISTITUTO COMPRENSIVO,SI,Non Disponibile,AGIC83600P@istruzione.it,Non Disponibile,https//www.icsantibivona.edu.it/,SI
202526,SUD,SICILIA,AGRIGENTO,AGIC820005,IC ANNA FRANK,AGIC820005,IC - ANNA FRANK,VIA Z,92100,W,AGRIGENTO,NORMALE,ISTITUTO COMPRENSIVO,SI,Non Disponibile,AGIC820005@istruzione.it,Non Disponibile,Non Disponibile,SI
202526,NORD OVEST,LIGURIA,GENOVA,GEIC859005,I.C. QUARTO,GEAA859012,S.INF. I.D'ERAMO,VIA K,16148,D969,GENOVA,NORMALE,SCUOLA INFANZIA,NO,Non Disponibile,GEIC859005@istruzione.it,Non Disponibile,www.icquarto.edu.it,NO
"""


@pytest.fixture
def conn(tmp_path):
    c = db.connect(tmp_path / "test.db")
    db.init_db(c)
    yield c
    c.close()


@pytest.fixture
def sample_csv(tmp_path):
    p = tmp_path / "sample.csv"
    p.write_text(SAMPLE_CSV, encoding="utf-8")
    return p


@pytest.fixture
def ingested_conn(conn, sample_csv):
    ingest.run_ingest(conn, sample_csv, download=False)
    return conn


def fixture_text(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")
