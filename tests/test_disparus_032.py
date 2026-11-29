"""0.32.0 (socle 0.12.4) : numéros supprimés dans Paperless vus sur demande ; seul le numéro d'origine sans copie
vivante repart ; un renvoi disparu est retiré de la liste. Constaté le 29/11/2026 (corbeille vidée)."""
from app import main
from tests.test_paperless_030 import _titres, appli, faux  # noqa: F401,F811
from tests.test_recidive import _deux_sejours, ha, j  # noqa: F401


def _approuvee(c):
    pid, r = _deux_sejours(c)
    rid = int(r["invites"][0]["lien"].rsplit("/", 1)[1])
    c.post(f"/api/recidives/{rid}/approuver")
    return rid


def test_disparu_renvoye_une_fois(appli, faux):  # noqa: F811
    c = appli()
    rid = _approuvee(c)
    (doc_id,) = list(faux.documents)
    titre = faux.documents[doc_id]["title"]
    assert c.post("/api/paperless/verifier").json()["disparus"] == 0
    del faux.documents[doc_id]
    r = c.post("/api/paperless/verifier").json()
    assert (r["disparus"], r["a_renvoyer"], r["a_retirer"]) == (1, 1, 0)
    etat = c.get("/api/paperless").json()
    assert etat["a_renvoyer"] == 1 and etat["elements"][0]["disparu"] and etat["anciens"] == 0
    assert main._etats_paperless()[f"recidive-{rid}"] == "disparu"          # pastille des Archives
    envois = faux.envois
    c.post(f"/api/recidives/{rid}/approuver")                 # réapprouver ne renvoie toujours rien
    assert faux.envois == envois
    assert c.post("/api/paperless/disparus/renvoyer").json() == {"remis": 1, "retires": 0}
    assert faux.envois == envois + 1 and _titres(faux) == [titre]
    assert c.post("/api/paperless/verifier").json()["disparus"] == 0


def test_renvoi_disparu_retire_original_garde(appli, faux, monkeypatch):  # noqa: F811
    monkeypatch.setattr(main, "DELAI_RENVOI_S", 0)
    c = appli()
    rid = _approuvee(c)
    c.post(f"/api/paperless/recidive-{rid}/renvoyer")
    renvoi = next(d for d in faux.documents.values() if "(renvoi du " in d["title"])
    del faux.documents[renvoi["id"]]                          # le double effacé exprès
    r = c.post("/api/paperless/verifier").json()
    assert (r["disparus"], r["a_renvoyer"], r["a_retirer"]) == (1, 0, 1)
    envois = faux.envois
    assert c.post("/api/paperless/disparus/renvoyer").json() == {"remis": 0, "retires": 1}
    assert faux.envois == envois
    elements = c.get("/api/paperless").json()["elements"]
    assert len(elements) == 1 and not elements[0]["disparu"]


def test_original_disparu_renvoi_vivant_pas_renvoye(appli, faux, monkeypatch):  # noqa: F811
    monkeypatch.setattr(main, "DELAI_RENVOI_S", 0)
    c = appli()
    rid = _approuvee(c)
    c.post(f"/api/paperless/recidive-{rid}/renvoyer")
    original = next(d for d in faux.documents.values() if "(renvoi du " not in d["title"])
    del faux.documents[original["id"]]
    r = c.post("/api/paperless/verifier").json()
    assert (r["a_renvoyer"], r["a_retirer"]) == (0, 1)
    envois = faux.envois
    c.post("/api/paperless/disparus/renvoyer")
    assert faux.envois == envois
    assert main._etats_paperless()[f"recidive-{rid}"] == "range"


def test_titre_pose_a_la_main_relie_sans_double(appli, faux):  # noqa: F811
    c = appli()
    _approuvee(c)
    (doc_id,) = list(faux.documents)
    gardé = faux.documents.pop(doc_id)
    c.post("/api/paperless/verifier")
    nouveau = faux.ajouter_document(gardé["title"], proprietaire=3)   # réimporté à la main, même titre
    envois = faux.envois
    assert c.post("/api/paperless/disparus/renvoyer").json()["remis"] == 1
    assert faux.envois == envois
    assert c.get("/api/paperless").json()["elements"][0]["document_id"] == nouveau


def test_lecture_seule_ne_renvoie_pas(appli, faux):  # noqa: F811
    c = appli(lecture_seule=True)
    assert c.post("/api/paperless/disparus/renvoyer").status_code >= 400
