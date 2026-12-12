"""0.34 : Registre 0.7 — séjours `repris` (aucun effet de bord, seulement un lien avec les journaux approuvés) et `test`
(hors du compte du numéro), capacités de /health, numéro du prochain journal choisi (GET/PUT), journaux parus.
Faux Registre d'après le contrat § 1 à 4 ; personnes inventées."""
from __future__ import annotations

import pytest

from app import main
from tests.test_recidive import IMMICH_CAMILLE, ha, j, monter  # noqa: F401  (fixture)

COMMUN = "jeton-commun-de-test"
H = {"Authorization": f"Bearer {COMMUN}"}
CAMILLE = [{"nom": "Camille Fabre", "personne_id": "p-camille"}]
INCONNU = [{"nom": "Nouvel Inconnu", "personne_id": "p-inconnu"}]


@pytest.fixture(autouse=True)
def _jeton(monkeypatch):
    monkeypatch.setenv("MAISON_JETON", COMMUN)


def annonce(c, rid, version, arrivee, depart, invites=CAMILLE, etat="reserve", chambre="ami", **drapeaux):
    corps = {"id": rid, "version": version, "chambre": chambre, "lit": 1, "arrivee": arrivee, "depart": depart,
             "etat": etat, "invites": invites, "arrivee_detectee": None, "album": "", "chambre_nom": "Chambre ami",
             "repris": False, "test": False, **drapeaux}
    return c.put(f"/registre/sejours/{rid}", headers=H, json=corps)


def fiche(c):
    return c.post("/api/personnes", json={"nom": "Camille Fabre", "naissance": "1988-07-07"}).json()["id"]


def recidive_de(pid, du):
    return main.ETAT["base"].recidive_de(pid, du)


def prochain(c, cid="p-camille"):
    r = c.get(f"/registre/personnes/{cid}/prochain", headers=H)
    assert r.status_code == 200
    return r.json()


# ---------------------------------------------------------------- capacités

def test_health_annonce_les_capacites(monter):
    c = monter()
    assert c.get("/health").json()["capacites"] == ["repris", "test"]


# ---------------------------------------------------------------- repris

def test_repris_sans_fiche_ni_journal_ni_decalage(monter):
    c = monter()
    pid = fiche(c)
    annonce(c, "P", 1, j(-40), j(-38), etat="termine")
    annonce(c, "A", 1, j(10), j(12))
    base = main.ETAT["base"]
    assert recidive_de(pid, j(10))["numero"] == 2
    avant = (len(base.personnes()), len(base.recidives()), len(base.journal(1000)), base.sejours(depuis="0000"),
             base.personne(pid)["sejours_avant"], base.personne(pid)["dernier_avant"])
    # un ancien séjour de Camille, et un séjour d'une inconnue sans fiche : rien ne se crée, rien ne bouge
    r = annonce(c, "R1", 1, j(-400), j(-398), etat="termine", repris=True)
    assert r.status_code == 200 and r.json()["version_recue"] == 1
    assert annonce(c, "R2", 1, j(-300), j(-298), INCONNU, etat="termine", repris=True).json()["version_recue"] == 1
    assert annonce(c, "R3", 1, j(30), j(32), INCONNU, repris=True).status_code == 200      # même à venir : rien
    apres = (len(base.personnes()), len(base.recidives()), len(base.journal(1000)), base.sejours(depuis="0000"),
             base.personne(pid)["sejours_avant"], base.personne(pid)["dernier_avant"])
    assert apres == avant
    assert recidive_de(pid, j(-400)) is None and recidive_de(pid, j(10))["numero"] == 2   # aucun décalage de numéro
    assert base.registre_sejour("R1")["repris"] == 1 and base.registre_sejour("R3")["etat"] == "reserve"
    # un nouveau séjour normal garde le numéro d'avant (le séjour repris n'a rien compté)
    annonce(c, "B", 1, j(30), j(32))
    assert recidive_de(pid, j(30))["numero"] == 3


def test_repris_n_entre_pas_dans_le_sejour_d_un_autre_lit(monter):
    """Un lit repris de la même chambre et des mêmes dates n'ajoute pas son invité au séjour de Gazette."""
    c = monter()
    fiche(c)
    annonce(c, "A", 1, j(10), j(12))
    annonce(c, "R", 1, j(10), j(12), INCONNU, repris=True)
    annonce(c, "A", 2, j(10), j(12))                       # le groupe est recalculé : le repris n'en fait pas partie
    assert [s["invites"][0]["nom"] for s in main.ETAT["base"].sejours(depuis="0000")] == ["Camille Fabre"]
    assert len(main.ETAT["base"].sejours(depuis="0000")[0]["invites"]) == 1


def test_repris_annule_ne_fait_aucun_menage_de_fiche(monter):
    """Un séjour repris annulé ne supprime jamais une fiche ni une Gazette ; il n'a jamais rien créé (0.34.1 : seule
    exception, les éditions de La Récidive pas approuvées du même séjour, voir test_registre_0341)."""
    c = monter()
    pid = fiche(c)
    annonce(c, "P", 1, j(-40), j(-38), etat="termine")
    annonce(c, "R", 1, j(-400), j(-398), repris=True)
    annonce(c, "R", 2, j(-400), j(-398), etat="annule", repris=True)
    assert main.ETAT["base"].personne(pid) is not None
    assert main.ETAT["base"].sejours(depuis="0000")[0]["du"] == j(-40)


def test_repris_relie_aux_numeros_approuves(monter):
    c = monter()
    pid = fiche(c)
    ha(c, {"chambre": "ami", "noms": ["Camille Fabre"], "du": j(-40), "jusqu_au": j(-37)})   # HA : fin exclusive
    r = ha(c, {"chambre": "ami", "noms": ["Camille Fabre"], "du": j(10), "jusqu_au": j(12)}).json()
    rid = int(r["invites"][0]["lien"].rsplit("/", 1)[1])
    assert c.post(f"/api/recidives/{rid}/approuver").status_code == 200
    assert c.get("/registre/personnes/p-camille/journaux", headers=H).json() == []     # fiche pas encore reliée à carnet
    # dates différentes de plus d'un jour : pas relié (la fiche est retrouvée par le nom du séjour repris, sans rien écrire)
    annonce(c, "X", 1, j(10), j(15), repris=True)
    assert main.ETAT["base"].recidive(rid)["registre_id"] == ""
    assert main.ETAT["base"].personne(pid)["carnet_personne_id"] == ""
    assert c.get("/registre/personnes/p-camille/journaux", headers=H).json()[0]["sejour_id"] == ""
    # même arrivée, départ à un jour près (HA exclusif, Registre inclusif) : relié
    annonce(c, "Y", 1, j(10), j(11), repris=True)
    assert main.ETAT["base"].recidive(rid)["registre_id"] == "Y"
    liste = c.get("/registre/personnes/p-camille/journaux", headers=H).json()
    assert liste == [{"cle": f"recidive-{rid}", "journal": "recidive", "numero": 2, "sejour_id": "Y",
                      "approuve_le": liste[0]["approuve_le"], "pdf": f"/registre/journaux/recidive-{rid}.pdf"}]
    assert liste[0]["approuve_le"]
    # GET /registre/sejours/{id}/journal répond pour un séjour repris
    r = c.get("/registre/sejours/Y/journal", headers=H)
    assert r.status_code == 200
    assert r.json()["invites"] == [{"nom": "Camille Fabre", "journal": "recidive", "numero": 2, "etat": "approuve", "pdf": True}]
    # un séjour repris sans journal : « aucun », jamais une Gazette inventée
    annonce(c, "Z", 1, j(-400), j(-398), repris=True, etat="termine")
    z = c.get("/registre/sejours/Z/journal", headers=H).json()["invites"][0]
    assert z["journal"] is None and z["pdf"] is False
    assert c.get("/registre/sejours/inconnu/journal", headers=H).status_code == 404


def test_repris_relie_la_gazette_approuvee(monter):
    c = monter()
    pid = fiche(c)
    ha(c, {"chambre": "ami", "noms": ["Camille Fabre"], "du": j(-40), "jusqu_au": j(-38)})
    main.ETAT["base"].maj_livret(pid, etat="approuve", approuve_le="2026-10-01T10:00:00")
    annonce(c, "G", 1, j(-40), j(-38), etat="termine", repris=True)
    assert main.ETAT["base"].livret(pid)["registre_id"] == "G"
    liste = c.get("/registre/personnes/p-camille/journaux", headers=H).json()
    assert [(x["cle"], x["journal"], x["numero"], x["sejour_id"]) for x in liste] == [(f"gazette-{pid}", "gazette", None, "G")]
    assert c.get("/registre/sejours/G/journal", headers=H).json()["invites"][0]["journal"] == "gazette"


def test_rejouee_sans_effet(monter):
    c = monter()
    pid = fiche(c)
    annonce(c, "P", 1, j(-40), j(-38), etat="termine")
    annonce(c, "A", 1, j(10), j(12))
    base = main.ETAT["base"]
    annonce(c, "R", 1, j(-400), j(-398), etat="termine", repris=True)
    annonce(c, "T", 2, j(-20), j(-18), etat="termine", test=True)
    avant = (len(base.recidives()), len(base.journal(1000)), base.sejours(depuis="0000"), recidive_de(pid, j(10))["numero"])
    for rid, v, kw in (("R", 1, {"repris": True}), ("T", 2, {"test": True}), ("T", 1, {}), ("A", 1, {})):
        r = annonce(c, rid, v, j(10), j(12), **kw)
        assert r.status_code == 200 and r.json()["version_recue"] == base.registre_sejour(rid)["version"]
    assert (len(base.recidives()), len(base.journal(1000)), base.sejours(depuis="0000"),
            recidive_de(pid, j(10))["numero"]) == avant
    assert base.registre_sejour("R")["arrivee"] == j(-400)          # la version rejouée n'a rien réécrit


# ---------------------------------------------------------------- test

def test_test_fait_baisser_le_numero(monter):
    c = monter()
    pid = fiche(c)
    base = main.ETAT["base"]
    annonce(c, "P", 1, j(-40), j(-38), etat="termine")
    annonce(c, "T", 1, j(-20), j(-18), etat="termine", test=True)         # séjour de test : aucun journal pour lui
    annonce(c, "A", 1, j(10), j(12))
    assert recidive_de(pid, j(-20)) is None
    assert recidive_de(pid, j(10))["numero"] == 2                         # le test n'a pas compté
    journaux_avant = len(base.recidives())
    # le séjour de test devient un vrai séjour : il compte, A passe au N° 3
    annonce(c, "T", 2, j(-20), j(-18), etat="termine", test=False)
    assert recidive_de(pid, j(-20))["numero"] == 2 and recidive_de(pid, j(10))["numero"] == 3
    # et inversement : A redescend au N° 2 ; l'édition de T pas approuvée est supprimée (0.34.1), une approuvée resterait
    annonce(c, "T", 3, j(-20), j(-18), etat="termine", test=True)
    assert recidive_de(pid, j(10))["numero"] == 2
    assert recidive_de(pid, j(-20)) is None and len(base.recidives()) == journaux_avant
    assert base.personne(pid) is not None and len(base.sejours(depuis="0000")) == 3          # séjours et fiche gardés
    # le séjour de test n'a ni Gazette ni numéro dans la réponse de lecture
    t = c.get("/registre/sejours/T/journal", headers=H).json()["invites"][0]
    assert t["journal"] == "recidive" or t["journal"] is None              # jamais une Gazette inventée
    assert prochain(c) == {"journal": "recidive", "numero": 2, "force": False}


def test_test_sans_fiche_ne_cree_rien(monter):
    c = monter()
    base = main.ETAT["base"]
    annonce(c, "T", 1, j(5), j(7), INCONNU, test=True)
    assert base.personnes() == [] and base.recidives() == []
    assert [s["invites"][0]["test"] for s in base.sejours(depuis="0000")] == [1]


# ---------------------------------------------------------------- numéro choisi

def put(c, corps, cid="p-camille"):
    return c.put(f"/registre/personnes/{cid}/prochain", headers=H, json=corps)


def test_numero_choisi_utilise_puis_retire_apres_parution(monter):
    c = monter()
    pid = fiche(c)
    annonce(c, "P", 1, j(-40), j(-38), etat="termine")
    annonce(c, "A", 1, j(10), j(12))
    assert prochain(c) == {"journal": "recidive", "numero": 2, "force": False}
    # le choix (un numéro annoncé à tort : ici, on choisit 5)
    assert put(c, {"journal": "recidive", "numero": 5}).json() == {"journal": "recidive", "numero": 5, "force": True}
    assert prochain(c) == {"journal": "recidive", "numero": 5, "force": True}
    ed = recidive_de(pid, j(10))
    assert ed["numero"] == 5                                              # utilisé pour la préparation du prochain journal
    rid = ed["id"]
    assert c.get(f"/api/recidives/{rid}").json()["edition"]["numero"] == 5
    # approuvé : le choix est retiré ; le compte normal repart du numéro paru
    assert c.post(f"/api/recidives/{rid}/approuver").status_code == 200
    assert prochain(c)["force"] is False
    assert main.ETAT["base"].choix("p-camille") is None
    annonce(c, "B", 1, j(30), j(32))
    assert recidive_de(pid, j(30))["numero"] == 6
    assert recidive_de(pid, j(10))["numero"] == 5                         # le paru ne bouge pas
    assert prochain(c) == {"journal": "recidive", "numero": 6, "force": False}
    # le numéro choisi ne change pas la correction de l'édition (2..99)
    assert c.put(f"/api/recidives/{recidive_de(pid, j(30))['id']}", json={"numero_main": 1}).status_code == 422


def test_numero_choisi_gazette_et_retrait(monter):
    c = monter()
    pid = fiche(c)
    annonce(c, "P", 1, j(-40), j(-38), etat="termine")
    annonce(c, "A", 1, j(10), j(12))
    assert recidive_de(pid, j(10))["numero"] == 2
    assert put(c, {"journal": "gazette"}).json() == {"journal": "gazette", "numero": None, "force": True}
    assert recidive_de(pid, j(10)) is None                                # pas encore approuvée : retirée (Gazette)
    assert put(c, {"journal": None}).json() == {"journal": "recidive", "numero": 2, "force": False}
    assert recidive_de(pid, j(10))["numero"] == 2
    assert main.ETAT["base"].choix("p-camille") is None


def test_numero_choisi_bornes_et_personne_inconnue(monter):
    c = monter()
    for corps in ({"journal": "recidive", "numero": 1}, {"journal": "recidive", "numero": 100},
                  {"journal": "recidive"}, {"journal": "recidive", "numero": "5"}, {"journal": "recidive", "numero": True},
                  {"journal": "autre"}, {}):
        assert put(c, corps).status_code == 422, corps
    assert put(c, {"journal": "recidive", "numero": 2}).status_code == 200
    assert put(c, {"journal": "recidive", "numero": 99}).json()["numero"] == 99
    # personne que Gazette ne connaît pas : le choix attend, aucune fiche n'est créée
    assert prochain(c, "p-inconnu") == {"journal": "gazette", "numero": None, "force": False}
    assert put(c, {"journal": "recidive", "numero": 7}, "p-inconnu").json() == {"journal": "recidive", "numero": 7, "force": True}
    assert main.ETAT["base"].personnes() == []
    assert c.get("/registre/personnes/p-inconnu/journaux", headers=H).json() == []


# ---------------------------------------------------------------- journaux parus, porte

def test_journaux_et_pdf_seulement_approuves(monter):
    c = monter()
    pid = fiche(c)
    annonce(c, "P", 1, j(-40), j(-38), etat="termine")
    annonce(c, "A", 1, j(10), j(12))
    rid = recidive_de(pid, j(10))["id"]
    assert c.get("/registre/personnes/p-camille/journaux", headers=H).json() == []         # rien d'approuvé
    assert c.get(f"/registre/journaux/recidive-{rid}.pdf", headers=H).status_code == 404
    assert c.post(f"/api/recidives/{rid}/approuver").status_code == 200
    [x] = c.get("/registre/personnes/p-camille/journaux", headers=H).json()
    assert x["cle"] == f"recidive-{rid}" and x["sejour_id"] == "A" and x["numero"] == 2 and x["journal"] == "recidive"
    assert c.get(x["pdf"], headers=H).status_code in (200, 503)                            # 503 : pas de Chromium ici
    for cle in ("recidive-9999", "gazette-9999", "n-importe-quoi", "recidive-x"):
        assert c.get(f"/registre/journaux/{cle}.pdf", headers=H).status_code == 404


ROUTES = [("GET", "/registre/personnes/p-camille/prochain", None),
          ("PUT", "/registre/personnes/p-camille/prochain", {"journal": None}),
          ("GET", "/registre/personnes/p-camille/journaux", None),
          ("GET", "/registre/journaux/recidive-1.pdf", None),
          ("PUT", "/registre/sejours/A", {"id": "A", "version": 1})]


def test_jeton_commun_exige_et_jeton_vide_ferme_la_porte(monter, monkeypatch):
    c = monter()
    for methode, chemin, corps in ROUTES:           # jeton absent ou faux : refusé
        assert c.request(methode, chemin, json=corps).status_code == 401, chemin
        assert c.request(methode, chemin, json=corps, headers={"Authorization": "Bearer faux"}).status_code == 401, chemin
    monkeypatch.setenv("MAISON_JETON", "")          # jeton vide : la porte est fermée, même avec « Bearer » vide
    for methode, chemin, corps in ROUTES:
        for h in ({}, {"Authorization": "Bearer "}, {"Authorization": f"Bearer {COMMUN}"}):
            r = c.request(methode, chemin, json=corps, headers=h)
            assert r.status_code in (401, 404, 503), (chemin, h, r.status_code)


def test_choisir_gazette_deja_approuvee_refuse_409(monter):
    c = monter()
    pid = fiche(c)
    annonce(c, "P", 1, j(-40), j(-38), etat="termine")
    main.ETAT["base"].maj_livret(pid, etat="approuve", approuve_le="2026-10-01T10:00:00")
    r = put(c, {"journal": "gazette"})
    assert r.status_code == 409 and "déjà approuvée" in r.json()["detail"]
    assert main.ETAT["base"].choix("p-camille") is None
    p = main.ETAT["base"].personne(pid)
    assert p["pivot_du"] == "" and p["pivot_numero"] == 0                       # aucun pivot posé
    assert put(c, {"journal": "recidive", "numero": 3}).status_code == 200     # un numéro reste possible


def test_choix_n_ecrit_jamais_l_identifiant_sur_une_fiche_trouvee_par_le_nom(monter):
    """Homonymes : la fiche « Camille Fabre » n'est pas liée à p-camille ; le choix attend sans toucher aux fiches."""
    c = monter()
    pid = fiche(c)                                                   # fiche sans identifiant carnet
    autre = main.ETAT["base"].creer_personne("Camille Fabre", "Camille", "1990-01-01")   # un homonyme
    annonce(c, "R", 1, j(-400), j(-398), etat="termine", repris=True)  # Registre connaît p-camille, sans lien de fiche
    r = put(c, {"journal": "recidive", "numero": 6})
    assert r.status_code == 200 and r.json() == {"journal": "recidive", "numero": 6, "force": True}
    base = main.ETAT["base"]
    assert base.personne(pid)["carnet_personne_id"] == "" and base.personne(autre)["carnet_personne_id"] == ""
    assert base.choix("p-camille")["numero"] == 6
    assert put(c, {"journal": None}).json()["force"] is False
