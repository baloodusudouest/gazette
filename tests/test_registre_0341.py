"""0.34.1 : « Supprimer cette édition » (DELETE /api/recidives/{id}) et annonces de Registre `annule` / `test` qui
suppriment les éditions de La Récidive pas approuvées du séjour. Personnes inventées."""
from __future__ import annotations

import pytest

from app import main
from tests.test_recidive import ha, j, monter  # noqa: F401  (fixture)
from tests.test_registre_034 import CAMILLE, H, annonce, fiche, recidive_de  # noqa: F401

DOMINIQUE = [{"nom": "Dominique Essai", "personne_id": "p-dominique"}]


@pytest.fixture(autouse=True)
def _jeton(monkeypatch):
    monkeypatch.setenv("MAISON_JETON", "jeton-commun-de-test")


def supprimer(c, rid, **corps):
    return c.request("DELETE", f"/api/recidives/{rid}", json={"confirmation": True, **corps})


def approuver_en_base(rid):
    main.ETAT["base"].maj_recidive(rid, etat="approuve", approuve_le="2026-12-11T10:00:00")


def doublon(c):
    """Camille : P (1er séjour), W (saisi aux mauvaises dates), V (le vrai), F (à venir). Éditions N° 2, 3, 4."""
    pid = fiche(c)
    annonce(c, "P", 1, j(-40), j(-38), etat="termine")
    annonce(c, "W", 1, j(-5), j(-4))
    annonce(c, "V", 1, j(-3), j(-2), etat="termine")
    annonce(c, "F", 1, j(10), j(12))
    assert [recidive_de(pid, j(d))["numero"] for d in (-5, -3, 10)] == [2, 3, 4]
    return pid


# ---------------------------------------------------------------- le bouton

def test_supprimer_une_edition_non_approuvee_et_refuser_une_approuvee(monter):
    c = monter()
    pid = doublon(c)
    base = main.ETAT["base"]
    w, v = recidive_de(pid, j(-5))["id"], recidive_de(pid, j(-3))["id"]
    approuver_en_base(v)
    assert c.request("DELETE", f"/api/recidives/{w}").status_code == 400                     # pas confirmé
    assert c.request("DELETE", f"/api/recidives/{w}", json={}).status_code == 400
    assert supprimer(c, v).status_code == 409 and base.recidive(v) is not None               # approuvée : jamais
    assert supprimer(c, 9999).status_code == 404
    r = supprimer(c, w)
    assert r.status_code == 200 and r.json() == {"ok": True, "sejour_retire": False}
    assert base.recidive(w) is None and recidive_de(pid, j(-5)) is None
    assert any(s["du"] == j(-5) for s in base.sejours(depuis="0000"))                        # le séjour reste
    assert list((main.ETAT["cfg"].data / "sauvegardes").glob("*avant-suppression-edition.db"))
    assert any("supprimée à la main" in x["detail"] for x in base.journal(50))
    # le séjour à venir garde son numéro d'après les séjours connus (le séjour W compte encore)
    assert recidive_de(pid, j(10))["numero"] == 4


def test_retirer_aussi_le_sejour_passe_et_recalculer_les_numeros(monter):
    c = monter()
    pid = doublon(c)
    base = main.ETAT["base"]
    w, v = recidive_de(pid, j(-5))["id"], recidive_de(pid, j(-3))["id"]
    approuver_en_base(v)
    avant = (c.get(f"/api/recidives/{w}").json()["sejour_retirable"])
    assert avant["possible"] is True and avant["du"] == j(-5)
    r = supprimer(c, w, retirer_sejour=True)
    assert r.status_code == 200 and r.json()["sejour_retire"] is True
    assert [s["du"] for s in base.sejours(depuis="0000")] == [j(-40), j(-3), j(10)]          # même passé : retiré
    assert base.personne(pid) is not None and base.recidive(v) is not None                    # approuvée gardée
    assert recidive_de(pid, j(10))["numero"] == 3                                             # numéros à venir recalculés
    assert base.recidive(v)["etat"] == "approuve"


def test_le_sejour_ne_se_retire_pas_s_il_porte_un_journal_approuve(monter):
    c = monter()
    pid = fiche(c)
    annonce(c, "P", 1, j(-40), j(-38), etat="termine")
    annonce(c, "W", 1, j(-5), j(-4), CAMILLE)
    base = main.ETAT["base"]
    pid2 = base.creer_personne("Dominique Essai", "Dominique", "1990-01-01")      # fiche créée avant l'annonce de son lit
    annonce(c, "W2", 1, j(-5), j(-4), DOMINIQUE)
    assert [i["personne_id"] for s in base.sejours(depuis="0000") if s["du"] == j(-5) for i in s["invites"]].count(pid2) == 1
    base.maj_livret(pid2, etat="approuve", approuve_le="2026-12-11T10:00:00")     # sa Gazette approuvée (1er séjour)
    w = recidive_de(pid, j(-5))["id"]
    r = supprimer(c, w, retirer_sejour=True)
    assert r.status_code == 409 and "Gazette approuvée" in r.json()["detail"]
    assert base.recidive(w) is not None and any(s["du"] == j(-5) for s in base.sejours(depuis="0000"))
    assert supprimer(c, w).status_code == 200                                      # l'édition seule se supprime


def test_fiche_avec_gazette_approuvee_gardee_en_retirant_le_sejour(monter):
    c = monter()
    pid = fiche(c)
    base = main.ETAT["base"]
    base.modifier_personne(pid, sejours_avant=1)                      # 1 séjour d'avant Gazette : W est déjà le N° 2
    annonce(c, "W", 1, j(-5), j(-4))
    ed = recidive_de(pid, j(-5))
    assert ed["numero"] == 2
    base.maj_livret(pid, etat="approuve", approuve_le="2026-10-01T10:00:00")
    r = supprimer(c, ed["id"], retirer_sejour=True)
    assert r.status_code == 200
    assert base.personne(pid) is not None and base.livret(pid)["etat"] == "approuve"        # jamais supprimée
    assert base.sejours(depuis="0000") == [] and any("Gazette approuvée gardée" in x["detail"] for x in base.journal(50))


# ---------------------------------------------------------------- annonces de Registre

def test_annonce_annule_ou_test_supprime_les_editions_non_approuvees(monter):
    c = monter()
    pid = doublon(c)
    base = main.ETAT["base"]
    v = recidive_de(pid, j(-3))["id"]
    approuver_en_base(v)
    base.maj_livret(pid, etat="approuve", approuve_le="2026-10-01T10:00:00")
    # annulé (séjour passé, non repris) : l'édition pas approuvée part, la fiche et le séjour restent
    annonce(c, "W", 2, j(-5), j(-4), etat="annule")
    assert recidive_de(pid, j(-5)) is None
    # test (non repris) sur un séjour dont l'édition est approuvée : gardée, Gazette approuvée gardée
    annonce(c, "V", 2, j(-3), j(-2), etat="termine", test=True)
    assert base.recidive(v)["etat"] == "approuve" and base.livret(pid)["etat"] == "approuve"
    # test sur le séjour à venir : son édition pas approuvée part
    annonce(c, "F", 2, j(10), j(12), test=True)
    assert recidive_de(pid, j(10)) is None and base.personne(pid) is not None
    assert any("passé à « test »" in x["detail"] for x in base.journal(50))
    assert list((main.ETAT["cfg"].data / "sauvegardes").glob("*avant-registre-*.db"))


def test_repris_annule_ou_test_supprime_aussi_et_la_rejouee_ne_fait_rien(monter):
    c = monter()
    pid = doublon(c)
    base = main.ETAT["base"]
    w, v = recidive_de(pid, j(-5))["id"], recidive_de(pid, j(-3))["id"]
    approuver_en_base(v)
    assert annonce(c, "RW", 1, j(-5), j(-4), repris=True).status_code == 200
    assert base.recidive(w) is not None                                      # un repris normal : aucun effet
    annonce(c, "RW", 2, j(-5), j(-4), etat="annule", repris=True)            # repris annulé : même personne, même séjour
    assert base.recidive(w) is None and base.recidive(v) is not None
    # repris `test` : sur l'édition approuvée, rien ; sur la non approuvée du séjour à venir, suppression
    annonce(c, "RV", 1, j(-3), j(-2), etat="termine", repris=True, test=True)
    assert base.recidive(v)["etat"] == "approuve"
    annonce(c, "RF", 1, j(10), j(12), repris=True, test=True)
    assert recidive_de(pid, j(10)) is None
    # rejouée : sans effet (l'édition refaite à la main n'est pas supprimée)
    refaite = base.creer_recidive(pid, j(-5), 2)
    lignes = len(base.journal(1000))
    for rid, ver in (("RW", 2), ("RW", 1), ("RF", 1)):
        assert annonce(c, rid, ver, j(-5), j(-4), etat="annule", repris=True).status_code == 200
    assert base.recidive(refaite) is not None and len(base.journal(1000)) == lignes


def test_edition_reliee_par_l_identifiant_registre(monter):
    c = monter()
    pid = doublon(c)
    base = main.ETAT["base"]
    w = recidive_de(pid, j(-5))["id"]
    base.lier_registre("recidive", w, "L")
    annonce(c, "L", 1, j(-300), j(-298), repris=True)       # autre arrivée, même identifiant relié
    annonce(c, "L", 2, j(-300), j(-298), etat="annule", repris=True)
    assert base.recidive(w) is None


def test_repris_termine_puis_n_a_pas_eu_lieu(monter):
    """Registre 0.7.1 : « N'a pas eu lieu » sur un séjour repris terminé (termine → annule) supprime l'édition pas
    approuvée du séjour ; une approuvée reste."""
    c = monter()
    pid = doublon(c)
    base = main.ETAT["base"]
    w, v = recidive_de(pid, j(-5))["id"], recidive_de(pid, j(-3))["id"]
    approuver_en_base(v)
    assert annonce(c, "RT", 1, j(-5), j(-4), etat="termine", repris=True).status_code == 200
    assert base.recidive(w) is not None
    assert annonce(c, "RT", 2, j(-5), j(-4), etat="annule", repris=True).status_code == 200
    assert base.registre_sejour("RT")["etat"] == "annule"
    assert base.recidive(w) is None and base.recidive(v) is not None
    # un séjour NON repris terminé ne passe jamais à annulé
    annonce(c, "NT", 1, j(-3), j(-2), etat="termine")
    annonce(c, "NT", 2, j(-3), j(-2), etat="annule")
    assert base.registre_sejour("NT")["etat"] == "termine"
