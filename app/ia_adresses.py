"""IA du PC joignable par deux chemins : le Wi-Fi (adresse principale) puis, seulement sur une ERREUR DE CONNEXION, le
câble (adresse de secours, facultative). Une réponse d'Ollama (même en erreur, ou modèle absent) ou un délai de
génération dépassé ne font jamais passer au câble : la même question ne part pas deux fois au même PC. L'adresse est
choisie par une courte sonde (GET /api/tags, connexion en 3 s), puis la demande part une seule fois ; celle qui a répondu
est essayée en premier pendant cinq minutes. Sans adresse de secours, rien ne change (aucune sonde)."""
from __future__ import annotations

import http.client
import time
import urllib.error

import httpx

MEMOIRE_S = 300
CONNEXION_S = 3
NI_L_UN_NI_L_AUTRE = "PC injoignable par le Wi-Fi ni par le câble"

_memoire: dict[tuple[str, str], tuple[str, float]] = {}       # (principale, secours) -> (celle qui a répondu, quand)


def est_coupure(exc: BaseException) -> bool:
    """La connexion elle-même a échoué (injoignable, refus, délai de connexion)."""
    if isinstance(exc, (httpx.ConnectError, httpx.ConnectTimeout)):
        return True
    if isinstance(exc, urllib.error.HTTPError):
        return False
    if isinstance(exc, urllib.error.URLError):
        return True
    # OSError nue : pas un délai une fois relié, ni une coupure pendant la réponse (RemoteDisconnected)
    return isinstance(exc, OSError) and not isinstance(exc, (TimeoutError, http.client.HTTPException))


class DeuxCoupees(OSError):
    """Ni le Wi-Fi ni le câble : la phrase à montrer, le détail technique entre parenthèses."""

    def __init__(self, cause: BaseException):
        detail = (str(getattr(cause, "reason", cause)).strip().splitlines() or [""])[0][:60] or type(cause).__name__
        super().__init__(f"{NI_L_UN_NI_L_AUTRE} ({detail})")


class Adresses:
    def __init__(self, principale: str, secours: str = "", horloge=time.monotonic):
        self.principale = (principale or "").strip().rstrip("/")
        self.secours = (secours or "").strip().rstrip("/")
        if not self.principale or self.secours == self.principale:
            self.secours = ""
        self.horloge = horloge

    @property
    def _cle(self) -> tuple[str, str]:
        return self.principale, self.secours

    def ordre(self) -> list[str]:
        if not self.secours:
            return [self.principale]
        garde = _memoire.get(self._cle)
        if garde and garde[0] == self.secours and self.horloge() - garde[1] < MEMOIRE_S:
            return [self.secours, self.principale]
        return [self.principale, self.secours]

    def retenir(self, url: str) -> None:
        """Garde l'adresse qui a répondu ; l'échéance court depuis qu'elle a pris la main (puis retour à la principale)."""
        garde = _memoire.get(self._cle)
        if not (garde and garde[0] == url and self.horloge() - garde[1] < MEMOIRE_S):
            _memoire[self._cle] = (url, self.horloge())

    def voie(self, url: str) -> str:
        return "par le câble (secours)" if url == self.secours else "par le Wi-Fi"

    def choisir(self, sonde) -> str:
        """L'adresse à employer. `sonde(url)` lève une exception si elle échoue. Les deux coupées : la dernière erreur."""
        if not self.secours:
            return self.principale
        derniere = None
        for url in self.ordre():
            try:
                sonde(url)
            except Exception as exc:                  # noqa: BLE001 — seule une coupure fait changer de chemin
                if est_coupure(exc):
                    derniere = exc
                    continue
            self.retenir(url)
            return url
        _memoire.pop(self._cle, None)
        raise DeuxCoupees(derniere) from derniere

    def verifier(self, sonde, toutes: bool = False):
        """Sonde la principale puis le secours. Rend (choisie, essais) : chaque essai est (url, résultat, exception) ;
        `choisie` est le premier qui a répondu (même en erreur), None si les deux sont coupés. `toutes` : sonder aussi
        l'autre chemin quand le premier répond (« Vérifier » d'une fiche)."""
        choisie, essais = None, []
        for url in (self.ordre() if not toutes else [self.principale, self.secours]):
            try:
                essai = (url, sonde(url), None)
            except Exception as exc:                  # noqa: BLE001
                essai = (url, None, exc)
            essais.append(essai)
            if choisie is None and (essai[2] is None or not est_coupure(essai[2])):
                choisie = essai
                if not toutes:
                    break
        if choisie:
            self.retenir(choisie[0])
        else:
            _memoire.pop(self._cle, None)
        return choisie, essais
