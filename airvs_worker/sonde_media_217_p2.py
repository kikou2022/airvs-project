#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# ============================================================================
# sonde_media_217_p2.py — Sonde recette 21.7 P2 (28/11) — v2 — LECTURE SEULE
#
# Contexte : la v1 a tranché le point AzuraCast de la recette — le média
# 5937 (cache mapping du titre 27418 Marvin Gaye) répond HTTP 404 sur les
# stations 6 ET 7 : le cache mapping pointe un média disparu. Le même jour,
# la tâche #46969 a révélé le 2e défaut : PUT avec un INT dans le bloc
# custom_fields → HTTP 500 TypeError StationMediaCustomField::$value (l'API
# exige ?string). Le lot 2026.11.28-B corrige le worker (lecture
# obligatoire avant PUT, re-résolution sur 404, custom_fields en chaînes).
#
# Cette v2 sert à VALIDER le fix et à localiser le média disparu :
#   1) valeurs ATTENDUES : radiodb.songs ID <song> (artist, title, path) ;
#   2) média étudié : --media <id> OU résolution par le cache mapping
#      (mapping_radiodj_azura, ligne active la plus confiante) ;
#   3) par station : GET /api/station/{sid}/file/{media} — le MÊME endpoint
#      que le worker — verdict PROPAGÉ / ÉCART / ABSENT ;
#   4) ABSENT → relocalisation : recherche du basename dans /files?q= —
#      trouvé = « média déplacé/renommé, nouvel ID » ; introuvable =
#      « fichier supprimé d'AzuraCast » ;
#   5) GET 200 → dump des custom_fields AVEC LEUR TYPE — une valeur
#      numérique dans le GET est l'autre origine possible du 500 #46969
#      (le worker corrigé les convertit en chaînes avant PUT) ;
#   6) homonymes : liste des médias jumeaux (le triplon) avec leurs IDs.
#
# Exemples :
#   python3 sonde_media_217_p2.py --config config.json            # 27418
#   python3 sonde_media_217_p2.py --config config.json --song <id>
#   python3 sonde_media_217_p2.py --config config.json --media 11920
#
# Verdict automatique (comparaison IDENTIQUE au worker, _valeurs_egales) :
#   PROPAGÉ  = le média <media> porte exactement les valeurs attendues
#              → la propagation EST effective ; dans l'interface AzuraCast,
#              identifier le média par son ID (le triplon masque le bon).
#   ÉCART    = valeurs différentes → vraie anomalie, rapporter la sortie.
#   ABSENT   = GET non 200 sur <media> → relocalisation par basename (cf. 4).
#
# Sécurité (gabarit des sondes 1–5) :
#   - clé API et mot de passe MySQL jamais affichés (empreinte sha256 seule) ;
#   - dumps JSON bruts dans /tmp/sonde_media_217_<ts>/ ;
#   - aucun traceback : messages propres, codes de sortie documentés.
#
# Usage — sur la machine où tourne le worker (accès MySQL 192.168.1.30 + OVH) :
#   python3 sonde_media_217_p2.py --config config.json --song 27418
#   python3 sonde_media_217_p2.py --config config.json --media 11920
#   python3 sonde_media_217_p2.py --config config.json --dbconfig db_config.json
#   python3 sonde_media_217_p2.py --config config.json --q "Marvin Gaye"
#   python3 sonde_media_217_p2.py --selftest          # sans réseau ni MySQL
#
# Codes de sortie : 0 propagé partout · 1 écart réel · 2 média ABSENT ·
#                   3 config absente · 4 JSON illisible · 5 pas de clé ·
#                   6 clé vide · 7 MySQL indisponible sans valeurs d'attente
# ============================================================================
import argparse
import getpass
import hashlib
import json
import os
import re
import subprocess
import sys
import unicodedata
from datetime import datetime
from urllib.parse import quote

# ── Constantes ──────────────────────────────────────────────────────────────
STATIONS_DEFAUT = "6,7"
SONG_DEFAUT = 27418        # Marvin Gaye — (Sexual Healing (recette 27/11)
MEDIA_DEFAUT = None        # v2 : sans --media, résolution par cache mapping
TIMEOUT_DEFAUT = 30
MAX_HOMONYMES = 20

DB_DEFAUTS = {
    "host": "192.168.1.30",
    "port": 3306,
    "user": "airvs_user",
    "database": "airvs_dashboard",   # la requête qualifie radiodb.songs
    "charset": "utf8mb4",
}

DUMPS = "/tmp/sonde_media_217_%s" % datetime.now().strftime("%Y%m%d_%H%M%S")


# ── Comparaison : copie IDENTIQUE du worker _valeurs_egales (l. 3709) ───────
def valeurs_egales(a, b):
    """Comparaison tolérante — AzuraCast renvoie souvent des chaînes."""
    if a is None and (b is None or str(b).strip() == ''):
        return True
    if b is None and (a is None or str(a).strip() == ''):
        return True
    try:
        return float(str(a).strip()) == float(str(b).strip())
    except (TypeError, ValueError):
        pass
    return str(a).strip() == str(b).strip()


def normaliser(texte):
    """Lower + sans accents — pour repérer les jumeaux à l'œil."""
    if not texte:
        return ""
    texte = str(texte).strip().lower()
    texte = ''.join(
        c for c in unicodedata.normalize('NFD', texte)
        if unicodedata.category(c) != 'Mn')
    return re.sub(r'\s+', ' ', texte)


def empreinte(secret):
    """Empreinte sha256 courte — JAMAIS la valeur elle-même."""
    if not secret:
        return "vide"
    return hashlib.sha256(secret.encode("utf-8")).hexdigest()[:16] + "…"


def dt(epoch):
    try:
        return datetime.fromtimestamp(int(epoch)).strftime("%d/%m/%Y %H:%M")
    except Exception:
        return "?"


# ── Lecture de la clé API (portage éprouvé de sonde5_mapping.lire_cle_api) ──
def lire_cle_api(chemin_config):
    """Retourne (base_url_api, clé). Aucune impression de clé."""
    try:
        d = json.load(open(chemin_config))
    except FileNotFoundError:
        sys.exit("✗ Fichier introuvable : %s (code 3)" % chemin_config)
    except Exception as e:
        sys.exit("✗ JSON illisible : %s (code 4)" % e)

    cands = []
    for k, v in d.items():
        if "azura" not in k.lower():
            continue
        if isinstance(v, dict):
            base_sec = (v.get("base_url") or "").strip()
            for sk, sv in v.items():
                if isinstance(sv, str) and sv.strip() and \
                   any(m in sk.lower() for m in ("key", "cle", "token", "secret")):
                    cands.append({"sec": k, "val": sv.strip(), "base": base_sec})
        elif isinstance(v, str) and v.strip():
            cands.append({"sec": "", "val": v.strip(), "base": ""})
    if not cands:
        sys.exit("✗ Aucune section azuracast* dans %s (sections vues : %s) "
                 "(code 5)" % (chemin_config, ", ".join(sorted(d.keys()))))

    def score(c):
        nom = 0 if c["sec"].lower() == "azuracast" else 1
        imb = 0 if c["sec"] else 1
        return (nom, imb)

    cands.sort(key=score)
    cle = cands[0]["val"]
    if not cle:
        sys.exit("✗ Clé API vide (code 6)")
    base = cands[0]["base"] or "https://azuracast.2026.airvs.fr"
    if not base.endswith("/api"):
        base = base.rstrip("/") + "/api"      # idem _media_url_et_cle worker
    return base, cle


# ── HTTP via curl (canal éprouvé des sondes 1–5) ────────────────────────────
def curl_json(url, api_key, tag):
    """GET → (code, objet JSON ou None). Dump brut systématique."""
    os.makedirs(DUMPS, exist_ok=True)
    dump = os.path.join(DUMPS, "%s.json" % tag)
    try:
        r = subprocess.run(
            ["curl", "-sS", "--max-time", str(TIMEOUT_DEFAUT),
             "-H", "Authorization: Bearer %s" % api_key,
             "-H", "Accept: application/json",
             "-o", dump, "-w", "%{http_code}", url],
            capture_output=True, text=True, timeout=TIMEOUT_DEFAUT + 10)
    except subprocess.TimeoutExpired:
        return 0, None
    code = (r.stdout or "").strip()
    if code != "200":
        return code or "curl_rc_%d" % r.returncode, None
    try:
        with open(dump) as f:
            return 200, json.load(f)
    except Exception:
        return 200, None


def vers_liste(obj):
    if isinstance(obj, list):
        return obj
    if isinstance(obj, dict):
        v = obj.get("results", obj.get("rows"))
        return v if isinstance(v, list) else []
    return []


# ── RadioDJ : valeurs attendues (radiodb.songs) ─────────────────────────────
def lire_song(db, song_id):
    cur = db.cursor()
    cur.execute("SELECT artist, title, path FROM radiodb.songs WHERE ID = %s",
                (song_id,))
    row = cur.fetchone()
    cur.close()
    if not row:
        return None
    return {"artist": row[0] or "", "title": row[1] or "",
            "path": row[2] or ""}


def basename_radiodj(path):
    """Basename d'un path RadioDJ (séparateurs Windows ou Linux)."""
    p = str(path or "")
    p = p.rsplit("\\", 1)[-1]
    p = p.rsplit("/", 1)[-1]
    return p.strip()


def lire_mapping(db, song_id, sid):
    """Cache mapping 21.3 (airvs_dashboard.mapping_radiodj_azura) — ligne
    active la plus confiante. Retourne (media_id, methode, confiance) ou
    None."""
    cur = db.cursor()
    cur.execute(
        "SELECT media_id_azura, methode_matching, confiance "
        "FROM airvs_dashboard.mapping_radiodj_azura "
        "WHERE song_id_radiodj = %s AND station_id = %s AND actif = 1 "
        "ORDER BY confiance DESC LIMIT 1",
        (song_id, sid))
    row = cur.fetchone()
    cur.close()
    if not row or row[0] is None:
        return None
    return int(row[0]), (row[1] or "?"), row[2]


# ════════════════════════════════════════════════════════════════════════════
def main():
    ap = argparse.ArgumentParser(description="Sonde recette 21.7 P2 (lecture seule)")
    ap.add_argument("--config", default=None, help="config.json du worker")
    ap.add_argument("--song", type=int, default=SONG_DEFAUT)
    ap.add_argument("--media", type=int, default=MEDIA_DEFAUT,
                    help="ID média AzuraCast (défaut : cache mapping)")
    ap.add_argument("--stations", default=STATIONS_DEFAUT)
    ap.add_argument("--q", default=None,
                    help="requête homonymes (défaut : artiste RadioDJ)")
    ap.add_argument("--dbconfig", default=None)
    ap.add_argument("--dbhost", default=DB_DEFAUTS["host"])
    ap.add_argument("--dbport", default=DB_DEFAUTS["port"])
    ap.add_argument("--dbuser", default=DB_DEFAUTS["user"])
    ap.add_argument("--dbname", default=DB_DEFAUTS["database"])
    ap.add_argument("--selftest", action="store_true")
    o = ap.parse_args()

    if o.selftest:
        cas = [
            (("2024", 2024), True), (("", None), True), ((None, ""), True),
            (("Marvin Gaye", "Marvin Gaye "), True),
            (("A", "B"), False), ((None, "x"), False),
        ]
        for (a, b), attendu in cas:
            assert valeurs_egales(a, b) is attendu, (a, b)
        assert normaliser("MéRvin-GAYE ") == "mervin-gaye"
        assert basename_radiodj(r"C:\music\M Marvin Gaye - Healing (Sexual).wma") \
            == "M Marvin Gaye - Healing (Sexual).wma"
        assert basename_radiodj("/media/titre.wma") == "titre.wma"
        assert basename_radiodj("") == ""
        print("selftest OK (%d cas + basename)" % len(cas))
        return

    if not o.config:
        ap.error("--config est requis (chemin du config.json du worker)")

    stations = [int(s.strip()) for s in o.stations.split(",") if s.strip()]
    base, cle = lire_cle_api(o.config)
    print("AzuraCast : %s (clé %s)" % (base, empreinte(cle)))
    print("Dumps bruts : %s" % DUMPS)

    # 1) Valeurs attendues — MySQL obligatoire (base .30 allumée en journée)
    attendu = None
    try:
        cfg_db = {}
        if o.dbconfig:
            cfg_db = json.load(open(o.dbconfig))
            o.dbhost = cfg_db.get("host", o.dbhost)
            o.dbport = cfg_db.get("port", o.dbport)
            o.dbuser = cfg_db.get("user", o.dbuser)
        dbpass = cfg_db.get("password") or os.environ.get("SONDE_DB_PASS") or \
            getpass.getpass("Mot de passe MySQL %s@%s (masqué) : " %
                            (o.dbuser, o.dbhost))
        import pymysql
        db = pymysql.connect(host=o.dbhost, port=int(o.dbport),
                             user=o.dbuser, password=dbpass,
                             charset=DB_DEFAUTS["charset"])
        attendu = lire_song(db, o.song)
        if not attendu:
            db.close()
            sys.exit("✗ songs ID %s introuvable (code 7)" % o.song)
        mapping = {}
        for sid in stations:
            try:
                mapping[sid] = lire_mapping(db, o.song, sid)
            except Exception as e2:
                print("[INFO] mapping illisible station %d (%s) — utilisez "
                      "--media pour forcer un ID." % (sid, e2.__class__.__name__))
                mapping[sid] = None
        db.close()
        print("RadioDJ songs %s : artist=%r title=%r"
              % (o.song, attendu["artist"], attendu["title"]))
        if attendu.get("path"):
            print("  path RadioDJ : %r → basename %r"
                  % (attendu["path"], basename_radiodj(attendu["path"])))
    except ImportError:
        sys.exit("✗ pymysql absent sur cette machine — pip3 install pymysql "
                 "(code 7)")
    except SystemExit:
        raise
    except Exception as e:
        sys.exit("✗ MySQL indisponible (%s : %s) — base .30 éteinte ? "
                 "(code 7)" % (e.__class__.__name__, e))

    q = o.q or attendu["artist"] or attendu["title"]
    mots = set(normaliser(attendu["artist"]).split()) | \
        set(m for m in normaliser(attendu["title"]).split() if len(m) >= 4)

    # 2) GET du média résolu (même endpoint que la garde « déjà à jour »)
    codes_verdict = []
    bn_song = basename_radiodj(attendu.get("path"))
    for sid in stations:
        # média étudié : --media (override) OU cache mapping 21.3
        if o.media is not None:
            m_sid, src_reso = o.media, "--media (override)"
        elif mapping.get(sid):
            m_sid = mapping[sid][0]
            src_reso = "cache mapping (méthode %s, confiance %s)" % (
                mapping[sid][1], mapping[sid][2])
        else:
            print("\n── Station %d — média non résolu : --media absent et "
                  "aucune ligne active du cache mapping → donnez --media "
                  "ou vérifiez le sync mapping." % sid)
            codes_verdict.append(2)
            continue
        url = "%s/station/%d/file/%d" % (base, sid, m_sid)
        code, m = curl_json(url, cle, "s%d_media" % sid)
        print("\n── Station %d — média %d (GET %s) [%s]"
              % (sid, m_sid, url.replace(base, ""), src_reso))
        if code != 200 or not isinstance(m, dict):
            print("   ABSENT : HTTP %s — le cache mapping pointe un média "
                  "disparu (supprimé/déplacé). Relocalisation par basename..."
                  % code)
            codes_verdict.append(2)
            if bn_song:
                rurl = "%s/station/%d/files?q=%s" % (base, sid, quote(bn_song))
                code3, liste3 = curl_json(rurl, cle, "s%d_relocalisation" % sid)
                items3 = vers_liste(liste3) if code3 == 200 else []
                retrouves = [it for it in items3
                             if basename_radiodj(it.get("path") or "").lower()
                             == bn_song.lower()]
                if retrouves:
                    for it in retrouves[:5]:
                        print("   ➜ FICHIER RETROUVÉ sous l'ID %s (path %r) — "
                              "média déplacé/renommé dans AzuraCast ; le "
                              "worker corrigé (2026.11.28-A) re-résoudra "
                              "par recherche et propagera dessus."
                              % (it.get("id"), it.get("path")))
                else:
                    print("   ➜ introuvable par basename dans AzuraCast — "
                          "le fichier a été SUPPRIMÉ côté AzuraCast ; "
                          "l'enregistrement sur ce titre restera en échec "
                          "lecture tant que le fichier n'existe pas.")
            continue
        titre_az = m.get("title") or ""
        artiste_az = m.get("artist") or ""
        print("   title  média : %r" % titre_az)
        print("   artist média : %r" % artiste_az)
        if m.get("mtime"):
            print("   mtime : %s" % dt(m.get("mtime")))
        cf = m.get("custom_fields") or {}
        if cf:
            print("   custom_fields (types) :")
            n_num = 0
            for k2, v2 in cf.items():
                vs = repr(v2)
                if len(vs) > 80:
                    vs = vs[:77] + "..."
                print("     - %s : %s = %s" % (k2, type(v2).__name__, vs))
                if isinstance(v2, (int, float)) and not isinstance(v2, bool):
                    n_num += 1
            if n_num:
                print("   ⚠ %d valeur(s) NUMÉRIQUE(S) dans le GET — envoyées "
                      "telles quelles dans un PUT, AzuraCast renverrait "
                      "HTTP 500 TypeError (tâche #46969). Le worker corrigé "
                      "(2026.11.28-A) convertit TOUTES les valeurs en "
                      "chaînes avant PUT." % n_num)
        t_ok = valeurs_egales(titre_az, attendu["title"])
        a_ok = valeurs_egales(artiste_az, attendu["artist"])
        if t_ok and a_ok:
            print("   ➜ PROPAGÉ : title et artist ÉGAUX aux valeurs attendues "
                  "(critère exact du worker) — la propagation EST effective "
                  "sur ce média.")
            codes_verdict.append(0)
        else:
            print("   ➜ ÉCART : title %s / artist %s — rapporter la sortie "
                  "à l'agent." % ("ÉGAUX" if t_ok else "DIFFÉRENT",
                                  "ÉGAUX" if a_ok else "DIFFÉRENT"))
            codes_verdict.append(1)

        # 3) Homonymes (le triplon) — recherche puis filtre local
        qurl = "%s/station/%d/files?q=%s" % (base, sid, quote(q))
        code2, liste = curl_json(qurl, cle, "s%d_recherche" % sid)
        items = vers_liste(liste) if code2 == 200 else []
        jumeaux = []
        for it in items:
            blob = normaliser((it.get("artist") or "") + " " +
                              (it.get("title") or ""))
            hits = sum(1 for mo in mots if mo and mo in blob)
            if hits >= 2 or (normaliser(attendu["artist"]) and
                             normaliser(attendu["artist"]) in blob):
                jumeaux.append(it)
        if jumeaux:
            print("   homonymes (recherche %r, %d résultat(s) filtrés) :"
                  % (q, len(jumeaux)))
            for it in jumeaux[:MAX_HOMONYMES]:
                marque = "  ← média résolu par le worker" \
                    if int(it.get("id") or -1) == m_sid else ""
                print("     - id %s : %r / %r%s"
                      % (it.get("id"), it.get("title"), it.get("artist"),
                         marque))
            print("   ➜ dans l'interface AzuraCast, identifier le média par "
                  "son ID : le bon média de l'édition est le %d."
                  % m_sid)
        else:
            if code2 != 200:
                print("   homonymes : recherche indisponible (HTTP %s) — "
                      "non bloquant." % code2)
            else:
                print("   homonymes : aucun autre média proche détecté.")

    print("\n══ Verdict : %s" %
          ("PROPAGÉ sur toutes les stations — propagation effective."
           if not codes_verdict or max(codes_verdict) == 0
           else ("ÉCART réel détecté — rapporter la sortie à l'agent."
                 if 1 in codes_verdict else
                 "média ABSENT (404) — cf. relocalisation ci-dessus ; le "
                 "worker corrigé 2026.11.28-A re-résout par recherche et "
                 "n'émet plus de PUT sur un média introuvable.")))
    sys.exit(max(codes_verdict) if codes_verdict else 2)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit(130)
