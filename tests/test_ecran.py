"""Tests d'écran : le serveur de démonstration (tools/demo.py) dans un vrai navigateur, sur PC et iPhone.

À chaque écran : aucune erreur de page, aucun débordement horizontal. Sautés si Playwright, Chromium ou
l'interface compilée manquent (la CI les installe : voir .github/workflows/tests.yml).
"""
from __future__ import annotations

import re
import socket
import threading
import time
from pathlib import Path

import pytest

from app.rendu import CHROMIUM

pw = pytest.importorskip("playwright.sync_api")
STATIQUE = Path(__file__).resolve().parents[1] / "app" / "static" / "index.html"
pytestmark = pytest.mark.skipif(not STATIQUE.exists(), reason="interface non compilée (cd frontend && npx vite build)")
TAILLES = {"pc": {"width": 1366, "height": 900}, "iphone": {"width": 390, "height": 844}}


@pytest.fixture(scope="module")
def adresse(tmp_path_factory):
    from tools import demo
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    threading.Thread(target=demo.lancer, args=(port, tmp_path_factory.mktemp("demo")), daemon=True).start()
    import httpx
    url = f"http://127.0.0.1:{port}"
    for _ in range(300):
        try:
            with httpx.Client(base_url=url) as c:
                if c.get("/health", timeout=1).json().get("livrets", 0) >= 2:
                    break
        except (httpx.HTTPError, ValueError):
            pass
        time.sleep(0.1)
    return url


@pytest.fixture(scope="module")
def navigateur():
    with pw.sync_playwright() as p:
        try:
            b = p.chromium.launch(args=CHROMIUM)
        except Exception as ex:  # noqa: BLE001
            pytest.skip(f"Chromium absent : {ex}")
        yield b
        b.close()


def ouvrir(navigateur, adresse, taille, chemin=""):
    """Ouvre un écran connecté. iPhone : écran tactile (pas de survol ; « Supprimer » en deux temps, icônes dans « ⋯ »)."""
    contexte = {"has_touch": True, "is_mobile": True} if taille == "iphone" else {}
    ctx = navigateur.new_context(viewport=TAILLES[taille], **contexte)
    page = ctx.new_page()
    page.set_default_timeout(15000)
    erreurs = []
    page.on("pageerror", lambda e: erreurs.append(str(e)))
    page.goto(adresse + "/")
    page.fill("#mot-de-passe", "demo-demo-demo")
    page.click("button[type=submit]")
    page.locator("ul[aria-label=Livrets] li").first.wait_for()
    if chemin:
        page.goto(adresse + "/" + chemin)
        page.reload()
    return page, erreurs


def maintenir(page, bouton, taille):
    """Confirme un geste qui efface : appui maintenu 1,5 s sur PC, « Supprimer » puis « Valider » au toucher."""
    if taille == "pc":
        bouton.hover()
        page.mouse.down()
        page.wait_for_timeout(1800)
        page.mouse.up()
    else:
        bouton.tap()
        page.wait_for_timeout(700)                                      # le « Valider » ignore les 600 premières ms
        page.locator(".bm-valider").first.tap()                          # le « Valider » du composant (pas l'icône « Valider »)


def texte(loc):
    return loc.inner_text()


def compte_essais(operateur):
    """Une fonction JavaScript : le nombre de lignes du bloc « Essais en cours » (operateur) n."""
    return ("n => ([...document.querySelectorAll('[data-repliable]')].find(e => e.innerText.includes('Essais en cours'))"
            f"?.querySelectorAll('li').length ?? 0) {operateur} n")


def geste(page, titre, nom):
    """Le bouton d'un geste d'un élément de relecture : l'icône sur PC ; sur iPhone (moins de 400 px) les gestes sont dans
    le menu « Plus d'actions » (le premier, « Valider », reste en icône)."""
    groupe = page.get_by_role("group", name=f"Gestes : {titre}", exact=True)
    direct = groupe.get_by_role("button", name=nom, exact=True)
    if direct.count() and direct.first.is_visible():
        return direct.first
    groupe.get_by_role("button", name="Plus d'actions", exact=True).click()
    return groupe.get_by_role("menuitem", name=nom, exact=True)


def entete(page):
    """L'en-tête commun d'une publication : le nom, le sous-titre et la rangée de boutons (positions et boutons)."""
    return page.locator("[data-entete-publication]")


def sans_debordement(page):
    assert not page.evaluate("document.documentElement.scrollWidth > window.innerWidth + 1")


@pytest.mark.parametrize("taille", TAILLES)
def test_livrets(navigateur, adresse, taille):
    page, erreurs = ouvrir(navigateur, adresse, taille)
    assert page.locator("ul[aria-label=Livrets] li").count() == 3       # deux fiches + une créée d'après carnet (démo)
    page.get_by_text("Sacha Exemple").first.wait_for()               # séjour annoncé, invité sans fiche
    sans_debordement(page)
    assert erreurs == []


@pytest.mark.parametrize("taille", TAILLES)
def test_livret_relecture_et_apercu(navigateur, adresse, taille):
    page, erreurs = ouvrir(navigateur, adresse, taille, "#/livret/1")
    page.get_by_role("heading", name="Camille Fabre").wait_for()
    page.get_by_text("Anniversaire en avance :").wait_for()
    page.get_by_label("Gros titre").wait_for()
    cadre = page.frame_locator("iframe[title='Aperçu du livret']")
    cadre.get_by_text("Camille Fabre").first.wait_for()
    # Les propositions s'ouvrent et montrent les faits sensibles seulement sur demande
    geste(page, "La une", "Un autre événement").click()                              # 0.17 : geste « Changer » de l'élément
    page.get_by_placeholder("Chercher…").wait_for()
    sans_debordement(page)
    assert erreurs == []


@pytest.mark.parametrize("taille", TAILLES)
def test_a_traiter(navigateur, adresse, taille):
    page, erreurs = ouvrir(navigateur, adresse, taille, "#/a-traiter")
    page.get_by_role("button", name="Invités sans fiche").wait_for()
    page.get_by_role("button", name="Anniversaires proches").click()
    page.get_by_text("Ajouter au mot des hôtes").first.wait_for()
    sans_debordement(page)
    assert erreurs == []


@pytest.mark.parametrize("taille", TAILLES)
@pytest.mark.parametrize("chemin, titre", [("#/connexion", "Connexion"), ("#/reglages", "Réglages")])
def test_connexion_et_reglages(navigateur, adresse, taille, chemin, titre):
    page, erreurs = ouvrir(navigateur, adresse, taille, chemin)
    page.get_by_role("heading", name=titre, exact=True).wait_for()
    if titre == "Réglages":
        page.get_by_role("heading", name="Les publications", exact=True).wait_for()
        assert page.get_by_role("heading", name="Top 5 culturel").count() == 0            # 0.37.0 : dans Connexion
        assert page.get_by_role("heading", name="Banque d'inspiration").count() == 0
    sans_debordement(page)
    assert erreurs == []


@pytest.mark.parametrize("taille", TAILLES)
def test_a_traiter_avec_carnet(navigateur, adresse, taille):
    """Invité sans fiche : ce que carnet sait est dit ; la fiche propose le contact de carnet."""
    page, erreurs = ouvrir(navigateur, adresse, taille, "#/a-traiter")
    page.get_by_text("Carnet : le 3 mai, année inconnue").wait_for()
    page.get_by_role("button", name="Créer la fiche").first.click()
    page.get_by_role("group", name="Contacts de carnet").get_by_role("button").first.click()
    page.get_by_text("année inconnue : complète la date").wait_for()
    sans_debordement(page)
    assert erreurs == []


@pytest.mark.parametrize("taille", TAILLES)
def test_reglages_restaurer(navigateur, adresse, taille):
    """Restaurer les réglages : dates de l'Anneau simulé, différences avant → sauvegardé (rien n'est confirmé ici)."""
    page, erreurs = ouvrir(navigateur, adresse, taille, "#/reglages")
    page.get_by_role("heading", name="Restaurer les réglages").wait_for()
    page.get_by_role("button", name="Voir les sauvegardes").click()
    page.get_by_label("Sauvegarde du").wait_for()
    page.get_by_role("list", name="Différences").get_by_text("La Gazette d'avant").wait_for()
    page.get_by_role("button", name="Restaurer", exact=True).wait_for()
    sans_debordement(page)
    assert erreurs == []


@pytest.mark.parametrize("taille", TAILLES)
def test_la_recidive(navigateur, adresse, taille):
    """0.9 : Lou Martin revient (démo) : La Récidive N° 2 dans Livrets, puis sa relecture et son aperçu."""
    page, erreurs = ouvrir(navigateur, adresse, taille)
    page.get_by_text("La Récidive N° 2").first.wait_for()
    page.locator("a[href^='#/recidive/']").first.click()
    page.get_by_role("heading", name="Lou Martin").wait_for()
    assert page.locator("textarea[aria-label^='Légende']").count() >= 6          # 3 récentes + 4 anciens scandales (une retirée au 1er passage)
    titre_photo = page.locator("[role=group][aria-label^='Gestes : Photo']").first.get_attribute("aria-label").removeprefix("Gestes : ")
    maintenir(page, geste(page, titre_photo, "Refuser"), taille)                  # 0.17 : geste « Refuser » (appui maintenu)
    page.get_by_role("button", name="Enregistrer", exact=True).click()
    page.get_by_text("Enregistré.").wait_for()
    page.frame_locator("iframe[title='Aperçu de La Récidive']").get_by_text("Elle est revenue, nous aussi").first.wait_for()   # l'aperçu se recharge
    sans_debordement(page)
    assert erreurs == []


@pytest.mark.parametrize("taille", TAILLES)
def test_supprimer_cette_edition_0341(navigateur, adresse, taille):
    """0.34.1 : « Supprimer cette édition » demande une confirmation explicite (case « Retirer aussi le séjour » si le séjour
    ne porte aucun journal approuvé) ; ici on annule, la démo reste intacte."""
    page, erreurs = ouvrir(navigateur, adresse, taille)
    page.get_by_text("La Récidive N° 2").first.wait_for()
    page.locator("a[href^='#/recidive/']").first.click()
    page.get_by_role("heading", name="Lou Martin").wait_for()
    page.get_by_role("button", name="Supprimer cette édition").click()
    boite = page.get_by_role("alertdialog", name="Supprimer cette édition")
    boite.wait_for()
    assert "Une copie de la base est faite avant" in boite.inner_text()
    boite.get_by_role("button", name="Supprimer", exact=True).wait_for()          # 0.37.0 : appui maintenu, plus de « Oui, supprimer »
    sans_debordement(page)
    boite.get_by_role("button", name="Annuler").click()
    page.get_by_role("button", name="Supprimer cette édition").wait_for()
    assert erreurs == []


@pytest.mark.parametrize("taille", TAILLES)
def test_titres_proposes_par_l_ia(navigateur, adresse, taille):
    """0.9.1 : décrire la photo de la une, demander 5 titres, en choisir un."""
    page, erreurs = ouvrir(navigateur, adresse, taille)
    page.locator("a[href^='#/recidive/']").first.click()
    page.get_by_role("heading", name="Lou Martin").wait_for()
    page.fill("input[aria-label='Description de la photo de la une']", "Lou sur une plage, lunettes de soleil")
    entete(page).get_by_role("button", name="IA", exact=True).click()    # bouton du haut : tous les textes décrits
    # 0.12 : les photos ont un album parlant dans la démo, l'IA leur propose aussi des légendes : la une d'abord
    une = page.get_by_role("region", name="Une").get_by_text("« Les vacances secrètes de Lou »")
    une.wait_for()
    une.click()
    assert page.locator("input[placeholder='Lou Martin revient !']").input_value() == "Les vacances secrètes de Lou"
    sans_debordement(page)
    assert erreurs == []


@pytest.mark.parametrize("taille", TAILLES)
def test_photo_page_4_de_la_gazette(navigateur, adresse, taille):
    """0.13 : choisir une des photos d'Immich proposées pour la page 4, demander 5 légendes, en prendre une."""
    page, erreurs = ouvrir(navigateur, adresse, taille, "#/livret/2")
    page.get_by_role("heading", name="Lou Martin").wait_for()
    photos = page.get_by_role("radiogroup", name="Photo de la page 4")
    if not photos.is_visible():
        page.get_by_role("button", name="Chercher dans Immich").click()
    photos.locator("[aria-checked='false']").first.click()          # une autre que celle déjà choisie
    page.get_by_role("radiogroup", name="Cadrage").wait_for()
    page.get_by_role("button", name="5 légendes").click()
    leg = page.get_by_role("list", name="Légendes proposées").get_by_role("button").first
    leg.wait_for()
    leg.click()
    assert page.get_by_placeholder("(vide : pas de légende)").input_value() != ""
    page.get_by_placeholder("Bienvenue, Lou !").wait_for()
    sans_debordement(page)
    assert erreurs == []


@pytest.mark.parametrize("taille", TAILLES)
def test_bouton_ia_de_la_gazette(navigateur, adresse, taille):
    """0.14 : le bouton « IA » du haut demande les aides de tous les blocs ; les propositions s'affichent sous chacun."""
    page, erreurs = ouvrir(navigateur, adresse, taille, "#/livret/1")
    page.get_by_role("heading", name="Camille Fabre").wait_for()
    entete(page).get_by_role("button", name="IA", exact=True).click()
    page.get_by_text("Propositions prêtes").wait_for(timeout=60000)
    titres = page.get_by_role("list", name="Propositions de l'IA : Titres").first
    titres.wait_for()
    titres.get_by_role("button").nth(1).click()                 # la première ligne est « Fermer »
    page.get_by_role("button", name="Enregistrer", exact=True).wait_for()
    sans_debordement(page)
    assert erreurs == []


@pytest.mark.parametrize("taille", TAILLES)
def test_page_trop_pleine_encadree_en_rouge(navigateur, adresse, taille):
    """0.15.2 : une page de La Récidive qui déborde à l'impression : ses réglages sont encadrés en rouge, avec un message."""
    page, erreurs = ouvrir(navigateur, adresse, taille)
    page.locator("a[href^='#/recidive/']").first.click()
    page.get_by_role("heading", name="Lou Martin").wait_for()
    mot = page.get_by_role("textbox", name="Mot des hôtes")
    mot.fill(("Un très long mot des hôtes qui ne tiendra jamais sur la page, même en tout petit. " * 30).strip())
    page.get_by_role("button", name="Enregistrer", exact=True).click()
    page.get_by_role("alert").filter(has_text="Page 4 trop pleine").wait_for()
    assert "border-destructive" in page.get_by_role("region", name="Page 4").get_attribute("class")
    sans_debordement(page)
    assert erreurs == []



@pytest.mark.parametrize("taille", TAILLES)
def test_valider_chaque_element_puis_approuver(navigateur, adresse, taille):
    """0.17 : chaque élément a Valider, IA, Changer (et Refuser s'il est facultatif) ; validé, il disparaît ;
    tout validé, il ne reste que le gros bouton Approuver."""
    page, erreurs = ouvrir(navigateur, adresse, taille)
    page.locator("a[href^='#/recidive/']").first.click()
    page.get_by_role("heading", name="Lou Martin").wait_for()
    page.get_by_text("Montrer aussi les validés").or_(page.get_by_text("Revoir les éléments validés")).first.wait_for()
    if page.get_by_text("Revoir les éléments validés").is_visible():
        page.get_by_text("Revoir les éléments validés").click()
    else:
        page.get_by_label("Montrer aussi les validés").check()
    # Un mot court (un autre essai a pu remplir la page 4 jusqu'à déborder)
    page.get_by_role("textbox", name="Mot des hôtes").fill("Bienvenue, Lou.")
    page.get_by_role("button", name="Enregistrer", exact=True).click()
    page.get_by_text("Enregistré.").wait_for()
    titre_une = "La une : N°, accroche, gros titre, macaron"
    gestes_une = page.get_by_role("group", name=f"Gestes : {titre_une}", exact=True)
    assert gestes_une.get_by_role("menuitem", name="Refuser").count() == 0 and gestes_une.get_by_role("button", name="Refuser").count() == 0   # obligatoire
    assert geste(page, titre_une, "Un autre gros titre").count() == 1
    page.keyboard.press("Escape")
    page.get_by_label("Montrer aussi les validés").evaluate("e => { if (e.checked) e.click() }")
    sel = "[role=group][aria-label^='Gestes :'] button[aria-label='Valider']"
    for _ in range(40):                                  # valider tout ce qui reste, un élément après l'autre
        boutons = page.locator(sel)
        if boutons.count() == 0:
            break
        n = boutons.count()
        boutons.first.click()
        try:
            page.wait_for_function("([sel, n]) => document.querySelectorAll(sel).length < n", arg=[sel, n], timeout=8000)
        except Exception:
            raise AssertionError(f"il reste {page.locator(sel).count()} élément(s) à valider")
    page.get_by_text("Tout est validé.").wait_for()
    assert entete(page).get_by_role("button", name="Approuver", exact=True).is_visible()          # le seul bouton plein, en haut
    page.get_by_text("Revoir les éléments validés").click()
    page.get_by_role("group", name=titre_une, exact=True).wait_for()
    sans_debordement(page)
    assert erreurs == []


@pytest.mark.parametrize("taille", TAILLES)
def test_archives_et_simulation(navigateur, adresse, taille):
    """0.20 : la page Archives s'ouvre ; Réglages › Simuler crée une Récidive d'essai, qu'on supprime."""
    page, erreurs = ouvrir(navigateur, adresse, taille, "#/archives")
    page.get_by_role("heading", name="Archives").wait_for()
    page.get_by_label("Chercher un nom").wait_for()
    page.goto(adresse + "/#/reglages")
    page.get_by_role("heading", name="Simuler une publication").wait_for()
    page.get_by_label("Contact de carnet").fill("lou")             # 0.24 : choisi dans les contacts de carnet
    page.get_by_role("list", name="Contacts de carnet").get_by_role("button", name="Lou Martin").click()
    page.get_by_role("button", name="Simuler", exact=True).click()
    page.get_by_text("Récidive d'essai (simulation)").wait_for()
    maintenir(page, page.get_by_role("button", name="Supprimer l'essai"), taille)
    page.get_by_role("heading", name="Simuler une publication").wait_for()
    sans_debordement(page)
    assert erreurs == []


@pytest.mark.parametrize("taille", TAILLES)
def test_livrets_sans_nouvelle_fiche_avec_sejour_annule(navigateur, adresse, taille):
    """0.24 : plus de bouton « Nouvelle fiche » ; « Séjour annulé » sur les séjours pas encore commencés."""
    page, erreurs = ouvrir(navigateur, adresse, taille)
    page.get_by_role("region", name="Séjours à venir").wait_for()
    assert page.get_by_role("button", name="Nouvelle fiche").count() == 0
    assert page.get_by_role("button", name="Séjour annulé").count() >= 1
    sans_debordement(page)
    assert erreurs == []


@pytest.mark.parametrize("taille", TAILLES)
def test_connexion_ia_du_pc(navigateur, adresse, taille):
    """0.20.2 : la tuile « IA du PC » ouvre la marche à suivre : réglages, démarrage normal, pannes avec commandes.
    0.29 : fiche commune (contrat 3) ; le guide est celui d'ollama.guide, tel quel."""
    page, erreurs = ouvrir(navigateur, adresse, taille, "#/connexion")
    page.get_by_role("button", name="IA du PC").click()
    panneau = page.get_by_role("article", name="IA du PC")
    panneau.get_by_role("heading", name="Allumer normalement").wait_for()
    panneau.get_by_role("heading", name="En cas de problème").wait_for()
    panneau.get_by_text("PC joignable, mais le modèle").click()            # une panne se déplie
    panneau.get_by_text("ollama list").first.wait_for()
    panneau.get_by_text("Installation (une seule fois").click()
    panneau.get_by_text("setx OLLAMA_HOST 0.0.0.0").wait_for()
    panneau.scroll_into_view_if_needed()
    if __import__("os").environ.get("CAPTURES"):
        page.screenshot(path=f"{__import__('os').environ['CAPTURES']}/gazette-ia-{taille}.png", full_page=True)
    sans_debordement(page)
    assert erreurs == []


@pytest.mark.parametrize("taille", TAILLES)
def test_autres_propositions_second_modele(navigateur, adresse, taille):
    """0.22 : après 5 titres (modèle habituel), « Autres propositions (qwen) » refait la demande avec le second modèle :
    les nouvelles propositions remplacent les anciennes et le modèle utilisé est indiqué dessous."""
    page, erreurs = ouvrir(navigateur, adresse, taille)
    page.locator("a[href^='#/recidive/']").first.click()
    page.get_by_role("heading", name="Lou Martin").wait_for()
    # un essai précédent a pu tout valider : montrer aussi les éléments validés
    page.get_by_text("Montrer aussi les validés").or_(page.get_by_text("Revoir les éléments validés")).first.wait_for()
    if page.get_by_text("Revoir les éléments validés").is_visible():
        page.get_by_text("Revoir les éléments validés").click()
    else:
        page.get_by_label("Montrer aussi les validés").check()
    une = page.get_by_role("region", name="Une")
    une.locator("input[aria-label='Description de la photo de la une']").fill("Lou sur une plage, lunettes de soleil")
    une.get_by_role("button", name="5 titres").click()
    une.get_by_text("« Les vacances secrètes de Lou »").wait_for()
    une.get_by_text("Modèle : mistral-nemo").wait_for()
    une.get_by_role("button", name="Autres propositions (qwen)").click()
    une.get_by_text("« La vérité éclate sur la plage »").wait_for()
    une.get_by_text("Modèle : qwen2.5:14b").wait_for()
    assert une.get_by_text("« Les vacances secrètes de Lou »").count() == 0          # remplacées, comme une nouvelle demande
    sans_debordement(page)
    assert erreurs == []


@pytest.mark.parametrize("taille", TAILLES)
def test_autres_propositions_absent_sans_reglage(navigateur, adresse, taille):
    """0.22 : réglage « Second modèle de l'IA » vide : pas de bouton « Autres propositions » (Gazette, légende de la photo)."""
    page, erreurs = ouvrir(navigateur, adresse, taille, "#/livret/2")
    page.get_by_role("heading", name="Lou Martin").wait_for()
    poser = "async (v) => (await fetch('/api/reglages', {method: 'PUT', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({modele_second: v})})).status"
    assert page.evaluate(poser, "") == 200
    try:
        page.reload()
        page.get_by_role("heading", name="Lou Martin").wait_for()
        photos = page.get_by_role("radiogroup", name="Photo de la page 4")
        if not photos.is_visible():
            page.get_by_role("button", name="Chercher dans Immich").click()
        if not page.get_by_role("radiogroup", name="Cadrage").is_visible():
            photos.locator("[aria-checked='false']").first.click()
        page.get_by_role("button", name="5 légendes").click()
        legendes = page.get_by_role("list", name="Légendes proposées")
        legendes.get_by_text("Modèle : mistral-nemo").wait_for()
        assert legendes.get_by_role("button", name="Autres propositions").count() == 0
    finally:
        assert page.evaluate(poser, "qwen2.5:14b") == 200
    sans_debordement(page)
    assert erreurs == []


# ---------------------------------------------------------------- 0.23 : fiche complète d'une personne

def _ouvrir_fiche_de_lou(navigateur, adresse, taille):
    page, erreurs = ouvrir(navigateur, adresse, taille)
    page.locator("a[href^='#/recidive/']").first.click()
    page.get_by_role("heading", name="Lou Martin").wait_for()
    page.get_by_role("link", name="Fiche complète").first.click()
    page.get_by_text("Fiche complète · pour les publications").wait_for()
    page.get_by_role("region", name="Jauge").wait_for()
    return page, erreurs


def _jauge(page) -> int:
    return int(page.get_by_role("progressbar", name="Pépites").get_attribute("aria-valuenow"))


@pytest.mark.parametrize("taille", TAILLES)
def test_fiche_complete(navigateur, adresse, taille):
    """Depuis La Récidive : rubriques repliables, exemples, suggestion → pépite, vrac rangé, jauge, interdits masqués."""
    from app import main
    page, erreurs = _ouvrir_fiche_de_lou(navigateur, adresse, taille)
    for famille in ("Vie et entourage", "Goûts et passions", "Caractère et manies", "Histoires", "Pour les journaux"):
        page.get_by_role("region", name=famille).wait_for()
    # sujets interdits masqués par défaut
    interdits = page.get_by_role("region", name="Sujets interdits")
    assert interdits.get_by_text("Le concours de chant raté").count() == 0
    interdits.get_by_role("button", name="Afficher").click()
    interdits.get_by_text("Le concours de chant raté").wait_for()
    interdits.get_by_role("button", name="Masquer").click()
    # déjà connu (carnet, Sillage) : une suggestion grisée devient une pépite d'un geste
    connu = page.get_by_role("region", name="Déjà connu")
    connu.get_by_text("Tour de Corse à vélo (2018)").or_(page.get_by_text("Tour de Corse à vélo (2018)")).first.wait_for()
    avant = _jauge(page)
    connu.get_by_role("button", name="Ajouter").first.click()
    page.wait_for_function(f"document.querySelector('[aria-label=Pépites]').getAttribute('aria-valuenow') == '{avant + 1}'")
    # une rubrique repliable : un exemple à toucher remplit le champ
    page.get_by_role("region", name="Caractère et manies").get_by_text("Peurs et phobies", exact=True).click()
    page.get_by_role("group", name="Exemples pour Peurs et phobies").get_by_role("button").first.click()
    assert page.get_by_label("Nouvelle pépite : Peurs et phobies").input_value() == "Peur des araignées"
    # vrac : rangé par mots-clés, modifiable avant d'ajouter
    texte = f"Déteste les endives ({taille})"
    page.get_by_label("Ligne vrac").fill(texte)
    page.wait_for_function("document.querySelector('[aria-label=\"Rubrique de la ligne vrac\"]')?.value === 'plats-detestes'")
    page.get_by_role("region", name="Vrac").get_by_role("button", name="Ajouter").click()
    page.get_by_text("Ajouté dans « Plats détestés ».").wait_for()
    page.wait_for_function(f"document.querySelector('[aria-label=Pépites]').getAttribute('aria-valuenow') == '{avant + 2}'")
    assert any(p["texte"] == texte for p in main.ETAT["carnet"]._fiche.personnes["pm-demo-lou"]["pepites"])
    sans_debordement(page)
    assert erreurs == []


@pytest.mark.parametrize("taille", TAILLES)
def test_fiche_contact_introuvable(navigateur, adresse, taille):
    """Camille Fabre n'est pas dans carnet : message clair, rien à écrire."""
    page, erreurs = ouvrir(navigateur, adresse, taille, "#/fiche/1")
    page.get_by_text("carnet ne trouve pas cette personne").wait_for()
    assert page.get_by_label("Ligne vrac").count() == 0
    sans_debordement(page)
    assert erreurs == []


@pytest.mark.parametrize("taille", TAILLES)
def test_fiche_carnet_arrete_lecture_seule(navigateur, adresse, taille):
    """carnet arrêté : la dernière fiche lue s'affiche en lecture seule, « carnet injoignable »."""
    from app import main
    page, erreurs = _ouvrir_fiche_de_lou(navigateur, adresse, taille)
    faux = main.ETAT["carnet"]._fiche
    faux.arrete = True
    try:
        page.reload()
        page.get_by_text("carnet injoignable : fiche en lecture seule").wait_for()
        page.get_by_role("region", name="Goûts et passions").get_by_text("Plats aimés", exact=True).click()
        page.get_by_text("Adore les cannelés").wait_for()
        assert page.get_by_label("Ligne vrac").count() == 0 and page.get_by_role("button", name="Ajouter").count() == 0
        sans_debordement(page)
    finally:
        faux.arrete = False
    assert erreurs == []


def ouvrir_tuile(page, identifiant):
    """Connexion : ouvre la fiche d'un service (tuile) et rend le bloc « ce qui est propre à ce lien » placé dessous."""
    page.get_by_role("heading", name="Connexion", exact=True).wait_for()
    page.locator(f"#tuile-{identifiant}").click()
    page.locator("#fiche-ouverte").wait_for()
    return page.locator("#extras-connexion")


@pytest.mark.parametrize("taille", TAILLES)
def test_banque_d_inspiration(navigateur, adresse, taille):
    """0.37.0 : la Banque d'inspiration est dans Connexion, sous sa fiche (import, export, Vider maintenu), puis « Banque »
    dans La Récidive."""
    page, erreurs = ouvrir(navigateur, adresse, taille, "#/connexion")
    extras = ouvrir_tuile(page, "banque-inspiration")
    zone = extras.get_by_role("region", name="Banque d'inspiration : importer, exporter, vider")
    zone.wait_for()
    assert page.locator("#fiche-ouverte").bounding_box()["y"] < zone.bounding_box()["y"]                    # sous la fiche
    contenu = ("# RUMEURS\n- Selon nos informations, {prenom} aurait tenté d'adopter un rond-point.\n"
               "- D'après le facteur, {prenom} parlerait couramment le langage des chèvres.\n"
               "# TITRES\n- {prenom} démasqué{e} au rayon fromages\n")
    zone.get_by_label("Fichier de la banque").set_input_files(
        files=[{"name": "banque.txt", "mimeType": "text/plain", "buffer": contenu.encode()}])
    zone.get_by_text("banque.txt :").wait_for()
    assert zone.get_by_role("link", name="Exporter").is_visible() and zone.get_by_role("button", name="Importer").is_visible()
    sans_debordement(page)
    page.goto(page.url.split("#")[0] + "#/livrets")
    page.locator("a[href^='#/recidive/']").first.click()
    page.get_by_role("heading", name="Lou Martin").wait_for()
    rumeurs = page.get_by_role("region", name="Rumeurs")
    if not rumeurs.is_visible():                      # validées par un test précédent : les montrer
        revoir = page.get_by_role("button", name="Revoir les éléments validés")
        if revoir.count():
            revoir.click()
        else:
            page.get_by_label("Montrer aussi les validés").check()
    rumeurs.get_by_role("button", name="Banque").click()
    page.get_by_text("aurait tenté d'adopter un rond-point").first.wait_for()
    sans_debordement(page)
    assert erreurs == []


@pytest.mark.parametrize("taille", TAILLES)
def test_vider_la_banque_et_le_top5_dans_connexion_en_appui_maintenu(navigateur, adresse, taille):
    """0.37.0 : « Vider » et « Tout vider » (Banque) et « Vider » (Top 5, après un import) sont des gestes maintenus, de la
    même taille que les autres boutons de la ligne ; un clic court ne vide rien."""
    page, erreurs = ouvrir(navigateur, adresse, taille, "#/connexion")
    extras = ouvrir_tuile(page, "banque-inspiration")
    zone = extras.get_by_role("region", name="Banque d'inspiration : importer, exporter, vider")
    zone.get_by_label("Fichier de la banque").set_input_files(
        files=[{"name": "vider.txt", "mimeType": "text/plain", "buffer": b"# RUMEURS\n- {prenom} a perdu un pari contre un canard.\n"}])
    zone.get_by_text("vider.txt :").wait_for()
    tout = zone.get_by_role("button", name="Tout vider")
    tout.wait_for()
    hauteurs = {round(b.bounding_box()["height"]) for b in (tout, zone.get_by_role("button", name="Importer"))}
    assert len(hauteurs) == 1                                                       # même taille que Importer
    if taille == "pc":
        tout.click()                                                                # un clic court ne fait rien
        page.wait_for_timeout(300)
        assert tout.is_visible()
    maintenir(page, tout, taille)
    zone.get_by_text("retiré").wait_for()
    assert zone.get_by_role("button", name="Tout vider").count() == 0
    # Top 5 : importé puis vidé (revient au fichier livré)
    page.goto(adresse + "/#/connexion")
    extras = ouvrir_tuile(page, "top5-culturel")
    haut = extras.get_by_role("region", name="Top 5 culturel : importer, télécharger, vider")
    haut.wait_for()
    for nom in ("Télécharger le fichier", "Copier le prompt", "Importer"):
        assert haut.get_by_role("button", name=nom).or_(haut.get_by_role("link", name=nom)).first.is_visible()
    sans_debordement(page)
    assert erreurs == []


@pytest.mark.parametrize("taille", TAILLES)
def test_edition_speciale_eurovision(navigateur, adresse, taille):
    """0.28 : À traiter › Good Evening Europe! ouvre le numéro de la finale ; relecture, aperçu, nouveau tirage."""
    page, erreurs = ouvrir(navigateur, adresse, taille, "#/a-traiter")
    page.get_by_role("button", name="Good Evening Europe!").click()
    page.get_by_role("link", name="Finale de démonstration · N° 2027 · Eurovision · Finale").click()
    page.get_by_role("heading", name="Finale de démonstration").wait_for()
    page.get_by_text("Le plus proche du vrai : Barnabé, à 4 places en moyenne du vrai classement").wait_for()
    page.get_by_role("group", name="Images de l'évènement", exact=True).wait_for()
    page.get_by_title("Aperçu de l'édition spéciale").wait_for()
    page.get_by_role("button", name="Nouveau tirage").click()
    page.get_by_text("Entendu dans le salon").wait_for()
    sans_debordement(page)
    # La demi-finale : livret « qualifiés »
    page.goto(adresse + "/#/a-traiter")
    page.get_by_role("button", name="Good Evening Europe!").click()
    page.get_by_role("link", name="Première demi-finale de démonstration · N° 2027 · Eurovision · 1re demi-finale").click()
    page.get_by_text("livret « qualifiés »").first.wait_for()
    page.get_by_role("group", name="Rendez-vous samedi", exact=True).wait_for()
    sans_debordement(page)
    assert erreurs == []


@pytest.mark.parametrize("taille", TAILLES)
def test_eurovision_simuler_et_connexion(navigateur, adresse, taille):
    """0.28 : Réglages › Simuler fait un numéro d'essai d'une soirée de Douze points ; Connexion montre Douze points."""
    page, erreurs = ouvrir(navigateur, adresse, taille, "#/reglages")
    page.get_by_role("button", name="Lire les soirées de Douze points").click()
    page.get_by_label("Soirée Douze points", exact=True).select_option("1")
    page.get_by_role("button", name="Simuler", exact=True).last.click()
    page.get_by_text("Numéro d'essai (simulation)").wait_for()
    maintenir(page, page.get_by_role("button", name="Supprimer l'essai"), taille)
    page.get_by_role("heading", name="Simuler une publication").wait_for()
    page.get_by_role("heading", name="Le livret Eurovision (Douze points)").wait_for()
    page.goto(adresse + "/#/connexion")
    page.get_by_role("button", name="Douze points").click()
    page.get_by_text("soirées Eurovision clôturées").wait_for()
    sans_debordement(page)
    assert erreurs == []


@pytest.mark.parametrize("taille", TAILLES)
def test_connexion_paperless(navigateur, adresse, taille):
    """0.30 : numéros envoyés à Paperless (simulé dans la démo) ; 0.37.0 : sous la fiche de Paperless, dans Connexion."""
    page, erreurs = ouvrir(navigateur, adresse, taille, "#/connexion")
    sec = ouvrir_tuile(page, "paperless").locator("section[data-extras=paperless]")
    sec.wait_for()
    page.locator("#fiche-ouverte").get_by_role("button", name="Envoyer les numéros déjà approuvés").wait_for()     # le geste est sur la fiche
    hauteurs = {round(b.bounding_box()["height"]) for b in sec.locator("[data-slot=button], .bm button").all() if b.is_visible()}
    assert len(hauteurs) <= 1, hauteurs                                                                         # une seule taille de bouton
    sans_debordement(page)
    assert not erreurs


@pytest.mark.parametrize("taille", TAILLES)
def test_livret_pas_prepare_sans_ecran_fige(navigateur, adresse, taille):
    """0.31.4 : un livret vide (jamais préparé, ou remis à zéro par une annulation) montrait « Lecture… » sans fin
    (erreur de page) : il dit maintenant qu'il n'est pas préparé et propose de le préparer ou de supprimer la fiche."""
    from app import main
    b = main.ETAT["base"]
    pid = b.creer_personne("Noé Vide", "Noé", "1991-05-05")
    try:
        page, erreurs = ouvrir(navigateur, adresse, taille, f"#/livret/{pid}")
        page.get_by_text("Cette Gazette n'est pas préparée.").wait_for()
        page.get_by_role("button", name="Préparer la Gazette").wait_for()
        page.get_by_role("button", name="Supprimer la fiche").wait_for()
        # 0.37.0 : un refus du serveur à la suppression est dit sous les boutons (jamais une erreur de page muette)
        page.route("**/api/personnes/*", lambda route: route.fulfill(status=409, content_type="application/json",
                                                                       body='{"detail": "Refus de démonstration."}') if route.request.method == "DELETE" else route.continue_())
        maintenir(page, page.get_by_role("button", name="Supprimer la fiche"), taille)
        page.get_by_text("Refus de démonstration.").wait_for()
        sans_debordement(page)
        assert erreurs == []
    finally:
        b.supprimer_personne(pid)


@pytest.mark.parametrize("taille", TAILLES)
def test_bandeau_filtre_incomplet_0315(navigateur, adresse, taille):
    """0.31.5 : une réponse qui porte l'en-tête du filtre incomplet affiche le bandeau orange ; « fermer » le retire."""
    from urllib.parse import quote
    page, erreurs = ouvrir(navigateur, adresse, taille)
    message = "sujets interdits d'une personne du numéro non lus (carnet injoignable (connexion refusée))"

    def avec_entete(route):
        r = route.fetch()
        route.fulfill(response=r, headers={**r.headers, "x-gazette-filtre-incomplet": quote(message)})
    page.route("**/api/livrets**", avec_entete)
    page.reload()
    bandeau = page.get_by_role("alert").filter(has_text="Filtre des sujets interdits incomplet")
    bandeau.wait_for()
    assert "carnet injoignable" in bandeau.inner_text()
    sans_debordement(page)
    bandeau.get_by_role("button", name="Fermer").click()
    assert page.get_by_role("alert").filter(has_text="Filtre des sujets interdits incomplet").count() == 0
    assert erreurs == []


@pytest.mark.parametrize("taille", TAILLES)
def test_a_traiter_ouvert_sur_une_tuile_par_l_anneau(navigateur, adresse, taille):
    """Contrat 4 : « #/a-traiter?tuile=<id> » ouvre l'écran « À traiter », la tuile existe, aucune erreur de page."""
    page, erreurs = ouvrir(navigateur, adresse, taille, "#/a-traiter?tuile=anniversaires")
    page.get_by_role("heading", name="À traiter", exact=True).wait_for()
    page.locator("#anniversaires").wait_for()
    page.get_by_text("Ajouter au mot des hôtes").first.wait_for()       # la liste de la tuile est ouverte
    sans_debordement(page)
    assert erreurs == []


@pytest.mark.parametrize("taille", TAILLES)
def test_liste_de_plus_de_5_elements_repliee_puis_ouverte_au_clic_0360(navigateur, adresse, taille):
    """0.36.0 : Réglages › Essais en cours : avec 6 essais la liste est repliée au départ, un clic l'ouvre ;
    avec 5 ou moins elle est ouverte (aucune mémoire de l'état)."""
    page, erreurs = ouvrir(navigateur, adresse, taille, "#/reglages")
    page.get_by_role("heading", name="Simuler une publication").wait_for()
    page.evaluate("""async () => { for (let i = 0; i < 6; i++) await fetch('/api/essais', {method: 'POST',
        headers: {'Content-Type': 'application/json'}, body: JSON.stringify({personne_id: 1, journal: 'gazette'})}) }""")
    page.reload()
    bloc = page.locator("details[data-repliable]", has=page.locator("summary", has_text="Essais en cours"))
    bloc.wait_for()
    assert int(bloc.locator("summary span[aria-label]").first.inner_text()) == 6
    assert bloc.get_attribute("open") is None
    assert not bloc.locator("li").first.is_visible()
    bloc.locator("summary").click()
    assert bloc.get_attribute("open") is not None
    assert bloc.locator("li").first.is_visible()
    assert bloc.locator("summary").bounding_box()["height"] >= 44
    sans_debordement(page)
    for restant in (5, 4):                                          # 6 → 4 essais : au rechargement, la liste est ouverte
        maintenir(page, bloc.get_by_role("button", name="Supprimer").first, taille)
        page.wait_for_function(compte_essais("=="), arg=restant)
    page.reload()
    bloc = page.locator("[data-repliable]", has_text="Essais en cours")           # 5 ou moins : un bloc sans flèche, liste ouverte
    bloc.wait_for()
    assert bloc.locator("summary").count() == 0 and bloc.locator("li").first.is_visible()
    assert bloc.get_by_role("button", name="Supprimer").count() == 4
    while bloc.get_by_role("button", name="Supprimer").count():     # on nettoie : la démo est partagée entre les tests
        n = bloc.get_by_role("button", name="Supprimer").count()
        maintenir(page, bloc.get_by_role("button", name="Supprimer").first, taille)
        page.wait_for_function(compte_essais("<"), arg=n)
    assert erreurs == []


# ================================================================ 0.37.0 : la charte (pilote Projectionniste), écran par écran

from app import __version__ as VERSION     # noqa: E402

ISO = re.compile(r"\d{4}-\d{2}-\d{2}")


def titre_h1(page):
    return page.get_by_role("main").get_by_role("heading", level=1).inner_text()


@pytest.mark.parametrize("taille", TAILLES)
def test_ordre_du_menu_rail_et_changelog(navigateur, adresse, taille):
    page, erreurs = ouvrir(navigateur, adresse, taille)
    entrees = page.locator("nav[aria-label=Sections] > a")
    noms = [e.get_attribute("aria-label") for e in entrees.all()]
    assert [re.sub(r", \d+$", "", n) for n in noms] == ["À traiter", "Livrets", "Archives", "Connexion", "Réglages"]
    assert re.fullmatch(r"À traiter, \d+", noms[0])                                       # le nombre à décider, dit au lecteur d'écran
    assert page.locator("nav[aria-label=Sections] > a[aria-current=page]").get_attribute("aria-label") == "Livrets"
    for chemin in ("#/livrets", "#/a-traiter", "#/archives", "#/connexion", "#/reglages"):
        page.goto(adresse + "/" + chemin)
        page.get_by_role("main").get_by_role("heading", level=1).wait_for()
        assert page.get_by_role("main").locator("header p.etiquette").count() == 0      # aucun surtitre sur les écrans du menu
    assert page.evaluate("getComputedStyle(document.body).backgroundColor") == "rgb(21, 19, 17)"        # toujours sombre
    rail = page.get_by_role("navigation", name="Sections")
    if taille == "pc":
        assert rail.locator("img[src='/icone.svg']").is_visible()                       # l'icône de l'appli, puis son nom
        assert rail.get_by_text("Gazette", exact=True).first.is_visible()
        assert texte(rail.locator("[data-version]")).strip() == f"Gazette {VERSION}"
        rail.locator("[data-version]").click()
        dialogue = page.get_by_role("dialog")
        dialogue.get_by_role("heading", name=re.compile("^Nouveautés")).wait_for()
        dialogue.get_by_text(VERSION).first.wait_for()                                  # le changelog se lit à l'ouverture
        page.keyboard.press("Escape")
        dialogue.wait_for(state="detached")
        assert page.evaluate("document.activeElement.hasAttribute('data-version')")      # le focus revient sur la version
    else:
        assert not rail.locator("img").is_visible()
        page.goto(adresse + "/#/reglages")
        page.get_by_role("button", name=f"Nouveautés de la version {VERSION}").click()
        page.get_by_role("dialog").get_by_role("heading", name=re.compile("^Nouveautés")).wait_for()
    sans_debordement(page)
    assert erreurs == []
    page.close()


def test_ouverture_sur_livrets_et_adresses_precises(navigateur, adresse):
    page, erreurs = ouvrir(navigateur, adresse, "pc")
    page.goto(adresse + "/")                                                             # adresse vide : l'écran principal
    assert titre_h1(page) == "Livrets"
    page.goto(adresse + "/#/reglages")
    assert titre_h1(page) == "Réglages"                                                  # adresse précise : cet écran
    page.goto(adresse + "/#/a-traiter?tuile=anniversaires")                              # contrat 4 : l'Anneau ouvre À traiter
    assert titre_h1(page) == "À traiter"
    assert erreurs == []
    page.close()


def adresses_publications(page):
    """Les adresses d'une Gazette, d'une Récidive et d'un livret Eurovision de la démo (lues dans les écrans)."""
    page.goto(page.url.split("#")[0] + "#/livrets")
    recidive = page.locator("a[href^='#/recidive/']").first
    recidive.wait_for()
    a_recidive = recidive.get_attribute("href")
    page.goto(page.url.split("#")[0] + "#/a-traiter")
    page.get_by_role("button", name="Good Evening Europe!").click()
    lien = page.get_by_role("link", name="Finale de démonstration · N° 2027 · Eurovision · Finale")
    lien.wait_for()
    return {"gazette": "#/livret/1", "recidive": a_recidive, "eurovision": lien.get_attribute("href")}


def mesures_entete(page):
    return page.evaluate("""() => {
        const q = (s) => { const e = document.querySelector(s); if (!e) return null; const r = e.getBoundingClientRect();
          return { x: Math.round(r.x), y: Math.round(r.y), r: Math.round(r.right), b: Math.round(r.bottom), h: Math.round(r.height) } };
        const boutons = [...document.querySelectorAll('[data-boutons] [data-slot=button]')];
        return { nom: q('[data-nom] h1'), pastille: q('[data-nom] [data-etat]'), sous: q('[data-soustitre]'), boutons: q('[data-boutons]'),
                 retour: q('[data-retour]'), noms: boutons.map((b) => b.innerText.trim()),
                 pleins: boutons.filter((b) => /(^| )bg-(primary|valide)( |$)/.test(b.className)).map((b) => b.innerText.trim()) } }""")


@pytest.mark.parametrize("taille", TAILLES)
def test_meme_disposition_pour_les_trois_publications(navigateur, adresse, taille):
    """Gazette, La Récidive et livret Eurovision : « nom + pastille d'état à droite », sous-titre, puis rangée de boutons à gauche
    sous le titre ; un seul bouton plein ; même barre de validation ; retour vers l'écran d'où l'on vient."""
    page, erreurs = ouvrir(navigateur, adresse, taille)
    liens = adresses_publications(page)
    vus = {}
    for cle, href in liens.items():
        page.goto(adresse + "/" + href)
        page.locator("[data-entete-publication]").wait_for()
        page.locator("[data-validation]").wait_for()
        m = mesures_entete(page)
        vus[cle] = m
        assert m["pastille"] and (taille == "iphone" or abs((m["pastille"]["y"] + m["pastille"]["h"] / 2) - (m["nom"]["y"] + m["nom"]["h"] / 2)) <= 24)    # à côté du nom…
        assert taille == "iphone" or m["pastille"]["x"] >= m["nom"]["r"] - 2                                                                              # … à sa droite
        assert m["sous"]["y"] >= m["nom"]["b"] - 2 and m["boutons"]["y"] >= m["sous"]["b"] - 2                                      # nom, sous-titre, boutons
        assert m["boutons"]["x"] == m["nom"]["x"] == m["sous"]["x"]                                                                 # alignés à gauche
        assert len(m["pleins"]) == 1, f"{cle} : {m['pleins']}"                                                                      # un seul bouton plein
        assert re.fullmatch(r"Approuv(er|ée)", m["pleins"][0]) or m["pleins"][0] == "Enregistrer"
        assert [n for n in m["noms"] if n in ("Enregistrer",)] == ["Enregistrer"]
        attendu = ["IA", "Fiche complète", "Enregistrer"] if cle != "eurovision" else ["Enregistrer"]
        assert m["noms"][:len(attendu)] == attendu and re.fullmatch(r"Approuv(er|ée)", m["noms"][-1])
        barre = texte(page.locator("[data-validation]"))
        assert re.search(r"\d+ éléments? à valider sur \d+", barre) or "Tout est validé." in barre
        if "Tout est validé." not in barre:
            assert "Montrer aussi les validés" in barre
        sans_debordement(page)
    # la même place d'une publication à l'autre
    for cle in ("recidive", "eurovision"):
        for partie in ("nom", "boutons"):
            assert vus[cle][partie]["x"] == vus["gazette"][partie]["x"]
        assert vus[cle]["boutons"]["h"] == vus["gazette"]["boutons"]["h"] or taille == "iphone"
        assert abs(vus[cle]["nom"]["y"] - vus["gazette"]["nom"]["y"]) <= 40               # le titre n'est pas plus haut ou plus bas
    assert erreurs == []
    page.close()


@pytest.mark.parametrize("taille", TAILLES)
def test_retour_vers_l_ecran_d_ou_l_on_vient(navigateur, adresse, taille):
    page, erreurs = ouvrir(navigateur, adresse, taille)
    liens = adresses_publications(page)
    # depuis Livrets : « ← Livrets »
    page.goto(adresse + "/#/livrets")
    page.get_by_role("main").get_by_role("heading", level=1, name="Livrets").wait_for()
    page.goto(adresse + "/" + liens["recidive"])
    retour = page.locator("[data-retour]")
    retour.wait_for()
    assert texte(retour).strip() == "Livrets"
    retour.click()
    page.get_by_role("main").get_by_role("heading", level=1, name="Livrets").wait_for()
    # depuis À traiter : « ← À traiter », et l'entrée du menu qui reste allumée est À traiter
    page.goto(adresse + "/#/a-traiter")
    page.get_by_role("button", name="Good Evening Europe!").click()
    page.get_by_role("link", name="Finale de démonstration · N° 2027 · Eurovision · Finale").click()
    retour = page.locator("[data-retour]")
    retour.wait_for()
    assert texte(retour).strip() == "À traiter"
    assert page.locator("nav[aria-label=Sections] > a[aria-current=page]").get_attribute("aria-label").startswith("À traiter")
    retour.click()
    page.get_by_role("main").get_by_role("heading", level=1, name="À traiter").wait_for()
    assert erreurs == []
    page.close()


@pytest.mark.parametrize("taille", TAILLES)
def test_reglages_blocs_separes_par_publication_et_aides(navigateur, adresse, taille):
    page, erreurs = ouvrir(navigateur, adresse, taille, "#/reglages")
    page.get_by_role("heading", level=1, name="Réglages").wait_for()
    page.get_by_role("heading", name="Les publications", exact=True).wait_for()
    titres = [h.inner_text() for h in page.get_by_role("main").get_by_role("heading", level=2).all()]
    assert titres == ["Les publications", "Simuler une publication", "Règles", "Restaurer les réglages", "Journal", "État"]
    corps = texte(page.get_by_role("main"))
    for ancien in ("Le journal", "Simuler un journal", "Journal des gestes", "Banque d'inspiration", "Top 5 culturel", "Envois vers carnet"):
        assert ancien not in corps
    # une carte par publication, séparées (aucune ne recouvre l'autre), chacune avec son titre
    cartes = page.locator("section[data-publication]")
    assert [c.get_attribute("data-publication") for c in cartes.all()][:3] == ["gazette", "recidive", "eurovision"]
    boites = [c.bounding_box() for c in cartes.all()]
    for haut, bas in zip(boites, boites[1:]):
        assert bas["y"] >= haut["y"] + haut["height"] + 8
    for nom in ("La Gazette", "La Récidive", "Le livret Eurovision (Douze points)"):
        page.get_by_role("heading", name=nom, level=3).wait_for()
    # les aides : une majuscule au début, un point à la fin
    aides = page.locator("form[aria-label='Les publications'] span[id^='aide-']")
    assert aides.count() >= 8
    for aide in aides.all():
        t = texte(aide).strip()
        assert t[0] == t[0].upper() and t.endswith((".", "»", "!", "?")), t
    enreg = page.locator("form[aria-label='Les publications']").get_by_role("button", name="Enregistrer")      # un seul bouton
    page.get_by_label("Mot des hôtes par défaut").wait_for()
    assert enreg.get_attribute("aria-disabled") == "true"                                  # au pourtour seul tant que rien n'a changé
    # « Mot des hôtes par défaut » : pas de défilement dans le champ, sa hauteur suit le texte
    mot = page.get_by_label("Mot des hôtes par défaut")
    mot.wait_for()
    assert mot.evaluate("e => e.scrollHeight <= e.clientHeight + 2")
    avant = mot.evaluate("e => e.clientHeight")
    mot.evaluate("e => { e.value = e.value + '\\n\\n' + 'Une ligne de plus pour le mot des hôtes. '.repeat(40); e.dispatchEvent(new Event('input', {bubbles: true})) }")
    assert mot.evaluate("e => e.scrollHeight <= e.clientHeight + 2") and mot.evaluate("e => e.clientHeight") > avant
    assert mot.evaluate("e => getComputedStyle(e).overflowY") != "scroll"
    # le réglage qui a sa place sous la fiche d'un lien n'est plus ici (un seul endroit)
    assert page.get_by_label("Second modèle de l'IA").count() == 0
    # enregistrer : le texte du mot a changé, le bouton passe en plein
    assert enreg.get_attribute("aria-disabled") is None
    sans_debordement(page)
    assert erreurs == []
    page.close()


@pytest.mark.parametrize("taille", TAILLES)
def test_reglages_lignes_d_etat_version_et_connexion_des_liens(navigateur, adresse, taille):
    page, erreurs = ouvrir(navigateur, adresse, taille, "#/reglages")
    etat = page.get_by_role("region", name="État")
    etat.get_by_text("écriture possible").wait_for()
    assert "Rendu PDF" in texte(etat) and re.search(r"polices (présentes|absentes)", texte(etat))
    assert not re.search(r"GAZETTE_|MAISON_", texte(page.get_by_role("main")))                 # jamais un nom de variable
    page.get_by_role("button", name=f"Nouveautés de la version {VERSION}").first.wait_for()
    page.get_by_role("button", name="Se déconnecter").wait_for()
    # les réglages propres à un lien vivent sous la fiche de ce lien, avec leur « Enregistrer »
    page.goto(adresse + "/#/connexion")
    extras = ouvrir_tuile(page, "ia-pc")
    form = extras.get_by_role("form", name=re.compile("^Réglages"))
    form.get_by_label("Second modèle de l'IA").wait_for()
    enreg = form.get_by_role("button", name="Enregistrer")
    assert enreg.get_attribute("aria-disabled") == "true"
    sans_debordement(page)
    assert erreurs == []
    page.close()


@pytest.mark.parametrize("taille", TAILLES)
def test_journal_commun_reprend_l_ancien_historique(navigateur, adresse, taille):
    """Le Journal commun remplace l'ancien « Journal » de Réglages : ses anciennes lignes y sont reprises (sans Annuler),
    les dates sont celles de la charte, jamais au format machine."""
    from app import main
    b = main.ETAT["base"]
    with b._verrou:
        b._c.execute("INSERT INTO journal (le, geste, personne_id, detail) VALUES (?, 'preparation', NULL, ?)",
                     ("2026-12-31T23:00:00", f"reprise de démonstration {taille}"))
        b._c.commit()
    main._reprendre_ancien_historique(b, main.ETAT["journal"])
    page, erreurs = ouvrir(navigateur, adresse, taille, "#/reglages")
    journal = page.get_by_role("region", name="Journal")
    journal.get_by_role("heading", name="Journal").wait_for()
    ligne = journal.locator("li", has_text=f"reprise de démonstration {taille}")
    ligne.wait_for(state="attached")          # la liste est lue : le bloc repliable ou non est alors décidé
    resume = journal.locator("details[data-repliable]:not([open]) > summary")
    if resume.count():
        resume.first.click()
    ligne.wait_for()
    assert "Préparation d'une Gazette" in texte(ligne)
    assert ligne.get_by_role("button", name=re.compile("Annuler")).count() == 0            # une ancienne ligne ne s'annule pas
    assert not ISO.search(texte(journal)) and "31 déc. 2026" in texte(journal)
    sans_debordement(page)
    assert erreurs == []
    page.close()


def _rvb(page, couleur):
    return page.evaluate("""c => { const k = document.createElement('canvas'); k.width = k.height = 1;
        const x = k.getContext('2d'); x.fillStyle = c; x.fillRect(0, 0, 1, 1); return Array.from(x.getImageData(0, 0, 1, 1).data).slice(0, 3) }""", couleur)


def _luminance(rvb):
    def lin(v):
        v /= 255
        return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4
    r, v, b = (lin(x) for x in rvb)
    return 0.2126 * r + 0.7152 * v + 0.0722 * b


def _contraste(a, b):
    la, lb = sorted((_luminance(a), _luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def test_contraste_de_la_couleur_de_l_appli(navigateur, adresse):
    """--app-texte (texte, compteur, focus) fait au moins 4,5:1 sur la carte ; --app-contraste (texte posé sur le vert anis) au
    moins 4,5:1 sur --app ; --app (pourtour des boutons) au moins 3:1 sur la carte."""
    page, erreurs = ouvrir(navigateur, adresse, "pc")
    css = page.evaluate("""() => { const s = getComputedStyle(document.documentElement);
        return ['--app', '--app-texte', '--app-contraste', '--card'].map(n => s.getPropertyValue(n).trim()) }""")
    app, texte_app, contraste_app, carte = (_rvb(page, c) for c in css)
    assert app == [181, 201, 79]                                                           # le vert anis #b5c94f
    assert _contraste(texte_app, carte) >= 4.5
    assert _contraste(contraste_app, app) >= 4.5
    assert _contraste(app, carte) >= 3
    assert erreurs == []
    page.close()


@pytest.mark.parametrize("taille", TAILLES)
def test_aucune_date_machine_ni_nom_de_variable_ni_confirm_du_navigateur(navigateur, adresse, taille):
    page, erreurs = ouvrir(navigateur, adresse, taille)
    boites = []
    page.on("dialog", lambda d: (boites.append(d.message), d.dismiss()))
    for chemin in ("#/livrets", "#/a-traiter", "#/archives", "#/connexion", "#/reglages", "#/livret/1", "#/fiche/1"):
        page.goto(adresse + "/" + chemin)
        page.get_by_role("main").get_by_role("heading", level=1).wait_for()
        page.wait_for_timeout(300)
        corps = texte(page.get_by_role("main"))
        assert not re.search(r"\b\d{4}-\d{2}-\d{2}T?\d{0,2}", corps), chemin
        assert not re.search(r"GAZETTE_[A-Z]|MAISON_[A-Z]", corps), chemin
        assert "Approuvé " not in corps and "journal à scandale" not in corps, chemin
        sans_debordement(page)
    assert boites == [] and erreurs == []
    page.close()


@pytest.mark.parametrize("taille", TAILLES)
def test_gestes_de_fiche_carnet_et_paperless(navigateur, adresse, taille):
    """0.37.0 : le geste qui écrit est sur la fiche du service (Services, bouton plein) : « Tout envoyer à carnet » et
    « Envoyer les numéros déjà approuvés » disent leur résultat sous la fiche."""
    page, erreurs = ouvrir(navigateur, adresse, taille, "#/connexion")
    ouvrir_tuile(page, "carnet")
    fiche = page.locator("#fiche-ouverte")
    fiche.get_by_role("button", name="Tout envoyer à carnet").click()
    fiche.get_by_role("status").filter(has_text="séjour(s)").wait_for()
    assert page.locator("#extras-connexion").get_by_role("button", name="Tout envoyer à carnet").count() == 0     # pas en double
    page.goto(adresse + "/#/connexion")
    ouvrir_tuile(page, "paperless")
    fiche = page.locator("#fiche-ouverte")
    fiche.get_by_role("button", name="Envoyer les numéros déjà approuvés").click()
    fiche.get_by_role("status").filter(has_text=re.compile("Aucun numéro à envoyer|mis en file")).wait_for()
    sans_debordement(page)
    assert erreurs == []
    page.close()


@pytest.mark.parametrize("taille", TAILLES)
def test_a_traiter_dossier_de_donnees_qui_refuse_l_ecriture(navigateur, adresse, taille):
    """0.37.0 : écriture refusée dans le dossier de données : tuile « Dossier de données » dans À traiter, avec sa phrase d'action,
    et l'adresse de contrat 4 `?tuile=donnees` l'ouvre."""
    from app import main
    page, erreurs = ouvrir(navigateur, adresse, taille)
    main.ETAT["donnees_ecriture"] = False
    try:
        page.goto(adresse + "/#/a-traiter?tuile=donnees")
        page.reload()
        page.get_by_role("heading", name="À traiter", exact=True).wait_for()
        page.locator("#donnees").wait_for()
        assert page.locator("#donnees").get_attribute("aria-pressed") == "true"
        page.get_by_text("Le dossier de données refuse l'écriture : vérifier le volume du NAS (plein, en lecture seule) puis redémarrer Gazette").wait_for()
        sans_debordement(page)
    finally:
        main.ETAT["donnees_ecriture"] = True
    page.reload()
    page.get_by_role("heading", name="À traiter", exact=True).wait_for()
    page.locator("#fiches, #dates, #anniversaires, [role=status]").first.wait_for()
    assert page.locator("#donnees").count() == 0
    assert erreurs == []
    page.close()


@pytest.mark.parametrize("taille", TAILLES)
def test_eurovision_textes_reecrits_par_l_ia_038(navigateur, adresse, taille):
    """0.38 : un ton, « Réécrire avec l'IA », choisir une proposition, puis revenir au texte calculé."""
    page, erreurs = ouvrir(navigateur, adresse, taille, "#/a-traiter")
    page.get_by_role("button", name="Good Evening Europe!").click()
    page.get_by_role("link", name="Finale de démonstration · N° 2027 · Eurovision · Finale").click()
    bloc = page.get_by_role("region", name="Textes du livret")
    bouton = bloc.get_by_role("button", name="Réécrire avec l’IA")
    bouton.click(force=True)                                    # sans ton (aria-disabled) : le bouton dit pourquoi
    bloc.get_by_text("Choisis d’abord un ton.").wait_for()
    ton = bloc.get_by_role("button", name="Commentateur télé")
    ton.click()
    assert ton.get_attribute("aria-pressed") == "true"
    bouton.click()
    bloc.get_by_text("8 textes à choisir").wait_for()
    titre = bloc.get_by_role("listitem", name="Gros titre de la une")
    titre.get_by_role("button", name="Le salon avait raison").click()
    titre.get_by_text("· réécrit").wait_for()
    sans_debordement(page)
    titre.get_by_role("button", name="Revenir au texte calculé").click()
    titre.get_by_text("Barnabé avait tout vu venir").wait_for()
    autre = bloc.get_by_role("listitem", name="Gros titre de la page 2")
    autre.get_by_role("button", name="Garder l’actuel").click()
    bloc.get_by_text("6 textes à choisir").wait_for()
    sans_debordement(page)
    assert erreurs == []
