"""Contrat 4 (socle 0.12.0) : GET /api/maison/a-traiter, les nombres de l'écran « À traiter » lus par l'Anneau.
Personnes et dates inventées."""
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient

from app import main
from app.config import Config

MDP = "mot-de-passe-de-test"
JETON = "jeton-ha-de-test"
COMMUN = "jeton-commun-de-test"
CLE = "cle-anneau-de-test"
IDS = {"fiches", "dates", "anniversaires", "recidives", "eurovisions", "eurovision-versions", "relire", "scandales",
       "sans-scandale", "erreurs", "donnees"}


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("MAISON_JETON", COMMUN)
    monkeypatch.setenv("ANNEAU_CLE", CLE)
    main.ETAT.clear()
    main.ETAT["cfg"] = Config(password=MDP, data=tmp_path, static=tmp_path / "static", attente_connexion=False,
                              sources_actives=False, synchrone=True, jeton_ha=JETON)
    with TestClient(main.app) as c:
        yield c
    main.ETAT.clear()


def connecter(c):
    assert c.post("/api/connexion", json={"mot_de_passe": MDP}).status_code == 200


def annoncer(c, noms):
    du = date.today() + timedelta(days=10)
    r = c.post("/ha/sejour", json={"chambre": "ami", "noms": noms, "du": du.isoformat(),
                                   "jusqu_au": (du + timedelta(days=2)).isoformat()},
               headers={"Authorization": f"Bearer {JETON}"})
    assert r.status_code == 200


def par_id(corps):
    return {t["id"]: t for t in corps["tuiles"]}


def test_acces_session_ou_cle_anneau_seulement(client):
    assert client.get("/api/maison/a-traiter").status_code == 401
    assert client.get("/api/maison/a-traiter", headers={"Authorization": f"Bearer {COMMUN}"}).status_code == 401
    assert client.get("/api/maison/a-traiter", headers={"Authorization": "Bearer faux"}).status_code == 401
    r = client.get("/api/maison/a-traiter", headers={"Authorization": f"Bearer {CLE}"})
    assert r.status_code == 200
    assert r.json()["contrat"] == 1 and r.json()["lien"] == "#/a-traiter"
    connecter(client)                                         # la session de l'appli ouvre aussi
    assert client.get("/api/maison/a-traiter").status_code == 200


def test_ids_et_nombres_egaux_a_l_ecran(client):
    connecter(client)
    annoncer(client, ["Dominique Inconnu", "Sacha Exemple"])
    ecran = client.get("/api/a-traiter").json()
    assert len(ecran["fiches"]) == 2
    d = client.get("/api/maison/a-traiter", headers={"Authorization": f"Bearer {CLE}"}).json()
    t = par_id(d)
    assert set(t) == IDS
    for i, cle in [(i, c) for i, c, _ in main.TUILES_A_TRAITER]:
        assert t[i]["nombre"] == len(ecran[cle]), i
        assert t[i]["lien"] == f"#/a-traiter?tuile={i}"
    assert t["fiches"]["nom"] == "Invités sans fiche" and t["fiches"]["nombre"] == 2
    assert d["total"] == ecran["total"]
    assert "Dominique" not in str(d) and "Sacha" not in str(d)          # libellés génériques, jamais un nom


def test_un_geste_change_le_nombre_a_la_lecture_suivante(client):
    connecter(client)
    annoncer(client, ["Dominique Inconnu", "Sacha Exemple"])
    cle = {"Authorization": f"Bearer {CLE}"}
    assert par_id(client.get("/api/maison/a-traiter", headers=cle).json())["fiches"]["nombre"] == 2
    # « Pas de livret » (ignorer) : l'Anneau ne doit pas garder l'ancien nombre pendant 60 s
    assert client.post("/api/a-traiter/ignorer", json={"sorte": "fiche", "cle": "Sacha Exemple"}).status_code == 200
    assert par_id(client.get("/api/maison/a-traiter", headers=cle).json())["fiches"]["nombre"] == 1
    # créer la fiche manquante (POST /api/personnes) : le nombre retombe
    client.post("/api/personnes", json={"nom": "Dominique Inconnu", "naissance": "1970-07-15"})
    assert par_id(client.get("/api/maison/a-traiter", headers=cle).json())["fiches"]["nombre"] == 0


def test_geste_refuse_n_oublie_pas(client):
    connecter(client)
    annoncer(client, ["Dominique Inconnu"])
    cle = {"Authorization": f"Bearer {CLE}"}
    assert par_id(client.get("/api/maison/a-traiter", headers=cle).json())["fiches"]["nombre"] == 1
    avant = main.A_TRAITER._quand
    assert client.post("/api/a-traiter/ignorer", json={"sorte": "inconnue", "cle": "x"}).status_code == 422
    assert main.A_TRAITER._quand == avant


def test_methode_autre_que_get_refusee(client):
    r = client.post("/api/maison/a-traiter", headers={"Authorization": f"Bearer {CLE}"})
    assert r.status_code == 405
