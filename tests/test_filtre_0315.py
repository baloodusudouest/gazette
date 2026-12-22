"""0.31.5 : le filtre des sujets interdits ne laisse plus passer en silence quand carnet ou Immich ne répondent pas.

Choix du propriétaire (28/11/2026) :
- sujets interdits illisibles (carnet injoignable sans fiche gardée, liste de carnet absente) : on génère, avec un
  avertissement (en-tête `X-Gazette-Filtre-Incomplet`, bandeau orange à l'écran) ;
- photo dont Immich n'a pas dit qui elle montre : Immich relu au moment de générer ; toujours illisible → refus (503) ;
- contrôle pour tous : la personne, les autres invités du séjour, les proches vus sur les photos ;
- personne inconnue de carnet (404) ou carnet pas réglé : aucun avertissement (rien à lire).
"""
from urllib.parse import unquote

import pytest
from fastapi import HTTPException

from app import main
from app.carnet import Carnet
from app import ollama as O
from tests.test_fiche import CAMILLE_PID, PAUL_PID, _ollama_fixe, _pid, fiche_monter  # noqa: F401
from tests.test_recidive import IMMICH_CAMILLE, _deux_sejours, j, monter  # noqa: F401

ENTETE = main.ENTETE_FILTRE
REPONSE = "1. Selon nos sources, Camille parle aux tomates.\n2. Il se murmure que Camille dort debout."


def _recidive(c):
    pid, r = _deux_sejours(c)
    return pid, int(r["invites"][0]["lien"].rsplit("/", 1)[1])


def _carnet_en_panne():
    """carnet ne répond plus aux fiches ; rien en mémoire ni gardé dans la base."""
    def panne(*a, **k):
        raise ConnectionError("connexion refusée")
    main.ETAT["carnet"]._fiche = panne
    main.ETAT["carnet"]._fiches.clear()
    for ident in (CAMILLE_PID, PAUL_PID):
        main.ETAT["base"].poser_reglage(f"fiche:{ident}", "")


def test_carnet_injoignable_sans_fiche_gardee_avertit(fiche_monter):
    c, faux, _ = fiche_monter()
    faux.pepite(CAMILLE_PID, "interdits", "son ancien patron")
    pid, rid = _recidive(c)
    main.ETAT["ollama"] = O.Ollama("http://pc:11434", lire=_ollama_fixe(REPONSE))
    r = c.post(f"/api/recidives/{rid}/rumeurs", json={})
    assert r.status_code == 200 and ENTETE not in r.headers          # carnet répond : pas d'avertissement
    _carnet_en_panne()
    r = c.post(f"/api/recidives/{rid}/rumeurs", json={})
    assert r.status_code == 200 and r.json()["propositions"]          # on génère quand même (choix du propriétaire)
    msg = unquote(r.headers[ENTETE])
    assert "sujets interdits" in msg and "carnet injoignable" in msg


def test_carnet_injoignable_avec_fiche_gardee_sans_avertissement(fiche_monter):
    c, faux, _ = fiche_monter()
    faux.pepite(CAMILLE_PID, "interdits", "la pétanque")
    pid, rid = _recidive(c)
    main.ETAT["ollama"] = O.Ollama("http://pc:11434", lire=_ollama_fixe(REPONSE))
    assert c.get(f"/api/fiches/{pid}").status_code == 200              # fiche lue une fois : gardée dans la base

    def panne(*a, **k):
        raise ConnectionError("connexion refusée")
    main.ETAT["carnet"]._fiche = panne
    main.ETAT["carnet"]._fiches.clear()
    main.ETAT["ollama"] = O.Ollama("http://pc:11434", lire=_ollama_fixe("1. Camille et la pétanque.\n2. Camille dort debout."))
    r = c.post(f"/api/recidives/{rid}/rumeurs", json={})
    assert r.status_code == 200 and ENTETE not in r.headers
    assert r.json()["propositions"] == ["Camille dort debout."]          # la fiche gardée filtre toujours


def test_liste_de_carnet_absente_avertit(fiche_monter):
    c, faux, _ = fiche_monter()
    pid, rid = _recidive(c)
    carnet = main.ETAT["carnet"]

    def panne(url, jeton):
        raise ConnectionError("connexion refusée")
    carnet._lire = panne
    carnet._liste = None
    carnet.base.poser_reglage("carnet_liste", "")
    assert carnet.personnes(forcer=True) == []
    main.ETAT["ollama"] = O.Ollama("http://pc:11434", lire=_ollama_fixe(REPONSE))
    r = c.post(f"/api/recidives/{rid}/rumeurs", json={})
    assert r.status_code == 200 and "liste de carnet illisible" in unquote(r.headers[ENTETE])


def test_personne_inconnue_de_carnet_sans_avertissement(fiche_monter):
    c, faux, _ = fiche_monter()
    pid = _pid(c, "Inconnu Total")
    p = main.ETAT["base"].personne(pid)
    manques: list[str] = []
    jeton = main._MANQUES.set(manques)
    try:
        assert main._interdits_du_numero(p) == []
        assert main._interdits_carnet("pm-inconnu99") == []               # 404 de carnet : rien à lire
    finally:
        main._MANQUES.reset(jeton)
    assert manques == []


def test_carnet_pas_regle_sans_avertissement(monter):
    c = monter()
    main.ETAT["carnet"] = Carnet("", "", main.ETAT["base"])          # GAZETTE_CARNET_URL vide
    assert not main.ETAT["carnet"].actif
    pid, rid = _recidive(c)
    main.ETAT["ollama"] = O.Ollama("http://pc:11434", lire=_ollama_fixe(REPONSE))
    r = c.post(f"/api/recidives/{rid}/rumeurs", json={})
    assert r.status_code == 200 and ENTETE not in r.headers


class _ImmichContexte:
    """Immich simulé pour `_relire_contexte` : rend les contextes de la liste, l'un après l'autre."""
    def __init__(self, *reponses):
        self.reponses = list(reponses)
        self.appels = []

    def contexte(self, asset, sauf=""):
        self.appels.append(asset)
        return self.reponses.pop(0)


def test_photo_incomplete_relue_puis_filtree(fiche_monter):
    c, faux, _ = fiche_monter()
    liste = [dict(x) for x in main.ETAT["carnet"].personnes()]
    for x in liste:
        if x.get("personne_id") == PAUL_PID:
            x["immich_id"] = "pppppppp-0001"
    main.ETAT["carnet"]._lire = lambda url, jeton: liste
    main.ETAT["carnet"].personnes(forcer=True)
    faux.pepite(PAUL_PID, "interdits", "la pétanque")
    p = main.ETAT["base"].personne(_pid(c))
    main.ETAT["immich"] = _ImmichContexte({"albums": [], "personnes": ["Paul"], "ids": ["pppppppp-0001"],
                                            "tous": [], "sur_photo": ["Paul"]})
    photo = {"id": "aaaaaaaa-0001", "contexte": {"albums": [], "personnes": [], "ids": [], "incomplet": True}}
    ed = {"sejour_du": j(10), "immich_id": IMMICH_CAMILLE, "photos": [photo]}
    assert main._interdits_du_numero(p, ed) == ["la pétanque"]          # Immich relu : Paul retrouvé, son interdit
    assert main.ETAT["immich"].appels == ["aaaaaaaa-0001"] and "incomplet" not in photo["contexte"]


def test_photo_incomplete_immich_toujours_muet_refus(fiche_monter):
    c, faux, _ = fiche_monter()
    p = main.ETAT["base"].personne(_pid(c))
    main.ETAT["immich"] = _ImmichContexte({"albums": [], "personnes": [], "ids": [], "incomplet": True})
    ed = {"sejour_du": j(10), "immich_id": IMMICH_CAMILLE,
          "photos": [{"id": "aaaaaaaa-0001", "contexte": {"personnes": [], "ids": [], "incomplet": True}}]}
    with pytest.raises(HTTPException) as ex:
        main._interdits_du_numero(p, ed)
    assert ex.value.status_code == 503 and "person.read" in ex.value.detail
    # une photo retirée du numéro ne bloque pas
    ed["photos"][0]["retiree"] = True
    assert main._interdits_du_numero(p, ed) == []
