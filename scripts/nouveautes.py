#!/usr/bin/env python3
"""
nouveautes.py — dossier « Nouveautés » / « Novedades » (TICKET-158).

Une seule source de vérité pour toutes les règles, en deux commandes :

  indexer  tient à jour data/arrivees.json : la date d'ARRIVÉE de chaque épisode
           sur Hechicero. Appelé à la fin de chaque ingestion (rss_ingest/ingest.py),
           et à la main pour la construction initiale.
  liste    calcule ce que l'écran affiche pour une langue. Appelé par radio.php
           (?action=nouveautes) et par le smoke test.

Pourquoi un index séparé plutôt qu'une date dans data.json : data.json est régénéré
à chaque ingestion et lu par le kiosque à chaud (zones Z5 et Z9). Ne pas toucher à
son format, c'est ne rien risquer de ce côté-là.

Les règles (validées par Thomas le 2026-12-06) :

  · L'unité est l'ÉPISODE. Seuls les épisodes dont le fichier audio est sur le disque
    comptent : un épisode pas encore téléchargé n'est pas jouable.
  · Un NOUVEAU PODCAST n'entre que par ses 3 épisodes les plus récents (date de
    publication). Ses épisodes d'archive sont marqués `arrivee: null` et ne seront
    jamais des nouveautés.
  · Pour un podcast CONNU, un épisode qui arrive est nouveau, quelle que soit sa date
    de publication : un vieil épisode qu'il n'avait jamais eu est nouveau POUR LUI.
  · ARRIVÉE EN BLOC : plus de 5 épisodes d'un même podcast arrivés d'un coup sont
    traités comme un nouveau podcast (3 plus récents, le reste en archive). Une
    ingestion normale en apporte 1 ou 2, une mini-série 4 ou 5 ; au-delà, c'est un
    renommage d'identifiants, un retéléchargement ou une sous-série ajoutée d'un bloc
    — sans ce garde-fou la pastille afficherait 196 d'un seul coup.
    (Remplace le 2026-12-06 une règle « publié > 92 j avant l'arrivée = archive » :
    elle aurait caché les 10 « Enquêtes au pays de l'étrange » arrivées le 30 octobre,
    publiées en 2019-2022 mais jamais écoutées.)
  · CONSTRUCTION INITIALE (index absent) : la date d'arrivée est reconstituée depuis
    la date du fichier audio. Les épisodes arrivés dans les 24 h suivant le tout
    premier fichier d'un podcast forment son « lot initial », traité comme un nouveau
    podcast ; les suivants sont regroupés par jour d'arrivée et la règle du bloc
    s'applique à chaque jour.
  · MARQUAGE MANUEL : `marquer` remet la date d'arrivée à maintenant pour des épisodes
    choisis — pour faire réapparaître une série dans Nouveautés.
  · Fenêtre : 1, 2 ou 3 mois (config.json `nouveautes_mois`), en mois calendaires.
  · Un épisode sort de la liste quand il est écouté à 80 % de sa durée (somme des
    `listened_s` de tracking.db), ou marqué `completed`.
  · Affichage : 20 au plus, dans l'ordre choisi (`nouveautes_ordre` : `recent` = le
    plus récent d'abord, `ancien` = le plus ancien d'abord). Ce n'est qu'une limite
    d'affichage : `total` compte tout le tampon, et les suivants remontent à mesure.

Usage :
  python3 scripts/nouveautes.py indexer
  python3 scripts/nouveautes.py liste --langue fr
  python3 scripts/nouveautes.py marquer --podcast lesodyssees --publie-depuis 2026-07-01
  python3 scripts/nouveautes.py marquer --podcast lesodyssees --episode ID [--episode ID…]
      (aperçu par défaut ; --appliquer pour écrire)
"""
from __future__ import annotations

import argparse
import calendar
import json
import os
import sqlite3
import sys
from datetime import datetime, timedelta
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import Callable, Iterable

ROOT = Path(__file__).resolve().parents[1]
INDEX_PATH = ROOT / "data" / "arrivees.json"
LOCK_PATH = ROOT / "data" / "arrivees.lock"
DATA_JSON = ROOT / "web" / "lecteur" / "data.json"
CONFIG_JSON = ROOT / "web" / "lecteur" / "config.json"
TRACKING_DB = ROOT / "data" / "tracking.db"
PODCASTS_DIR = ROOT / "podcasts"

NOUVEAU_PODCAST_N = 3          # épisodes retenus pour un podcast ou un bloc qui arrive
BLOC = 5                       # au-delà de 5 arrivées simultanées, c'est un bloc
LOT_INITIAL = timedelta(hours=24)
SEUIL_ECOUTE = 0.80
PLAFOND = 20
MOIS_AUTORISES = (1, 2, 3)
ORDRES = ("recent", "ancien")

FMT = "%Y-%m-%dT%H:%M:%S"


# ─── Dates ──────────────────────────────────────────────────────────────────────
# Tout en heure LOCALE naïve, comme le reste du projet (TICKET-129).

def iso(d: datetime | None) -> str | None:
    return d.strftime(FMT) if d else None


def lire_iso(s: str | None) -> datetime | None:
    if not s:
        return None
    try:
        return datetime.strptime(s[:19], FMT)
    except ValueError:
        return None


def lire_rss(s: str | None) -> datetime | None:
    """Date RSS (RFC 2822) → datetime local naïf. None si absente ou illisible."""
    if not s:
        return None
    try:
        d = parsedate_to_datetime(s)
    except (TypeError, ValueError, IndexError):
        return None
    if d is None:
        return None
    if d.tzinfo is not None:
        d = d.astimezone().replace(tzinfo=None)
    return d


def soustraire_mois(d: datetime, n: int) -> datetime:
    """Mois calendaires : le 31 mars moins 1 mois donne le 28 (ou 29) février."""
    m, y = d.month - n, d.year
    while m <= 0:
        m += 12
        y -= 1
    return d.replace(year=y, month=m, day=min(d.day, calendar.monthrange(y, m)[1]))


# ─── Règles d'indexation (pures, testées sans Pi) ───────────────────────────────

def _plus_recents(episodes: list[dict], n: int) -> set[str]:
    """Les n épisodes les plus récents par date de publication. Un épisode sans date
    passe après tous les autres : on ne promeut pas une inconnue en nouveauté."""
    tries = sorted(episodes, key=lambda e: (e.get("publie") is not None,
                                            e.get("publie") or datetime.min),
                   reverse=True)
    return {e["id"] for e in tries[:n]}


def _retenus_du_groupe(groupe: list[dict]) -> set[str]:
    """Épisodes arrivés ensemble : tous, sauf si c'est un bloc (> BLOC), auquel cas
    seulement les 3 plus récents — comme pour un nouveau podcast."""
    if len(groupe) > BLOC:
        return _plus_recents(groupe, NOUVEAU_PODCAST_N)
    return {e["id"] for e in groupe}


def indexer(index: dict, catalogue: Iterable[dict], maintenant: datetime,
            mtime_de: Callable[[str, str], datetime | None] | None = None) -> tuple[dict, dict]:
    """Met à jour l'index des arrivées. Ne modifie pas `index`, renvoie une copie.

    catalogue : [{"id", "episodes": [{"id", "publie": datetime|None, "present": bool}]}]
    mtime_de  : fourni UNIQUEMENT en construction initiale (date du fichier audio).
    Renvoie (nouvel_index, statistiques).
    """
    podcasts = {pid: {"premiere_vue": e.get("premiere_vue"),
                      "episodes": dict(e.get("episodes", {}))}
                for pid, e in index.get("podcasts", {}).items()}
    stats = {"podcasts_nouveaux": 0, "episodes_nouveaux": 0, "episodes_archive": 0}

    def noter(entree: dict, ep: dict, arrivee: datetime | None) -> None:
        entree["episodes"][ep["id"]] = {"arrivee": iso(arrivee), "publie": iso(ep.get("publie"))}
        stats["episodes_nouveaux" if arrivee else "episodes_archive"] += 1

    for p in catalogue:
        presents = [e for e in p.get("episodes", []) if e.get("present")]
        if not presents:
            continue
        entree = podcasts.get(p["id"])

        if entree is None:
            stats["podcasts_nouveaux"] += 1
            if mtime_de is not None:
                # Construction : on rejoue l'histoire à partir des dates de fichier.
                arr = {e["id"]: (mtime_de(p["id"], e["id"]) or maintenant) for e in presents}
                premiere = min(arr.values())
                lot = [e for e in presents if arr[e["id"]] - premiere <= LOT_INITIAL]
                gardes = _plus_recents(lot, NOUVEAU_PODCAST_N)
                ids_lot = {e["id"] for e in lot}
                # Après le lot initial : regroupement par jour d'arrivée, règle du bloc.
                par_jour: dict = {}
                for e in presents:
                    if e["id"] not in ids_lot:
                        par_jour.setdefault(arr[e["id"]].date(), []).append(e)
                for groupe in par_jour.values():
                    gardes |= _retenus_du_groupe(groupe)
                entree = {"premiere_vue": iso(premiere), "episodes": {}}
                for e in presents:
                    noter(entree, e, arr[e["id"]] if e["id"] in gardes else None)
            else:
                # Un podcast ajouté aujourd'hui : ses 3 plus récents, rien d'autre.
                gardes = _plus_recents(presents, NOUVEAU_PODCAST_N)
                entree = {"premiere_vue": iso(maintenant), "episodes": {}}
                for e in presents:
                    noter(entree, e, maintenant if e["id"] in gardes else None)
            podcasts[p["id"]] = entree
            continue

        # Podcast connu : seuls les épisodes jamais vus sont datés. Les épisodes
        # disparus du catalogue restent dans l'index, pour qu'un épisode purgé puis
        # retéléchargé ne repasse pas pour une nouveauté.
        nouveaux = [e for e in presents if e["id"] not in entree["episodes"]]
        retenus = _retenus_du_groupe(nouveaux)
        for e in nouveaux:
            noter(entree, e, maintenant if e["id"] in retenus else None)

    return {"version": 1, "maj": iso(maintenant), "podcasts": podcasts}, stats


def marquer(index: dict, podcast_id: str, episode_ids: Iterable[str],
            maintenant: datetime) -> tuple[dict, list[str], list[str]]:
    """Remet la date d'arrivée à `maintenant` pour des épisodes choisis (retour
    manuel dans Nouveautés). Seuls les épisodes déjà indexés — donc téléchargés —
    peuvent l'être. Renvoie (nouvel_index, marqués, refusés). Ne modifie pas `index`."""
    nouvel = json.loads(json.dumps(index))
    eps = nouvel.get("podcasts", {}).get(podcast_id, {}).get("episodes", {})
    marques, refuses = [], []
    for eid in episode_ids:
        if eid in eps:
            eps[eid]["arrivee"] = iso(maintenant)
            eps[eid]["marque"] = iso(maintenant)
            marques.append(eid)
        else:
            refuses.append(eid)
    return nouvel, marques, refuses


# ─── Règles de liste (pures, testées sans Pi) ───────────────────────────────────

def est_ecoute(duree: float | None, ecoute: tuple[float, bool] | None) -> bool:
    if not ecoute:
        return False
    secondes, complete = ecoute
    if complete:
        return True
    return bool(duree) and duree > 0 and secondes >= SEUIL_ECOUTE * duree


def lister(index: dict, data: dict, ecoutes: dict, langue: str, maintenant: datetime,
           mois: int = 1, ordre: str = "recent", plafond: int = PLAFOND) -> dict:
    """Ce que l'écran affiche. `ecoutes` : {(podcast_id, episode_id): (secondes, complete)}."""
    mois = mois if mois in MOIS_AUTORISES else 1
    ordre = ordre if ordre in ORDRES else "recent"
    debut = soustraire_mois(maintenant, mois)

    par_id = {p.get("id"): p for p in data.get("podcasts", []) if p.get("id")}
    candidats = []
    for pid, entree in index.get("podcasts", {}).items():
        p = par_id.get(pid)
        # ⚠️ Z13 : le champ s'appelle `langue` dans data.json (TICKET-146 : le lire
        # sous un autre nom a fait passer tous les podcasts pour français).
        if p is None or p.get("langue") != langue:
            continue
        chapitres = {c.get("id"): c for c in p.get("chapitres", []) if c.get("id")}
        for eid, info in entree.get("episodes", {}).items():
            arrivee = lire_iso(info.get("arrivee"))
            if arrivee is None or arrivee < debut or arrivee > maintenant + timedelta(days=1):
                continue
            c = chapitres.get(eid)
            if c is None or not c.get("audio"):
                continue
            if est_ecoute(c.get("duree"), ecoutes.get((pid, eid))):
                continue
            candidats.append({
                "podcast_id": pid,
                "episode_id": eid,
                "podcast_titre": p.get("titre", ""),
                "titre": c.get("titre", ""),
                "image": c.get("image") or p.get("image", ""),
                "audio": c.get("audio", ""),
                "duree": c.get("duree"),
                "arrivee": info.get("arrivee"),
                "publie": info.get("publie"),
            })

    candidats.sort(key=lambda x: (x["arrivee"], x["publie"] or "", x["episode_id"]),
                   reverse=(ordre == "recent"))
    return {"ok": True, "langue": langue, "mois": mois, "ordre": ordre,
            "total": len(candidats), "items": candidats[:plafond]}


# ─── Entrées / sorties ──────────────────────────────────────────────────────────

def lire_json(path: Path, defaut):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, json.JSONDecodeError):
        return defaut


def ecrire_atomique(path: Path, data: dict) -> None:
    """Fichier temporaire + os.replace : un lecteur (radio.php) ne voit jamais un
    fichier à moitié écrit. 0664 : l'ingestion tourne sous thomas OU www-data."""
    tmp = path.with_name(path.name + ".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
        f.flush()
        os.fsync(f.fileno())
    try:
        os.chmod(tmp, 0o664)
    except OSError:
        pass
    os.replace(tmp, path)


def chemin_audio(web: str) -> Path:
    """`/podcasts/olma/audio/x.mp3` (chemin web de data.json) → chemin disque."""
    return ROOT / web.lstrip("/")


def catalogue_depuis_disque() -> list[dict]:
    """data.json pour la liste des épisodes, meta.json pour leur date de publication
    (l'ingestion la connaît mais ne l'écrit pas dans data.json)."""
    data = lire_json(DATA_JSON, {})
    catalogue = []
    for p in data.get("podcasts", []):
        pid = p.get("id")
        if not pid:
            continue
        meta = lire_json(PODCASTS_DIR / pid / "meta.json", {})
        publie = {e.get("id"): lire_rss(e.get("published")) for e in meta.get("episodes", [])}
        episodes = []
        for c in p.get("chapitres", []):
            audio = c.get("audio") or ""
            episodes.append({"id": c.get("id"), "publie": publie.get(c.get("id")),
                             "present": bool(audio) and chemin_audio(audio).is_file(),
                             "audio": audio})
        catalogue.append({"id": pid, "episodes": episodes})
    return catalogue


def indexer_depuis_disque(maintenant: datetime | None = None) -> dict:
    """Point d'entrée de l'ingestion. Verrou exclusif : deux ingestions simultanées
    (cron + admin) ne doivent pas s'écraser l'index."""
    import fcntl
    maintenant = maintenant or datetime.now()
    LOCK_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(LOCK_PATH, "a") as verrou:
        fcntl.flock(verrou, fcntl.LOCK_EX)
        index = lire_json(INDEX_PATH, None)
        construction = index is None
        catalogue = catalogue_depuis_disque()
        mtime_de = None
        if construction:
            audios = {(p["id"], e["id"]): e["audio"] for p in catalogue for e in p["episodes"]}

            def mtime_de(pid: str, eid: str) -> datetime | None:
                try:
                    return datetime.fromtimestamp(chemin_audio(audios[(pid, eid)]).stat().st_mtime)
                except (KeyError, OSError):
                    return None
        nouvel, stats = indexer(index or {}, catalogue, maintenant, mtime_de)
        ecrire_atomique(INDEX_PATH, nouvel)
    stats["construction"] = construction
    return stats


def ecoutes_depuis_db(db: Path = TRACKING_DB) -> dict | None:
    """{(podcast, épisode): (secondes écoutées, complété)}. None si la base est
    illisible — et surtout PAS un dict vide : « rien d'écouté » par défaut ferait
    réapparaître tout ce qu'il a déjà écouté, sans le dire (piège Z13)."""
    try:
        # mode=rw : ne JAMAIS créer une base vide si le fichier manque (sqlite3
        # le ferait en silence, et la base vide passerait pour « rien d'écouté »).
        con = sqlite3.connect(f"file:{db}?mode=rw", uri=True, timeout=3)
        try:
            rows = con.execute(
                "SELECT podcast_id, episode_id, SUM(listened_s), MAX(completed) "
                "FROM play_events WHERE is_radio = 0 AND episode_id IS NOT NULL "
                "GROUP BY podcast_id, episode_id").fetchall()
        finally:
            con.close()
    except sqlite3.Error:
        return None
    return {(r[0], r[1]): (float(r[2] or 0), bool(r[3])) for r in rows}


def reglages() -> tuple[int, str]:
    c = lire_json(CONFIG_JSON, {})
    try:
        mois = int(c.get("nouveautes_mois", 1))
    except (TypeError, ValueError):
        mois = 1
    ordre = c.get("nouveautes_ordre", "recent")
    return (mois if mois in MOIS_AUTORISES else 1,
            ordre if ordre in ORDRES else "recent")


def liste_depuis_disque(langue: str, maintenant: datetime | None = None) -> dict:
    maintenant = maintenant or datetime.now()
    index = lire_json(INDEX_PATH, None)
    if index is None:
        return {"ok": False, "erreur": "index_absent", "langue": langue, "total": 0, "items": []}
    ecoutes = ecoutes_depuis_db()
    mois, ordre = reglages()
    res = lister(index, lire_json(DATA_JSON, {}), ecoutes or {}, langue, maintenant, mois, ordre)
    res["ecoutes_indisponibles"] = ecoutes is None
    return res


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("indexer", help="met à jour data/arrivees.json")
    pl = sub.add_parser("liste", help="liste des nouveautés pour une langue (JSON)")
    pl.add_argument("--langue", required=True, choices=["fr", "es"])
    pm = sub.add_parser("marquer", help="remettre des épisodes dans Nouveautés")
    pm.add_argument("--podcast", required=True)
    choix = pm.add_mutually_exclusive_group(required=True)
    choix.add_argument("--episode", action="append", help="identifiant (répétable)")
    choix.add_argument("--publie-depuis", help="AAAA-MM-JJ : tous les épisodes publiés depuis")
    pm.add_argument("--appliquer", action="store_true", help="écrire (sinon aperçu)")
    a = ap.parse_args(argv)

    if a.cmd == "indexer":
        stats = indexer_depuis_disque()
        print(json.dumps(stats, ensure_ascii=False))
        return 0
    if a.cmd == "marquer":
        return marquer_depuis_disque(a.podcast, a.episode, a.publie_depuis, a.appliquer)
    print(json.dumps(liste_depuis_disque(a.langue), ensure_ascii=False))
    return 0


def marquer_depuis_disque(podcast_id: str, episodes: list[str] | None,
                          publie_depuis: str | None, appliquer: bool) -> int:
    import fcntl
    meta = lire_json(PODCASTS_DIR / podcast_id / "meta.json", {})
    titres = {e.get("id"): e.get("title", "") for e in meta.get("episodes", [])}
    if publie_depuis:
        try:
            seuil = datetime.strptime(publie_depuis, "%Y-%m-%d")
        except ValueError:
            print("date attendue au format AAAA-MM-JJ")
            return 2
        episodes = [e.get("id") for e in meta.get("episodes", [])
                    if (lire_rss(e.get("published")) or datetime.min) >= seuil]
    maintenant = datetime.now()
    with open(LOCK_PATH, "a") as verrou:
        fcntl.flock(verrou, fcntl.LOCK_EX)
        index = lire_json(INDEX_PATH, None)
        if index is None:
            print("index absent : lancer d'abord « nouveautes.py indexer »")
            return 1
        nouvel, marques, refuses = marquer(index, podcast_id, episodes or [], maintenant)
        for eid in marques:
            print(f"  ✨ {titres.get(eid, '')[:70] or eid}")
        for eid in refuses:
            print(f"  ⏭️  pas encore téléchargé ou inconnu : {eid}")
        if appliquer and marques:
            ecrire_atomique(INDEX_PATH, nouvel)
            print(f"{len(marques)} épisode(s) remis dans Nouveautés.")
        elif marques:
            print(f"{len(marques)} épisode(s) seraient remis dans Nouveautés — ajouter --appliquer.")
        else:
            print("aucun épisode à marquer.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
