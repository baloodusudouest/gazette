"""0.35.1 : archives d'un numéro approuvé dont Gazette n'a plus le séjour (séjour repris par Registre : Registre ne crée
rien dans Gazette ; ancien séjour de HA retiré ou déplacé). Personnes inventées."""
from __future__ import annotations

import pytest

from app import main
from tests.test_recidive import j, monter  # noqa: F401  (fixture)
from tests.test_registre_034 import annonce, fiche, recidive_de

COMMUN = "jeton-commun-de-test"


@pytest.fixture(autouse=True)
def _jeton(monkeypatch):
    monkeypatch.setenv("MAISON_JETON", COMMUN)


def _orpheline(c, du_passe=True):
    """Un premier séjour, puis un second (Récidive N° 2) approuvé, dont le séjour de Gazette disparaît ensuite."""
    pid = fiche(c)
    annonce(c, "P", 1, j(-60), j(-58))
    du, fin = (j(-10), j(-9)) if du_passe else (j(10), j(11))
    annonce(c, "A", 1, du, fin)
    ed = recidive_de(pid, du)
    assert ed and ed["numero"] == 2
    base = main.ETAT["base"]
    base.maj_recidive(ed["id"], etat="approuve", approuve_le="2026-12-01")
    with base._verrou, base._c:                                  # le séjour quitte la table de Gazette
        base._c.execute("DELETE FROM sejours WHERE du = ?", (du,))
    return pid, ed["id"], du, fin


def _ids(c, journal="recidive"):
    return [a["id"] for a in c.get("/api/archives").json()["archives"] if a["journal"] == journal]


def test_sejour_repris_par_registre_archive(monter):
    c = monter()
    pid, rid, du, fin = _orpheline(c)
    annonce(c, "R", 1, du, fin, etat="termine", repris=True)    # Registre reprend le séjour : rien n'est recréé
    a = [x for x in c.get("/api/archives").json()["archives"] if x["journal"] == "recidive"]
    assert [x["id"] for x in a] == [rid] and a[0]["sejour"]["jusqu_au"] == fin
    d = c.get("/api/livrets").json()
    assert all(x["id"] != rid for x in d["recidives"])          # quitte Livrets


def test_sans_aucun_sejour_connu_la_date_de_l_edition(monter):
    c = monter()
    pid, rid, du, fin = _orpheline(c)
    main.ETAT["base"]._c.execute("DELETE FROM registre_sejours WHERE id = 'A'")
    main.ETAT["base"]._c.commit()
    a = [x for x in c.get("/api/archives").json()["archives"] if x["journal"] == "recidive"]
    assert [x["id"] for x in a] == [rid] and a[0]["sejour"]["du"] == du


def test_sejour_a_venir_jamais_archivee(monter):
    c = monter()
    pid, rid, du, fin = _orpheline(c, du_passe=False)
    assert rid not in _ids(c)
    assert any(x["id"] == rid for x in c.get("/api/livrets").json()["recidives"])


def test_registre_pas_fini_attend(monter):
    c = monter()
    pid, rid, du, _ = _orpheline(c)
    main.ETAT["base"]._c.execute("DELETE FROM registre_sejours WHERE id = 'A'")
    main.ETAT["base"]._c.commit()
    annonce(c, "R", 1, du, j(3), repris=True)                    # séjour repris qui court encore
    assert main.ETAT["base"].sejours_de(pid)[-1]["du"] != du    # toujours absent de Gazette
    assert rid not in _ids(c)


def test_pas_approuvee_jamais_archivee(monter):
    c = monter()
    pid, rid, du, fin = _orpheline(c)
    main.ETAT["base"].maj_recidive(rid, etat="a_relire")
    assert rid not in _ids(c)
