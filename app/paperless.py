"""Client Paperless-ngx commun des applis maison (socle 0.12.0) — copié tel quel dans chaque appli qui range ou lit des
papiers dans Paperless (Gazette, Dîme ; carnet plus tard). Bibliothèque standard seulement, comme maison.py.

Ce que la sonde du 21/11/2026 a établi sur la vraie installation (Paperless-ngx 3.5.1, API 10) et que ce module suit :
  - un compte par appli (jeton dans la stack, vide = service coupé) ; l'appli est propriétaire de ce qu'elle envoie par
    l'API et le retrouve PAR SON TITRE (les tâches de Paperless 3 sont introuvables par leur task_id) ;
  - Paperless 3 ACCEPTE les doublons (second document relié au premier) : avant tout envoi on cherche le titre ; un envoi
    parti n'est JAMAIS renvoyé tant que la recherche n'a pas conclu ; un renvoi voulu porte un autre titre ;
  - une étiquette ou un type créé par l'appli l'est avec l'appariement désactivé (matching_algorithm = 0) ;
  - en-tête « Accept: application/json; version=10 ».

Usage (dans une appli) :
    from app import paperless
    client = paperless.Paperless(url=..., jeton=..., lecture_seule=lambda: maison.lecture_seule("GAZETTE_LECTURE_SEULE"))
    file = paperless.FileEnvois(client, chemin=data / "paperless-envois.json", lire_source=lambda ref: ...)
    file.ajouter(cle="gazette-12", source="livret/12", titre="Gazette — Prénom NOM — 12/12/2026", date="2026-12-12",
                 type_nom="Journal maison", etiquettes=["Prénom NOM"], nom_fichier="gazette-12.pdf")
    file.tour()                     # dans une tâche de fond, un envoi à la fois
    paperless.declarer_service(services, client, file, lit="…", ecrit="…", reglage="GAZETTE_PAPERLESS_JETON")
"""
from __future__ import annotations

import hashlib
import json
import logging
import os
import re
import socket
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from datetime import datetime
from pathlib import Path

log = logging.getLogger("maison.paperless")

VERSION_SOCLE = "0.18.1"      # version du socle d'où vient ce fichier ; écrite par tools/diffuser_maison.py
VERSION = VERSION_SOCLE       # ancien nom, gardé
VERSION_API = 10              # relevée par la sonde du 21/11/2026 (Paperless-ngx 3.5.1)
DELAI_S = 10.0                # délai d'une requête
TITRE_MAX_OCTETS = 100        # socle 0.14.1 : le titre devient le nom des fichiers ; dans le dossier chiffré du NAS un nom
                              # tient en ~143 octets et la vignette de l'export ajoute « AAAA-MM-JJ » et « -thumbnail.webp »
ATTENTE_RETROUVER_S = 120     # après un envoi : recherche du titre toutes les 10 s, 2 min au plus dans le même tour
INTERVALLE_RETROUVER_S = 10
REESSAI_S = 600               # un échec réseau : nouvel essai au plus tôt 10 min après
INTROUVABLE_APRES_S = 1800    # envoi parti mais titre toujours introuvable après 30 min : « à vérifier », jamais renvoyé
SIGNALER_APRES_S = 86400      # en attente depuis plus de 24 h : signalé dans la fiche « Connexion »
ETATS = ("attente", "parti", "range", "a_verifier", "abandon")
# socle 0.16.0 (revue d'Ultron du 19/12/2026, chantier « papiers dans Paperless seulement ») :
DELAI_ENVOI_S = 120.0         # l'envoi d'un gros fichier pendant l'OCR du NAS dépasse 10 s : sinon faux échec puis doublon
RECHERCHE_A_VERIFIER_S = 3600 # « à vérifier » est encore cherché (titre, puis empreinte) une fois par heure, jamais renvoyé
REFUS_REESSAYABLES = (408, 429)   # tout autre 4xx à l'envoi est un refus définitif (type de fichier, champ) : pas de boucle



def borner_titre(titre: str, max_octets: int = TITRE_MAX_OCTETS) -> str:
    """socle 0.14.1 (repris de Gazette 0.31.7) : titre d'au plus `max_octets` octets UTF-8.

    Un titre trop long bloque l'export de la nuit (« File name too long », panne du 29/11/2026) et peut bloquer le
    rangement de l'original. On garde la fin après le dernier « — » (c'est elle qui rend le titre unique : « Dîme ab12cd »,
    date du numéro…) et on raccourcit le début, marqué par « … ». Sans « — » utilisable, on coupe la fin. Un titre déjà
    court est rendu tel quel (appliquer deux fois ne change rien). Jamais de caractère coupé en deux."""
    titre = titre or ""
    if len(titre.encode("utf-8")) <= max_octets:
        return titre
    titre = " ".join(titre.split())

    def couper(texte: str, octets: int) -> str:
        return texte.encode("utf-8")[:max(octets, 0)].decode("utf-8", "ignore").rstrip(" —-·,;:")

    sep = " — "
    if sep in titre:
        tete, queue = titre.rsplit(sep, 1)
        suffixe = sep + queue
        place = max_octets - len(suffixe.encode("utf-8")) - len("…".encode("utf-8"))
        if tete and place >= 12:
            return couper(tete, place) + "…" + suffixe
    return couper(titre, max_octets - len("…".encode("utf-8"))) + "…"

class ErreurPaperless(Exception):
    """Réponse inattendue de Paperless (code HTTP et court message, jamais de jeton)."""

    def __init__(self, code: int, message: str = ""):
        super().__init__(f"Paperless a répondu {code}" + (f" : {message}" if message else ""))
        self.code = code
        self.message = message


def maintenant() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def message_erreur(contenu: bytes | None, limite: int = 200) -> str:
    """socle 0.16.0 : tout le message d'erreur de Paperless, aplati. Avant : seulement `detail`, et un refus de
    validation (`{"document": ["…"]}`) donnait un message vide — les « 3 en erreur » muets du 19/12/2026."""
    try:
        d = json.loads(contenu or b"null")
    except ValueError:
        return (contenu or b"").decode("utf-8", "replace").strip()[:limite]

    def aplatir(v, cle=""):
        if isinstance(v, dict):
            for k, w in v.items():
                yield from aplatir(w, "" if k in ("detail", "non_field_errors", "error") else k)
        elif isinstance(v, list):
            for w in v:
                yield from aplatir(w, cle)
        elif v not in (None, ""):
            yield f"{cle} : {v}" if cle else str(v)

    return " ; ".join(aplatir(d))[:limite]


def md5(octets: bytes) -> str:
    """Empreinte MD5 : celle que Paperless garde de l'original (`checksum`, `original_checksum`)."""
    return hashlib.md5(octets).hexdigest()                 # noqa: S324 — empreinte d'identité, pas de sécurité


_PREFIXE_EMPREINTE = re.compile(r"^(md5|sha-?256)\s*[:=]\s*", re.I)


def sha256(octets: bytes) -> str:
    """Empreinte SHA-256 (64 caractères) : celle que Paperless 3.x peut garder à la place du MD5."""
    return hashlib.sha256(octets).hexdigest()


def forme_empreinte(valeur: str | None) -> tuple[str, str] | None:
    """(algorithme, empreinte nue en minuscules) d'une empreinte rendue par Paperless, ou None si la forme est inconnue.
    Un préfixe « md5: » ou « sha256: » éventuel est retiré ; l'algorithme se lit sur la LONGUEUR (32 : MD5, 64 :
    SHA-256) et doit s'accorder au préfixe s'il y en a un. Tout le reste (autre longueur, caractères non
    hexadécimaux, préfixe qui contredit la longueur, autre algorithme) est inconnu."""
    v = (valeur or "").strip()
    m = _PREFIXE_EMPREINTE.match(v)
    annonce = None
    if m:
        annonce = "sha256" if m.group(1).lower().startswith("sha") else "md5"
        v = v[m.end():].strip()
    v = v.lower()
    if not re.fullmatch(r"[0-9a-f]+", v):
        return None
    algo = {32: "md5", 64: "sha256"}.get(len(v))
    if algo is None or (annonce and annonce != algo):
        return None
    return algo, v


def empreinte_comme(octets: bytes, valeur: str | None) -> str | None:
    """L'empreinte de ces octets dans la MÊME forme que `valeur` (celle que Paperless rend : MD5 ou SHA-256), nue, en
    minuscules ; None si la forme de `valeur` est inconnue."""
    f = forme_empreinte(valeur)
    if f is None:
        return None
    return sha256(octets) if f[0] == "sha256" else md5(octets)


def meme_empreinte(octets: bytes, valeur_paperless: str | None) -> bool:
    """Ces octets sont-ils l'original que Paperless a gardé ? Compare dans l'algorithme de Paperless (MD5 ou SHA-256,
    lu sur la longueur, préfixe ignoré). Jamais égal sur une forme inconnue ou vide."""
    f = forme_empreinte(valeur_paperless)
    return f is not None and empreinte_comme(octets, valeur_paperless) == f[1]


def nom_ascii(nom: str | None, defaut: str = "document.pdf") -> str:
    """socle 0.16.0 : nom de fichier sûr pour le multipart (lettres, chiffres, . _ -), au plus 60 caractères. Le vrai
    nom ne passe que dans le titre (borné). Guillemets, retours à la ligne et accents cassaient l'envoi."""
    import unicodedata
    n = unicodedata.normalize("NFKD", nom or "").encode("ascii", "ignore").decode()
    n = re.sub(r"[^A-Za-z0-9._-]+", "-", n).strip("-.")
    if not n:
        return defaut
    base, _, ext = n.rpartition(".")
    if base and ext and len(ext) <= 5:
        return base[:54].strip("-.") + "." + ext.lower()
    return n[:60]


def type_mime(octets: bytes) -> str:
    """Type annoncé à Paperless d'après les premiers octets (avant : toujours application/pdf)."""
    tete = octets[:12]
    if tete.startswith(b"%PDF"):
        return "application/pdf"
    if tete.startswith(b"\x89PNG"):
        return "image/png"
    if tete.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if tete[:4] in (b"II*\x00", b"MM\x00*"):
        return "image/tiff"
    if tete[:4] == b"RIFF" and octets[8:12] == b"WEBP":
        return "image/webp"
    if tete[:6] in (b"GIF87a", b"GIF89a"):
        return "image/gif"
    return "application/octet-stream"


def accepte_par_paperless(octets: bytes) -> bool:
    """Paperless sans Tika ni Gotenberg n'avale que PDF et images : à contrôler AVANT de mettre en file
    (un .docx, un .zip ou un .xlsx serait refusé — revue d'Ultron, B1 et B2)."""
    return type_mime(octets) != "application/octet-stream"


def _connexion_refusee(exc: BaseException) -> bool:
    """Vrai si l'envoi n'a certainement pas atteint Paperless (refusé, nom introuvable) : on peut réessayer.
    Un délai dépassé ou une coupure en cours d'envoi : issue inconnue, jamais renvoyé à l'aveugle."""
    raison = getattr(exc, "reason", exc)
    return isinstance(raison, (ConnectionRefusedError, socket.gaierror)) or "faux réseau en panne" in str(exc)


def _vrai(v) -> bool:
    try:
        return bool(v() if callable(v) else v)
    except Exception:                                    # noqa: BLE001 — un réglage illisible = faux
        return False


def transport_urllib(methode: str, url: str, entetes: dict, donnees: bytes | None, delai: float):
    """Transport réel (urllib). Rend (code, en-têtes, octets) ; une erreur réseau lève OSError."""
    req = urllib.request.Request(url, data=donnees, headers=entetes, method=methode)
    try:
        with urllib.request.urlopen(req, timeout=delai) as r:    # noqa: S310 — adresse de la stack
            return r.status, dict(r.headers), r.read()
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers or {}), e.read()


class Paperless:
    """Accès à l'API de Paperless avec le jeton d'un compte d'appli. Aucune suppression n'est jamais demandée."""

    def __init__(self, url: str | None, jeton: str | None, lecture_seule=False, delai: float = DELAI_S,
                 transport=None):
        self.url = (url or "").strip().rstrip("/")
        self.jeton = (jeton or "").strip()
        self._lecture_seule = lecture_seule
        self.delai = delai
        self.transport = transport or transport_urllib
        self._cache: dict[str, tuple[float, dict]] = {}
        self.version_vue: str | None = None
        self._forme_vue: str | None = None          # 0.17.5 : « md5 » ou « sha256 », vu dans une réponse de Paperless
        self._prefixe_vu: bool | None = None        # 0.17.6 : l'empreinte vue portait-elle « md5: » / « sha256: » ? None : pas vue

    # ---------------------------------------------------------------- état
    @property
    def regle(self) -> bool:
        """Relié dans la stack : adresse et jeton présents."""
        return bool(self.url and self.jeton)

    @property
    def lecture_seule(self) -> bool:
        return _vrai(self._lecture_seule)

    # ---------------------------------------------------------------- requêtes
    def _appel(self, methode: str, chemin: str, *, corps=None, multipart=None, brut: bool = False,
               delai: float | None = None):
        if not self.regle:
            raise ErreurPaperless(0, "pas relié (adresse ou jeton absent)")
        entetes = {"Authorization": f"Token {self.jeton}", "Accept": f"application/json; version={VERSION_API}",
                   "User-Agent": "maison"}
        donnees = None
        if multipart is not None:
            limite = "----maison" + uuid.uuid4().hex
            morceaux = []
            for nom, valeur in multipart:
                if isinstance(valeur, tuple):            # (nom_fichier, octets) ; 0.16.0 : nom sûr, type réel
                    morceaux.append(f'--{limite}\r\nContent-Disposition: form-data; name="{nom}"; '
                                    f'filename="{nom_ascii(valeur[0])}"\r\nContent-Type: {type_mime(valeur[1])}\r\n\r\n'.encode()
                                    + valeur[1] + b"\r\n")
                else:
                    morceaux.append(f'--{limite}\r\nContent-Disposition: form-data; name="{nom}"\r\n\r\n'
                                    f"{valeur}\r\n".encode())
            morceaux.append(f"--{limite}--\r\n".encode())
            donnees = b"".join(morceaux)
            entetes["Content-Type"] = f"multipart/form-data; boundary={limite}"
        elif corps is not None:
            donnees = json.dumps(corps).encode()
            entetes["Content-Type"] = "application/json"
        code, tetes, contenu = self.transport(methode, self.url + chemin, entetes, donnees, delai or self.delai)
        version = {k.lower(): v for k, v in (tetes or {}).items()}.get("x-version")
        if version:
            self.version_vue = version
        if not 200 <= code < 300:
            raise ErreurPaperless(code, message_erreur(contenu))
        if brut:
            return contenu
        return json.loads(contenu) if contenu else None

    @staticmethod
    def _q(v: str) -> str:
        return urllib.parse.quote(v, safe="")

    # ---------------------------------------------------------------- essai léger (fiche « Connexion »)
    def essai(self) -> tuple[bool, str]:
        """Lit une page d'un document (rien d'écrit). Rend (True, « Paperless 3.5.1, API 10. »)."""
        self._appel("GET", "/api/documents/?page_size=1&fields=id")
        return True, (f"Paperless {self.version_vue}, API {VERSION_API}." if self.version_vue else None)

    # ---------------------------------------------------------------- étiquettes et types
    def _objet(self, genre: str, nom: str, creer: bool) -> int | None:
        """genre : « tags » ou « document_types ». Retrouve par le nom exact ; crée sans appariement si demandé."""
        nom = (nom or "").strip()
        if not nom:
            return None
        cle = f"{genre}:{nom.lower()}"
        en_cache = self._cache.get(cle)
        if en_cache and time.monotonic() - en_cache[0] < 600:
            return en_cache[1]["id"]
        d = self._appel("GET", f"/api/{genre}/?name__iexact={self._q(nom)}&page_size=10")
        for o in (d or {}).get("results", []):
            if (o.get("name") or "").strip().lower() == nom.lower():
                self._cache[cle] = (time.monotonic(), o)
                return o["id"]
        if not creer or self.lecture_seule:
            return None
        o = self._appel("POST", f"/api/{genre}/", corps={"name": nom, "matching_algorithm": 0})
        self._cache[cle] = (time.monotonic(), o)
        return o["id"]

    def etiquette(self, nom: str, creer: bool = True) -> int | None:
        return self._objet("tags", nom, creer)

    def type_document(self, nom: str, creer: bool = True) -> int | None:
        return self._objet("document_types", nom, creer)

    # ---------------------------------------------------------------- documents
    def chercher_titre(self, titre: str) -> int | None:
        """Numéro du document (visible par ce compte) dont le titre est exactement celui-ci, sinon None."""
        d = self._appel("GET", f"/api/documents/?title__icontains={self._q(titre)}&page_size=25"
                               "&fields=id,title&ordering=-added")
        exacts = [o["id"] for o in (d or {}).get("results", []) if (o.get("title") or "") == titre]
        return exacts[0] if exacts else None

    def envoyer_brut(self, pdf: bytes, nom_fichier: str, titre: str, date: str | None = None,
                     type_id: int | None = None, etiquettes: list[int] | None = None) -> None:
        """POST /api/documents/post_document/. Ne dit pas le numéro : le chercher ensuite par le titre."""
        if self.lecture_seule:
            raise ErreurPaperless(0, "lecture seule")
        champs: list = [("title", titre)]
        if date:
            champs.append(("created", date[:10]))
        if type_id:
            champs.append(("document_type", str(type_id)))
        for e in etiquettes or []:
            champs.append(("tags", str(e)))
        champs.append(("document", (nom_fichier or "document.pdf", pdf)))
        self._appel("POST", "/api/documents/post_document/", multipart=champs, delai=max(self.delai, DELAI_ENVOI_S))

    def modifier(self, doc_id: int, type_id: int | None, etiquettes: list[int]) -> None:
        """Type et étiquettes d'un document déjà rangé ; les étiquettes déjà posées sont gardées."""
        if self.lecture_seule:
            raise ErreurPaperless(0, "lecture seule")
        d = self._appel("GET", f"/api/documents/{int(doc_id)}/?fields=id,tags,document_type") or {}
        tags = sorted(set(d.get("tags") or []) | set(etiquettes))
        corps: dict = {"tags": tags}
        if type_id:
            corps["document_type"] = type_id
        if tags != sorted(d.get("tags") or []) or (type_id and type_id != d.get("document_type")):
            self._appel("PATCH", f"/api/documents/{int(doc_id)}/", corps=corps)

    # ---------------------------------------------------------------- empreintes et droits (socle 0.16.0)
    def chercher_empreinte(self, empreinte: str) -> int | None:
        """Numéro du document (visible par ce compte) dont l'original a cette empreinte (MD5 ou SHA-256, telle que
        Paperless la garde), sinon None. Sert à ne jamais renvoyer un fichier déjà là (délai dépassé, redémarrage) et à
        relier à nouveau après une restauration. Pour des octets, préférer `chercher_octets`."""
        if not empreinte:
            return None
        d = self._appel("GET", f"/api/documents/?checksum__iexact={self._q(empreinte)}&page_size=5&fields=id")
        ids = [o["id"] for o in (d or {}).get("results", [])]
        return ids[0] if ids else None

    def chercher_octets(self, octets: bytes) -> int | None:
        """0.17.5 : le document dont l'original est ce fichier, cherché par la forme que Paperless garde : celle déjà
        vue sur ce compte d'abord (`empreinte_originale`), l'autre ensuite (MD5 puis SHA-256 au premier appel).
        0.17.6 : la valeur gardée peut porter un préfixe (« sha256:… ») et le filtre `checksum__iexact` compare la valeur
        telle quelle : si `empreinte_originale` a vu un préfixe, on cherche avec le même préfixe ; s'il a vu une valeur
        nue, nue ; sans rien vu, nue d'abord, préfixée ensuite (jusqu'à quatre requêtes, au premier appel seulement)."""
        algos = [("sha256", sha256), ("md5", md5)] if self._forme_vue == "sha256" else [("md5", md5), ("sha256", sha256)]
        if self._prefixe_vu is None:
            formes = [False, True]
        else:
            formes = [self._prefixe_vu]
        for prefixe in formes:
            for nom, calcul in algos:
                doc = self.chercher_empreinte((nom + ":" if prefixe else "") + calcul(octets))
                if doc:
                    return doc
        return None

    def empreinte_originale(self, doc_id: int) -> str | None:
        """Empreinte de l'original gardé par Paperless (`/metadata/`, champ `original_checksum`) : MD5 ou, sur
        Paperless 3.x, SHA-256, éventuellement préfixée ; telle que rendue (comparer avec `meme_empreinte`)."""
        d = self._appel("GET", f"/api/documents/{int(doc_id)}/metadata/") or {}
        valeur = d.get("original_checksum") or None
        f = forme_empreinte(valeur)
        if f:
            self._forme_vue = f[0]
            self._prefixe_vu = bool(_PREFIXE_EMPREINTE.match((valeur or "").strip()))
        return valeur

    def droits(self) -> set[str]:
        """Droits du compte de l'appli (`/api/ui_settings/`, liste `permissions`, ex. « change_document »)."""
        d = self._appel("GET", "/api/ui_settings/") or {}
        return {str(p).split(".")[-1] for p in d.get("permissions") or []}

    def droits_manquants(self, attendus) -> list[str]:
        """Droits attendus par l'appli et absents de son compte (panne du 19/12/2026 : `dime` sans
        « change_document », chaque complément d'étiquette refusé sans bruit)."""
        presents = self.droits()
        return [a for a in attendus if a not in presents]

    def documents(self, etiquette_id: int, champs: str = "id,title,owner,created,added,modified,tags") -> list[dict]:
        """Tous les documents visibles portant cette étiquette (toutes les pages)."""
        res, page = [], 1
        while True:
            d = self._appel("GET", f"/api/documents/?tags__id__all={etiquette_id}&page_size=100&page={page}"
                                   f"&fields={champs}&ordering=added")
            res.extend((d or {}).get("results", []))
            if not (d or {}).get("next") or page >= 50:
                return res
            page += 1

    def document(self, doc_id: int) -> dict:
        return self._appel("GET", f"/api/documents/{int(doc_id)}/")

    def texte(self, doc_id: int) -> str:
        """Texte déjà extrait par Paperless (champ content) : jamais de nouvel OCR côté appli."""
        return (self.document(doc_id) or {}).get("content") or ""

    def telecharger(self, doc_id: int) -> bytes:
        return self._appel("GET", f"/api/documents/{int(doc_id)}/download/?original=true", brut=True)


class FileEnvois:
    """File d'envoi locale : un envoi à la fois, retrouvé par son titre, jamais renvoyé à l'aveugle.

    Chaque élément : cle (unique, choisie par l'appli), source (référence que l'appli sait relire : JAMAIS de copie du
    PDF dans la file), titre (unique dans Paperless), date, type_nom, etiquettes (noms), nom_fichier, etat, document_id,
    essais, erreur, cree_le, parti_le, range_le, prochain_essai.
    Stockage : fichier JSON (chemin=) ou fonctions charger()/sauver(liste) fournies par l'appli (Dîme : son coffre).
    """

    def __init__(self, client: Paperless, *, chemin: str | Path | None = None, charger=None, sauver=None,
                 lire_source=None, apres_range=None, horloge=time.time, dormir=time.sleep, completer=None):
        if chemin is None and (charger is None or sauver is None):
            raise ValueError("chemin, ou charger et sauver, sont nécessaires")
        self.client = client
        self.chemin = Path(chemin) if chemin else None
        self._charger = charger
        self._sauver = sauver
        self.lire_source = lire_source
        self.apres_range = apres_range               # rappel(element) quand un document est rangé (numéro connu)
        self.completer = completer                   # (element) → {type_nom, etiquettes} du moment, avant l'envoi (socle 0.12.3, repris de Dîme 1.6.0)
        self.horloge = horloge
        self.dormir = dormir
        self._verrou = threading.RLock()
        self.dernier_tour: str | None = None
        self.dernier_range: str | None = None
        self.derniere_verification: str | None = None   # socle 0.12.4 : dernière « Vérifier dans Paperless »

    # ---------------------------------------------------------------- stockage
    def _lire(self) -> list[dict]:
        if self._charger is not None:
            return list(self._charger() or [])
        try:
            return json.loads(self.chemin.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return []

    def _ecrire(self, liste: list[dict]) -> None:
        if self._sauver is not None:
            self._sauver(liste)
            return
        self.chemin.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.chemin.with_suffix(".tmp")
        tmp.write_text(json.dumps(liste, ensure_ascii=False, indent=1), encoding="utf-8")
        os.replace(tmp, self.chemin)

    # ---------------------------------------------------------------- lecture
    def elements(self) -> list[dict]:
        with self._verrou:
            return [dict(e) for e in self._lire()]

    def element(self, cle: str) -> dict | None:
        return next((e for e in self.elements() if e["cle"] == cle), None)

    def resume(self) -> dict:
        liste = self.elements()
        compte = {k: 0 for k in ETATS}
        for e in liste:
            compte[e.get("etat", "attente")] = compte.get(e.get("etat", "attente"), 0) + 1
        en_attente = [e for e in liste if e.get("etat") in ("attente", "parti")]
        vieux = min((e["cree_le"] for e in en_attente), default=None)
        signaler = False
        if vieux:
            try:
                signaler = (datetime.now().astimezone() - datetime.fromisoformat(vieux)).total_seconds() > SIGNALER_APRES_S
            except ValueError:
                signaler = False
        return {"compte": compte, "en_attente": len(en_attente), "plus_ancien": vieux, "a_signaler": signaler,
                "dernier_range": self.dernier_range or max((e.get("range_le") or "" for e in liste), default="") or None,
                "dernier_tour": self.dernier_tour,
                "disparus": sum(1 for e in liste if e.get("etat") == "range" and e.get("disparu")),
                "derniere_verification": self.derniere_verification}

    # ---------------------------------------------------------------- écriture
    def ajouter(self, *, cle: str, source: str, titre: str, type_nom: str | None = None, etiquettes=None,
                date: str | None = None, nom_fichier: str | None = None) -> dict:
        """Met un envoi en file. Une clé déjà connue n'est jamais remise (même rangée) : rend l'élément existant.
        socle 0.14.1 : le titre est borné à TITRE_MAX_OCTETS (voir borner_titre)."""
        titre = borner_titre(titre)
        with self._verrou:
            liste = self._lire()
            for e in liste:
                if e["cle"] == cle:
                    return dict(e)
            if any(e["titre"] == titre for e in liste):
                raise ValueError("titre déjà utilisé par un autre envoi : chaque titre doit être unique")
            e = {"cle": cle, "source": source, "titre": titre, "type_nom": type_nom, "etiquettes": list(etiquettes or []),
                 "date": date, "nom_fichier": nom_fichier or f"{cle}.pdf", "etat": "attente", "document_id": None,
                 "essais": 0, "erreur": None, "cree_le": maintenant(), "parti_le": None, "parti_t": None,
                 "range_le": None, "prochain_essai": 0}
            liste.append(e)
            self._ecrire(liste)
            return dict(e)

    def abandonner(self, cle: str) -> None:
        self._modifier(cle, etat="abandon")

    # ---------------------------------------------------------------- disparus (socle 0.12.4)
    def verifier_ranges(self) -> dict:
        """Chaque envoi « rangé » existe-t-il encore dans Paperless ? Un document absent (404 : supprimé, corbeille
        vidée, ou plus visible par ce compte) est marqué `disparu`. Rien n'est renvoyé ici : c'est un geste à part
        (`remettre`), jamais automatique — un document supprimé exprès ne doit pas revenir seul.
        Rend {"verifies": n, "disparus": n, "erreurs": n}. Constaté le 29/11/2026 : corbeille vidée, les applis
        disaient encore « rangé »."""
        bilan = {"verifies": 0, "disparus": 0, "erreurs": 0}
        if not self.client.regle:
            return bilan
        for e in self.elements():
            if e.get("etat") != "range" or not e.get("document_id"):
                continue
            try:
                self.client._appel("GET", f"/api/documents/{int(e['document_id'])}/?fields=id")
                absent = False
            except ErreurPaperless as exc:
                if exc.code != 404:
                    bilan["erreurs"] += 1
                    log.warning("Paperless : vérification du n° %s en échec (%s)", e["document_id"], str(exc)[:120])
                    continue
                absent = True
            except Exception as exc:                     # noqa: BLE001 — panne réseau : le prochain geste réessaie
                bilan["erreurs"] += 1
                log.warning("Paperless : vérification du n° %s en échec (%s : %s)", e["document_id"],
                            type(exc).__name__, str(exc)[:120])
                continue
            bilan["verifies"] += 1
            if absent:
                bilan["disparus"] += 1
            if bool(e.get("disparu")) != absent:
                self._modifier(e["cle"], disparu=absent)
        self.derniere_verification = maintenant()
        return bilan

    def disparus(self) -> list[dict]:
        """Envois rangés que la dernière vérification n'a plus trouvés dans Paperless."""
        return [e for e in self.elements() if e.get("etat") == "range" and e.get("disparu")]

    def remettre(self, cle: str) -> dict | None:
        """Un envoi disparu repart : même clé, même titre, même source. Le tour cherche d'abord le titre (document
        restauré entre-temps : retrouvé, rien en double). None si l'envoi n'est pas un disparu."""
        e = self.element(cle)
        if not e or e.get("etat") != "range" or not e.get("disparu"):
            return None
        return self._modifier(cle, etat="attente", document_id=None, disparu=False, essais=0, erreur=None,
                              parti_le=None, parti_t=None, range_le=None, prochain_essai=0)

    def reprendre(self, cle: str) -> None:
        """Après « à vérifier » : relance la RECHERCHE du titre (jamais un renvoi)."""
        self._modifier(cle, etat="parti", parti_t=self.horloge(), prochain_essai=0, erreur=None)

    def _modifier(self, cle: str, **champs) -> dict | None:
        with self._verrou:
            liste = self._lire()
            for e in liste:
                if e["cle"] == cle:
                    e.update(champs)
                    self._ecrire(liste)
                    return dict(e)
        return None

    # ---------------------------------------------------------------- le tour
    def tour(self) -> dict:
        """Traite la file, un envoi à la fois. Rend {"ranges": n, "erreurs": n}. Ne lève jamais pour un envoi."""
        bilan = {"ranges": 0, "erreurs": 0}
        self.dernier_tour = maintenant()
        if not self.client.regle or self.client.lecture_seule:
            return bilan
        for e in self.elements():
            if e.get("etat") not in ("attente", "parti", "a_verifier") or self.horloge() < (e.get("prochain_essai") or 0):
                continue
            try:
                if self._traiter(e):
                    bilan["ranges"] += 1
            except Exception as exc:                     # noqa: BLE001 — noté sur l'élément, réessayé plus tard
                bilan["erreurs"] += 1
                self._modifier(e["cle"], essais=(e.get("essais") or 0) + 1, erreur=str(exc)[:200],
                               prochain_essai=self.horloge() + REESSAI_S)
        return bilan

    def _ranger(self, e: dict, doc_id: int) -> bool:
        el = self._modifier(e["cle"], etat="range", document_id=int(doc_id), range_le=maintenant(), erreur=None)
        self.dernier_range = maintenant()
        if self.apres_range and el:
            try:
                self.apres_range(el)
            except Exception as ex:                      # noqa: BLE001 — le rappel de l'appli ne bloque pas la file
                log.warning("Paperless : rappel après rangement en échec (%s : %s)", type(ex).__name__, str(ex)[:160])
        return True

    def _retrouver(self, e: dict) -> bool:
        debut = self.horloge()
        while True:
            doc = self._deja_la(e)
            if doc:
                return self._ranger(e, doc)
            if self.horloge() - debut >= ATTENTE_RETROUVER_S:
                return False
            self.dormir(INTERVALLE_RETROUVER_S)

    def _deja_la(self, e: dict) -> int | None:
        """Le document est-il déjà dans Paperless ? Par le titre, puis (0.16.0) par l'empreinte de la source."""
        doc = self.client.chercher_titre(e["titre"])
        for cle in ("md5", "sha256"):                      # enregistrements d'avant 0.17.5 : « md5 » seul
            if not doc and e.get(cle):
                doc = self.client.chercher_empreinte(e[cle])
        return doc

    def _traiter(self, e: dict) -> bool:
        if e.get("etat") in ("parti", "a_verifier"):
            # déjà parti (ou issue inconnue) : on cherche seulement ; jamais de renvoi
            doc = self._deja_la(e)
            if doc:
                return self._ranger(e, doc)
            if e.get("etat") == "a_verifier":
                self._modifier(e["cle"], prochain_essai=self.horloge() + RECHERCHE_A_VERIFIER_S)
            elif self.horloge() - (e.get("parti_t") or 0) > INTROUVABLE_APRES_S:
                self._modifier(e["cle"], etat="a_verifier", prochain_essai=self.horloge() + RECHERCHE_A_VERIFIER_S,
                               erreur="Envoyé, mais introuvable dans Paperless : à vérifier (rien n'est renvoyé).")
            else:
                self._modifier(e["cle"], prochain_essai=self.horloge() + 60)
            return False
        # pas encore parti : le titre est-il déjà là (envoi d'une version précédente, ou posé à la main) ?
        doc = self.client.chercher_titre(e["titre"])
        if doc:
            return self._ranger(e, doc)
        if self.lire_source is None:
            raise RuntimeError("aucune source lisible")
        pdf = self.lire_source(e["source"])
        if not pdf:
            raise RuntimeError("source introuvable")
        empreintes = {"md5": md5(pdf), "sha256": sha256(pdf)}
        if any(e.get(k) != v for k, v in empreintes.items()):
            self._modifier(e["cle"], **empreintes)           # « md5 » reste écrit : les anciens enregistrements le lisent
            e = {**e, **empreintes}
        # 0.16.0 : même fichier déjà rangé (autre titre, autre appli, envoi d'avant un redémarrage) : relié, pas renvoyé
        # 0.17.5 : cherché par la forme que Paperless garde (MD5 ou SHA-256)
        doc = self.client.chercher_octets(pdf)
        if doc:
            return self._ranger(e, doc)
        if not accepte_par_paperless(pdf):
            self._modifier(e["cle"], etat="abandon", refuse=True,
                           erreur="Paperless n'accepte que les PDF et les images : fichier non envoyé.")
            return False
        if self.completer:
            try:
                e = {**e, **{k: v for k, v in (self.completer(e) or {}).items() if v}}
            except Exception as ex:                  # noqa: BLE001 — l'envoi garde les valeurs mises en file
                log.warning("Paperless : complément avant envoi en échec (%s : %s)", type(ex).__name__, str(ex)[:160])
        type_id = self.client.type_document(e["type_nom"]) if e.get("type_nom") else None
        etiquettes = [i for i in (self.client.etiquette(n) for n in e.get("etiquettes") or []) if i]
        try:
            self.client.envoyer_brut(pdf, e["nom_fichier"], e["titre"], e.get("date"), type_id, etiquettes)
        except ErreurPaperless as exc:
            if 400 <= exc.code < 500 and exc.code not in REFUS_REESSAYABLES and exc.code not in (401, 403):
                # refus définitif (type de fichier, champ) : noté avec le message de Paperless, jamais réessayé
                self._modifier(e["cle"], etat="abandon", refuse=True, erreur=str(exc)[:200],
                               essais=(e.get("essais") or 0) + 1)
                return False
            raise
        except OSError as exc:
            if _connexion_refusee(exc):
                raise                                    # pas arrivé : réessayé plus tard
            # délai dépassé ou coupure pendant l'envoi : il est peut-être arrivé ; on cherche, on ne renvoie pas
            self._modifier(e["cle"], etat="parti", parti_le=maintenant(), parti_t=self.horloge(),
                           essais=(e.get("essais") or 0) + 1, prochain_essai=self.horloge() + 60,
                           erreur=f"Issue de l'envoi inconnue ({type(exc).__name__}) : recherche, sans renvoi.")
            return False
        self._modifier(e["cle"], etat="parti", parti_le=maintenant(), parti_t=self.horloge(),
                       essais=(e.get("essais") or 0) + 1, erreur=None)
        e = dict(e, etat="parti")
        return self._retrouver(e)


def declarer_service(services, client: Paperless, file: FileEnvois | None, *, lit: str, ecrit: str, reglage: str):
    """Fiche « Connexion » Paperless (contrat 3 de maison.py). L'essai lit une page ; le détail dit la file d'envoi."""

    def essai():
        ok, detail = client.essai()
        if file is not None:
            r = file.resume()
            morceaux = [detail] if detail else []
            if r["en_attente"]:
                morceaux.append(f"{r['en_attente']} envoi(s) en attente" + (" depuis plus de 24 h." if r["a_signaler"] else "."))
            if r["compte"].get("a_verifier"):
                morceaux.append(f"{r['compte']['a_verifier']} à vérifier.")
            detail = " ".join(morceaux) or None
        return ok, detail

    services.ajouter("paperless", "Paperless", lit=lit, ecrit=ecrit, regle=lambda: client.regle, essai=essai,
                     reglage=reglage,
                     derniere_ecriture=(lambda: file.resume()["dernier_range"]) if file is not None else None)
    return services
# empreinte: 045932e777f8fd6a
