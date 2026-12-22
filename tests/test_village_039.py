"""0.39 : « Nom du village », réglage de Gazette qui remplit {village} dans la banque d'inspiration. Village inventé."""
import json
from pathlib import Path

import pytest

from app import banque as B
from app import main
from tests.journal_aide import lignes
from tests.test_recidive import _deux_sejours, ha, monter  # noqa: F401  (fixture)

SIGNE = "Une poule de {village}"
BANQUE = Path(__file__).resolve().parents[1] / "banque" / "gazette-banque-claude.txt"


def _rendre(texte, village):
    return B.rendre(texte, "Camille", "femme", "à la maison", village)


@pytest.mark.parametrize("texte, village, attendu", [
    (SIGNE, "Saint-Exemple", "Une poule de Saint-Exemple"),
    (SIGNE, "", "Une poule du village"),
    (SIGNE, "   ", "Une poule du village"),
    (SIGNE, "Exempleville", "Une poule d'Exempleville"),
    (SIGNE, "Le Gué-Exemple", "Une poule du Gué-Exemple"),
    (SIGNE, "Les Exemples", "Une poule des Exemples"),
    ("On en parle à {village}.", "", "On en parle au village."),
    ("On en parle à {village}.", "Saint-Exemple", "On en parle à Saint-Exemple."),
    ("À {village}, tout se sait.", "", "Au village, tout se sait."),
    ("De {village}, on voit {prenom}.", "", "Du village, on voit Camille."),
    ("{village} en parle encore. {village} jase.", "", "Le village en parle encore. Le village jase."),
    ("Lettre de {prenom}. ::: {village} entier ::: Merci.", "", "Lettre de Camille. ::: Le village entier ::: Merci."),
    ("Tout {village} attend {prenom}.", "", "Tout le village attend Camille."),
])
def test_village_place_dans_les_phrases(texte, village, attendu):
    assert _rendre(texte, village) == attendu


def test_banque_livree_marqueur_accepte_et_rempli():
    contenu = BANQUE.read_text(encoding="utf-8")
    lus, ecarts = B.lire(contenu)
    avec = [t for t in lus["courrier"] if "{village}" in t]
    assert avec and "balise inconnue" not in ecarts
    for t in avec:
        assert B.lettre(_rendre(t, ""))["signe"] == "Une poule du village"
        assert B.lettre(_rendre(t, "Saint-Exemple"))["signe"] == "Une poule de Saint-Exemple"


def test_reglage_nom_du_village(monter):
    c = monter()
    r = c.get("/api/reglages").json()
    assert r["reglages"]["village"] == "" and r["champs"]["village"]["libelle"] == "Nom du village"
    assert c.put("/api/reglages", json={"village": "x" * 41}).status_code == 400
    assert c.put("/api/reglages", json={"village": "  Saint-Exemple "}).json()["village"] == "Saint-Exemple"
    premiere = lignes(c)[0]
    assert "Nom du village" in premiere["phrase"] and premiere["annulable"] and premiere["maintenir"] is True
    assert c.put("/api/reglages", json={"village": "Exempleville"}).status_code == 200
    assert "maintenir" not in lignes(c)[0]           # annuler remet l'ancien nom : rien n'est effacé
    assert c.post(f"/api/journal/{lignes(c)[0]['id']}/annuler").status_code == 200
    assert c.get("/api/reglages").json()["reglages"]["village"] == "Saint-Exemple"


def test_le_reglage_sert_a_la_banque_et_a_l_ia(monter):
    c = monter()
    pid, _ = _deux_sejours(c)
    p = main.ETAT["base"].personne(pid)
    main.ETAT["base"].banque_ajouter("courrier", ["Depuis le départ de {prenom}, mon chien boude. ::: " + SIGNE], "essai", B.cle)

    def tirer():
        return main._banque_rendue("courrier", p, "femme", 1, [])[0][1]

    assert tirer().endswith("::: Une poule du village")
    c.put("/api/reglages", json={"village": "Saint-Exemple"})
    assert tirer().endswith("::: Une poule de Saint-Exemple")
    assert "Une poule de Saint-Exemple" in main._avec_banque("", "courrier", p, "femme", [])
    assert "{village}" in c.get("/api/banque/export").text and "Saint-Exemple" not in c.get("/api/banque/export").text
