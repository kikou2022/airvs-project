#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Recette — lot 2026.12.25-B (horloge 24 h + thème sombre Bootstrap).

À lancer depuis la RACINE de la repo, APRÈS git am des patchs du lot :
    python3 <dossier du lot>/test_lot_20261225b.py
(les tests W lisent le worker réel de la repo airvs_worker/)

Vérifie, sur un export .liq de recette EMBARQUÉ (généré par le script
lui-même, aucun fichier externe requis) :
  H1  : version du générateur (VERSION_GENERATEUR + meta.generateur) ;
  H2  : vue HORLOGE présente — 3 modes (cadran / anneaux / lignes),
        pictogrammes SVG, aiguille « maintenant », légende par groupes ;
  H3  : thème sombre — color-scheme dark, fond slate-900, classes
        Bootstrap réelles (btn / form-control / form-select) sans CDN ;
  H4  : noms des jours ENTIERS partout, plus de tableau JC (LUN/MAR/…) ;
  H5  : info-bulles explicites — « fenêtre du prédicat : déclenchement
        au DÉBUT », « instant : le prédicat ne devient vrai qu'à cette
        minute », « sommet horaire », relais schedule_switch ;
  H6  : familles enrichies (code ID20/BAG/…, picto, groupe, desc) dans
        le JSON embarqué ;
  H7  : API inchangée — construire_donnees(chemin, m3u_dir, titre) /
        construire_html(donnees), CLI --verifier / -o / --json ;
  H8  : parsage inchangé — 0 prédicat non analysé, occurrences par jour,
        contrôle « Total vendredi » du script de recette ;
  H9  : lot 22 rétro-compatible — structure des vues existantes
        (semaine / jour / heure / tableau / chaîne / playlists) intacte.
  W1-W4 (v2) : worker — garde générateur du md5-skip : un cache écrit
        par une ANCIENNE version du générateur est régénéré même si le
        .liq n'a pas changé (sinon la nouvelle grille sombre ne serait
        jamais apparue) ; skip SEULEMENT si md5 ET version identiques ;
        méta 'generateur' stockée à l'UPSERT ; _version_generateur().

Le lot 2026.12.25-A (maquette) restait une proposition : ce lot porte le
rendu dans le générateur de production (option B « rendu natif »).
"""

import importlib
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

# ---------------------------------------------------------------- localisation
ICI = Path(__file__).resolve().parent


def _trouver_generateur():
    candidats = [
        ICI.parent.parent / "airvs_worker" / "generateur_grille_sequences.py",
        Path.cwd() / "generateur_grille_sequences.py",
        Path.cwd() / "airvs_worker" / "generateur_grille_sequences.py",
        ICI / "generateur_grille_sequences.py",
    ]
    for chemin in candidats:
        if chemin.is_file():
            sys.path.insert(0, str(chemin.parent))
            return importlib.import_module("generateur_grille_sequences"), chemin
    raise SystemExit("generateur_grille_sequences.py introuvable (repo, CWD ou dossier du lot).")


# ---------------------------------------------------------------- export .liq embarqué
LIQ = """# Exported 2026/12/25_0900
# AzuraCast v0.24.3 Stable
# Liquidsoap 2.4.7
environment.set("TZ", {str_1|Europe/Paris|str_1})
settings.azuracast.media_path := "/var/azuracast/stations/airvs_2025-2/media"
settings.azuracast.api_url := "http://azuracast.internal/rest"
settings.azuracast.liquidsoap_api_port := 2420
settings.azuracast.default_fade := 0.01
settings.azuracast.enable_crossfade := "false"
playlist_top_horaire_09 = playlist(id={str_1|24|str_1},mime_type="audio/mpeg",mode="randomize",reload_mode="watch","/var/azuracast/stations/airvs_2025-2/playlists/playlist_top_horaire_09.m3u")
live = input.harbor({str_2|/streamer|str_2}, id = "input_streamer", port = 8100, auth = azuracast.dj_auth)
requests = request.queue(id="requests", interactive=true)
interrupting_queue = request.queue(id="interrupting_requests", interactive=false)
radio = random(id="standard_playlists", weights=[], [])
radio = azuracast.enable_autodj(radio)
radio = interrupting_fallback([interrupting_queue, requests_fallback([requests, radio])])
# startcustomconfig(custom_config_pre_fade)
# Séquences HORAIRE — v1.9.14 du 25/12/2026 — recette lot 2026.12.25-B
# Total vendredi : 3 déclenchements
id_musique_queue = request.queue(id="id_musique_queue")
special_queue = request.queue(id="special_queue")
annee_queue = request.queue(id="annee_queue")
def play_id_musique_queue(a, b) =
  pick_random_and_push(id_musique_queue, a)
  pick_random_and_push(id_musique_queue, b)
end
def play_special_queue(a, b) =
  pick_random_and_push_low(special_queue, a)
  pick_random_and_push(special_queue, b)
end
def play_annee_queue(a, b) =
  pick_random_and_push_low(annee_queue, a)
  pick_random_and_push(annee_queue, b)
end
id_top20_07 = "/var/azuracast/stations/airvs_2025-2/playlists/playlist_id_top20_07.m3u"
top_20_07 = "/var/azuracast/stations/airvs_2025-2/playlists/playlist_top_20_07.m3u"
virgule_special = "/var/azuracast/stations/airvs_2025-2/playlists/playlist_virgule_special.m3u"
selection_special_1_fen = "/var/azuracast/stations/airvs_2025-2/playlists/playlist_selection_special_1_fen.m3u"
id_80s = "/var/azuracast/stations/airvs_2025-2/playlists/playlist_id_80s.m3u"
selection_annee = "/var/azuracast/stations/airvs_2025-2/playlists/playlist_selection_annee.m3u"
radio = fallback(track_sensitive=true, [id_musique_queue, special_queue, annee_queue, radio])
# ID MUSIQUE — jingle à :07 de chaque heure (lundi/mardi : atome minute)
thread.when(predicate.activates({(1w or 2w) and 07m}), fun() -> play_id_musique_queue(id_top20_07, top_20_07))
# PROMO SPECIAL — fenêtre vendredi 08h30-10h00
thread.when(predicate.activates({(5w) and (08h30m-10h00m)}), fun() -> play_special_queue(virgule_special, selection_special_1_fen))
# PROMO ANNEE — instant vendredi 14h15
thread.when(predicate.activates({(5w) and (14h15m-14h15m)}), fun() -> play_annee_queue(id_80s, selection_annee))
# PROMO ANNEE — fenêtre vendredi 18h00-19h00
thread.when(predicate.activates({(5w) and (18h00m-19h00m)}), fun() -> play_annee_queue(id_80s, selection_annee))
# endcustomconfig(custom_config_pre_fade)
# startcustomconfig(custom_config_pre_live)
# TOP HORAIRE (TOTH) — recette
standard_queue = request.queue(id="standard_queue")
def play_standard_queue(a) =
  pick_random_and_push(standard_queue, a)
end
def play_standard_queue_wed(a, b) =
  pick_random_and_push(standard_queue, a)
  pick_random_and_push(standard_queue, b)
end
time_09 = "/var/azuracast/stations/airvs_2025-2/playlists/playlist_top_horaire_09.m3u"
thread.when(predicate.activates({(1w or 2w or 3w or 4w or 5w or 6w or 7w) and 09h00m}), fun() -> play_standard_queue(time_09))
time_21_mer = "/var/azuracast/stations/airvs_2025-2/playlists/playlist_top_horaire_21_mer.m3u"
time_21 = "/var/azuracast/stations/airvs_2025-2/playlists/playlist_top_horaire_21.m3u"
thread.when(predicate.activates({(1w or 2w or 3w or 4w or 5w or 6w or 7w) and 21h00m}), fun() -> play_standard_queue_wed(time_21_mer, time_21))
# endcustomconfig(custom_config_pre_live)
relais_mary = mksafe(buffer(buffer=8., input.http({str_3|http://mary.fluxdistant.example:8000/stream|str_3})))
radio = smooth_add(duration=2., p=0.1, normal=radio, special=switch([predicate.once({00m10s}), standard_queue]))
radio = switch(id="schedule_switch", track_sensitive=false, [ ({ 3w and 6h0m-23h30m }, relais_mary), ({true}, radio) ])
output.icecast(%ffmpeg(format="mp3", %audio(codec="libmp3lame", ac=2, ar=44100, b="128k")), id="airvs_2025_2_local", host="127.0.0.1", port=8000, mount="/airvs20252.mp3", name="AIRVS 2025-2", description="Station de pré-production AIRVS 2025-2", password="x")
"""

# ---------------------------------------------------------------- recette
_ERREURS = []
_TOTAL = [0]


def _verif(condition, etiquette, detail):
    _TOTAL[0] += 1
    print(("PASS  " if condition else "FAIL  ") + etiquette + " — " + detail)
    if not condition:
        _ERREURS.append(etiquette)


gen, chemin_gen = _trouver_generateur()
verif = lambda c, e, d: _verif(c, e, d)  # noqa: E731

# ---- H1 version
verif(getattr(gen, "VERSION_GENERATEUR", "") == "2026.12.25-B",
      "H1a", "VERSION_GENERATEUR == 2026.12.25-B (trouvé : %s)"
      % getattr(gen, "VERSION_GENERATEUR", "?"))
verif(getattr(gen, "JOURS", {}).get(5) == "Vendredi",
      "H1b", "JOURS inchangé (noms complets côté Python)")

# ---- export embarqué + données
tmp = Path(tempfile.mkdtemp(prefix="lot20261225b_"))
liq = tmp / "recette.liq"
liq.write_text(LIQ, encoding="utf-8")
donnees = gen.construire_donnees(str(liq))
html = gen.construire_html(donnees)
meta = donnees["meta"]
station = donnees.get("station") or {}
tot = meta.get("totaux") or {}

verif(meta.get("generateur") == "2026.12.25-B", "H1c",
      "meta.generateur transmis dans le JSON (worker → data_json)")

# ---- H8 parsage inchangé
verif(not meta["non_analyses"], "H8a",
      "0 prédicat non analysé (%d signalé(s))" % len(meta["non_analyses"]))
verif(tot.get("sequences") == 4 and tot.get("toth") == 2 and tot.get("relais") == 1,
      "H8b", "totaux : 4 séquences / 2 TOTH / 1 relais (trouvé %s)" % tot)
vendredi = meta["total_par_jour"].get("5")
verif(vendredi == 3 and meta["controle"]["ok"],
      "H8c", "vendredi = 3 déclenchements, contrôle du commentaire OK (trouvé %s)" % vendredi)
mercredi_seq = meta["total_par_jour"].get("3")
verif(mercredi_seq == 0, "H8d", "mercredi : 0 séquence (relais seul)")
verif(station.get("relais", {}).get("url", "").startswith("http://mary"),
      "H8e", "relais relu du switch (3w 6h00-23h30)")

# ---- H2 vue HORLOGE
verif("function renderHorloge()" in html, "H2a", "fonction renderHorloge présente")
verif("dessCadran" in html and "dessAnneaux" in html and "dessLignesH" in html,
      "H2b", "trois modes : cadran / anneaux / lignes")
for symb in ("p-cloche", "p-sat", "p-engr", "p-mega", "p-micro", "p-sac", "p-note"):
    verif('id="%s"' % symb in html, "H2c", "pictogramme SVG embarqué : %s" % symb)
verif("h-jour" in html and "h-vue" in html and "panneau-h" in html,
      "H2d", "sélecteur de jours interne + modes + panneau détail")
verif('id="vue-horloge"' in html, "H2e", "section vue-horloge déclarée")
verif("renderHorloge();},30000)" in html, "H2f",
      "rafraichissement 30 s (aiguille maintenant)")
verif("HORLOGE" in html and 'aj("HORLOGE"' in html, "H2g", "onglet HORLOGE déclaré en tête")

# ---- H3 thème sombre
verif('<meta name="color-scheme" content="dark">' in html, "H3a", "color-scheme dark")
verif("--bg:#0F172A" in html and "--panneau:#1E293B" in html, "H3b",
      "palette slate-900/800 (fond noir inversé)")
verif("link rel" not in html and "https://" not in html, "H3c",
      "aucune ressource externe (page autonome, zero CDN)")
verif('class="btn btn-sm btn-outline-light"' in html and
      'class="btn btn-sm btn-primary"' in html, "H3d",
      "classes Bootstrap réelles sur les boutons (btn/btn-sm/outline/primary)")
verif("form-control" in html and "form-select" in html, "H3e",
      "classes Bootstrap réelles sur les champs (form-control/form-select)")
verif(".infobulle{position:fixed" in html, "H3f", "info-bulle restylée sombre")

# ---- H4 jours entiers
verif("var JC=" not in html, "H4a", "tableau JC (LUN/MAR/…) supprimé")
verif('var JJ=[null,"Lundi","Mardi","Mercredi","Jeudi","Vendredi","Samedi","Dimanche"];' in html,
      "H4b", "unique tableau JJ — noms complets")
occurrences_jj = len(re.findall(r"JJ\[j", html))
verif(occurrences_jj >= 4, "H4c",
      "jours entiers utilisés aux 4 points d'usage (onglets/sélecteur/tableau/CSV : %d)" % occurrences_jj)
verif("grille_sequences_\"+JJ[j].toLowerCase()" in html, "H4d",
      "export CSV nommé du jour complet (vendredi.csv)")

# ---- H5 info-bulles explicites
for morceau, et, det in [
    ("déclenchement au DÉBUT de la fenêtre", "H5a", "sémantique fenêtre du prédicat"),
    ("le prédicat ne devient vrai qu'à cette minute", "H5b", "sémantique instant"),
    ("sommet horaire", "H5c", "sémantique TOTH (superposition)"),
    ("fenêtre du schedule_switch", "H5d", "sémantique relais"),
]:
    verif(morceau in html, et, det)

# ---- H6 familles enrichies
fams = {f["cle"]: f for f in donnees["familles"]}
verif(fams.get("id_musique", {}).get("code") == "ID20" and
      fams.get("rotation", {}).get("code") == "ADJ", "H6a",
      "codes des familles dans le JSON (ID20/BAG/PRO/…/ADJ)")
verif(fams.get("toth", {}).get("picto") == "cloche" and
      fams.get("relais", {}).get("picto") == "sat", "H6b", "pictos des familles")
verif(fams.get("id_musique", {}).get("groupe") == "Musique" and
      fams.get("toth", {}).get("groupe") == "Signal", "H6c",
      "groupes de légende (Musique/Promo/…/Technique)")
verif(all(f.get("desc") for f in donnees["familles"]), "H6d",
      "descriptions des familles (panneau de détail)")

# ---- H7 API inchangée (drop-in worker)
import inspect  # noqa: E402
sig = str(inspect.signature(gen.construire_donnees))
verif("m3u_dir" in sig and "titre" in sig, "H7a",
      "construire_donnees(chemin, m3u_dir, titre) — signature inchangée")
r = subprocess.run([sys.executable, str(chemin_gen), "--verifier", str(liq)],
                   capture_output=True, text=True)
verif(r.returncode == 0 and "Générateur : 2026.12.25-B" in r.stdout, "H7b",
      "CLI --verifier OK (exit 0, version affichée)")
out_html = tmp / "grille.html"
r2 = subprocess.run([sys.executable, str(chemin_gen), str(liq),
                    "-o", str(out_html)], capture_output=True, text=True)
contenu = out_html.read_text(encoding="utf-8") if out_html.is_file() else ""
verif(r2.returncode == 0 and out_html.is_file() and out_html.stat().st_size > 60000
      and "renderHorloge" in contenu and "--bg:#0F172A" in contenu,
      "H7c", "CLI -o produit la page sombre avec horloge (taille %d o)"
      % (out_html.stat().st_size if out_html.is_file() else 0))

# ---- H9 rétro-compatibilité des autres vues
for vue in ("vue-semaine", "vue-jour", "vue-heure", "vue-tableau", "vue-chaine",
            "vue-playlists"):
    verif('id="%s"' % vue in html, "H9a", "section %s conservée" % vue)
verif("renderSemaine" in html and "renderTableau" in html and
      "renderPlaylists" in html, "H9b", "rendus des vues historiques intacts")
verif(json.loads(re.search(r'<script id="donnees" type="application/json">(.*?)</script>',
                            html, re.S).group(1))["meta"]["totaux"]["sequences"] == 4,
      "H9c", "JSON embarqué lisible (totaux séquences = 4)")


# ---- W1-W4 (v2) : worker — garde générateur du md5-skip ---------------
def _trouver_worker():
    for base in (ICI.parent.parent, Path.cwd(), ICI):
        cand = base / "airvs_worker" / "worker_ubuntu.py"
        if cand.is_file():
            return cand
    return None


chemin_worker = _trouver_worker()
_ETIQUETTES_W = ["W1a", "W1b", "W1c", "W1d", "W2a", "W2b", "W2c",
                 "W3a", "W3b", "W4"]

if chemin_worker is None:
    for _e in _ETIQUETTES_W:
        verif(False, _e, "worker_ubuntu.py introuvable — lancer depuis la "
              "racine de la repo (après git am)")
else:
    source_worker = chemin_worker.read_text(encoding="utf-8")
    verif("def _version_generateur" in source_worker
          and "meta_cache.get('generateur')" in source_worker, "W1a",
          "garde générateur présente dans le source du worker")
    verif("SELECT source_md5, meta FROM airvs_sequences_cache" in source_worker,
          "W1b", "SELECT du md5-skip étendu à la colonne meta")
    verif("'generateur': meta.get('generateur')" in source_worker, "W1c",
          "méta 'generateur' stockée à l'UPSERT du cache")

    import ast as _ast
    import os
    import shutil

    _voulues = {"_md5_export_stable", "_iso_vers_datetime_mysql",
                "_version_generateur", "executer_sequences_regen"}

    def _extraire_def(source, nom):
        """Fonction réelle extraite par TEXTE (robuste : aucun parse du
        fichier entier requis — le définitions top-level se coupent au
        premier retour en colonne 0)."""
        lignes = source.split("\n")
        debut = fin = None
        for i, l in enumerate(lignes):
            if l.startswith("def %s(" % nom):
                debut = i
                break
        if debut is None:
            return None
        for j in range(debut + 1, len(lignes)):
            l = lignes[j]
            if l and not l[0].isspace():
                fin = j
                break
        if fin is None:
            fin = len(lignes)
        return "\n".join(lignes[debut:fin]).rstrip()

    _segs = {nom: _extraire_def(source_worker, nom) for nom in _voulues}
    _segs = {n: s for n, s in _segs.items() if s}
    for _n, _s in _segs.items():
        _ast.parse(_s)  # chaque fonction extraite est du Python valide
    verif(set(_voulues) == set(_segs), "W1d",
          "fonctions réelles du worker extraites (parse OK) : %s"
          % ", ".join(sorted(_segs)))
    _segs_liste = [_segs[n] for n in sorted(_segs)]

    class _CurSelect:
        def __init__(self, ligne):
            self.ligne = ligne
        def execute(self, sql, params):
            self.sql = sql
        def fetchone(self):
            return self.ligne
        def close(self):
            pass

    class _CurInsert:
        def __init__(self):
            pass
        def execute(self, sql, params):
            _inserts.append((sql, params))
        def close(self):
            pass

    class _FakeDB:
        def __init__(self, role, ligne=None):
            self.role, self.ligne = role, ligne
        def cursor(self, dc=None):
            if self.role == "select":
                return _CurSelect(self.ligne)
            return _CurInsert()
        def commit(self):
            pass
        def close(self):
            pass

    class _Cursors:
        DictCursor = "dict"

    def _run_worker(ligne_cache):
        """Exécute les fonctions RÉELLES du worker (extraction texte)
        dans un espace instrumenté : pymysql/logger/fetch factices."""
        logs, _phase = [], {"n": 0}

        class _FakePymy:
            cursors = _Cursors
            def connect(self, **kw):
                _phase["n"] += 1
                return _FakeDB("select" if _phase["n"] == 1 else "insert",
                               ligne_cache)
        ns = {
            "pymysql": _FakePymy(), "DB_CONFIG": {},
            "logger": lambda t, m: logs.append(m),
            "lire_config_sequences": lambda force=False: {
                "station_id": 7, "auto_regen_actif": True},
            "_fetch_liquidsoap_export": lambda sid: LIQ,
            "SEQUENCES_GENERATEUR": str(chemin_gen),
            "json": json, "os": os, "shutil": shutil, "subprocess": subprocess,
            "sys": sys,
        }
        exec("\n\n\n".join(_segs_liste), ns)
        ns["executer_sequences_regen"](1, {})
        return ns, logs, _phase["n"]

    _inserts = []
    ns0, logs0, n0 = _run_worker({"source_md5": None, "meta": "{}"})
    md5_src = ns0["_md5_export_stable"](LIQ)

    # W2 : cache ANCIEN (md5 identique, méta sans version) → régénération
    _inserts.clear()
    ns0, logs0, n0 = _run_worker({"source_md5": md5_src,
                                   "meta": json.dumps({"nb_triggers": 4})})
    verif(any("Générateur mis à jour" in m and "2026.12.25-B" in m
              for m in logs0), "W2a",
          "cache ancien → « Générateur mis à jour (… → 2026.12.25-B) — "
          "régénération du cache » (log réel : %s)"
          % next((m for m in logs0 if "Générateur" in m), "aucun")[:60])
    verif(n0 == 2 and len(_inserts) == 1, "W2b",
          "régénération complète : SELECT puis UPSERT (connexions : %d, "
          "UPSERT : %d)" % (n0, len(_inserts)))
    _parametres_upsert = _inserts[-1][1] if _inserts else ()
    verif(len(_parametres_upsert) >= 7
          and '"generateur": "2026.12.25-B"' in _parametres_upsert[6]
          and _parametres_upsert[4], "W2c",
          "l'UPSERT stocke la grille + la méta 'generateur' (%d octets HTML)"
          % len(_parametres_upsert[4] or ""))

    # W3 : cache À JOUR (md5 ET générateur identiques) → skip
    _inserts.clear()
    ns1, logs1, n1 = _run_worker({"source_md5": md5_src,
                                   "meta": json.dumps({"generateur":
                                                       "2026.12.25-B",
                                                       "nb_triggers": 4})})
    verif(any("Inchangé (md5 identique, générateur 2026.12.25-B)" in m
              for m in logs1), "W3a",
          "md5 + version identiques → « Inchangé (md5 identique, générateur "
          "2026.12.25-B) — cache conservé »")
    verif(n1 == 1 and not _inserts, "W3b",
          "aucune écriture : 1 seule connexion (SELECT), aucun UPSERT")

    # W4 : _version_generateur() lit le générateur déployé
    verif(ns0["_version_generateur"]() == "2026.12.25-B", "W4",
          "_version_generateur() importe VERSION_GENERATEUR du générateur "
          "déployé (trouvé : %r)" % ns0["_version_generateur"]())


print()
print("=" * 72)
print("RÉSULTAT : %d/%d" % (_TOTAL[0], _TOTAL[0] - len(_ERREURS)))
if _ERREURS:
    print("ÉCHECS :", ", ".join(_ERREURS))
    sys.exit(1)
print("RECETTE LOT 2026.12.25-B : OK")
