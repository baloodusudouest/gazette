"""Ce que Gazette lit dans l'environnement du conteneur. Aucune valeur personnelle dans le code.

0.8 : seules restent les variables qui ne sont pas des réglages d'usage — le mot de passe et le jeton communs
(MAISON_PASSWORD, MAISON_JETON), la lecture seule (MAISON_LECTURE_SEULE, forçable par GAZETTE_LECTURE_SEULE), le
jeton de Home Assistant (GAZETTE_JETON_HA) et l'adresse de carnet dans la stack (GAZETTE_CARNET_URL). 0.9 : l'adresse
et la clé d'Immich (GAZETTE_IMMICH_URL, GAZETTE_IMMICH_CLE) pour La Récidive ; 0.9.1 : l'IA du PC (GAZETTE_OLLAMA_URL). Le titre du
journal, le lieu, les hôtes, le mot par défaut, la couleur et Larousse se règlent dans l'appli (publication.py). 0.23 : l'adresse
de Sillage (GAZETTE_SILLAGE_URL, défaut http://sillage:8093) pour les étapes proposées dans la fiche complète. 0.28 : l'adresse
de Douze points (GAZETTE_DOUZE_POINTS_URL, défaut http://douze-points:8088) pour « Good Evening Europe! ». 0.30 : Paperless
(GAZETTE_PAPERLESS_URL, défaut http://paperless:8000 ; GAZETTE_PAPERLESS_JETON, jeton du compte « gazette », vide = rien
n'est rangé) : chaque numéro approuvé y est rangé."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit

from . import maison

APPLI = "gazette"


def racine(adresse: str) -> str:
    """0.7 : schéma, hôte et port seulement (« http://nas:8089/ha/sejour » → « http://nas:8089 »). Gazette est
    servie à la racine et ses liens ajoutent « /#/livret/… » : un chemin laissé dans l'adresse donnait un lien faux."""
    a = (adresse or "").strip()
    if not a:
        return ""
    if "://" not in a:
        return a.split("/", 1)[0]
    s = urlsplit(a)
    return f"{s.scheme}://{s.netloc}" if s.netloc else a.rstrip("/")


@dataclass(frozen=True)
class Config:
    password: str
    data: Path
    static: Path
    jeton_ha: str = ""                   # GAZETTE_JETON_HA : porte /ha/… ; vide : fermée
    porte_ha_sejours: bool = True        # 0.33 : /ha/sejour (ancienne voie de HA) ; en service : fermée, Registre
                                         # annonce les séjours ; GAZETTE_PORTE_HA_SEJOURS=oui la rouvre (retour arrière)
    lecture_seule: bool = False          # MAISON_LECTURE_SEULE ou GAZETTE_LECTURE_SEULE : n'imprime pas (seule écriture hors de chez elle)
    lecture_seule_origine: str = ""      # « maison », « appli » ou « » : d'où vient la lecture seule (affichée)
    sources_actives: bool = True         # coupé dans les tests : aucune lecture réseau
    attente_connexion: bool = True       # délai anti-essais ; coupé dans les tests
    synchrone: bool = False              # tests : la préparation se fait dans la requête, pas en file
    carnet_url: str = ""                 # GAZETTE_CARNET_URL : adresse de carnet (http://carnet:8096 dans la stack)
    carnet_jeton: str = ""               # MAISON_JETON (0.8 : plus d'ancien jeton par paire) ; vide : carnet pas lu
    immich_url: str = ""                 # 0.9 : GAZETTE_IMMICH_URL (http://immich_server:2283 dans la stack)
    immich_cle: str = ""                 # 0.9 : GAZETTE_IMMICH_CLE, clé d'API dédiée ; vide : pas de Récidive
    ollama_url_secours: str = ""         # GAZETTE_OLLAMA_URL_SECOURS : le câble, si le Wi-Fi est coupé
    ollama_url: str = ""                 # 0.9.1 : GAZETTE_OLLAMA_URL (Ollama du PC, http://<PC>:11434) ; vide : pas d'IA
    sillage_url: str = ""                # 0.23 : GAZETTE_SILLAGE_URL (http://sillage:8093 par défaut) ; vide : pas de Sillage
    douze_points_url: str = ""           # 0.28 : GAZETTE_DOUZE_POINTS_URL (http://douze-points:8088 par défaut) ; vide : pas lu
    paperless_url: str = ""              # 0.30 : GAZETTE_PAPERLESS_URL (http://paperless:8000 par défaut)
    paperless_jeton: str = ""            # 0.30 : GAZETTE_PAPERLESS_JETON (compte « gazette ») ; vide : rien n'est rangé
    changelog: Path | None = None        # 0.37.0 : CHANGELOG.md lu par /api/changelog ; None = celui de l'image (main.CHANGELOG)


def charger() -> Config:
    mot_de_passe = maison.mot_de_passe()                       # 0.8 : MAISON_PASSWORD seul
    if len(mot_de_passe) < 12:
        raise SystemExit("MAISON_PASSWORD est absent ou trop court (12 caractères au moins) : Gazette ne démarre pas.")
    return Config(
        password=mot_de_passe,
        data=Path(os.environ.get("GAZETTE_DATA", "/data")),      # dossier dans le conteneur (image), pas la stack
        static=Path(__file__).parent / "static",
        jeton_ha=os.environ.get("GAZETTE_JETON_HA", "").strip(),
        porte_ha_sejours=os.environ.get("GAZETTE_PORTE_HA_SEJOURS", "").strip().lower() in ("oui", "1", "true", "vrai"),
        lecture_seule=maison.lecture_seule("GAZETTE_LECTURE_SEULE"),
        lecture_seule_origine=maison.origine_lecture_seule("GAZETTE_LECTURE_SEULE"),
        carnet_url=os.environ.get("GAZETTE_CARNET_URL", "").strip().rstrip("/") or "http://carnet:8096",
        carnet_jeton=maison.jeton_a_envoyer(),                 # 0.8 : MAISON_JETON seul
        immich_url=os.environ.get("GAZETTE_IMMICH_URL", "").strip().rstrip("/") or "http://immich_server:2283",
        immich_cle=os.environ.get("GAZETTE_IMMICH_CLE", "").strip(),
        ollama_url=os.environ.get("GAZETTE_OLLAMA_URL", "").strip().rstrip("/"),
        ollama_url_secours=os.environ.get("GAZETTE_OLLAMA_URL_SECOURS", "").strip().rstrip("/"),
        sillage_url=os.environ.get("GAZETTE_SILLAGE_URL", "").strip().rstrip("/") or "http://sillage:8093",
        douze_points_url=os.environ.get("GAZETTE_DOUZE_POINTS_URL", "").strip().rstrip("/") or "http://douze-points:8088",
        paperless_url=os.environ.get("GAZETTE_PAPERLESS_URL", "").strip().rstrip("/") or "http://paperless:8000",
        paperless_jeton=os.environ.get("GAZETTE_PAPERLESS_JETON", "").strip(),
    )
