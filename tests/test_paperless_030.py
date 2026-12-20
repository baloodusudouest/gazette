"""0.30 : les numéros approuvés sont rangés dans Paperless (compte « gazette »), retrouvés par leur titre, jamais en
double. Faux Paperless du socle (formes relevées par la sonde du 21/11/2026), personnes inventées."""
import time
from dataclasses import replace

import pytest
from fastapi.testclient import TestClient

from app import main, rendu, publication
from app.config import Config
from tests.faux_paperless import FauxPaperless
from tests.test_recidive import JETON, MDP, _carnet, _deux_sejours, _faux_immich, _photos_camille, ha, j  # noqa: F401


@pytest.fixture
def faux():
    f = FauxPaperless(delai_traitement=1)
    f.compte("jeton-gazette", 3).compte("jeton-julien", 2)
    return f


@pytest.fixture
def appli(tmp_path, faux, monkeypatch):
    # Un PDF différent à chaque rendu (socle 0.16.0 : un fichier de même empreinte déjà rangé n'est jamais renvoyé ;
    # un renvoi voulu l'est « après correction », donc avec un autre PDF).
    rendus = iter(range(1, 10**6))
    monkeypatch.setattr(rendu, "pdf", lambda doc, mode: (b"%PDF-1.4 " + str(next(rendus)).encode(), []))

    def faire(jeton="jeton-gazette", lecture_seule=False):
        main.ETAT.clear()
        main.SERVICES._dernier.clear()           # le registre garde le dernier essai : remis à vide
        main.ETAT["cfg"] = Config(password=MDP, data=tmp_path, static=tmp_path / "static", attente_connexion=False,
                                  sources_actives=False, synchrone=True, jeton_ha=JETON, carnet_url="http://carnet",
                                  carnet_jeton="jeton", paperless_url="http://paperless:8000", paperless_jeton=jeton,
                                  lecture_seule=lecture_seule)
        main.ETAT["carnet_lire"] = _carnet("femme")
        main.ETAT["immich_lire"] = _faux_immich(_photos_camille(), True)
        main.ETAT["paperless_transport"] = faux.transport
        main.ETAT["paperless_dormir"] = lambda s: None
        c = TestClient(main.app)
        c.__enter__()
        b = main.ETAT["base"]
        publication.enregistrer(b, {**publication.charger(b), "signature": "Les hôtes de test", "chez": "à Testville"})
        assert c.post("/api/connexion", json={"mot_de_passe": MDP}).status_code == 200
        return c
    yield faire
    main.ETAT.clear()


def _titres(faux):
    return sorted(d["title"] for d in faux.documents.values())


def test_recidive_approuvee_rangee(appli, faux):
    c = appli()
    pid, r = _deux_sejours(c)
    rid = int(r["invites"][0]["lien"].rsplit("/", 1)[1])
    rep = c.post(f"/api/recidives/{rid}/approuver").json()
    assert rep["paperless"] == "rangé dans Paperless"
    doc = next(iter(faux.documents.values()))
    assert doc["title"] == f"La Récidive n° 2 — Camille Fabre — séjour du {j(10)[8:10]}/{j(10)[5:7]}/{j(10)[:4]}"
    assert doc["owner"] == 3 and doc["created"] == j(10)
    assert {faux.tags[t]["name"] for t in doc["tags"]} == {"La Récidive", "Camille Fabre"}   # 0.31.1 : le journal aussi
    assert faux.types[doc["document_type"]]["name"] == "Journal maison"
    assert faux.tags[doc["tags"][0]]["matching_algorithm"] == 0
    # deuxième approbation (après correction) : rien ne repart
    c.post(f"/api/recidives/{rid}/approuver")
    assert faux.envois == 1


def test_anciens_numeros_une_fois(appli, faux):
    c = appli()
    pid, r = _deux_sejours(c)
    main.ETAT["base"].maj_livret(pid, etat="approuve", approuve_le="2026-01-01")
    assert c.get("/api/paperless").json()["anciens"] == 1
    assert c.post("/api/paperless/anciens").json() == {"mis_en_file": 1}
    assert _titres(faux) == [f"Gazette — Camille Fabre — {j(-40)[8:10]}/{j(-40)[5:7]}/{j(-40)[:4]}"]
    assert c.post("/api/paperless/anciens").json() == {"mis_en_file": 0}
    assert faux.envois == 1
    etat = c.get("/api/paperless").json()
    assert etat["relie"] and etat["anciens"] == 0 and etat["elements"][0]["etat"] == "range"


def test_essai_jamais_range(appli, faux):
    c = appli()
    pid, _ = _deux_sejours(c)
    lien = c.post("/api/essais", json={"personne_id": pid, "journal": "recidive"}).json()["lien"]
    rid = int(lien.rsplit("/", 1)[1])
    assert c.post(f"/api/recidives/{rid}/approuver").json().get("paperless") is None
    assert c.post("/api/paperless/anciens").json() == {"mis_en_file": 0}
    assert faux.envois == 0


def test_renvoi_voulu_autre_titre(appli, faux, monkeypatch):
    monkeypatch.setattr(main, "DELAI_RENVOI_S", 0)          # sans le délai de 0.31.3 : part tout de suite
    c = appli()
    pid, r = _deux_sejours(c)
    rid = int(r["invites"][0]["lien"].rsplit("/", 1)[1])
    c.post(f"/api/recidives/{rid}/approuver")
    assert c.post(f"/api/paperless/recidive-{rid}/renvoyer").json()["ok"]
    titres = _titres(faux)
    assert len(titres) == 2 and any("(renvoi du " in t for t in titres)


def test_archives_portent_l_etat(appli, faux):
    c = appli()
    pid, _ = _deux_sejours(c)
    main.ETAT["base"].maj_livret(pid, etat="approuve", approuve_le="2026-01-01")
    c.post("/api/paperless/anciens")
    a = c.get("/api/archives").json()
    assert a["paperless_relie"] and a["archives"][0]["paperless"] == "range"


def test_pas_relie_rien_ne_part(appli, faux):
    c = appli(jeton="")
    pid, r = _deux_sejours(c)
    rid = int(r["invites"][0]["lien"].rsplit("/", 1)[1])
    assert c.post(f"/api/recidives/{rid}/approuver").json()["paperless"] == "Paperless pas relié"
    assert c.post("/api/paperless/anciens").status_code == 409
    fiche = next(s for s in c.get("/api/maison/services").json()["services"] if s["id"] == "paperless")
    assert fiche["etat"] == "pas_relie" and fiche["reglage"] == "GAZETTE_PAPERLESS_JETON"
    assert faux.envois == 0


def test_lecture_seule_rien_ne_part(appli, faux):
    c = appli(lecture_seule=True)
    pid, _ = _deux_sejours(c)
    main.ETAT["base"].maj_livret(pid, etat="approuve", approuve_le="2026-01-01")
    assert c.post("/api/paperless/anciens").status_code in (403, 409, 423)
    assert faux.envois == 0


def test_fiche_connexion(appli, faux):
    c = appli()
    fiche = c.post("/api/maison/services/paperless/verifier").json()
    assert fiche["etat"] == "repond" and "3.5.1" in fiche["detail"]


def test_jeton_refuse_note_sur_la_fiche(appli, faux):
    c = appli(jeton="jeton-inconnu")
    fiche = c.post("/api/maison/services/paperless/verifier").json()
    assert fiche["etat"] == "ne_repond_pas" and "401" in fiche["detail"]


def test_homonyme_dans_carnet_annee_ajoutee(appli, faux):
    c = appli()
    main.ETAT["carnet"].chercher = lambda nom: [{"nom": nom}, {"nom": nom}]
    assert main.etiquette_personne({"nom": "Camille Fabre", "naissance": "1988-07-07"}) == "Camille Fabre (1988)"
    main.ETAT["carnet"].chercher = lambda nom: [{"nom": nom}]
    assert main.etiquette_personne({"nom": "Camille Fabre", "naissance": "1988-07-07"}) == "Camille Fabre"


def test_etiquette_du_journal_posee_aux_numeros_deja_ranges(appli, faux):
    """0.31.1 : les numéros rangés avant l'étiquette du journal la reçoivent une fois (édition groupée « add_tag »)."""
    import json as _json
    c = appli()
    groupes = []
    origine = faux.transport

    def transport(methode, url, entetes, donnees, delai):
        if url.endswith("/api/documents/bulk_edit/") and methode == "POST":
            corps = _json.loads(donnees)
            groupes.append(corps)
            for d in corps["documents"]:
                faux.documents[d]["tags"].append(corps["parameters"]["tag"])
            return 200, {"Content-Type": "application/json"}, b'{"result": "OK"}'
        return origine(methode, url, entetes, donnees, delai)
    main.ETAT["paperless"].transport = transport
    perso = faux.ajouter_tag("Camille Fabre", proprietaire=3)
    doc = faux.ajouter_document("Gazette — Camille Fabre — 01/01/2026", proprietaire=3, tags=(perso,))
    f = main.ETAT["paperless_file"]
    f.ajouter(cle="gazette-99", source="gazette:99", titre="Gazette — Camille Fabre — 01/01/2026",
              type_nom="Journal maison", etiquettes=["Camille Fabre"])
    f._modifier("gazette-99", etat="range", document_id=doc)
    main.tour_paperless()
    assert len(groupes) == 1 and groupes[0]["method"] == "add_tag" and groupes[0]["documents"] == [doc]
    assert {faux.tags[t]["name"] for t in faux.documents[doc]["tags"]} == {"Gazette", "Camille Fabre"}
    main.tour_paperless()
    assert len(groupes) == 1                                                          # une fois seulement


def test_annuler_un_envoi_en_file_et_un_seul_renvoi(appli, faux, monkeypatch):
    monkeypatch.setattr(main, "DELAI_RENVOI_S", 0)
    """0.31.2 : un envoi pas encore parti s'annule ; un deuxième renvoi du même numéro est refusé tant que le premier
    est en file (deux touchers créaient deux documents)."""
    c = appli()
    pid, r = _deux_sejours(c)
    main.ETAT["base"].maj_livret(pid, etat="approuve", approuve_le="2026-01-01")
    c.post("/api/paperless/anciens")
    cle = f"gazette-{pid}"
    assert main.ETAT["paperless_file"].element(cle)["etat"] == "range"
    main.ETAT["cfg"] = replace(main.ETAT["cfg"], synchrone=False)
    monkeypatch.setattr(main, "_relancer_paperless", lambda: None)   # le tour ne passe pas : le renvoi reste en file
    r1 = c.post(f"/api/paperless/{cle}/renvoyer")
    assert r1.status_code == 200
    r2 = c.post(f"/api/paperless/{cle}/renvoyer")
    assert r2.status_code == 409 and "déjà en file" in r2.json()["detail"]
    renvoi = r1.json()["cle"]
    assert c.post(f"/api/paperless/{renvoi}/annuler").json() == {"ok": True}
    assert renvoi not in [e["cle"] for e in c.get("/api/paperless").json()["elements"]]   # plus montré
    assert c.post(f"/api/paperless/{cle}/annuler").status_code == 409                      # déjà rangé : trop tard
    assert c.post(f"/api/paperless/{cle}/renvoyer").status_code == 200                     # un nouveau renvoi possible


def test_renvoi_attend_deux_minutes_et_s_annule(appli, faux, monkeypatch):
    """0.31.3 : un renvoi reste en file 2 minutes (« part dans … ») : un tour de la file ne l'envoie pas avant,
    « Annuler » le retire ; un renvoi laissé part après le délai."""
    c = appli()
    pid, r = _deux_sejours(c)
    main.ETAT["base"].maj_livret(pid, etat="approuve", approuve_le="2026-01-01")
    c.post("/api/paperless/anciens")
    cle = f"gazette-{pid}"
    f = main.ETAT["paperless_file"]
    assert f.element(cle)["etat"] == "range" and faux.envois == 1
    r1 = c.post(f"/api/paperless/{cle}/renvoyer").json()
    assert r1["part_dans"] == 120
    el = next(e for e in c.get("/api/paperless").json()["elements"] if e["cle"] == r1["cle"])
    assert el["etat"] == "attente" and 110 <= el["part_dans"] <= 120
    main.tour_paperless()
    assert faux.envois == 1                                  # pas parti pendant le délai
    assert c.post(f"/api/paperless/{r1['cle']}/annuler").json() == {"ok": True}
    time.sleep(1.1)                                          # la clé d'un renvoi est à la seconde
    r2 = c.post(f"/api/paperless/{cle}/renvoyer").json()
    t0 = f.horloge()
    monkeypatch.setattr(f, "horloge", lambda: t0 + 121)      # deux minutes plus tard
    main.tour_paperless()
    assert faux.envois == 2 and f.element(r2["cle"])["etat"] == "range"
    assert len(_titres(faux)) == 2
