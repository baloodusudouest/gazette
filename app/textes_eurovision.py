"""0.38 : réécriture par l'IA du PC des gros titres et des remarques de « Good Evening Europe! ». Règles pures (aucune
lecture, aucun appel) : les tons, le dossier de la soirée envoyé à l'IA (scores, chansons, pays, artistes, commentaires des
invités) et la consigne d'un texte. L'IA propose, rien ne change sans un choix ; le texte calculé reste toujours là.
Les commentaires des invités ne sont jamais réécrits : ce sont leurs mots. La photo d'un invité ne part jamais."""
from __future__ import annotations

from . import eurovision as E

NOMBRE = 3
MAXI_DOSSIER = 5000          # caractères : le dossier doit tenir dans le contexte du modèle
TONS = {
    "tabloid": ("Tabloïd moqueur", "tabloïd moqueur, façon presse people : faux scoop, exagération, jeux de mots ; piquant "
                                   "mais toujours gentil avec les invités"),
    "tele": ("Commentateur télé", "commentateur télé de l'Eurovision : enthousiaste, comme en direct, avec du souffle et des "
                                  "superlatifs"),
    "sobre": ("Sobre", "sobre : clair et factuel, sans exagération ni point d'exclamation"),
}


def _rang(x) -> str:
    return E.rang(x) if x is not None else "non classé"


def _chanson(c: dict) -> str:
    qui = f"{c.get('pays', '?')} — « {c.get('titre') or '?'} » par {c.get('artiste') or '?'}"
    m, o = c.get("maison") or {}, c.get("officiel") or {}
    morceaux = [f"chez nous {_rang(m.get('rang'))} ({m.get('points', 0)} points)"]
    if o.get("rang") is not None:
        detail = ", ".join(f"{n} {o[k]}" for k, n in (("jury", "jury"), ("public", "public")) if o.get(k) is not None)
        morceaux.append(f"en Europe {E.rang(o['rang'])}" + (f" ({detail})" if detail else ""))
    elif o.get("qualifie") is not None:
        morceaux.append("qualifiée" if o["qualifie"] else "éliminée")
    return f"- {qui} : " + " ; ".join(morceaux)


def faits(j: dict) -> str:
    """Les faits du dossier, sans les commentaires et sans borne : s'ils changent d'une version du résultat à l'autre, un
    texte réécrit peut être devenu faux."""
    s = j.get("soiree") or {}
    ch, noms = E.chansons(j), E.prenoms(j)
    pays = lambda ids: ", ".join((ch.get(int(c)) or {}).get("pays", "?") for c in ids)      # noqa: E731
    lignes = [f"DOSSIER DE LA SOIRÉE : {s.get('nom') or 'soirée'} ({s.get('concours') or 'Eurovision'} {s.get('annee') or ''}, "
              f"{s.get('type') or ''}{', ' + E.date_longue(s['date']) if s.get('date') else ''})"]
    une = E.invite_une(j)
    if E.livret(j) == "qualifies":
        demi = j.get("demi") or {}
        lignes += [f"- {noms.get(int(f['invite']), '?')} : {f.get('trouves')} qualifiés trouvés sur {f.get('sur') or 10}"
                   for f in demi.get("flair") or []]
        for cle, titre in (("pleure", "Aimés chez nous et éliminés"), ("deteste", "Détestés chez nous et qualifiés")):
            if demi.get(cle):
                lignes.append(f"{titre} : {pays(demi[cle])}")
    else:
        if une:
            lignes.append(f"Le plus proche du vrai classement : {une['prenom']} ({E.ecart_clair(une.get('ecart'))})")
        lignes += [f"- {noms.get(int(x['invite']), '?')} : écart moyen {E.places(x.get('ecart_moyen'))}"
                   for x in j.get("palmares") or [] if x.get("complet")]
        for cle, titre in (("podium_maison", "Notre podium"), ("podium_officiel", "Le vrai podium"),
                           ("mieux_devines", "Les mieux devinés"), ("plus_rates", "Les plus ratés")):
            if j.get(cle):
                lignes.append(f"{titre} : {pays(j[cle][:3])}")
    duos = [" et ".join(noms.get(int(i), "?") for i in d.get("invites") or []) for d in j.get("duos") or []]
    if duos:
        lignes.append("Jumeaux de vote : " + " ; ".join(duos))
    lignes.append("Les chansons (notre classement de la maison d'abord) :")
    ordre = sorted(ch.values(), key=lambda c: (c.get("maison") or {}).get("rang") or 999)
    return "\n".join(lignes + [_chanson(c) for c in ordre])


def dossier(j: dict, refuses: list[str] | None = None) -> str:
    """Le dossier de la soirée, borné à MAXI_DOSSIER caractères : d'abord les scores, puis les commentaires qui tiennent."""
    ch, noms = E.chansons(j), E.prenoms(j)
    texte = faits(j)[:MAXI_DOSSIER]
    avis = []
    reste = MAXI_DOSSIER - len(texte) - 40
    for c in E.commentaires_possibles(j):
        if c["cle"] in (refuses or []):
            continue
        cite = c["texte"].replace("«", '"').replace("»", '"')     # une citation ne peut pas fermer ses guillemets
        ligne = f"- {noms.get(int(c['invite']), '?')} sur {(ch.get(int(c['chanson'])) or {}).get('pays', '?')} : « {cite} »"
        if len(ligne) + 1 > reste:
            continue
        reste -= len(ligne) + 1
        avis.append(ligne)
    return texte + ("\nCommentaires des invités :\n" + "\n".join(avis) if avis else "")


def consigne(j: dict, texte: dict, ton: str, refuses: list[str] | None = None) -> str:
    """La demande pour UN texte du livret (`texte` : {nom, sorte, actuel, maxi}), avec le ton choisi."""
    quoi = ("C'est un GROS TITRE : court, percutant, sans point final." if texte["sorte"] == "titre"
            else "C'est une remarque de la rédaction : une ou deux phrases.")
    return (f"{dossier(j, refuses)}\n\nTexte à réécrire ({texte['nom']}) : « {texte['actuel']} »\n{quoi}\n"
            f"Ton voulu : {TONS[ton][1]}.\n"
            f"Écris {NOMBRE} versions différentes de ce texte, {texte['maxi']} caractères au plus chacune, espaces compris. "
            "Appuie-toi sur les scores, les chansons et les commentaires du dossier. N'invente aucun chiffre, aucun pays, "
            "aucune chanson ni aucun prénom. Quand tu ne sais pas si un invité est une femme ou un homme, évite l'accord. "
            "Aucune moquerie du physique. Pas d'emoji.\n"
            f"Réponds seulement par les {NOMBRE} versions, une par ligne, numérotées 1. à {NOMBRE}.")
