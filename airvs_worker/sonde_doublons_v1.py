#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# ============================================================================
# sonde_doublons_v1.py — mesure READ-ONLY des doublons RadioDJ
#                       Chantier « Déduplication RadioDJ » — étape 1 (24/11/2026)
#
# Contexte (CR courant 809c984) : l'exploitant a consigné un cas de doublon
# (titre diffusé à 2h31 sur AzuraCast → présent dans RadioDJ à la même heure
# à la seconde près, AVEC un doublon du même titre à la même date). La
# déduplication complète est reportée de longue date ; la priorisation doit
# s'appuyer sur des faits mesurés (méthode du projet : sondes → cadrage →
# arbitrages → décision de l'exploitant).
#
# Ce que la sonde mesure (aucune écriture, SELECT/SHOW/DESCRIBE seulement) :
#   S0  Cadre            : volumes songs / history, colonnes disponibles,
#                          base réellement pointée par db_config.json.
#   S1  Doublons bibliothèque (radiodb.songs), trois niveaux :
#        strict   : artist+title+album (égalité brut minuscule/trim)
#        large    : artist+title            — même convention que le cache
#                                            audit_doublons_radiodj (21.1)
#        compacte : clé alphanumérique (accents/ponctuation ignorés, style
#                   N2 du résolveur T2) — « AC/DC » ≡ « AC DC »
#        + répartition de count_played dans chaque groupe large
#          (concentrée / majoritaire / éclatée) = impact rotation.
#   S2  Cache audit_doublons_radiodj (Phase 21.1) : rempli ? à quelle date ?
#       distribution type_doublon / action_recommandee.
#   S3  Diffusions rapprochées (radiodb.history, fenêtre N jours) :
#        (a) même horodatage EXACT pour un même titre  → artefacts import/synchro
#        (b) diffusions du même titre à ≤ 5 min le même jour → double lancement
#        (le cas 2h31 de l'exploitant doit apparaître en (b) ou (a)).
#
# Sorties : console + /tmp/sonde_doublons_<ts>/rapport.json
#           + exemples en CSV (csv.DictWriter, échappement correct — leçon
#           sonde 5-ter : les « ; » dans les artistes ne doivent rien décaler).
# Sécurité : mot de passe jamais affiché ni écrit ; aucun traceback brut ;
#            requêtes strictement SELECT/SHOW/DESCRIBE ; dbConfig lue via
#            --dbconfig (défaut : db_config.json à côté du script).
#
# Usage (sur pige, à côté de db_config.json) :
#   python3 sonde_doublons_v1.py
#   python3 sonde_doublons_v1.py --fenetre-jours 14 --limite 15
#   python3 sonde_doublons_v1.py --dbconfig /chemin/db_config.json
#   python3 sonde_doublons_v1.py --selftest      (hors-ligne, sans MySQL)
# ============================================================================
import argparse
import csv
import json
import os
import sys
import unicodedata
from collections import Counter
from datetime import datetime, timedelta

LIMITE_EXEMPLES_DEFAUT = 25
SEUIL_GAP_S = 300          # (b) diffusions considérées « rapprochées » ≤ 5 min
PLAFOND_LIGNES_HISTORY = 400_000   # au-delà : la fenêtre est réduite d'elle-même
MIN_COLONNES_SONGS = ("ID", "artist", "title")


# ─────────────────────────────────────────────────────────────────────────
# Fonctions pures (couvertes par --selftest, testables hors MySQL)
# ─────────────────────────────────────────────────────────────────────────
def normaliser(texte):
    """Clé compacte style N2 (résolveur T2) : minuscules, accents retirés,
    seuls les alphanumériques sont conservés."""
    s = unicodedata.normalize("NFKD", str(texte or "").lower())
    s = "".join(c for c in s if not unicodedata.combining(c))
    return "".join(c for c in s if c.isalnum())


def cle_compacte(artist, title):
    return "%s|%s" % (normaliser(artist), normaliser(title))


def brut(texte):
    return str(texte or "").strip().lower()


def grouper(rows, cle_fn):
    """rows : liste de dicts → {clé: [rows]} ne gardant que les groupes > 1."""
    groupes = {}
    for r in rows:
        groupes.setdefault(cle_fn(r), []).append(r)
    return {k: v for k, v in groupes.items() if len(v) > 1}


def classe_repartition(valeurs_count_played):
    """Répartition du compteur dans un groupe de doublons.
    concentrée  : >95 % du compteur sur une seule ligne (doublon « mort »)
    majoritaire : 50-95 % sur une ligne
    eclatee     : <50 % (les deux lignes vivent en rotation)"""
    vals = [float(v or 0) for v in valeurs_count_played]
    total = sum(vals)
    if total <= 0:
        return "zero"
    ratio = max(vals) / total
    if ratio > 0.95:
        return "concentree"
    if ratio >= 0.5:
        return "majoritaire"
    return "eclatee"


def paires_rapprochees(entrees, gap_s=SEUIL_GAP_S):
    """entrees : [{cle, date(datetime)}] → liste de paires rapprochées
    (cle, date_prec, date_suiv, delta_s), consécutives dans le temps."""
    par_cle = {}
    for e in entrees:
        par_cle.setdefault(e["cle"], []).append(e["date"])
    paires = []
    for cle, dates in par_cle.items():
        dates.sort()
        for i in range(1, len(dates)):
            delta = (dates[i] - dates[i - 1]).total_seconds()
            if 0 <= delta <= gap_s:
                paires.append({"cle": cle, "date_prec": dates[i - 1],
                               "date_suiv": dates[i], "delta_s": int(delta)})
    return paires


def paires_meme_horodatage(entrees):
    """Artefacts : même clé diffusée EXACTEMENT au même instant."""
    compte = Counter((e["cle"], e["date"]) for e in entrees)
    return [{"cle": cle, "date": date, "nb": nb}
            for (cle, date), nb in compte.items() if nb > 1]


# ─────────────────────────────────────────────────────────────────────────
# Accès MySQL (pymysql, patron du projet) — import paresseux pour --selftest
# ─────────────────────────────────────────────────────────────────────────
class Base:
    """Connexion read-only assistée : qualifie les tables selon la base
    réellement pointée par db_config.json (radiodb.* et airvs_dashboard.*
    peuvent vivre sur le même serveur MariaDB .30)."""

    def __init__(self, cfg_db):
        import pymysql  # lazy : --selftest fonctionne sans MySQL
        self.conn = pymysql.connect(**cfg_db)
        self.cur = self.conn.cursor()

    def lignes(self, requete, args=None):
        assert requete.lstrip().upper().startswith(
            ("SELECT", "SHOW", "DESCRIBE")), "sonde read-only : %r" % requete[:60]
        self.cur.execute(requete, args or ())
        return self.cur.fetchall()

    def colonnes(self, schema, table):
        rows = self.lignes(
            "SELECT table_name FROM information_schema.tables "
            "WHERE table_schema IN (%s, %s) AND table_name = %s",
            (schema, "radiodb" if schema != "radiodb" else "airvs_dashboard",
             table))
        # NB : la logique fine de qualification est dans resoudre()
        return rows

    def resoudre(self, table, schemas_candidates):
        """Renvoie le nom qualifié `schema`.`table` (1re base qui la contient)."""
        for s in schemas_candidates:
            if not s:
                continue
            rows = self.lignes(
                "SELECT table_schema FROM information_schema.tables "
                "WHERE table_schema = %s AND table_name = %s LIMIT 1", (s, table))
            if rows:
                return "`%s`.`%s`" % (rows[0][0], table)
        return None

    def decrire(self, nom_qualifie):
        return [r[0] for r in self.lignes("SHOW COLUMNS FROM %s" % nom_qualifie)]


# ─────────────────────────────────────────────────────────────────────────
# Sections de mesure
# ─────────────────────────────────────────────────────────────────────────
def section_songs(db, schemas, limite, rapport):
    noms = db.resoudre("songs", schemas)
    if not noms:
        rapport["S1"] = {"erreur": "table songs introuvable dans %s" % (schemas,)}
        print("  ✗ table songs introuvable — S1 sautée")
        return
    cols = db.decrire(noms)
    manquantes = [c for c in MIN_COLONNES_SONGS if c not in cols]
    if manquantes:
        rapport["S1"] = {"erreur": "colonnes absentes %s" % manquantes}
        return
    champs = "ID, artist, title, %s, %s" % (
        "album" if "album" in cols else "'' AS album",
        "count_played" if "count_played" in cols else "0 AS count_played")
    lignes_brutes = db.lignes(
        "SELECT %s FROM %s" % (champs, noms))
    songs = [{"id": r[0], "artist": r[1], "title": r[2], "album": r[3],
              "count_played": r[4]} for r in lignes_brutes]

    g_strict = grouper(songs, lambda s: "%s||%s||%s" % (brut(s["artist"]),
                                                        brut(s["title"]),
                                                        brut(s["album"])))
    g_large = grouper(songs, lambda s: "%s||%s" % (brut(s["artist"]),
                                                   brut(s["title"])))
    g_compact = grouper(songs, lambda s: cle_compacte(s["artist"], s["title"]))

    classes = Counter()
    tops = []
    for cle, grp in g_large.items():
        classes[classe_repartition([s["count_played"] for s in grp])] += 1
        tops.append((cle, len(grp), sum(int(s["count_played"] or 0) for s in grp),
                     sorted(int(s["id"]) for s in grp)))
    tops.sort(key=lambda t: (-t[2], -t[1]))

    exemple = [{"cle": cle, "nb_lignes": nb, "count_played_cumule": tot,
                "song_ids": ids}
               for cle, nb, tot, ids in tops[:limite]]

    rapport["S1"] = {
        "songs_total": len(songs),
        "colonnes_utilisees": champs,
        "groupes_strict": len(g_strict),
        "lignes_strict": sum(len(v) for v in g_strict.values()),
        "groupes_large": len(g_large),
        "lignes_large": sum(len(v) for v in g_large.values()),
        "groupes_compacte": len(g_compact),
        "lignes_compacte": sum(len(v) for v in g_compact.values()),
        "repartition_count_played_large": dict(classes),
        "top_large": exemple,
    }
    print("  songs=%d lignes" % len(songs))
    print("  strict  (art+titre+album) : %4d groupes / %4d lignes"
          % (len(g_strict), sum(len(v) for v in g_strict.values())))
    print("  large   (art+titre)       : %4d groupes / %4d lignes"
          % (len(g_large), sum(len(v) for v in g_large.values())))
    print("  compacte(N2 accents/punct): %4d groupes / %4d lignes"
          % (len(g_compact), sum(len(v) for v in g_compact.values())))
    print("  répartition count_played (large) : %s" % dict(classes))
    print("  top %d groupes (par compteur cumulé) → CSV + JSON" % len(exemple))
    return exemple


def section_cache_audit(db, schemas, limite, rapport):
    noms = db.resoudre("audit_doublons_radiodj", schemas)
    if not noms:
        rapport["S2"] = {"absente": True}
        print("  cache audit_doublons_radiodj ABSENT (worker < 2026.11.12-A ?)")
        return
    total = db.lignes("SELECT COUNT(*), MIN(date_audit), MAX(date_audit) "
                      "FROM %s" % noms)[0]
    types = dict(db.lignes("SELECT type_doublon, COUNT(*) FROM %s "
                           "GROUP BY type_doublon" % noms))
    actions = dict(db.lignes("SELECT action_recommandee, COUNT(*) FROM %s "
                             "GROUP BY action_recommandee" % noms))
    rapport["S2"] = {"table": noms, "lignes": int(total[0] or 0),
                     "premiere_audit": str(total[1]), "derniere_audit": str(total[2]),
                     "types": types, "actions": actions}
    print("  cache=%d lignes, dernière audit %s" % (total[0] or 0, total[2]))
    print("  types=%s actions=%s" % (types, actions))


def section_history(db, schemas, fenetre_jours, limite, rapport):
    noms = db.resoudre("history", schemas)
    if not noms:
        rapport["S3"] = {"erreur": "table history introuvable"}
        print("  ✗ table history introuvable — S3 sautée")
        return
    cols = db.decrire(noms)
    total = db.lignes("SELECT COUNT(*), MIN(date_played), MAX(date_played) "
                      "FROM %s" % noms)[0]
    print("  history=%s lignes (%s → %s)" % (total[0], total[1], total[2]))

    fenetre = fenetre_jours
    while True:
        n_fen = db.lignes("SELECT COUNT(*) FROM %s WHERE date_played >= %s",
                          (noms, (datetime.now() - timedelta(days=fenetre))
                           .strftime("%Y-%m-%d 00:00:00")))[0][0]
        if n_fen <= PLAFOND_LIGNES_HISTORY or fenetre <= 2:
            break
        fenetre = max(2, fenetre // 2)
        print("  ⚠ fenêtre réduite à %d jours (plafond %d lignes)"
              % (fenetre, PLAFOND_LIGNES_HISTORY))
    borne = (datetime.now() - timedelta(days=fenetre)).strftime("%Y-%m-%d 00:00:00")

    if "artist" in cols and "title" in cols:
        select = "SELECT date_played, artist, title FROM %s " % noms
        cle_source = "history (dénormalisé)"
    else:
        songs_noms = db.resoudre("songs", schemas)
        select = ("SELECT h.date_played, s.artist, s.title FROM %s h "
                  "JOIN %s s ON s.ID = h.songID " % (noms, songs_noms))
        cle_source = "history JOIN songs (songID)"
    rows = db.lignes(select + "WHERE date_played >= %s", (borne,))
    entrees = [{"cle": cle_compacte(a, t), "date": d} for d, a, t in rows]

    meme_ts = paires_meme_horodatage(entrees)
    proches = paires_rapprochees(entrees, SEUIL_GAP_S)
    jours = sorted({p["date_suiv"].strftime("%Y-%m-%d") for p in proches})

    rapport["S3"] = {
        "history_total": int(total[0]), "periode": [str(total[1]), str(total[2])],
        "fenetre_jours": fenetre, "lignes_fenetre": len(entrees),
        "source_cle": cle_source,
        "meme_horodatage_paires": len(meme_ts),
        "meme_horodatage_exemples": [
            {"cle": m["cle"], "date": str(m["date"]), "nb": m["nb"]}
            for m in meme_ts[:limite]],
        "rapprochees_5min_paires": len(proches),
        "rapprochees_jours": jours,
        "rapprochees_exemples": [
            {"cle": p["cle"], "prec": str(p["date_prec"]),
             "suiv": str(p["date_suiv"]), "delta_s": p["delta_s"]}
            for p in sorted(proches, key=lambda x: -x["delta_s"])[:limite]],
    }
    print("  fenêtre %d jours : %d lignes analysées (clé : %s)"
          % (fenetre, len(entrees), cle_source))
    print("  (a) même horodatage EXACT : %d paires" % len(meme_ts))
    print("  (b) même titre ≤ %d s le même jour : %d paires sur %d jours"
          % (SEUIL_GAP_S, len(proches), len(jours)))
    print("  exemples → CSV + JSON")


def ecrire_sorties(rapport, exemple_songs, limite):
    horodatage = datetime.now().strftime("%Y%m%d_%H%M%S")
    dossier = "/tmp/sonde_doublons_%s" % horodatage
    os.makedirs(dossier, exist_ok=True)
    chemin_json = os.path.join(dossier, "rapport.json")
    with open(chemin_json, "w", encoding="utf-8") as f:
        json.dump(rapport, f, ensure_ascii=False, indent=2, default=str)
    if exemple_songs:
        chemin_csv = os.path.join(dossier, "doublons_songs_top.csv")
        with open(chemin_csv, "w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=["cle", "nb_lignes",
                                              "count_played_cumule", "song_ids"])
            w.writeheader()
            for e in exemple_songs:
                w.writerow({"cle": e["cle"], "nb_lignes": e["nb_lignes"],
                            "count_played_cumule": e["count_played_cumule"],
                            "song_ids": ";".join(str(i) for i in e["song_ids"])})
        print("CSV exemples : %s" % chemin_csv)
    print("Rapport JSON  : %s" % chemin_json)


# ─────────────────────────────────────────────────────────────────────────
# Selftest hors-ligne
# ─────────────────────────────────────────────────────────────────────────
def selftest():
    ok = []

    # normalisation / clés
    ok.append(("N2 accents", normaliser("Céline Dion") == normaliser("celine dion")))
    ok.append(("N2 ponctuation", cle_compacte("AC/DC", "Thunderstruck")
               == cle_compacte("AC DC", "Thunderstruck")))
    ok.append(("N2 séparateur", cle_compacte("A; B", "X")
               == cle_compacte("A B", "X")))

    # groupes strict / large / compacte
    songs = [
        {"id": 1, "artist": "ABBA", "title": "Fernando", "album": "Arrival",
         "count_played": 10},
        {"id": 2, "artist": "ABBA ", "title": "fernando", "album": "Arrival",
         "count_played": 3},
        {"id": 3, "artist": "AC/DC", "title": "Thunderstruck", "album": "",
         "count_played": 7},
        {"id": 4, "artist": "ACDC", "title": "Thunderstruck", "album": "",
         "count_played": 2},
        {"id": 5, "artist": "Sheila", "title": "Roofs", "album": "A",
         "count_played": 5},
    ]
    g_strict = grouper(songs, lambda s: "%s||%s||%s" % (brut(s["artist"]),
                                                        brut(s["title"]),
                                                        brut(s["album"])))
    g_large = grouper(songs, lambda s: "%s||%s" % (brut(s["artist"]),
                                                   brut(s["title"])))
    g_comp = grouper(songs, lambda s: cle_compacte(s["artist"], s["title"]))
    ok.append(("strict voit 1,2", len(g_strict) == 1
               and sorted(s["id"] for s in list(g_strict.values())[0]) == [1, 2]))
    ok.append(("large voit 1,2 (+3,4 ? non)", len(g_large) == 1))
    ok.append(("compacte voit 2 groupes", len(g_comp) == 2
               and {len(v) for v in g_comp.values()} == {2}))

    # répartition du compteur
    ok.append(("rép concentrée", classe_repartition([99, 1]) == "concentree"))
    ok.append(("rép majoritaire", classe_repartition([80, 20]) == "majoritaire"))
    ok.append(("rép éclatée", classe_repartition([45, 45, 10]) == "eclatee"))
    ok.append(("rép zéro", classe_repartition([0, 0]) == "zero"))

    # paires rapprochées / même horodatage
    base = datetime(2026, 11, 24, 2, 31, 0)
    entrees = [
        {"cle": "k|titre", "date": base},
        {"cle": "k|titre", "date": base + timedelta(seconds=270)},
        {"cle": "k|titre", "date": base + timedelta(minutes=12)},
        {"cle": "autre|titre", "date": base},
        {"cle": "autre|titre", "date": base},
    ]
    proches = paires_rapprochees(entrees, 300)
    deltas = sorted(p["delta_s"] for p in proches)
    ok.append(("paires ≤300s : 0s et 270s", deltas == [0, 270]))
    ts = paires_meme_horodatage(entrees)
    ok.append(("même horodatage : 1 clé", len(ts) == 1 and ts[0]["nb"] == 2))

    echecs = [nom for nom, res in ok if not res]
    for nom, res in ok:
        print("  %s %s" % ("PASS" if res else "FAIL", nom))
    if echecs:
        sys.exit("SELFTEST ÉCHOUÉ : %s" % ", ".join(echecs))
    print("SELFTEST OK — %d/%d" % (len(ok), len(ok)))


# ─────────────────────────────────────────────────────────────────────────
def main():
    ap = argparse.ArgumentParser(
        description="Sonde READ-ONLY doublons RadioDJ (chantier dédup, étape 1)")
    ap.add_argument("--dbconfig", default=os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "db_config.json"))
    ap.add_argument("--fenetre-jours", type=int, default=30,
                    help="fenêtre d'analyse de history (défaut 30)")
    ap.add_argument("--limite", type=int, default=LIMITE_EXEMPLES_DEFAUT,
                    help="exemples listés par section (défaut %d)"
                         % LIMITE_EXEMPLES_DEFAUT)
    ap.add_argument("--selftest", action="store_true",
                    help="tests hors-ligne des fonctions pures, sans MySQL")
    args = ap.parse_args()

    if args.selftest:
        selftest()
        return

    if not os.path.isfile(args.dbconfig):
        sys.exit("✗ dbconfig introuvable : %s" % args.dbconfig)
    with open(args.dbconfig, "r", encoding="utf-8") as f:
        cfg_db = json.load(f)
    hote = cfg_db.get("host", "?")
    base_nom = cfg_db.get("database", "?")

    print("════ SONDE DOUBLONS v1 — %s ════" % datetime.now().strftime("%d/%m/%Y %H:%M"))
    print("Serveur %s (base par défaut : %s) — READ-ONLY\n" % (hote, base_nom))

    db = Base(cfg_db)
    base_courante = db.lignes("SELECT DATABASE()")[0][0]
    schemas = [base_courante, "radiodb", "airvs_dashboard"]
    print("S0 — bases candidates : %s" % schemas)

    rapport = {"sonde": "sonde_doublons_v1", "horodatage": str(datetime.now()),
               "hote": hote, "base_defaut": base_nom, "base_courante": base_courante,
               "fenetre_jours": args.fenetre_jours}

    print("\nS1 — Doublons bibliothèque (songs)")
    exemple = section_songs(db, schemas, args.limite, rapport)

    print("\nS2 — Cache audit_doublons_radiodj (Phase 21.1)")
    section_cache_audit(db, schemas, args.limite, rapport)

    print("\nS3 — Diffusions rapprochées (history, %d jours)"
          % args.fenetre_jours)
    section_history(db, schemas, args.fenetre_jours, args.limite, rapport)

    print("")
    ecrire_sorties(rapport, exemple, args.limite)
    print("\nLecture seule confirmée : aucune écriture exécutée.")


if __name__ == "__main__":
    main()
