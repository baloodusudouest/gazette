"""0.33 : les séjours viennent de Registre (PUT /registre/sejours/{id}, jeton commun) ; un séjour = un lit, regroupés par
chambre et arrivée, chaque invité garde sa Gazette ; annulation explicite ; version déjà reçue sans effet ; jamais
rouvert ; journal de chaque invité et PDF approuvé pour le relais de Registre ; /ha/sejour fermée en service.
Personnes inventées."""
from __future__ import annotations

from fastapi.testclient import TestClient

from app import main
from app.config import Config
from tests.test_recidive import IMMICH_CAMILLE, j, monter  # noqa: F401  (fixture)

COMMUN = "jeton-commun-de-test"
H = {"Authorization": f"Bearer {COMMUN}"}


def _annonce(c, rid, version, arrivee, depart, invites, etat="reserve", chambre="ami"):
    return c.put(f"/registre/sejours/{rid}", headers=H, json={
        "id": rid, "version": version, "chambre": chambre, "lit": 1, "arrivee": arrivee, "depart": depart,
        "etat": etat, "invites": invites})


def _sejours(c):
    return [(s["chambre"], s["du"], sorted(i["nom"] for i in s["invites"]))
            for s in main.ETAT["base"].sejours(depuis="0000")]


CAMILLE = [{"nom": "Camille Fabre", "personne_id": "p-camille"}]
DOMI = [{"nom": "Dominique Essai", "personne_id": ""}]


def test_porte_registre_et_ancienne_porte(monter, monkeypatch):
    monkeypatch.setenv("MAISON_JETON", COMMUN)
    c = monter()
    assert c.put("/registre/sejours/A", json={}).status_code == 401
    assert c.put("/registre/sejours/A", json={}, headers={"Authorization": "Bearer faux"}).status_code == 401
    assert _annonce(c, "A", 1, j(10), j(12), CAMILLE).json()["version_recue"] == 1


def test_porte_ha_fermee_en_service(tmp_path, monkeypatch):
    from app import config
    monkeypatch.setenv("MAISON_PASSWORD", "mot-de-passe-essai-long")
    monkeypatch.delenv("GAZETTE_PORTE_HA_SEJOURS", raising=False)
    monkeypatch.setenv("GAZETTE_JETON_HA", "jeton-ha")
    monkeypatch.setenv("GAZETTE_DATA", str(tmp_path))
    cfg = config.charger()
    assert cfg.porte_ha_sejours is False
    main.ETAT.clear()
    main.ETAT["cfg"] = Config(password="mot-de-passe-essai-long", data=tmp_path, static=tmp_path / "s",
                              attente_connexion=False, sources_actives=False, synchrone=True, jeton_ha="jeton-ha",
                              porte_ha_sejours=False)
    with TestClient(main.app) as c:
        r = c.post("/ha/sejour", json={"chambre": "ami"}, headers={"Authorization": "Bearer jeton-ha"})
        assert r.status_code == 410 and "Registre" in r.json()["detail"]
    main.ETAT.clear()
    monkeypatch.setenv("GAZETTE_PORTE_HA_SEJOURS", "oui")
    assert config.charger().porte_ha_sejours is True


def test_deux_lits_memes_dates_un_sejour_deux_journaux(monter, monkeypatch):
    monkeypatch.setenv("MAISON_JETON", COMMUN)
    c = monter()
    c.post("/api/personnes", json={"nom": "Camille Fabre", "naissance": "1988-07-07"})
    _annonce(c, "A", 1, j(10), j(12), CAMILLE)
    _annonce(c, "B", 1, j(10), j(12), DOMI)
    assert _sejours(c) == [("ami", j(10), ["Camille Fabre", "Dominique Essai"])]
    r = c.get("/registre/sejours/A/journal", headers=H).json()["invites"]
    assert r[0]["journal"] == "gazette" and r[0]["etat"] in ("a_relire", "en_preparation", "a_preparer") and r[0]["pdf"] is False
    assert c.get("/registre/sejours/B/journal", headers=H).json()["invites"][0]["etat"] == "sans_fiche"
    assert c.get("/registre/sejours/A/journal/0.pdf", headers=H).status_code == 404        # pas approuvée
    assert c.get("/registre/sejours/Z/journal", headers=H).status_code == 404


def test_version_deja_recue_et_jamais_rouvert(monter, monkeypatch):
    monkeypatch.setenv("MAISON_JETON", COMMUN)
    c = monter()
    _annonce(c, "A", 2, j(10), j(12), CAMILLE)
    assert _annonce(c, "A", 1, j(20), j(22), CAMILLE).json()["version_recue"] == 2           # ancienne : rien
    assert _sejours(c) == [("ami", j(10), ["Camille Fabre"])]
    _annonce(c, "A", 3, j(10), j(12), CAMILLE, etat="annule")
    assert _sejours(c) == []
    _annonce(c, "A", 4, j(10), j(12), CAMILLE, etat="reserve")                              # jamais rouvert
    assert _sejours(c) == [] and main.ETAT["base"].registre_sejour("A")["etat"] == "annule"


def test_annulation_d_un_lit_garde_l_autre(monter, monkeypatch):
    monkeypatch.setenv("MAISON_JETON", COMMUN)
    c = monter()
    _annonce(c, "A", 1, j(10), j(12), CAMILLE)
    _annonce(c, "B", 1, j(10), j(14), DOMI)
    assert _sejours(c) == [("ami", j(10), ["Camille Fabre", "Dominique Essai"])]
    assert main.ETAT["base"].sejours(depuis="0000")[0]["jusqu_au"] == j(14)
    _annonce(c, "B", 2, j(10), j(14), DOMI, etat="annule")
    assert _sejours(c) == [("ami", j(10), ["Camille Fabre"])]


def test_deplacement_le_numero_suit(monter, monkeypatch):
    """Un séjour déplacé (arrivée changée) : le numéro de La Récidive suit (même règle qu'avant)."""
    monkeypatch.setenv("MAISON_JETON", COMMUN)
    c = monter()
    pid = c.post("/api/personnes", json={"nom": "Camille Fabre", "naissance": "1988-07-07"}).json()["id"]
    _annonce(c, "P", 1, j(-40), j(-38), CAMILLE, etat="termine")
    _annonce(c, "A", 1, j(10), j(12), CAMILLE)
    rec = [r for r in main.ETAT["base"].recidives(pid) if r["sejour_du"] == j(10)]
    assert len(rec) == 1
    _annonce(c, "A", 2, j(15), j(17), CAMILLE)
    assert _sejours(c) == [("ami", j(-40), ["Camille Fabre"]), ("ami", j(15), ["Camille Fabre"])]
    rec2 = [r for r in main.ETAT["base"].recidives(pid) if r["sejour_du"] == j(15)]
    assert len(rec2) == 1 and rec2[0]["id"] == rec[0]["id"]


def test_sejour_ha_d_avant_jamais_touche(monter, monkeypatch):
    """Un séjour posé par HA avant la bascule (reprise silencieuse de Registre) n'est jamais retiré par déduction."""
    from tests.test_recidive import ha
    monkeypatch.setenv("MAISON_JETON", COMMUN)
    c = monter()
    ha(c, {"chambre": "ami", "noms": ["Camille Fabre"], "du": j(30), "jusqu_au": j(32)})
    _annonce(c, "B", 1, j(10), j(12), DOMI)
    assert _sejours(c) == [("ami", j(10), ["Dominique Essai"]), ("ami", j(30), ["Camille Fabre"])]


def test_identifiant_carnet_relie_la_fiche(monter, monkeypatch):
    monkeypatch.setenv("MAISON_JETON", COMMUN)
    c = monter()
    pid = c.post("/api/personnes", json={"nom": "Camille Fabre", "naissance": "1988-07-07"}).json()["id"]
    _annonce(c, "A", 1, j(10), j(12), CAMILLE)
    assert main.ETAT["base"].personne(pid)["carnet_personne_id"] == "p-camille"
    # le nom change dans Registre : la fiche est retrouvée par l'identifiant de carnet
    _annonce(c, "A", 2, j(10), j(12), [{"nom": "Camille F.", "personne_id": "p-camille"}])
    s = main.ETAT["base"].sejours(depuis="0000")[0]
    assert s["invites"][0]["personne_id"] == pid
