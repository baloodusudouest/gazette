"""Gazette : « le monde le jour de votre naissance », un livret A5 par proche pour son premier séjour ; 0.9 : à
partir du deuxième séjour, La Récidive, un journal à scandale fait des photos d'Immich prises depuis le séjour
précédent (une édition par séjour).

Routes : /health (publique) ; /api/… (session) ; /ha/… (jeton de Home Assistant) ; /externe/sauvegarde (jeton
commun de la maison, pour l'Anneau) ; puis l'interface.
Gazette n'écrit chez personne : ni dans carnet, ni dans Immich, ni dans Home Assistant. L'impression (temps 3)
sera sa seule écriture extérieure, refusée en lecture seule."""
from __future__ import annotations

import asyncio
import contextlib
import contextvars
import hashlib
import hmac
import json
import logging
import queue
import re
import sqlite3
import threading
import time
from contextlib import asynccontextmanager
from datetime import date, datetime, timedelta
from pathlib import Path
from urllib.parse import quote

from fastapi import Body, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, Response

from . import __version__, anniversaire, code_barres, culture, maison, publication, recidive as R, rendu, rendu_recidive
from . import journal as historique
from . import douze_points as DP, eurovision as EV, rendu_eurovision, textes_eurovision as TE
from . import fiche as FI
from .carnet import Carnet, ErreurFiche
from .sillage import Sillage
from .immich import Immich
from . import ollama as ia
from . import banque as B
from . import paperless as PL
from .ollama import ACTIONS_GAZETTE, MAXI as MAXI_TITRE, Ollama, sans_numero, texte_contexte
from .auth import COMMUN, DUREE, Sessions, en_https
from .base import ESSAI_GAZETTE, ESSAI_PORTEUR, ETATS, Base, cle_nom, maintenant
from .config import APPLI, Config, charger, racine
from .regles import bloc_depuis, preparer
from .sources import Sources

ETAT: dict = {}
PUBLIQUES = ("/api/connexion", "/api/session")
BLOCS = ("une", "breve", "p2", "chrono")


def _fichier_generation(cfg: Config):
    return cfg.data / "session_generation"


def _lire_generation(cfg: Config) -> int:
    try:
        return int(_fichier_generation(cfg).read_text().strip())
    except (OSError, ValueError):
        return 0


# ================================================================ préparation des livrets (une file, un ouvrier)

def _preparer(pid: int) -> None:
    base: Base = ETAT["base"]
    p = base.personne(pid)
    if not p or not p["naissance"]:
        return
    base.maj_livret(pid, etat="en_preparation", erreur="")
    try:
        r = preparer(ETAT["sources"], date.fromisoformat(p["naissance"]), p["pays"])
    except Exception as ex:  # noqa: BLE001 — l'erreur est montrée dans À traiter
        base.maj_livret(pid, etat="a_preparer", erreur=f"{type(ex).__name__} : {ex}"[:300])
        _noter("erreur", f"La préparation de la Gazette de {p['nom']} a échoué.", detail=f"{type(ex).__name__} : {ex}")
        return
    ancien = base.livret(pid) or {}
    contenu = r["contenu"]
    contenu["sources"], contenu["notes"] = r["sources"], r["notes"]
    # Page 3 : musique et cinéma depuis le top 5 culturel de l'année ; ce qui a été écrit à la main survit
    top = ETAT["culture"].annee(int(p["naissance"][:4]))
    r["propositions"]["culture"] = top
    if any(top.values()):
        contenu.update(culture.textes(top))
        r["sources"].append("top5")
    for cle in ("musique", "cinema"):
        if (ancien.get("contenu") or {}).get(cle) and (ancien.get("contenu") or {}).get(cle + "_main"):
            contenu[cle] = ancien["contenu"][cle]
            contenu[cle + "_main"] = True
    vide = not contenu["une"].get("titre") and not contenu["chrono"]
    base.maj_livret(pid, etat="a_preparer" if vide else "a_relire", contenu=contenu, propositions=r["propositions"],
                    prepare_le=maintenant(), approuve_le="",
                    erreur=("Aucune source lisible : " + "; ".join(r["notes"])[:250]) if vide else "")
    _noter("preparation", f"Gazette de {p['nom']} préparée" + (" : aucune source lisible." if vide else "."),
           detail="Sources lues : " + (", ".join(r["sources"]) or "aucune"))
    if not (base.livret(pid) or {}).get("photos_choix"):      # 0.13 : 6 photos d'Immich au choix pour la page 4
        _chercher_photos_gazette(pid, p)


PHOTOS_GAZETTE = 6


def _chercher_photos_gazette(pid: int, p: dict) -> str:
    """0.13 : 6 photos d'Immich où l'invité est reconnu, réparties dans le temps, pour la page 4 de la Gazette
    classique. Rend un message pour l'écran ; jamais une erreur (sans Immich ni personne liée : page 4 inchangée)."""
    immich: Immich = ETAT["immich"]
    if not immich.actif:
        return "Immich n'est pas réglé (GAZETTE_IMMICH_CLE vide) : pas de photo."
    immich_id = (_contact(p) or {}).get("immich_id") or ""
    if not immich_id:
        return "Pas de personne d'Immich liée à cette fiche dans carnet : pas de photo."
    try:
        toutes = immich.toutes(immich_id)
    except Exception as ex:  # noqa: BLE001
        return f"Immich : {str(ex).splitlines()[0][:160] or type(ex).__name__}"
    choix = R.etaler(toutes, PHOTOS_GAZETTE)
    choix = [{"id": x["id"], "date": x["date"]} for x in choix if immich.apercu(x["id"])]
    ETAT["base"].maj_livret(pid, photos_choix=choix)
    return f"{len(choix)} photo(s) proposée(s)." if choix else "Aucune photo de cette personne dans Immich."


# 0.21 (socle 0.9.0) : tâches à la demande suivies dans /health (maison.TACHES) — une préparation par tour
TACHE_GAZETTE = "preparation"     # livret de la Gazette (sources, top 5, photos)
TACHE_RECIDIVE = "recidive"       # édition de La Récidive (photos d'Immich)


class _PreparationRatee(Exception):
    """Préparation finie avec une erreur notée sur le livret ou l'édition : sert seulement à marquer le tour."""


def _preparer_suivi(tache) -> None:
    """Un tour de l'ouvrier sous maison.TACHES. Une erreur que la préparation a déjà notée (livret ou édition
    « à préparer » avec un message) compte comme un tour raté ; les autres exceptions repartent comme avant."""
    base: Base = ETAT["base"]
    try:
        if isinstance(tache, tuple):          # 0.9 : ("r", id, completer) — une édition de La Récidive
            with maison.TACHES.tour(TACHE_RECIDIVE):
                _preparer_recidive(tache[1], tache[2])
                ed = base.recidive(tache[1]) or {}
                if ed.get("erreur"):
                    raise _PreparationRatee(ed["erreur"])
        else:
            with maison.TACHES.tour(TACHE_GAZETTE):
                _preparer(tache)
                lv = base.livret(tache) or {}
                if lv.get("erreur"):
                    raise _PreparationRatee(lv["erreur"])
    except _PreparationRatee:
        pass


def _ouvrier() -> None:
    file: queue.Queue = ETAT["file"]
    while True:
        tache = file.get()
        if tache is None:
            return
        try:
            _preparer_suivi(tache)
        except Exception as ex:  # noqa: BLE001 — 0.20.4 : une tâche ratée ne tue plus l'ouvrier
            try:
                if isinstance(tache, tuple):
                    _noter("erreur", f"La préparation de La Récidive de {_nom(ETAT['base'].recidive(tache[1])['personne_id'] if ETAT['base'].recidive(tache[1]) else None)} a échoué.",
                           detail=f"{type(ex).__name__} : {ex}")
                else:
                    ETAT["base"].maj_livret(tache, etat="a_preparer", erreur=f"{type(ex).__name__} : {ex}"[:300])
                    _noter("erreur", f"La préparation de la Gazette de {_nom(tache)} a échoué.", detail=f"{type(ex).__name__} : {ex}")
            except Exception as ex2:  # noqa: BLE001 — même la note ne doit pas arrêter la file
                log.warning("Préparation : erreur non notée en base (%s : %s ; note : %s)", type(ex).__name__, ex, type(ex2).__name__)
        finally:
            ETAT["en_file"].discard(tache if not isinstance(tache, tuple) else ("r", tache[1]))
            file.task_done()


def demander_preparation(pid: int) -> None:
    if ETAT["cfg"].synchrone:
        _preparer(pid)
        return
    if pid in ETAT["en_file"]:
        return
    ETAT["en_file"].add(pid)
    ETAT["base"].maj_livret(pid, etat="en_preparation", erreur="")
    ETAT["file"].put(pid)


# ================================================================ La Récidive (0.9)

def _contact(p: dict) -> dict:
    """Ce que carnet sait de cette fiche (genre, personne d'Immich) : le contact unique qui porte son nom ou un alias."""
    if not ETAT["carnet"].actif:
        return {}
    if p.get("essai_de"):                      # 0.20 : une fiche d'essai lit le contact de la vraie fiche
        p = ETAT["base"].personne(p["essai_de"]) or p
    # 0.27 : l'identifiant de carnet reçu de la carte de réservation de Home Assistant passe avant le nom
    if p.get("carnet_personne_id") and (c := ETAT["carnet"].par_identifiant(p["carnet_personne_id"])):
        return c
    trouves = {}
    for n in [p["nom"], *p["alias"]]:
        for c in ETAT["carnet"].chercher(n):
            trouves[c.get("carnet_id") or id(c)] = c
    return next(iter(trouves.values())) if len(trouves) == 1 else {}


def _numero_et_precedent(p: dict, du: str) -> tuple[int, dict | None]:
    """0.34 : les séjours « test » ne comptent pas ; un numéro choisi (ou le numéro d'une parution qui l'a utilisé) fait
    repartir le compte (_pivot)."""
    sejours = ETAT["base"].sejours_de(p["id"], comptables=True)
    arrivees = sorted({s["du"] for s in sejours})
    n = _compte(p, arrivees, du, _pivot(p, sejours))
    return n, R.precedent(sejours, du, p.get("dernier_avant") or "")


# ---------------------------------------------------------------- 0.34 : numéro du prochain journal
#
# Le compte normal (recidive.numero) : séjours d'avant Gazette + rang du séjour parmi les séjours comptables (sans les
# « test »). Un « pivot » (date d'arrivée, numéro) fait repartir le compte : pour les séjours arrivés à cette date ou
# après, n = numéro du pivot + nombre de séjours comptables arrivés entre le pivot et le séjour.
# - numéro choisi (table prochain_choisi) : pivot provisoire sur le premier séjour comptable non fini dont le journal
#   n'est pas approuvé ;
# - à la parution approuvée suivante, le choix est retiré et le pivot est gardé sur la fiche (colonnes pivot_du,
#   pivot_numero) : le compte normal repart du numéro paru.

def _pivot_enregistre(p: dict) -> tuple[str, int] | None:
    return (p["pivot_du"], int(p["pivot_numero"])) if p.get("pivot_du") else None


def _compte(p: dict, arrivees: list[str], du: str, pivot: tuple[str, int] | None) -> int:
    if pivot and du >= pivot[0]:
        return pivot[1] + sum(1 for a in arrivees if pivot[0] <= a < du)
    return R.numero(arrivees, du, p.get("sejours_avant") or 0)


def _journal_approuve(p: dict, du: str, n: int) -> bool:
    base: Base = ETAT["base"]
    if n < 2:
        lv = base.livret(p["id"])
        return bool(lv and lv["etat"] == "approuve")
    ed = base.recidive_de(p["id"], du)
    return bool(ed and ed["etat"] == "approuve")


def _cible(p: dict, sejours: list[dict]) -> tuple[str, int] | None:
    """Le prochain journal à faire : le premier séjour comptable pas fini dont le journal n'est pas approuvé, avec son
    numéro d'après le compte enregistré (sans numéro choisi)."""
    arrivees = sorted({s["du"] for s in sejours})
    pv, auj = _pivot_enregistre(p), date.today().isoformat()
    for s in sorted(sejours, key=lambda s: s["du"]):
        if s["jusqu_au"] < auj:
            continue
        n = _compte(p, arrivees, s["du"], pv)
        if not _journal_approuve(p, s["du"], n):
            return s["du"], n
    return None


def _pivot(p: dict, sejours: list[dict]) -> tuple[str, int] | None:
    cid = p.get("carnet_personne_id") or ""
    ch = ETAT["base"].choix(cid) if cid else None
    if ch and (cible := _cible(p, sejours)):
        return cible[0], (1 if ch["journal"] == "gazette" else int(ch["numero"]))
    return _pivot_enregistre(p)


def _fiche_de_carnet(cid: str) -> dict | None:
    """La fiche de la personne de carnet `cid` : par l'identifiant gardé, sinon par le nom d'un séjour de Registre (lecture
    seule : rien n'est écrit sur la fiche)."""
    base: Base = ETAT["base"]
    p = next((x for x in base.personnes() if (x.get("carnet_personne_id") or "") == cid), None) if cid else None
    if p or not cid:
        return p
    for r in base.registres_de_personne(carnet_id=cid):
        for inv in r["invites"]:
            if inv.get("personne_id") == cid and (p := base.trouver(inv["nom"])):
                return p
    return None


def _prochain_de(cid: str) -> dict:
    """GET /registre/personnes/{id}/prochain : {journal, numero, force}."""
    base: Base = ETAT["base"]
    ch = base.choix(cid)
    if ch:
        return {"journal": ch["journal"], "numero": int(ch["numero"]) if ch["journal"] == "recidive" else None, "force": True}
    p = _fiche_de_carnet(cid)
    n = 1
    if p:
        sejours = base.sejours_de(p["id"], comptables=True)
        arrivees = sorted({s["du"] for s in sejours})
        cible = _cible(p, sejours)
        if cible:
            n = cible[1]
        elif arrivees:
            n = _compte(p, arrivees, arrivees[-1], _pivot_enregistre(p)) + 1
        else:
            n = (p.get("sejours_avant") or 0) + 1
    return {"journal": "gazette" if n < 2 else "recidive", "numero": None if n < 2 else n, "force": False}


def _consommer_choix(p: dict, du: str, numero: int, avec_pivot: bool = True) -> None:
    """À une parution approuvée (nouvelle) : le numéro choisi est retiré ; le compte repart du numéro paru."""
    base: Base = ETAT["base"]
    cid = p.get("carnet_personne_id") or ""
    ch = base.choix(cid) if cid else None
    if not ch:
        return
    base.poser_choix(cid, None, None)
    if avec_pivot and du:
        base.poser_pivot(p["id"], du, numero)
    _noter("numero", f"Numéro choisi pour {p['nom']} ({'Gazette' if ch['journal'] == 'gazette' else 'N° ' + str(ch['numero'])}) "
                      f"retiré à la parution : le compte repart du numéro paru ({numero}).")


def _rafraichir_numeros(pid: int, sauf: str = "") -> None:
    """Après un « test » ou un numéro choisi : le numéro des journaux à venir pas encore approuvés est recalculé (jamais
    celui d'un séjour « test », jamais un journal approuvé)."""
    base: Base = ETAT["base"]
    for s in _sejours_de(pid):
        if s["du"] == sauf or any(i["personne_id"] == pid and i["test"] for i in s["invites"]):
            continue
        ed = base.recidive_de(pid, s["du"])
        if ed and ed["etat"] == "approuve":
            continue
        _edition_du_sejour(pid, s["du"])


def _edition_du_sejour(pid: int, du: str) -> dict | None:
    """L'édition de La Récidive de ce séjour (créée et mise en préparation au besoin), ou None : premier séjour (ou
    Immich pas réglé), c'est la Gazette. Une édition pas encore approuvée d'un séjour redevenu le premier est retirée."""
    base: Base = ETAT["base"]
    p = base.personne(pid)
    if not p:
        return None
    n, prec = _numero_et_precedent(p, du)
    ed = base.recidive_de(pid, du)
    if n < 2:
        if ed and ed["etat"] != "approuve":
            base.supprimer_recidive(ed["id"])
        return None
    if not ETAT["immich"].actif and not (ed and ed["etat"] == "approuve"):
        return None                     # Immich pas réglé : pas de photos, le séjour garde la Gazette
    if not ed:
        rid = base.creer_recidive(pid, du, n)
        base.maj_recidive(rid, precedent=prec)
        _noter("recidive", f"La Récidive N° {n} de {p['nom']} créée pour le séjour du {_dc(du)}.")
        demander_recidive(rid)
        return base.recidive(rid)
    if ed["numero"] != n or (ed["precedent"] or None) != prec:
        base.maj_recidive(ed["id"], numero=n, precedent=prec)
        ed = base.recidive(ed["id"])
    if ed["etat"] == "a_preparer" and not ed["erreur"]:
        demander_recidive(ed["id"])
        ed = base.recidive(ed["id"])
    return ed


def demander_recidive(rid: int, completer: bool = False) -> None:
    if ETAT["cfg"].synchrone:
        _preparer_recidive(rid, completer)
        return
    if ("r", rid) in ETAT["en_file"]:
        return
    ETAT["en_file"].add(("r", rid))
    ETAT["base"].maj_recidive(rid, etat="en_preparation", erreur="")
    ETAT["file"].put(("r", rid, completer))


def _preparer_recidive(rid: int, completer: bool = False) -> None:
    """Cherche les photos (Immich) et compose l'édition. `completer` : garde les photos et légendes de la relecture,
    remplace seulement les photos retirées."""
    base: Base = ETAT["base"]
    ed = base.recidive(rid)
    p = base.personne(ed["personne_id"]) if ed else None
    if not ed or not p:
        return
    base.maj_recidive(rid, etat="en_preparation", erreur="")
    contact = _contact(p)
    genre = contact.get("genre") if contact else ed["genre"]
    immich_id = (contact.get("immich_id") if contact else "") or ed["immich_id"]
    _, prec = _numero_et_precedent(p, ed["sejour_du"])

    def echec(message: str) -> None:
        base.maj_recidive(rid, etat="a_preparer", erreur=message[:300], genre=genre or "", immich_id=immich_id or "")
        _noter("erreur", f"La préparation de La Récidive de {p['nom']} a échoué.", detail=message)

    immich: Immich = ETAT["immich"]
    if not immich.actif:
        return echec("Immich n'est pas réglé (GAZETTE_IMMICH_CLE vide) : pas de photos.")
    if not immich_id:
        return echec("Pas de personne d'Immich liée à cette fiche dans carnet (ou carnet ne la trouve pas).")
    if not prec and ed.get("essai"):           # 0.20 : essai sans séjour précédent connu : la dernière année
        prec = {"du": (date.fromisoformat(ed["sejour_du"]) - timedelta(days=365)).isoformat(), "jusqu_au": ""}
    if not prec:
        return echec("Date du séjour précédent inconnue : la noter sur la fiche (séjours d'avant Gazette).")
    try:
        recentes = immich.photos(immich_id, prec["du"], ed["sejour_du"])
        garder = [x for x in ed["photos"] if not x.get("retiree")] if completer else []
        exclus = {x["id"] for x in ed["photos"] if x.get("retiree")} if completer else set()
        dispo = [x for x in recentes if x["id"] not in exclus and x["id"] not in {g["id"] for g in garder}]
        scandales = immich.scandales(immich_id) if len(garder) + len(dispo) < R.PLACES else []
        choix = R.choisir(recentes, scandales, base.publies(p["id"]), garder=garder, exclus=exclus)
    except Exception as ex:  # noqa: BLE001 — Immich arrêté, clé refusée : message dans À traiter
        return echec(f"Immich : {str(ex).splitlines()[0][:200] or type(ex).__name__}")
    if completer:                        # les photos retirées restent notées (elles ne reviennent pas)
        choix["photos"] += [x for x in ed["photos"] if x.get("retiree")]
    for x in choix["photos"]:
        if not x.get("retiree"):
            immich.apercu(x["id"])
            if "tous" not in (x.get("contexte") or {}):     # 0.12 ; 0.24.2 : relu s'il date d'avant (albums, personnes)
                gabarit = R.est_gabarit(x)
                x["contexte"] = immich.contexte(x["id"], immich_id)
                if gabarit:                                 # la légende de gabarit nomme les personnes de la photo
                    x["legende"] = R.legende(x)
    # 0.31 : « Du nouveau dans les souvenirs » : les nouveautés du sillage depuis le séjour précédent (Sillage ≥ 0.26) ;
    # Sillage muet ou pas réglé : la rubrique n'apparaît pas, rien ne bloque
    souvenirs = {"lignes": [], "autres_photos": 0}
    try:
        souvenirs = ETAT["sillage"].nouveautes(immich_id, prec.get("jusqu_au") or prec["du"])
    except Exception as ex:  # noqa: BLE001
        log.info("Nouveautés de Sillage non lues : %s", ex)
    vide = not any(not x.get("retiree") for x in choix["photos"])
    accroche = ed["accroche"] if (completer and ed["accroche"]) else R.accroche(genre or "", _prenom(p), _publication())
    base.maj_recidive(rid, etat="vide" if vide else "a_relire", photos=choix["photos"], trouvees=choix["trouvees"],
                      manque_scandale=choix["manque_scandale"], tag_absent=choix["tag_absent"], genre=genre or "",
                      immich_id=immich_id,
                      accroche=accroche, precedent=prec, prepare_le=maintenant(), approuve_le="", erreur="",
                      souvenirs=[souvenirs] if souvenirs["lignes"] else [])
    _noter("recidive", f"La Récidive de {p['nom']} préparée : " + ("aucune photo dans la fenêtre, la Gazette sert." if vide
           else f"{sum(1 for x in choix['photos'] if not x.get('retiree'))} photo(s) retenue(s)."))
    if vide:                             # repli : le séjour garde la Gazette, qui doit être prête
        lv = base.livret(p["id"])
        if lv and lv["etat"] == "a_preparer" and not lv["erreur"]:
            demander_preparation(p["id"])


@asynccontextmanager
async def cycle(app: FastAPI):
    cfg = ETAT.get("cfg") or charger()
    cfg.data.mkdir(parents=True, exist_ok=True)
    chemin_base = cfg.data / "gazette.db"
    base = Base(chemin_base)
    ETAT.update(cfg=cfg, sessions=Sessions(APPLI, cfg.password, _lire_generation(cfg)), base=base,
                file=queue.Queue(), en_file=set(), culture=culture.Culture(cfg.data))
    # 0.37.0 : le Journal commun (journal.db) s'ouvre AVANT tout ce qui y écrit. Base illisible : l'appli démarre quand
    # même (journal absent, routes en 503, aucun geste refusé).
    ETAT["journal"] = app.state.journal = None
    _ENREGISTREMENTS.clear()
    try:
        j = historique.Journal(cfg.data / "journal.db")
        j.annuleur("reglage", _defaire_reglage)
        j.annuleur("restauration", _defaire_reglage)
        ETAT["journal"] = app.state.journal = j
    except (OSError, sqlite3.Error) as exc:
        log.warning("journal indisponible (%s)", maison.message_erreur(exc))
    reprise = None
    if ETAT["journal"] is not None:
        if cfg.synchrone:
            _reprendre_ancien_historique(base, ETAT["journal"])             # tests : tout est reprise avant la première requête
        else:
            reprise = asyncio.create_task(_reprendre_en_fond(base, ETAT["journal"]))     # le démarrage n'attend pas
    # 0.8 : réglages d'usage — reprise unique des anciennes variables pour une clé encore absente de la base
    for cle in publication.reprendre(base):
        _noter("reglage-repris", f"Réglage « {publication.LIBELLES[cle]} » repris de l'ancienne variable de la stack (premier démarrage).",
               "automatique", detail=f"Variable lue une seule fois : {publication.VARIABLES[cle]}")
    _corriger_coquille_ont(base)
    larousse = publication.charger(base)["larousse"]
    ETAT.setdefault("sources", Sources(base, actives=cfg.sources_actives, larousse=larousse))
    ETAT["sources"].larousse_actif = larousse
    ETAT["carnet"] = Carnet(cfg.carnet_url, cfg.carnet_jeton, base, lire=ETAT.get("carnet_lire"),
                            ecrire=ETAT.get("carnet_ecrire"), paru=ETAT.get("carnet_paru"), fiche=ETAT.get("carnet_fiche"))
    # 0.23 : Sillage (étapes du chemin d'une personne) pour les suggestions de la fiche complète, même jeton commun
    ETAT["sillage"] = Sillage(lambda: cfg.sillage_url, cfg.carnet_jeton, lire=ETAT.get("sillage_lire"),
                              lire_nouveautes=ETAT.get("sillage_nouveautes"))
    # 0.28 : Douze points (soirées Eurovision clôturées) pour « Good Evening Europe! », même jeton commun
    ETAT["douze"] = DP.DouzePoints(lambda: cfg.douze_points_url, cfg.carnet_jeton, lire=ETAT.get("douze_lire"))
    ETAT["immich"] = Immich(cfg.immich_url, cfg.immich_cle, cfg.data / "photos", lire=ETAT.get("immich_lire"))
    ETAT["ollama"] = Ollama(cfg.ollama_url, lire=ETAT.get("ollama_lire"), secours=cfg.ollama_url_secours,
                            fabrique=ETAT.get("ollama_fabrique"))
    # 0.30 : Paperless — chaque numéro approuvé y est rangé (compte « gazette »), retrouvé par son titre, jamais en double
    ETAT["paperless"] = PL.Paperless(cfg.paperless_url, cfg.paperless_jeton, lecture_seule=lambda: ETAT["cfg"].lecture_seule,
                                     transport=ETAT.get("paperless_transport"))
    ETAT["paperless_file"] = PL.FileEnvois(ETAT["paperless"], chemin=cfg.data / "paperless-envois.json",
                                           lire_source=_pdf_pour_paperless, apres_range=_range_dans_paperless,
                                           dormir=ETAT.get("paperless_dormir") or time.sleep)
    maison.TACHES.declarer(TACHE_GAZETTE, type="demande")
    maison.TACHES.declarer(TACHE_RECIDIVE, type="demande")
    # 0.37.0 : le dossier de données s'essaie d'abord (au démarrage puis toutes les heures) ; un refus fait échouer le tour
    # de la tâche, jamais le démarrage
    maison.TACHES.declarer(TACHE_DONNEES, PERIODE_DONNEES_S)
    try:
        with maison.TACHES.tour(TACHE_DONNEES):
            verifier_donnees()
    except OSError:
        pass                              # déjà dit : ETAT["donnees_ecriture"] vaut False, la tâche est en erreur
    taches_fond = [asyncio.create_task(surveiller_donnees())]
    if reprise:
        taches_fond.append(reprise)
    if ETAT["journal"] is not None:
        taches_fond.append(asyncio.create_task(ETAT["journal"].planifier_purge()))
    ouvrier = threading.Thread(target=_ouvrier, daemon=True, name="preparation")
    ouvrier.start()
    # 0.21 : copie cohérente de gazette.db chaque nuit (heure de Paris, maison.HEURES_COPIE) vers <data>/copies
    copie = asyncio.create_task(maison.planifier_copie(APPLI, [chemin_base], cfg.data / "copies",
                                                       maison.HEURES_COPIE[APPLI]))
    _menage_orphelines()                  # 0.24 : numéros de séjours annulés avant la 0.22.1
    _menage_remises_a_zero()              # 0.31.4 : fiches de séjours annulés laissées « à préparer »
    envois = None if cfg.synchrone else asyncio.create_task(_boucle_carnet())   # 0.27 : renvois et photos scandale
    # Livrets restés « en préparation » (redémarrage pendant une lecture) : on reprend
    for p in base.personnes():
        lv = base.livret(p["id"])
        if lv and lv["etat"] == "en_preparation":
            demander_preparation(p["id"])
    for ed in base.recidives():
        if ed["etat"] == "en_preparation":
            demander_recidive(ed["id"])
    yield
    copie.cancel()                        # arrêt propre de la boucle de copie
    with contextlib.suppress(asyncio.CancelledError):
        await copie
    for tache in taches_fond:
        tache.cancel()
    await asyncio.gather(*taches_fond, return_exceptions=True)
    if envois:
        envois.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await envois
    ETAT["file"].put(None)
    ETAT["sources"].fermer()
    base.fermer()


log = logging.getLogger("gazette")
app = FastAPI(title=APPLI, version=__version__, lifespan=cycle, docs_url=None, redoc_url=None)


# ================================================================ sécurité

# 0.31.5 : manques du filtre des sujets interdits pendant une demande (carnet injoignable, liste de carnet absente).
# La liste est posée par la garde ; les routes synchrones tournent dans un fil qui reçoit une copie du contexte,
# donc la même liste.
_MANQUES: contextvars.ContextVar[list[str] | None] = contextvars.ContextVar("gazette_manques_filtre", default=None)
ENTETE_FILTRE = "X-Gazette-Filtre-Incomplet"


def _manque(texte: str) -> None:
    """Note un sujet interdit qui n'a pas pu être lu : la réponse portera l'avertissement (choix du propriétaire, 28/11/2026)."""
    m = _MANQUES.get()
    if m is not None:
        m.append(texte)
    log.warning("Filtre des sujets interdits incomplet : %s", texte)


@app.middleware("http")
async def garde(request: Request, appel):
    chemin = request.url.path
    if chemin.startswith("/api/") and request.method not in ("GET", "HEAD", "OPTIONS") and chemin != "/api/connexion":
        # 0.37.0 : toute écriture venue d'un autre site est refusée, quelle que soit la route (session par cookie)
        try:
            _origine_permise(request)
        except HTTPException as exc:
            return JSONResponse({"detail": exc.detail}, status_code=exc.status_code)
    if chemin.startswith("/ha/"):
        jeton = ETAT["cfg"].jeton_ha
        if not jeton or not hmac.compare_digest(request.headers.get("authorization", "").encode(), f"Bearer {jeton}".encode()):
            return JSONResponse({"detail": "Jeton manquant ou invalide."}, status_code=401)
    # /externe/… : chaque route contrôle le jeton commun elle-même (pas de session)
    elif chemin.startswith("/api/") and chemin not in PUBLIQUES and not ETAT["sessions"].connecte(request.cookies):
        return JSONResponse({"detail": "Connexion nécessaire."}, status_code=401)
    manques: list[str] = []
    jeton_manques = _MANQUES.set(manques)       # 0.31.5 : ce que le filtre des sujets interdits n'a pas pu lire
    # 0.37.0 : d'où vient le geste, pour le Journal : l'écran (/api/…), ou une autre appli (/ha, /registre, /externe)
    jeton_origine = _ORIGINE.set("externe" if chemin.startswith(("/ha/", "/registre/", "/externe/")) else "ecran")
    try:
        reponse = await appel(request)
    finally:
        _MANQUES.reset(jeton_manques)
        _ORIGINE.reset(jeton_origine)
    if chemin.startswith(("/api/", "/ha/", "/externe/")):
        reponse.headers["Cache-Control"] = "no-store"
    if manques:
        # en-tête plutôt que corps : toutes les routes qui filtrent le portent sans y toucher une à une (lu par api.js)
        reponse.headers[ENTETE_FILTRE] = quote(" ; ".join(dict.fromkeys(manques))[:600])
    return reponse


class LectureSeule(Exception):
    pass


def exiger_ecriture(quoi: str = "") -> None:
    """En tête de toute route qui écrit hors de Gazette (l'impression, au temps 3)."""
    if ETAT["cfg"].lecture_seule:
        raise LectureSeule(f"Mode lecture seule : rien n'est envoyé{' à ' + quoi if quoi else ''}.")


@app.exception_handler(LectureSeule)
async def _lecture_seule(_: Request, exc: LectureSeule):
    return JSONResponse({"detail": str(exc)}, status_code=409)


def _origine_permise(request: Request) -> None:
    """Origin / Sec-Fetch-Site ne doivent pas montrer un autre site (appliqué par la garde à toute écriture sous /api/,
    sauf /api/connexion). Sec-Fetch-Site est posé par le navigateur lui-même : fiable même derrière Tailscale Serve ou un
    relais qui réécrit Host. Sans lui (vieux navigateur, programme), on compare Origin et Host."""
    site = request.headers.get("sec-fetch-site")
    if site:
        if site not in ("same-origin", "none"):
            raise HTTPException(403, "Demande venue d'un autre site : refusée.")
        return
    origine = request.headers.get("origin")
    if origine:
        hote = origine.split("://", 1)[-1].split("/", 1)[0]
        if hote != request.headers.get("host"):
            raise HTTPException(403, "Demande venue d'un autre site : refusée.")


# ================================================================ dossier de données (0.37.0)

def _essai_ecriture(dossier) -> str:
    """Écrit un fichier d'essai puis l'efface. « ok » ; « ecriture » : l'écriture est refusée (volume plein, en lecture
    seule, parti) ; « effacement » : l'écriture passe mais le fichier d'essai ne s'efface pas (le dossier reste utilisable)."""
    essai = dossier / ".essai-ecriture"
    try:
        essai.write_text("ok")
    except OSError:
        return "ecriture"
    try:
        essai.unlink()
    except OSError:
        return "effacement"
    return "ok"


def _inscriptible(dossier) -> bool:
    resultat = _essai_ecriture(dossier)
    if resultat == "effacement":
        log.warning("le dossier de données accepte l'écriture mais pas l'effacement du fichier d'essai")
    return resultat != "ecriture"


TACHE_DONNEES = "ecriture-du-dossier"
PERIODE_DONNEES_S = 3600
ID_TUILE_DONNEES = "donnees"


def verifier_donnees() -> bool:
    """Essaie d'écrire dans le dossier de données (fichier d'essai créé puis retiré) et garde le résultat dans ETAT.
    Au démarrage, puis toutes les heures (tâche « ecriture-du-dossier »). Un refus devient une tuile « À traiter », ET
    le tour échoue (OSError) : la tâche passe en erreur dans /health. Un fichier d'essai qui ne s'efface pas n'est pas
    un refus d'écriture (avertissement seulement)."""
    cfg = ETAT.get("cfg")
    if cfg is None:
        return False
    avant = ETAT.get("donnees_ecriture")
    ok = _inscriptible(cfg.data)
    ETAT["donnees_ecriture"] = ok
    if avant is not ok:
        A_TRAITER.oublier()                  # l'« À traiter » se recalcule à la prochaine lecture
    if not ok:
        log.warning("le dossier de données refuse l'écriture")
        raise OSError("le dossier de données refuse l'écriture")
    return ok


async def surveiller_donnees(dormir=asyncio.sleep, tours: int | None = None) -> None:
    """Boucle d'une heure (tâche régulière du registre TACHES) ; `dormir` et `tours` servent aux tests."""
    fait = 0
    while tours is None or fait < tours:
        await dormir(PERIODE_DONNEES_S)
        try:
            async with maison.TACHES.tour_async(TACHE_DONNEES):
                await asyncio.to_thread(verifier_donnees)
        except Exception as exc:                                  # noqa: BLE001 — la boucle ne meurt pas
            log.warning("essai d'écriture du dossier de données raté (%s)", maison.message_erreur(exc))
        fait += 1


@app.get("/api/etat")
def etat_donnees():
    """0.37.0 : {donnees_ecriture, lecture_seule, origine_lecture_seule}. `donnees_ecriture` faux : le dossier de données
    refuse l'écriture (tuile « À traiter » `donnees`)."""
    cfg: Config = ETAT["cfg"]
    return {"donnees_ecriture": bool(ETAT.get("donnees_ecriture")), "lecture_seule": cfg.lecture_seule,
            "origine_lecture_seule": _origine_lecture_seule()}


# ================================================================ journal des versions (0.37.0)

CHANGELOG = Path(__file__).resolve().parent.parent / "CHANGELOG.md"    # dans l'image : /app/CHANGELOG.md (Dockerfile)


@app.get("/api/changelog")
def changelog():
    """Les 10 dernières versions (Markdown brut, jamais d'HTML) : {"version", "versions": [{version, date, titre, texte}]}."""
    cfg: Config = ETAT["cfg"]
    return {"version": __version__, "versions": maison.lire_changelog(cfg.changelog or CHANGELOG, 10)}




CAPACITES = ["repris", "test"]     # 0.34 : contrat Registre 0.7 § 2 — Registre n'annonce `repris` ou `test` qu'à qui les annonce


@app.get("/health")
def sante(request: Request):
    """Public. Pour la tuile de l'Anneau : nombres seulement, aucun nom. 0.21 : + version_socle, taches, copie_base
    (socle 0.9.0) ; messages d'erreur des tâches seulement avec le jeton commun MAISON_JETON ou une session."""
    sessions = ETAT.get("sessions")
    taches = maison.sante(request, jeton_commun=maison.jetons(),
                          session_ok=bool(sessions and sessions.connecte(request.cookies)))
    try:   # 0.20.6 : « À traiter » recalculé au plus une fois par minute (appelée chaque minute par Docker et l'Anneau)
        garde = ETAT.get("sante")
        if not garde or time.monotonic() - garde[0] > 60:      # « À traiter » est le calcul coûteux
            garde = (time.monotonic(), a_traiter()["total"])
            ETAT["sante"] = garde
        return {"ok": True, "version": __version__, "capacites": CAPACITES, "livrets": len(ETAT["base"].personnes()),
                "a_traiter": garde[1], **taches}
    except Exception:  # noqa: BLE001 — la santé répond même si la base est occupée
        return {"ok": True, "version": __version__, "capacites": CAPACITES, **taches}


# ================================================================ Journal commun (0.37.0, charte § 11)
# Un seul historique, `journal.db`, routes du socle (GET /api/journal, POST /api/journal/{id}/annuler…). Une ligne par
# chose faite, en phrase française complète. Origine : « ecran » (un geste de l'écran), « automatique » (la file de
# préparation, la boucle de la nuit, les essais horaires), « externe » (Registre, Home Assistant, l'Anneau : /registre,
# /ha, /externe). L'origine vient de l'adresse de la requête (la garde pose _ORIGINE) ; hors requête : « automatique ».
# Jamais de secret dans une ligne. Seuls les réglages des publications et leur restauration sont annulables.

_ORIGINE: contextvars.ContextVar[str] = contextvars.ContextVar("gazette_origine", default="automatique")
_VERROU_REGLAGES = threading.Lock()
_MODES_PDF = {"impose": "d'impression", "lecture": "de lecture"}
_NOMS_ACTIONS_IA = {"titres": "titres", "raccourcir": "textes raccourcis", "journal": "réécriture façon presse",
                    "traduire": "traduction", "mot": "mot des hôtes"}


def _noter(quoi: str, phrase: str, origine: str | None = None, service: str | None = None, avant: dict | None = None,
           apres: dict | None = None, annulable: bool = False, detail: str | None = None, maintenir: bool = False):
    """Écrit au Journal commun ; rend le numéro de la ligne (None si le journal est absent ou en panne : une panne du
    journal n'empêche jamais le geste, il est déjà fait)."""
    j = ETAT.get("journal")
    if j is None:
        return None
    try:
        return j.ecrire(quoi, phrase, origine or _ORIGINE.get(), service, avant=avant, apres=apres, annulable=annulable,
                        detail=detail, maintenir=maintenir)
    except Exception as exc:                                       # noqa: BLE001
        log.warning("geste fait, mais non noté au journal (%s)", maison.message_erreur(exc))
        return None


def _dc(iso: str) -> str:
    """Date courte de la charte (« 20 déc. 2026 ») pour une phrase du Journal."""
    try:
        return historique.date_courte(iso)
    except ValueError:
        return str(iso)


def _dh(iso) -> str:
    """Date et heure de la charte (« 20 déc. 2026 à 14:03 ») pour une fiche ou un guide de Connexion, jamais la forme
    machine (« 2026-12-20T14:03 »). Illisible : le texte tel quel."""
    t = str(iso or "")
    try:
        d = historique.date_courte(t)
    except ValueError:
        return t
    return f"{d} à {t[11:16]}" if re.match(r"\d{2}:\d{2}", t[11:16]) else d


def _nom(pid) -> str:
    p = ETAT["base"].personne(pid) if pid else None
    return (p or {}).get("nom") or "une personne"


_ENREGISTREMENTS: dict[str, float] = {}


def _noter_enregistrement(publication_: str, repasse: bool) -> None:
    """« Enregistrer » une publication : une ligne (au plus une par minute pour la même : l'écran enregistre aussi en
    quittant la page) ; une publication approuvée que l'on modifie perd son approbation, ce que dit une ligne à part."""
    if repasse:
        _noter("desapprobation", f"{publication_} : approbation retirée, à relire de nouveau (modifiée après coup).")
    maintenant_ = time.monotonic()
    if maintenant_ - _ENREGISTREMENTS.get(publication_, -1e9) >= 60:
        _ENREGISTREMENTS[publication_] = maintenant_
        _noter("enregistrement", f"{publication_} : modifications enregistrées.")


def _annuler_efface(avant: dict, apres: dict, cles: list[str]) -> bool:
    """Vrai si annuler viderait un réglage rempli pour la première fois : « Annuler » demande alors l'appui maintenu
    (socle 0.18.0, format.md : « Journal »)."""
    return any(avant.get(k) == "" and apres[k] for k in cles)


def _defaire_reglage(avant, apres) -> None:
    """Annuleur du Journal (réglages des publications et restauration) : remet les anciennes valeurs SEULEMENT si les
    valeurs actuelles sont encore celles de la ligne (vérifié et écrit sous le même verrou que les changements). Permis en
    lecture seule : les réglages sont internes à l'appli (charte § 8)."""
    avant, apres = avant or {}, apres or {}
    with _VERROU_REGLAGES:
        actuel = _publication()
        if not apres or any(actuel.get(k) != v for k, v in apres.items()):
            raise historique.PlusAnnulable("Ce réglage a changé depuis : rien n'a été remis.")
        try:
            j = publication.valider(avant, actuel)
        except ValueError as exc:
            raise historique.PlusAnnulable(f"Ce réglage ne peut plus être remis : {exc}") from exc
        publication.enregistrer(ETAT["base"], j)
        if "sources" in ETAT:
            ETAT["sources"].larousse_actif = j["larousse"]


_PHRASES_ANCIENNES = {
    # geste de l'ancienne table → (début de phrase, service ou None)
    "erreur": ("Erreur", None), "preparation": ("Préparation d'une Gazette", None), "numero": ("Numéro choisi", "registre"),
    "recidive": ("La Récidive", None), "reglages": ("Réglages des publications", None), "fiche": ("Fiche", None),
    "ia": ("IA du PC", "ia-pc"), "approuver": ("Approbation", None), "banque": ("Banque d'inspiration", None),
    "sejour": ("Séjour", None), "livret": ("Gazette", None), "carnet": ("carnet", "carnet"), "essai": ("Essai", None),
    "culture": ("Top 5 culturel", None), "paperless": ("Paperless", "paperless"),
    "eurovision": ("Good Evening Europe!", "douze-points"), "registre": ("Registre", "registre"),
}


def _ligne_ancienne(r: dict) -> dict:
    """Une ligne de l'ancienne table `journal` {id, le, geste, personne_id, detail, nom} → une ligne du Journal commun.
    La phrase garde le geste, la personne et le détail d'avant ; le geste d'origine reste dans le détail replié."""
    debut, service = _PHRASES_ANCIENNES.get(r["geste"], (str(r["geste"]).capitalize() or "Ancienne ligne", None))
    texte = (r.get("detail") or "").strip()
    phrase = debut + (f" ({r['nom']})" if r.get("nom") else "") + (f" : {texte}" if texte else "")
    phrase = phrase if phrase.endswith((".", "!", "?")) else phrase + "."
    return {"phrase": phrase, "le": r["le"], "origine": "ecran", "service": service,
            "detail": f"Ancien historique de Gazette, geste « {r['geste']} »" + (f" : {texte}" if len(phrase) > 190 else "")}


def _cles_migrees(j) -> set[str]:
    """Les clés de reprise déjà posées dans journal.db (table `migrations` du module commun)."""
    try:
        c = sqlite3.connect(f"file:{j.chemin}?mode=ro", uri=True, timeout=5)
        try:
            return {r[0] for r in c.execute("SELECT cle FROM migrations")}
        finally:
            c.close()
    except sqlite3.Error:
        return set()


COQUILLE_ONT = ("Nos amis on des secrets", "Nos amis ont des secrets")
MARQUE_COQUILLE_ONT = "corr_ont_0370"


def _corriger_coquille_ont(base: Base) -> list[str]:
    """0.37.0, correction ciblée et UNIQUE : si une accroche de La Récidive déjà enregistrée contient exactement
    « Nos amis on des secrets », elle devient « … ont … » (une ligne annulable au Journal). La marque en base empêche tout
    second passage : une accroche remise ainsi plus tard par le propriétaire n'est plus jamais touchée. Rend les clés corrigées."""
    if base.reglage(MARQUE_COQUILLE_ONT):
        return []
    base.poser_reglage(MARQUE_COQUILLE_ONT, maintenant())
    with _VERROU_REGLAGES:
        actuel = _publication()
        corriges = {k: actuel[k].replace(COQUILLE_ONT[0], COQUILLE_ONT[1]) for k in ("r_accroche_femme", "r_accroche_homme", "r_accroche_autre")
                    if COQUILLE_ONT[0] in str(actuel.get(k) or "")}
        if not corriges:
            return []
        publication.enregistrer(base, {**actuel, **corriges})
    _noter("reglage", "Faute corrigée dans l'accroche de La Récidive : « Nos amis on des secrets » devient « Nos amis ont des secrets ».",
           "automatique", avant={k: actuel[k] for k in corriges}, apres=corriges, annulable=True)
    return list(corriges)


def _cle_reprise(r: dict) -> str:
    """Clé stable d'une ancienne ligne : son numéro, son geste, sa date et son texte (empreinte). Une base restaurée en
    arrière réutilise des numéros pour d'autres lignes : sans l'empreinte, celles-ci seraient prises pour déjà reprises."""
    graine = "\x1f".join(str(r.get(k) or "") for k in ("id", "geste", "le", "personne_id", "detail"))
    return f"gazette-{r['id']}-{hashlib.sha1(graine.encode()).hexdigest()[:12]}"


def _lignes_a_reprendre(base: Base, j) -> list[dict]:
    deja = _cles_migrees(j)
    return [r for r in base.anciennes_lignes() if _cle_reprise(r) not in deja]


def _reprendre_lot(j, lot: list[dict]) -> int:
    return sum(j.migrer([_ligne_ancienne(r)], _cle_reprise(r)) for r in lot)


TAILLE_LOT_REPRISE = 200


def _reprendre_ancien_historique(base: Base, j) -> int:
    """Reprise sans perte de l'ancienne table `journal` (S2), d'un seul tenant (tests, petites bases) : chaque ligne
    entre au Journal commun, NON annulable et jamais purgée. Une clé stable PAR LIGNE (`_cle_reprise`, table `migrations`
    du Journal), pas de marque globale : une base restaurée en arrière ou un journal refait se rattrape seul au démarrage
    suivant, sans doublon. Toute erreur est notée, jamais bloquante. Rend le nombre de lignes reprises."""
    try:
        return _reprendre_lot(j, _lignes_a_reprendre(base, j))
    except Exception as exc:                                       # noqa: BLE001
        log.warning("reprise de l'ancien historique ratée (%s)", maison.message_erreur(exc))
        return 0


async def _reprendre_en_fond(base: Base, j, lot: int = TAILLE_LOT_REPRISE) -> int:
    """La même reprise, hors du démarrage : par lots, dans un fil, l'appli répond (/health) pendant ce temps."""
    repris = 0
    try:
        restantes = await asyncio.to_thread(_lignes_a_reprendre, base, j)
        for i in range(0, len(restantes), lot):
            repris += await asyncio.to_thread(_reprendre_lot, j, restantes[i:i + lot])
            await asyncio.sleep(0)
    except asyncio.CancelledError:
        raise
    except Exception as exc:                                       # noqa: BLE001
        log.warning("reprise de l'ancien historique ratée (%s)", maison.message_erreur(exc))
    return repris


# ================================================================ connexion

@app.get("/api/session")
def session(request: Request):
    return {"connecte": ETAT["sessions"].connecte(request.cookies), "version": __version__,
            "lecture_seule": ETAT["cfg"].lecture_seule, "lecture_seule_origine": _origine_lecture_seule()}


@app.post("/api/connexion")
async def connexion(request: Request, corps: dict = Body(...)):
    s = ETAT["sessions"]
    if ETAT["cfg"].attente_connexion:
        await asyncio.sleep(s.attente())
    if not s.verifier_mot_de_passe(str(corps.get("mot_de_passe", ""))):
        raise HTTPException(401, "Mot de passe incorrect.")
    r = JSONResponse({"ok": True})
    r.set_cookie(s.cookie, s.creer(), max_age=DUREE, httponly=True, samesite="strict", secure=en_https(request))
    return r


@app.post("/api/deconnexion")
def deconnexion():
    s = ETAT["sessions"]
    s.generation += 1
    try:
        _fichier_generation(ETAT["cfg"]).write_text(str(s.generation))
    except OSError:
        pass
    r = JSONResponse({"ok": True})
    r.delete_cookie(s.cookie)
    r.delete_cookie(COMMUN)
    return r


# ================================================================ outils

def _date(v, nom: str = "date") -> date:
    try:
        return date.fromisoformat(str(v or "")[:10])
    except ValueError:
        raise HTTPException(422, f"{nom.capitalize()} illisible (AAAA-MM-JJ).")


def _personne_ou_404(pid: int) -> dict:
    p = ETAT["base"].personne(pid)
    if not p:
        raise HTTPException(404, "Fiche introuvable.")
    return p


def _prenom(p: dict) -> str:
    return p.get("prenom") or p["nom"].split(" ")[0]


def _sejours_de(pid: int) -> list[dict]:
    return [s for s in ETAT["base"].sejours() if any(i["personne_id"] == pid for i in s["invites"])]


def _anniversaires_de(p: dict) -> list[dict]:
    """Les séjours à venir de cette personne où son anniversaire est proche (± 14 jours)."""
    if not p.get("naissance"):
        return []
    sortie, ignores = [], ETAT["base"].ignores("anniversaire")
    for s in _sejours_de(p["id"]):
        cas = anniversaire.proche(date.fromisoformat(p["naissance"]), date.fromisoformat(s["du"]),
                                  date.fromisoformat(s["jusqu_au"]))
        if cas:
            cle = f"{p['id']}:{s['du']}"
            sortie.append({**cas, "cle": cle, "ignore": cle in ignores, "sejour": {k: s[k] for k in ("chambre", "du", "jusqu_au")},
                           "phrases": anniversaire.phrases(cas, _prenom(p))})
    return sortie


def _resume(p: dict) -> dict:
    lv = ETAT["base"].livret(p["id"]) or {}
    c = lv.get("contenu") or {}
    sej = _sejours_de(p["id"])
    return {"id": p["id"], "nom": p["nom"], "prenom": p["prenom"], "naissance": p["naissance"], "pays": p["pays"],
            "alias": p["alias"], "sejours_avant": p.get("sejours_avant", 0), "dernier_avant": p.get("dernier_avant", ""),
            "etat": lv.get("etat", "a_preparer"), "erreur": lv.get("erreur", ""),
            "approuve_le": lv.get("approuve_le", ""), "une": (c.get("une") or {}).get("titre", ""),
            "prochain_sejour": ({k: sej[0][k] for k in ("chambre", "du", "jusqu_au")} if sej else None),
            "anniversaire": next((a for a in _anniversaires_de(p) if not a["ignore"]), None)}


def _publication() -> dict:
    return publication.charger(ETAT["base"])


def _modele_demande(corps) -> str | None:
    """0.22 : `{"second": true}` dans le corps d'une demande à l'IA → le second modèle (réglage `modele_second`) ;
    sinon None, le modèle habituel (GAZETTE_OLLAMA_MODELE). Réglage vide : refus 400 (le bouton est caché)."""
    if not isinstance(corps, dict) or corps.get("second") is not True:
        return None
    m = str(_publication().get("modele_second") or "").strip()
    if not m:
        raise HTTPException(400, "Second modèle de l'IA pas réglé (Connexion › IA du PC) : "
                                 "« Autres propositions » est coupé.")
    return m


def _ia_etat() -> dict:
    """État de l'IA pour les écrans, avec le second modèle réglé (vide : pas de bouton « Autres propositions ») ; il
    s'ajoute aux réglages lus de Connexion › IA du PC."""
    e, second = ETAT["ollama"].etat(), str(_publication().get("modele_second") or "").strip()
    e["guide"]["reglages"].insert(2, {"nom": "Second modèle", "valeur": (f"{second} (« Autres propositions » ; Connexion › IA du PC)"
                                                                        if second else "pas réglé (Connexion › IA du PC) : pas de bouton « Autres propositions »")})
    return {**e, "modele_second": second}


ANNUAIRE = maison.Annuaire()


def _adresse() -> str:
    """Adresse de Gazette pour le navigateur (liens des notifications de Home Assistant), lue dans l'Anneau
    (tuile « Gazette ») seulement (0.8 : plus de variable de repli) ; inconnue : liens relatifs. Les liens partent
    vers HA, pas vers la page ouverte : jamais l'adresse privée (prive=False). Schéma, hôte et port seulement :
    un chemin donnait un lien faux."""
    return racine(ANNUAIRE.adresse("Gazette", prive=False, repli=""))


def _lien(pid: int) -> str:
    adresse = _adresse()
    return f"{adresse}/#/livret/{pid}" if adresse else f"/#/livret/{pid}"


def _lien_edition(rid: int) -> str:
    adresse = _adresse()
    return f"{adresse}/#/recidive/{rid}" if adresse else f"/#/recidive/{rid}"


def _origine_lecture_seule() -> str:
    """« maison » (MAISON_LECTURE_SEULE), « appli » (GAZETTE_LECTURE_SEULE) ou « » : pour l'écran."""
    cfg: Config = ETAT["cfg"]
    return (cfg.lecture_seule_origine or "appli") if cfg.lecture_seule else ""


# ================================================================ fiches et livrets

def _resume_edition(ed: dict, p: dict | None = None) -> dict:
    p = p or ETAT["base"].personne(ed["personne_id"]) or {"nom": "?"}
    vues = [x for x in ed["photos"] if not x.get("retiree")]
    return {"id": ed["id"], "personne_id": ed["personne_id"], "nom": p["nom"], "sejour_du": ed["sejour_du"],
            "numero": ed["numero_main"] or ed["numero"], "etat": ed["etat"], "erreur": ed["erreur"],
            "photos": len(vues), "anciens": sum(1 for x in vues if x.get("ancien")), "approuve_le": ed["approuve_le"]}


@app.get("/api/livrets")
def livrets():
    """0.9 : chaque invité d'un séjour à venir porte `edition` (La Récidive de ce séjour) ou rien (la Gazette)."""
    base: Base = ETAT["base"]
    sejours = base.sejours()
    for s in sejours:
        for i in s["invites"]:
            ed = _edition_du_sejour(i["personne_id"], s["du"]) if i["personne_id"] and not i["test"] else None
            i["edition"] = _resume_edition(ed) if ed and ed["etat"] != "vide" else None
    ranges = {(a["journal"], a["id"]) for a in _archives()}       # 0.20 : rangés dans les Archives
    return {"livrets": [_resume(p) for p in base.personnes() if ("gazette", p["id"]) not in ranges], "sejours": sejours,
            "etats": list(ETATS), "archives": len(ranges),
            "recidives": [_resume_edition(ed) for ed in base.recidives() if ("recidive", ed["id"]) not in ranges]}


def _champs_personne(corps: dict, exiger: bool) -> dict:
    champs = {}
    if exiger or "nom" in corps:
        nom = " ".join(str(corps.get("nom", "")).split())[:80]
        if not nom:
            raise HTTPException(422, "Nom manquant.")
        champs["nom"] = nom
    if "prenom" in corps or exiger:
        champs["prenom"] = " ".join(str(corps.get("prenom") or "").split())[:40] or (champs.get("nom", "").split(" ")[0] if exiger else "")
    if exiger or "naissance" in corps:
        d = _date(corps.get("naissance"), "date de naissance")
        if not date(1900, 1, 1) <= d <= date.today():
            raise HTTPException(422, "Date de naissance hors des dates possibles.")
        champs["naissance"] = d.isoformat()
    if "pays" in corps:
        champs["pays"] = str(corps.get("pays") or "France")[:40]
    if "alias" in corps:
        champs["alias"] = [" ".join(str(a).split())[:80] for a in (corps.get("alias") or []) if str(a).strip()][:8]
    if "sejours_avant" in corps:                 # 0.9 : séjours d'avant Gazette (comptent pour le N° de La Récidive)
        try:
            n = int(corps.get("sejours_avant") or 0)
        except (TypeError, ValueError):
            raise HTTPException(422, "Nombre de séjours d'avant Gazette illisible.")
        if not 0 <= n <= 99:
            raise HTTPException(422, "Nombre de séjours d'avant Gazette hors des valeurs possibles (0 à 99).")
        champs["sejours_avant"] = n
    if "dernier_avant" in corps:
        v = str(corps.get("dernier_avant") or "").strip()
        if v:
            d = _date(v, "date du dernier séjour d'avant Gazette")
            if d > date.today():
                raise HTTPException(422, "Le dernier séjour d'avant Gazette ne peut pas être dans le futur.")
            v = d.isoformat()
        champs["dernier_avant"] = v
    return champs


@app.post("/api/personnes")
def creer_personne(corps: dict = Body(...)):
    c = _champs_personne(corps, exiger=True)
    base: Base = ETAT["base"]
    pid = base.creer_personne(c["nom"], c["prenom"], c["naissance"], c.get("pays", "France"), c.get("alias"))
    _noter("fiche", f"Fiche de {c['nom']} créée.")
    demander_preparation(pid)
    return {"id": pid}


@app.put("/api/personnes/{pid}")
def modifier_personne(pid: int, corps: dict = Body(...)):
    avant = _personne_ou_404(pid)
    c = _champs_personne(corps, exiger=False)
    ETAT["base"].modifier_personne(pid, **c)
    _noter("fiche", f"Fiche de {avant['nom']} modifiée.")
    if c.get("naissance") and c["naissance"] != avant["naissance"]:
        demander_preparation(pid)
    if "sejours_avant" in c or "dernier_avant" in c:      # le N° et la fenêtre des séjours à venir changent
        for s in _sejours_de(pid):
            if any(i["personne_id"] == pid and i["test"] for i in s["invites"]):      # 0.34 : séjour « test » : rien
                continue
            ed = _edition_du_sejour(pid, s["du"])
            if ed and ed["etat"] in ("a_preparer", "a_relire", "vide") and "dernier_avant" in c:
                demander_recidive(ed["id"])
    return {"ok": True}


@app.delete("/api/personnes/{pid}")
def supprimer_personne(pid: int, corps: dict | None = Body(None)):
    fiche_supprimee = _personne_ou_404(pid)
    # 0.20.9 : confirmation exigée côté serveur ({"confirmation": true} dans le corps)
    if not isinstance(corps, dict) or corps.get("confirmation") is not True:
        raise HTTPException(400, "Suppression non confirmée : envoyer {\"confirmation\": true}.")
    # 0.20.6 : copie de la base avant (livret, Récidives et scandales publiés partent avec la fiche)
    ETAT["base"].copie(ETAT["cfg"].data / "sauvegardes", f"gazette-{maintenant()[:19].replace(':', '-')}-avant-suppression-{pid}.db")
    ETAT["base"].supprimer_personne(pid)
    _noter("fiche", f"Fiche de {fiche_supprimee['nom']} supprimée (copie de la base gardée avant).")
    return {"ok": True}


@app.get("/api/livrets/{pid}")
def livret(pid: int):
    p = _personne_ou_404(pid)
    lv = ETAT["base"].livret(pid)
    naissance = date.fromisoformat(p["naissance"])
    j = _publication()
    return {"personne": p, "livret": {**lv, "mot_defaut": rendu.mot_par_defaut(p, naissance, j),
                                      "code_barres_defaut": rendu.message_code_barres(_prenom(p)), "cadrages": R.CADRAGES,
                                      "immich": ETAT["immich"].actif},
            "ia": {"modele": ia.MODELE, "modele_second": _ia_etat()["modele_second"]},
            "sejours": _sejours_de(pid), "anniversaires": _anniversaires_de(p), "signature": j["signature"]}


@app.put("/api/livrets/{pid}")
def enregistrer_livret(pid: int, corps: dict = Body(...)):
    """Les modifications de la relecture. Un livret approuvé qui change repasse « à relire »."""
    p = _personne_ou_404(pid)
    base: Base = ETAT["base"]
    lv = base.livret(pid)
    champs = {}
    if "contenu" in corps and isinstance(corps["contenu"], dict):
        recu = corps["contenu"]
        contenu = {**lv["contenu"], **{k: v for k, v in recu.items()
                                       if k in ("une", "breves", "p2", "chrono", "musique", "cinema", "nes", "morts")}}
        for cle in ("musique", "cinema"):
            if cle in recu and recu[cle] != lv["contenu"].get(cle):
                contenu[cle + "_main"] = True            # écrit à la main : une nouvelle préparation le garde
        champs["contenu"] = contenu
    if "mot" in corps:
        champs["mot"] = str(corps["mot"] or "")[:4000]
    if "accent" in corps:
        champs["accent"] = str(corps["accent"] or "#9E1B1B")[:7]
    if "photo" in corps:                       # 0.13 : photo de la page 4 (une des photos proposées, ou aucune)
        ph = corps["photo"] if isinstance(corps["photo"], dict) else {}
        permis = {x["id"] for x in lv["photos_choix"]}
        if ph.get("id") in permis:
            ancienne = lv["photo"] if lv["photo"].get("id") == ph["id"] else {}
            date_ = next(x["date"] for x in lv["photos_choix"] if x["id"] == ph["id"])
            champs["photo"] = {**ancienne, "id": ph["id"], "date": date_,
                               "cadrage": ph.get("cadrage") if ph.get("cadrage") in R.CADRAGES else "haut",
                               "legende": " ".join(str(ph.get("legende") or "").split())[:160],
                               "description": " ".join(str(ph.get("description") or "").split())[:400]}
        else:
            champs["photo"] = {}
    if "valides" in corps:                     # 0.17 : éléments validés (ne change pas l'état du livret)
        valides = _valides(corps["valides"])
        if len(corps) == 1:
            base.maj_livret(pid, valides=valides)
            return {"ok": True, "etat": base.livret(pid)["etat"]}
        champs["valides"] = valides
    if "code_barres" in corps:                 # 0.13 : vide = « Bienvenue, {prénom} ! »
        champs["code_barres"] = " ".join(str(corps.get("code_barres") or "").split())[:code_barres.MAXI]
    if champs:
        # 0.17 : un livret approuvé repasse « à relire » seulement si un contenu change (pas pour une validation)
        repasse = lv["etat"] == "approuve" and any(k != "valides" and champs[k] != lv.get(k) for k in champs)
        if repasse:
            champs["etat"], champs["approuve_le"] = "a_relire", ""
        base.maj_livret(pid, **champs)
        if set(champs) - {"valides"}:          # une validation seule n'est pas une modification de la publication
            _noter_enregistrement(f"La Gazette de {p['nom']}", repasse)
    return {"ok": True, "etat": base.livret(pid)["etat"]}


@app.post("/api/livrets/{pid}/choisir")
def choisir(pid: int, corps: dict = Body(...)):
    """Remplace un bloc par une proposition : {bloc: une|breve|p2|chrono, proposition, index (rang du bloc)}."""
    p = _personne_ou_404(pid)
    base: Base = ETAT["base"]
    lv = base.livret(pid)
    bloc = corps.get("bloc")
    if bloc not in BLOCS:
        raise HTTPException(422, "Bloc inconnu.")
    pool = lv["propositions"].get("annee" if bloc == "chrono" else "evenements", [])
    f = next((x for x in pool if x["id"] == corps.get("proposition")), None)
    if not f:
        raise HTTPException(404, "Proposition introuvable.")
    d = date.fromisoformat(p["naissance"])
    nouveau = bloc_depuis(f, bloc, d)
    c = lv["contenu"]
    if bloc == "une":
        c["une"] = nouveau
    else:
        cle = {"breve": "breves", "chrono": "chrono", "p2": "p2"}[bloc]
        liste = c["p2"]["items"] if bloc == "p2" else c.setdefault(cle, [])
        i = corps.get("index")
        if isinstance(i, int) and 0 <= i < len(liste):
            liste[i] = nouveau
        else:
            liste.append(nouveau)
        if bloc == "chrono":
            liste.sort(key=lambda x: x.get("date", ""))
        if bloc == "p2":
            liste.sort(key=lambda x: x.get("date", ""))
    base.maj_livret(pid, contenu=c, **({"etat": "a_relire", "approuve_le": ""} if lv["etat"] == "approuve" else {}))
    return {"ok": True, "contenu": c}


@app.post("/api/livrets/{pid}/preparer")
def repreparer(pid: int, corps: dict = Body(default={})):
    """Prépare de nouveau le livret (le mot des hôtes, la musique et le cinéma sont gardés).
    `relire: true` oublie d'abord les pages gardées pour cette date."""
    p = _personne_ou_404(pid)
    if corps.get("relire"):
        d = date.fromisoformat(p["naissance"])
        src = ETAT["sources"]
        for cle in (f"wp:fr:{src.titre_mois(d.year, d.month)}", f"wp:fr:{d.year} en France", f"wp:fr:{d.year}",
                    f"wp:fr:{src.titre_jour(d.day, d.month)}", f"wp:en:{src.titre_mois_en(d.year, d.month)}",
                    f"lar:{d.year:04d}-{d.month:02d}"):
            ETAT["base"].oublier_sources(cle)
    demander_preparation(pid)
    return {"ok": True}


@app.post("/api/livrets/{pid}/photos")
def chercher_photos_livret(pid: int):
    """0.13 : (re)cherche les 6 photos d'Immich proposées pour la page 4. La photo choisie reste choisie si elle en fait
    encore partie."""
    p = _personne_ou_404(pid)
    message = _chercher_photos_gazette(pid, p)
    lv = ETAT["base"].livret(pid)
    if lv["photo"].get("id") and lv["photo"]["id"] not in {x["id"] for x in lv["photos_choix"]}:
        ETAT["base"].maj_livret(pid, photos_choix=lv["photos_choix"] + [{"id": lv["photo"]["id"], "date": lv["photo"].get("date", "")}])
    return {"message": message, "photos_choix": ETAT["base"].livret(pid)["photos_choix"]}


@app.get("/api/livrets/{pid}/photos/{asset}")
def photo_livret(pid: int, asset: str):
    _personne_ou_404(pid)
    if asset not in {x["id"] for x in ETAT["base"].livret(pid)["photos_choix"]}:
        raise HTTPException(404, "Photo introuvable pour ce livret.")
    octets = ETAT["immich"].gardee(asset) or ETAT["immich"].apercu(asset)
    if not octets:
        raise HTTPException(404, "Aperçu indisponible (Immich injoignable ?).")
    return Response(octets, media_type="image/jpeg", headers={"Cache-Control": "private, max-age=86400"})


@app.post("/api/livrets/{pid}/photo/proposer")
def proposer_legende_livret(pid: int, corps: dict = Body(default={})):
    """0.13 : {description} → 5 légendes façon presse de l'année de naissance pour la photo choisie, d'après la
    description du propriétaire, l'album parlant et les personnes d'Immich. Rien n'est choisi à sa place."""
    p = _personne_ou_404(pid)
    modele = _modele_demande(corps)
    lv = ETAT["base"].livret(pid)
    ph = dict(lv["photo"])
    if not ph.get("id"):
        raise HTTPException(409, "Choisis d'abord une photo.")
    if "contexte" not in ph and ETAT["immich"].actif:
        ph["contexte"] = ETAT["immich"].contexte(ph["id"], (_contact(p) or {}).get("immich_id") or "")
    description = " ".join(str(corps.get("description") or "").split())[:400]
    ctx = texte_contexte(ph.get("contexte"))
    if len(description) < 3 and not ctx:
        raise HTTPException(422, "Décris d'abord la photo en quelques mots (aucun album parlant ni personne connue dans Immich).")
    texte = "\n".join(t for t in (f"Ce que montre la photo, d'après l'hôte : « {description} »" if len(description) >= 3 else "",
                                    f"D'après la photothèque : {ctx}" if ctx else "",
                                    f"Prise le {ph['date']}" if ph.get("date") else "") if t)
    contact = _contact(p) or {}
    try:
        props = ETAT["ollama"].gazette("legende", texte, int(p["naissance"][:4]), None, _prenom(p), contact.get("genre", ""),
                                       modele=modele)
    except ValueError as ex:
        raise HTTPException(422, str(ex))
    except RuntimeError as ex:
        raise HTTPException(503, str(ex))
    props = _filtrer(props, _interdits_du_numero(p))          # 0.23 : sujets interdits de la personne
    ETAT["base"].maj_livret(pid, photo={**ph, "description": description, "propositions": props})
    _noter("ia", f"L'IA du PC a proposé {len(props)} légende(s) de photo pour la Gazette de {p['nom']}.", service="ia-pc")
    return {"propositions": props, "contexte": ph.get("contexte") or {}, "modele": modele or ia.MODELE}


def _valides(v) -> dict:
    """0.17 : {clé d'élément : empreinte de son contenu au moment de la validation}, bornés."""
    if not isinstance(v, dict):
        return {}
    return {str(k)[:60]: str(x)[:24] for k, x in list(v.items())[:300] if isinstance(x, (str, int))}


def _evenements_du_livret(lv: dict | None) -> list[str]:
    """0.17 : les titres des événements racontés dans la Gazette (une, brèves, page 2), pour le mot des hôtes."""
    c = (lv or {}).get("contenu") or {}
    res = [(c.get("une") or {}).get("titre", "")]
    res += [b.get("titre", "") for b in c.get("breves") or [] if not b.get("masque")]
    res += [b.get("titre", "") for b in (c.get("p2") or {}).get("items") or [] if not b.get("masque")]
    return [t.strip() for t in dict.fromkeys(res) if t and t.strip()][:8]


@app.post("/api/livrets/{pid}/ia")
def ia_livret(pid: int, corps: dict = Body(...)):
    """0.12 : aides de l'IA du PC pour la Gazette classique, sur le texte affiché (même pas enregistré) :
    {action: titres | raccourcir | journal | traduire | mot, texte, signes?}. Rend des propositions ; rien n'est
    changé dans le livret (le propriétaire choisit, puis enregistre)."""
    p = _personne_ou_404(pid)
    modele = _modele_demande(corps)
    action = str(corps.get("action") or "")
    if action not in ACTIONS_GAZETTE:
        raise HTTPException(422, "Aide inconnue.")
    try:
        signes = int(corps["signes"]) if corps.get("signes") else None
    except (TypeError, ValueError):
        signes = None
    contact = _contact(p) if action == "mot" else {}
    evenements = _evenements_du_livret(ETAT["base"].livret(pid)) if action == "mot" else None
    # 0.23 : mot des hôtes — 3 à 5 pépites de la fiche complète + ton ; avec la fiche, l'ancien texte « Pour les
    # journaux » n'est plus envoyé (il est versé dans la fiche)
    fiche_txt, tirage = _tirage(p, "gazette", pid, "mot") if action == "mot" else ("", {})
    if action == "mot":                                   # 0.25 : quelques mots de la banque, pour le ton
        fiche_txt = _avec_banque(fiche_txt, "mot", p, contact.get("genre", ""), _mots_parus(p))
    indices = "" if (action == "mot" and _fiche_ia(p)) else contact.get("journaux", "")
    try:
        props = ETAT["ollama"].gazette(action, str(corps.get("texte") or ""), int(p["naissance"][:4]), signes,
                                       _prenom(p), contact.get("genre", ""), indices, _publication()["chez"],
                                       evenements, modele=modele, fiche=fiche_txt)
    except ValueError as ex:
        raise HTTPException(422, str(ex))
    except RuntimeError as ex:
        raise HTTPException(503, str(ex))
    if action == "mot":
        props = _filtrer(props, _interdits_du_numero(p))
        _garder_tirage(tirage, props)
    _noter("ia", f"L'IA du PC a fait {len(props)} proposition(s) pour la Gazette de {p['nom']} ({_NOMS_ACTIONS_IA.get(action, action)}).",
           service="ia-pc")
    return {"propositions": props, "modele": modele or ia.MODELE}


@app.post("/api/livrets/{pid}/mot/ajouter")
def ajouter_au_mot(pid: int, corps: dict = Body(...)):
    """Ajoute une phrase (anniversaire) à la fin du mot des hôtes."""
    p = _personne_ou_404(pid)
    phrase = " ".join(str(corps.get("phrase", "")).split())[:400]
    if not phrase:
        raise HTTPException(422, "Phrase vide.")
    base: Base = ETAT["base"]
    lv = base.livret(pid)
    mot = lv["mot"] or rendu.mot_par_defaut(p, date.fromisoformat(p["naissance"]), _publication())
    base.maj_livret(pid, mot=mot.rstrip() + "\n\n" + phrase,
                    **({"etat": "a_relire", "approuve_le": ""} if lv["etat"] == "approuve" else {}))
    if corps.get("cle"):
        base.ignorer("anniversaire", str(corps["cle"])[:60])
    return {"ok": True}


def _rendre(pid: int, mode: str) -> tuple[str, dict, dict]:
    p = _personne_ou_404(pid)
    lv = ETAT["base"].livret(pid)
    return rendu.document(p, lv, _publication(), mode=mode, image=ETAT["immich"].gardee), p, lv


@app.get("/api/livrets/{pid}/apercu")
def apercu(pid: int, mode: str = "ecran"):
    doc, _, _ = _rendre(pid, mode if mode in ("ecran", "impose", "lecture") else "ecran")
    return HTMLResponse(doc, headers={"Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; font-src data:; img-src data:"})


@app.get("/api/livrets/{pid}/pdf")
def telecharger(pid: int, mode: str = "impose"):
    mode = mode if mode in ("impose", "lecture") else "impose"
    doc, p, _ = _rendre(pid, mode)
    try:
        contenu, deborde = rendu.pdf(doc, mode)
    except rendu.RenduImpossible as ex:
        raise HTTPException(503, str(ex))
    _noter("pdf", f"PDF {_MODES_PDF[mode]} de la Gazette de {p['nom']} fabriqué.")
    nom = "gazette-" + "".join(ch if ch.isalnum() else "-" for ch in p["nom"].lower()).strip("-") + f"-{mode}.pdf"
    return Response(contenu, media_type="application/pdf",
                    headers={"Content-Disposition": f'attachment; filename="{nom}"', "X-Debordements": ",".join(map(str, deborde))})


@app.get("/api/livrets/{pid}/mesure")
def mesure(pid: int):
    """Place prise par chaque bloc et place qui manque, page par page (blocs en rouge, compteurs et
    remplacements en vert dans l'éditeur). 503 sans Chromium : l'éditeur s'en passe."""
    doc, _, _ = _rendre(pid, "lecture")
    try:
        return {"pages": rendu.mesurer(doc)}
    except rendu.RenduImpossible as ex:
        raise HTTPException(503, str(ex))


@app.post("/api/livrets/{pid}/approuver")
def approuver(pid: int):
    """Contrôle qu'aucune page ne déborde, puis approuve. Rien ne s'imprime sans cette étape."""
    doc, p, lv = _rendre(pid, "impose")
    if not (lv.get("contenu") or {}).get("une"):
        raise HTTPException(409, "Livret pas encore préparé.")
    try:
        _, deborde = rendu.pdf(doc, "impose")
    except rendu.RenduImpossible:
        deborde = []                      # sans Chromium (tests), pas de contrôle
    if deborde:
        raise HTTPException(409, "Texte trop long : la page " + ", ".join(map(str, deborde))
                            + " déborde. Raccourcis un bloc en rouge, masque-le ou remplace-le par une proposition en vert.")
    mot_ = lv.get("mot") or rendu.mot_par_defaut(p, date.fromisoformat(p["naissance"]), _publication())
    deja = None if p.get("essai_de") else _mot_deja_paru(mot_, p, sauf_livret=True)     # 0.25
    if deja:
        raise HTTPException(409, f"Ce mot des hôtes a déjà paru ({deja}) : change-le (« Banque » ou l'IA sous le mot).")
    ETAT["base"].maj_livret(pid, etat="approuve", approuve_le=maintenant())
    _noter("approbation", f"Gazette de {p['nom']} approuvée" + (" (essai)." if p.get("essai_de") else "."))
    if p.get("essai_de"):                      # 0.20 : un essai ne compte jamais
        return {"ok": True}
    if lv["etat"] != "approuve":               # 0.34 : une nouvelle parution : le numéro choisi est retiré, le compte repart
        premier = next(iter(ETAT["base"].sejours_de(pid, comptables=True)), None)
        ch = ETAT["base"].choix(p.get("carnet_personne_id") or "")
        _consommer_choix(p, premier["du"] if premier else "", 1, avec_pivot=bool(ch and ch["journal"] == "gazette"))
    _lier_journaux(p)
    # 0.23 : les pépites tirées pour le mot des hôtes retenu reçoivent `parue_le` dans carnet
    return {"ok": True, "fiche": _marquer_parues("gazette", pid, [lv.get("mot") or ""]),
            "carnet": _gazette_vers_carnet(p), "paperless": vers_paperless("gazette", pid)}


@app.post("/api/livrets/{pid}/culture")
def remplir_culture(pid: int):
    """Remplace musique et cinéma par le top 5 culturel de l'année de naissance."""
    p = _personne_ou_404(pid)
    base: Base = ETAT["base"]
    lv = base.livret(pid)
    top = ETAT["culture"].annee(int(p["naissance"][:4]))
    if not any(top.values()):
        raise HTTPException(404, f"Le top 5 culturel n'a rien pour {p['naissance'][:4]}.")
    c = lv["contenu"]
    c.update(culture.textes(top))
    c["musique_main"] = c["cinema_main"] = False
    c["sources"] = sorted(set(c.get("sources", [])) | {"top5"})
    props = lv["propositions"]
    props["culture"] = top
    base.maj_livret(pid, contenu=c, propositions=props,
                    **({"etat": "a_relire", "approuve_le": ""} if lv["etat"] == "approuve" else {}))
    return {"ok": True, "musique": c["musique"], "cinema": c["cinema"]}


# ================================================================ La Récidive : relecture, aperçu, PDF, approbation (0.9)

def _edition_ou_404(rid: int) -> tuple[dict, dict]:
    ed = ETAT["base"].recidive(rid)
    p = ETAT["base"].personne(ed["personne_id"]) if ed else None
    if not ed or not p:
        raise HTTPException(404, "Édition introuvable.")
    return ed, p


def _evenements_avant(pid: int, ed: dict) -> list[str]:
    """0.15 : les événements notés pour les séjours précédents de la personne (« 2025 : soirée Eurovision »), les plus
    récents d'abord, pour un clin d'œil de l'horoscope."""
    res = []
    for x in ETAT["base"].recidives(pid):
        if x["id"] != ed["id"] and x["sejour_du"] < ed["sejour_du"] and (x.get("evenement") or "").strip():
            res.append(f"{x['sejour_du'][:4]} : {x['evenement'].strip()}")
    p = ETAT["base"].personne(pid)               # 0.16 : et ceux rangés sur la fiche de carnet
    for x in _parus_carnet(p, ed) if p else []:
        if (x.get("evenement") or "").strip() and (x.get("le") or "") < ed["sejour_du"]:
            res.append(f"{x['le'][:4]} : {x['evenement'].strip()}")
    return list(dict.fromkeys(res))[:5]


def _deja_paru(pid: int, sauf: int) -> list[str]:
    """0.10 : les textes imprimés dans les éditions approuvées précédentes de cette personne (gros titre, légendes
    écrites ou choisies, rumeurs) : l'IA ne les reprend pas, mais peut y faire un clin d'œil."""
    res = []
    for ed in ETAT["base"].recidives(pid):
        if ed["id"] == sauf or ed["etat"] != "approuve":
            continue
        res += [ed.get("titre_une") or ""] + list(ed.get("rumeurs") or []) + [ed.get("horoscope") or ""]
        res += [ed.get("mot") or ""]                         # 0.25 : le mot des hôtes non plus
        res += [x.get("lettre", "") for x in ed.get("courrier") or []]
        res += [x.get("legende", "") for x in ed["photos"] if not x.get("retiree") and not R.est_gabarit(x)]
    # 0.16 : et ce qui est rangé sur la fiche de carnet (« Journaux parus »), même si la base de Gazette l'a perdu
    p = ETAT["base"].personne(pid)
    cette = ETAT["base"].recidive(sauf) if sauf else None
    if p:
        for x in _parus_carnet(p, cette or {}):
            res += [t.split(" — ")[0] if " / La rédaction" in t else t for t in x.get("textes") or []]
    return [x for x in dict.fromkeys(t.strip() for t in res) if x][:40]


def _mot_recidive(ed: dict, p: dict) -> str:
    return ed["mot"] or R.mot_par_defaut(ed["genre"], _prenom(p), _publication())


# ================================================================ 0.25 : mots des hôtes jamais répétés, banque

def _mots_parus_detail(p: dict, sauf_rid: int | None = None, sauf_livret: bool = False) -> list[tuple[str, str]]:
    """(mot, où) des mots des hôtes déjà imprimés pour cette personne : Gazette approuvée et Récidives approuvées
    (pas les essais). Une fiche d'essai regarde ceux de la vraie fiche."""
    base: Base = ETAT["base"]
    vraie = base.personne(p["essai_de"]) if (p.get("essai_de") or 0) > 0 else p
    if not vraie:
        return []
    res = []
    lv = base.livret(vraie["id"])
    if lv and lv["etat"] == "approuve" and not (sauf_livret and vraie["id"] == p["id"]):
        mot_ = lv.get("mot") or ""
        if not mot_ and vraie.get("naissance"):
            mot_ = rendu.mot_par_defaut(vraie, date.fromisoformat(vraie["naissance"]), _publication())
        res.append((mot_, "la Gazette"))
    for ed in base.recidives(vraie["id"]):
        if ed["id"] != sauf_rid and ed["etat"] == "approuve":
            res.append((_mot_recidive(ed, vraie), f"La Récidive N° {ed['numero_main'] or ed['numero']}"))
    return [(m, o) for m, o in res if m.strip()]


def _mots_parus(p: dict, sauf_rid: int | None = None, sauf_livret: bool = False) -> list[str]:
    return [m for m, _ in _mots_parus_detail(p, sauf_rid, sauf_livret)]


def _mot_deja_paru(mot_: str, p: dict, sauf_rid: int | None = None, sauf_livret: bool = False) -> str | None:
    """Où ce mot a déjà paru (« La Récidive N° 3 »), ou None. Proche à 82 % = le même."""
    for m, ou in _mots_parus_detail(p, sauf_rid, sauf_livret):
        if ia.proche_de(mot_, [m]):
            return ou
    return None


def _banque_rendue(sorte: str, p: dict, genre: str, n: int, exclure: list[str]) -> list[tuple[int, str]]:
    """(id, texte prêt) : n textes de la banque, balises remplacées, jamais proches de `exclure`, sans sujet interdit."""
    interdits = _interdits_de(p) if not p.get("essai_de") else []
    res: list[tuple[int, str]] = []
    for x in ETAT["base"].banque_tirer(sorte, n * 6 + 10):
        pub = _publication()
        t = B.rendre(x["texte"], _prenom(p), genre, pub["chez"], pub["village"])
        if not t:
            continue
        # 0.26 : une lettre se compare par son texte (pas sa signature ni sa réponse)
        comparer = (B.lettre(t) or {}).get("lettre", t) if sorte == "courrier" else t
        autres = [((B.lettre(y) or {}).get("lettre", y) if sorte == "courrier" else y) for _, y in res]
        exclus = [x2.split(" ::: ")[0] for x2 in exclure] if sorte == "courrier" else exclure
        if ia.proche_de(comparer, exclus + autres) or (interdits and not FI.filtrer([t], interdits)[0]):
            continue
        res.append((x["id"], t))
        if len(res) >= n:
            break
    return res


def _avec_banque(fiche_txt: str, sorte: str, p: dict, genre: str, exclure: list[str]) -> str:
    """Le texte pour l'IA, avec 5 exemples de la banque (pour le ton)."""
    ex = [t for _, t in _banque_rendue(sorte, p, genre, 5, exclure)]
    return "\n".join(x for x in (fiche_txt, B.pour_ia(ex, sorte)) if x)


def _mot_neuf_recidive(ed: dict, p: dict) -> str:
    """Si le mot par défaut a déjà paru pour cette personne : un mot de la banque jamais paru, sinon ''."""
    parus = _mots_parus(p, sauf_rid=ed["id"])
    if not parus or not ia.proche_de(R.mot_par_defaut(ed["genre"], _prenom(p), _publication()), parus):
        return ""
    tire = _banque_rendue("mot", p, ed["genre"], 1, parus)
    if tire:
        ETAT["base"].banque_servi([tire[0][0]])
    return tire[0][1] if tire else ""


@app.get("/api/banque")
def banque_etat():
    return {"comptes": {s: ETAT["base"].banque_comptes().get(s, 0) for s in B.SORTES}, "noms": B.NOMS,
            "maxi": B.MAXI, "balises": [f"{{{b}}}" for b in B.BALISES]}


@app.post("/api/banque/import")
def banque_import(corps: dict = Body(...)):
    """{texte, source} → ajoutés par sorte, déjà présents, écartés (raisons). Le fichier se lit dans le navigateur."""
    texte = str(corps.get("texte") or "")
    if len(texte) > 8_000_000:
        raise HTTPException(413, "Fichier trop gros (8 Mo au plus) : coupe-le en plusieurs.")
    lus, ecarts = B.lire(texte)
    if not any(lus.values()):
        raise HTTPException(422, "Rien de lisible : il faut des sections « # RUMEURS », « # HOROSCOPES », « # MOTS », "
                                 "« # TITRES », « # COURRIER » et une ligne « - texte » par élément." +
                            (f" Écartés : {', '.join(f'{n} {k}' for k, n in ecarts.items())}." if ecarts else ""))
    source = " ".join(str(corps.get("source") or "fichier").split())[:80]
    ajoutes, deja = {}, 0
    for sorte, textes in lus.items():
        a, d = ETAT["base"].banque_ajouter(sorte, textes, source, B.cle)
        ajoutes[sorte] = a
        deja += d
    _noter("banque", "Banque d'inspiration : " + (", ".join(f"{n} {B.NOMS[s].lower()}" for s, n in ajoutes.items() if n) or "rien de nouveau")
           + " ajouté(s).", detail=f"Source de l'import : {source}")
    return {"ajoutes": ajoutes, "deja": deja, "ecartes": ecarts, "comptes": banque_etat()["comptes"]}


@app.get("/api/banque/export")
def banque_export():
    contenu = B.exporter(ETAT["base"].banque_tout())
    return Response(contenu, media_type="text/plain; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="gazette-banque-{date.today().isoformat()}.txt"'})


@app.delete("/api/banque")
def banque_vider(sorte: str = ""):
    if sorte and sorte not in B.SORTES:
        raise HTTPException(422, "Sorte inconnue.")
    n = ETAT["base"].banque_vider(sorte or None)
    _noter("banque", f"Banque d'inspiration vidée : {n} texte(s) retiré(s)" + (f" ({B.NOMS[sorte].lower()})." if sorte else "."))
    return {"retires": n, "comptes": banque_etat()["comptes"]}


@app.post("/api/recidives/{rid}/banque")
def recidive_banque(rid: int, corps: dict = Body(...)):
    """{sorte: titre | rumeur | horoscope | mot, cible: « une » ou id de photo (titre)} → propositions tirées de la
    banque (balises remplacées), jamais déjà parues pour cette personne ; gardées comme celles de l'IA."""
    ed, p = _edition_ou_404(rid)
    sorte = str(corps.get("sorte") or "")
    if sorte not in B.SORTES:
        raise HTTPException(422, "Sorte inconnue.")
    cible = str(corps.get("cible") or "une")
    photo = next((x for x in ed["photos"] if x["id"] == cible), None)
    if sorte == "titre" and cible != "une" and not photo:
        raise HTTPException(404, "Photo introuvable dans cette édition.")
    deja = _deja_paru(p["id"], rid) + ([*_mots_parus(p, sauf_rid=rid)] if sorte == "mot" else [])
    deja += [ed.get("titre_une") or "", *(ed.get("rumeurs") or []), ed.get("horoscope") or "", ed.get("mot") or "",
             *[x.get("legende", "") for x in ed["photos"]]]
    deja += [f"{x.get('lettre', '')} ::: {x.get('signe', '')} ::: {x.get('reponse', '')}" for x in ed.get("courrier") or []]
    n = {"titre": 5, "rumeur": 8, "horoscope": 3, "mot": 3, "courrier": 4}[sorte]
    tire = _banque_rendue(sorte, p, ed["genre"], n, [x for x in deja if x.strip()])
    if not tire:
        raise HTTPException(404, f"La banque n'a rien (de neuf) en {B.NOMS[sorte].lower()} pour {_prenom(p)} : "
                                 "importe un fichier dans Connexion › Banque d'inspiration.")
    ETAT["base"].banque_servi([i for i, _ in tire])
    props = [t for _, t in tire]
    if sorte == "titre" and cible == "une":
        ETAT["base"].maj_recidive(rid, propositions_une=props)
    elif sorte == "titre":
        ETAT["base"].maj_recidive(rid, photos=[{**x, "propositions": props} if x["id"] == cible else x for x in ed["photos"]])
    elif sorte == "rumeur":
        ETAT["base"].maj_recidive(rid, propositions_rumeurs=props)
    elif sorte == "horoscope":
        ETAT["base"].maj_recidive(rid, propositions_horoscope=props)
    elif sorte == "courrier":                       # 0.26 : {lettre, signe, reponse}, comme ceux de l'IA
        props = [x for x in (B.lettre(t) for t in props) if x]
        ETAT["base"].maj_recidive(rid, propositions_courrier=props)
    return {"propositions": props, "modele": "banque"}


@app.post("/api/livrets/{pid}/banque")
def livret_banque(pid: int):
    """0.25 : 3 mots des hôtes de la banque pour la Gazette, jamais déjà parus pour cette personne."""
    p = _personne_ou_404(pid)
    genre = _contact(p).get("genre", "") if not p.get("essai_de") else ""
    tire = _banque_rendue("mot", p, genre, 3, _mots_parus(p, sauf_livret=True))
    if not tire:
        raise HTTPException(404, "La banque n'a aucun mot des hôtes (de neuf) : importe un fichier dans Connexion › Banque d'inspiration.")
    ETAT["base"].banque_servi([i for i, _ in tire])
    return {"propositions": [t for _, t in tire], "modele": "banque"}


@app.get("/api/recidives")
def liste_recidives():
    return {"recidives": [_resume_edition(ed) for ed in ETAT["base"].recidives()]}


@app.get("/api/recidives/{rid}")
def edition(rid: int):
    ed, p = _edition_ou_404(rid)
    # 0.24.2 : contexte Immich lu avant la 0.24.2 (sans tous les albums ni les personnes de la photo) : relu une fois,
    # pour que l'album s'affiche toujours et que la légende de gabarit nomme les personnes de la photo
    if ETAT["immich"].actif and ed["etat"] != "approuve" and \
            any(not x.get("retiree") and "tous" not in (x.get("contexte") or {}) for x in ed["photos"]):
        for x in list(ed["photos"]):
            if not x.get("retiree"):
                _contexte_photo(ed, next(y for y in ed["photos"] if y["id"] == x["id"]))
        ed = ETAT["base"].recidive(rid)
    j = _publication()
    if not ed["mot"] and ed["etat"] != "approuve":       # 0.25 : le mot par défaut a déjà paru → un mot de la banque
        nouveau = _mot_neuf_recidive(ed, p)
        if nouveau:
            ETAT["base"].maj_recidive(rid, mot=nouveau)
            ed = ETAT["base"].recidive(rid)
    return {"personne": p, "edition": {**ed, "mot_defaut": R.mot_par_defaut(ed["genre"], _prenom(p), _publication()),
                                       "mots_parus": _mots_parus(p, sauf_rid=rid),
                                       "accroche_defaut": R.accroche(ed["genre"], _prenom(p), _publication())},
            "signature": j["signature"], "places": R.PLACES, "titre_defaut": R.titre_une(p["nom"]),
            "code_barres_defaut": R.code_barres(_prenom(p)), "code_barres_maxi": code_barres.MAXI,
            "indices_carnet": "" if _fiche_ia(p) else (_contact(p).get("journaux") or ""),       # 0.23 : fiche complète
            "fiche_complete": bool(_fiche_ia(p)), "deja_paru": _deja_paru(p["id"], rid), "macarons": R.MACARONS, "rumeurs_maxi": R.RUMEURS, "lettres_maxi": R.LETTRES,
            "signe": R.signe(p.get("naissance", ""))[0], "cadrages": R.CADRAGES,
            "ia": {**_ia_etat(), "maxi": MAXI_TITRE},
            "sejour_retirable": _sejour_retirable(ed) if ed["etat"] != "approuve" and not ed.get("essai") else None}


def _sejour_de_edition(ed: dict) -> dict | None:
    """Le séjour de Gazette (chambre + arrivée) que porte cette édition : même arrivée, la personne parmi les invités."""
    return next((x for x in ETAT["base"].sejours(depuis="0000")
                 if x["du"] == ed["sejour_du"] and any(i["personne_id"] == ed["personne_id"] for i in x["invites"])), None)


def _sejour_retirable(ed: dict) -> dict | None:
    """0.34.1 : le séjour de cette édition peut-il être retiré avec elle (même passé) ? Pas s'il reste une édition de La
    Récidive approuvée de ce séjour, ni une Gazette approuvée qui est le premier séjour d'un invité."""
    base: Base = ETAT["base"]
    s = _sejour_de_edition(ed)
    if not s:
        return None
    raison = ""
    for i in s["invites"]:
        if not i["personne_id"]:
            continue
        r = base.recidive_de(i["personne_id"], s["du"])
        if r and r["id"] != ed["id"] and r["etat"] == "approuve":
            raison = "un numéro de La Récidive approuvé existe pour ce séjour"
        lv, q = base.livret(i["personne_id"]), base.personne(i["personne_id"])
        if lv and lv["etat"] == "approuve" and q and _numero_et_precedent(q, s["du"])[0] < 2:    # séjour de la Gazette
            raison = "une Gazette approuvée existe pour ce séjour"
    return {"id": s["id"], "chambre": s["chambre"], "du": s["du"], "jusqu_au": s["jusqu_au"],
            "possible": not raison, "raison": raison, "noms": [i["nom"] for i in s["invites"]]}


@app.delete("/api/recidives/{rid}")
def supprimer_edition(rid: int, corps: dict | None = Body(None)):
    """0.34.1 : supprime une édition de La Récidive PAS approuvée (jamais une approuvée : 409), par exemple le doublon d'un
    séjour saisi d'abord aux mauvaises dates dans HA. Confirmation exigée côté serveur ({"confirmation": true}) ; copie de
    la base avant. `retirer_sejour: true` retire aussi le séjour, même passé (seule exception au 409 « a commencé »),
    seulement s'il ne porte aucun journal approuvé ; même ménage que l'annulation (une fiche qui garde un journal
    approuvé n'est jamais supprimée). Les numéros à venir de la personne se recalculent."""
    base: Base = ETAT["base"]
    if not isinstance(corps, dict) or corps.get("confirmation") is not True:
        raise HTTPException(400, "Suppression non confirmée : envoyer {\"confirmation\": true}.")
    ed, p = _edition_ou_404(rid)
    if ed.get("essai"):
        raise HTTPException(409, "C'est une édition d'essai : « Supprimer l'essai » (Réglages › Simuler).")
    if ed["etat"] == "approuve":
        raise HTTPException(409, "Cette édition est approuvée : elle ne se supprime jamais d'ici.")
    voulu = corps.get("retirer_sejour") is True
    ret = _sejour_retirable(ed) if voulu else None
    if voulu and not ret:
        raise HTTPException(409, "Aucun séjour de Gazette ne porte cette édition : rien à retirer.")
    if voulu and not ret["possible"]:
        raise HTTPException(409, f"Le séjour ne se retire pas : {ret['raison']}.")
    base.copie(ETAT["cfg"].data / "sauvegardes", f"gazette-{maintenant()[:19].replace(':', '-')}-avant-suppression-edition.db")
    du = ed["sejour_du"]
    pids = {p["id"]}
    sejours_avant = _sejours_de_chambre(ret["chambre"]) if voulu else {}
    base.supprimer_recidive(rid)
    _noter("recidive", f"La Récidive N° {ed['numero_main'] or ed['numero']} de {p['nom']} (séjour du {_dc(du)}) supprimée à la main.")
    if voulu:
        s = next(x for x in base.sejours(depuis="0000") if x["id"] == ret["id"])
        pids |= {i["personne_id"] for i in s["invites"] if i["personne_id"]}
        for pid in pids:                          # aucune n'est approuvée (contrôlé plus haut)
            base.supprimer_recidive_du_sejour(pid, du)
        base.supprimer_sejour(s["id"])
        _noter("sejour", f"Séjour du {_dc(du)} ({s['chambre']}) retiré à la main avec l'édition en double.")
        for pid in pids:
            if (q := base.personne(pid)):
                _menage_sans_sejour(q, du, s["chambre"])
        _sejours_vers_carnet(s["chambre"], sejours_avant)
    for pid in pids:
        if base.personne(pid):
            _rafraichir_numeros(pid, sauf=du)
    return {"ok": True, "sejour_retire": voulu}


def _retirer_editions_registre(invites: list[dict], arrivee: str, rid: str, pourquoi: str) -> list[str]:
    """0.34.1 : une annonce de Registre (repris ou non) passe le séjour à `annule` ou `test` : les éditions de La Récidive
    PAS approuvées de ce séjour (même personne et même arrivée, ou identifiant Registre relié) sont supprimées. Jamais
    une édition approuvée, jamais une Gazette. Copie de la base avant, une ligne de journal par édition."""
    base: Base = ETAT["base"]
    trouvees = []
    for inv in invites:
        p = _fiche_d_invite(inv)
        if not p:
            continue
        for ed in base.recidives(p["id"]):
            if ed["etat"] != "approuve" and (ed["sejour_du"] == arrivee or ed.get("registre_id") == rid):
                trouvees.append((p, ed))
    if not trouvees:
        return []
    base.copie(ETAT["cfg"].data / "sauvegardes", f"gazette-{maintenant()[:19].replace(':', '-')}-avant-registre-{pourquoi}.db")
    faits = []
    for p, ed in trouvees:
        base.supprimer_recidive(ed["id"])
        _noter("recidive", f"La Récidive N° {ed['numero_main'] or ed['numero']} de {p['nom']} (séjour du {_dc(ed['sejour_du'])}) "
                           f"supprimée : le séjour est passé à « {pourquoi} » dans Registre.", service="registre",
               detail=f"Séjour Registre : {rid}")
        faits.append(f"{p['nom']} ({ed['sejour_du']})")
    for p, ed in trouvees:
        _rafraichir_numeros(p["id"], sauf=ed["sejour_du"])
    return faits


@app.put("/api/recidives/{rid}")
def enregistrer_edition(rid: int, corps: dict = Body(...)):
    """La relecture : N° corrigé à la main, accroche, mot, légendes, photos retirées ou remises. Une édition approuvée
    qui change repasse « à relire »."""
    ed, p_ed = _edition_ou_404(rid)
    champs = {}
    if "numero_main" in corps:
        v = corps.get("numero_main")
        if v in (None, "", 0):
            champs["numero_main"] = None
        else:
            try:
                n = int(v)
            except (TypeError, ValueError):
                raise HTTPException(422, "Numéro illisible.")
            if not 2 <= n <= 99:
                raise HTTPException(422, "Numéro hors des valeurs possibles (2 à 99).")
            champs["numero_main"] = n
    if "accroche" in corps:
        champs["accroche"] = " ".join(str(corps.get("accroche") or "").split())[:80]
    if "mot" in corps:
        champs["mot"] = str(corps.get("mot") or "")[:4000]
    if "macaron" in corps:                      # 0.9.2 : place du macaron « Exclusif ! » (ou aucun)
        if corps.get("macaron") not in R.MACARONS:
            raise HTTPException(422, "Place du macaron inconnue (hg, hd, bg, bd ou aucun).")
        champs["macaron"] = corps["macaron"]
    if "titre_une" in corps:                    # 0.9.1 : vide = « [Nom] revient ! »
        champs["titre_une"] = " ".join(str(corps.get("titre_une") or "").split())[:90]
    if isinstance(corps.get("rumeurs"), list):     # 0.9.7 : 4 rumeurs au plus, imprimées en page 3
        champs["rumeurs"] = [x for x in (sans_numero(" ".join(str(x).split()))[:160] for x in corps["rumeurs"]) if x][:R.RUMEURS]
    if isinstance(corps.get("courrier"), list):    # 0.11 : 2 lettres au plus, page 4
        lettres_ = []
        for x in corps["courrier"]:
            if isinstance(x, dict):
                l = {k: " ".join(str(x.get(k) or "").split())[:n] for k, n in (("lettre", 260), ("signe", 60), ("reponse", 140))}
                if l["lettre"]:
                    lettres_.append(l)
        champs["courrier"] = lettres_[:R.LETTRES]
    if "code_barres" in corps:                 # 0.11.4 : vide = « Reviens vite, {prénom} ! »
        champs["code_barres"] = " ".join(str(corps.get("code_barres") or "").split())[:60]
    if "horoscope" in corps:
        champs["horoscope"] = sans_numero(" ".join(str(corps.get("horoscope") or "").split()))[:280]
    if "valides" in corps:                     # 0.17 : éléments validés à la relecture
        champs["valides"] = _valides(corps["valides"])
    if "evenement" in corps:                   # 0.15 : événement du séjour, pour l'IA seulement (jamais imprimé)
        champs["evenement"] = " ".join(str(corps.get("evenement") or "").split())[:200]
    if "indices_rumeurs" in corps:
        champs["indices_rumeurs"] = " ".join(str(corps.get("indices_rumeurs") or "").split())[:400]
    if "description_une" in corps:
        champs["description_une"] = " ".join(str(corps.get("description_une") or "").split())[:400]
    if isinstance(corps.get("photos"), list):
        recues = {str(x.get("id")): x for x in corps["photos"] if isinstance(x, dict)}
        photos = []
        for x in ed["photos"]:
            r = recues.get(x["id"])
            if r:
                x = {**x, "legende": " ".join(str(r.get("legende", x["legende"])).split())[:220] or R.legende(x),
                     "retiree": bool(r.get("retiree", x.get("retiree"))),
                     "description": " ".join(str(r.get("description", x.get("description", ""))).split())[:400],
                     "cadrage": r.get("cadrage") if r.get("cadrage") in R.CADRAGES else x.get("cadrage", "haut")}
            photos.append(x)
        champs["photos"] = photos
    if champs:
        # 0.17 : une édition approuvée repasse « à relire » seulement si un contenu change (pas pour une validation)
        repasse = ed["etat"] == "approuve" and any(k != "valides" and champs[k] != ed.get(k) for k in champs)
        if repasse:
            champs["etat"], champs["approuve_le"] = "a_relire", ""
        if "photos" in champs and ed["etat"] in ("a_relire", "approuve") and not any(not x["retiree"] for x in champs["photos"]):
            raise HTTPException(409, "Toutes les photos seraient retirées : remets-en une, ou « Compléter » pour en chercher d'autres.")
        ETAT["base"].maj_recidive(rid, **champs)
        if set(champs) - {"valides"}:
            _noter_enregistrement(f"La Récidive N° {ed['numero_main'] or ed['numero']} de {p_ed['nom']}", repasse)
    return {"ok": True, "etat": ETAT["base"].recidive(rid)["etat"]}


def _contexte_photo(ed: dict, photo: dict | None) -> dict:
    """0.12 : le contexte Immich d'une photo (albums parlants, personnes), lu une fois puis gardé dans l'édition."""
    if not photo:
        return {"albums": [], "personnes": []}
    if "tous" not in (photo.get("contexte") or {}) and ETAT["immich"].actif:    # 0.24.2 : relu s'il date d'avant
        ctx = ETAT["immich"].contexte(photo["id"], ed.get("immich_id") or "")
        photos = [{**x, "contexte": ctx, **({"legende": R.legende({**x, "contexte": ctx})} if R.est_gabarit(x) else {})}
                  if x["id"] == photo["id"] else x for x in ed["photos"]]
        ETAT["base"].maj_recidive(ed["id"], photos=photos)
        photo["contexte"] = ctx
        ed["photos"] = photos
    return photo.get("contexte") or {"albums": [], "personnes": []}


@app.post("/api/recidives/{rid}/proposer")
def proposer_titres(rid: int, corps: dict = Body(...)):
    """0.9.1 : {cible: « une » ou l'id d'une photo, description} → 5 titres de 60 caractères au plus, proposés par
    l'IA du PC d'après la description écrite par le propriétaire (la photo ne part pas). La description et les propositions
    sont gardées ; rien n'est choisi à sa place. PC injoignable : 503 avec la marche à suivre."""
    ed, p = _edition_ou_404(rid)
    modele = _modele_demande(corps)
    cible = str(corps.get("cible") or "")
    description = " ".join(str(corps.get("description") or "").split())[:400]
    photo = next((x for x in ed["photos"] if x["id"] == cible), None)
    if cible != "une" and not photo:
        raise HTTPException(404, "Photo introuvable dans cette édition.")
    une = next((x for x in ed["photos"] if not x.get("retiree")), None)      # la photo de la une : la première gardée
    contexte = _contexte_photo(ed, une if cible == "une" else photo)
    fiche_txt, tirage = _tirage(p, "recidive", rid, cible)          # 0.23 : pépites de la fiche complète
    fiche_txt = _avec_banque(fiche_txt, "titre", p, ed["genre"], _deja_paru(p["id"], rid))     # 0.25
    try:
        props = ETAT["ollama"].proposer(description, "une" if cible == "une" else "photo", ed["genre"], _prenom(p),
                                        deja=_deja_paru(p["id"], rid), contexte=contexte, modele=modele, fiche=fiche_txt)
    except ValueError as ex:
        raise HTTPException(422, str(ex))
    except RuntimeError as ex:
        raise HTTPException(503, str(ex))
    props = _filtrer(props, _interdits_du_numero(p, ed))
    _garder_tirage(tirage, props)
    if cible == "une":
        ETAT["base"].maj_recidive(rid, description_une=description, propositions_une=props)
    else:
        photos = [{**x, "description": description, "propositions": props} if x["id"] == cible else x for x in ed["photos"]]
        ETAT["base"].maj_recidive(rid, photos=photos)
    _noter("ia", f"L'IA du PC a proposé {len(props)} titre(s) pour La Récidive de {p['nom']} ({'une' if cible == 'une' else 'photo'}).",
           service="ia-pc")
    return {"propositions": props, "modele": modele or ia.MODELE}


@app.post("/api/recidives/{rid}/rumeurs")
def proposer_rumeurs(rid: int, corps: dict = Body(default={})):
    """0.9.7 : {indices} (facultatif, ce qu'on sait de l'invité) → 8 rumeurs loufoques inventées par l'IA du PC, pour la
    rubrique « Les rumeurs de la rédaction » (page 3). Rien n'est choisi à la place du propriétaire."""
    ed, p = _edition_ou_404(rid)
    modele = _modele_demande(corps)
    indices = " ".join(str(corps.get("indices") or "").split())[:400]
    gardees = [x for x in ed["photos"] if not x.get("retiree")]
    ctxs = [_contexte_photo(ed, x) for x in gardees]          # 0.12 : albums et personnes des photos
    vues = [" — ".join(t for t in (x.get("description", ""), texte_contexte(c)) if t) for x, c in zip(gardees, ctxs)]
    vues.append(ed.get("description_une", ""))
    for x in _parus_carnet(p, ed)[:3]:          # 0.16 : photos des numéros précédents (fiche de carnet), en clin d'œil
        vues += [f"(numéro de {x.get('le', '')[:4]}) {d}" for d in (x.get("descriptions") or [])[:3]]
    gens = list(dict.fromkeys(g for c in ctxs for g in c.get("personnes") or []))
    fiche_txt, tirage = _tirage(p, "recidive", rid, "rumeurs")
    fiche_txt = _avec_banque(fiche_txt, "rumeur", p, ed["genre"], _deja_paru(p["id"], rid))    # 0.25
    try:
        props = ETAT["ollama"].rumeurs(_avec_livre(p, indices), ed["genre"], _prenom(p), vues, deja=_deja_paru(p["id"], rid), personnes=gens,
                                       modele=modele, fiche=fiche_txt)
    except RuntimeError as ex:
        raise HTTPException(503, str(ex))
    props = _filtrer(props, _interdits_du_numero(p, ETAT["base"].recidive(rid)))
    _garder_tirage(tirage, props)
    ETAT["base"].maj_recidive(rid, indices_rumeurs=indices, propositions_rumeurs=props)
    _noter("ia", f"L'IA du PC a proposé {len(props)} rumeur(s) pour La Récidive de {p['nom']}.", service="ia-pc")
    return {"propositions": props, "carnet": _garder_indices(p, indices), "modele": modele or ia.MODELE}


def _avec_livre(p: dict, indices: str) -> str:
    """0.19 : les indices pour l'IA, complétés par ce que la personne a écrit dans le livre d'or de la maison (fiche de
    carnet ≥ 2.31, envoyé par Home Assistant). Pour les rumeurs, le courrier et le droit de réponse ; jamais imprimé
    tel quel, jamais renvoyé dans « Pour les journaux »."""
    mots = [m for m in (_contact(p).get("livre_or") or []) if (m.get("message") or "").strip()][:3]
    if not mots:
        return indices
    livre = " ; ".join(f"« {' '.join(m['message'].split())[:220]} » ({m.get('le', '')[:4]})" for m in mots)
    return (indices + " — " if indices else "") + f"Ce que {_prenom(p)} a écrit dans le livre d'or de la maison : {livre}"


def _garder_indices(p: dict, indices: str) -> str:
    """0.10 : les indices écrits dans l'édition sont gardés dans carnet (« Pour les journaux »), pour le séjour suivant.
    Rend ce qui s'est passé, pour l'écran ; jamais une erreur de page."""
    contact = _contact(p)
    if not contact.get("personne_id"):
        return "pas gardé : carnet ne trouve pas cette personne"
    if _fiche_ia(p):                       # 0.23 : carnet 2.33 — indices gardés avec le numéro, plus de texte libre
        return "gardé avec le numéro à l'approbation (fiche complète)"
    if (contact.get("journaux") or "") == indices:
        return "déjà dans carnet"
    if ETAT["cfg"].lecture_seule:
        return "pas gardé : lecture seule"
    try:
        ETAT["carnet"].ecrire_journaux(contact["personne_id"], indices)
    except Exception as ex:  # noqa: BLE001 — carnet arrêté, ancienne version, jeton
        return f"pas gardé dans carnet ({str(ex).splitlines()[0][:120]})"
    _noter("carnet", f"« Pour les journaux » de {p['nom']} gardé dans carnet.", service="carnet")
    return "gardé dans carnet"


@app.post("/api/recidives/{rid}/courrier")
def proposer_courrier(rid: int, corps: dict = Body(default={})):
    """0.11 : 4 fausses lettres de lecteurs, avec la réponse de la rédaction, pour la page 4. Rien n'est choisi."""
    ed, p = _edition_ou_404(rid)
    modele = _modele_demande(corps)
    indices = " ".join(str(corps.get("indices") or ed.get("indices_rumeurs") or "").split())[:400]
    fiche_txt, tirage = _tirage(p, "recidive", rid, "courrier")
    fiche_txt = _avec_banque(fiche_txt, "courrier", p, ed["genre"], _deja_paru(p["id"], rid))   # 0.26
    try:
        props = ETAT["ollama"].courrier(_avec_livre(p, indices), ed["genre"], _prenom(p), deja=_deja_paru(p["id"], rid),
                                        modele=modele, fiche=fiche_txt)
    except RuntimeError as ex:
        raise HTTPException(503, str(ex))
    props = _filtrer(props, _interdits_du_numero(p, ed))
    _garder_tirage(tirage, props)
    ETAT["base"].maj_recidive(rid, propositions_courrier=props)
    return {"propositions": props, "modele": modele or ia.MODELE}


@app.post("/api/recidives/{rid}/horoscope")
def proposer_horoscope(rid: int, corps: dict = Body(default={})):
    """0.11 : 3 horoscopes loufoques du séjour, d'après le signe (calculé de la date de naissance, jamais imprimée)."""
    ed, p = _edition_ou_404(rid)
    modele = _modele_demande(corps)
    indices = " ".join(str(corps.get("indices") or ed.get("indices_rumeurs") or "").split())[:400]
    evenement = " ".join(str(corps.get("evenement") if "evenement" in corps else ed.get("evenement") or "").split())[:200]
    fiche_txt, tirage = _tirage(p, "recidive", rid, "horoscope")
    fiche_txt = _avec_banque(fiche_txt, "horoscope", p, ed["genre"], _deja_paru(p["id"], rid))  # 0.25
    try:
        props = ETAT["ollama"].horoscope(R.signe(p.get("naissance", ""))[0], indices, ed["genre"], _prenom(p),
                                         deja=_deja_paru(p["id"], rid), evenement=evenement,
                                         avant=_evenements_avant(p["id"], ed), modele=modele, fiche=fiche_txt)
    except RuntimeError as ex:
        raise HTTPException(503, str(ex))
    props = _filtrer(props, _interdits_du_numero(p, ed))
    _garder_tirage(tirage, props)
    ETAT["base"].maj_recidive(rid, propositions_horoscope=props, evenement=evenement)
    return {"propositions": props, "modele": modele or ia.MODELE}


@app.post("/api/recidives/{rid}/mot")
def proposer_droit(rid: int, corps: dict = Body(default={})):
    """0.18.1 : 3 versions du droit de réponse (mot des hôtes, page 4), d'après les indices, l'événement du séjour et ce
    que raconte le numéro (gros titre, rumeurs). Rien n'est choisi à la place du propriétaire."""
    ed, p = _edition_ou_404(rid)
    modele = _modele_demande(corps)
    faits = [ed.get("titre_une") or "", ed.get("evenement") or "", *(ed.get("rumeurs") or [])[:4]]
    fiche_txt, tirage = _tirage(p, "recidive", rid, "droit")
    fiche_txt = _avec_banque(fiche_txt, "mot", p, ed["genre"], _mots_parus(p, sauf_rid=rid))    # 0.25
    try:
        props = ETAT["ollama"].gazette("droit", str(corps.get("texte") or ""), None, None, _prenom(p), ed["genre"],
                                       _avec_livre(p, ed.get("indices_rumeurs") or ""), _publication()["chez"], [x for x in faits if x.strip()],
                                       modele=modele, fiche=fiche_txt)
    except ValueError as ex:
        raise HTTPException(422, str(ex))
    except RuntimeError as ex:
        raise HTTPException(503, str(ex))
    props = _filtrer(props, _interdits_du_numero(p, ed))
    _garder_tirage(tirage, props)
    return {"propositions": props, "modele": modele or ia.MODELE}


@app.post("/api/recidives/{rid}/preparer")
def repreparer_edition(rid: int, corps: dict = Body(default={})):
    """De nouveau depuis Immich. `completer: true` garde les photos et légendes de la relecture et remplace seulement
    les photos retirées ; sinon tout est refait (le mot, l'accroche et le N° corrigé sont gardés)."""
    ed, _ = _edition_ou_404(rid)
    ETAT["base"].maj_recidive(rid, erreur="")
    demander_recidive(rid, bool(corps.get("completer")))
    return {"ok": True}


@app.get("/api/recidives/{rid}/photos/{asset}")
def photo_edition(rid: int, asset: str):
    ed, _ = _edition_ou_404(rid)
    if asset not in {x["id"] for x in ed["photos"]}:
        raise HTTPException(404, "Photo introuvable dans cette édition.")
    octets = ETAT["immich"].gardee(asset) or ETAT["immich"].apercu(asset)
    if not octets:
        raise HTTPException(404, "Aperçu indisponible (Immich injoignable ?).")
    return Response(octets, media_type="image/jpeg", headers={"Cache-Control": "private, max-age=86400"})


def _rendre_edition(rid: int, mode: str) -> tuple[str, dict, dict]:
    ed, p = _edition_ou_404(rid)
    ed = {**ed, "mot": _mot_recidive(ed, p), "accroche": ed["accroche"] or R.accroche(ed["genre"], _prenom(p), _publication())}
    return rendu_recidive.document(p, ed, _publication(), ETAT["immich"].gardee, mode=mode), p, ed


@app.get("/api/recidives/{rid}/apercu")
def apercu_edition(rid: int, mode: str = "ecran"):
    doc, _, _ = _rendre_edition(rid, mode if mode in ("ecran", "impose", "lecture") else "ecran")
    return HTMLResponse(doc, headers={"Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; font-src data:; img-src data:"})


@app.get("/api/recidives/{rid}/pdf")
def pdf_edition(rid: int, mode: str = "impose"):
    mode = mode if mode in ("impose", "lecture") else "impose"
    doc, p, ed = _rendre_edition(rid, mode)
    try:
        contenu, deborde = rendu.pdf(doc, mode)
    except rendu.RenduImpossible as ex:
        raise HTTPException(503, str(ex))
    _noter("pdf", f"PDF {_MODES_PDF[mode]} de La Récidive N° {ed['numero_main'] or ed['numero']} de {p['nom']} fabriqué.")
    nom = "la-recidive-" + str(ed["numero_main"] or ed["numero"]) + "-" + \
          "".join(ch if ch.isalnum() else "-" for ch in p["nom"].lower()).strip("-") + f"-{mode}.pdf"
    return Response(contenu, media_type="application/pdf",
                    headers={"Content-Disposition": f'attachment; filename="{nom}"', "X-Debordements": ",".join(map(str, deborde))})


@app.get("/api/recidives/{rid}/mesure")
def mesure_edition(rid: int):
    doc, _, _ = _rendre_edition(rid, "lecture")
    try:
        return {"pages": rendu.mesurer(doc)}
    except rendu.RenduImpossible as ex:
        raise HTTPException(503, str(ex))


@app.post("/api/recidives/{rid}/approuver")
def approuver_edition(rid: int):
    """Contrôle qu'aucune page ne déborde, puis approuve ; les anciens scandales de l'édition sont notés comme parus
    (ils ne reviendront qu'une fois tous les autres publiés)."""
    doc, p, ed = _rendre_edition(rid, "impose")
    vues = [x for x in ed["photos"] if not x.get("retiree")]
    if ed["etat"] not in ("a_relire", "approuve") or not vues:
        raise HTTPException(409, "Édition pas encore prête (aucune photo).")
    try:
        _, deborde = rendu.pdf(doc, "impose")
    except rendu.RenduImpossible:
        deborde = []                      # sans Chromium (tests), pas de contrôle
    if deborde:
        raise HTTPException(409, "Texte trop long : la page " + ", ".join(map(str, deborde))
                            + " déborde. Raccourcis une légende ou le mot des hôtes.")
    deja = _mot_deja_paru(_mot_recidive(ed, p), p, sauf_rid=rid)   # 0.25 : jamais deux fois le même mot des hôtes
    if deja and not ed.get("essai"):
        raise HTTPException(409, f"Ce mot des hôtes a déjà paru ({deja}) : change-le (bouton « Banque » ou « IA » sous le mot).")
    if ed.get("essai"):                        # 0.20 : un essai ne compte jamais (scandales, carnet, numéros)
        ETAT["base"].maj_recidive(rid, etat="approuve", approuve_le=maintenant())
        return {"ok": True, "carnet": "essai : rien envoyé à carnet"}
    ETAT["base"].publier(p["id"], [x["id"] for x in vues if x.get("ancien")])
    ETAT["base"].maj_recidive(rid, etat="approuve", approuve_le=maintenant())
    _noter("approbation", f"La Récidive N° {ed['numero_main'] or ed['numero']} de {p['nom']} approuvée.")
    if ed["etat"] != "approuve":               # 0.34 : une nouvelle parution : le numéro choisi est retiré, le compte repart
        _consommer_choix(p, ed["sejour_du"], int(ed["numero_main"] or ed["numero"]))
    _lier_journaux(p)
    # 0.23 : les pépites tirées pour les textes retenus (même retouchés) reçoivent `parue_le` dans carnet
    retenus = [ed.get("titre_une") or "", *[x.get("legende", "") for x in vues], *(ed.get("rumeurs") or []),
               ed.get("horoscope") or "", ed.get("mot") or "",
               *[f"{x.get('lettre', '')} {x.get('signe', '')} {x.get('reponse', '')}" for x in ed.get("courrier") or []]]
    return {"ok": True, "carnet": _envoyer_a_carnet(p, ETAT["base"].recidive(rid)),
            "fiche": _marquer_parues("recidive", rid, retenus), "paperless": vers_paperless("recidive", rid)}


def _envoyer_a_carnet(p: dict, ed: dict) -> str:
    """0.16 : à l'approbation, tout ce qui a été saisi et imprimé part sur la fiche de carnet (choix du propriétaire du
    17/11 : tout centraliser sur la fiche contact) — indices dans « Pour les journaux », le numéro dans « Journaux
    parus ». Rend ce qui s'est passé, pour l'écran ; jamais une erreur (l'approbation est faite)."""
    contact = _contact(p)
    if not contact.get("personne_id"):
        return "pas envoyé à carnet : carnet ne trouve pas cette personne"
    if ETAT["cfg"].lecture_seule:
        return "pas envoyé à carnet : lecture seule"
    vues = [x for x in ed["photos"] if not x.get("retiree")]
    textes = [ed.get("titre_une") or "", *[x.get("legende", "") for x in vues if not R.est_gabarit(x)],
              *(ed.get("rumeurs") or []), ed.get("horoscope") or "",
              *[f"{x.get('lettre', '')} — {x.get('signe') or 'Un lecteur'}" + (f" / La rédaction : {x['reponse']}" if x.get("reponse") else "")
                for x in ed.get("courrier") or [] if x.get("lettre")]]
    corps = {"journal": "recidive", "numero": ed.get("numero_main") or ed["numero"], "le": ed["sejour_du"],
             "lien": _lien_absolu(_lien_edition(ed["id"])),      # 0.27 : page du numéro dans Gazette
             "titre": ed.get("titre_une") or R.titre_une(p["nom"]),
             "evenement": ed.get("evenement") or "", "indices": ed.get("indices_rumeurs") or "",
             "descriptions": [d for d in [ed.get("description_une") or "", *[x.get("description", "") for x in vues]] if d.strip()],
             "textes": [t for t in dict.fromkeys(x.strip() for x in textes) if t]}
    if ed.get("indices_rumeurs"):
        _garder_indices(p, ed["indices_rumeurs"])
    try:
        ETAT["carnet"].ecrire_paru(contact["personne_id"], f"recidive-{ed['sejour_du']}", corps)
    except Exception as ex:  # noqa: BLE001 — carnet arrêté, ancienne version, jeton
        message = f"pas envoyé à carnet ({str(ex).splitlines()[0][:120]})"
        _noter("erreur", f"La Récidive N° {corps['numero']} de {p['nom']} n'est pas partie dans carnet.", service="carnet", detail=message)
        return message
    _noter("carnet", f"La Récidive N° {corps['numero']} de {p['nom']} rangée dans carnet (Journaux parus).", service="carnet")
    return "rangé sur la fiche de carnet"


def _parus_carnet(p: dict, ed: dict) -> list[dict]:
    """0.16 : les numéros parus rangés sur la fiche de carnet, sauf celui de ce séjour."""
    return [x for x in (_contact(p).get("parus") or []) if x.get("le") != ed.get("sejour_du")]


# ================================================================ 0.23 : fiche complète d'une personne (carnet 2.33)
#
# La fiche est rangée dans carnet (pépites, rubriques, sujets interdits) ; Gazette la lit et l'écrit pépite par pépite
# (contrôle `le`, 409 si elle a changé entre-temps). Pour chaque demande à l'IA : 3 à 5 pépites tirées au hasard (les
# jamais parues d'abord) + le ton souhaité ; les sujets interdits ne partent jamais et filtrent les propositions.
# carnet absent, pas à jour (avant 2.33) ou personne introuvable : la Gazette marche comme avant, sans fiche.

def _personne_carnet(p: dict) -> str:
    """L'identifiant maison de la personne dans carnet (vide : carnet ne la trouve pas)."""
    return str((_contact(p) or {}).get("personne_id") or "")


def _fiche_ia(p: dict) -> dict | None:
    """La fiche de cette personne pour l'IA (30 s de mémoire ; carnet arrêté : la dernière bien lue), ou None."""
    ident = _personne_carnet(p)
    if not ident:
        return None
    try:
        return ETAT["carnet"].fiche(ident, forcer=False)
    except ErreurFiche:
        return None


def _tirage(p: dict, journal_: str, numero: int, cible: str) -> tuple[str, dict]:
    """(texte pour l'IA, tirage à garder) : 3 à 5 pépites tirées + le ton souhaité. Jamais de sujet interdit."""
    f = _fiche_ia(p)
    if not f:
        return "", {}
    tire = FI.tirer(f["pepites"])
    texte = FI.pour_ia(_prenom(p), tire, FI.ton(f["pepites"]))
    # 0.27 : remarques aux soirées Eurovision (Douze points → carnet), pour les brèves « l'émissaire de … »
    if (euro := FI.eurovision(_prenom(p), f.get("eurovision"), cible)):
        texte = f"{texte}. {euro}" if texte else euro
    return texte, {"journal": journal_, "numero": numero, "cible": cible, "personne": _personne_carnet(p),
                   "ids": [x["id"] for x in tire]}


def _garder_tirage(tirage: dict, propositions: list) -> None:
    if tirage.get("ids") and propositions:
        ETAT["base"].garder_tirage(tirage["journal"], tirage["numero"], tirage["cible"], tirage["personne"],
                                   tirage["ids"], propositions)


def _interdits_de(p: dict | None = None, nom: str = "") -> list[str]:
    """Les sujets interdits d'une fiche de Gazette, ou d'un nom cherché dans carnet (contact unique).
    0.31.5 : carnet injoignable sans fiche gardée, ou liste de carnet absente → avertissement (`_manque`)."""
    if p is not None:
        ident = _personne_carnet(p)
        if not ident and _liste_carnet_absente():
            _manque("liste de carnet illisible : sujets interdits de la personne du numéro non vérifiés")
        return _interdits_carnet(ident) if ident else []
    if nom and _liste_carnet_absente():
        _manque("liste de carnet illisible : sujets interdits des autres personnes du numéro non vérifiés")
        return []
    trouves = {c.get("carnet_id") or id(c): c for c in ETAT["carnet"].chercher(nom)} if nom else {}
    if len(trouves) != 1:
        return []
    ident = str(next(iter(trouves.values())).get("personne_id") or "")
    return _interdits_carnet(ident) if ident else []


def _interdits_du_numero(p: dict, ed: dict | None = None) -> list[str]:
    """Les sujets interdits de toutes les personnes du numéro. Gazette : la personne. Récidive : la personne, les autres
    invités du même séjour et les proches cités sur les photos (personnes reconnues par Immich)."""
    res = list(_interdits_de(p))
    if not ed:
        return res
    base: Base = ETAT["base"]
    vus = {cle_nom(p["nom"])}
    for sj in base.sejours("0000-01-01"):
        if sj["du"] != ed["sejour_du"] or not any(i.get("personne_id") == p["id"] for i in sj["invites"]):
            continue
        for i in sj["invites"]:
            if cle_nom(i["nom"]) in vus or i.get("personne_id") == p["id"]:
                continue
            vus.add(cle_nom(i["nom"]))
            autre = base.personne(i["personne_id"]) if i.get("personne_id") else None
            res += _interdits_de(autre) if autre else _interdits_de(nom=i["nom"])
    # 0.23.1 : proches des photos retrouvés par leur identifiant Immich (lié au contact dans carnet), pas par le
    # prénom affiché par Immich ; les anciennes photos sans identifiants gardés retombent sur le nom.
    lies = {str(c.get("immich_id")): c for c in ETAT["carnet"].personnes() if c.get("immich_id")}
    if not lies and _liste_carnet_absente() and any((x.get("contexte") or {}).get("ids") for x in ed.get("photos") or []):
        _manque("liste de carnet illisible : sujets interdits des proches vus sur les photos non vérifiés")
    moi = str((_contact(p) or {}).get("immich_id") or ed.get("immich_id") or "")
    faits: set[str] = {moi} if moi else set()
    for x in ed.get("photos") or []:
        ctx = x.get("contexte") or {}
        if ctx.get("incomplet") and not x.get("retiree"):
            ctx = _relire_contexte(x, moi)
        for iid in ctx.get("ids") or []:
            if iid in faits:
                continue
            faits.add(iid)
            c = lies.get(iid)
            if c and c.get("personne_id"):
                vus.add(cle_nom(c.get("nom", "")))
                res += _interdits_carnet(str(c["personne_id"]))
        if ctx.get("ids"):
            continue
        for nom in (ctx.get("personnes") or []):
            if cle_nom(nom) not in vus:
                vus.add(cle_nom(nom))
                res += _interdits_de(nom=nom)
    return list(dict.fromkeys(res))


def _interdits_carnet(ident: str) -> list[str]:
    """0.23.1 : les sujets interdits de la fiche de carnet `ident`. Personne inconnue de carnet (404) : aucun.
    0.31.5 : carnet injoignable sans fiche gardée (503) ou jeton refusé (401) : aucun, mais avertissement."""
    try:
        return FI.interdits(ETAT["carnet"].fiche(ident, forcer=False)["pepites"])
    except ErreurFiche as ex:
        if ex.statut in (401, 503) and ETAT["carnet"].actif:
            _manque(f"sujets interdits d'une personne du numéro non lus ({ex.message[:120]})")
        return []


def _liste_carnet_absente() -> bool:
    """0.31.5 : carnet réglé mais aucune liste (ni lue, ni gardée) : les noms et les proches ne se retrouvent pas."""
    c = ETAT["carnet"]
    return bool(c.actif) and not c.personnes()


def _relire_contexte(x: dict, moi: str) -> dict:
    """0.31.5 : photo dont Immich n'avait pas dit qui elle montre : relue maintenant ; toujours illisible → refus
    (choix du propriétaire, 28/11/2026 : on ne publie pas une photo dont on ignore les personnes)."""
    ctx = ETAT["immich"].contexte(str(x.get("id") or ""), moi)
    if ctx.get("incomplet"):
        raise HTTPException(503, "Immich ne dit pas qui est sur une photo du numéro : sujets interdits des proches "
                                 "non vérifiables. Réessayer plus tard, vérifier la clé Immich (person.read, écran "
                                 "Connexion) ou retirer la photo.")
    x["contexte"] = ctx
    return ctx


def _filtrer(props: list, interdits: list[str]) -> list:
    """Écarte les propositions qui touchent un sujet interdit ; toutes écartées : 422 « relance »."""
    gardees, ecartees = FI.filtrer(props, interdits)
    if props and not gardees:
        raise HTTPException(422, FI.ECARTEES[:1].upper() + FI.ECARTEES[1:] + ".")
    return gardees


def _textes_tirage(props: list) -> list[str]:
    return [" ".join(str(v) for v in x.values() if isinstance(v, str)) if isinstance(x, dict) else str(x) for x in props]


def _marquer_parues(journal_: str, numero: int, retenus: list[str]) -> str:
    """À l'approbation : les pépites tirées pour les propositions dont un texte a été retenu (même retouché) reçoivent
    `parue_le` dans carnet. Rend ce qui s'est passé, pour l'écran ; jamais une erreur (l'approbation est faite)."""
    retenus = [t for t in retenus if t and t.strip()]
    par_personne: dict[str, set[str]] = {}
    servis = []
    for t in ETAT["base"].tirages(journal_, numero):
        if t["marque_le"] or not t["pepites"]:
            continue
        props = _textes_tirage(t["propositions"])
        if any(FI.proche(r, props) for r in retenus):
            par_personne.setdefault(t["personne"], set()).update(t["pepites"])
            servis.append(t["id"])
    if not par_personne:
        return "aucune pépite de la fiche dans les textes retenus"
    if ETAT["cfg"].lecture_seule:
        return "pépites parues pas notées : lecture seule"
    n, erreurs = 0, []
    for ident, ids in par_personne.items():
        try:
            r = ETAT["carnet"].marquer_parues(ident, sorted(ids), date.today().isoformat())
            n += int(r.get("marquees") or 0) if isinstance(r, dict) else 0
        except ErreurFiche as ex:
            erreurs.append(ex.message)
    if erreurs:
        return f"pépites parues pas notées dans carnet ({erreurs[0][:120]})"
    ETAT["base"].tirages_marques(servis)
    return f"{n} pépite(s) de la fiche notée(s) « parue »"


def _etat_fiche(p: dict) -> tuple[dict, dict | None, dict]:
    """(état pour l'écran, fiche lue ou None, contact carnet). L'état dit si l'on peut écrire, et pourquoi pas."""
    contact = _contact(p) or {}
    ident = str(contact.get("personne_id") or "")
    if not ETAT["carnet"].actif:
        return {"carnet": "pas_regle", "ecriture": False, "message": "carnet n'est pas réglé (GAZETTE_CARNET_URL, MAISON_JETON) : "
                "la fiche complète vit dans carnet. La Gazette marche sans elle."}, None, contact
    if not ident:
        return {"carnet": "introuvable", "ecriture": False, "message": "carnet ne trouve pas cette personne (nom et alias de la "
                "fiche) : rien n'est lu ni écrit. Vérifie le nom dans carnet, ou ajoute un alias à la fiche de Gazette."}, None, contact
    try:
        f = ETAT["carnet"].fiche(ident, forcer=True)
    except ErreurFiche as ex:
        if ex.ancien:
            return {"carnet": "ancien", "ecriture": False, "message": "carnet n'est pas à jour : la fiche complète demande carnet "
                    "2.33. La Gazette marche comme avant (ligne d'indices)."}, None, contact
        if ex.statut == 404:
            return {"carnet": "introuvable", "ecriture": False, "message": f"carnet ne connaît pas cette personne ({ex.message})."}, None, contact
        return {"carnet": "injoignable", "ecriture": False, "message": f"carnet injoignable ({ex.message}) : aucune fiche gardée, "
                "rien ne peut être écrit pour l'instant."}, None, contact
    if f.get("garde"):
        return {"carnet": "injoignable", "ecriture": False, "lu_le": f.get("lu_le", ""),
                "message": f"carnet injoignable : fiche en lecture seule (dernière lecture le {_dh(f.get('lu_le', ''))})."}, f, contact
    if ETAT["cfg"].lecture_seule:
        return {"carnet": "ok", "ecriture": False, "message": "Lecture seule : la fiche se lit, rien n'est écrit dans carnet."}, f, contact
    return {"carnet": "ok", "ecriture": True, "message": "", "lu_le": f.get("lu_le", "")}, f, contact


def _p_fiche(pid: int) -> dict:
    """La fiche de Gazette (une fiche d'essai renvoie à la vraie : même personne dans carnet)."""
    p = _personne_ou_404(pid)
    return (ETAT["base"].personne(p["essai_de"]) or p) if p.get("essai_de") else p


@app.get("/api/fiches/{pid}")
def fiche_complete(pid: int):
    """La fiche complète : rubriques (avec exemples), pépites, jauge, suggestions grisées (carnet, anciennes Récidives,
    étapes de Sillage) et l'état de carnet (écriture possible ou non, et pourquoi)."""
    p = _p_fiche(pid)
    etat, f, contact = _etat_fiche(p)
    pepites = f["pepites"] if f else []
    sillage = {"etat": "sans", "message": ""}
    etapes: list[dict] = []
    immich_id = (f or {}).get("immich_id") or str(contact.get("immich_id") or "")
    if f and ETAT["sillage"].actif and immich_id:
        try:
            etapes = ETAT["sillage"].etapes(immich_id)
            sillage = {"etat": "ok", "message": f"{len(etapes)} étape(s) du chemin de Sillage"}
        except RuntimeError as ex:
            sillage = {"etat": "erreur", "message": str(ex)[:200]}
    elif f and not immich_id:
        sillage = {"etat": "sans", "message": "pas de personne d'Immich liée dans carnet : pas d'étapes de Sillage"}
    suggestions = FI.preremplir(f, contact.get("parus") or [], etapes) if f else []
    return {"personne": {"id": p["id"], "nom": p["nom"], "prenom": _prenom(p)}, "rubriques": FI.rubriques_avec_suggestions(),
            "pepites": pepites, "jauge": FI.jauge(pepites), "suggestions": suggestions, "etat": etat, "sillage": sillage,
            "maxi": FI.MAXI, "paliers": [{"seuil": n, "nom": t} for n, t in FI.PALIERS]}


def _ecrire_fiche(pid: int) -> tuple[dict, str]:
    """Contrôles avant une écriture : carnet joignable, personne trouvée, pas de lecture seule. Rend (fiche, ident)."""
    p = _p_fiche(pid)
    if ETAT["cfg"].lecture_seule:
        raise HTTPException(409, "Lecture seule : rien n'est écrit dans carnet.")
    ident = _personne_carnet(p)
    if not ident:
        raise HTTPException(404, "carnet ne trouve pas cette personne : rien n'est écrit.")
    return p, ident


def _erreur_fiche(ex: ErreurFiche) -> HTTPException:
    return HTTPException(ex.statut if ex.statut in (401, 404, 409, 422) else 503, ex.message)


def _corps_pepite(corps: dict, creation: bool) -> dict:
    """Ce qui part vers carnet : texte propre (200 au plus), rubrique connue (« vrac » : rangée par mots-clés)."""
    if not isinstance(corps, dict):
        raise HTTPException(422, "Un objet est attendu.")
    res: dict = {}
    if "texte" in corps or creation:
        try:
            res["texte"] = FI.propre(corps.get("texte"))
        except ValueError as ex:
            raise HTTPException(422, str(ex))
    if "rubrique" in corps or creation:
        rub = corps.get("rubrique") or "vrac"
        if rub == "vrac":
            rub = FI.ranger(res.get("texte", ""))
        if rub not in FI.CLES:
            raise HTTPException(422, "Rubrique inconnue.")
        res["rubrique"] = rub
        res["interdit"] = rub == FI.INTERDITS
    if creation:
        res["source"] = corps.get("source") if corps.get("source") in FI.SOURCES else "julien"
    else:
        if not isinstance(corps.get("le"), str) or not corps["le"]:
            raise HTTPException(422, "`le` de la pépite absent : relis la fiche.")
        res["le"] = corps["le"]
    return res


@app.post("/api/fiches/ranger")
def fiche_ranger(corps: dict = Body(...)):
    """La rubrique la plus probable d'une ligne « vrac » (mots-clés, sans IA), pour l'afficher avant d'enregistrer."""
    return {"rubrique": FI.ranger(str((corps or {}).get("texte") or ""))}


@app.post("/api/fiches/{pid}/pepites")
def fiche_ajouter(pid: int, corps: dict = Body(...)):
    p, ident = _ecrire_fiche(pid)
    envoi = _corps_pepite(corps, True)
    try:
        pepite = ETAT["carnet"].ajouter_pepite(ident, envoi)
    except ErreurFiche as ex:
        raise _erreur_fiche(ex)
    _noter("carnet", f"Pépite ajoutée à la fiche complète de {p['nom']} dans carnet.", service="carnet")
    return {"pepite": pepite}


@app.put("/api/fiches/{pid}/pepites/{pepite}")
def fiche_modifier(pid: int, pepite: str, corps: dict = Body(...)):
    p, ident = _ecrire_fiche(pid)
    envoi = _corps_pepite(corps, False)
    try:
        nouvelle = ETAT["carnet"].modifier_pepite(ident, pepite, envoi)
    except ErreurFiche as ex:
        raise _erreur_fiche(ex)
    _noter("carnet", f"Pépite de la fiche complète de {p['nom']} modifiée dans carnet.", service="carnet")
    return {"pepite": nouvelle}


@app.delete("/api/fiches/{pid}/pepites/{pepite}")
def fiche_effacer(pid: int, pepite: str, corps: dict | None = Body(None)):
    p, ident = _ecrire_fiche(pid)
    le = (corps or {}).get("le") if isinstance(corps, dict) else None
    if not isinstance(le, str) or not le:
        raise HTTPException(422, "`le` de la pépite absent : relis la fiche.")
    try:
        ETAT["carnet"].effacer_pepite(ident, pepite, le)
    except ErreurFiche as ex:
        raise _erreur_fiche(ex)
    _noter("carnet", f"Pépite de la fiche complète de {p['nom']} effacée dans carnet.", service="carnet")
    return {"ok": True}


# ================================================================ 0.20 : essais (Réglages › Simuler) et archives

@app.get("/api/essais")
def essais():
    """Les numéros d'essai en cours : Gazettes (fiches d'essai) et Récidives d'essai."""
    base: Base = ETAT["base"]
    res = []
    for p in base.personnes(essais=True):
        if p.get("essai_de") and p["essai_de"] != ESSAI_PORTEUR:
            lv = base.livret(p["id"]) or {}
            res.append({"journal": "gazette", "id": p["id"], "nom": p["nom"], "etat": lv.get("etat", ""), "lien": f"#/livret/{p['id']}"})
    for ed in base.recidives(essais=True):
        p = base.personne(ed["personne_id"]) or {"nom": "?"}
        res.append({"journal": "recidive", "id": ed["id"], "nom": p["nom"], "etat": ed["etat"], "lien": f"#/recidive/{ed['id']}",
                    "numero": ed["numero_main"] or ed["numero"]})
    for n in base.eurovisions(essais=True):      # 0.28 : Good Evening Europe! d'essai
        r = _resume_euro(n)
        res.append({"journal": "eurovision", "id": n["id"], "nom": r["nom"], "etat": n["etat"], "lien": f"#/eurovision/{n['id']}",
                    "numero": r["numero"]})
    return {"essais": res}


def _contact_par_id(carnet_id: str) -> dict | None:
    return next((c for c in ETAT["carnet"].personnes() if str(c.get("carnet_id")) == carnet_id), None)


def _fiche_du_contact(c: dict) -> dict | None:
    """La fiche de Gazette de ce contact de carnet (par son nom de carnet ou le nom qu'annonce HA), sinon None."""
    for n in (c.get("nom_carnet"), c.get("nom")):
        if n:
            p = ETAT["base"].trouver(n)
            if p:
                return p
    return None


@app.post("/api/essais")
def creer_essai(corps: dict = Body(...)):
    """{carnet_id | personne_id, journal: gazette | recidive} → un numéro d'essai à part : jamais compté (N°, déjà
    paru, carnet, archives, Home Assistant), supprimable. Rend le lien de l'éditeur.
    0.24 : on choisit un contact de carnet ; sa fiche de Gazette sert si elle existe, sinon une fiche d'essai est
    faite d'après carnet (nom, prénom, date de naissance) et part avec l'essai."""
    base: Base = ETAT["base"]
    journal_ = corps.get("journal")
    if journal_ == "eurovision":                 # 0.28 : {journal: eurovision, soiree_id}
        return _essai_eurovision(corps)
    if journal_ not in ("gazette", "recidive"):
        raise HTTPException(422, "Journal inconnu (gazette, recidive ou eurovision).")
    p, contact = None, None
    if corps.get("carnet_id"):
        contact = _contact_par_id(str(corps["carnet_id"]))
        if not contact:
            raise HTTPException(404, "Contact introuvable dans carnet.")
        p = _fiche_du_contact(contact)
    else:
        try:
            p = base.personne(int(corps.get("personne_id")))
        except (TypeError, ValueError):
            p = None
        if not p or p.get("essai_de"):
            raise HTTPException(404, "Fiche introuvable.")
    if journal_ == "recidive" and not ETAT["immich"].actif:
        raise HTTPException(409, "Immich n'est pas réglé (GAZETTE_IMMICH_CLE vide) : pas de Récidive possible.")
    if not p:                                  # contact de carnet sans fiche dans Gazette
        nom = " ".join((contact.get("nom_carnet") or contact.get("nom") or "").split())[:80]
        prenom = " ".join((contact.get("prenom") or nom.split(" ")[0]).split())[:40]
        sur = ETAT["carnet"].date_sure([nom])
        naissance = sur["naissance"] if sur else ""             # Récidive : sert au signe de l'horoscope
        if journal_ == "gazette" and not naissance:
            raise HTTPException(422, f"carnet n'a pas de date de naissance complète pour {nom} : la Gazette part "
                                     f"de la date de naissance. Complète-la dans carnet.")
        pid = base.creer_essai_contact(nom, prenom, naissance, nom, ESSAI_GAZETTE if journal_ == "gazette" else ESSAI_PORTEUR)
        _noter("essai", f"Fiche d'essai de {nom} faite d'après carnet.")
        p = base.personne(pid)
        if journal_ == "gazette":
            _noter("essai", f"Gazette d'essai de {nom} créée.")
            demander_preparation(pid)
            return {"lien": f"#/livret/{pid}"}
    if journal_ == "gazette":
        pid = base.creer_essai(p)
        _noter("essai", f"Gazette d'essai de {p['nom']} créée.")
        demander_preparation(pid)
        return {"lien": f"#/livret/{pid}"}
    n, _ = _numero_et_precedent(p, date.today().isoformat())
    rid = base.creer_essai_recidive(p["id"], max(2, n))
    ed = base.recidive(rid)
    _, prec = _numero_et_precedent(p, ed["sejour_du"])
    base.maj_recidive(rid, precedent=prec or {})
    _noter("essai", f"La Récidive d'essai de {p['nom']} créée.")
    demander_recidive(rid)
    return {"lien": f"#/recidive/{rid}"}


@app.delete("/api/essais/{journal_}/{ident}")
def supprimer_essai(journal_: str, ident: int):
    base: Base = ETAT["base"]
    if journal_ == "gazette":
        p = base.personne(ident)
        if not p or not p.get("essai_de") or p["essai_de"] == ESSAI_PORTEUR:
            raise HTTPException(404, "Essai introuvable.")
        base.supprimer_personne(ident)
    elif journal_ == "recidive":
        ed = base.recidive(ident)
        if not ed or not ed.get("essai"):
            raise HTTPException(404, "Essai introuvable.")
        base.supprimer_recidive(ident)
        porteur = base.personne(ed["personne_id"])          # 0.24 : la fiche d'essai faite pour elle part avec
        if porteur and porteur.get("essai_de") == ESSAI_PORTEUR and not base.recidives(porteur["id"], essais=True):
            base.supprimer_personne(porteur["id"])
    elif journal_ == "eurovision":
        n = base.eurovision(ident)
        if not n or not n["essai"]:
            raise HTTPException(404, "Essai introuvable.")
        base.supprimer_eurovision(ident)
    else:
        raise HTTPException(422, "Journal inconnu.")
    return {"ok": True}


def _sejour_registre(p: dict, du: str, registre_id: str = "") -> dict | None:
    """0.35.1 : le séjour de Registre d'un journal approuvé dont Gazette n'a plus le séjour (séjour repris de HA : Registre
    ne crée rien dans Gazette ; ancien séjour de HA déplacé ou remplacé). Identifiant relié d'abord, sinon même personne
    et même arrivée ; jamais un séjour annulé. Rendu au format d'un séjour de Gazette (départ inclus de Registre)."""
    base: Base = ETAT["base"]
    r = base.registre_sejour(registre_id) if registre_id else None
    if not r or r["etat"] == "annule":
        r = _registre_pour(base.registres_de_personne(p.get("carnet_personne_id") or "", p["nom"]), du, None)
    return {"du": r["arrivee"], "jusqu_au": r["depart"], "chambre": r["chambre"]} if r else None


def _archives() -> list[dict]:
    """0.20 : les numéros approuvés dont le séjour est fini — la Gazette du premier séjour, chaque Récidive — du plus
    récent au plus ancien. Ils quittent la liste Livrets.
    0.35.1 : séjour absent de Gazette (repris par Registre, ou retiré par l'ancienne voie de HA) : on prend celui de
    Registre (`_sejour_registre`) ; une Récidive sans aucun séjour connu prend la date de son édition (séjour d'un jour)."""
    base: Base = ETAT["base"]
    auj = date.today().isoformat()
    res = []
    for p in base.personnes():
        lv = base.livret(p["id"]) or {}
        if lv.get("etat") != "approuve":
            continue
        sej = base.sejours_de(p["id"])
        s = sej[0] if sej else _sejour_registre(p, "", lv.get("registre_id") or "")
        if s and s["jusqu_au"] < auj:
            res.append({"journal": "gazette", "id": p["id"], "personne_id": p["id"], "nom": p["nom"], "numero": 1,
                        "sejour": s, "approuve_le": lv.get("approuve_le", ""),
                        "titre": ((lv.get("contenu") or {}).get("une") or {}).get("titre", ""), "lien": f"#/livret/{p['id']}",
                        "pdf": f"/api/livrets/{p['id']}/pdf"})
    for ed in base.recidives():
        if ed["etat"] != "approuve":
            continue
        p = base.personne(ed["personne_id"]) or {"nom": "?"}
        s = next((x for x in base.sejours_de(ed["personne_id"]) if x["du"] == ed["sejour_du"]), None)
        if not s and "id" in p:
            s = _sejour_registre(p, ed["sejour_du"], ed.get("registre_id") or "")
        if not s and ed["sejour_du"]:
            s = {"du": ed["sejour_du"], "jusqu_au": ed["sejour_du"], "chambre": ""}
        if not s or s["jusqu_au"] >= auj:
            continue
        res.append({"journal": "recidive", "id": ed["id"], "personne_id": ed["personne_id"], "nom": p["nom"],
                    "numero": ed["numero_main"] or ed["numero"], "sejour": s, "approuve_le": ed["approuve_le"],
                    "titre": ed.get("titre_une") or R.titre_une(p["nom"]), "lien": f"#/recidive/{ed['id']}",
                    "pdf": f"/api/recidives/{ed['id']}/pdf"})
    for n in base.eurovisions():           # 0.28 : Good Evening Europe!, dès l'approbation (la soirée est passée)
        if n["etat"] != "approuve":
            continue
        r = _resume_euro(n)
        res.append({"journal": "eurovision", "id": n["id"], "personne_id": None, "nom": r["nom"], "numero": r["numero"],
                    "sejour": {"du": r["date"] or n["approuve_le"][:10], "jusqu_au": r["date"] or n["approuve_le"][:10], "chambre": ""},
                    "approuve_le": n["approuve_le"], "titre": _titre_euro(), "lien": f"#/eurovision/{n['id']}",
                    "pdf": f"/api/eurovisions/{n['id']}/pdf"})
    return sorted(res, key=lambda x: (x["sejour"]["du"], x["nom"]), reverse=True)


@app.get("/api/archives")
def archives():
    etats = _etats_paperless()                     # 0.30 : badge « Rangé dans Paperless »
    liste = [{**a, "paperless": etats.get(f"{a['journal']}-{a['id']}")} for a in _archives()]
    return {"archives": liste, "paperless_relie": "paperless" in ETAT and ETAT["paperless"].regle}


# ================================================================ Top 5 culturel

@app.get("/api/culture")
def etat_culture():
    return {**ETAT["culture"].etat(), "prompt": culture.PROMPT.read_text(encoding="utf-8")}


@app.get("/api/culture/fichier")
def fichier_culture():
    return FileResponse(ETAT["culture"].fichier(), media_type="text/csv; charset=utf-8",
                        filename="top5_culture_annuel.csv")


@app.post("/api/culture/import")
def importer_culture(corps: dict = Body(...)):
    """Remplace le top 5 culturel par le fichier envoyé (contrôlé avant d'être gardé)."""
    texte = str(corps.get("texte") or "")
    if len(texte) > 5_000_000:
        raise HTTPException(413, "Fichier trop gros.")
    try:
        e = ETAT["culture"].importer(texte)
    except culture.FichierCultureInvalide as ex:
        raise HTTPException(422, str(ex))
    _noter("top5", f"Top 5 culturel importé : {e['lignes']} lignes, années {e['annees'][0]} à {e['annees'][1]}.")
    return e


@app.post("/api/culture/revenir")
def revenir_culture():
    e = ETAT["culture"].revenir()
    _noter("top5", "Top 5 culturel : fichier importé retiré, la version livrée avec l'appli revient.")
    return e


@app.delete("/api/culture")
def vider_culture():
    """0.37.0 : « Vider » le Top 5 depuis Connexion = retirer le fichier importé (même chose que `revenir`) ; la version
    livrée avec l'appli sert alors de nouveau (jamais de Top 5 vide : la page 3 en a besoin)."""
    return revenir_culture()


# ================================================================ À traiter

def a_traiter() -> dict:
    base: Base = ETAT["base"]
    ign_fiches = base.ignores("fiche")
    fiches, vus = [], set()
    for s in base.sejours():
        for i in s["invites"]:
            if i["personne_id"] is None and i["nom"] not in vus and i["nom"] not in ign_fiches:
                vus.add(i["nom"])
                fiches.append({"nom": i["nom"], "chambre": s["chambre"], "du": s["du"], "jusqu_au": s["jusqu_au"],
                               "carnet": _carnet_sur(i["nom"])})
    relire, erreurs, annivs = [], [], []
    # 0.9 : un invité attendu dont le séjour a une Récidive n'attend pas sa Gazette
    editions_attendues, attendus = {}, set()
    for s in base.sejours():
        for i in s["invites"]:
            if not i["personne_id"]:
                continue
            ed = base.recidive_de(i["personne_id"], s["du"])
            if ed and ed["etat"] != "vide":
                editions_attendues[ed["id"]] = s
            else:
                attendus.add(i["personne_id"])
    for p in base.personnes():
        lv = base.livret(p["id"]) or {}
        if lv.get("etat") == "a_relire":
            relire.append({"id": p["id"], "nom": p["nom"], "attendu": p["id"] in attendus})
        if lv.get("erreur"):
            erreurs.append({"id": p["id"], "nom": p["nom"], "erreur": lv["erreur"]})
        for a in _anniversaires_de(p):
            if not a["ignore"]:
                annivs.append({"id": p["id"], "nom": p["nom"], **a})
    relire.sort(key=lambda x: not x["attendu"])
    recidives, scandales = [], []
    ign_scandales = base.ignores("scandale")
    for ed in base.recidives():
        if ed["etat"] == "approuve":
            continue
        nom = (base.personne(ed["personne_id"]) or {}).get("nom", "?")
        attendu = ed["id"] in editions_attendues
        if ed["erreur"]:
            erreurs.append({"id": ed["personne_id"], "nom": nom, "erreur": ed["erreur"], "recidive": ed["id"]})
        if ed["etat"] == "a_relire":
            recidives.append({"id": ed["id"], "personne_id": ed["personne_id"], "nom": nom, "attendu": attendu,
                              "numero": ed["numero_main"] or ed["numero"], "sejour_du": ed["sejour_du"],
                              "sejour_retirable": _sejour_retirable(ed)})
        cle = str(ed["personne_id"])
        if ed["manque_scandale"] and ed["etat"] == "a_relire" and cle not in ign_scandales:
            scandales.append({"id": ed["id"], "personne_id": ed["personne_id"], "nom": nom, "cle": cle,
                              "tag_absent": ed["tag_absent"],
                              "photos": sum(1 for x in ed["photos"] if not x.get("retiree")), "places": R.PLACES})
    recidives.sort(key=lambda x: not x["attendu"])
    # Date d'une fiche différente de celle de carnet (contact unique au même nom, date complète)
    dates = []
    if ETAT["carnet"].actif:
        ign_dates = base.ignores("date")
        for p in base.personnes():
            c = ETAT["carnet"].date_sure([p["nom"], *p["alias"]])
            if c and c["naissance"] != p["naissance"] and f"{p['id']}:{c['naissance']}" not in ign_dates:
                dates.append({"id": p["id"], "nom": p["nom"], "gazette": p["naissance"], "carnet": c["naissance"],
                              "cle": f"{p['id']}:{c['naissance']}"})
    # 0.27 : personnes liées à Immich sans aucune photo taguée « scandale » (comptées toutes les 6 heures)
    sans_scandale = _sans_scandale()
    # 0.28 : Good Evening Europe! — numéros à relire, nouvelles versions d'un numéro paru (si le type est allumé)
    eurovisions, versions = [], []
    if _euro_actif():
        for n in base.eurovisions():
            if n["etat"] != "approuve":
                eurovisions.append(_resume_euro(n))
            elif _nouvelle_version(n):
                versions.append(_resume_euro(n))
    # 0.37.0 : le dossier de données refuse l'écriture (essai au démarrage puis toutes les heures) : jamais acceptable
    donnees = [] if ETAT.get("donnees_ecriture", True) else [{"nom": "Dossier de données"}]
    return {"fiches": fiches, "relire": relire, "anniversaires": annivs, "erreurs": erreurs, "dates": dates,
            "recidives": recidives, "scandales": scandales, "sans_scandale": sans_scandale,
            "eurovisions": eurovisions, "eurovision_versions": versions, "donnees": donnees,
            "total": len(fiches) + len(relire) + len(annivs) + len(erreurs) + len(dates) + len(recidives) + len(scandales)
                     + len(sans_scandale) + len(eurovisions) + len(versions) + len(donnees)}


def _carnet_sur(nom: str) -> dict | None:
    """Ce que carnet sait d'un invité sans fiche : date complète (création possible) ou partielle (année inconnue)."""
    trouves = ETAT["carnet"].chercher(nom) if ETAT["carnet"].actif else []
    if len(trouves) != 1:
        return {"plusieurs": True} if trouves else None
    c = trouves[0]
    return {"naissance": c.get("naissance"), "jour": c.get("jour"), "mois": c.get("mois"), "annee": c.get("annee"),
            "nom": c.get("nom_carnet") or c.get("nom")}


@app.get("/api/a-traiter")
def route_a_traiter():
    relire_douze_points()                 # 0.28 : relu à l'ouverture d'À traiter (30 s au plus souvent)
    return a_traiter()


# 0.35 (contrat 4) : une tuile de l'écran « À traiter » = une liste de a_traiter() ; (id du DOM, clé de la liste, libellé).
# Libellés génériques, jamais un nom de personne ; mêmes ids que les tuiles de ATraiter.svelte.
TUILES_A_TRAITER = [
    ("fiches", "fiches", "Invités sans fiche"),
    ("dates", "dates", "Dates à vérifier"),
    ("anniversaires", "anniversaires", "Anniversaires proches"),
    ("recidives", "recidives", "Récidives à relire"),
    ("eurovisions", "eurovisions", "Good Evening Europe!"),
    ("eurovision-versions", "eurovision_versions", "Nouvelle version du résultat"),
    ("relire", "relire", "Livrets à relire"),
    ("scandales", "scandales", "Photos scandale à trouver"),
    ("sans-scandale", "sans_scandale", "Aucune photo scandale"),
    ("erreurs", "erreurs", "Préparations en échec"),
    ("donnees", "donnees", "Dossier de données"),
]


def _tuiles_a_traiter() -> list[dict]:
    """Le même calcul que l'écran (route_a_traiter), une entrée par tuile, avec le nombre de sa liste."""
    relire_douze_points()
    t = a_traiter()
    return [{"id": i, "nom": nom, "nombre": len(t.get(cle) or [])} for i, cle, nom in TUILES_A_TRAITER]


@app.post("/api/a-traiter/ignorer")
def ignorer(corps: dict = Body(...)):
    sorte = corps.get("sorte")
    if sorte not in ("fiche", "anniversaire", "date", "scandale", "sans_scandale"):
        raise HTTPException(422, "Sorte inconnue.")
    ETAT["base"].ignorer(sorte, str(corps.get("cle", ""))[:80])
    _noter("ignorer", "Une question de « À traiter » écartée pour de bon (" + {
        "fiche": "invité sans fiche", "anniversaire": "anniversaire proche", "date": "date de naissance à vérifier",
        "scandale": "photos scandale à trouver", "sans_scandale": "aucune photo scandale"}[sorte] + ").")
    return {"ok": True}


@app.post("/api/a-traiter/creer-depuis-carnet")
def creer_depuis_carnet(corps: dict = Body(...)):
    """Invité sans fiche que carnet connaît : même création que celle faite à l'annonce de HA."""
    pid = _fiche_depuis_carnet(str(corps.get("nom", ""))[:80])
    if not pid:
        raise HTTPException(409, "Carnet ne donne pas de date complète et sûre pour ce nom : crée la fiche à la main.")
    return {"id": pid}


@app.get("/api/carnet/suggestions")
def suggestions_carnet(q: str = ""):
    return {"actif": ETAT["carnet"].actif, "suggestions": ETAT["carnet"].suggestions(q[:80])}


# ================================================================ Connexion et Réglages

@app.get("/api/connexion/etat")
def etat_connexions():
    """Ancien écran Connexion (jusqu'à 0.28). 0.29 : remplacé par les fiches communes (/api/maison/services) ; gardé
    une version, à retirer à la version suivante (rien d'autre ne le lit)."""
    base: Base = ETAT["base"]
    cfg: Config = ETAT["cfg"]
    return {"sources": base.stats_sources(), "erreurs": ETAT["sources"].erreurs,
            "ha": {"porte": bool(cfg.jeton_ha), "dernier_appel": base.reglage("ha_dernier_appel"),
                   "dernier_corps": base.reglage("ha_dernier_resume")},
            "rendu": {"polices": rendu.polices_presentes()},
            "larousse": _publication()["larousse"],
            "carnet": ETAT["carnet"].etat(), "immich": ETAT["immich"].etat(), "ia": _ia_etat(),
            "douze_points": {**ETAT["douze"].etat(), "actif": _euro_actif(), "numeros": len(ETAT["base"].eurovisions())},
            "rendu_recidive": {"polices": rendu_recidive.polices_presentes()}}


@app.post("/api/connexion/verifier")
def verifier_sources():
    """Ancien « Vérifier les sources » (teste tout). 0.29 : chaque fiche a son « Vérifier » ; à retirer à la version
    suivante."""
    r = ETAT["sources"].sonder()
    if ETAT["carnet"].actif:
        liste = ETAT["carnet"].personnes(forcer=True)
        err = ETAT["carnet"].erreur
        r["carnet"] = {"ok": not err, "detail": err or f"{len(liste)} contacts, {sum(1 for p in liste if p.get('naissance'))} avec date complète"}
    else:
        r["carnet"] = {"ok": None, "detail": "pas réglé (MAISON_JETON vide)"}
    r["douze_points"] = ETAT["douze"].sonder()       # 0.28
    for cle in ("immich", "ollama"):        # 0.20.3 : une sonde qui plante ne fait plus tomber toute la vérification
        try:
            r["ia" if cle == "ollama" else cle] = (ETAT[cle].sonder(_ia_etat()["modele_second"]) if cle == "ollama"
                                                   else ETAT[cle].sonder())
        except Exception as ex:  # noqa: BLE001
            r["ia" if cle == "ollama" else cle] = {"ok": False, "detail": f"vérification impossible ({type(ex).__name__} : {ex})"[:200]}
    return r


# ================================================================ fiches « Connexion » (0.29, contrat 3, socle 0.11.0)
# Un service par fiche, textes « Lit » et « Écrit » repris de l'ancien écran (0.28). Chaque « Vérifier » ne teste que
# son service, par la même lecture légère que l'ancien « Vérifier les sources » ; rien n'est écrit, rien n'est payé, le
# PC n'est jamais réveillé (l'IA : liste des modèles seulement). Le rendu PDF (Chromium et polices du conteneur) n'est
# pas un service extérieur : il passe dans Réglages.

def _propre(texte) -> str:
    """Une erreur gardée, montrée dans un guide : nettoyée comme un détail (ni adresse, ni clé)."""
    return maison.nettoyer_detail(texte) or ""


def _essai_source(nom: str):
    def essai():
        r = ETAT["sources"].sonder_une(nom, delai=6)
        if r["ok"] is None:
            return False, r["detail"]
        pages = (ETAT["base"].stats_sources().get(CACHE_SOURCE.get(nom, "")) or {}).get("pages")
        return bool(r["ok"]), r["detail"].capitalize() + (f" ; {pages} pages gardées." if pages else ".")
    return essai


def _essai_wikipedia():
    """0.37.0 : une seule fiche « Wikipédia » ; l'essai lit les deux langues et le détail dit les deux."""
    fr, en = (ETAT["sources"].sonder_une(n, delai=6) for n in ("wikipedia-fr", "wikipedia-en"))
    if fr["ok"] is None and en["ok"] is None:
        return False, fr["detail"]
    pages = (ETAT["base"].stats_sources().get("wp") or {}).get("pages")
    detail = f"FR : {fr['detail']} ; EN : {en['detail']}" + (f" ; {pages} pages gardées." if pages else ".")
    return bool(fr["ok"]) and bool(en["ok"]), detail[:1].upper() + detail[1:]


CACHE_SOURCE = {"wikipedia-fr": "wp", "wikidata": "wd", "larousse": "lar"}


def _guide_source(nom: str):
    """Ce que l'ancienne tuile disait sous le nom : pages gardées dans la base, dernière erreur de lecture."""
    def guide():
        c = ETAT["base"].stats_sources().get(CACHE_SOURCE.get(nom, "")) if nom in CACHE_SOURCE else None
        cle = "larousse" if nom == "larousse" else "wikidata" if nom == "wikidata" else "wikipedia"
        err = ETAT["sources"].erreurs.get(cle) or ETAT["sources"].erreurs.get(nom)
        reglages = []
        if nom in CACHE_SOURCE:
            reglages.append({"nom": "Pages gardées", "valeur": (f"{c['pages']} (dernière lecture {_dh(c['derniere'])})"
                                                                if c else "rien de lu pour l'instant")})
        if nom == "larousse":
            reglages.append({"nom": "Lecture", "valeur": "allumée (Connexion › Larousse)" if _publication()["larousse"]
                             else "coupée (Connexion › Larousse ; GAZETTE_LAROUSSE=non au premier démarrage)"})
        if err:
            reglages.append({"nom": "Dernière erreur", "valeur": _propre(err)})
        return {"reglages": reglages}
    return guide


def _essai_ha():
    """Gazette n'appelle jamais Home Assistant : c'est lui qui annonce les séjours. L'essai lit le dernier appel reçu."""
    b: Base = ETAT["base"]
    dernier = b.reglage("ha_dernier_appel")
    if not dernier:
        return False, "Porte ouverte, rien reçu de Home Assistant pour l'instant."
    return True, f"Dernier séjour reçu le {_dh(dernier)}."


def _essai_registre():
    """0.33 : Gazette n'appelle pas Registre ; l'essai lit la dernière annonce reçue."""
    dernier = ETAT["base"].reglage("registre_dernier_appel")
    if not dernier:
        return False, "Rien reçu de Registre pour l'instant."
    return True, f"Dernière annonce de Registre le {_dh(dernier)}."


def _guide_ha():
    b: Base = ETAT["base"]
    dernier, corps = b.reglage("ha_dernier_appel"), b.reglage("ha_dernier_resume")
    return {"reglages": [
        {"nom": "Porte /ha/sejour", "valeur": ("fermée : les séjours viennent de Registre (GAZETTE_PORTE_HA_SEJOURS=oui "
                                               "pour revenir en arrière)") if not ETAT["cfg"].porte_ha_sejours
                                              else "ouverte (GAZETTE_JETON_HA)" if ETAT["cfg"].jeton_ha else "fermée (jeton absent)"},
        {"nom": "Dernier séjour reçu", "valeur": _dh(dernier) if dernier else "rien reçu"},
        *([{"nom": "Dernier appel", "valeur": corps}] if corps else []),
    ]}


def _essai_carnet():
    liste = ETAT["carnet"].personnes(forcer=True)
    err = ETAT["carnet"].erreur
    if err:
        return False, err
    return True, f"{len(liste)} contacts, {sum(1 for p in liste if p.get('naissance'))} avec date complète."


def _guide_carnet():
    e = ETAT["carnet"].etat()
    reglages = []
    if e["personnes"] is not None:
        reglages.append({"nom": "Contacts lus", "valeur": f"{e['personnes']} contacts, {e['dates']} avec date complète"})
    if e.get("lu_le"):
        reglages.append({"nom": "Dernière lecture", "valeur": _dh(e["lu_le"])})
    n = len(ETAT["base"].envois_en_attente())
    reglages.append({"nom": "Envois en attente", "valeur": (f"{n} (Connexion › Carnet)" if n else "aucun")})
    if e["erreur"]:
        reglages.append({"nom": "Dernière erreur", "valeur": _propre(e["erreur"])})
    return {"reglages": reglages}


def _essai_immich():
    r = ETAT["immich"].sonder()
    return bool(r["ok"]), (r["detail"] or "")[:1].upper() + (r["detail"] or "")[1:]


def _guide_immich():
    err = ETAT["immich"].erreur
    return {"reglages": [{"nom": "Dernière erreur", "valeur": _propre(err)}]} if err else None


def _essai_ia():
    r = ETAT["ollama"].sonder(_ia_etat()["modele_second"])
    return bool(r["ok"]), r["detail"] + "."


def _guide_ia():
    """Le guide complet de l'IA du PC (ollama.guide, avec le second modèle) ; la dernière erreur en tête des réglages."""
    e = _ia_etat()
    g = e["guide"]
    if e["erreur"]:
        g["reglages"].insert(0, {"nom": "Dernière erreur", "valeur": _propre(e["erreur"])})
    return g


def _essai_douze():
    r = ETAT["douze"].sonder()
    return bool(r["ok"]), (r["detail"] or "")[:1].upper() + (r["detail"] or "")[1:] + "."


def _guide_douze():
    e = ETAT["douze"].etat()
    reglages = [
        {"nom": "Adresse appelée", "valeur": "réglée (GAZETTE_DOUZE_POINTS_URL)" if e["url"] else "pas réglée (GAZETTE_DOUZE_POINTS_URL)"},
        {"nom": "Édition spéciale", "valeur": "allumée (Réglages)" if _euro_actif() else "éteinte (Réglages) : rien n'est relu"},
        {"nom": "Soirées lues", "valeur": (f"{e['soirees']} soirée(s) clôturée(s), {len(ETAT['base'].eurovisions())} numéro(s)"
                                          if e["soirees"] is not None else "pas encore lu")},
    ]
    if e["erreur"]:
        reglages.append({"nom": "Dernière erreur", "valeur": _propre(e["erreur"])})
    return {"reglages": reglages}


def _essai_sillage():
    return maison.essai_http(ETAT["sillage"].url, "/health", duree=5)


def _derniere_ecriture_carnet():
    return ETAT["base"].reglage("carnet_derniere_ecriture") or None


# ================================================================ 0.30 : Paperless

PAPERLESS_TYPE = "Journal maison"
# 0.31.1 (demande du propriétaire, 27/11/2026) : une étiquette par journal, en plus de celle de la personne ou de la soirée
ETIQUETTE_JOURNAL = {"gazette": "Gazette", "recidive": "La Récidive", "eurovision": "Eurovision"}
DELAI_RENVOI_S = 120              # 0.31.3 : un renvoi attend 2 min avant de partir (le temps de l'« Annuler »)
_PAPERLESS_VERROU = threading.Lock()


def _date_fr(iso: str) -> str:
    try:
        return date.fromisoformat((iso or "")[:10]).strftime("%d/%m/%Y")
    except ValueError:
        return iso or ""


def etiquette_personne(p: dict) -> str:
    """« Prénom NOM », ou « Prénom NOM (1984) » si carnet a un autre contact du même nom (règle prévue pour carnet)."""
    nom = (p.get("nom") or "").strip()
    try:
        homonymes = len(ETAT["carnet"].chercher(nom)) > 1 if ETAT["carnet"].actif else False
    except Exception:  # noqa: BLE001 — carnet absent : pas d'année
        homonymes = False
    annee = (p.get("naissance") or "")[:4]
    return f"{nom} ({annee})" if homonymes and annee.isdigit() else nom


# 0.31.7 : le titre devient le nom des fichiers de Paperless (originaux, vignettes de l'export), rangés dans le dossier
# partagé CHIFFRÉ du Synology, où un nom ne dépasse pas ~143 octets (eCryptfs). L'export de la nuit ajoute « AAAA-MM-JJ »
# devant et « -thumbnail.webp » derrière (26 octets) : le titre est borné à 100 octets UTF-8 (tirets longs = 3 octets).
TITRE_PAPERLESS_OCTETS = 100


def borner_titre(base: str, suffixe: str = "", maxi: int = TITRE_PAPERLESS_OCTETS) -> str:
    """Titre complet (base + suffixe) d'au plus `maxi` octets UTF-8 : la base est coupée (au dernier espace si possible,
    terminée par « … ») ; le suffixe (renvoi, clé) est toujours gardé entier, il rend le titre unique."""
    if len((base + suffixe).encode("utf-8")) <= maxi:
        return base + suffixe
    reste = maxi - len(suffixe.encode("utf-8")) - len("…".encode("utf-8"))
    coupe = base.encode("utf-8")[:max(0, reste)].decode("utf-8", "ignore")
    if base[len(coupe):len(coupe) + 1] not in ("", " ") and " " in coupe:
        coupe = coupe[:coupe.rfind(" ")]           # coupé au milieu d'un mot : on revient au mot entier
    coupe = coupe.rstrip(" —-·,")
    return f"{coupe}…{suffixe}"


def _titre_euro_paperless(r_: dict, le: str) -> str:
    """0.31.7 : sans le numéro (« 2026 · Eurovision · Finale ») qui redisait le nom de la soirée ; gardé seulement si la
    soirée n'a pas de nom propre."""
    if r_["nom"] and r_["nom"] != "Soirée":
        return f"{_titre_euro()} — {r_['nom']} — {_date_fr(le)}"
    return f"{_titre_euro()} — {r_['numero']} — {_date_fr(le)}"


def _paperless_element(journal_: str, ident: int) -> dict | None:
    """Ce qui part dans Paperless pour un numéro approuvé (None : essai ou introuvable)."""
    base: Base = ETAT["base"]
    if journal_ == "gazette":
        p = base.personne(ident)
        lv = base.livret(ident) if p else None
        if not p or p.get("essai_de") or (lv or {}).get("etat") != "approuve":
            return None
        sej = base.sejours_de(ident)
        le = sej[0]["du"] if sej else (lv.get("approuve_le") or maintenant())[:10]
        return {"cle": f"gazette-{ident}", "source": f"gazette:{ident}", "date": le,
                "titre": borner_titre(f"Gazette — {p['nom']} — {_date_fr(le)}"), "etiquettes": [ETIQUETTE_JOURNAL["gazette"], etiquette_personne(p)],
                "nom_fichier": f"gazette-{ident}.pdf"}
    if journal_ == "recidive":
        ed = base.recidive(ident)
        if not ed or ed.get("essai") or ed.get("etat") != "approuve":
            return None
        p = base.personne(ed["personne_id"]) or {"nom": "?"}
        num = ed.get("numero_main") or ed["numero"]
        return {"cle": f"recidive-{ident}", "source": f"recidive:{ident}", "date": ed["sejour_du"],
                "titre": borner_titre(f"La Récidive n° {num} — {p['nom']} — séjour du {_date_fr(ed['sejour_du'])}"),
                "etiquettes": [ETIQUETTE_JOURNAL["recidive"], etiquette_personne(p)], "nom_fichier": f"la-recidive-{ident}.pdf"}
    if journal_ == "eurovision":
        n = next((x for x in base.eurovisions() if x["id"] == ident), None)
        if not n or n.get("essai") or n.get("etat") != "approuve":
            return None
        r_ = _resume_euro(n)
        le = r_["date"] or (n.get("approuve_le") or maintenant())[:10]
        return {"cle": f"eurovision-{ident}", "source": f"eurovision:{ident}", "date": le,
                "titre": borner_titre(_titre_euro_paperless(r_, le)),
                "etiquettes": [ETIQUETTE_JOURNAL["eurovision"], f"Eurovision — {r_['nom']}"],
                "nom_fichier": f"good-evening-europe-{ident}.pdf"}
    return None


def _pdf_pour_paperless(source: str) -> bytes:
    """PDF de LECTURE (pas l'imposition à imprimer), refait au moment de l'envoi : la file ne garde aucun PDF."""
    genre, _, ident = source.partition(":")
    i = int(ident)
    if genre == "gazette":
        doc = _rendre(i, "lecture")[0]
    elif genre == "recidive":
        doc = _rendre_edition(i, "lecture")[0]
    elif genre == "eurovision":
        doc = _rendre_euro(i, "lecture")[0]
    else:
        raise ValueError(f"source inconnue : {source}")
    contenu, _ = rendu.pdf(doc, "lecture")        # sans Chromium : RenduImpossible, réessayé plus tard
    return contenu


def _range_dans_paperless(e: dict) -> None:
    _noter("paperless", f"Rangé dans Paperless : {e['titre']}.", service="paperless", detail=f"Document n° {e['document_id']}")


def mettre_en_file_paperless(journal_: str, ident: int, renvoi: bool = False) -> dict | None:
    e = _paperless_element(journal_, ident)
    if not e:
        return None
    if renvoi:
        jour = date.today().strftime("%d/%m/%Y")
        e = {**e, "cle": f"{e['cle']}-renvoi-{datetime.now().strftime('%Y%m%d%H%M%S')}",
             "titre": borner_titre(e["titre"], f" (renvoi du {jour})")}
    f: PL.FileEnvois = ETAT["paperless_file"]
    try:
        return f.ajouter(type_nom=PAPERLESS_TYPE, **e)
    except ValueError:                             # même titre qu'un autre numéro (homonymes, même jour)
        return f.ajouter(type_nom=PAPERLESS_TYPE, **{**e, "titre": borner_titre(e["titre"], f" ({e['cle']})")})


def _etiqueter_ranges() -> int:
    """0.31.1 : les numéros rangés avant l'étiquette du journal la reçoivent une fois (édition groupée de Paperless,
    « add_tag ») ; ceux déjà faits sont notés dans `paperless-etiquetes.json`. Rend le nombre étiqueté ; une panne
    attend le tour suivant."""
    client: PL.Paperless = ETAT.get("paperless")
    if not client or not client.regle or ETAT["cfg"].lecture_seule:
        return 0
    fichier = ETAT["cfg"].data / "paperless-etiquetes.json"
    try:
        faits = set(json.loads(fichier.read_text(encoding="utf-8")))
    except (OSError, ValueError):
        faits = set()
    a_faire: dict[str, list] = {}
    for e in ETAT["paperless_file"].elements():
        genre = e["cle"].split("-", 1)[0]
        if e.get("etat") != "range" or not e.get("document_id") or e["cle"] in faits or genre not in ETIQUETTE_JOURNAL:
            continue
        if ETIQUETTE_JOURNAL[genre] in (e.get("etiquettes") or []):
            faits.add(e["cle"])                      # parti avec l'étiquette : rien à faire
            continue
        a_faire.setdefault(genre, []).append(e)
    n = 0
    for genre, liste in a_faire.items():
        try:
            tag = client.etiquette(ETIQUETTE_JOURNAL[genre])
            client._appel("POST", "/api/documents/bulk_edit/",
                          corps={"documents": [int(e["document_id"]) for e in liste], "method": "add_tag",
                                 "parameters": {"tag": tag}})
        except Exception as ex:  # noqa: BLE001 — Paperless muet : au prochain tour
            log.info("Étiquette %s pas encore posée : %s", ETIQUETTE_JOURNAL[genre], ex)
            continue
        faits.update(e["cle"] for e in liste)
        n += len(liste)
    try:
        fichier.write_text(json.dumps(sorted(faits)), encoding="utf-8")
    except OSError:
        pass
    return n


def tour_paperless() -> dict:
    """Un tour de la file (un envoi à la fois). Jamais deux tours en même temps."""
    if "paperless_file" not in ETAT or not _PAPERLESS_VERROU.acquire(blocking=False):
        return {"ranges": 0, "erreurs": 0}
    try:
        res = ETAT["paperless_file"].tour()
        _etiqueter_ranges()
        return res
    finally:
        _PAPERLESS_VERROU.release()


def _relancer_paperless() -> None:
    if ETAT["cfg"].synchrone:
        tour_paperless()
    else:
        threading.Thread(target=tour_paperless, daemon=True, name="paperless").start()


def vers_paperless(journal_: str, ident: int) -> str:
    """À l'approbation : met le numéro en file et lance un tour. Rend ce qui s'est passé (jamais une erreur)."""
    client: PL.Paperless = ETAT.get("paperless")
    if not client or not client.regle:
        return "Paperless pas relié"
    if ETAT["cfg"].lecture_seule:
        return "pas rangé dans Paperless : lecture seule"
    e = mettre_en_file_paperless(journal_, ident)
    if not e:
        return ""
    _relancer_paperless()
    e = ETAT["paperless_file"].element(e["cle"]) or e
    return "rangé dans Paperless" if e.get("etat") == "range" else "en file pour Paperless"


def _etats_paperless() -> dict[str, str]:
    """Clé de base (gazette-12…) → état le plus avancé (un renvoi compte pour le numéro)."""
    rang = {"range": 3, "parti": 2, "attente": 2, "a_verifier": 1, "disparu": 1, "abandon": 0}
    res: dict[str, str] = {}
    for e in ETAT["paperless_file"].elements() if "paperless_file" in ETAT else []:
        cle = e["cle"].split("-renvoi-")[0]
        etat = "disparu" if e["etat"] == "range" and e.get("disparu") else e["etat"]     # 0.32.0
        if cle not in res or rang.get(etat, 0) > rang.get(res[cle], 0):
            res[cle] = etat
    return res


# 0.32.0 (socle 0.12.4) : un numéro supprimé dans Paperless restait « rangé » (constaté le 29/11/2026, corbeille vidée).
# « Vérifier dans Paperless » marque les disparus ; « Renvoyer les disparus » remet en file le numéro d'origine
# seulement s'il n'en reste aucune copie vivante (ni l'original ni un renvoi) ; un renvoi disparu (souvent un double
# effacé exprès) est retiré de la liste, jamais renvoyé. Rien d'automatique.
def _tri_disparus() -> tuple[list[dict], list[dict]]:
    """(numéros à renvoyer, envois à retirer de la liste)."""
    f: PL.FileEnvois = ETAT["paperless_file"]
    elements = f.elements()
    vivants = {e["cle"].split("-renvoi-")[0] for e in elements if e.get("etat") == "range" and not e.get("disparu")}
    a_renvoyer, a_retirer = [], []
    for e in f.disparus():
        base_cle = e["cle"].split("-renvoi-")[0]
        if "-renvoi-" not in e["cle"] and base_cle not in vivants:
            a_renvoyer.append(e)
            vivants.add(base_cle)
        else:
            a_retirer.append(e)
    return a_renvoyer, a_retirer


@app.post("/api/paperless/verifier")
def paperless_verifier():
    """« Vérifier dans Paperless » : chaque numéro rangé existe-t-il encore ? Lecture seule, rien n'est renvoyé."""
    if not ETAT["paperless"].regle:
        raise HTTPException(409, "Paperless pas relié (GAZETTE_PAPERLESS_JETON).")
    bilan = ETAT["paperless_file"].verifier_ranges()
    a_renvoyer, a_retirer = _tri_disparus()
    return {**bilan, "a_renvoyer": len(a_renvoyer), "a_retirer": len(a_retirer)}


@app.post("/api/paperless/disparus/renvoyer")
def paperless_disparus_renvoyer():
    """Numéros disparus sans copie vivante : remis en file (même titre ; un document au même titre, posé à la main,
    est retrouvé et relié sans double). Les autres disparus sont retirés de la liste."""
    exiger_ecriture("Paperless")
    if not ETAT["paperless"].regle:
        raise HTTPException(409, "Paperless pas relié (GAZETTE_PAPERLESS_JETON).")
    f: PL.FileEnvois = ETAT["paperless_file"]
    with _PAPERLESS_VERROU:
        a_renvoyer, a_retirer = _tri_disparus()
        for e in a_retirer:
            f._modifier(e["cle"], etat="abandon", erreur="Supprimé dans Paperless (retiré de la liste le "
                                                         f"{date.today().strftime('%d/%m/%Y')}).")
        remis = sum(1 for e in a_renvoyer if f.remettre(e["cle"]))
    if remis or a_retirer:
        _noter("paperless", f"Paperless : {remis} numéro(s) disparu(s) renvoyé(s), {len(a_retirer)} retiré(s) de la liste.",
               service="paperless")
    if remis:
        _relancer_paperless()
    return {"remis": remis, "retires": len(a_retirer)}


SERVICES = maison.Services(APPLI)
SERVICES.ajouter(
    "wikipedia", "Wikipédia",
    lit="FR : pages « mois année », « année en France », « année », « jour mois » (wikitext brut) ; EN : pages « Month Year », "
        "en repli quand la semaine est pauvre, proposées en anglais, jamais choisies seules",
    ecrit="Rien.", essai=_essai_wikipedia, guide=_guide_source("wikipedia-fr"))
SERVICES.ajouter(
    "wikidata", "Wikidata",
    lit="notoriété des pages (liens interlangues) et nature « être humain »", ecrit="Rien.",
    essai=_essai_source("wikidata"), guide=_guide_source("wikidata"))
SERVICES.ajouter(
    "larousse", "Larousse",
    lit="Journaux de l'année, chronologie du mois (1966 à 2003). Textes non libres : usage familial, rien ne sort du NAS",
    ecrit="Rien.", regle=lambda: _publication()["larousse"], reglage="Connexion › Larousse (pas une variable de la stack)",
    essai=_essai_source("larousse"), guide=_guide_source("larousse"),
    reglages_lien=[("larousse", "Lecture de Larousse")])
SERVICES.ajouter(
    "home-assistant", "Home Assistant",
    lit="HA lit /ha/etat ; les séjours viennent de Registre depuis la 0.33 (/ha/sejour fermée, sauf "
        "GAZETTE_PORTE_HA_SEJOURS=oui)", ecrit="Rien.",
    regle=lambda: bool(ETAT["cfg"].jeton_ha), reglage="GAZETTE_JETON_HA", essai=_essai_ha, guide=_guide_ha)
SERVICES.ajouter(
    "registre", "Registre", genre="maison", cible="registre",
    lit="0.33 : chaque séjour annoncé par Registre (un lit : chambre, dates, invités avec leur identifiant carnet, état ; "
        "PUT /registre/sejours/{id}, jeton commun MAISON_JETON), avec accusé de réception",
    ecrit="Rien ; Registre vient lire l'état du journal de chaque invité et le PDF approuvé, qu'il relaie aux hôtes",
    regle=lambda: bool(maison.jetons()), reglage="MAISON_JETON", essai=_essai_registre,
    attente=lambda: None if ETAT["base"].reglage("registre_dernier_appel")        # socle 0.18.0 : rien en panne, on attend
    else "Rien reçu de Registre pour l'instant : la première annonce arrivera avec le prochain séjour.")
SERVICES.ajouter(
    "carnet", "Carnet", genre="maison", cible="carnet",
    lit="noms et dates de naissance sur /gazette/personnes (jeton commun MAISON_JETON) : fiche créée seule pour un invité "
        "connu, saisie assistée, dates comparées",
    # 0.29 : l'ancien écran disait « rien » depuis la 0.10 ; le flux « Gazette → carnet » du coffre fait foi.
    ecrit="Les séjours annoncés par Home Assistant (retirés s'ils sont annulés), chaque Gazette et Récidive approuvée "
          "(« Journaux parus »), le nombre de photos « scandale » de chaque personne (toutes les 6 heures), « Pour les "
          "journaux » et les pépites de la fiche complète (ajoutées, modifiées, effacées, marquées « parues »). Jamais "
          "en lecture seule ; un envoi raté est réessayé toutes les 10 minutes.",
    regle=lambda: ETAT["carnet"].actif, reglage="GAZETTE_CARNET_URL et MAISON_JETON", essai=_essai_carnet,
    guide=_guide_carnet, derniere_ecriture=_derniere_ecriture_carnet,
    geste={"id": "envoyer-tout", "nom": "Tout envoyer à carnet"})      # POST /api/carnet/envoyer-tout (0.37.0 : sur la fiche)
SERVICES.ajouter(
    "immich", "Immich",
    lit="La Récidive : photos de l'invité entre deux séjours, photos taguées « scandale », aperçus (clé GAZETTE_IMMICH_CLE : "
        "asset.read, asset.view, tag.read)",
    ecrit="Rien.", regle=lambda: ETAT["immich"].actif, reglage="GAZETTE_IMMICH_URL et GAZETTE_IMMICH_CLE",
    essai=_essai_immich, guide=_guide_immich)
SERVICES.ajouter(
    "ia-pc", "IA du PC",
    lit=f"Ollama sur le PC ({ia.MODELE}) : il reçoit des descriptions écrites et les indices de la fiche (jamais une photo, "
        f"jamais une date de naissance) et rend des propositions (titres de {MAXI_TITRE} caractères au plus, légendes, "
        "rumeurs, courrier, horoscope, aides de la Gazette). « Autres propositions » redemande la même chose au second "
        "modèle s'il est réglé (Connexion › IA du PC ; « Vérifier » dit s'il est sur le PC). Pour réécrire les textes de "
        "Good Evening Europe!, il reçoit aussi les scores, les chansons et les commentaires des invités avec leur prénom.",
    ecrit="Rien.", regle=lambda: ETAT["ollama"].actif, reglage="GAZETTE_OLLAMA_URL", essai=_essai_ia, guide=_guide_ia,
    reglages_lien=[("modele_second", "Second modèle de l'IA")])
SERVICES.ajouter(
    "douze-points", "Douze points", genre="maison", cible="douze-points",
    lit="soirées Eurovision clôturées sur /externe/soirees et leur journal figé (résultat, palmarès, commentaires, duos, "
        "images de l'évènement), avec le jeton commun MAISON_JETON ; relues à l'ouverture d'À traiter et toutes les "
        "10 minutes (adresse GAZETTE_DOUZE_POINTS_URL)",
    ecrit="Rien.", regle=lambda: ETAT["douze"].actif, reglage="GAZETTE_DOUZE_POINTS_URL et MAISON_JETON",
    essai=_essai_douze, guide=_guide_douze,
    reglages_lien=[("eurovision", "Préparer l'édition spéciale après chaque soirée")])
SERVICES.ajouter(
    "sillage", "Sillage", genre="maison", cible="sillage",
    # 0.29 : absent de l'ancien écran ; flux « Sillage → Gazette » du coffre (0.23, fiche complète).
    lit="les étapes du chemin d'une personne (/externe/personnes/…/etapes, jeton commun MAISON_JETON), proposées dans "
        "la fiche complète",
    ecrit="Rien.", regle=lambda: ETAT["sillage"].actif, reglage="GAZETTE_SILLAGE_URL et MAISON_JETON",
    essai=_essai_sillage)


def _essai_paperless():
    ok, detail = ETAT["paperless"].essai()
    r_ = ETAT["paperless_file"].resume()
    morceaux = [detail] if detail else []
    if r_["en_attente"]:
        morceaux.append(f"{r_['en_attente']} numéro(s) en attente" + (" depuis plus de 24 h." if r_["a_signaler"] else "."))
    if r_["compte"].get("a_verifier"):
        morceaux.append(f"{r_['compte']['a_verifier']} à vérifier (Connexion › Paperless).")
    return ok, " ".join(morceaux) or None


SERVICES.ajouter(
    "paperless", "Paperless", lit="Rien (seulement ses propres numéros, pour les retrouver).",
    ecrit="Chaque numéro approuvé (Gazette, La Récidive, Good Evening Europe!), en PDF de lecture, type « Journal maison », "
          "étiquette de la personne ou de la soirée.",
    regle=lambda: "paperless" in ETAT and ETAT["paperless"].regle, reglage="GAZETTE_PAPERLESS_JETON",
    essai=_essai_paperless,
    derniere_ecriture=lambda: ETAT["paperless_file"].resume()["dernier_range"] if "paperless_file" in ETAT else None,
    geste={"id": "anciens", "nom": "Envoyer les numéros déjà approuvés"})      # POST /api/paperless/anciens (0.37.0 : sur la fiche)


# 0.37.0 (charte § 9, contrat 3 du socle 0.17.1) : les deux fichiers importés sont des fiches « source » (genre « source » :
# contenu, date de l'import, jamais d'essai). Leurs routes d'import, d'export et de vidage restent celles d'avant ; l'écran
# Connexion les appelle sous la fiche.
def _contenu_banque() -> str:
    comptes = ETAT["base"].banque_comptes()
    total = sum(comptes.values())
    if not total:
        return "Banque vide : rien d'importé."
    return f"{total} texte{'s' if total > 1 else ''} : " + ", ".join(f"{comptes[s]} {B.NOMS[s].lower()}" for s in B.SORTES if comptes.get(s))


def _importe_banque() -> str | None:
    return (ETAT["base"].banque_dernier_ajout() or None) if "base" in ETAT else None


def _contenu_top5() -> str:
    e = ETAT["culture"].etat()
    annees = f", années {e['annees'][0]} à {e['annees'][1]}" if e["annees"] else ""
    return f"{e['lignes']} lignes{annees}" + ("" if e["importe_le"] else " (version livrée avec l'appli)")


SERVICES.ajouter(
    "banque-inspiration", "Banque d'inspiration", genre="source",
    lit="Un fichier texte importé : rumeurs, horoscopes, mots des hôtes, titres scandale et courrier des lecteurs. Le bouton « Banque » "
        "des éditeurs y pioche des propositions ; l'IA du PC en reçoit quelques-unes comme exemples de ton.",
    ecrit="Rien.", contenu=lambda: _contenu_banque() if "base" in ETAT else None, importe_le=_importe_banque)
SERVICES.ajouter(
    "top5-culturel", "Top 5 culturel", genre="source",
    lit="Le fichier « top 5 culturel annuel » (films, séries, musique de chaque année), préparé avec Claude, pour la page 3 de la "
        "Gazette. Sans fichier importé, la version livrée avec l'appli sert.",
    ecrit="Rien.", contenu=lambda: _contenu_top5() if "culture" in ETAT else None,
    importe_le=lambda: (ETAT["culture"].etat()["importe_le"] or None) if "culture" in ETAT else None)
# Monté APRÈS la garde (seul @app.middleware de Gazette, plus haut) : le dernier middleware ajouté passe en premier.
maison.monter_services(app, SERVICES, lambda r: "sessions" in ETAT and ETAT["sessions"].connecte(r.cookies))


@app.middleware("http")
async def _meme_origine_des_fiches(request: Request, appel):
    """0.37.0 : « Vérifier » d'une fiche (POST /api/maison/services/{id}/verifier) est une écriture comme les autres : le
    contrôle de même origine de la garde passe AVANT la route du socle (ajouté après `monter_services`, donc plus extérieur).
    L'Anneau appelle depuis son serveur : aucun en-tête de navigateur, donc rien à refuser."""
    if request.method not in ("GET", "HEAD", "OPTIONS") and request.url.path.startswith(maison.CHEMIN_SERVICES + "/"):
        try:
            _origine_permise(request)
        except HTTPException as exc:
            return JSONResponse({"detail": exc.detail}, status_code=exc.status_code)
    return await appel(request)


# Contrat 4 (socle 0.12.0) : les nombres de l'écran « À traiter » lus par l'Anneau (même session, après la garde).
A_TRAITER = maison.monter_a_traiter(app, _tuiles_a_traiter,
                                    lambda r: "sessions" in ETAT and ETAT["sessions"].connecte(r.cookies),
                                    lien="#/a-traiter")


@app.middleware("http")
async def _oublier_a_traiter(request: Request, appel):
    """Un geste d'écriture réussi (route de l'écran ou annonce de Registre) peut changer l'« À traiter » : le calcul gardé
    est oublié, l'Anneau voit le nouveau nombre à sa prochaine lecture."""
    reponse = await appel(request)
    if request.method in ("POST", "PUT", "PATCH", "DELETE") and reponse.status_code < 400:
        A_TRAITER.oublier()
    return reponse


# ---------------------------------------------------------------- 0.30 : Réglages › Paperless

@app.get("/api/paperless")
def etat_paperless():
    client: PL.Paperless = ETAT["paperless"]
    f: PL.FileEnvois = ETAT["paperless_file"]
    elements = sorted(f.elements(), key=lambda e: e["cree_le"], reverse=True)
    deja = set(_etats_paperless())
    anciens = 0
    for p in ETAT["base"].personnes():
        if (ETAT["base"].livret(p["id"]) or {}).get("etat") == "approuve" and f"gazette-{p['id']}" not in deja:
            anciens += 1
    anciens += sum(1 for ed in ETAT["base"].recidives()
                   if ed["etat"] == "approuve" and not ed.get("essai") and f"recidive-{ed['id']}" not in deja)
    anciens += sum(1 for n in ETAT["base"].eurovisions()
                   if n["etat"] == "approuve" and not n.get("essai") and f"eurovision-{n['id']}" not in deja)
    return {"relie": client.regle, "lecture_seule": ETAT["cfg"].lecture_seule, "resume": f.resume(),
            "anciens": anciens, "a_renvoyer": len(_tri_disparus()[0]),
            "elements": [{**{k: e.get(k) for k in ("cle", "titre", "etat", "document_id", "erreur", "cree_le",
                                                    "range_le", "essais", "disparu")},
                          # 0.31.3 : secondes avant le départ d'un envoi en file retenu (renvoi), 0 sinon
                          "part_dans": max(0, int((e.get("prochain_essai") or 0) - f.horloge()))
                          if e.get("etat") == "attente" else 0}
                         for e in elements[:200] if e.get("etat") != "abandon"]}


@app.post("/api/paperless/anciens")
def paperless_anciens():
    """« Envoyer les numéros déjà approuvés » : une fois, un par un (les numéros déjà en file ne repartent pas)."""
    exiger_ecriture("Paperless")
    if not ETAT["paperless"].regle:
        raise HTTPException(409, "Paperless pas relié (GAZETTE_PAPERLESS_JETON).")
    base: Base = ETAT["base"]
    mis = 0
    candidats = [("gazette", p["id"]) for p in base.personnes() if (base.livret(p["id"]) or {}).get("etat") == "approuve"]
    candidats += [("recidive", ed["id"]) for ed in base.recidives() if ed["etat"] == "approuve" and not ed.get("essai")]
    candidats += [("eurovision", n["id"]) for n in base.eurovisions() if n["etat"] == "approuve" and not n.get("essai")]
    deja = set(_etats_paperless())
    for journal_, ident in candidats:
        if f"{journal_}-{ident}" in deja:
            continue
        if mettre_en_file_paperless(journal_, ident):
            mis += 1
    if mis:
        _noter("paperless", f"{mis} numéro(s) déjà approuvé(s) mis en file pour Paperless.", service="paperless")
        _relancer_paperless()
    return {"mis_en_file": mis}


@app.post("/api/paperless/{cle}/renvoyer")
def paperless_renvoyer(cle: str):
    """Renvoi voulu d'un numéro (après correction) : nouveau document, titre suffixé « (renvoi du JJ/MM/AAAA) »."""
    exiger_ecriture("Paperless")
    m = re.fullmatch(r"(gazette|recidive|eurovision)-(\d+)", cle.split("-renvoi-")[0])
    if not m:
        raise HTTPException(404, "Numéro inconnu.")
    base_cle = f"{m.group(1)}-{m.group(2)}"
    # 0.31.2 : un seul renvoi en cours par numéro (deux touchers créaient deux documents)
    if any(x["cle"].startswith(base_cle + "-renvoi-") and x.get("etat") in ("attente", "parti")
           for x in ETAT["paperless_file"].elements()):
        raise HTTPException(409, "Un renvoi de ce numéro est déjà en file.")
    e = mettre_en_file_paperless(m.group(1), int(m.group(2)), renvoi=True)
    if not e:
        raise HTTPException(409, "Ce numéro n'est pas approuvé (ou c'est un essai).")
    f: PL.FileEnvois = ETAT["paperless_file"]
    if DELAI_RENVOI_S > 0:
        # 0.31.3 : le renvoi attend DELAI_RENVOI_S avant de partir (« Annuler » possible pendant ce temps) ; le tour
        # le passe tant que `prochain_essai` n'est pas atteint, puis un tour est relancé juste après le délai
        f._modifier(e["cle"], prochain_essai=f.horloge() + DELAI_RENVOI_S)
        if not ETAT["cfg"].synchrone:
            t = threading.Timer(DELAI_RENVOI_S + 1, tour_paperless)
            t.daemon = True
            t.start()
    else:
        _relancer_paperless()
    _noter("paperless", f"Renvoi voulu dans Paperless : {e['titre']}.", service="paperless",
           detail=f"Part dans {max(0, DELAI_RENVOI_S)} s ; « Annuler » le retire d'ici là.")
    return {"ok": True, "cle": e["cle"], "part_dans": max(0, DELAI_RENVOI_S)}


@app.post("/api/paperless/{cle}/annuler")
def paperless_annuler(cle: str):
    """0.31.2 : retire de la file un envoi qui n'est pas encore parti (« en file ») ; rien n'est créé dans Paperless."""
    f: PL.FileEnvois = ETAT["paperless_file"]
    e = f.element(cle)
    if not e:
        raise HTTPException(404, "Envoi inconnu.")
    if e.get("etat") != "attente":
        raise HTTPException(409, "Trop tard : cet envoi est déjà parti vers Paperless (le supprimer dans Paperless).")
    with _PAPERLESS_VERROU:                        # pas pendant un tour de la file
        if (f.element(cle) or {}).get("etat") != "attente":
            raise HTTPException(409, "Trop tard : cet envoi vient de partir vers Paperless.")
        f.abandonner(cle)
    _noter("paperless", f"Envoi vers Paperless annulé avant son départ : {e.get('titre') or cle}.", service="paperless")
    return {"ok": True}


@app.post("/api/paperless/{cle}/rechercher")
def paperless_rechercher(cle: str):
    """« À vérifier » : relance seulement la recherche du titre dans Paperless (rien n'est renvoyé)."""
    if not ETAT["paperless_file"].element(cle):
        raise HTTPException(404, "Envoi inconnu.")
    ETAT["paperless_file"].reprendre(cle)
    _relancer_paperless()
    return {"ok": True}


@app.get("/api/reglages")
def reglages():
    cfg: Config = ETAT["cfg"]
    j = _publication()
    return {"reglages": j, "journal": j,
            "champs": {k: {"libelle": v[0], "aide": v[1], "maxi": v[2]} for k, v in publication.CHAMPS.items()},
            "libelles": publication.LIBELLES,
            "lecture_seule": cfg.lecture_seule, "lecture_seule_origine": _origine_lecture_seule(), "version": __version__,
            # 0.29 : le rendu PDF quitte Connexion (pas un service extérieur)
            "rendu": {"polices": rendu.polices_presentes() and rendu_recidive.polices_presentes()}}


def _changer_reglages(corps, statut: int, geste: str) -> dict:
    """Contrôle, garde et applique les réglages des publications. Ils valent aussitôt pour les aperçus et les PDF ;
    un mot des hôtes déjà écrit dans un livret est gardé. `geste` : ancien nom de l'appelant, plus utilisé (le Journal
    écrit sa propre phrase)."""
    with _VERROU_REGLAGES:
        avant = _publication()
        try:
            j = publication.valider(corps, avant)
        except ValueError as ex:
            raise HTTPException(statut, str(ex))
        publication.enregistrer(ETAT["base"], j)
        ETAT["sources"].larousse_actif = j["larousse"]
    # 0.37.0 : une ligne annulable (« seulement si inchangé ») avec les clés changées et leurs valeurs d'avant et d'après
    changes = [k for k in j if j[k] != avant.get(k)]
    if changes:
        noms = ", ".join(publication.LIBELLES.get(k, k) for k in changes)
        _noter("reglage", f"Réglages des publications modifiés : {noms}.", "ecran",
               avant={k: avant.get(k) for k in changes}, apres={k: j[k] for k in changes}, annulable=True,
               maintenir=_annuler_efface(avant, j, changes))
    return j


@app.put("/api/reglages")
def enregistrer_reglages(corps=Body(...)):
    """Contrat de sauvegarde 1 : mauvais type ou valeur refusée → 400 avec le message."""
    return _changer_reglages(corps, 400, "le journal")


@app.put("/api/reglages/journal")
def enregistrer_journal(corps=Body(...)):
    """Ancienne adresse (0.3), gardée : même chose, refus en 422."""
    return _changer_reglages(corps, 422, "le journal")


# ================================================================ sauvegarde et restauration (contrat de sauvegarde 1)

@app.get("/externe/sauvegarde")
def externe_sauvegarde(request: Request):
    """Pour l'Anneau (collecte de nuit) : les réglages d'usage de Gazette et sa version, rien d'autre. Porte ouverte
    par le jeton commun seul (MAISON_JETON) ; jeton commun vide : porte fermée (404)."""
    acceptes = maison.jetons()
    if not acceptes:
        raise HTTPException(404, "Not Found")
    if not maison.jeton_valide(maison.jeton_propose(request.headers), acceptes):
        raise HTTPException(401, "Jeton manquant ou invalide.")
    return maison.sauvegarde(APPLI, __version__, _publication(), exclus=publication.EXCLUS)


class AnneauMuet(Exception):
    def __init__(self, statut: int, message: str):
        super().__init__(message)
        self.statut, self.message = statut, message


def _lire_sauvegarde(le: str = "") -> dict:
    """Chez l'Anneau ; dans les tests et la démo, ETAT["anneau_lire"] remplace la lecture réseau."""
    try:
        r = maison.lire_sauvegarde(APPLI, le, lire=ETAT.get("anneau_lire"))
    except Exception as ex:  # noqa: BLE001 — Anneau arrêté, réseau, jeton : un message, jamais une erreur de page
        if getattr(ex, "code", None) == 404:
            raise AnneauMuet(404, f"L'Anneau n'a pas de sauvegarde de Gazette{' du ' + le if le else ''}.")
        if getattr(ex, "code", None) in (401, 403):
            raise AnneauMuet(503, "L'Anneau refuse le jeton (MAISON_JETON différent ou vide).")
        raise AnneauMuet(503, f"Anneau injoignable ({ex.__class__.__name__}) : réessaie plus tard.")
    if not isinstance(r, dict):
        raise AnneauMuet(503, "Réponse de l'Anneau illisible.")
    return r


@app.exception_handler(AnneauMuet)
async def _anneau_muet(_: Request, exc: AnneauMuet):
    return JSONResponse({"detail": exc.message}, status_code=exc.statut)


def _jour(le) -> str:
    le = str(le or "").strip()
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", le):
        raise HTTPException(400, "Date de sauvegarde attendue au format AAAA-MM-JJ.")
    return le


def _sauves(le: str) -> dict:
    r = _lire_sauvegarde(le)
    sauves = r.get("reglages")
    if not isinstance(sauves, dict):
        raise AnneauMuet(404, f"L'Anneau n'a pas de réglages de Gazette du {le}.")
    return r


@app.get("/api/restaurer")
def restaurer_voir(le: str = ""):
    """Sans « le » : les dates des sauvegardes gardées par l'Anneau. Avec « le » : ce qui changerait."""
    if not le:
        dates = _lire_sauvegarde().get("dates") or []
        if not dates:
            raise AnneauMuet(404, "L'Anneau n'a encore aucune sauvegarde de Gazette.")
        return {"dates": [str(d) for d in dates]}
    le = _jour(le)
    r = _sauves(le)
    return {"le": le, "version": r.get("version", ""),
            "differences": maison.differences(_publication(), r["reglages"], publication.EXCLUS)}


@app.post("/api/restaurer")
def restaurer(corps: dict = Body(...)):
    """Remet les réglages d'une sauvegarde (réglages seulement : ni fiches ni livrets). Permis en lecture seule :
    rien ne sort de Gazette."""
    le = _jour(corps.get("le"))
    r = _sauves(le)
    diff = maison.differences(_publication(), r["reglages"], publication.EXCLUS)
    if not diff:
        return {"reglages": _publication(), "restaures": [], "message": "Rien à restaurer : les réglages sont déjà ceux-là."}
    with _VERROU_REGLAGES:
        avant = _publication()
        try:
            j = publication.valider({d["cle"]: d["sauve"] for d in diff}, avant)
        except ValueError as ex:
            raise HTTPException(422, f"Sauvegarde du {le} refusée : {ex}")
        publication.enregistrer(ETAT["base"], j)
        ETAT["sources"].larousse_actif = j["larousse"]
    changes = [k for k in j if j[k] != avant.get(k)]
    noms = ", ".join(publication.LIBELLES.get(d["cle"], d["cle"]) for d in diff)
    _noter("restauration", f"Réglages restaurés depuis la sauvegarde du {_dc(le)} : {noms}.", "ecran",
           avant={k: avant.get(k) for k in changes}, apres={k: j[k] for k in changes}, annulable=bool(changes),
           maintenir=_annuler_efface(avant, j, changes))
    return {"reglages": j, "restaures": [d["cle"] for d in diff]}


# ================================================================ Home Assistant

@app.post("/ha/sejour")
def ha_sejour(corps: dict = Body(...)):
    """Home Assistant annonce un séjour : {chambre, noms, du, jusqu_au}. Sans nom : la chambre est libre.
    Gazette retrouve le livret de chaque invité (elle n'en crée pas), lance la préparation d'un livret pas encore
    fait, et rend ce qui manque. Rien n'est écrit dans Home Assistant.
    0.33 : ancienne voie, fermée en service (410) — les séjours viennent de Registre (PUT /registre/sejours/{id}) ;
    GAZETTE_PORTE_HA_SEJOURS=oui la rouvre pour revenir en arrière."""
    if not ETAT["cfg"].porte_ha_sejours:
        raise HTTPException(410, "Gazette reçoit les séjours de Registre (0.33) : /ha/sejour est fermée "
                                 "(GAZETTE_PORTE_HA_SEJOURS=oui pour la rouvrir).")
    base: Base = ETAT["base"]
    chambre = str(corps.get("chambre", "")).strip()[:40]
    if not chambre:
        raise HTTPException(422, "Chambre manquante.")
    base.poser_reglage("ha_dernier_appel", maintenant())
    SERVICES.noter("home-assistant", *_essai_ha())         # 0.29 : la fiche Connexion le sait sans « Vérifier »
    noms = [" ".join(str(n).split()) for n in (corps.get("noms") or []) if str(n).strip()][:4]
    ids = _ids_de_ha(corps, noms)                           # 0.27 : identifiants de carnet envoyés par la carte
    avant = base.sejours_a_venir_de_chambre(chambre)        # 0.22.1 : pour repérer les séjours annulés
    sejours_avant = _sejours_de_chambre(chambre)            # 0.27 : séjours envoyés à carnet, pour retirer les annulés
    if not noms:
        base.retirer_sejours(chambre)
        annules = _apres_annulation(chambre, avant)
        _sejours_vers_carnet(chambre, sejours_avant)
        base.poser_reglage("ha_dernier_resume", f"{chambre} : libre")
        return {"chambre": chambre, "invites": [], "manquants": [], "a_relire": [], "anniversaires": [], "annules": annules}
    du, fin = _date(corps.get("du"), "date d'arrivée"), _date(corps.get("jusqu_au"), "date de départ")
    if fin < du or not date.today() - timedelta(days=60) <= fin <= date.today() + timedelta(days=400):
        raise HTTPException(422, "Dates de séjour impossibles.")
    sid = base.poser_sejour(chambre, du.isoformat(), fin.isoformat(), noms, ids)
    annules = _apres_annulation(chambre, avant)
    _sejours_vers_carnet(chambre, sejours_avant)
    suite = _suite_sejour(sid, du, fin)
    base.poser_reglage("ha_dernier_resume", f"{chambre} : {', '.join(noms)} ({du.isoformat()} → {fin.isoformat()})")
    return {"chambre": chambre, **suite, "annules": annules}


def _suite_sejour(sid: int, du: date, fin: date) -> dict:
    """Après qu'un séjour a été posé (HA ou Registre) : fiche créée d'après carnet pour un invité inconnu, Gazette (premier
    séjour) ou numéro de La Récidive (séjours suivants) de chaque invité mis en préparation. Rend ce qui manque."""
    base: Base = ETAT["base"]
    sejour = next(s for s in base.sejours(depuis="0000") if s["id"] == sid)
    # Invité sans fiche que carnet connaît (un seul contact, date complète) : la fiche est créée et le livret
    # préparé ; relecture et approbation restent à faire.
    crees = [n for n in (i["nom"] for i in sejour["invites"] if i["personne_id"] is None and not i["test"])
             if _fiche_depuis_carnet(n)]
    if crees:
        sejour = next(s for s in base.sejours(depuis="0000") if s["id"] == sid)
    invites, manquants, relire, annivs = [], [], [], []
    for i in sejour["invites"]:
        if i["test"]:              # 0.34 : séjour « test » : aucun journal, aucune préparation, aucune fiche
            invites.append({"nom": i["nom"], "fiche": i["personne_id"] is not None, "journal": None, "test": True,
                            "livret": None, "lien": "", "anniversaire": None})
            continue
        if i["personne_id"] is None:
            manquants.append(i["nom"])
            invites.append({"nom": i["nom"], "fiche": False, "livret": None, "lien": ""})
            continue
        p = base.personne(i["personne_id"])
        ed = _edition_du_sejour(p["id"], du.isoformat())
        if ed and ed["etat"] != "vide":                 # 0.9 : à partir du 2e séjour, La Récidive remplace la Gazette
            if ed["etat"] != "approuve":
                relire.append(i["nom"])
            invites.append({"nom": i["nom"], "fiche": True, "journal": "recidive", "numero": ed["numero_main"] or ed["numero"],
                            "livret": ed["etat"], "lien": _lien_edition(ed["id"]), "anniversaire": None})
            continue
        lv = base.livret(p["id"])
        if lv["etat"] == "a_preparer" and not lv["erreur"]:
            demander_preparation(p["id"])
            lv = base.livret(p["id"])
        cas = anniversaire.proche(date.fromisoformat(p["naissance"]), du, fin)
        if lv["etat"] in ("a_relire", "en_preparation", "a_preparer"):
            relire.append(i["nom"])
        if cas:
            annivs.append({"nom": i["nom"], **cas})
        invites.append({"nom": i["nom"], "fiche": True, "journal": "gazette", "livret": lv["etat"], "lien": _lien(p["id"]),
                        "anniversaire": cas})
    return {"invites": invites, "manquants": manquants, "a_relire": relire, "anniversaires": annivs,
            "depuis_carnet": crees}


# ================================================================ Registre (0.33, jeton commun)

ETATS_REGISTRE = ("reserve", "en_cours", "termine", "annule")


def _jeton_commun(request: Request) -> None:
    acceptes = maison.jetons()
    if not acceptes:
        raise HTTPException(404, "Not Found")
    if not maison.jeton_valide(maison.jeton_propose(request.headers), acceptes):
        raise HTTPException(401, "Jeton manquant ou invalide.")


@app.put("/registre/sejours/{rid}")
def registre_sejour(rid: str, request: Request, corps: dict = Body(...)):
    """Registre annonce un séjour (un lit) : {id, version, chambre, arrivee, depart (inclus), etat, invites:[{nom,
    personne_id}]}. Gazette range ensemble les lits d'une même chambre et d'une même arrivée (un séjour de Gazette,
    chaque invité gardant sa Gazette ou son numéro de La Récidive). Une version déjà reçue ne change rien ; un séjour
    annulé ou terminé ne se rouvre jamais. Annulation explicite : le séjour (ou l'invité) quitte Gazette, avec les
    mêmes règles qu'avant (La Récidive supprimée, fiche sans autre séjour supprimée). Réponse : la version reçue."""
    _jeton_commun(request)
    base: Base = ETAT["base"]
    rid = str(rid)[:40]
    try:
        version = int(corps.get("version"))
    except (TypeError, ValueError):
        raise HTTPException(422, "Version manquante.")
    etat = str(corps.get("etat") or "")
    chambre = str(corps.get("chambre") or "").strip()[:40]
    if etat not in ETATS_REGISTRE or not chambre:
        raise HTTPException(422, "État ou chambre manquant.")
    du, fin = _date(corps.get("arrivee"), "date d'arrivée"), _date(corps.get("depart"), "date de départ")
    if fin < du:
        raise HTTPException(422, "Dates de séjour impossibles.")
    invites = []
    for x in (corps.get("invites") or [])[:4]:
        nom = " ".join(str((x or {}).get("nom") or "").split())[:80]
        if nom:
            invites.append({"nom": nom, "personne_id": str((x or {}).get("personne_id") or "")[:20],
                            "immich_id": str((x or {}).get("immich_id") or "")[:80]})
    ancien = base.registre_sejour(rid)
    if ancien and version <= ancien["version"]:
        return {"version_recue": ancien["version"]}          # rejouée : acceptée sans effet
    repris, test = bool(corps.get("repris")), bool(corps.get("test"))
    if ancien and bool(ancien["repris"]) != repris:
        _noter("registre", "Registre a changé « repris » d'un séjour entre deux versions : la valeur de la première version est gardée.",
               service="registre", detail=f"Séjour Registre : {rid}")
        repris = bool(ancien["repris"])
    if ancien and ancien["etat"] in ("annule", "termine") and etat != ancien["etat"]:
        if not (repris and ancien["etat"] == "termine" and etat == "annule"):
            etat = ancien["etat"]                          # jamais rouvert
        # 0.34.1 : exception de Registre 0.7.1 (« N'a pas eu lieu » sur un séjour repris) : terminé → annulé accepté
    # 0.34.1 : annulé ou passé à « test » : les éditions de La Récidive pas approuvées de ce séjour partent (seule exception à
    # « aucun effet de bord » d'un séjour repris). Une version rejouée est sortie plus haut : sans effet.
    if etat == "annule" and not (ancien and ancien["etat"] == "annule"):
        _retirer_editions_registre(invites, du.isoformat(), rid, "annulé")
    elif test and not (ancien and ancien["test"]):
        _retirer_editions_registre(invites, du.isoformat(), rid, "test")
    if repris:
        # 0.34 : séjour repris des calendriers de HA : AUCUN effet de bord (ni fiche, ni journal, ni ménage, ni
        # numérotation). On range l'identifiant et on le relie aux journaux approuvés déjà connus.
        base.poser_registre(rid, version, chambre, du.isoformat(), fin.isoformat(), etat, invites, repris=True, test=test)
        reliees = _lier_invites(invites)
        base.poser_reglage("registre_dernier_appel", maintenant())
        base.poser_reglage("registre_dernier_resume", f"{chambre} : {', '.join(i['nom'] for i in invites)} "
                                                      f"({du.isoformat()} → {fin.isoformat()}, {etat}, repris)")
        return {"version_recue": version, "annules": [], "repris": True, "reliees": reliees}
    groupes = {(chambre, du.isoformat())}
    if ancien:
        groupes.add((ancien["chambre"], ancien["arrivee"]))
    avants = {ch: (base.sejours_a_venir_de_chambre(ch), _sejours_de_chambre(ch)) for ch, _ in groupes}
    base.poser_registre(rid, version, chambre, du.isoformat(), fin.isoformat(), etat, invites, repris=False, test=test)
    poses, pids = [], set()
    for ch, arrivee in sorted(groupes):
        membres = base.registre_groupe(ch, arrivee)
        if not membres:
            if base.retirer_sejour(ch, arrivee):
                _noter("sejour", f"Séjour du {_dc(arrivee)} ({ch}) annulé dans Registre.", service="registre")
            continue
        noms, ids = [], {}
        for m in membres:
            for inv in m["invites"]:
                if inv["nom"] not in noms:
                    noms.append(inv["nom"])
                    ids[inv["nom"]] = {"personne_id": inv["personne_id"], "immich_id": inv.get("immich_id", ""),
                                       "test": bool(m["test"])}
                else:                                      # le même invité sur deux lits : « test » seulement si les deux le sont
                    ids[inv["nom"]]["test"] = ids[inv["nom"]]["test"] and bool(m["test"])
        jusqu = max(m["depart"] for m in membres)
        poses.append((base.poser_sejour(ch, arrivee, jusqu, noms, ids, heuristique=False),
                      date.fromisoformat(arrivee), date.fromisoformat(jusqu)))
    annules = []
    for ch, (avant, sejours_avant) in avants.items():
        annules += _apres_annulation(ch, avant)
        _sejours_vers_carnet(ch, sejours_avant)
    for sid, a, f in poses:
        sej = next((x for x in base.sejours(depuis="0000") if x["id"] == sid), None)
        if sej:
            pids |= {i["personne_id"] for i in sej["invites"] if i["personne_id"]}
            _suite_sejour(sid, a, f)
    if test != bool(ancien["test"] if ancien else False):
        for pid in sorted(pids):                           # 0.34 : « test » (ou son inverse) : les numéros à venir se recalculent
            _rafraichir_numeros(pid)
    _lier_invites(invites)
    base.poser_reglage("registre_dernier_appel", maintenant())
    base.poser_reglage("registre_dernier_resume", f"{chambre} : {', '.join(i['nom'] for i in invites)} "
                                                  f"({du.isoformat()} → {fin.isoformat()}, {etat})")
    return {"version_recue": version, "annules": annules}


def _fiche_d_invite(inv: dict) -> dict | None:
    base: Base = ETAT["base"]
    p = None
    if inv.get("personne_id"):
        p = next((x for x in base.personnes() if (x.get("carnet_personne_id") or "") == inv["personne_id"]), None)
    return p or base.trouver(inv["nom"])


def _journal_d_invite(inv: dict, du: str, rid: str = "", repris: bool = False, test: bool = False) -> dict:
    """Lecture seule : le journal d'un invité pour ce séjour (Gazette du premier séjour ou numéro de La Récidive).
    0.34 : pour un séjour `repris` (ou `test`), jamais de Gazette « à venir » inventée : seulement un numéro de La
    Récidive de cette date, ou la Gazette approuvée reliée à ce séjour ; sinon aucun journal."""
    base: Base = ETAT["base"]
    p = _fiche_d_invite(inv)
    if not p:
        return {"nom": inv["nom"], "journal": None, "etat": "sans_fiche", "pdf": False}
    ed = base.recidive_de(p["id"], du)
    if ed and ed["etat"] != "vide":
        return {"nom": inv["nom"], "journal": "recidive", "numero": ed["numero_main"] or ed["numero"],
                "etat": ed["etat"], "pdf": ed["etat"] == "approuve", "_rid": ed["id"]}
    lv = base.livret(p["id"]) or {"etat": "a_preparer"}
    if repris or test:
        if repris and rid and lv["etat"] == "approuve" and lv.get("registre_id") == rid:
            return {"nom": inv["nom"], "journal": "gazette", "etat": "approuve", "pdf": True, "_pid": p["id"]}
        return {"nom": inv["nom"], "journal": None, "etat": "test" if test else "repris", "pdf": False}
    return {"nom": inv["nom"], "journal": "gazette", "etat": lv["etat"], "pdf": lv["etat"] == "approuve", "_pid": p["id"]}


def _jours(a: str, b: str) -> int:
    return abs((date.fromisoformat(a) - date.fromisoformat(b)).days)


def _registre_pour(regs: list[dict], arrivee: str, fin: str | None) -> dict | None:
    """Le séjour de Registre (départ inclus) qui porte ces dates : même arrivée ; départ égal à la fin connue, ou à un jour
    près (anciens séjours de HA, fin exclusive). Fin inconnue : l'arrivée seule. Plusieurs : départ exact d'abord."""
    candidats = [r for r in regs if r["arrivee"] == arrivee and (fin is None or _jours(r["depart"], fin) <= 1)]
    if not candidats:
        return None
    return sorted(candidats, key=lambda r: (fin is not None and r["depart"] != fin, r["id"]))[0]


def _lier_journaux(p: dict) -> int:
    """0.34 : relie les journaux APPROUVÉS de cette fiche (La Récidive de chaque séjour, la Gazette du premier séjour) à
    l'identifiant du séjour de Registre qui porte les mêmes dates. Ne crée rien, ne change aucun numéro."""
    base: Base = ETAT["base"]
    regs = base.registres_de_personne(p.get("carnet_personne_id") or "", p["nom"])
    if not regs:
        return 0
    sej = base.sejours_de(p["id"])
    fins = {s["du"]: s["jusqu_au"] for s in sej}
    faits = 0
    for ed in base.recidives(p["id"]):
        if ed["etat"] == "approuve" and not ed.get("registre_id") and (
                r := _registre_pour(regs, ed["sejour_du"], fins.get(ed["sejour_du"]))):
            base.lier_registre("recidive", ed["id"], r["id"])
            faits += 1
    lv = base.livret(p["id"])
    if lv and lv["etat"] == "approuve" and not lv.get("registre_id") and sej and (
            r := _registre_pour(regs, sej[0]["du"], sej[0]["jusqu_au"])):
        base.lier_registre("gazette", p["id"], r["id"])
        faits += 1
    return faits


def _lier_invites(invites: list[dict]) -> int:
    faits = 0
    for inv in invites:
        p = _fiche_d_invite(inv)
        if p:
            faits += _lier_journaux(p)
    return faits


@app.get("/registre/sejours/{rid}/journal")
def registre_journal(rid: str, request: Request):
    """Pour la fiche d'un séjour dans Registre : l'état du journal de chaque invité (Gazette ou La Récidive) et s'il y a
    un PDF approuvé à relayer. Lecture seule."""
    _jeton_commun(request)
    s = ETAT["base"].registre_sejour(str(rid)[:40])
    if not s:
        raise HTTPException(404, "Séjour inconnu de Gazette.")
    return {"invites": [{k: v for k, v in _journal_d_invite(i, s["arrivee"], s["id"], bool(s["repris"]), bool(s["test"])).items()
                         if not k.startswith("_")} for i in s["invites"]]}


@app.get("/registre/sejours/{rid}/journal/{rang}.pdf")
def registre_journal_pdf(rid: str, rang: int, request: Request):
    """Le PDF approuvé (mode lecture) du journal du rang-ième invité, que Registre relaie aux hôtes. Rien si pas approuvé."""
    _jeton_commun(request)
    s = ETAT["base"].registre_sejour(str(rid)[:40])
    if not s or not 0 <= rang < len(s["invites"]):
        raise HTTPException(404, "Séjour ou invité inconnu de Gazette.")
    j = _journal_d_invite(s["invites"][rang], s["arrivee"], s["id"], bool(s["repris"]), bool(s["test"]))
    if not j["pdf"]:
        raise HTTPException(404, "Pas de journal approuvé pour cet invité.")
    return pdf_edition(j["_rid"], "lecture") if j["journal"] == "recidive" else telecharger(j["_pid"], "lecture")


@app.get("/registre/personnes/{personne_id}/prochain")
def registre_prochain(personne_id: str, request: Request):
    """0.34 : le prochain journal de la personne de carnet : {journal: gazette|recidive, numero: int|null, force}."""
    _jeton_commun(request)
    return _prochain_de(str(personne_id)[:40])


@app.put("/registre/personnes/{personne_id}/prochain")
def registre_prochain_choisir(personne_id: str, request: Request, corps: dict = Body(...)):
    """0.34 : {"journal": "gazette"} | {"journal": "recidive", "numero": 2..99} | {"journal": null} (retire le choix).
    Le choix est gardé jusqu'à la prochaine parution approuvée de cette personne, puis retiré ; le compte repart du
    numéro paru. 422 hors bornes ; 409 pour « gazette » si sa Gazette est déjà approuvée. Même réponse que le GET."""
    _jeton_commun(request)
    base: Base = ETAT["base"]
    cid = str(personne_id)[:40]
    if not isinstance(corps, dict) or "journal" not in corps:
        raise HTTPException(422, "Corps attendu : {\"journal\": \"gazette\" | \"recidive\" | null, \"numero\": 2..99}.")
    journal_, numero = corps["journal"], corps.get("numero")
    if journal_ not in (None, "gazette", "recidive"):
        raise HTTPException(422, "journal : « gazette », « recidive » ou null.")
    if journal_ == "recidive":
        if isinstance(numero, bool) or not isinstance(numero, int) or not 2 <= numero <= 99:
            raise HTTPException(422, "Numéro de La Récidive : un entier de 2 à 99.")
    else:
        numero = None
    # Seulement une fiche liée par l'identifiant carnet exact : jamais d'écriture sur une fiche trouvée par le nom
    # (homonymes). Sans fiche liée, le choix attend dans prochain_choisi (clé = identifiant carnet).
    p = next((x for x in base.personnes() if (x.get("carnet_personne_id") or "") == cid), None)
    if journal_ == "gazette" and p and (base.livret(p["id"]) or {}).get("etat") == "approuve":
        raise HTTPException(409, "La Gazette de cette personne est déjà approuvée : on ne peut pas choisir « Gazette » "
                                 "comme prochain journal. Choisis un numéro de La Récidive (2 à 99) ou retire le choix.")
    base.poser_choix(cid, journal_, numero)
    _noter("numero", "Prochaine publication de " + (p["nom"] if p else "la personne choisie") + " : "
           + ("choix retiré." if journal_ is None else "la Gazette." if journal_ == "gazette" else f"La Récidive N° {numero}."),
           "externe", service="registre")
    if p:
        _rafraichir_numeros(p["id"])
    return _prochain_de(cid)


def _journaux_approuves(p: dict) -> list[dict]:
    base: Base = ETAT["base"]
    res = []
    lv = base.livret(p["id"])
    if lv and lv["etat"] == "approuve":
        res.append({"cle": f"gazette-{p['id']}", "journal": "gazette", "numero": None, "sejour_id": lv.get("registre_id") or "",
                    "approuve_le": lv.get("approuve_le", ""), "pdf": f"/registre/journaux/gazette-{p['id']}.pdf"})
    for ed in base.recidives(p["id"]):
        if ed["etat"] == "approuve":
            res.append({"cle": f"recidive-{ed['id']}", "journal": "recidive", "numero": ed["numero_main"] or ed["numero"],
                        "sejour_id": ed.get("registre_id") or "", "approuve_le": ed.get("approuve_le", ""),
                        "pdf": f"/registre/journaux/recidive-{ed['id']}.pdf"})
    return sorted(res, key=lambda x: (x["approuve_le"], x["cle"]))


@app.get("/registre/personnes/{personne_id}/journaux")
def registre_journaux(personne_id: str, request: Request):
    """0.34 : les journaux approuvés de la personne de carnet (Gazette, La Récidive), PDF relayés par Registre. Personne
    inconnue de Gazette : liste vide."""
    _jeton_commun(request)
    p = _fiche_de_carnet(str(personne_id)[:40])
    return _journaux_approuves(p) if p else []


@app.get("/registre/journaux/{cle}.pdf")
def registre_journal_cle_pdf(cle: str, request: Request):
    """0.34 : le PDF approuvé (mode lecture) d'un journal de `…/journaux`. 404 s'il n'est pas approuvé ou si la clé est inconnue."""
    _jeton_commun(request)
    m = re.fullmatch(r"(gazette|recidive)-(\d+)", cle)
    base: Base = ETAT["base"]
    if not m:
        raise HTTPException(404, "Journal inconnu.")
    ident = int(m.group(2))
    if m.group(1) == "gazette":
        p, lv = base.personne(ident), base.livret(ident)
        if not p or p.get("essai_de") or not lv or lv["etat"] != "approuve":
            raise HTTPException(404, "Pas de journal approuvé.")
        return telecharger(ident, "lecture")
    ed = base.recidive(ident)
    if not ed or ed.get("essai") or ed["etat"] != "approuve":
        raise HTTPException(404, "Pas de journal approuvé.")
    return pdf_edition(ident, "lecture")


def _apres_annulation(chambre: str, avant: set[tuple[int, str]]) -> list[str]:
    """0.22.1 : un séjour pas encore commencé a disparu de Home Assistant (séjour annulé, chambre libérée avant
    l'arrivée, invité retiré, dates changées). Choix du propriétaire : son numéro de La Récidive est supprimé, même
    approuvé ; si l'invité n'a plus aucun séjour, sa fiche et sa Gazette sont supprimées (0.31.4, choix du propriétaire :
    avant, la Gazette repartait à zéro et la fiche restait, « à préparer », sans jamais être refaite) ; une Gazette
    approuvée, un numéro de La Récidive restant ou des séjours d'avant Gazette gardent la fiche. Un séjour
    raccourci (même arrivée) n'est pas un séjour disparu. Des dates seulement déplacées : le numéro suit le séjour. Un séjour commencé ou fini n'est jamais
    touché (la chambre libérée au départ garde tout). Copie de la base avant toute suppression."""
    base: Base = ETAT["base"]
    apres = base.sejours_a_venir_de_chambre(chambre)
    disparus = sorted(avant - apres)
    if not disparus:
        return []
    nouveaux = {}
    for pid, du in apres - avant:
        nouveaux.setdefault(pid, []).append(du)
    copie_faite, annules = False, []
    for pid, du in disparus:
        p = base.personne(pid)
        if not p:
            continue
        if nouveaux.get(pid):                              # mêmes invités, autres dates : le numéro suit
            base.deplacer_recidive(pid, du, sorted(nouveaux[pid])[0])
            _noter("sejour", f"Séjour du {_dc(du)} ({chambre}) déplacé au {_dc(sorted(nouveaux[pid])[0])} pour {_nom(pid)}.")
            continue
        if not copie_faite:
            base.copie(ETAT["cfg"].data / "sauvegardes", f"gazette-{maintenant()[:19].replace(':', '-')}-avant-annulation.db")
            copie_faite = True
        if base.supprimer_recidive_du_sejour(pid, du):
            _noter("recidive", f"Séjour du {_dc(du)} annulé ({chambre}) : numéro de La Récidive de {_nom(pid)} supprimé.")
        _menage_sans_sejour(p, du, chambre)
        annules.append(f"{p['nom']} ({du})")
    return annules


def _menage_sans_sejour(p: dict, du: str, chambre: str) -> None:
    """Plus aucun séjour pour cette personne (séjour annulé ou retiré) : Gazette approuvée gardée ; sinon fiche gardée si
    elle a un numéro de La Récidive ou des séjours d'avant Gazette (Gazette remise à zéro) ; sinon fiche et Gazette
    supprimées. Jamais une fiche qui porte un journal approuvé (Gazette ou La Récidive)."""
    base: Base = ETAT["base"]
    pid = p["id"]
    if base.sejours_de(pid):
        return
    lv = base.livret(pid)
    if lv and lv["etat"] == "approuve":
        _noter("livret", f"Séjour du {_dc(du)} annulé ({chambre}) : Gazette approuvée de {p['nom']} gardée.")
    elif base.recidives(pid) or (p.get("sejours_avant") or 0):
        base.remettre_livret(pid)
        _noter("livret", f"Séjour du {_dc(du)} annulé ({chambre}) : Gazette de {p['nom']} remise à zéro (fiche gardée).")
    else:                                          # 0.31.4 : plus aucun séjour : la fiche part avec sa Gazette
        base.supprimer_personne(pid)
        _noter("fiche", f"Séjour du {_dc(du)} annulé ({chambre}) : fiche et Gazette de {p['nom']} supprimées.")


def _menage_remises_a_zero() -> list[str]:
    """0.31.4 : au démarrage, les fiches laissées « à préparer » par une annulation d'avant la 0.31.4 (Gazette remise
    à zéro, aucun séjour, rien d'autre) sont supprimées, comme à l'annulation désormais. Copie de la base avant."""
    base: Base = ETAT["base"]
    pids = base.fiches_remises_a_zero()
    if not pids:
        return []
    base.copie(ETAT["cfg"].data / "sauvegardes", f"gazette-{maintenant()[:19].replace(':', '-')}-avant-menage-fiches.db")
    faits = []
    for pid in pids:
        p = base.personne(pid) or {"nom": "?"}
        base.supprimer_personne(pid)
        _noter("fiche", f"Séjour annulé avant la 0.31.4 : fiche et Gazette de {p['nom']} supprimées au démarrage.")
        faits.append(p["nom"])
    return faits


def _menage_orphelines() -> list[str]:
    """0.24 : au démarrage, les numéros de La Récidive d'un séjour pas encore commencé que plus aucun séjour ne porte
    (séjour annulé avant la 0.22.1) sont supprimés, comme à l'annulation (choix du propriétaire : même approuvés). Copie
    de la base avant. Les Gazettes ne sont pas touchées ici (une fiche sans séjour peut être voulue)."""
    base: Base = ETAT["base"]
    orphelines = base.recidives_orphelines()
    if not orphelines:
        return []
    base.copie(ETAT["cfg"].data / "sauvegardes", f"gazette-{maintenant()[:19].replace(':', '-')}-avant-menage.db")
    faits = []
    for ed in orphelines:
        p = base.personne(ed["personne_id"]) or {"nom": "?"}
        base.supprimer_recidive(ed["id"])
        _noter("recidive", f"Séjour du {_dc(ed['sejour_du'])} disparu (annulé avant la 0.22.1) : numéro de La Récidive de {p['nom']} supprimé au démarrage.")
        faits.append(f"{p['nom']} ({ed['sejour_du']})")
    return faits


@app.delete("/api/sejours/{sid}")
def annuler_sejour(sid: int):
    """0.24 : bouton « Séjour annulé » de Livrets, quand Home Assistant n'a pas retiré le séjour. Même ménage que
    l'annulation par Home Assistant (_apres_annulation). Un séjour commencé ne se retire pas d'ici. Si la réservation
    existe encore dans Home Assistant, il la renverra à son prochain appel (09:05, 18:00)."""
    base: Base = ETAT["base"]
    s = base.sejour(sid)
    if not s:
        raise HTTPException(404, "Séjour introuvable.")
    if s["du"] < date.today().isoformat():           # 0.24.1 : le jour d'arrivée, encore annulable
        raise HTTPException(409, "Ce séjour a commencé : il ne s'annule pas d'ici.")
    avant = base.sejours_a_venir_de_chambre(s["chambre"])
    sejours_avant = _sejours_de_chambre(s["chambre"])
    base.supprimer_sejour(sid)
    _noter("sejour", f"Séjour du {_dc(s['du'])} ({s['chambre']}) annulé à la main.")
    annules = _apres_annulation(s["chambre"], avant)
    _sejours_vers_carnet(s["chambre"], sejours_avant)
    return {"annules": annules}


# ================================================================ 0.27 : envois vers carnet 3.1 (adresse commune)
#
# Décision du propriétaire du 19/11/2026 (dossier « coffre Contacts » v2) : Gazette envoie à carnet ses séjours, ses
# Gazettes et le nombre de photos « scandale » de chaque personne ; carnet les range dans la fiche et le coffre
# Contacts. Une personne part avec l'identifiant de carnet (reçu de la carte de réservation de HA, ou trouvé par le
# nom), sa personne d'Immich et son nom ; carnet décide (inconnue : À traiter dans carnet). Un envoi raté (carnet
# arrêté, ancienne version) est gardé et réessayé toutes les 10 minutes. Rien ne part en lecture seule.

SCANDALES_DUREE = 6 * 3600        # secondes entre deux comptes des photos « scandale »
BOUCLE_PAUSE = 600                # secondes entre deux tours de la boucle (renvois, comptes)


def _ids_de_ha(corps: dict, noms: list[str]) -> dict:
    """{nom: {personne_id, immich_id}} d'après `personnes` (carte de réservation 2.4) ; absent : {}."""
    res = {}
    for x in corps.get("personnes") or []:
        if not isinstance(x, dict):
            continue
        nom = " ".join(str(x.get("nom") or "").split())
        if nom in noms:
            pid = str(x.get("personne_id") or "")
            res[nom] = {"personne_id": pid if re.fullmatch(r"p-[0-9a-f]{10}", pid) else "",
                        "immich_id": str(x.get("immich_id") or "")[:80]}
    return res


def _slug(texte: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", cle_nom(texte)).strip("-") or "chambre"


def _lien_absolu(lien: str) -> str:
    """carnet n'accepte qu'une adresse http(s) : un lien relatif (adresse de Gazette inconnue) n'est pas envoyé."""
    return lien if lien.startswith(("http://", "https://")) else ""


def _sejours_de_chambre(chambre: str) -> dict[str, dict]:
    """clé d'événement → séjour, pour une chambre (tous les séjours connus)."""
    return {f"sejour-{s['du']}-{_slug(s['chambre'])}": s for s in ETAT["base"].sejours(depuis="0000")
            if s["chambre"] == chambre}


def _personne_pour_carnet(nom: str, pid: int | None, carnet_id: str = "", immich_id: str = "") -> dict:
    """Ce qui part à carnet pour une personne : identifiant maison, personne d'Immich, nom."""
    x = {"nom": nom}
    p = ETAT["base"].personne(pid) if pid else None
    contact = _contact(p) if p else {}
    if not contact and not carnet_id:
        trouves = ETAT["carnet"].chercher(nom) if ETAT["carnet"].actif else []
        contact = trouves[0] if len(trouves) == 1 else {}
    if cid := carnet_id or (p or {}).get("carnet_personne_id") or contact.get("personne_id"):
        x["personne_id"] = cid
    if imm := immich_id or contact.get("immich_id"):
        x["immich_id"] = imm
    return x


def _corps_sejour(s: dict) -> dict:
    chambre, du, fin = s["chambre"], s["du"], s["jusqu_au"]
    nuits = (date.fromisoformat(fin) - date.fromisoformat(du)).days
    return {"type": "sejour", "date": du, "titre": f"Séjour — {chambre}",
            "resume": f"Du {du[8:10]}/{du[5:7]}/{du[:4]} au {fin[8:10]}/{fin[5:7]}/{fin[:4]}"
                      + (f" ({nuits} nuit{'s' if nuits > 1 else ''})" if nuits > 0 else ""),
            "lien": _lien_absolu(f"{_adresse()}/#/livrets" if _adresse() else ""),
            "personnes": [{**_personne_pour_carnet(i["nom"], i["personne_id"], i.get("carnet_id") or "",
                                                   i.get("immich_id") or ""), "role": "invité"} for i in s["invites"]]}


def _vers_carnet(methode: str, chemin: str, corps: dict | None, quoi: str) -> str:
    """Envoie à carnet ; gardé pour un nouvel essai si carnet ne répond pas. Rend une phrase pour l'écran."""
    base: Base = ETAT["base"]
    if ETAT["cfg"].lecture_seule or not ETAT["carnet"].actif:
        return "pas envoyé à carnet (lecture seule ou carnet pas réglé)"
    texte = json.dumps(corps, ensure_ascii=False) if corps is not None else ""
    try:
        statut, rep = ETAT["carnet"].envoyer(methode, chemin, corps)
    except Exception as ex:  # noqa: BLE001 — carnet arrêté, réseau : nouvel essai plus tard
        base.garder_envoi(methode, chemin, texte, quoi, str(ex).splitlines()[0][:200] or type(ex).__name__)
        return "carnet injoignable : envoi gardé, nouvel essai dans 10 minutes"
    if statut in (404, 405) and not rep.get("detail", "").startswith(("Personne", "Événement")):
        base.garder_envoi(methode, chemin, texte, quoi, "carnet trop ancien (3.1 nécessaire)")
        return "carnet trop ancien (3.1 nécessaire) : envoi gardé"
    if statut >= 500 or statut == 401:
        base.garder_envoi(methode, chemin, texte, quoi, f"carnet a répondu {statut}")
        return f"carnet a répondu {statut} : envoi gardé"
    base.envoi_fait(methode, chemin)
    if statut < 400:
        base.poser_reglage("carnet_derniere_ecriture", datetime.now().astimezone().isoformat(timespec="seconds"))  # 0.29
    if statut >= 400:
        _noter("erreur", f"carnet a refusé l'envoi de {quoi}.", service="carnet", detail=str(rep.get("detail", statut)))
        return f"refusé par carnet ({rep.get('detail', statut)})"
    a_rattacher = rep.get("a_rattacher") or []
    _noter("carnet", f"Envoyé à carnet : {quoi}.", service="carnet")
    return "envoyé à carnet" + (f" ({len(a_rattacher)} personne(s) à rattacher dans carnet)" if a_rattacher else "")


def _sejours_vers_carnet(chambre: str, avant: dict[str, dict]) -> None:
    """Après une annonce de HA ou une annulation : chaque séjour de la chambre part à carnet, les disparus sont retirés."""
    apres = _sejours_de_chambre(chambre)
    for cle, s in apres.items():
        if s["invites"] and (cle not in avant or avant[cle] != s):
            _vers_carnet("PUT", f"/evenements/gazette/{cle}", _corps_sejour(s), f"le séjour {s['du']} ({chambre})")
    for cle in avant.keys() - apres.keys():
        _vers_carnet("DELETE", f"/evenements/gazette/{cle}", None, f"le séjour annulé {cle}")


def _gazette_vers_carnet(p: dict) -> str:
    """À l'approbation d'une Gazette : le numéro part dans « Journaux parus » de carnet (comme La Récidive)."""
    if p.get("essai_de"):
        return ""
    contact = _contact(p)
    ident = p.get("carnet_personne_id") or contact.get("personne_id")
    if not ident:
        return "pas envoyé à carnet : carnet ne trouve pas cette personne"
    if ETAT["cfg"].lecture_seule:
        return "pas envoyé à carnet : lecture seule"
    sejours = ETAT["base"].sejours_de(p["id"])
    le = sejours[0]["du"] if sejours else date.today().isoformat()
    corps = {"journal": "gazette", "le": le, "titre": f"La Gazette de {_prenom(p)}", "lien": _lien_absolu(_lien(p["id"])),
             "evenement": "premier séjour" if sejours else ""}
    try:
        ETAT["carnet"].ecrire_paru(ident, f"gazette-{le}", corps)
    except Exception as ex:  # noqa: BLE001
        message = f"pas envoyé à carnet ({str(ex).splitlines()[0][:120]})"
        _noter("erreur", f"La Gazette de {p['nom']} n'est pas partie dans carnet.", service="carnet", detail=message)
        return message
    _noter("carnet", f"La Gazette de {p['nom']} rangée dans carnet (Journaux parus).", service="carnet")
    return "rangé sur la fiche de carnet"


def compter_scandales(forcer: bool = False) -> dict:
    """Compte les photos taguées « scandale » de chaque fiche liée à Immich (au plus toutes les 6 heures), garde le
    résultat (À traiter) et l'envoie à carnet (`/compteurs/gazette/photos_scandale`, liste complète)."""
    base: Base = ETAT["base"]
    garde = json.loads(base.reglage("scandales_compte") or "{}")
    if not forcer and garde.get("le") and (datetime.now() - datetime.fromisoformat(garde["le"])).total_seconds() < SCANDALES_DUREE:
        return garde
    immich: Immich = ETAT["immich"]
    if not immich.actif:
        return garde
    comptes, envoi = {}, []
    try:
        tag_absent = immich.tag_scandale() is None
        for p in base.personnes():
            contact = _contact(p)
            imm = contact.get("immich_id") or ""
            if not imm:
                continue
            n = 0 if tag_absent else len(immich.scandales(imm) or [])
            comptes[str(p["id"])] = {"nom": p["nom"], "n": n}
            envoi.append({**_personne_pour_carnet(p["nom"], p["id"]), "valeur": n})
    except Exception as ex:  # noqa: BLE001 — Immich arrêté : on garde l'ancien compte
        _noter("erreur", "Le compte des photos « scandale » a échoué : Immich n'a pas répondu.", service="immich",
               detail=str(ex).splitlines()[0][:200] if str(ex) else type(ex).__name__)
        return garde
    garde = {"le": maintenant(), "tag_absent": tag_absent, "personnes": comptes}
    base.poser_reglage("scandales_compte", json.dumps(garde, ensure_ascii=False))
    if envoi:
        _vers_carnet("PUT", "/compteurs/gazette/photos_scandale", {"personnes": envoi, "complet": True}, "les photos scandale")
    return garde


def _sans_scandale() -> list[dict]:
    """Personnes sans aucune photo « scandale » dans Immich (d'après le dernier compte), sauf celles ignorées."""
    base: Base = ETAT["base"]
    garde = json.loads(base.reglage("scandales_compte") or "{}")
    ign = base.ignores("sans_scandale")
    return [{"id": int(pid), "nom": x["nom"], "cle": pid, "tag_absent": bool(garde.get("tag_absent"))}
            for pid, x in sorted((garde.get("personnes") or {}).items(), key=lambda kv: kv[1]["nom"].casefold())
            if x["n"] == 0 and pid not in ign and base.personne(int(pid))]


def renvoyer_a_carnet() -> dict:
    """Nouvel essai des envois gardés (les plus anciens d'abord)."""
    faits, restes = 0, 0
    for e in ETAT["base"].envois_en_attente():
        corps = json.loads(e["corps"]) if e["corps"] else None
        message = _vers_carnet(e["methode"], e["chemin"], corps, e["quoi"])
        if message.startswith(("envoyé", "refusé")):
            faits += 1
        else:
            restes += 1
    return {"faits": faits, "restes": restes}


async def _boucle_carnet() -> None:
    while True:
        await asyncio.sleep(BOUCLE_PAUSE)
        try:
            await asyncio.to_thread(renvoyer_a_carnet)
            await asyncio.to_thread(compter_scandales)
            await asyncio.to_thread(relire_douze_points, True)       # 0.28 : soirées Eurovision clôturées
            await asyncio.to_thread(tour_paperless)                  # 0.30 : numéros à ranger dans Paperless
        except Exception as ex:  # noqa: BLE001 — la boucle ne s'arrête jamais
            log.warning("Envois vers carnet : %s", ex)


@app.post("/api/carnet/envoyer-tout")
def envoyer_tout_a_carnet():
    """Réglages › « Tout envoyer à carnet » : tous les séjours connus, les Gazettes et Récidives approuvées, les photos
    scandale (reprise de l'historique, ou après une panne de carnet)."""
    exiger_ecriture("carnet")
    base: Base = ETAT["base"]
    sejours = 0
    for s in base.sejours(depuis="0000"):
        if s["invites"]:
            _vers_carnet("PUT", f"/evenements/gazette/sejour-{s['du']}-{_slug(s['chambre'])}", _corps_sejour(s),
                         f"le séjour {s['du']} ({s['chambre']})")
            sejours += 1
    gazettes = recidives = 0
    for p in base.personnes():
        if (base.livret(p["id"]) or {}).get("etat") == "approuve" and _gazette_vers_carnet(p).startswith("rangé"):
            gazettes += 1
    for ed in base.recidives():
        p = base.personne(ed["personne_id"])
        if p and ed["etat"] == "approuve" and not ed.get("essai") and _envoyer_a_carnet(p, ed).startswith("rangé"):
            recidives += 1
    compter_scandales(forcer=True)
    return {"sejours": sejours, "gazettes": gazettes, "recidives": recidives,
            "en_attente": len(base.envois_en_attente())}


@app.get("/api/carnet/envois")
def envois_carnet():
    return {"en_attente": ETAT["base"].envois_en_attente()}


def _fiche_depuis_carnet(nom: str) -> int | None:
    """Crée la fiche d'un invité d'après carnet (contact unique, date complète) et lance la préparation."""
    base: Base = ETAT["base"]
    if base.trouver(nom):
        return None
    c = ETAT["carnet"].date_sure([nom])
    if not c:
        return None
    nom_fiche = " ".join((c.get("nom_carnet") or c.get("nom") or nom).split())[:80]
    alias = []
    for autre in (nom, c.get("nom", "")):
        if autre and cle_nom(autre) != cle_nom(nom_fiche) and cle_nom(autre) not in map(cle_nom, alias):
            alias.append(" ".join(autre.split())[:80])
    prenom = " ".join((c.get("prenom") or nom_fiche.split(" ")[0]).split())[:40]
    pid = base.creer_personne(nom_fiche, prenom, c["naissance"], "France", alias)
    _noter("fiche", f"Fiche de {nom_fiche} créée d'après carnet.", service="carnet")
    demander_preparation(pid)
    return pid


@app.get("/ha/etat")
def ha_etat():
    """Pour le capteur de Home Assistant : ce qui attend un geste des hôtes, en phrases courtes."""
    t = a_traiter()
    lignes = [f"{f['nom']} ({f['chambre']}, {f['du']}) : pas de fiche dans Gazette" for f in t["fiches"]]
    lignes += [f"{r['nom']} : livret à relire" for r in t["relire"] if r["attendu"]]
    lignes += [f"{r['nom']} : La Récidive N° {r['numero']} à relire" for r in t["recidives"] if r["attendu"]]
    lignes += [f"{a['nom']} : anniversaire {a['libelle']} ({a['anniversaire']})" for a in t["anniversaires"]]
    lignes += [f"{_titre_euro()} {n['numero']} à relire" for n in t["eurovisions"]]       # 0.28
    return {"a_traiter": len(lignes), "fiches_manquantes": len(t["fiches"]),
            "a_relire": sum(1 for r in t["relire"] if r["attendu"]) + sum(1 for r in t["recidives"] if r["attendu"]),
            "anniversaires": len(t["anniversaires"]),
            "liste": lignes, "adresse": _adresse()}


# ================================================================ 0.28 : « Good Evening Europe! » (édition spéciale Eurovision)
#
# Dossier du 20/11/2026 (§ 8, 9 et 10 priment) : un numéro par soirée Douze points clôturée, le même pour tous ; A5 de
# 4 pages comme la Gazette. Gazette relit `/externe/soirees` de Douze points à l'ouverture d'« À traiter » et toutes les
# 10 minutes : une soirée nouvelle → un brouillon à relire ; une nouvelle version (reclôture) d'un numéro pas encore
# approuvé → le brouillon la prend ; d'un numéro approuvé → tuile « Nouvelle version du résultat » (le numéro paru ne
# change jamais seul ; la version lue est gardée). Tous les calculs viennent de Douze points. Commentaires tirés au
# hasard, sans IA. À l'approbation (pas pour un essai) : parution notée dans carnet pour chaque invité qui a un
# identifiant de carnet (file `envois_carnet`, clé `eurovision-<soirée>`).

DOUZE_PAUSE = 30                   # secondes : « À traiter » ne relit pas Douze points plus souvent


def _euro_actif() -> bool:
    return bool(_publication().get("eurovision", True))


def _dossier_euro(sid: int, version: int):
    return ETAT["cfg"].data / "eurovision" / str(int(sid)) / str(int(version))


def _garder_images_euro(j: dict) -> None:
    """Copie locale des images figées du journal (logo, bannière, poster, apéro) et aperçus Immich (apéro, duos)."""
    s = j.get("soiree") or {}
    dossier = _dossier_euro(s.get("id", 0), j.get("version", 0))
    dossier.mkdir(parents=True, exist_ok=True)
    for sorte, chemin in (j.get("images") or {}).items():
        f = dossier / f"{sorte}.img"
        if chemin and sorte in DP.IMAGES and not f.is_file():
            octets = ETAT["douze"].image(str(chemin))
            if octets:
                f.write_bytes(octets)
    immich: Immich = ETAT["immich"]
    if immich.actif:
        if j.get("apero_immich_id"):
            immich.apercu(str(j["apero_immich_id"]))
        for d in j.get("duos") or []:
            for ph in d.get("photos") or []:
                if ph.get("immich_id"):
                    immich.apercu(str(ph["immich_id"]))


def _images_euro(n: dict) -> dict[str, bytes | None]:
    """Les octets des images de ce numéro (sans appel réseau : copies gardées)."""
    j = n["journal"]
    s = j.get("soiree") or {}
    dossier = _dossier_euro(s.get("id", 0), j.get("version", 0))
    res = {}
    for sorte in DP.IMAGES:
        f = dossier / f"{sorte}.img"
        res[sorte] = f.read_bytes() if f.is_file() else None
    if not res.get("apero") and j.get("apero_immich_id"):
        res["apero"] = ETAT["immich"].gardee(str(j["apero_immich_id"]))
    return res


def _duo_dispo(immich_id: str) -> bool:
    return bool(ETAT["immich"].gardee(immich_id))


def _champs_journal_euro(j: dict, ancien: dict | None = None) -> dict:
    """Les champs d'un numéro tirés d'un journal ; `ancien` : choix de la relecture gardés (images, duos, commentaires)."""
    possibles = {c["cle"] for c in EV.commentaires_possibles(j)}
    if ancien:
        gardes = [k for k in ancien.get("commentaires") or [] if k in possibles]
        refuses = [k for k in ancien.get("refuses") or [] if k in possibles]
        n = max(len(ancien.get("commentaires") or []), 2)
        comms = EV.tirer(j, gardes, refuses, n=min(n, 3)) if len(gardes) < min(n, 3) else gardes
        champs = {"journal": j, "version": int(j.get("version") or 0), "commentaires": comms, "refuses": refuses,
                  "duos": EV.accorder_duos(j, ancien.get("duos") or [], _duo_dispo), "erreur": ""}
        # 0.38 : les textes réécrits citent les scores : des faits corrigés remettent les textes calculés
        if TE.faits(ancien.get("journal") or {}) != TE.faits(j):
            champs.update(textes={}, propositions={})
        return champs
    return {"journal": j, "version": int(j.get("version") or 0), "commentaires": EV.tirer(j),
            "duos": EV.duos_defaut(j, _duo_dispo), "images": {s: True for s in EV.images_presentes(j)}, "erreur": ""}


def _textes_remis(ancien: dict, champs: dict) -> str:
    """0.38 : la fin de la phrase du Journal quand une nouvelle version efface des textes réécrits."""
    return " ; textes réécrits remis au texte calculé" if ancien.get("textes") and champs.get("textes") == {} else ""


def relire_douze_points(forcer: bool = False) -> dict:
    """Relit les soirées clôturées de Douze points et tient les numéros à jour. Jamais une erreur (message gardé)."""
    douze: DP.DouzePoints = ETAT["douze"]
    if not douze.actif or not _euro_actif():
        return {"nouveaux": 0, "mis_a_jour": 0}
    if not forcer and not ETAT["cfg"].synchrone and time.monotonic() - ETAT.get("douze_lu", 0) < DOUZE_PAUSE:
        return {"nouveaux": 0, "mis_a_jour": 0}
    ETAT["douze_lu"] = time.monotonic()
    base: Base = ETAT["base"]
    nouveaux = maj = 0
    try:
        soirees = douze.soirees()
    except RuntimeError:
        return {"nouveaux": 0, "mis_a_jour": 0, "erreur": douze.erreur}
    for s in soirees:
        n = base.eurovision_de(s["id"])
        try:
            if not n:
                j = douze.journal(s["id"], s["version"])
                _garder_images_euro(j)
                base.creer_eurovision(s["id"], version_dispo=s["version"], **_champs_journal_euro(j))
                _noter("eurovision", f"Soirée « {s['nom']} » de Douze points lue (version {s['version']}) : numéro à relire.", service="douze-points")
                nouveaux += 1
            elif s["version"] > max(n["version"], n["version_dispo"]):
                if n["etat"] != "approuve":
                    j = douze.journal(s["id"], s["version"])
                    _garder_images_euro(j)
                    champs = _champs_journal_euro(j, n)
                    base.maj_eurovision(n["id"], version_dispo=s["version"], **champs)
                    _noter("eurovision", f"Soirée « {s['nom']} » : nouvelle version {s['version']} prise par le brouillon"
                                         f"{_textes_remis(n, champs)}.", service="douze-points")
                else:
                    base.maj_eurovision(n["id"], version_dispo=s["version"])
                    _noter("eurovision", f"Soirée « {s['nom']} » : nouvelle version {s['version']} (numéro paru gardé).", service="douze-points")
                maj += 1
        except RuntimeError as ex:
            douze.erreur = str(ex)[:200]
            if n:
                base.maj_eurovision(n["id"], erreur=str(ex)[:300])
    return {"nouveaux": nouveaux, "mis_a_jour": maj}


def _numero_euro_ou_404(eid: int) -> dict:
    n = ETAT["base"].eurovision(eid)
    if not n:
        raise HTTPException(404, "Numéro introuvable.")
    return n


def _titre_euro() -> str:
    return (_publication().get("e_titre") or publication.DEFAUTS["e_titre"]).strip() or publication.DEFAUTS["e_titre"]


def _resume_euro(n: dict) -> dict:
    j = n["journal"]
    s = j.get("soiree") or {}
    return {"id": n["id"], "soiree_id": n["soiree_id"], "nom": s.get("nom") or "Soirée", "numero": n["numero_main"] or EV.numero_defaut(j),
            "livret": EV.livret(j), "etat": n["etat"], "date": s.get("date") or "", "version": n["version"],
            "version_dispo": n["version_dispo"], "essai": n["essai"], "approuve_le": n["approuve_le"], "erreur": n["erreur"]}


def _nouvelle_version(n: dict) -> bool:
    """Tuile « Nouvelle version du résultat » : numéro paru, version plus récente chez Douze points, pas ignorée. Le
    magazine d'une demi-finale n'est jamais refait (sa fiche PDF, dans Douze points, est complétée après la finale)."""
    return (n["etat"] == "approuve" and not n["essai"] and n["version_dispo"] > n["version"]
            and EV.livret(n["journal"]) == "finale"
            and f"{n['id']}:{n['version_dispo']}" not in ETAT["base"].ignores("eurovision_version"))


def _vue_euro(n: dict) -> dict:
    """Ce que l'écran de relecture montre (les faits calculés par Douze points, en phrases courtes)."""
    j = n["journal"]
    ch = EV.chansons(j)
    pays = lambda c: (ch.get(int(c)) or {}).get("pays", "?")      # noqa: E731
    imgs = _images_euro(n)
    gardees = n["images"] or {}
    presentes = EV.images_presentes(j)
    une = EV.invite_une(j)
    second = str(_publication().get("modele_second") or "").strip()
    vue = {"textes": _textes_euro(n), "tons": [{"cle": k, "nom": v[0]} for k, v in TE.TONS.items()],
           "ia": {"regle": ETAT["ollama"].actif, "second": second},
           "soiree": j.get("soiree") or {}, "livret": EV.livret(j), "numero_defaut": EV.numero_defaut(j),
           "avec_jury": EV.avec_jury(j), "titre": _titre_euro(),
           "images": [{"sorte": s, "presente": bool(imgs.get(s)), "garder": gardees.get(s, True)} for s in presentes],
           "image_une": EV.image_une(gardees, [s for s in presentes if imgs.get(s)]),
           "une": une, "palmares": EV.haut_palmares(j),
           "commentaires": EV.commentaires_vus(j, n["commentaires"]),
           "commentaires_dispo": len(EV.commentaires_possibles(j)),
           "duos": [{**d, "noms": EV.noms_duo(j, d["cle"]), "photos": [p for p in EV.photos_duo(j, d["cle"]) if _duo_dispo(p)]}
                    for d in n["duos"]],
           "immich": ETAT["immich"].actif,
           "podium_maison": [pays(c) for c in j.get("podium_maison") or []],
           "podium_officiel": [pays(c) for c in j.get("podium_officiel") or []],
           "mieux": [pays(c) for c in j.get("mieux_devines") or []], "rates": [pays(c) for c in j.get("plus_rates") or []]}
    if une and vue["livret"] == "finale":
        une["phrase"] = f"{une['prenom']}, {EV.ecart_clair(une.get('ecart'))} du vrai classement"
    elif une:
        une["phrase"] = f"{une['prenom']}, {une.get('trouves')} qualifiés trouvés sur {une.get('sur') or 10}"
    demi = j.get("demi")
    if demi:
        vue["demi"] = {"notre_top": [{"pays": pays(x["chanson"]), "qualifie": bool(x.get("qualifie"))} for x in demi.get("notre_top") or []],
                       "qualifies": sorted((pays(c) for c in demi.get("qualifies") or []), key=str.casefold),
                       "pleure": [pays(c) for c in demi.get("pleure") or []], "deteste": [pays(c) for c in demi.get("deteste") or []],
                       "coup_de_coeur": pays(demi["coup_de_coeur"]) if demi.get("coup_de_coeur") else "",
                       "nul_point": pays(demi["nul_point"]) if demi.get("nul_point") else "",
                       "favoris": [pays(c) for c in demi.get("favoris") or []], "date_finale": demi.get("date_finale") or ""}
    return vue


def _textes_euro(n: dict) -> list[dict]:
    """0.38 : les gros titres et les remarques du numéro, avec le texte calculé, le texte imprimé et les propositions."""
    g = rendu_eurovision.donnees(n, _titre_euro(), _images_euro(n), ETAT["immich"].gardee)
    res = []
    for cle, c in g["calcules"].items():
        calcule = rendu_eurovision.en_clair(c["html"])
        choisi = (n["textes"] or {}).get(cle, "")
        p = (n["propositions"] or {}).get(cle) or {}
        res.append({"cle": cle, "nom": c["nom"], "sorte": c["sorte"], "page": c["page"], "maxi": c["maxi"],
                    "calcule": calcule, "actuel": choisi or calcule, "choisi": bool(choisi),
                    "propositions": p.get("liste") or [], "modele": p.get("modele") or ""})
    return res


def _texte_euro_ou_404(n: dict, cle: str) -> dict:
    t = next((x for x in _textes_euro(n) if x["cle"] == cle), None)
    if not t:
        raise HTTPException(404, "Texte introuvable dans ce numéro.")
    return t


def _nom_numero_euro(n: dict) -> str:
    return f"Good Evening Europe! {n['numero_main'] or EV.numero_defaut(n['journal'])}"


_PROPOSITIONS_NOTEES: dict[int, float] = {}


@app.post("/api/eurovisions/{eid}/textes/proposer")
def proposer_texte_euro(eid: int, corps: dict = Body(...)):
    """0.38 : {cle, ton, second?} → 3 versions d'un gros titre ou d'une remarque par l'IA du PC, d'après les scores, les
    chansons et les commentaires. Gardées en attente ; rien n'est changé dans le livret sans un choix."""
    n = _numero_euro_ou_404(eid)
    modele = _modele_demande(corps)
    ton = str(corps.get("ton") or "")
    if ton not in TE.TONS:
        raise HTTPException(422, "Choisis d'abord un ton.")
    t = _texte_euro_ou_404(n, str(corps.get("cle") or ""))
    try:
        props = ETAT["ollama"].reecrire(TE.consigne(n["journal"], t, ton, n["refuses"]), t["sorte"], t["maxi"],
                                        actuel=t["actuel"], nombre=TE.NOMBRE, modele=modele)
    except RuntimeError as ex:
        raise HTTPException(503, str(ex))
    except ValueError as ex:
        raise HTTPException(422, str(ex))
    interdits: list[str] = []          # 0.23 : sujets interdits de chaque invité lié à carnet
    for inv in n["journal"].get("invites") or []:
        ident = _personne_carnet_euro(inv)
        if ident:
            interdits += _interdits_carnet(ident)
    props = _filtrer(props, interdits)
    relu = _numero_euro_ou_404(eid)                  # relu : l'IA a pu prendre deux minutes
    if relu["version"] != n["version"]:              # écrites d'après l'ancien résultat : rien n'est gardé
        raise HTTPException(409, "Le résultat a changé dans Douze points pendant que l'IA écrivait : rien n'est gardé, "
                                 "relance la demande.")
    attente = dict(relu["propositions"] or {})
    attente[t["cle"]] = {"liste": props, "modele": modele or ia.MODELE, "ton": ton}
    ETAT["base"].maj_eurovision(eid, propositions=attente)
    if time.monotonic() - _PROPOSITIONS_NOTEES.get(eid, -1e9) >= 60:    # une ligne par demande, pas par texte
        _PROPOSITIONS_NOTEES[eid] = time.monotonic()
        _noter("ia", f"L'IA du PC a proposé des textes pour {_nom_numero_euro(n)} (ton « {TE.TONS[ton][0]} »).",
               service="ia-pc")
    return {"propositions": props, "modele": modele or ia.MODELE}


@app.put("/api/eurovisions/{eid}/textes/{cle}")
def choisir_texte_euro(eid: int, cle: str, corps: dict = Body(...)):
    """0.38 : {texte} → la proposition choisie est imprimée ; {texte: null} → retour au texte calculé ; {garder: true} →
    le texte actuel reste, les propositions sont retirées. Seule une proposition de l'IA peut être choisie."""
    n = _numero_euro_ou_404(eid)
    t = _texte_euro_ou_404(n, cle)
    textes, attente = dict(n["textes"] or {}), dict(n["propositions"] or {})
    change = None
    if corps.get("garder") is not True:
        if "texte" not in corps:
            raise HTTPException(422, "Rien à faire : ni texte choisi, ni « garder ».")
        if corps["texte"] is None:
            change = "revenu au texte calculé" if textes.pop(cle, None) else None
        else:
            texte = str(corps["texte"])
            if texte not in t["propositions"] or len(texte) > t["maxi"]:
                raise HTTPException(409, "Cette proposition n'est plus là : redemande à l'IA.")
            textes[cle] = texte
            change = "remplacé par une proposition de l'IA"
    attente.pop(cle, None)
    champs: dict = {"textes": textes, "propositions": attente}
    if change and n["etat"] == "approuve":
        champs.update(etat="a_relire", approuve_le="")
    ETAT["base"].maj_eurovision(eid, **champs)
    if change:
        if "etat" in champs:
            _noter("desapprobation", f"{_nom_numero_euro(n)} : approbation retirée, à relire de nouveau (modifiée après coup).")
        _noter("eurovision-texte", f"{_nom_numero_euro(n)} : « {t['nom']} » {change}.")
    return {"ok": True, "etat": ETAT["base"].eurovision(eid)["etat"]}


@app.get("/api/eurovisions")
def liste_eurovisions():
    return {"eurovisions": [_resume_euro(n) for n in ETAT["base"].eurovisions()], "actif": _euro_actif()}


@app.post("/api/eurovision/relire")
def relire_eurovision():
    """Bouton « Relire Douze points » : relecture tout de suite (pas de pause)."""
    r = relire_douze_points(forcer=True)
    return {**r, "douze_points": ETAT["douze"].etat()}


@app.get("/api/eurovision/soirees")
def soirees_eurovision():
    """Pour Réglages › Simuler : les soirées clôturées lues dans Douze points."""
    try:
        return {"soirees": ETAT["douze"].soirees(), "regle": ETAT["douze"].actif}
    except RuntimeError as ex:
        raise HTTPException(503, str(ex))


@app.get("/api/eurovisions/{eid}")
def numero_eurovision(eid: int):
    n = _numero_euro_ou_404(eid)
    return {"numero": {k: v for k, v in n.items() if k not in ("journal", "textes", "propositions")}, "vue": _vue_euro(n),
            "nouvelle_version": _nouvelle_version(n), "carnet": _invites_carnet_euro(n)}


def _bool_dict(v, cles) -> dict:
    return {str(k): bool(x) for k, x in (v or {}).items() if str(k) in cles} if isinstance(v, dict) else {}


@app.put("/api/eurovisions/{eid}")
def enregistrer_eurovision(eid: int, corps: dict = Body(...)):
    """La relecture : N° corrigé, images gardées ou retirées, photo de chaque duo, commentaires gardés, validations.
    Un numéro approuvé qui change repasse « à relire » (photos modifiables jusqu'à l'approbation)."""
    n = _numero_euro_ou_404(eid)
    j = n["journal"]
    champs = {}
    if "numero_main" in corps:
        champs["numero_main"] = " ".join(str(corps.get("numero_main") or "").split())[:60]
    if "images" in corps:
        champs["images"] = {**(n["images"] or {}), **_bool_dict(corps["images"], set(DP.IMAGES))}
    if isinstance(corps.get("duos"), list):
        recus = {str(x.get("cle")): x for x in corps["duos"] if isinstance(x, dict)}
        duos = []
        for d in n["duos"]:
            r = recus.get(d["cle"])
            if r:
                photo = str(r.get("photo") or "")
                d = {**d, "retiree": bool(r.get("retiree", d.get("retiree"))),
                     "photo": photo if photo in EV.photos_duo(j, d["cle"]) else d.get("photo", "")}
            duos.append(d)
        champs["duos"] = duos
    if isinstance(corps.get("commentaires"), list):
        possibles = {c["cle"] for c in EV.commentaires_possibles(j)}
        champs["commentaires"] = [str(k) for k in corps["commentaires"] if str(k) in possibles][:3]
    if isinstance(corps.get("refuses"), list):
        champs["refuses"] = [str(k)[:20] for k in corps["refuses"]][:200]
    if "valides" in corps:
        champs["valides"] = _valides(corps["valides"])
    if champs:
        repasse = n["etat"] == "approuve" and any(k != "valides" and champs[k] != n.get(k) for k in champs)
        if repasse:
            champs["etat"], champs["approuve_le"] = "a_relire", ""
        ETAT["base"].maj_eurovision(eid, **champs)
        if set(champs) - {"valides"}:
            _noter_enregistrement(f"Good Evening Europe! {n['numero_main'] or EV.numero_defaut(n['journal'])}", repasse)
    return {"ok": True, "etat": ETAT["base"].eurovision(eid)["etat"]}


@app.post("/api/eurovisions/{eid}/tirer")
def tirer_commentaires(eid: int, corps: dict = Body(default={})):
    """Commentaires tirés au hasard (aucune IA) : `remplacer` = une clé → un autre à sa place (« Changer ») ;
    `refuser` = une clé → retirée et jamais retirée de nouveau ; rien → un nouveau tirage complet (2 ou 3)."""
    n = _numero_euro_ou_404(eid)
    j, choisis, refuses = n["journal"], list(n["commentaires"]), list(n["refuses"])
    if corps.get("refuser"):
        k = str(corps["refuser"])
        choisis, refuses = [x for x in choisis if x != k], refuses + [k]
    elif corps.get("remplacer"):
        choisis = EV.changer_commentaire(j, choisis, str(corps["remplacer"]), refuses)
    else:
        choisis = EV.tirer(j, [], refuses + choisis) or EV.tirer(j, [], refuses)
    champs = {"commentaires": choisis, "refuses": refuses}
    if n["etat"] == "approuve":
        champs.update(etat="a_relire", approuve_le="")
    ETAT["base"].maj_eurovision(eid, **champs)
    return {"commentaires": EV.commentaires_vus(j, choisis)}


@app.get("/api/eurovisions/{eid}/image/{sorte}")
def image_eurovision(eid: int, sorte: str):
    n = _numero_euro_ou_404(eid)
    octets = _images_euro(n).get(sorte) if sorte in DP.IMAGES else None
    if not octets:
        raise HTTPException(404, "Pas d'image.")
    return Response(octets, media_type=DP.type_image(octets) or "image/jpeg", headers={"Cache-Control": "private, max-age=3600"})


@app.get("/api/eurovisions/{eid}/photo/{asset}")
def photo_eurovision(eid: int, asset: str):
    n = _numero_euro_ou_404(eid)
    connues = {p for d in n["journal"].get("duos") or [] for p in EV.photos_duo(n["journal"], str(d.get("cle")))}
    if asset not in connues:
        raise HTTPException(404, "Photo introuvable dans ce numéro.")
    octets = ETAT["immich"].gardee(asset) or ETAT["immich"].apercu(asset)
    if not octets:
        raise HTTPException(404, "Aperçu indisponible (Immich injoignable ?).")
    return Response(octets, media_type="image/jpeg", headers={"Cache-Control": "private, max-age=86400"})


def _rendre_euro(eid: int, mode: str) -> tuple[str, dict]:
    n = _numero_euro_ou_404(eid)
    g = rendu_eurovision.donnees(n, _titre_euro(), _images_euro(n), ETAT["immich"].gardee)
    return rendu_eurovision.document(g, mode), n


@app.get("/api/eurovisions/{eid}/apercu")
def apercu_eurovision(eid: int, mode: str = "ecran"):
    doc, _ = _rendre_euro(eid, mode if mode in ("ecran", "impose", "lecture") else "ecran")
    return HTMLResponse(doc, headers={"Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; font-src data:; img-src data:"})


@app.get("/api/eurovisions/{eid}/pdf")
def pdf_eurovision(eid: int, mode: str = "impose"):
    mode = mode if mode in ("impose", "lecture") else "impose"
    doc, n = _rendre_euro(eid, mode)
    try:
        contenu, deborde = rendu.pdf(doc, mode)
    except rendu.RenduImpossible as ex:
        raise HTTPException(503, str(ex))
    num = n["numero_main"] or EV.numero_defaut(n["journal"])
    _noter("pdf", f"PDF {_MODES_PDF[mode]} de Good Evening Europe! {num} fabriqué.")
    nom = "good-evening-europe-" + "".join(ch if ch.isalnum() else "-" for ch in cle_nom(num)).strip("-") + f"-{mode}.pdf"
    return Response(contenu, media_type="application/pdf",
                    headers={"Content-Disposition": f'attachment; filename="{re.sub("-+", "-", nom)}"', "X-Debordements": ",".join(map(str, deborde))})


@app.get("/api/eurovisions/{eid}/mesure")
def mesure_eurovision(eid: int):
    doc, _ = _rendre_euro(eid, "lecture")
    try:
        return {"pages": rendu.mesurer(doc)}
    except rendu.RenduImpossible as ex:
        raise HTTPException(503, str(ex))


def _personne_carnet_euro(inv: dict) -> str:
    """L'identifiant maison de carnet d'un invité de la soirée : `personne_id`, sinon le contact de `carnet_id`."""
    pid = str(inv.get("personne_id") or "").strip()
    if pid:
        return pid
    cid = str(inv.get("carnet_id") or "").strip()
    if cid and ETAT["carnet"].actif:
        return str((_contact_par_id(cid) or {}).get("personne_id") or "")
    return ""


def _invites_carnet_euro(n: dict) -> list[dict]:
    return [{"prenom": i.get("prenom") or "?", "carnet": bool(_personne_carnet_euro(i))} for i in n["journal"].get("invites") or []]


def _parution_euro(n: dict) -> str:
    """À l'approbation : « Journaux parus » de carnet pour chaque invité qui a un identifiant de carnet (file d'envoi)."""
    j = n["journal"]
    s = j.get("soiree") or {}
    num = n["numero_main"] or EV.numero_defaut(j)
    corps = {"journal": "eurovision", "numero": num, "le": s.get("date") or date.today().isoformat(),
             "titre": f"{_titre_euro()} — {num}", "evenement": s.get("nom") or "",
             "lien": _lien_absolu(f"{_adresse()}/#/eurovision/{n['id']}" if _adresse() else "")}
    envoyes, sans = 0, 0
    for inv in j.get("invites") or []:
        pid = _personne_carnet_euro(inv)
        if not pid:
            sans += 1
            continue
        _vers_carnet("PUT", f"/gazette/personnes/{pid}/parus/eurovision-{n['soiree_id']}", corps,
                     f"Good Evening Europe! ({inv.get('prenom') or '?'})")
        envoyes += 1
    return (f"parution notée pour {envoyes} invité{'s' if envoyes > 1 else ''}" if envoyes else "aucun invité lié à carnet") + \
           (f", {sans} sans identifiant de carnet" if sans and envoyes else "")


@app.post("/api/eurovisions/{eid}/approuver")
def approuver_eurovision(eid: int):
    """Contrôle qu'aucune page ne déborde, puis approuve ; parution notée dans carnet (jamais pour un essai)."""
    doc, n = _rendre_euro(eid, "impose")
    try:
        _, deborde = rendu.pdf(doc, "impose")
    except rendu.RenduImpossible:
        deborde = []                      # sans Chromium (tests), pas de contrôle
    if deborde:
        raise HTTPException(409, "Page trop pleine : la page " + ", ".join(map(str, deborde))
                            + " déborde. Retire un commentaire ou une image, ou raccourcis le N°.")
    ETAT["base"].maj_eurovision(eid, etat="approuve", approuve_le=maintenant())
    if n["essai"]:
        return {"ok": True, "carnet": "essai : rien envoyé à carnet"}
    message = _parution_euro(n)
    ETAT["base"].maj_eurovision(eid, carnet=message)
    _noter("approbation", f"Publication approuvée : Good Evening Europe! {n['numero_main'] or EV.numero_defaut(n['journal'])}.", detail=message)
    return {"ok": True, "carnet": message, "paperless": vers_paperless("eurovision", eid)}


@app.post("/api/eurovisions/{eid}/refaire")
def refaire_eurovision(eid: int):
    """Tuile « Nouvelle version du résultat » : le numéro reprend la dernière version de Douze points et repasse à relire
    (les choix de la relecture sont gardés quand c'est possible)."""
    n = _numero_euro_ou_404(eid)
    if n["version_dispo"] <= n["version"]:
        raise HTTPException(409, "Pas de version plus récente chez Douze points.")
    try:
        j = ETAT["douze"].journal(n["soiree_id"], n["version_dispo"])
    except RuntimeError as ex:
        raise HTTPException(503, str(ex))
    _garder_images_euro(j)
    champs = _champs_journal_euro(j, n)
    ETAT["base"].maj_eurovision(eid, etat="a_relire", approuve_le="", **champs)
    _noter("eurovision", f"Numéro de Good Evening Europe! refait avec la version {n['version_dispo']} de la soirée"
                         f"{_textes_remis(n, champs)}.", service="douze-points")
    return {"ok": True}


@app.post("/api/eurovisions/{eid}/ignorer-version")
def ignorer_version_eurovision(eid: int):
    n = _numero_euro_ou_404(eid)
    ETAT["base"].ignorer("eurovision_version", f"{n['id']}:{n['version_dispo']}")
    return {"ok": True}


def _essai_eurovision(corps: dict) -> dict:
    """Réglages › Simuler : un numéro d'essai d'une soirée clôturée (jamais compté : ni carnet, ni archives, ni tuile)."""
    try:
        sid = int(corps.get("soiree_id"))
    except (TypeError, ValueError):
        raise HTTPException(422, "Soirée manquante (soiree_id).")
    try:
        j = ETAT["douze"].journal(sid)
    except DP.Introuvable:
        raise HTTPException(404, "Soirée introuvable dans Douze points (clôturée ?).")
    except RuntimeError as ex:
        raise HTTPException(503, str(ex))
    _garder_images_euro(j)
    eid = ETAT["base"].creer_eurovision(sid, essai=True, version_dispo=int(j.get("version") or 0), **_champs_journal_euro(j))
    _noter("essai", f"Good Evening Europe! d'essai créé d'après la soirée « {(j.get('soiree') or {}).get('nom', '')} ».", service="douze-points")
    return {"lien": f"#/eurovision/{eid}"}


# ================================================================ interface

PREFIXES_MACHINE = ("api", "ha", "externe")   # socle 0.12.5 : adresses lues par des programmes, jamais la page d'accueil


# ================================================================ journal commun (0.37.0)
# AVANT la route qui sert l'interface (adresse fourre-tout), APRÈS la garde et la lecture seule.
historique.monter(app, lambda r: "sessions" in ETAT and ETAT["sessions"].connecte(r.cookies), exiger_ecriture)


@app.get("/{chemin:path}")
def interface(chemin: str):
    # socle 0.12.5 : une adresse de programme inconnue répond 404 en JSON. Avant, elle recevait index.html en 200 :
    # l'écran n'arrivait pas à lire le JSON et restait sur « Lecture… » (audit du 12/12/2026).
    if chemin.split("/", 1)[0] in PREFIXES_MACHINE:
        raise HTTPException(404, "Adresse inconnue.")
    statique = ETAT["cfg"].static
    fichier = (statique / chemin).resolve() if chemin else None
    if fichier and fichier.is_file() and statique.resolve() in fichier.parents:
        return FileResponse(fichier)
    index = statique / "index.html"
    if index.is_file():
        return FileResponse(index, headers={"Cache-Control": "no-cache"})
    return JSONResponse({"detail": "Interface non compilée."}, status_code=404)
