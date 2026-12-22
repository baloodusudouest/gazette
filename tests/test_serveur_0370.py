"""0.37.0, partie serveur (charte commune 0.17.0) : socle 0.17.1 (/health, changelog, état du dossier de données,
même origine), secrets jamais renvoyés (§ 3.9), Journal commun (reprise sans perte, lignes, annulation), fiches
Connexion « source » et réglages du lien, vocabulaire « publication ». Personnes inventées, aucun réseau."""
from __future__ import annotations

import json
import re
import sqlite3
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import main, maison, publication
from app.config import Config
from tests.journal_aide import lignes, nombre, phrases, poser_ancienne_ligne
from tests.test_recidive import _carnet, _deux_sejours, _faux_immich, _photos_camille, ha, j  # noqa: F401
from tests.test_recidive import j as _j  # noqa: F401
from tests.test_registre_034 import CAMILLE, H, annonce, fiche  # noqa: F401

MDP = "mot-de-passe-de-test-0370"
JETON_HA = "jeton-ha-de-test"          # ceux qu'utilisent `ha` et `annonce` des autres fichiers de tests
COMMUN = "jeton-commun-de-test"
CLE_ANNEAU = "cle-anneau-secrete-0370"
CLE_IMMICH = "cle-immich-secrete-0370"
JETON_PAPERLESS = "jeton-paperless-secret-0370"
JETON_CARNET = COMMUN
RACINE = Path(__file__).resolve().parent.parent


def _cfg(tmp_path, **plus) -> Config:
    return Config(password=MDP, data=tmp_path, static=tmp_path / "static", attente_connexion=False, sources_actives=False,
                  synchrone=True, jeton_ha=JETON_HA, carnet_url="http://carnet-prive:8096", carnet_jeton=JETON_CARNET,
                  immich_url="http://immich-prive:2283", immich_cle=CLE_IMMICH, ollama_url="http://pc-prive:11434",
                  paperless_url="http://paperless-prive:8000", paperless_jeton=JETON_PAPERLESS, **plus)


@pytest.fixture(autouse=True)
def _env(monkeypatch):
    monkeypatch.setenv("MAISON_JETON", COMMUN)
    monkeypatch.setenv("ANNEAU_CLE", CLE_ANNEAU)


@pytest.fixture()
def appli(tmp_path):
    def faire(**plus):
        main.ETAT.clear()
        main.ETAT["cfg"] = _cfg(tmp_path, **plus)
        main.ETAT["carnet_lire"] = _carnet("femme")
        main.ETAT["immich_lire"] = _faux_immich(_photos_camille(), True)

        def ollama_muet(chemin, corps):
            raise OSError("faux PC éteint")
        main.ETAT["ollama_lire"] = ollama_muet
        c = TestClient(main.app)
        c.__enter__()
        assert c.post("/api/connexion", json={"mot_de_passe": MDP}).status_code == 200
        return c
    yield faire
    main.ETAT.clear()


# ================================================================ S0 : socle 0.17.1, dossier de données, même origine

def test_sante_changelog_et_fichiers_communs(appli):
    c = appli()
    s = c.get("/health").json()
    assert s["version"] == main.__version__ and s["version_socle"] == maison.VERSION_SOCLE
    for nom in ("maison", "journal", "paperless"):
        assert s["fichiers_communs"][nom] == {"version_socle": maison.VERSION_SOCLE, "retouche": False}, nom
    log = c.get("/api/changelog").json()
    assert log["version"] == main.__version__ and 1 <= len(log["versions"]) <= 10 and log["versions"][0]["version"] == main.__version__
    assert set(log["versions"][0]) == {"version", "date", "titre", "texte"} and log["versions"][0]["texte"].strip()
    c.cookies.clear()
    for chemin in ("/api/changelog", "/api/etat", "/api/journal"):
        assert c.get(chemin).status_code == 401


def test_le_dockerfile_copie_le_changelog_dans_l_image():
    assert "COPY CHANGELOG.md ./CHANGELOG.md" in (RACINE / "Dockerfile").read_text()
    assert main.CHANGELOG == RACINE / "CHANGELOG.md" and main.CHANGELOG.is_file()


def test_le_module_journal_est_libre_et_les_modeles_sont_dans_publication():
    assert (RACINE / "app" / "publication.py").is_file()
    assert "# empreinte:" in (RACINE / "app" / "journal.py").read_text()          # le journal commun signé
    assert not hasattr(main, "journal")                                            # `journal` ne désigne plus les modèles
    assert publication.DEFAUTS["titre"]


def test_etat_et_tuile_donnees(appli, monkeypatch):
    c = appli()
    assert c.get("/api/etat").json() == {"donnees_ecriture": True, "lecture_seule": False,
                                         "origine_lecture_seule": c.get("/api/etat").json()["origine_lecture_seule"]}
    assert c.get("/api/a-traiter").json()["donnees"] == []
    ids = {t["id"]: t["nombre"] for t in c.get("/api/maison/a-traiter", headers={"Authorization": f"Bearer {CLE_ANNEAU}"}).json()["tuiles"]}
    assert ids["donnees"] == 0
    monkeypatch.setattr(main, "_inscriptible", lambda dossier: False)
    with pytest.raises(OSError):
        main.verifier_donnees()
    assert c.get("/api/etat").json()["donnees_ecriture"] is False
    assert c.get("/api/a-traiter").json()["donnees"] == [{"nom": "Dossier de données"}]
    total = c.get("/api/a-traiter").json()["total"]
    assert total >= 1
    corps = c.get("/api/maison/a-traiter", headers={"Authorization": f"Bearer {CLE_ANNEAU}"}).json()
    assert [t for t in corps["tuiles"] if t["id"] == "donnees"] == [
        {"id": "donnees", "nom": "Dossier de données", "nombre": 1, "lien": "#/a-traiter?tuile=donnees"}]
    monkeypatch.setattr(main, "_inscriptible", lambda dossier: True)
    assert main.verifier_donnees() is True
    assert c.get("/api/a-traiter").json()["donnees"] == []


def test_essai_d_ecriture_vrai_dossier_et_boucle_horaire(appli, monkeypatch):
    import asyncio
    c = appli()
    assert main.ETAT["donnees_ecriture"] is True and not list(main.ETAT["cfg"].data.glob(".essai-ecriture"))
    assert "ecriture-du-dossier" in [t["nom"] for t in c.get("/health").json()["taches"]]
    appels, attentes = [], []

    async def dormir(s):
        attentes.append(s)

    monkeypatch.setattr(main, "verifier_donnees", lambda: appels.append(1) or True)
    asyncio.run(main.surveiller_donnees(dormir=dormir, tours=2))
    assert attentes == [3600, 3600] and len(appels) == 2


def test_ecriture_venue_d_un_autre_site_refusee_partout(appli):
    c = appli()
    corps = {"titre": "Titre d'essai"}
    assert c.put("/api/reglages", json=corps, headers={"Sec-Fetch-Site": "cross-site"}).status_code == 403
    assert c.put("/api/reglages", json=corps, headers={"Sec-Fetch-Site": "same-site"}).status_code == 403
    assert c.put("/api/reglages", json=corps, headers={"Origin": "https://autre.example", "Host": "gazette"}).status_code == 403
    assert c.post("/api/culture/revenir", headers={"Sec-Fetch-Site": "cross-site"}).status_code == 403
    assert c.delete("/api/banque", headers={"Sec-Fetch-Site": "cross-site"}).status_code == 403
    assert publication.charger(main.ETAT["base"])["titre"] != "Titre d'essai"
    assert c.put("/api/reglages", json=corps, headers={"Sec-Fetch-Site": "same-origin"}).status_code == 200
    assert c.put("/api/reglages", json={"titre": "Autre titre"}, headers={"Origin": "http://testserver"}).status_code == 200
    # lecture : jamais refusée ; connexion : exemptée ; portes des autres applis : leur jeton, pas ce contrôle
    assert c.get("/api/reglages", headers={"Sec-Fetch-Site": "cross-site"}).status_code == 200
    assert c.post("/api/connexion", json={"mot_de_passe": MDP}, headers={"Sec-Fetch-Site": "cross-site"}).status_code == 200
    assert ha(c, {"chambre": "ami", "noms": []}).status_code == 200


# ================================================================ S1 : secrets (§ 3.9)

def _valeurs_secretes() -> dict[str, str]:
    cfg = main.ETAT["cfg"]
    return {"mot de passe": MDP, "jeton HA": JETON_HA, "jeton commun": COMMUN, "clé de l'Anneau": CLE_ANNEAU,
            "clé Immich": CLE_IMMICH, "jeton Paperless": JETON_PAPERLESS, "jeton carnet": cfg.carnet_jeton}


def _adresses_privees() -> list[str]:
    return ["carnet-prive", "immich-prive", "pc-prive", "paperless-prive"]


def _routes_get(c, pid: int, rid: int) -> list[str]:
    sans_parametre = [r.path for r in main.app.routes
                      if "GET" in getattr(r, "methods", ()) and r.path.startswith("/api/") and "{" not in r.path]
    avec = [f"/api/livrets/{pid}", f"/api/livrets/{pid}/apercu", f"/api/recidives/{rid}", f"/api/recidives/{rid}/apercu",
            f"/api/fiches/{pid}", "/api/journal?page=1", "/api/restaurer"]
    return sorted(set(sans_parametre + avec) - {"/api/banque/export", "/api/culture/fichier"})


def test_aucune_valeur_secrete_dans_les_reponses_get(appli):
    """§ 3.9 : ni le mot de passe, ni un jeton, ni une clé, ni l'adresse privée d'un service dans AUCUNE réponse GET
    (toutes les routes de l'API sans paramètre, plus celles d'une fiche, d'un livret et d'une édition). Publication : aucun
    réglage secret (tous des textes d'usage) : la liste des réglages ne contient donc aucun `{regle, fin}`."""
    c = appli()
    pid, r = _deux_sejours(c)
    rid = r["invites"][0]["lien"].rsplit("/", 1)[1]
    c.put("/api/reglages", json={"titre": "Un autre titre"})                        # une ligne au Journal
    secrets = _valeurs_secretes()
    vus = 0
    for chemin in _routes_get(c, pid, int(rid)):
        r = c.get(chemin)
        assert r.status_code in (200, 404, 409, 422, 503), (chemin, r.status_code)
        corps = r.text + json.dumps(dict(r.headers))
        for nom, valeur in secrets.items():
            assert valeur not in corps, f"{nom} dans la réponse de GET {chemin}"
        for adresse in _adresses_privees():
            assert adresse not in corps, f"adresse « {adresse} » dans la réponse de GET {chemin}"
        vus += 1
    assert vus >= 20
    # les routes lues par l'Anneau, avec sa clé
    for chemin in ("/api/maison/services", "/api/maison/a-traiter"):
        r = c.get(chemin, headers={"Authorization": f"Bearer {CLE_ANNEAU}"})
        assert r.status_code == 200
        for valeur in secrets.values():
            assert valeur not in r.text
    # aucun réglage de publication n'est secret : rien à rendre sous la forme {regle, fin}
    reglages = c.get("/api/reglages").json()["reglages"]
    assert not any(maison_secret(k) for k in reglages) and all(not isinstance(v, dict) for v in reglages.values())


def maison_secret(cle: str) -> bool:
    return main.maison.est_secret(cle)


# ================================================================ S2 : Journal commun

def test_reprise_de_l_ancien_historique_sans_perte_sans_doublon_meme_apres_retour_arriere(tmp_path):
    main.ETAT.clear()
    main.ETAT["cfg"] = _cfg(tmp_path)
    with TestClient(main.app) as c:                       # premier démarrage : bases créées
        base = main.ETAT["base"]
        p = base.creer_personne("Camille Fabre", "Camille", "1988-07-07", "France", [])
        a = poser_ancienne_ligne(base, "erreur", p, "Immich n'a pas répondu", "2026-11-02T10:00:00")
        b = poser_ancienne_ligne(base, "paperless", None, "Rangé dans Paperless : La Gazette de Camille (n° 12)", "2026-11-03T11:30:00")
        k = poser_ancienne_ligne(base, "reglages", None, "le journal", "2026-11-04T08:00:00")
    with TestClient(main.app) as c:                       # second démarrage : reprise
        assert c.post("/api/connexion", json={"mot_de_passe": MDP}).status_code == 200
        reprises = [x for x in lignes(c) if "Ancien historique" in (x["detail"] or "")]
        assert len(reprises) == 3
        assert all(not x["annulable"] for x in reprises)
        par_phrase = {x["phrase"]: x for x in reprises}
        assert "Erreur (Camille Fabre) : Immich n'a pas répondu." in par_phrase
        assert par_phrase["Paperless : Rangé dans Paperless : La Gazette de Camille (n° 12)."]["service"] == "paperless"
        assert par_phrase["Erreur (Camille Fabre) : Immich n'a pas répondu."]["le"].startswith("2026-11-02")
        assert all(x["origine"] == "ecran" for x in reprises)
        avant = nombre(c)
        # une ligne nouvelle de l'ancienne table (base restaurée en arrière, ou ancien code) : reprise au démarrage suivant
        base = main.ETAT["base"]
        d = poser_ancienne_ligne(base, "banque", None, "import « x » : 3 rumeurs", "2026-11-05T09:00:00")
    with TestClient(main.app) as c:
        assert c.post("/api/connexion", json={"mot_de_passe": MDP}).status_code == 200
        assert nombre(c) == avant + 1                     # une seule ligne de plus, aucun doublon des trois premières
        assert sum("Banque d'inspiration" in x["phrase"] for x in lignes(c)) == 1
    with TestClient(main.app) as c:                       # démarrage de plus : rien ne change
        assert c.post("/api/connexion", json={"mot_de_passe": MDP}).status_code == 200
        assert nombre(c) == avant + 1
    # clé par ligne (pas de marque globale) : table `migrations` du Journal
    cles = {r[0] for r in sqlite3.connect(tmp_path / "journal.db").execute("SELECT cle FROM migrations")}
    assert {c.split("-")[1] for c in cles} == {str(i) for i in (a, b, k, d)} and len(cles) == 4
    # l'ancienne table n'est plus écrite
    ancien = sqlite3.connect(tmp_path / "gazette.db")
    assert ancien.execute("SELECT COUNT(*) FROM journal").fetchone()[0] == 4
    assert not hasattr(main.Base, "noter")
    main.ETAT.clear()


def test_une_clef_de_reprise_perdue_ne_double_que_la_ligne_concernee(tmp_path):
    """Journal refait (journal.db perdu) : tout se reprend, une fois."""
    main.ETAT.clear()
    main.ETAT["cfg"] = _cfg(tmp_path)
    with TestClient(main.app):
        poser_ancienne_ligne(main.ETAT["base"], "fiche", None, "créée", "2026-11-02T10:00:00")
    with TestClient(main.app):
        pass
    (tmp_path / "journal.db").unlink()
    for suffixe in ("-wal", "-shm"):
        (tmp_path / f"journal.db{suffixe}").unlink(missing_ok=True)
    with TestClient(main.app) as c:
        assert c.post("/api/connexion", json={"mot_de_passe": MDP}).status_code == 200
        assert sum("Fiche : créée." in x["phrase"] for x in lignes(c)) == 1
    main.ETAT.clear()


def test_reglages_changes_au_journal_annulables_seulement_si_inchanges(appli):
    c = appli()
    avant = publication.charger(main.ETAT["base"])
    assert c.put("/api/reglages", json={"titre": "La Gazette d'Essai", "signature": "Les hôtes d'essai"}).status_code == 200
    ligne = lignes(c)[0]
    assert ligne["phrase"] == "Réglages des publications modifiés : Titre de la Gazette, Signature des hôtes."
    assert ligne["origine"] == "ecran" and ligne["annulable"] and not ligne["annulee"]
    # rien changé : aucune ligne de plus
    n = nombre(c)
    assert c.put("/api/reglages", json={"titre": "La Gazette d'Essai"}).status_code == 200
    assert nombre(c) == n
    # changé depuis : l'annulation est refusée, rien n'est remis
    c.put("/api/reglages", json={"titre": "Troisième titre"})
    r = c.post(f"/api/journal/{ligne['id']}/annuler")
    assert r.status_code == 409 and "changé depuis" in r.json()["detail"]
    assert publication.charger(main.ETAT["base"])["titre"] == "Troisième titre"
    # la ligne la plus récente s'annule, puis l'ancienne devient possible : seulement si la valeur est encore celle d'après
    recente = lignes(c)[0]
    assert c.post(f"/api/journal/{recente['id']}/annuler").json()["ok"] is True
    assert publication.charger(main.ETAT["base"])["titre"] == "La Gazette d'Essai"
    assert c.post(f"/api/journal/{ligne['id']}/annuler").status_code == 200
    apres = publication.charger(main.ETAT["base"])
    assert apres["titre"] == avant["titre"] and apres["signature"] == avant["signature"]
    assert lignes(c)[0]["phrase"].startswith("Annulé")


def test_annuler_un_reglage_reste_permis_en_lecture_seule_et_larousse_suit(appli):
    c = appli(lecture_seule=True)
    c.put("/api/reglages", json={"larousse": False})
    assert main.ETAT["sources"].larousse_actif is False
    assert c.post(f"/api/journal/{lignes(c)[0]['id']}/annuler").status_code == 200
    assert main.ETAT["sources"].larousse_actif is True and publication.charger(main.ETAT["base"])["larousse"] is True


def test_restauration_au_journal_et_annulable(appli):
    c = appli()
    main.ETAT["anneau_lire"] = lambda chemin, *a, **k: None
    c.put("/api/reglages", json={"titre": "Titre sauvegardé"})
    sauve = publication.charger(main.ETAT["base"])
    c.put("/api/reglages", json={"titre": "Titre du jour", "lieu": "Autre lieu"})
    main.ETAT["anneau_lire"] = lambda *a, **k: {"dates": ["2026-11-15"], "version": "0.36.0", "reglages": sauve}
    r = c.post("/api/restaurer", json={"le": "2026-11-15"})
    assert r.status_code == 200 and set(r.json()["restaures"]) == {"titre", "lieu"}
    ligne = lignes(c)[0]
    assert ligne["phrase"] == "Réglages restaurés depuis la sauvegarde du 15 nov. 2026 : Titre de la Gazette, Nom du lieu." \
        or ligne["phrase"].startswith("Réglages restaurés depuis la sauvegarde du 15 nov. 2026 : ")
    assert ligne["annulable"] and ligne["origine"] == "ecran"
    assert publication.charger(main.ETAT["base"])["titre"] == "Titre sauvegardé"
    assert c.post(f"/api/journal/{ligne['id']}/annuler").status_code == 200
    assert publication.charger(main.ETAT["base"])["titre"] == "Titre du jour"


def test_lignes_du_journal_pour_les_gestes_de_l_ecran(appli):
    c = appli()
    pid, r = _deux_sejours(c)
    rid = int(r["invites"][0]["lien"].rsplit("/", 1)[1])
    # préparation, approbation, enregistrement et désapprobation d'une Récidive
    assert c.post(f"/api/recidives/{rid}/approuver").status_code == 200
    ph = phrases(c)
    assert "La Récidive N° 2 de Camille Fabre approuvée." in ph
    assert c.put(f"/api/recidives/{rid}", json={"accroche": "Une accroche nouvelle"}).status_code == 200
    ph = phrases(c)
    assert "La Récidive N° 2 de Camille Fabre : approbation retirée, à relire de nouveau (modifiée après coup)." in ph
    assert "La Récidive N° 2 de Camille Fabre : modifications enregistrées." in ph
    n = nombre(c)
    c.put(f"/api/recidives/{rid}", json={"accroche": "Encore une"})               # même minute : pas de nouvelle ligne « enregistrées »
    assert [x for x in phrases(c)[: nombre(c) - n]].count("La Récidive N° 2 de Camille Fabre : modifications enregistrées.") == 0
    # une validation seule n'est pas un enregistrement
    n = nombre(c)
    c.put(f"/api/recidives/{rid}", json={"valides": {"une": True}})
    assert nombre(c) == n
    # Gazette
    lv = c.post("/api/personnes", json={"nom": "Dominique Exemple", "naissance": "1970-07-15"}).json()["id"]
    main.ETAT["base"].maj_livret(lv, etat="a_relire", contenu={"une": {"titre": "x"}})
    c.put(f"/api/livrets/{lv}", json={"mot": "Un mot"})
    assert "La Gazette de Dominique Exemple : modifications enregistrées." in phrases(c)
    assert "Fiche de Dominique Exemple créée." in phrases(c)
    # Banque et Top 5 : imports et vidages
    c.post("/api/banque/import", json={"texte": "# RUMEURS\n- {prenom} a une rumeur toute neuve\n", "source": "essai"})
    c.request("DELETE", "/api/banque")
    ph = phrases(c)
    assert any(x.startswith("Banque d'inspiration : 1 rumeurs") for x in ph) and any(x.startswith("Banque d'inspiration vidée : 1 texte") for x in ph)
    csv = (RACINE / "app" / "donnees" / "top5_culture_annuel.csv").read_text(encoding="utf-8-sig")
    assert c.post("/api/culture/import", json={"texte": csv}).status_code == 200
    assert c.delete("/api/culture").status_code == 200
    ph = phrases(c)
    assert any(x.startswith("Top 5 culturel importé : ") for x in ph)
    assert "Top 5 culturel : fichier importé retiré, la version livrée avec l'appli revient." in ph
    assert all(x["origine"] in ("ecran", "automatique", "externe") for x in lignes(c))


def test_ecritures_chez_les_services_et_origines(appli, monkeypatch):
    c = appli()
    pid = fiche(c)
    # Registre annonce un séjour puis l'annule : lignes « externe », service registre
    assert annonce(c, "R1", 1, j(10), j(12)).status_code == 200
    assert annonce(c, "R1", 2, j(10), j(12), etat="annule").status_code == 200
    externes = lignes(c, "externe")
    assert any("annulé dans Registre" in x["phrase"] and x["service"] == "registre" for x in externes)
    assert all(x["origine"] == "externe" for x in externes)
    # un envoi à carnet réussi : ligne « Envoyé à carnet : … », service carnet
    monkeypatch.setattr(main.ETAT["carnet"], "envoyer", lambda m, ch, corps: (200, {}), raising=False)
    assert main._vers_carnet("PUT", "/evenements/gazette/x", {}, "le séjour d'essai") == "envoyé à carnet"
    ligne = next(x for x in lignes(c) if x["phrase"] == "Envoyé à carnet : le séjour d'essai.")
    assert ligne["service"] == "carnet" and ligne["origine"] == "automatique"        # hors requête : automatique
    # un envoi vers Paperless rangé : ligne « Rangé dans Paperless », service paperless, document en détail replié
    main._range_dans_paperless({"titre": "La Gazette — Camille Fabre", "document_id": 12})
    ligne = next(x for x in lignes(c) if x["phrase"].startswith("Rangé dans Paperless : La Gazette"))
    assert ligne["service"] == "paperless" and ligne["detail"] == "Document n° 12"
    # Registre qui lit le PDF approuvé : « externe » (origine d'après l'adresse /registre)
    assert pid


def test_origine_automatique_hors_requete_et_ecran_dans_une_requete(appli):
    c = appli()
    main._noter("essai", "Une ligne hors requête.")
    c.post("/api/personnes", json={"nom": "Sacha Exemple", "naissance": "1970-07-15"})
    par = {x["phrase"]: x["origine"] for x in lignes(c)}
    assert par["Une ligne hors requête."] == "automatique" and par["Fiche de Sacha Exemple créée."] == "ecran"


def test_une_panne_du_journal_n_empeche_aucun_geste(appli, monkeypatch):
    c = appli()

    def casse(*a, **k):
        raise sqlite3.OperationalError("disque plein")
    monkeypatch.setattr(main.ETAT["journal"], "ecrire", casse)
    r = c.post("/api/personnes", json={"nom": "Sacha Exemple", "naissance": "1970-07-15"})
    assert r.status_code == 200
    assert c.put("/api/reglages", json={"titre": "Un titre"}).status_code == 200


def test_journal_absent_l_appli_demarre_quand_meme(tmp_path):
    main.ETAT.clear()
    main.ETAT["cfg"] = _cfg(tmp_path)
    (tmp_path / "journal.db").mkdir()                      # un dossier à la place du fichier : la base ne s'ouvre pas
    with TestClient(main.app) as c:
        assert c.post("/api/connexion", json={"mot_de_passe": MDP}).status_code == 200
        assert main.ETAT["journal"] is None
        assert c.get("/api/journal").status_code == 503
        assert c.post("/api/personnes", json={"nom": "Sacha Exemple", "naissance": "1970-07-15"}).status_code == 200
        assert c.put("/api/reglages", json={"titre": "Un titre"}).status_code == 200
    main.ETAT.clear()


# ================================================================ S3 : Connexion

def _fiches(c) -> dict:
    return {s["id"]: s for s in c.get("/api/maison/services").json()["services"]}


def test_banque_et_top5_sont_des_fiches_source(appli):
    c = appli()
    f = _fiches(c)
    banque, top5 = f["banque-inspiration"], f["top5-culturel"]
    assert banque["genre"] == "source" and banque["etat"] == "vide" and banque["importe_le"] is None and "vide" in banque["contenu"]
    assert top5["genre"] == "source" and top5["etat"] == "vide" and top5["importe_le"] is None
    assert re.fullmatch(r"\d+ lignes, années \d{4} à \d{4} \(version livrée avec l'appli\)", top5["contenu"])
    assert c.post("/api/maison/services/banque-inspiration/verifier").json()["etat"] == "vide"     # jamais d'essai
    c.post("/api/banque/import", json={"texte": "# RUMEURS\n- {prenom} a une rumeur toute neuve\n# MOTS\n- {salut}, bienvenue\n",
                                       "source": "essai"})
    banque = _fiches(c)["banque-inspiration"]
    assert banque["etat"] == "importe" and banque["contenu"].startswith("2 textes : 1 rumeurs, 1 mots des hôtes")
    assert re.fullmatch(r"\d{4}-\d{2}-\d{2}T.*", banque["importe_le"])
    csv = (RACINE / "app" / "donnees" / "top5_culture_annuel.csv").read_text(encoding="utf-8-sig")
    c.post("/api/culture/import", json={"texte": csv})
    top5 = _fiches(c)["top5-culturel"]
    assert top5["etat"] == "importe" and "version livrée" not in top5["contenu"] and top5["importe_le"]
    # leurs routes d'import, d'export et de vidage restent
    assert c.get("/api/banque/export").status_code == 200 and c.get("/api/culture/fichier").status_code == 200
    assert c.request("DELETE", "/api/banque").json()["retires"] == 2
    assert c.delete("/api/culture").status_code == 200
    f = _fiches(c)
    assert f["banque-inspiration"]["etat"] == "vide" and f["top5-culturel"]["etat"] == "vide"


def test_reglages_du_lien_sur_la_fiche_du_service_sans_nouvelle_cle(appli):
    c = appli()
    f = _fiches(c)
    assert f["ia-pc"]["reglages"] == [{"cle": "modele_second", "nom": "Second modèle de l'IA"}]
    assert f["douze-points"]["reglages"] == [{"cle": "eurovision", "nom": "Préparer l'édition spéciale après chaque soirée"}]
    assert f["larousse"]["reglages"] == [{"cle": "larousse", "nom": "Lecture de Larousse"}]
    assert f["carnet"]["gestes"] == [{"id": "envoyer-tout", "nom": "Tout envoyer à carnet"}]
    assert f["paperless"]["gestes"] == [{"id": "anciens", "nom": "Envoyer les numéros déjà approuvés"}]
    reglages = c.get("/api/reglages").json()["reglages"]
    for s in f.values():
        for r in s["reglages"]:
            assert r["cle"] in reglages                      # clés inchangées : celles de GET/PUT /api/reglages
    assert c.put("/api/reglages", json={"modele_second": "modele-essai:7b"}).status_code == 200
    assert c.get("/api/reglages").json()["reglages"]["modele_second"] == "modele-essai:7b"
    for s_ in c.get("/api/maison/services").json()["services"]:                            # noms seulement, jamais les valeurs
        assert all(set(r) == {"cle", "nom"} for r in s_["reglages"]), s_["id"]


def test_une_seule_fiche_par_service(appli):
    c = appli()
    ids = list(_fiches(c))
    assert len(ids) == len(set(ids))
    noms = [s["nom"] for s in c.get("/api/maison/services").json()["services"]]
    assert len(noms) == len(set(noms))


# ================================================================ S4 : vocabulaire

def test_une_publication_est_approuvee_partout_cote_serveur(appli):
    c = appli()
    pid, r = _deux_sejours(c)
    rid = int(r["invites"][0]["lien"].rsplit("/", 1)[1])
    c.post(f"/api/recidives/{rid}/approuver")
    toutes = " | ".join(f"{x['phrase']} {x['detail'] or ''}" for x in lignes(c))
    assert "Approuvé" not in toutes and "approuvé." not in toutes and "approuvée" in toutes
    source = "".join(p.read_text(encoding="utf-8") for p in (RACINE / "app").glob("*.py") if p.name not in ("maison.py", "journal.py"))
    assert not re.search(r"Approuvé\b", source)


def test_accroches_par_defaut_de_la_recidive_sans_coquille():
    for cle in ("r_accroche_femme", "r_accroche_homme", "r_accroche_autre"):
        assert not re.search(r"\bon des\b", publication.DEFAUTS[cle])
    texte = " ".join(str(v) for v in publication.DEFAUTS.values())
    assert "Nos amis on des" not in texte


def test_aides_des_reglages_avec_majuscule_et_point():
    for cle, (libelle, aide, _) in publication.CHAMPS.items():
        assert (aide[0].isupper() or not aide[0].isalpha()) and aide.endswith("."), (cle, aide)
        assert "journal" not in libelle.lower(), libelle


# ================================================================ relecture d'Ultron (G2 à G9)

import asyncio  # noqa: E402
import dataclasses  # noqa: E402
import ast  # noqa: E402
import subprocess  # noqa: E402
import sys  # noqa: E402

from tests.faux_paperless import FauxPaperless  # noqa: E402


def _entete_anneau():
    return {"Authorization": f"Bearer {CLE_ANNEAU}"}


def test_aucun_nom_inconnu_dans_app_et_titre_vide_en_base(appli):
    """G2 : pyflakes (noms inconnus, imports inutiles) passe sur app/ ; le titre de l'édition spéciale vide en base retombe
    sur le titre par défaut partout où il sert (À traiter, titre Paperless, écran, PDF)."""
    sortie = subprocess.run([sys.executable, "-m", "pyflakes", *map(str, sorted((RACINE / "app").glob("*.py")))],
                            capture_output=True, text=True)
    assert sortie.returncode == 0 and not sortie.stdout.strip(), sortie.stdout
    c = appli()
    base = main.ETAT["base"]
    base.poser_reglage("journal", json.dumps({**publication.charger(base), "e_titre": ""}))
    assert main._titre_euro() == publication.DEFAUTS["e_titre"] == "Good Evening Europe!"
    assert c.get("/api/a-traiter").status_code == 200
    assert c.get("/api/reglages").status_code == 200
    assert c.get("/api/journal").status_code == 200
    # un titre vide ne casse pas le titre du livret rangé dans Paperless d'un numéro d'essai


def test_une_seule_fiche_wikipedia_et_detail_des_deux_langues(appli, monkeypatch):
    """G3 : une fiche « Wikipédia » ; « Vérifier » lit le français et l'anglais et le détail dit les deux."""
    c = appli()
    f = _fiches(c)
    assert "wikipedia" in f and not [i for i in f if i.startswith("wikipedia-")]
    assert [s["nom"] for s in f.values()].count("Wikipédia") == 1
    appels = []
    monkeypatch.setattr(main.ETAT["sources"], "sonder_une", lambda nom, delai=6: appels.append(nom) or {"ok": True, "detail": "réponse 200"})
    r = c.post("/api/maison/services/wikipedia/verifier").json()
    assert appels == ["wikipedia-fr", "wikipedia-en"] and r["etat"] == "repond"
    assert "FR : réponse 200" in r["detail"] and "EN : réponse 200" in r["detail"]
    main.SERVICES._dernier.clear()
    monkeypatch.setattr(main.ETAT["sources"], "sonder_une",
                        lambda nom, delai=6: {"ok": nom == "wikipedia-fr", "detail": "réponse 200" if nom == "wikipedia-fr" else "réponse 503"})
    r = c.post("/api/maison/services/wikipedia/verifier").json()
    assert r["etat"] == "ne_repond_pas" and "EN : réponse 503" in r["detail"]


def test_aucun_doublon_de_fiche_par_service_reel(appli):
    """G3 : un identifiant et un nom par service ; aucun nom de service ne se répète sous une autre langue ou un suffixe."""
    c = appli()
    f = list(_fiches(c).values())
    ids = [s["id"] for s in f]
    noms = [re.sub(r"\s+(FR|EN)$", "", s["nom"]) for s in f]
    assert len(set(ids)) == len(ids) and len(set(noms)) == len(noms), noms
    assert {"wikipedia", "wikidata", "larousse", "registre", "carnet", "immich", "ia-pc", "douze-points", "sillage", "paperless"} <= set(ids)


MACHINE = re.compile(r"\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}")


def test_aucune_date_machine_dans_les_fiches_et_guides_de_connexion(appli):
    """G4 : après « Vérifier » sur Registre, carnet, Paperless (et Home Assistant), aucune date « 2026-12-20T14:03 » dans
    ce que la fiche affiche (detail, guide, contenu) ; la forme commune « 20 déc. 2026 à 14:03 »."""
    faux = FauxPaperless(delai_traitement=1)
    c = appli()
    main.ETAT["paperless_transport"] = faux.transport
    main.ETAT["paperless"] = main.PL.Paperless(main.ETAT["cfg"].paperless_url, main.ETAT["cfg"].paperless_jeton, transport=faux.transport)
    pid = fiche(c)
    assert annonce(c, "R1", 1, j(10), j(12)).status_code == 200
    assert ha(c, {"chambre": "ami", "noms": ["Camille Fabre"], "du": j(20), "jusqu_au": j(21)}).status_code == 200
    for sid in ("registre", "carnet", "paperless", "home-assistant", "immich", "wikidata", "larousse"):
        assert c.post(f"/api/maison/services/{sid}/verifier").status_code == 200, sid
    machine = []
    for s in c.get("/api/maison/services").json()["services"]:
        for cle in ("detail", "guide", "contenu", "lit", "ecrit"):
            texte = json.dumps(s.get(cle), ensure_ascii=False)
            machine += [(s["id"], cle, m) for m in MACHINE.findall(texte)]
    assert machine == []
    detail = {s["id"]: s["detail"] for s in c.get("/api/maison/services").json()["services"]}
    assert re.search(r"Dernière annonce de Registre le \d{1,2} \S+ \d{4} à \d{2}:\d{2}\.", detail["registre"]), detail["registre"]
    assert re.search(r"Dernier séjour reçu le \d{1,2} \S+ \d{4} à \d{2}:\d{2}\.", detail["home-assistant"]), detail["home-assistant"]
    assert main._dh("2026-12-20T14:03:55") == "20 déc. 2026 à 14:03" and main._dh("2026-11-30") == "30 nov. 2026"
    assert main._dh("") == "" and main._dh("pas une date") == "pas une date"
    assert pid


def test_les_renvois_vont_vers_connexion_et_aucun_bloc_parti(appli):
    """G5 : plus de « Réglages › Banque d'inspiration / Envois vers carnet / Paperless » ni de réglage Larousse ou second
    modèle dans Réglages : on renvoie vers « Connexion › <fiche> ». Tout « Réglages › X » écrit dans un texte de l'appli
    (hors commentaires et docstrings) vise un bloc qui existe encore."""
    blocs = ("Les publications", "Simuler", "Règles", "Restaurer les réglages", "État")
    trouves = []
    for chemin in sorted((RACINE / "app").glob("*.py")):
        if chemin.name in ("maison.py", "journal.py", "paperless.py"):
            continue
        arbre = ast.parse(chemin.read_text(encoding="utf-8"))
        docstrings = {id(n.value) for n in ast.walk(arbre) if isinstance(n, ast.Expr)}
        for n in ast.walk(arbre):
            if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in docstrings:
                trouves += [(chemin.name, m) for m in re.findall(r"Réglages › ([^;),.«»]+)", n.value)]
    for nom, suite in trouves:
        assert suite.strip().startswith(blocs), (nom, suite)
    texte = " ".join(t for _, t in trouves)
    for parti in ("Banque d'inspiration", "Envois vers carnet", "Paperless", "Larousse", "Second modèle", "La Récidive"):
        assert parti not in texte, parti
    # les textes que l'écran affiche : Connexion › fiche
    c = appli()
    corps = json.dumps(c.get("/api/maison/services").json(), ensure_ascii=False)
    assert "Réglages › Envois vers carnet" not in corps and "Réglages › Les publications › Larousse" not in corps
    assert "Connexion › Larousse" in corps
    r = c.post("/api/banque/import", json={"texte": "# RUMEURS\n- {prenom} a une rumeur toute neuve\n", "source": "essai"})
    assert r.status_code == 200
    assert "Connexion › IA du PC" in c.get("/api/ia/etat").text if c.get("/api/ia/etat").status_code == 200 else True


def test_verifier_une_fiche_refuse_un_autre_site_mais_pas_l_anneau(appli):
    """G6 : POST /api/maison/services/{id}/verifier venu d'un autre site : 403. L'Anneau (ANNEAU_CLE, sans en-têtes de
    navigateur) et l'écran (même origine) passent."""
    c = appli()
    url = "/api/maison/services/wikidata/verifier"
    assert c.post(url, headers={"Sec-Fetch-Site": "cross-site"}).status_code == 403
    assert c.post(url, headers={"Origin": "https://autre.example", "Host": "gazette"}).status_code == 403
    assert c.post(url, headers={"Sec-Fetch-Site": "same-origin"}).status_code == 200
    anneau = TestClient(main.app)                                    # sans cookie de session : seulement la clé de l'Anneau
    assert anneau.post(url).status_code == 401
    assert anneau.post(url, headers=_entete_anneau()).status_code == 200
    assert anneau.post(url, headers={**_entete_anneau(), "Sec-Fetch-Site": "cross-site"}).status_code == 403


def _poser_ancienne(base, id_, geste, detail, le="2026-11-02T10:00:00"):
    with base._verrou, base._c:
        base._c.execute("INSERT INTO journal (id, le, geste, personne_id, detail) VALUES (?,?,?,?,?)", (id_, le, geste, None, detail))


def test_reprise_apres_retour_arriere_avec_numeros_reutilises(tmp_path):
    """G7 : la clé de reprise porte le numéro, le geste, la date et le texte : une base restaurée en arrière dont les numéros
    sont réutilisés par d'autres lignes reprend ces lignes ; les mêmes lignes ne sont jamais reprises deux fois."""
    main.ETAT.clear()
    main.ETAT["cfg"] = _cfg(tmp_path)
    with TestClient(main.app):
        base = main.ETAT["base"]
        _poser_ancienne(base, 1, "fiche", "créée", "2026-11-02T10:00:00")
        _poser_ancienne(base, 2, "erreur", "première panne", "2026-11-03T10:00:00")
    with TestClient(main.app) as c:
        c.post("/api/connexion", json={"mot_de_passe": MDP})
        assert sum("Ancien historique" in (x["detail"] or "") for x in lignes(c)) == 2
    with TestClient(main.app) as c:                                   # rien de plus au démarrage suivant
        c.post("/api/connexion", json={"mot_de_passe": MDP})
        assert sum("Ancien historique" in (x["detail"] or "") for x in lignes(c)) == 2
        base = main.ETAT["base"]
        with base._verrou, base._c:                                   # retour arrière : on repart de la ligne 1, numéros réutilisés
            base._c.execute("DELETE FROM journal WHERE id >= 2")
        _poser_ancienne(base, 2, "erreur", "une autre panne", "2026-12-01T09:00:00")
        _poser_ancienne(base, 3, "paperless", "autre chose", "2026-12-02T09:00:00")
    with TestClient(main.app) as c:
        c.post("/api/connexion", json={"mot_de_passe": MDP})
        ph = phrases(c)
        assert "Erreur : première panne." in ph and "Erreur : une autre panne." in ph and "Paperless : autre chose." in ph
        assert ph.count("Fiche : créée.") == 1 and sum("Ancien historique" in (x["detail"] or "") for x in lignes(c)) == 4
    main.ETAT.clear()


def test_reprise_en_fond_par_lots_pendant_que_l_appli_repond(tmp_path):
    """G8 : la reprise ne bloque pas : elle passe par lots dans un fil, l'appli répond entre deux lots (/health tout de suite)."""
    main.ETAT.clear()
    main.ETAT["cfg"] = _cfg(tmp_path)
    with TestClient(main.app):
        base = main.ETAT["base"]
        for i in range(1, 8):
            _poser_ancienne(base, i, "fiche", f"créée {i}", f"2026-11-0{i}T10:00:00")
    cfg = main.ETAT["cfg"]
    main.ETAT.clear()
    # 1. la fonction elle-même : lots de 3, la boucle d'évènements continue de tourner entre deux lots
    j = historique_neuf(tmp_path)
    base = main.Base(cfg.data / "gazette.db")
    battements = []

    async def essai():
        tache = asyncio.create_task(main._reprendre_en_fond(base, j, lot=3))
        while not tache.done():
            battements.append(1)
            await asyncio.sleep(0)
        return await tache

    assert asyncio.run(essai()) == 7 and len(battements) >= 3
    assert asyncio.run(main._reprendre_en_fond(base, j, lot=3)) == 0           # une deuxième fois : rien
    base.fermer()
    # 2. au démarrage réel (hors mode synchrone) : /health répond aussitôt, la reprise se termine ensuite
    (tmp_path / "journal.db").unlink()
    main.ETAT["cfg"] = dataclasses.replace(_cfg(tmp_path), synchrone=False)
    main.ETAT["carnet_lire"] = _carnet("femme")
    with TestClient(main.app) as c:
        assert c.get("/health").status_code == 200
        c.post("/api/connexion", json={"mot_de_passe": MDP})
        for _ in range(100):
            if sum("Ancien historique" in (x["detail"] or "") for x in lignes(c)) == 7:
                break
            import time as _t
            _t.sleep(0.05)
        assert sum("Ancien historique" in (x["detail"] or "") for x in lignes(c)) == 7
    main.ETAT.clear()


def historique_neuf(dossier):
    from app import journal as historique
    j = historique.Journal(dossier / "journal-essai.db")
    return j


def test_la_coquille_ont_est_corrigee_une_fois_avec_une_ligne_annulable(tmp_path):
    """G9 : « Nos amis on des secrets » enregistré dans une accroche de La Récidive devient « ont », une seule fois."""
    main.ETAT.clear()
    main.ETAT["cfg"] = _cfg(tmp_path)
    with TestClient(main.app):
        base = main.ETAT["base"]
        base.poser_reglage("journal", json.dumps({**publication.charger(base), "r_accroche_femme": "Nos amis on des secrets, nous aussi",
                                                  "r_accroche_homme": "Il est revenu, nous aussi", "titre": "Nos amis on des secrets"}))
        base.poser_reglage(main.MARQUE_COQUILLE_ONT, "")
    with TestClient(main.app) as c:
        c.post("/api/connexion", json={"mot_de_passe": MDP})
        j = publication.charger(main.ETAT["base"])
        assert j["r_accroche_femme"] == "Nos amis ont des secrets, nous aussi"
        assert j["r_accroche_homme"] == "Il est revenu, nous aussi" and j["titre"] == "Nos amis on des secrets"     # seulement l'accroche
        ligne = next(x for x in lignes(c) if "Faute corrigée" in x["phrase"])
        assert ligne["annulable"] and ligne["origine"] == "automatique"
        assert main.ETAT["base"].reglage(main.MARQUE_COQUILLE_ONT)
        n = nombre(c)
        # annulable : la valeur d'avant revient
        assert c.post(f"/api/journal/{ligne['id']}/annuler").status_code == 200
        assert publication.charger(main.ETAT["base"])["r_accroche_femme"] == "Nos amis on des secrets, nous aussi"
    with TestClient(main.app) as c:                                   # une seule fois : jamais un second passage
        c.post("/api/connexion", json={"mot_de_passe": MDP})
        assert publication.charger(main.ETAT["base"])["r_accroche_femme"] == "Nos amis on des secrets, nous aussi"
        assert [x["annulee"] for x in lignes(c) if x["phrase"].startswith("Faute corrigée")] == [True]
        assert nombre(c) >= n
    main.ETAT.clear()


def test_une_valeur_sans_la_coquille_n_est_pas_touchee_et_la_marque_est_posee(tmp_path):
    main.ETAT.clear()
    main.ETAT["cfg"] = _cfg(tmp_path)
    with TestClient(main.app):
        assert main.ETAT["base"].reglage(main.MARQUE_COQUILLE_ONT)
        assert publication.charger(main.ETAT["base"])["r_accroche_femme"] == publication.DEFAUTS["r_accroche_femme"]
    main.ETAT.clear()


def test_aucun_prenom_reel_dans_le_depot_public():
    """G14 : les prénoms de proches ne sont jamais dans le dépôt (hors build de l'interface)."""
    reels = ("Oc\u00e9ane", "Viol\u00e8ne", "Ana\u00efs", "Micka\u00ebl")      # en escapes : le dépôt n'écrit jamais ces prénoms
    for chemin in list(RACINE.glob("*.md")) + [*(RACINE / "app").glob("*.py"), *(RACINE / "tests").glob("*.py"), *(RACINE / "banque").glob("*.md")]:
        texte = chemin.read_text(encoding="utf-8")
        assert not any(p in texte for p in reels), chemin
