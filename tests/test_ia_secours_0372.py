"""0.37.2 : IA du PC par le Wi-Fi, puis par le câble seulement si la connexion échoue."""
import httpx
import pytest

from app import ia_adresses
from app.ollama import MODELE, ErreurOllama, Ollama

WIFI, CABLE = "http://pc-wifi:11434", "http://pc-cable:11434"
COUPE = httpx.ConnectError("[Errno 113] No route to host")


def faux(pannes: dict):
    ia_adresses._memoire.clear()
    appels: list[tuple[str, str]] = []

    def fabrique(url):
        def lire(chemin, corps):
            hote = url.split("//")[1].split(":")[0]
            appels.append((hote, chemin))
            exc = pannes.get((hote, chemin)) or pannes.get(hote)
            if exc:
                raise exc
            if chemin == "/api/tags":
                return {"models": [{"name": MODELE}]}
            return {"response": "1. La sieste du siècle"}
        return lire

    return Ollama(WIFI, secours=CABLE, fabrique=fabrique), appels


def test_principale_ok_secours_jamais_appelee():
    ia, appels = faux({})
    ia._brut("p", 1)
    assert {h for h, _ in appels} == {"pc-wifi"}


def test_principale_coupee_puis_memoire():
    ia, appels = faux({"pc-wifi": COUPE})
    ia._brut("p", 1)
    assert appels == [("pc-wifi", "/api/tags"), ("pc-cable", "/api/tags"), ("pc-cable", "/api/generate")]
    appels.clear()
    ia._brut("p", 1)
    assert {h for h, _ in appels} == {"pc-cable"}


@pytest.mark.parametrize("panne", [ErreurOllama(500, "mémoire"), httpx.ReadTimeout("lent")])
def test_erreur_http_ou_generation_lente_sans_secours(panne):
    ia, appels = faux({("pc-wifi", "/api/generate"): panne})
    with pytest.raises(RuntimeError):
        ia._brut("p", 1)
    assert appels == [("pc-wifi", "/api/tags"), ("pc-wifi", "/api/generate")]


def test_les_deux_coupees_et_verifier():
    pannes: dict = {}
    ia, _ = faux(pannes)
    assert ia.sonder() == {"ok": True, "detail": f"PC prêt ({MODELE}), par le Wi-Fi"}
    pannes["pc-wifi"] = COUPE
    assert ia.sonder()["detail"] == f"PC prêt ({MODELE}), par le câble (secours)"
    pannes["pc-cable"] = COUPE
    assert ia.sonder() == {"ok": False, "detail": "PC injoignable par le Wi-Fi ni par le câble ([Errno 113] No route to host)"}
    with pytest.raises(RuntimeError, match="PC injoignable par le Wi-Fi ni par le câble"):
        ia._brut("p", 1)
