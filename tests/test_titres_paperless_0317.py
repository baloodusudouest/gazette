"""0.31.7 : les titres envoyés à Paperless tiennent dans le dossier chiffré du Synology (noms ≤ ~143 octets ; l'export
ajoute 26 octets). Constaté le 29/11/2026 : l'export de la nuit s'arrêtait sur un titre de 152 octets."""
from app import main
from tests.test_paperless_030 import _titres, appli, faux  # noqa: F401,F811
from tests.test_recidive import _deux_sejours, ha, j  # noqa: F401

LONG = "Good Evening Europe! — 2026 · Eurovision · Finale — Eurovision Vienna 2026, finale — 22/11/2026"


def _octets(t: str) -> int:
    return len(t.encode("utf-8"))


def test_titre_court_inchange():
    assert main.borner_titre("Gazette — Camille Fabre — 14/11/2026") == "Gazette — Camille Fabre — 14/11/2026"


def test_titre_long_coupe_au_mot():
    t = main.borner_titre(LONG + " et encore beaucoup de mots pour dépasser la borne")
    assert _octets(t) <= main.TITRE_PAPERLESS_OCTETS and t.endswith("…")
    assert t[:-1] == t[:-1].rstrip(" —-·,")


def test_suffixe_toujours_garde():
    t = main.borner_titre(LONG, " (renvoi du 27/11/2026)")
    assert t.endswith("… (renvoi du 27/11/2026)") and _octets(t) <= main.TITRE_PAPERLESS_OCTETS


def test_nom_de_l_export_tient_dans_le_dossier_chiffre():
    t = main.borner_titre("Ééééé — " * 40, " (renvoi du 27/11/2026)")
    nom = f"2026-11-22 {t.replace('/', '-')}-thumbnail.webp"
    assert _octets(nom) <= 143


def test_titre_eurovision_sans_numero_redit(monkeypatch):
    monkeypatch.setattr(main, "_titre_euro", lambda: "Good Evening Europe!")
    r_ = {"nom": "Eurovision Vienna 2026, finale", "numero": "2026 · Eurovision · Finale"}
    assert main._titre_euro_paperless(r_, "2026-11-22") == "Good Evening Europe! — Eurovision Vienna 2026, finale — 22/11/2026"
    assert main._titre_euro_paperless({**r_, "nom": "Soirée"}, "2026-11-22") == \
        "Good Evening Europe! — 2026 · Eurovision · Finale — 22/11/2026"


def test_renvoi_borne_et_unique(appli, faux, monkeypatch):  # noqa: F811
    monkeypatch.setattr(main, "DELAI_RENVOI_S", 0)
    c = appli()
    pid, r = _deux_sejours(c)
    rid = int(r["invites"][0]["lien"].rsplit("/", 1)[1])
    c.post(f"/api/recidives/{rid}/approuver")
    assert c.post(f"/api/paperless/recidive-{rid}/renvoyer").json()["ok"]
    titres = _titres(faux)
    assert len(set(titres)) == 2 and all(_octets(t) <= main.TITRE_PAPERLESS_OCTETS for t in titres)
