"""Aides de test pour le Journal commun (0.37.0) : relire toutes les lignes, poser une ligne de l'ancienne table `journal`."""
from __future__ import annotations

from datetime import datetime


def lignes(client, origine: str = "") -> list[dict]:
    """Toutes les lignes du Journal commun (GET /api/journal, toutes les pages), la plus récente d'abord."""
    res, page = [], 1
    while True:
        r = client.get("/api/journal", params={"page": page, **({"origine": origine} if origine else {})}).json()
        res += r["lignes"]
        if page >= r["pages"]:
            return res
        page += 1


def phrases(client, origine: str = "") -> list[str]:
    return [x["phrase"] for x in lignes(client, origine)]


def nombre(client) -> int:
    return client.get("/api/journal").json()["total"]


def poser_ancienne_ligne(base, geste: str, personne_id: int | None, detail: str, le: str | None = None) -> int:
    """Écrit une ligne dans l'ANCIENNE table `journal` (ce que faisait `Base.noter` avant la 0.37.0)."""
    with base._verrou, base._c:
        cur = base._c.execute("INSERT INTO journal (le, geste, personne_id, detail) VALUES (?,?,?,?)",
                              (le or datetime.now().isoformat(timespec="seconds"), geste, personne_id, detail))
    return cur.lastrowid
