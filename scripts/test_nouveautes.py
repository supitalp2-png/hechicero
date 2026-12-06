#!/usr/bin/env python3
"""
test_nouveautes.py — Tests de DÉCISION du dossier « Nouveautés » (TICKET-158).

Sans Pi, sans Apache, sans base réelle : on donne des catalogues, des écoutes et
des dates, et on vérifie ce que les règles concluent. Chaque règle validée par
Thomas le 2026-12-06 a au moins un test qui échouerait si on la cassait.
"""
from __future__ import annotations

import json
import sys
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import nouveautes as nv   # noqa: E402

ok = 0
ko = 0


def verifie(nom: str, condition: bool, detail: str = "") -> None:
    global ok, ko
    if condition:
        ok += 1
    else:
        ko += 1
        print(f"  ❌ {nom}" + (f" — {detail}" if detail else ""))


T0 = datetime(2026, 12, 6, 10, 0, 0)
J = timedelta(days=1)


def ep(eid, publie=None, present=True):
    return {"id": eid, "publie": publie, "present": present}


def arrivee(index, pid, eid):
    return index["podcasts"][pid]["episodes"].get(eid, {}).get("arrivee")


# ── 1. Un podcast ajouté aujourd'hui n'entre que par ses 3 plus récents ─────────
cat = [{"id": "odys", "episodes": [ep(f"e{i}", T0 - i * 7 * J) for i in range(10)]}]
idx, st = nv.indexer({}, cat, T0)
nouveaux = sorted(e for e, i in idx["podcasts"]["odys"]["episodes"].items() if i["arrivee"])
verifie("nouveau podcast : 3 épisodes les plus récents", nouveaux == ["e0", "e1", "e2"], str(nouveaux))
verifie("nouveau podcast : le reste en archive", st["episodes_archive"] == 7, str(st))
verifie("nouveau podcast : premiere_vue = maintenant",
        idx["podcasts"]["odys"]["premiere_vue"] == nv.iso(T0))

# Un épisode sans date de publication ne passe pas devant un épisode daté.
cat = [{"id": "p", "episodes": [ep("sans_date", None)] +
        [ep(f"d{i}", T0 - i * J) for i in range(3)]}]
idx, _ = nv.indexer({}, cat, T0)
verifie("sans date de publication : jamais promu avant un épisode daté",
        arrivee(idx, "p", "sans_date") is None)

# Un épisode pas encore téléchargé n'est pas indexé (pas jouable).
cat = [{"id": "p", "episodes": [ep("ok", T0), ep("absent", T0, present=False)]}]
idx, _ = nv.indexer({}, cat, T0)
verifie("épisode non téléchargé : pas indexé",
        "absent" not in idx["podcasts"]["p"]["episodes"])

# ── 2. Podcast connu : un épisode qui arrive est nouveau POUR LUI ───────────────
base = {"podcasts": {"p": {"premiere_vue": nv.iso(T0 - 100 * J),
                           "episodes": {"vieux": {"arrivee": None, "publie": None}}}}}
cat = [{"id": "p", "episodes": [ep("vieux"), ep("frais", T0 - 2 * J),
                                ep("ancien_jamais_eu", T0 - 1200 * J), ep("sans_date", None)]}]
idx, _ = nv.indexer(base, cat, T0)
verifie("podcast connu : épisode frais daté à l'arrivée", arrivee(idx, "p", "frais") == nv.iso(T0))
# Cas réel : 10 « Enquêtes au pays de l'étrange » publiées en 2019-2022, arrivées le
# 30 octobre 2026. Jamais écoutées : ce sont des nouveautés pour lui.
verifie("podcast connu : vieil épisode jamais eu = nouveau (date de publication ignorée)",
        arrivee(idx, "p", "ancien_jamais_eu") == nv.iso(T0))
verifie("podcast connu : épisode sans date = nouveau", arrivee(idx, "p", "sans_date") == nv.iso(T0))
verifie("podcast connu : épisode déjà indexé inchangé", arrivee(idx, "p", "vieux") is None)
idx_connu = idx

# Arrivée en bloc : jusqu'à 5 d'un coup, tous nouveaux (une mini-série) ; au-delà,
# seulement les 3 plus récents (renommage d'identifiants, retéléchargement, sous-série).
base5 = {"podcasts": {"p": {"premiere_vue": None, "episodes": {}}}}
cinq = [{"id": "p", "episodes": [ep(f"m{i}", T0 - i * J) for i in range(5)]}]
idx, _ = nv.indexer(base5, cinq, T0)
verifie("bloc : 5 épisodes d'un coup = tous nouveaux (mini-série)",
        all(arrivee(idx, "p", f"m{i}") for i in range(5)))
dix = [{"id": "p", "episodes": [ep(f"b{i}", T0 - i * J) for i in range(10)]}]
idx, st = nv.indexer(base5, dix, T0)
retenus = sorted(f"b{i}" for i in range(10) if arrivee(idx, "p", f"b{i}"))
verifie("bloc : 10 d'un coup = 3 plus récents seulement", retenus == ["b0", "b1", "b2"], str(retenus))
verifie("indexer ne modifie pas l'index reçu",
        "frais" not in base["podcasts"]["p"]["episodes"])

# Un épisode disparu du catalogue reste dans l'index (purgé puis retéléchargé ≠ nouveau).
idx2, _ = nv.indexer(idx_connu, [{"id": "p", "episodes": [ep("vieux")]}], T0 + J)
verifie("épisode disparu du catalogue : conservé dans l'index",
        "frais" in idx2["podcasts"]["p"]["episodes"])
idx3, _ = nv.indexer(idx2, [{"id": "p", "episodes": [ep("frais", T0 - 2 * J)]}], T0 + 30 * J)
verifie("épisode retéléchargé : garde sa date d'arrivée d'origine",
        arrivee(idx3, "p", "frais") == nv.iso(T0))

# ── 3. Construction initiale depuis les dates de fichier ───────────────────────
# Cas réel des Odyssées du Louvre : 15 fichiers le 23 juin, 1 le 30 octobre.
juin, octobre = datetime(2026, 6, 23, 3, 0), datetime(2026, 10, 30, 3, 0)
eps = [ep(f"j{i}", juin - i * 30 * J) for i in range(15)] + [ep("oct", datetime(2026, 10, 29))]
mt = {f"j{i}": juin + timedelta(minutes=i) for i in range(15)}
mt["oct"] = octobre
idx, _ = nv.indexer({}, [{"id": "louvre", "episodes": eps}], T0, lambda p, e: mt[e])
gardes = sorted(e for e in mt if e.startswith("j") and arrivee(idx, "louvre", e))
verifie("construction : lot initial = 3 plus récents", gardes == ["j0", "j1", "j2"], str(gardes))
verifie("construction : épisode arrivé après le lot daté par son fichier",
        arrivee(idx, "louvre", "oct") == nv.iso(octobre))
verifie("construction : premiere_vue = premier fichier",
        idx["podcasts"]["louvre"]["premiere_vue"] == nv.iso(juin))

# Après le lot initial, la règle du bloc s'applique jour par jour. Cas réel des
# Odyssées : 91 fichiers retéléchargés le 17 juillet, 10 « Enquêtes » le 30 octobre.
eps = [ep("init", juin)] + [ep(f"r{i}", datetime(2022, 1, 1) + i * J) for i in range(10)] \
      + [ep("seul", datetime(2021, 5, 1))]
mt3 = {"init": juin, "seul": datetime(2026, 11, 2)}
mt3.update({f"r{i}": octobre + timedelta(minutes=i) for i in range(10)})
idx, _ = nv.indexer({}, [{"id": "p", "episodes": eps}], T0, lambda p, e: mt3[e])
retenus = sorted(f"r{i}" for i in range(10) if arrivee(idx, "p", f"r{i}"))
verifie("construction : 10 fichiers le même jour = bloc, 3 plus récents",
        retenus == ["r7", "r8", "r9"], str(retenus))
verifie("construction : un fichier isolé un autre jour = nouveau, même publié en 2021",
        arrivee(idx, "p", "seul") == nv.iso(datetime(2026, 11, 2)))

# ── 4. La liste : langue, fenêtre, écoute, tri, plafond ────────────────────────
def data_de(*podcasts):
    return {"podcasts": [{"id": pid, "titre": pid.upper(), "langue": lang, "image": f"{pid}.jpg",
                          "chapitres": [{"id": e, "titre": e, "audio": f"/podcasts/{pid}/{e}.mp3",
                                         "duree": 600} for e in eps]}
                         for pid, lang, eps in podcasts]}


def index_de(arrivees):
    out = {"podcasts": {}}
    for (pid, eid), a in arrivees.items():
        out["podcasts"].setdefault(pid, {"premiere_vue": None, "episodes": {}})
        out["podcasts"][pid]["episodes"][eid] = {"arrivee": nv.iso(a), "publie": None}
    return out


data = data_de(("fr1", "fr", ["a", "b"]), ("es1", "es", ["c"]))
idx = index_de({("fr1", "a"): T0 - J, ("fr1", "b"): T0 - 2 * J, ("es1", "c"): T0 - J})
r = nv.lister(idx, data, {}, "fr", T0)
verifie("langue : seuls les podcasts français côté fr",
        {i["podcast_id"] for i in r["items"]} == {"fr1"}, str(r["items"]))
r = nv.lister(idx, data, {}, "es", T0)
verifie("langue : seuls les podcasts espagnols côté es",
        [i["episode_id"] for i in r["items"]] == ["c"])
# Z13 : un podcast qui déclarerait `language` au lieu de `langue` ne doit pas être
# rangé en français par défaut.
data_mauvais = {"podcasts": [{"id": "x", "language": "es", "chapitres":
                              [{"id": "c", "audio": "/a.mp3", "duree": 10}]}]}
r = nv.lister(index_de({("x", "c"): T0}), data_mauvais, {}, "fr", T0)
verifie("Z13 : champ de langue absent → jamais rangé en français par défaut", r["total"] == 0)

# Fenêtre en mois calendaires.
idx = index_de({("fr1", "a"): datetime(2026, 11, 7), ("fr1", "b"): datetime(2026, 11, 5)})
verifie("fenêtre 1 mois : le 7 nov entre, le 5 nov non (au 6 déc)",
        [i["episode_id"] for i in nv.lister(idx, data, {}, "fr", T0, mois=1)["items"]] == ["a"])
verifie("fenêtre 2 mois : les deux entrent",
        nv.lister(idx, data, {}, "fr", T0, mois=2)["total"] == 2)
verifie("fenêtre invalide → 1 mois", nv.lister(idx, data, {}, "fr", T0, mois=7)["mois"] == 1)
verifie("31 mars - 1 mois = dernier jour de février",
        nv.soustraire_mois(datetime(2026, 3, 31), 1) == datetime(2026, 2, 28))
verifie("15 janvier - 2 mois = 15 novembre de l'année d'avant",
        nv.soustraire_mois(datetime(2027, 1, 15), 2) == datetime(2026, 11, 15))

# Seuil d'écoute : 80 % de 600 s = 480 s.
idx = index_de({("fr1", "a"): T0 - J, ("fr1", "b"): T0 - J})
r = nv.lister(idx, data, {("fr1", "a"): (479.0, False), ("fr1", "b"): (480.0, False)}, "fr", T0)
verifie("écoute : 79,8 % reste, 80 % sort", [i["episode_id"] for i in r["items"]] == ["a"])
r = nv.lister(idx, data, {("fr1", "a"): (5.0, True)}, "fr", T0)
verifie("écoute : `completed` sort même avec peu de secondes",
        [i["episode_id"] for i in r["items"]] == ["b"])
verifie("écoute : durée inconnue et non complété = reste", nv.est_ecoute(None, (9999, False)) is False)
verifie("écoute : aucune écoute = reste", nv.est_ecoute(600, None) is False)
verifie("écoute : appui par erreur (3 s) = reste", nv.est_ecoute(600, (3, False)) is False)

# Tri et plafond.
eps = [f"e{i:02d}" for i in range(25)]
data = data_de(("fr1", "fr", eps))
idx = index_de({("fr1", e): T0 - i * timedelta(hours=1) for i, e in enumerate(eps)})
r = nv.lister(idx, data, {}, "fr", T0, ordre="recent")
verifie("plafond : 20 affichés", len(r["items"]) == 20, str(len(r["items"])))
verifie("plafond : total = tout le tampon (25)", r["total"] == 25)
verifie("ordre recent : le plus récent en premier", r["items"][0]["episode_id"] == "e00")
r = nv.lister(idx, data, {}, "fr", T0, ordre="ancien")
verifie("ordre ancien : le plus ancien en premier", r["items"][0]["episode_id"] == "e24")
verifie("ordre invalide → recent", nv.lister(idx, data, {}, "fr", T0, ordre="x")["ordre"] == "recent")
ecoutes = {("fr1", e): (600, False) for e in eps[:5]}
r = nv.lister(idx, data, ecoutes, "fr", T0)
verifie("tampon : quand il écoute, les suivants remontent dans les 20",
        r["items"][-1]["episode_id"] == "e24" and r["total"] == 20)

# Épisode retiré du catalogue ou sans audio : absent de la liste.
data = data_de(("fr1", "fr", ["a"]))
data["podcasts"][0]["chapitres"].append({"id": "vide", "titre": "v", "audio": "", "duree": 10})
idx = index_de({("fr1", "a"): T0, ("fr1", "vide"): T0, ("fr1", "parti"): T0})
verifie("épisode sans audio ou disparu : exclu",
        [i["episode_id"] for i in nv.lister(idx, data, {}, "fr", T0)["items"]] == ["a"])
# Archive (arrivee null) : jamais listée.
idx["podcasts"]["fr1"]["episodes"]["a"]["arrivee"] = None
verifie("archive : jamais listée", nv.lister(idx, data, {}, "fr", T0)["total"] == 0)

# ── 5. Marquage manuel (retour dans Nouveautés) ────────────────────────────────
base = {"podcasts": {"odys": {"premiere_vue": None, "episodes": {
    "camille": {"arrivee": None, "publie": "2026-07-24T04:42:00"},
    "alice": {"arrivee": "2026-07-17T03:00:00", "publie": "2026-07-23T04:42:00"}}}}}
idx, marques, refuses = nv.marquer(base, "odys", ["camille", "alice", "pas_telecharge"], T0)
verifie("marquer : date d'arrivée remise à maintenant",
        arrivee(idx, "odys", "camille") == nv.iso(T0) and arrivee(idx, "odys", "alice") == nv.iso(T0))
verifie("marquer : épisode inconnu refusé, pas créé",
        refuses == ["pas_telecharge"] and "pas_telecharge" not in idx["podcasts"]["odys"]["episodes"])
verifie("marquer : trace du marquage conservée",
        idx["podcasts"]["odys"]["episodes"]["camille"].get("marque") == nv.iso(T0))
verifie("marquer : ne modifie pas l'index reçu",
        base["podcasts"]["odys"]["episodes"]["camille"]["arrivee"] is None)
data = data_de(("odys", "fr", ["camille", "alice"]))
verifie("marquer : les épisodes marqués apparaissent dans la liste",
        nv.lister(idx, data, {}, "fr", T0)["total"] == 2)
verifie("marquer : podcast inconnu → tout refusé",
        nv.marquer(base, "inconnu", ["x"], T0)[2] == ["x"])

# ── 6. Entrées / sorties ───────────────────────────────────────────────────────
with tempfile.TemporaryDirectory() as d:
    p = Path(d) / "arrivees.json"
    nv.ecrire_atomique(p, {"version": 1, "podcasts": {"é": {}}})
    verifie("écriture atomique : relisible, accents conservés",
            json.loads(p.read_text(encoding="utf-8"))["podcasts"] == {"é": {}})
    verifie("écriture atomique : pas de fichier temporaire résiduel",
            not (Path(d) / "arrivees.json.tmp").exists())
    verifie("base de suivi absente → None, pas « rien d'écouté »",
            nv.ecoutes_depuis_db(Path(d) / "absente.db") is None)
    verifie("base de suivi absente → aucun fichier créé", not (Path(d) / "absente.db").exists())

verifie("date RSS lue en heure locale",
        nv.lire_rss("Fri, 07 May 2021 19:37:20 GMT") is not None)
verifie("date RSS illisible → None", nv.lire_rss("n'importe quoi") is None)

print(f"\n{ok} test(s) OK, {ko} échec(s)")
sys.exit(1 if ko else 0)
