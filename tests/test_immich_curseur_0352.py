"""0.35.2 : recherches Immich en forme structurée (filter + cursor), valables en 3.4 et en 4.0 ; lecture seule gardée."""
import pytest

from app import immich as I
from tests.test_recidive import Refus400, _faux_immich, verifier_recherche

CAM = "11111111-aaaa"


def _photos(n):
    return {CAM: [{"id": f"p{i:03d}", "date": "2020-05-%02d" % (1 + i % 28)} for i in range(n)]}


def _immich(lire, tmp_path):
    return I.Immich("http://immich", "cle", tmp_path, lire=lire)


def test_pagination_par_curseur(tmp_path, monkeypatch):
    lire = _faux_immich(_photos(7), taille_page=3)
    corps_vus = []
    def espion(m, c, corps=None):
        if c == "/search/metadata":
            corps_vus.append(corps)
        return lire(m, c, corps)
    ph = _immich(espion, tmp_path).toutes(CAM)
    assert len(ph) == 7 and len({p["id"] for p in ph}) == 7
    assert len(corps_vus) == 3                                   # 3 + 3 + 1 photos
    assert "cursor" not in corps_vus[0]                          # pas de curseur au premier appel
    assert [c["cursor"] for c in corps_vus[1:]] == ["3", "6"]    # ensuite : nextCursor de la réponse précédente


def test_aucun_champ_a_plat_et_traductions(tmp_path):
    lire = _faux_immich(_photos(2))
    vus = []
    def espion(m, c, corps=None):
        if c == "/search/metadata":
            vus.append(corps)
        return lire(m, c, corps)
    i = _immich(espion, tmp_path)
    i.photos(CAM, "2020-05-01", "2020-06-01")
    i.toutes(CAM)
    for corps in vus:
        assert not (I_A_PLAT & set(corps)), corps
        assert set(corps) <= {"filter", "size", "cursor"}
        assert corps["filter"]["type"] == {"eq": "IMAGE"} and corps["filter"]["trashedAt"] == {"eq": None}
        assert corps["filter"]["personIds"] == {"all": [CAM]}
    assert vus[0]["filter"]["takenAt"] == {"gte": "2020-05-01T00:00:00.000Z", "lt": "2020-06-01T00:00:00.000Z"}
    assert "takenAt" not in vus[1]["filter"]


I_A_PLAT = {"page", "personIds", "tagIds", "albumIds", "libraryId", "type", "withDeleted", "takenAfter", "takenBefore",
            "isVisible", "nextPage"}


def test_le_faux_immich_refuse_le_melange():
    with pytest.raises(Refus400):
        verifier_recherche({"filter": {"type": {"eq": "IMAGE"}}, "withDeleted": False})
    with pytest.raises(Refus400):
        verifier_recherche({"filter": {"type": {"eq": "IMAGE"}}, "page": 1})
    with pytest.raises(Refus400):
        verifier_recherche({"filter": {"personIds": [CAM]}, "cursor": "x", "personIds": [CAM]})
    with pytest.raises(Refus400):
        verifier_recherche({"filter": {"inconnu": {"eq": 1}}})
    verifier_recherche({"filter": {"type": {"eq": "IMAGE"}}, "size": 5, "cursor": "x"})


def test_lecture_seule_immich(tmp_path):
    """Gazette n'écrit jamais dans Immich : seulement des GET et la recherche (POST de lecture)."""
    base = _faux_immich(_photos(3) | {}, tags=True)
    vus = []
    def espion(m, c, corps=None):
        vus.append((m, c))
        return base(m, c, corps)
    i = _immich(espion, tmp_path)
    i.photos(CAM, "2020-01-01", "2021-01-01")
    i.scandales(CAM)
    i.apercu("aaaaaaaa-0001")
    assert vus
    for m, c in vus:
        assert m == "GET" or (m == "POST" and c == "/search/metadata"), (m, c)
