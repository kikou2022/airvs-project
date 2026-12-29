#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# ============================================================================
# sonde_genre_recherche_217.py — Sonde recette 21.7 P2 (28/11) — LECTURE SEULE
#
# Contexte : dans la recette de fin de journée du 28/11, chaque résultat de
# la RECHERCHE du modal « Métadonnées » s'affichait EN DOUBLE avec le MÊME
# ID (« Wrecking Ball » : 6 lignes = 3 IDs ×2 ; « le dimanche au soleil » :
# 4 lignes = 2 IDs ×2 — cf. captures d'écran de l'exploitant). Ce n'est PAS
# le doublon « assumé » de données (2 IDs différents pour le même morceau) :
# c'est un dédoublement de lignes à l'affichage.
#
# Déjà établi par l'analyse du lot 2026.11.28-D :
#   - le rendu JS est propre (tbody remplacé en bloc, compteur = total API) ;
#   - l'API renvoie réellement les lignes en double (total=4 pour 2 IDs) ;
#   - la recherche de la page d'accueil (app.py) — même WHERE, SANS le
#     JOIN genre — ne dédouble pas ;
#   - la recherche du modal est la seule à faire `LEFT JOIN genre`.
# → le fan-out vient de la jointure `genre` (ID de genre présents en double
#   côté support : table genre dupliquée, miroir sans contrainte, ou moteur
#   fédéré). Le lot 28-D corrige le SYMPTÔME côté code (genre dédoublonné
#   par sous-requête + dédoublonnage applicatif par ID, double garde).
#
# Cette sonde tranche la RACINE DONNÉES, en lecture seule :
#   1. quelles bases sont visibles depuis la pige (courante + radiodb) et
#      où vivent `songs` / `genre` ;
#   2. pour chaque table genre trouvée : moteur, PRIMARY KEY présent ?,
#      nb de lignes, IDs en DOUBLE (combien, lesquels, lignes en cause) ;
#   3. garde : la table songs a-t-elle des IDs en double elle-même ? ;
#   4. reproduction de la recherche du modal avec --q : requête ANCIENNE
#      (LEFT JOIN genre direct) vs requête NOUVELLE (genre dédoublonné) →
#      preuve chiffrée du ×2 et de la correction ;
#   5. SHOW CREATE TABLE joint pour analyse si le genre est SAIN (le
#      fan-out viendrait alors du moteur : vue / FEDERATED — à rapporter).
#
# Usage — sur la machine où tourne le worker (accès MySQL 192.168.1.30) :
#   python3 sonde_genre_recherche_217.py --q "Wrecking Ball"
#   python3 sonde_genre_recherche_217.py --q "le dimanche au soleil"
#   python3 sonde_genre_recherche_217.py --dbconfig db_config.json
#   python3 sonde_genre_recherche_217.py --selftest        # sans MySQL
#
# Mot de passe MySQL : jamais affiché. Sources acceptées (dans l'ordre) :
#   --dbconfig db_config.json  ("password") · env SONDE_DB_PASS · getpass.
# Codes de sortie : 0 genre SAIN (fan-out à chercher ailleurs — rapporter)
#                  10 doublons d'ID genre CONFIRMÉS (racine identifiée)
#                   3 pymysql absent · 7 MySQL indisponible
# ============================================================================
import argparse
import getpass
import json
import os
import re
import sys

DB_DEFAUTS = {
    "host": "192.168.1.30",
    "port": 3306,
    "user": "airvs_user",
    "database": "airvs_dashboard",
    "charset": "utf8mb4",
}

# Requêtes du modal — ANCIENNE (déployée avant le lot 28-D) et NOUVELLE
# (lot 28-D). Utilisées pour la preuve chiffrée (section 4).
SQL_ANCIENNE = (
    "SELECT s.ID, s.artist, s.title, s.album, g.name AS genre, "
    "s.isrc, s.year, s.bpm, s.duration, s.`path` "
    "FROM songs s LEFT JOIN genre g ON s.id_genre = g.ID "
    "WHERE s.song_type = 0 AND (s.artist LIKE %s OR s.title LIKE %s) "
    "ORDER BY s.artist ASC, s.title ASC LIMIT 100"
)
SQL_NOUVELLE = (
    "SELECT s.ID, s.artist, s.title, s.album, g.name AS genre, "
    "s.isrc, s.year, s.bpm, s.duration, s.`path` "
    "FROM songs s "
    "LEFT JOIN (SELECT ID, MAX(name) AS name FROM genre GROUP BY ID) g "
    "ON s.id_genre = g.ID "
    "WHERE s.song_type = 0 AND (s.artist LIKE %s OR s.title LIKE %s) "
    "ORDER BY s.artist ASC, s.title ASC LIMIT 100"
)


def dedup_par_id(lignes):
    """Garde applicative du lot 28-D : 1 ligne par ID (première conservée).
    Testée en selftest — c'est exactement la boucle de la blueprint."""
    vus, out = set(), []
    for t in lignes:
        if t["ID"] in vus:
            continue
        vus.add(t["ID"])
        out.append(t)
    return out


def empreinte(s):
    import hashlib
    return hashlib.sha256((s or "").encode()).hexdigest()[:12]


def baseme_doublons(cur, table_qualifiee):
    """IDs présents plus d'une fois dans une table — (top lignes, nb IDs)."""
    cur.execute(
        "SELECT ID, COUNT(*) AS c FROM %s GROUP BY ID HAVING c > 1 "
        "ORDER BY c DESC, ID ASC LIMIT 15" % table_qualifiee)
    top = cur.fetchall()
    cur.execute(
        "SELECT COUNT(*) AS n FROM (SELECT ID FROM %s GROUP BY ID "
        "HAVING COUNT(*) > 1) x" % table_qualifiee)
    nb = int(list(cur.fetchone().values())[0])
    return top, nb


def analyser_schema(cur, schema, q):
    """Analyse d'un schéma : présence songs/genre, doublons, reproduction.
    Returns dict de rapport (toutes les clés sont présentes)."""
    rapport = {"schema": schema, "songs": False, "genre": False}
    cur.execute("SHOW TABLES FROM `%s` LIKE 'songs'" % schema)
    rapport["songs"] = bool(cur.fetchone())
    cur.execute("SHOW TABLES FROM `%s` LIKE 'genre'" % schema)
    rapport["genre"] = bool(cur.fetchone())
    if not (rapport["songs"] and rapport["genre"]):
        return rapport

    # Structure genre : moteur + PRIMARY KEY
    cur.execute("SHOW CREATE TABLE `%s`.`genre`" % schema)
    rapport["create_genre"] = list(cur.fetchone().values())[1]
    rapport["genre_pk"] = bool(
        re.search(r"PRIMARY KEY\s*\(`?ID`?", rapport["create_genre"], re.I))
    m_eng = re.search(r"ENGINE=(\w+)", rapport["create_genre"])
    rapport["genre_moteur"] = m_eng.group(1) if m_eng else "?"
    # Structure songs : vue / fédérée ?
    cur.execute("SHOW CREATE TABLE `%s`.`songs`" % schema)
    rapport["create_songs"] = list(cur.fetchone().values())[1]
    rapport["songs_vue"] = "CREATE ALGORITHM" in rapport["create_songs"] or \
        "CREATE VIEW" in rapport["create_songs"]
    rapport["songs_federe"] = "FEDERATED" in rapport["create_songs"]
    cur.execute("SELECT COUNT(*) AS n FROM `%s`.`genre`" % schema)
    rapport["genre_lignes"] = int(list(cur.fetchone().values())[0])

    # Garde songs : IDs en double ?
    _, rapport["songs_dup"] = baseme_doublons(cur, "`%s`.`songs`" % schema)
    # Cible : IDs genre en double
    rapport["genre_top_dups"], rapport["genre_dup_ids"] = baseme_doublons(
        cur, "`%s`.`genre`" % schema)

    # Reproduction de la recherche du modal (ancienne vs nouvelle)
    crit = "%" + q + "%"
    try:
        cur.execute(SQL_ANCIENNE.replace("FROM songs s", "FROM `%s`.songs s" % schema)
                    .replace("JOIN genre g", "JOIN `%s`.genre g" % schema),
                    (crit, crit))
        ancienne = cur.fetchall()
        cur.execute(SQL_NOUVELLE.replace("FROM songs s", "FROM `%s`.songs s" % schema)
                    .replace("(SELECT ID, MAX(name) AS name FROM genre GROUP BY ID) g",
                             "(SELECT ID, MAX(name) AS name FROM `%s`.genre GROUP BY ID) g" % schema),
                    (crit, crit))
        nouvelle = cur.fetchall()
        rapport["ancienne_lignes"] = len(ancienne)
        rapport["ancienne_ids"] = len(set(r["ID"] for r in ancienne))
        rapport["nouvelle_lignes"] = len(nouvelle)
        rapport["nouvelle_ids"] = len(set(r["ID"] for r in nouvelle))
        rapport["dedup_app"] = len(dedup_par_id(ancienne))
    except Exception as e:
        rapport["erreur_repro"] = f"{type(e).__name__}: {e}"
    return rapport


def afficher(r, q):
    print("\n──── Schéma « %s » ────" % r["schema"])
    if not (r.get("songs") and r.get("genre")):
        print("  songs/genre absents ici — rien à analyser sur ce schéma.")
        return
    print("  genre : moteur %s · PRIMARY KEY sur ID : %s · %d ligne(s)"
          % (r.get("genre_moteur", "?"), "OUI" if r.get("genre_pk") else "NON",
             r.get("genre_lignes", -1)))
    print("  songs : vue=%s fédérée=%s"
          % (r.get("songs_vue"), r.get("songs_federe")))
    print("  songs : IDs en double : %s"
          % (r.get("songs_dup") if r.get("songs_dup") is not None else "?"))
    nb_dup = r.get("genre_dup_ids")
    print("  genre : IDs EN DOUBLE : %s"
          % (nb_dup if nb_dup is not None else "?"))
    for ligne in (r.get("genre_top_dups") or [])[:10]:
        print("    ID %s → %s occurrences" % (ligne.get("ID"), ligne.get("c")))
    if "erreur_repro" in r:
        print("  reproduction : ERREUR (%s)" % r["erreur_repro"])
    elif r.get("ancienne_lignes") is not None:
        print("  recherche « %s » :" % q)
        print("    requête ANCIENNE (LEFT JOIN genre) : %d ligne(s) pour "
              "%d ID(s) unique(s)" % (r["ancienne_lignes"], r["ancienne_ids"]))
        print("    + dédoublonnage applicatif (lot 28-D) : %d ligne(s)"
              % r["dedup_app"])
        print("    requête NOUVELLE (genre dédoublonné)     : %d ligne(s) "
              "pour %d ID(s)" % (r["nouvelle_lignes"], r["nouvelle_ids"]))


def main():
    ap = argparse.ArgumentParser(
        description="Sonde racine du dédoublement ×2 (lecture seule)")
    ap.add_argument("--q", default="Wrecking Ball",
                    help="requête de reproduction (défaut : Wrecking Ball)")
    ap.add_argument("--dbconfig", default=None,
                    help="JSON avec host/port/user/password/database")
    ap.add_argument("--dbhost", default=DB_DEFAUTS["host"])
    ap.add_argument("--dbport", default=DB_DEFAUTS["port"])
    ap.add_argument("--dbuser", default=DB_DEFAUTS["user"])
    ap.add_argument("--dbname", default=DB_DEFAUTS["database"])
    ap.add_argument("--selftest", action="store_true")
    o = ap.parse_args()

    if o.selftest:
        lignes = [{"ID": 1, "artist": "A"}, {"ID": 1, "artist": "A"},
                  {"ID": 2, "artist": "B"}]
        d = dedup_par_id(lignes)
        assert len(d) == 2 and d[0]["ID"] == 1 and d[1]["ID"] == 2, d
        for sql in (SQL_ANCIENNE, SQL_NOUVELLE):
            mauvais = re.search(r"\b(INSERT|UPDATE|DELETE|DROP|ALTER|"
                                r"TRUNCATE|REPLACE|CREATE)\b", sql, re.I)
            assert not mauvais, ("requête non lecture seule", mauvais)
        assert "--" not in SQL_ANCIENNE
        print("selftest OK — dedup_par_id (3→2 lignes, première conservée) ; "
              "les 2 requêtes de reproduction sont en lecture seule.")
        return

    try:
        import pymysql
    except ImportError:
        sys.exit("✗ pymysql absent sur cette machine — pip3 install pymysql "
                 "(code 3)")

    cfg_db = {}
    if o.dbconfig:
        try:
            cfg_db = json.load(open(o.dbconfig))
        except Exception as e:
            sys.exit("✗ --dbconfig illisible (%s : %s) (code 3)"
                     % (type(e).__name__, e))
        o.dbhost = cfg_db.get("host", o.dbhost)
        o.dbport = cfg_db.get("port", o.dbport)
        o.dbuser = cfg_db.get("user", o.dbuser)
        o.dbname = cfg_db.get("database", o.dbname)
    dbpass = cfg_db.get("password") or os.environ.get("SONDE_DB_PASS") or \
        getpass.getpass("Mot de passe MySQL %s@%s (masqué) : "
                        % (o.dbuser, o.dbhost))

    print("Sonde genre ×2 — MySQL %s@%s (pass sha256:%s, lecture seule)"
          % (o.dbuser, o.dbhost, empreinte(dbpass)))
    try:
        db = pymysql.connect(host=o.dbhost, port=int(o.dbport),
                             user=o.dbuser, password=dbpass,
                             charset=DB_DEFAUTS["charset"],
                             cursorclass=pymysql.cursors.DictCursor)
        cur = db.cursor()
        cur.execute("SELECT DATABASE() AS d, VERSION() AS v")
        info = cur.fetchone()
        print("MySQL %s — base courante de la connexion : %s"
              % (info.get("v"), info.get("d")))

        schemas = []
        if o.dbname:
            schemas.append(o.dbname)
        if "radiodb" not in schemas:
            schemas.append("radiodb")

        rapports = []
        for s in schemas:
            try:
                rapports.append(analyser_schema(cur, s, o.q))
            except Exception as e:
                print("[INFO] schéma %s non analysable (%s : %s)"
                      % (s, type(e).__name__, e))
        db.close()
    except SystemExit:
        raise
    except Exception as e:
        sys.exit("✗ MySQL indisponible (%s : %s) — base .30 éteinte ? (code 7)"
                 % (type(e).__name__, e))

    for r in rapports:
        afficher(r, o.q)

    print("\n════ VERDICT ════")
    coupable = None
    for r in rapports:
        if r.get("genre") and (r.get("genre_dup_ids") or 0) > 0:
            coupable = r
            break
    if coupable:
        print("RACINE CONFIRMÉE — la table `%s`.`genre` porte %d ID(s) en "
              "double (sans PRIMARY KEY effectif ?%s) : le LEFT JOIN du "
              "modal doublait chaque titre de ces genres."
              % (coupable["schema"], coupable["genre_dup_ids"],
                 "" if not coupable.get("genre_pk")
                 else " (PK déclarée : à vérifier dans le SHOW CREATE)"))
        print("Le lot 2026.11.28-D corrige l'AFFICHAGE côté code (double "
              "garde). Pour assainir les DONNÉES : partir du SHOW CREATE "
              "TABLE ci-dessus, sauvegarder la table, puis dédoublonner "
              "les lignes en double — op DB à programmer sur .30 avec "
              "l'exploitant (les `id_genre` pointent l'ID, pas la ligne).")
        print("SHOW CREATE TABLE genre (schéma %s) :" % coupable["schema"])
        for l in (coupable.get("create_genre") or "").splitlines():
            print("  " + l)
        sys.exit(10)
    sains = [r for r in rapports if r.get("genre")]
    if sains:
        print("genre SAIN (0 ID en double) partout où il a été trouvé — le "
              "fan-out vient du MOTEUR (vue/fédéré ?) ou d'un support non "
              "couvert par cette sonde. RAPPORTER la sortie complète "
              "(SHOW CREATE TABLE inclus) pour analyse.")
        for r in sains:
            print("SHOW CREATE TABLE songs (schéma %s) :" % r["schema"])
            for l in (r.get("create_songs") or "").splitlines()[:25]:
                print("  " + l)
        sys.exit(0)
    print("Aucune table genre trouvée sur les schémas testés — vérifier "
          "--dbname (base réellement utilisée par le dashboard .env).")
    sys.exit(7)


if __name__ == "__main__":
    main()
