#!/usr/bin/env bash
# ============================================================================
#  INSTALLEUR AUTOCONTENU — Lot 2026.12.29-A « une carte par station »
# ----------------------------------------------------------------------------
#  Répond au retour exploitant du 28/12 au soir, après recette du lot 28-A :
#  « RETOURS PEU CLAIRS ET PEU ERGONOMIQUES, REVOIS L'ENSEMBLE DES OUTILS
#  DE MONITORING. » Le fond du 28-A était bon (garde is-active, volume 1 SSH)
#  mais la forme restait insuffisante. Ce lot refait la PRÉSENTATION :
#   1. FIN des onglets de station : Station 7 et Station 6 sont DEUX cartes
#      toujours visibles — chacune porte SON état (EN LECTURE / À L'ARRÊT /
#      SERVICE ARRÊTÉ / INJOIGNABLE), SA machine, SON titre, SON volume et
#      SES boutons. Impossible de se demander laquelle est active ou sur
#      laquelle agissent les boutons (retours n° 1 et 4 du 28/12) ;
#   2. Bascule ASYNCHRONE à étapes RÉELLES : le serveur rend la main
#      immédiatement (202 + job_id), un thread exécute stop/start/enregistre-
#      ment étape par étape, l'UI affiche chaque VRAIE étape avec sa durée
#      réelle (fin de la barre de progression fictive déduite d'un chrono) ;
#      le suivi survit à un rechargement de page ;
#   3. Messages en français clair : fini « assignment « stopped » »,
#      « sélecteur d'hôte », le ssh None@None et les NetworkError nus ;
#   4. Timeout systemctl 40 s (25 s ne suffisaient pas sur dell chargée) —
#      l'attente est désormais affichée en direct, donc plus un problème ;
#   5. Overview enrichi (titre en cours + depuis) : les deux cartes vivent
#      en continu, 1 SSH par station.
#
#  CE FICHIER CONTIENT TOUT : les 2 patchs git + la recette (132 tests).
#  Rien d'autre à télécharger. Rien à extraire. Aucun dossier de lot requis.
#
#  Usage  : bash installe_lot_20261229A.sh [chemin-de-la-repo]
#  Défaut : ~/Documents/Projets_2026/Projet_AIRVS/dashboard
#
#  Prérequis : lot 2026.12.28-A APPLIQUÉ (PLAYER_BP_VERSION
#  « 2026.12.28-A » détecté — appliqué en local, non poussé) — le contrôleur
#  refuse sinon. Les 2 commits créés restent LOCAUX (rien n'est poussé).
#  Ré-exécutable sans risque (2ᵉ passage : lot détecté, recette seule).
#  Annulation juste après installation : git reset --hard HEAD~2
#  (retire les 2 commits du lot 29-A, garde les lots 27-A et 28-A).
#
#  CE LOT NE TOUCHE AUCUN FICHIER airvs_worker/ — le worker .17 n'a PAS
#  besoin d'être redémarré (seul le dashboard .39 est à redéployer).
#  utils.py n'est PAS retouché (les timeouts paramétrables + ConnectTimeout
#  du lot 27-A sont conservés — vérifié par la recette M2).
# ============================================================================
set -u

REPO="${1:-$HOME/Documents/Projets_2026/Projet_AIRVS/dashboard}"

die() {
    echo
    echo "*** ÉCHEC : $*"
    echo "*** Rien n'a été poussé — la repo reste à son état de départ."
    exit 1
}

echo "== [1/5] ouverture de la repo =="
cd "$REPO" 2>/dev/null || die "repo introuvable : $REPO — relancez : bash $0 <chemin-de-la-repo>"
{ [ -d airvs_worker ] && [ -d airvs_dashboard_v2 ]; } \
    || die "$REPO n'est pas la repo dashboard (airvs_worker/ introuvable)"
echo "   repo : $REPO"

echo "== [2/5] nettoyage d'une session « git am » interrompue (le cas échéant) =="
if [ -d .git/rebase-apply ]; then
    git am --abort 2>/dev/null || rm -rf .git/rebase-apply
    echo "   .git/rebase-apply trouvé → nettoyé (git am --abort)"
else
    echo "   aucune session interrompue — rien à nettoyer"
fi

echo "== [3/5] contrôle de la base : lot 2026.12.28-A appliqué =="
PLY="airvs_dashboard_v2/blueprints/player.py"
DEJA=0
if grep -q 'PLAYER_BP_VERSION = "2026.12.29-A"' "$PLY" 2>/dev/null; then
    DEJA=1
    echo "   base OK — le lot 29-A est DÉJÀ appliqué : passage direct à la recette"
elif grep -q 'PLAYER_BP_VERSION = "2026.12.28-A"' "$PLY" 2>/dev/null; then
    echo "   base OK (PLAYER_BP_VERSION 2026.12.28-A détecté) — HEAD : $(git log --oneline -1)"
else
    die "PLAYER_BP_VERSION ni 28-A ni 29-A détecté — appliquer d'abord le lot 2026.12.28-A (bash installe_lot_20261228A.sh)"
fi

echo "== [4/5] écriture des fichiers embarqués + contrôle md5 =="
TMP="$(mktemp -d /tmp/lot29a.XXXXXX)" || die "mktemp impossible"
trap 'rm -rf "$TMP"' EXIT
cat > "$TMP/0001.patch" <<'FIN_EMBARQUE_0001'
From 8f73507ddd342fefede283b19627cd00a5fcb770 Mon Sep 17 00:00:00 2001
From: Z <z@container>
Date: Sun, 27 Dec 2026 17:48:41 +0000
Subject: [PATCH 1/2] feat(monitoring): une carte par station + bascule async
 etapes reelles
MIME-Version: 1.0
Content-Type: text/plain; charset=UTF-8
Content-Transfer-Encoding: 8bit

Retour exploitant du 28/12 au soir : « retours peu clairs et peu
ergonomiques — revois l'ensemble des outils de monitoring ».
- player: PLAYER_BP_VERSION 29-A ; bascule ASYNCHRONE (job + thread,
  202 + job_id) dont les VRAIES etapes sont publiees via la nouvelle
  route /api/monitoring/switch_job/<id> (duree reelle par etape,
  chrono) ; une seule bascule a la fois (409) ; rollback affiche
  comme une etape ; garde is-active 28-A conservee ; timeout
  systemctl 40 s ; overview enrichi (titre + depuis + sub_state,
  1 SSH par station) ; messages en francais clair (fini
  « assignment stopped » et le ssh None@None sur station arretee)
- index: onglets supprimes -> DEUX cartes de station autonomes (etat
  en mots, machine, titre, volume, boutons, stepper, messages) +
  entete « Details » explicite + badge de synthese X/2 ;
  cache-buster ?v=4
- pont-player: cartes rendues par polling overview 15 s ; bascule
  suivie en direct (polling 1,5 s, reprise apres rechargement via
  sessionStorage, machine liberee preselectionnee pour la station
  arretee par la bascule) ; volume par station silencieux + relire ;
  boutons grises selon l'etat ; plus aucune fonction window.*
- style: .station-card (5 etats) + .stchip + .st-stepper ; styles
  d'onglets 28-A supprimes
---
 airvs_dashboard_v2/blueprints/player.py       |  462 +++++--
 airvs_dashboard_v2/index.html                 |  214 +--
 airvs_dashboard_v2/static/css/style.css       |   99 +-
 .../static/js/modules/pont-player.js          | 1159 +++++++++--------
 4 files changed, 1183 insertions(+), 751 deletions(-)

diff --git a/airvs_dashboard_v2/blueprints/player.py b/airvs_dashboard_v2/blueprints/player.py
index 41219a0..a2a20f6 100644
--- a/airvs_dashboard_v2/blueprints/player.py
+++ b/airvs_dashboard_v2/blueprints/player.py
@@ -18,7 +18,9 @@ Phase 1 multi-stations (2026-10-29) :
 import json
 import os
 import re
+import threading
 import time
+import uuid
 
 import pymysql
 import subprocess as sp
@@ -46,7 +48,10 @@ player_bp = Blueprint('player', __name__)
 # Lot 2026.12.28-A — visibilité des onglets + bascule robuste (CR du lot) :
 # systemctl en 25 s avec garde is-active (anti-faux-échec/anti-rollback),
 # volume ALSA en 1 seule commande SSH, route /api/monitoring/overview.
-PLAYER_BP_VERSION = "2026.12.28-A"
+# Lot 2026.12.29-A — panneau « une carte par station » (CR du lot) : bascule
+# ASYNCHRONE avec étapes RÉELLES suivies en direct (jobs + polling),
+# overview enrichi (titre en cours + depuis), systemctl 40 s.
+PLAYER_BP_VERSION = "2026.12.29-A"
 
 
 # ═══════════════════════════════════════════
@@ -115,10 +120,11 @@ def _get_stream_config(stream_id=None):
 
 def _ssh_stream(s, cmd, timeout=10):
     if not s.get("ssh_host"):
-        # Lot 2026.12.27-A : message actionnable (avant : « Stream arrêté » sec,
-        # sans dire comment réactiver — l'exploitant a dû éditer le JSON à la main).
-        return -1, "", ("Stream arrêté (assignment « stopped ») — réactivez-le "
-                        "via le sélecteur d'hôte du panneau monitoring")
+        # Lot 2026.12.27-A : garde « stopped » (avant : « Stream arrêté » sec,
+        # l'exploitant a dû éditer le JSON à la main). Lot 2026.12.29-A :
+        # français clair, sans jargon — retour « retours peu clairs ».
+        return -1, "", ("Station à l'arrêt — aucune machine ne la diffuse. "
+                        "Choisissez sa machine dans sa carte puis « Basculer ».")
     """SSH vers la machine du stream config s (timeout paramétrable)."""
     return _ssh_generic(s['ssh_user'], s['ssh_host'], cmd, timeout=timeout)
 
@@ -140,9 +146,15 @@ def _ssh_cat_file_stream(s, remote_path):
 # ════════════════════════════════════════════════════════════════
 
 SSH_TIMEOUT_LECTURE = 10    # lectures rapides (statut, cat, is-active)
-SSH_SYSTEMCTL_TIMEOUT = 25  # systemctl start/stop/restart : la machine dell
-                            # (.30) chargée peut dépasser 10 s alors que
-                            # l'opération finit par réussir (retour 28/12)
+# Lot 2026.12.29-A : 40 s (25 s ne suffisaient pas toujours sur dell chargée).
+# L'attente n'est plus un problème : la bascule est ASYNCHRONE et chaque
+# étape réelle s'affiche en direct dans la carte de la station — plus
+# besoin de borner l'opération à ce que le navigateur tolère.
+SSH_SYSTEMCTL_TIMEOUT = 40
+# Lot 2026.12.29-A : overview enrichi (systemctl show + journalctl titre en
+# 1 SSH) — 15 s : un peu plus que la lecture simple, car journalctl peut
+# tarder juste après une relance (leçon 27-A).
+SSH_OVERVIEW_TIMEOUT = 15
 
 
 def _host_label(host_key):
@@ -179,6 +191,240 @@ def _systemctl_ssh(ssh_user, ssh_host, service_name, action):
     return rc, stdout, stderr
 
 
+# ════════════════════════════════════════════════════════════════
+# Lot 2026.12.29-A — bascule ASYNCHRONE avec étapes RÉELLES.
+# Retour exploitant du 28/12 au soir sur le lot 28-A : « retours peu
+# clairs et peu ergonomiques — revois l'ensemble des outils de
+# monitoring ». La bascule restait UN fetch unique de jusqu'à 90 s avec
+# une barre de progression FACTICE (étapes déduites d'un chrono, pas de
+# la réalité). Désormais : POST /switch crée un JOB et rend la main
+# tout de suite ; un thread exécute la même mécanique 28-A étape par
+# étape ; l'UI interroge /api/monitoring/switch_job/<id> et affiche les
+# VRAIES étapes (état + durée réelle de chacune).
+# ════════════════════════════════════════════════════════════════
+
+_SWITCH_JOBS = {}
+_SWITCH_JOBS_LOCK = threading.Lock()
+_SWITCH_JOB_DUREE_VIE = 30 * 60   # un job terminé reste consultable 30 min
+
+
+def _switch_job_nettoie():
+    """Purge les jobs terminés de plus de 30 min (appelé à chaque création)."""
+    maintenant = time.time()
+    for jid in list(_SWITCH_JOBS.keys()):
+        job = _SWITCH_JOBS[jid]
+        if job["state"] != "running" \
+                and job.get("fini_a") \
+                and maintenant - job["fini_a"] > _SWITCH_JOB_DUREE_VIE:
+            del _SWITCH_JOBS[jid]
+
+
+def _switch_job_cree(etiquettes):
+    """Crée un job de bascule : toutes les étapes annoncées, en attente."""
+    _switch_job_nettoie()
+    job_id = uuid.uuid4().hex[:12]
+    job = {
+        "id": job_id,
+        "state": "running",
+        "steps": [{"label": lbl, "state": "pending", "duree": None,
+                   "debut": None} for lbl in etiquettes],
+        "message": "",
+        "result": {},
+        "debut": time.time(),
+        "fini_a": None,
+    }
+    with _SWITCH_JOBS_LOCK:
+        _SWITCH_JOBS[job_id] = job
+    return job
+
+
+def _switch_job_etape(job_id, index, etat):
+    """Fait vivre une étape : 'running' (début chronométré), 'ok'/'echec' (fin)."""
+    with _SWITCH_JOBS_LOCK:
+        job = _SWITCH_JOBS.get(job_id)
+        if not job or not (0 <= index < len(job["steps"])):
+            return
+        etape = job["steps"][index]
+        maintenant = time.time()
+        if etat == "running":
+            etape["state"] = "running"
+            etape["debut"] = maintenant
+        else:
+            if etape.get("debut"):
+                etape["duree"] = round(maintenant - etape["debut"], 1)
+            etape["state"] = etat
+            etape["debut"] = None
+
+
+def _switch_job_ajoute_etape(job_id, etiquette):
+    """Ajoute une étape en cours de route (rollback après échec réel)."""
+    with _SWITCH_JOBS_LOCK:
+        job = _SWITCH_JOBS.get(job_id)
+        if not job:
+            return None
+        job["steps"].append({"label": etiquette, "state": "pending",
+                             "duree": None, "debut": None})
+        return len(job["steps"]) - 1
+
+
+def _switch_job_termine(job_id, ok, message, result=None):
+    with _SWITCH_JOBS_LOCK:
+        job = _SWITCH_JOBS.get(job_id)
+        if not job:
+            return
+        job["state"] = "done" if ok else "failed"
+        job["message"] = message
+        job["result"] = result or {}
+        job["fini_a"] = time.time()
+
+
+def _switch_job_snapshot(job_id):
+    """Vue publique d'un job : états, durées réelles, chrono global."""
+    with _SWITCH_JOBS_LOCK:
+        job = _SWITCH_JOBS.get(job_id)
+        if not job:
+            return None
+        maintenant = time.time()
+        steps = []
+        for e in job["steps"]:
+            ligne = {"label": e["label"], "state": e["state"], "duree": e["duree"]}
+            if e["state"] == "running" and e.get("debut"):
+                ligne["en_cours_depuis"] = round(maintenant - e["debut"], 1)
+            steps.append(ligne)
+        return {
+            "id": job["id"],
+            "state": job["state"],
+            "steps": steps,
+            "message": job["message"],
+            "result": job["result"],
+            "elapsed": round(maintenant - job["debut"], 1),
+        }
+
+
+def _switch_job_en_cours():
+    """True si une bascule tourne (une seule à la fois : elles se
+    marcheraient dessus — même fichier d'affectation, mêmes machines)."""
+    with _SWITCH_JOBS_LOCK:
+        return any(j["state"] == "running" for j in _SWITCH_JOBS.values())
+
+
+def _plan_bascule(stream_id, host_key, old_host_key, assignment):
+    """Étapes de la bascule, annoncées AVANT exécution (clé, libellé).
+
+    Les libellés sont en français clair : pas de jargon (fini
+    « assignment », « stream », « sélecteur d'hôte ») — retour du 28/12.
+    """
+    etapes = []
+    if old_host_key != "stopped":
+        etapes.append(("stop_ancien",
+                       f"Arrêt du service sur {_host_label(old_host_key)}"))
+    if host_key == "stopped":
+        etapes.append(("affectation", "Enregistrement : station à l'arrêt"))
+        return etapes
+    autres = [sid for sid, h in assignment.items()
+              if sid != stream_id and h == host_key and h != "stopped"]
+    for sid in autres:
+        lbl = MONITORING_STREAMS.get(sid, {}).get("label", sid)
+        etapes.append(("stop_conflit:" + sid,
+                       f"Arrêt de {lbl} sur {_host_label(host_key)} "
+                       "(une seule station par machine — carte son)"))
+    etapes.append(("start",
+                   f"Démarrage du service sur {_host_label(host_key)} "
+                   "(jusqu'à 40 s si la machine est chargée)"))
+    etapes.append(("affectation", "Enregistrement de la nouvelle machine"))
+    return etapes
+
+
+def _tache_bascule(job_id, stream_id, host_key, old_host_key):
+    """Thread : exécute la bascule étape par étape (mécanique 28-A
+    conservée — Option C stop-and-replace + garde is-active — mais chaque
+    SSH réel est annoncé, chronométré et affiché en direct).
+    """
+    stream = MONITORING_STREAMS[stream_id]
+    assignment = _read_assignment()
+    plan = _plan_bascule(stream_id, host_key, old_host_key, assignment)
+    stopped_streams = []
+
+    for i, (cle, _libelle) in enumerate(plan):
+        if cle == "stop_ancien":
+            ancien = stream.get("hosts", {}).get(old_host_key)
+            if ancien:
+                _switch_job_etape(job_id, i, "running")
+                _systemctl_ssh(ancien["ssh_user"], ancien["ssh_host"],
+                               ancien["service_name"], "stop")
+                _switch_job_etape(job_id, i, "ok")
+
+        elif cle.startswith("stop_conflit:"):
+            sid = cle.split(":", 1)[1]
+            cfg = MONITORING_STREAMS.get(sid, {}).get("hosts", {}).get(host_key)
+            if cfg:
+                _switch_job_etape(job_id, i, "running")
+                _systemctl_ssh(cfg["ssh_user"], cfg["ssh_host"],
+                               cfg["service_name"], "stop")
+                _switch_job_etape(job_id, i, "ok")
+            assignment[sid] = "stopped"
+            stopped_streams.append(sid)
+
+        elif cle == "start":
+            nouveau = stream["hosts"][host_key]
+            _switch_job_etape(job_id, i, "running")
+            rc, stdout, stderr = _systemctl_ssh(nouveau["ssh_user"],
+                                               nouveau["ssh_host"],
+                                               nouveau["service_name"], "start")
+            if rc != 0:
+                # Échec RÉEL (la garde is-active a dit non) → rollback
+                # annoncé comme une étape à part entière.
+                _switch_job_etape(job_id, i, "echec")
+                retour_txt = ""
+                if old_host_key != "stopped":
+                    ancien = stream.get("hosts", {}).get(old_host_key)
+                    if ancien:
+                        j = _switch_job_ajoute_etape(
+                            job_id, f"Redémarrage de l'ancien service sur "
+                                    f"{_host_label(old_host_key)} (sécurité)")
+                        if j is not None:
+                            _switch_job_etape(job_id, j, "running")
+                            rc_rb, _, _ = _systemctl_ssh(
+                                ancien["ssh_user"], ancien["ssh_host"],
+                                ancien["service_name"], "start")
+                            _switch_job_etape(job_id, j, "ok" if rc_rb == 0 else "echec")
+                            retour_txt = (" L'ancien service a été relancé "
+                                          if rc_rb == 0 else
+                                          " ATTENTION : l'ancien service n'a pas "
+                                          "pu être relancé, la station est "
+                                          "momentanément sans monitoring")
+                msg = (f"Le démarrage sur {_host_label(host_key)} a échoué "
+                       f"({nouveau['ssh_user']}@{nouveau['ssh_host']}) : "
+                       f"{stderr or stdout or 'cause inconnue'}.{retour_txt}")
+                _switch_job_termine(job_id, False, msg, {
+                    "old_host": old_host_key, "new_host": host_key,
+                    "stopped_streams": stopped_streams})
+                return
+            _switch_job_etape(job_id, i, "ok")
+
+        elif cle == "affectation":
+            _switch_job_etape(job_id, i, "running")
+            assignment[stream_id] = host_key
+            _write_assignment(assignment)
+            _switch_job_etape(job_id, i, "ok")
+
+    if host_key == "stopped":
+        msg = (f"{stream['label']} est maintenant à l'arrêt "
+               "(aucune machine ne la diffuse). Pour la relancer : "
+               "choisissez sa machine dans sa carte puis « Basculer ».")
+    else:
+        msg = (f"Monitoring de {stream['label']} assuré par {_host_label(host_key)} "
+               f"(auparavant : {_host_label(old_host_key)}).")
+        if stopped_streams:
+            etiquettes = ", ".join(
+                MONITORING_STREAMS.get(s, {}).get("label", s) for s in stopped_streams)
+            msg += (f" {etiquettes} a été arrêté sur {_host_label(host_key)} "
+                    "(une seule station par machine) — relançable depuis sa carte.")
+    _switch_job_termine(job_id, True, msg, {
+        "old_host": old_host_key, "new_host": host_key,
+        "stopped_streams": stopped_streams})
+
+
 def _bridge_path_stream(s, filename):
     if not s.get("m3u_dir"):
         return None
@@ -260,10 +506,11 @@ def relancer_flux(stream_id=None):
     if not s.get("ssh_host"):
         # Lot 2026.12.27-A : garde « stopped » — avant, la commande SSH était
         # construite avec None@None (ssh_host vide pour un stream arrêté).
+        # Lot 2026.12.29-A : français clair (retour « retours peu clairs »).
         return jsonify({"status": "error",
-                        "message": "Stream arrêté (assignment « stopped ») — "
-                                   "réactivez-le via le sélecteur d'hôte du "
-                                   "panneau monitoring"}), 400
+                        "message": "Station à l'arrêt — aucune machine ne la "
+                                   "diffuse. Choisissez sa machine dans sa carte "
+                                   "puis « Basculer »."}), 400
     try:
         # Lot 2026.12.28-A : _systemctl_ssh (timeout 25 s + garde is-active)
         # au lieu du _ssh_stream direct à 10 s du lot 27-A.
@@ -373,6 +620,14 @@ def api_airvs_player_start(stream_id=None):
     s = _get_stream_config(stream_id)
     if not s:
         return jsonify({"status": "error", "message": f"Stream inconnu: {stream_id}"}), 404
+    # Lot 2026.12.29-A : la carte de station rend ce cas IMPOSSIBLE via l'UI
+    # (le bouton est remplacé par le choix de machine), mais l'API reste
+    # appelable : réponse explicite plutôt que « ssh None@None ».
+    if s.get("host_key") == "stopped":
+        return jsonify({"status": "error",
+                        "message": ("Cette station est à l'arrêt : aucune machine ne la "
+                                     "diffuse. Choisissez sa machine dans sa carte puis "
+                                     "« Basculer » pour la relancer.")}), 400
     rc, stdout, stderr = _systemctl_ssh(s['ssh_user'], s['ssh_host'],
                                          s['service_name'], "start")
     if rc == 0:
@@ -390,6 +645,10 @@ def api_airvs_player_stop(stream_id=None):
     s = _get_stream_config(stream_id)
     if not s:
         return jsonify({"status": "error", "message": f"Stream inconnu: {stream_id}"}), 404
+    # Lot 2026.12.29-A : arrêter une station déjà « stopped » → message clair
+    if s.get("host_key") == "stopped":
+        return jsonify({"status": "error",
+                        "message": "Cette station est déjà à l'arrêt (aucune machine ne la diffuse)."}), 400
     rc, stdout, stderr = _systemctl_ssh(s['ssh_user'], s['ssh_host'],
                                          s['service_name'], "stop")
     if rc == 0:
@@ -404,6 +663,12 @@ def api_airvs_player_restart(stream_id=None):
     s = _get_stream_config(stream_id)
     if not s:
         return jsonify({"status": "error", "message": f"Stream inconnu: {stream_id}"}), 404
+    # Lot 2026.12.29-A : message clair au lieu d'un ssh None@None
+    if s.get("host_key") == "stopped":
+        return jsonify({"status": "error",
+                        "message": ("Cette station est à l'arrêt : aucune machine ne la "
+                                     "diffuse. Choisissez sa machine dans sa carte puis "
+                                     "« Basculer » pour la relancer.")}), 400
     rc, stdout, stderr = _systemctl_ssh(s['ssh_user'], s['ssh_host'],
                                          s['service_name'], "restart")
     if rc == 0:
@@ -530,103 +795,61 @@ def api_monitoring_assignment():
 @player_bp.route('/api/monitoring/switch/<stream_id>/<host_key>', methods=['POST'])
 @login_requis
 def api_monitoring_switch(stream_id, host_key):
-    """Bascule le monitoring d'un stream vers un autre host (Option C : stop-and-replace).
-
-    Si host_key == "stopped" : stoppe le service courant, ne démarre rien.
-    Si host_key est un host réel :
-      1. Stoppe le service courant du stream (sur son ancien host)
-      2. Stoppe tout autre stream déjà actif sur le host cible (conflit carte son ALSA)
-      3. Démarre le nouveau service sur le host cible
-      4. Update assignment.json
+    """Bascule la machine qui monitor un stream — LOT 2026.12.29-A : ASYNCHRONE.
+
+    Avant (28-A) : UN fetch de jusqu'à 90 s avec une barre de progression
+    FICTICE (étapes déduites d'un chrono). Retour de l'exploitant : « la
+    bascule met du temps, pas simple d'identifier ce qui se déroule ».
+    Maintenant : rend la main immédiatement ({status: "accepted", job_id})
+    ; un thread exécute la même mécanique (Option C stop-and-replace,
+    garde is-active anti-faux-échec du 28-A conservée) ; l'UI suit les
+    VRAIES étapes via /api/monitoring/switch_job/<job_id>.
+
+    host_key == "stopped" : arrête la station (rien n'est redémarré).
     """
     stream = MONITORING_STREAMS.get(stream_id)
     if not stream:
         return jsonify({"status": "error", "message": f"Stream inconnu: {stream_id}"}), 404
+    if host_key != "stopped" and host_key not in stream.get("hosts", {}):
+        return jsonify({"status": "error", "message": f"Machine inconnue: {host_key}"}), 404
 
     assignment = _read_assignment()
     old_host_key = assignment.get(stream_id, MONITORING_DEFAULT_HOST.get(stream_id, "dell"))
-
     if old_host_key == host_key:
-        return jsonify({"status": "ok", "message": f"Déjà assigné à {host_key}", "changed": False})
-
-    stopped_streams = []
-
-    # --- Cas 1 : host_key == "stopped" → juste arrêter ---
-    if host_key == "stopped":
-        old_host = stream.get("hosts", {}).get(old_host_key)
-        if old_host:
-            _systemctl_ssh(old_host["ssh_user"], old_host["ssh_host"],
-                           old_host["service_name"], "stop")
-        assignment[stream_id] = "stopped"
-        _write_assignment(assignment)
-        return jsonify({
-            "status": "success",
-            "message": f"Monitoring de {stream_id} arrêté (était sur {_host_label(old_host_key)})",
-            "changed": True, "old_host": old_host_key, "new_host": "stopped",
-            "stopped_streams": [],
-        })
+        return jsonify({"status": "ok",
+                        "message": f"{stream['label']} est déjà sur {_host_label(host_key)}.",
+                        "changed": False})
 
-    # --- Cas 2 : host_key est un host réel ---
-    new_host = stream.get("hosts", {}).get(host_key)
-    if not new_host:
-        return jsonify({"status": "error", "message": f"Hôte inconnu: {host_key}"}), 404
+    if _switch_job_en_cours():
+        return jsonify({"status": "error",
+                        "message": "Une bascule est déjà en cours — attendez la fin "
+                                   "des étapes affichées dans la carte concernée."}), 409
 
-    # 1. Stop ancien service du stream
-    old_host = stream.get("hosts", {}).get(old_host_key)
-    if old_host:
-        _systemctl_ssh(old_host["ssh_user"], old_host["ssh_host"],
-                       old_host["service_name"], "stop")
+    plan = _plan_bascule(stream_id, host_key, old_host_key, assignment)
+    job = _switch_job_cree([libelle for _cle, libelle in plan])
+    threading.Thread(target=_tache_bascule,
+                     args=(job["id"], stream_id, host_key, old_host_key),
+                     daemon=True,
+                     name=f"bascule-{stream_id}-{host_key}").start()
+    return jsonify({"status": "accepted", "job_id": job["id"],
+                    "message": "Bascule démarrée — suivez les étapes dans la carte "
+                               "de la station."}), 202
 
-    # 2. Option C : stopper tout autre stream déjà actif sur le host cible
-    for other_sid, other_host_key in list(assignment.items()):
-        if other_sid == stream_id or other_host_key == "stopped":
-            continue
-        if other_host_key == host_key:
-            other_stream = MONITORING_STREAMS.get(other_sid)
-            if other_stream:
-                other_host_cfg = other_stream.get("hosts", {}).get(host_key)
-                if other_host_cfg:
-                    _systemctl_ssh(other_host_cfg["ssh_user"], other_host_cfg["ssh_host"],
-                                   other_host_cfg["service_name"], "stop")
-                    assignment[other_sid] = "stopped"
-                    stopped_streams.append(other_sid)
-
-    # 3. Start nouveau service — Lot 2026.12.28-A : timeout 25 s + garde
-    #    is-active. Un timeout n'est PAS un échec certain : si le service
-    #    ressort « active », la bascule est un succès — et on ne déclenche
-    #    PAS le rollback qui redémarrerait l'ancien service en double
-    #    sur le host libéré (retour exploitant du 28/12).
-    rc, stdout, stderr = _systemctl_ssh(new_host["ssh_user"], new_host["ssh_host"],
-                                        new_host["service_name"], "start")
-    if rc != 0:
-        # Rollback : échec RÉEL (garde is-active négative) — on redémarre
-        # l'ancien service pour ne pas laisser le stream sans monitoring.
-        if old_host:
-            _systemctl_ssh(old_host["ssh_user"], old_host["ssh_host"],
-                           old_host["service_name"], "start")
-        msg = (f"Échec démarrage sur {_host_label(host_key)} "
-               f"({new_host['ssh_user']}@{new_host['ssh_host']}) : {stderr or stdout}")
-        if "Timeout SSH" in (stderr or ""):
-            msg += " — machine chargée ?"
-        return jsonify({"status": "error", "message": msg}), 500
-
-    # 4. Update assignment.json
-    assignment[stream_id] = host_key
-    _write_assignment(assignment)
 
-    msg = (f"Monitoring de {stream_id} basculé de {_host_label(old_host_key)} "
-           f"vers {_host_label(host_key)}")
-    if stopped_streams:
-        msg += f" — streams arrêtés sur {_host_label(host_key)} : {', '.join(stopped_streams)}"
+@player_bp.route('/api/monitoring/switch_job/<job_id>')
+@login_requis
+def api_monitoring_switch_job(job_id):
+    """État d'une bascule (polling UI) : étapes réelles + durées + message.
 
-    return jsonify({
-        "status": "success",
-        "message": msg,
-        "changed": True,
-        "old_host": old_host_key,
-        "new_host": host_key,
-        "stopped_streams": stopped_streams,
-    })
+    Lot 2026.12.29-A — c'est LE retour du 28/12 : savoir ce qui se déroule
+    pendant les ~90 s de bascule, étape réelle par étape réelle.
+    """
+    job = _switch_job_snapshot(job_id)
+    if not job:
+        return jsonify({"status": "error",
+                        "message": "Bascule inconnue (jamais lancée ou purgée "
+                                   "après 30 min)."}), 404
+    return jsonify({"status": "ok", "job": job})
 
 
 # ═══════════════════════════════════════════════════════════════
@@ -779,35 +1002,58 @@ def _audience_proxy(endpoint, timeout=15):
 @player_bp.route('/api/monitoring/overview')
 @login_requis
 def api_monitoring_overview():
-    """État des DEUX streams en un appel (onglets de station + bandeau).
+    """État des DEUX stations en un appel — cartes du panneau (lot 29-A).
 
-    Lot 2026.12.28-A : chaque onglet de station affiche en continu son état
-    RÉEL (service actif ? hôte assigné ?) — plus besoin de cliquer sur un
-    onglet pour savoir ce qui tourne où. Un appel unique (1 SSH is-active
-    par stream non stoppé, timeout lecture) remplace un polling par onglet.
+    Lot 2026.12.29-A : ENRICHI — chaque station remonte aussi son TITRE en
+    cours et l'heure de démarrage du service, toujours en 1 SEUL SSH par
+    station non stoppée (systemctl show + journalctl combinés). Les deux
+    cartes du panneau vivent ainsi en continu, sans cliquer nulle part —
+    c'est la base du « une carte par station ».
     """
     assignment = _read_assignment()
     result = {}
     for sid, stream in MONITORING_STREAMS.items():
         host_key = assignment.get(sid, MONITORING_DEFAULT_HOST.get(sid, "dell"))
         item = {
-            "label":         stream["label"],
-            "assigned_to":   host_key,
-            "host_label":    _host_label(host_key),
-            "service_actif": False,
-            "erreur":        "",
+            "label":          stream["label"],
+            "assigned_to":    host_key,
+            "host_label":     _host_label(host_key),
+            "service_actif":  False,
+            "sub_state":      "",
+            "depuis":         "",
+            "titre_en_cours": "",
+            "erreur":         "",
         }
         if host_key == "stopped":
             item["erreur"] = "stopped"
         else:
             host_cfg = stream.get("hosts", {}).get(host_key)
             if host_cfg:
+                cmd = (f"systemctl show {host_cfg['service_name']} --no-pager "
+                       "--property=ActiveState,SubState,ActiveEnterTimestamp; "
+                       "echo '---TITRE---'; "
+                       f"journalctl -u {host_cfg['service_name']} --no-pager "
+                       "-n 30 --output=cat | grep 'Titre :' | tail -1")
                 rc, stdout, _ = _ssh_generic(host_cfg["ssh_user"], host_cfg["ssh_host"],
-                                             f"systemctl is-active {host_cfg['service_name']}",
-                                             timeout=SSH_TIMEOUT_LECTURE)
-                item["service_actif"] = (rc == 0 and stdout.strip() == "active")
+                                             cmd, timeout=SSH_OVERVIEW_TIMEOUT)
                 if rc != 0:
                     item["erreur"] = "ssh"
+                else:
+                    morceaux = stdout.split("---TITRE---", 1)
+                    for ligne in morceaux[0].split("\n"):
+                        ligne = ligne.strip()
+                        if ligne.startswith("ActiveState="):
+                            item["service_actif"] = (ligne.split("=", 1)[1] == "active")
+                        elif ligne.startswith("SubState="):
+                            item["sub_state"] = ligne.split("=", 1)[1]
+                        elif ligne.startswith("ActiveEnterTimestamp="):
+                            item["depuis"] = ligne.split("=", 1)[1]
+                    if len(morceaux) == 2:
+                        titre = morceaux[1].strip()
+                        if titre.startswith("Titre :"):
+                            titre = titre.replace("Titre :", "", 1).strip()
+                        if titre:
+                            item["titre_en_cours"] = titre
         result[sid] = item
     return jsonify({"status": "ok", "overview": result})
 
diff --git a/airvs_dashboard_v2/index.html b/airvs_dashboard_v2/index.html
index 319a959..cbd98bd 100644
--- a/airvs_dashboard_v2/index.html
+++ b/airvs_dashboard_v2/index.html
@@ -5495,101 +5495,137 @@
     
                 <!-- Carte : Monitoring antenne (Player) -->
                 <div class="card dashboard-card accent-radio mt-3" id="maintenance-card-player">
-                    <div class="card-header d-flex justify-content-between align-items-center">
+                    <div class="card-header d-flex flex-wrap justify-content-between align-items-center gap-2">
                         <span>📡 Monitoring antenne (Player)</span>
-                        <div class="d-flex gap-1">
-                            <button class="btn btn-sm btn-outline-success" id="btn_player_start" title="Démarrer le service">
-                                ▶ Démarrer
-                            </button>
-                            <button class="btn btn-sm btn-outline-warning" id="btn_player_stop" title="Arrêter le service">
-                                ⏹ Arrêter
-                            </button>
-                            <button class="btn btn-sm btn-outline-light" id="btn_player_restart" title="Redémarrer le service">
-                                🔄 Relancer
-                            </button>
-                        </div>
+                        <!-- Lot 2026.12.29-A : synthèse d'un coup d'œil (plus de boutons
+                             globaux — chaque station se pilote depuis SA carte) -->
+                        <span class="badge text-bg-secondary" id="monitoring_synthese_badge"
+                              title="Nombre de stations dont le monitoring tourne">…</span>
                     </div>
                     <div class="card-body">
-                        <!-- Phase 1 multi-stations (2026-10-29) : tabs pour sélectionner le stream -->
-                        <!-- Lot 2026.12.28-A : état temps réel de CHAQUE station dans son onglet :
-                             point vert = service actif · jaune = arrêté (assignment « stopped »)
-                             · rouge = machine injoignable · gris = inconnu. L'hôte assigné est
-                             affiché dans l'onglet — on sait ce qui tourne où SANS cliquer. -->
-                        <ul class="nav nav-tabs nav-fill mb-2" id="player_streams_tabs">
-                            <li class="nav-item">
-                                <a class="nav-link active" data-stream="stream12" href="#" style="font-size:0.85em">
-                                    <span class="player-tab-dot etat-inconnu" id="tabdot-stream12"
-                                          title="État du service monitoring de cette station"></span>
-                                    Station 7 <span class="badge bg-success ms-1">stream12</span>
-                                    <span class="badge text-bg-light ms-1 tabhost" id="tabhost-stream12"
-                                          style="font-size:0.72em;">chargement…</span>
-                                </a>
-                            </li>
-                            <li class="nav-item">
-                                <a class="nav-link" data-stream="stream6" href="#" style="font-size:0.85em">
-                                    <span class="player-tab-dot etat-inconnu" id="tabdot-stream6"
-                                          title="État du service monitoring de cette station"></span>
-                                    Station 6 <span class="badge bg-primary ms-1">stream6</span>
-                                    <span class="badge text-bg-light ms-1 tabhost" id="tabhost-stream6"
-                                          style="font-size:0.72em;">chargement…</span>
-                                </a>
-                            </li>
-                        </ul>
-                        <!-- Lot 2026.12.28-A : bandeau « Affiché » — lève l'ambiguïté entre l'onglet
-                             sélectionné et les informations affichées en dessous -->
-                        <div class="d-flex flex-wrap align-items-center gap-2 mb-2 small" id="monitoring_displayed_banner">
-                            <span class="badge text-bg-dark">Affiché</span>
-                            <strong id="monitoring_displayed_stream">Station 7 (stream12)</strong>
-                            <span class="text-muted">· monitoring par</span>
-                            <strong id="monitoring_displayed_host">…</strong>
-                            <span class="badge text-bg-secondary" id="monitoring_displayed_state">…</span>
-                        </div>
-                        <!-- Lot 2026.12.28-A : progression d'une bascule d'hôte (étapes + chrono) —
-                             remplace le dropdown figé sans indication pendant les SSH successifs -->
-                        <div id="monitoring_switch_progress" class="mb-2" style="display:none;">
-                            <div class="progress" style="height: 8px;">
-                                <div id="monitoring_switch_progress_bar" class="progress-bar progress-bar-striped progress-bar-animated bg-info" style="width:100%"></div>
+                        <!-- Lot 2026.12.29-A : une carte PAR STATION, toujours visible.
+                             Réponse au retour du 28/12 : « retours peu clairs et peu
+                             ergonomiques — revois l'ensemble des outils de monitoring ».
+                             Plus d'onglets ambiguës : chaque station porte SON état, SA
+                             machine, SON volume et SES boutons. Impossible de se
+                             demander laquelle est active ou sur laquelle on agit. -->
+                        <div class="row g-3 mb-3" id="monitoring_stations_row">
+                            <div class="col-md-6">
+                                <div class="station-card etat-inconnu" id="stcard-stream12">
+                                    <div class="d-flex justify-content-between align-items-start flex-wrap gap-1">
+                                        <div class="d-flex align-items-center gap-2 flex-wrap">
+                                            <span class="stled" title="État du monitoring de cette station"></span>
+                                            <strong>Station 7</strong>
+                                            <span class="badge bg-success">stream12</span>
+                                        </div>
+                                        <span class="stchip" id="stchip-stream12">Vérification…</span>
+                                    </div>
+                                    <div class="small mt-2">
+                                        Machine : <strong id="sthost-stream12">…</strong>
+                                    </div>
+                                    <div class="small text-truncate mt-1" id="sttitre-stream12" title="">🎵 —</div>
+                                    <div class="small text-muted" id="stdepuis-stream12"></div>
+                                    <div class="input-group input-group-sm mt-2">
+                                        <select class="form-select st-host-select" id="sthost-select-stream12"
+                                                aria-label="Machine qui assure le monitoring de Station 7"
+                                                title="Machine qui assure le monitoring de Station 7">
+                                            <option value="">Chargement…</option>
+                                        </select>
+                                        <button class="btn btn-outline-primary" type="button" id="stbtn-switch-stream12"
+                                                title="Arrêter le service actuel et démarrer Station 7 sur la machine choisie">⇄ Basculer</button>
+                                    </div>
+                                    <div class="d-flex align-items-center gap-2 mt-2">
+                                        <span class="small text-nowrap">🔊 Volume</span>
+                                        <input type="range" class="form-range" id="stvol-stream12" min="0" max="100" value="0"
+                                               style="flex:1 1 auto;" title="Volume matériel de la machine (ALSA)">
+                                        <span class="badge text-bg-light" id="stvol-label-stream12" style="min-width:44px;">—</span>
+                                        <button class="btn btn-sm btn-outline-secondary py-0 px-2" type="button"
+                                                id="stvol-refresh-stream12" title="Relire le volume depuis la machine">↻</button>
+                                    </div>
+                                    <div class="d-flex flex-wrap gap-1 mt-2">
+                                        <button class="btn btn-sm btn-success" type="button" id="stbtn-start-stream12"
+                                                title="Démarrer le service de monitoring sur sa machine">▶ Démarrer</button>
+                                        <button class="btn btn-sm btn-warning" type="button" id="stbtn-stop-stream12"
+                                                title="Arrêter le service de monitoring">⏹ Arrêter</button>
+                                        <button class="btn btn-sm btn-outline-secondary" type="button" id="stbtn-restart-stream12"
+                                                title="Redémarrer le service de monitoring">🔄 Relancer</button>
+                                        <button class="btn btn-sm btn-outline-info" type="button" id="stbtn-details-stream12"
+                                                title="Afficher le journal, le spectre et les archives de Station 7 ci-dessous">🔎 Détails</button>
+                                    </div>
+                                    <div class="st-switch" id="stswitch-stream12" style="display:none;">
+                                        <div class="st-stepper" id="ststeps-stream12"></div>
+                                    </div>
+                                    <div class="alert mb-0 mt-2" id="stmsg-stream12" role="alert"
+                                         style="display:none; padding:.4rem .6rem; font-size:.82em;"></div>
+                                </div>
                             </div>
-                            <div class="small text-muted mt-1" id="monitoring_switch_steps"></div>
-                        </div>
-                        <!-- Lot 2026.12.28-A : messages du panneau monitoring (remplace les alert()
-                             bloquants — bascules, volume, actions service) -->
-                        <div id="monitoring_message" class="alert alert-dismissible fade show mb-2" role="alert"
-                             style="display:none; padding:.5rem .75rem; font-size:.85em;">
-                            <span id="monitoring_message_text"></span>
-                            <button type="button" class="btn-close" style="font-size:.6em;"
-                                    onclick="document.getElementById('monitoring_message').style.display='none';"></button>
-                        </div>
-                        <!-- Phase 2 (2026-10-29) : dropdown + slider volume pour le monitoring -->
-                        <div class="d-flex justify-content-between align-items-center mb-2">
-                            <div class="input-group input-group-sm" style="width: auto;">
-                                <span class="input-group-text">Volume</span>
-                                <input type="range" class="form-range" id="monitoring_volume_slider" min="0" max="100" value="0" style="width: 120px;" onchange="window._setMonitoringVolume(this.value)">
-                                <span class="input-group-text" id="monitoring_volume_label" style="min-width: 45px; text-align: center;">—</span>
-                            </div>
-                            <div class="input-group input-group-sm" style="width: auto;">
-                                <span class="input-group-text">Monitoring par</span>
-                                <select class="form-select form-select-sm" id="monitoring_host_select" style="width: auto;" onchange="window._switchMonitoringHost(this.value)">
-                                    <option value="">Chargement...</option>
-                                </select>
+                            <div class="col-md-6">
+                                <div class="station-card etat-inconnu" id="stcard-stream6">
+                                    <div class="d-flex justify-content-between align-items-start flex-wrap gap-1">
+                                        <div class="d-flex align-items-center gap-2 flex-wrap">
+                                            <span class="stled" title="État du monitoring de cette station"></span>
+                                            <strong>Station 6</strong>
+                                            <span class="badge bg-primary">stream6</span>
+                                        </div>
+                                        <span class="stchip" id="stchip-stream6">Vérification…</span>
+                                    </div>
+                                    <div class="small mt-2">
+                                        Machine : <strong id="sthost-stream6">…</strong>
+                                    </div>
+                                    <div class="small text-truncate mt-1" id="sttitre-stream6" title="">🎵 —</div>
+                                    <div class="small text-muted" id="stdepuis-stream6"></div>
+                                    <div class="input-group input-group-sm mt-2">
+                                        <select class="form-select st-host-select" id="sthost-select-stream6"
+                                                aria-label="Machine qui assure le monitoring de Station 6"
+                                                title="Machine qui assure le monitoring de Station 6">
+                                            <option value="">Chargement…</option>
+                                        </select>
+                                        <button class="btn btn-outline-primary" type="button" id="stbtn-switch-stream6"
+                                                title="Arrêter le service actuel et démarrer Station 6 sur la machine choisie">⇄ Basculer</button>
+                                    </div>
+                                    <div class="d-flex align-items-center gap-2 mt-2">
+                                        <span class="small text-nowrap">🔊 Volume</span>
+                                        <input type="range" class="form-range" id="stvol-stream6" min="0" max="100" value="0"
+                                               style="flex:1 1 auto;" title="Volume matériel de la machine (ALSA)">
+                                        <span class="badge text-bg-light" id="stvol-label-stream6" style="min-width:44px;">—</span>
+                                        <button class="btn btn-sm btn-outline-secondary py-0 px-2" type="button"
+                                                id="stvol-refresh-stream6" title="Relire le volume depuis la machine">↻</button>
+                                    </div>
+                                    <div class="d-flex flex-wrap gap-1 mt-2">
+                                        <button class="btn btn-sm btn-success" type="button" id="stbtn-start-stream6"
+                                                title="Démarrer le service de monitoring sur sa machine">▶ Démarrer</button>
+                                        <button class="btn btn-sm btn-warning" type="button" id="stbtn-stop-stream6"
+                                                title="Arrêter le service de monitoring">⏹ Arrêter</button>
+                                        <button class="btn btn-sm btn-outline-secondary" type="button" id="stbtn-restart-stream6"
+                                                title="Redémarrer le service de monitoring">🔄 Relancer</button>
+                                        <button class="btn btn-sm btn-outline-info" type="button" id="stbtn-details-stream6"
+                                                title="Afficher le journal, le spectre et les archives de Station 6 ci-dessous">🔎 Détails</button>
+                                    </div>
+                                    <div class="st-switch" id="stswitch-stream6" style="display:none;">
+                                        <div class="st-stepper" id="ststeps-stream6"></div>
+                                    </div>
+                                    <div class="alert mb-0 mt-2" id="stmsg-stream6" role="alert"
+                                         style="display:none; padding:.4rem .6rem; font-size:.82em;"></div>
+                                </div>
                             </div>
                         </div>
-                        <!-- Status du service + Sélecteur de flux + Visualiseur -->
+                        <!-- Lot 2026.12.29-A : zone DÉTAILS à entête explicite. Les 2 boutons
+                             Station 7 / Station 6 ne pilotent RIEN : ils choisissent UNIQUEMENT
+                             la station dont le journal / spectre / archives s'affichent
+                             en dessous — les commandes vivent dans les cartes ci-dessus. -->
+                        <div class="d-flex flex-wrap align-items-center gap-2 mb-2 p-2 rounded monitoring-details-head">
+                            <span class="badge text-bg-dark">🔎 Détails</span>
+                            <div class="btn-group btn-group-sm" role="group" aria-label="Station affichée dans les détails">
+                                <button type="button" class="btn btn-outline-primary st-detail-tab active" id="sttab-stream12" data-stream="stream12">Station 7</button>
+                                <button type="button" class="btn btn-outline-primary st-detail-tab" id="sttab-stream6" data-stream="stream6">Station 6</button>
+                            </div>
+                            <span class="small text-muted" id="monitoring_details_line">
+                                Journal, spectre, flux et archives affichés pour : <strong>…</strong>
+                            </span>
+                        </div>
+                        <!-- Zone Détails : sélecteur de flux + spectre + journal -->
                         <div class="row mb-3">
                             <div class="col-md-3">
-                                <div class="p-3 rounded" id="player_status_card"
-                                     style="background: #f8f9fa; border: 1px solid #dee2e6;">
-                                    <div class="d-flex align-items-center gap-2 mb-2">
-                                        <span id="player_status_dot" style="width:14px;height:14px;border-radius:50%;background:#6c757d;display:inline-block;"></span>
-                                        <strong id="player_status_text">Vérification...</strong>
-                                    </div>
-                                    <div class="small text-muted" id="player_uptime">—</div>
-                                    <div class="mt-2 p-2 bg-white rounded border">
-                                        <div class="small fw-bold text-secondary">🎵 Titre en cours :</div>
-                                        <div id="player_titre_en_cours" class="small text-truncate" style="max-width:100%;">—</div>
-                                    </div>
-                                </div>
-                                <!-- Sélecteur de flux -->
                                 <div class="mt-2">
                                     <label class="form-label small fw-bold text-secondary mb-1">📻 Flux Icecast :</label>
                                     <select class="form-select form-select-sm" id="flux_select">
@@ -5700,7 +5736,7 @@
                                     <small class="text-muted" id="flux_actif_count">
                                         0 titres dans la file RadioDJ
                                     </small>
-                                    <a href="/export_flux_actif"
+                                    <a href="/export_flux_actif" id="btn_export_flux_actif"
                                        class="btn btn-sm btn-outline-warning">
                                         📡 Flux actif .m3u
                                     </a>
@@ -6069,7 +6105,7 @@
 <script src="/static/js/modules/shazam-animateurs.js?v=9"></script>
 <!-- PHASE 3 - Étape 2/5 : shazam-animateurs (appel direct window._onShazamMatchResult / window._onAnimateursMatchResult) -->
 <!-- ══════════════════════════════════════════════════ -->
-<script src="/static/js/modules/pont-player.js?v=3"></script>
+<script src="/static/js/modules/pont-player.js?v=4"></script>
 <!-- PHASE 3 - Étape 3/5 : pont-player (player, archives, flux, spectrum, lecteur) — lot 2026.12.27-A : ?v=2 (résilience SSH monitoring) · lot 2026.12.28-A : ?v=3 (onglets temps réel + bascule robuste + volume 1 SSH) -->
 <script src="/static/js/modules/stats-audience.js?v=1"></script>
 <!-- PHASE 3 - Étape 4/5 : stats-audience (onglet Audience, stats agrégées) -->
diff --git a/airvs_dashboard_v2/static/css/style.css b/airvs_dashboard_v2/static/css/style.css
index 04ae8d3..de9af56 100644
--- a/airvs_dashboard_v2/static/css/style.css
+++ b/airvs_dashboard_v2/static/css/style.css
@@ -972,29 +972,90 @@ body.airvs-theme-dark hr {
 /* ──────────────────────────────────────────────────────────────────────── */
 
 /* ═════════════════════════════════════════════════════════════════════════
-   Lot 2026.12.28-A — Panneau monitoring antenne : onglets de station
-   Point d'état temps réel dans chaque onglet (vert = service actif,
-   jaune = arrêté / assignment « stopped », rouge = machine injoignable,
-   gris = inconnu) + mise en évidence franche de l'onglet sélectionné.
-   ═══════════════════════════════════════════════════════════════════════ */
-.player-tab-dot {
-    width: 11px;
-    height: 11px;
+   Lot 2026.12.29-A — Panneau monitoring antenne : UNE CARTE PAR STATION.
+   Fin des onglets (retour du 28/12 : « impossible de savoir lequel des deux
+   est actif ») : chaque station est une carte autonome — état, machine,
+   volume, boutons — liseré coloré selon l'état, puce d'état en clair.
+   ═════════════════════════════════════════════════════════════════════════ */
+.station-card {
+    border: 1px solid #dee2e6;
+    border-left: 5px solid #6c757d;
+    border-radius: .5rem;
+    padding: .75rem;
+    background: #f8f9fa;
+    height: 100%;
+    transition: border-color .25s ease, background .25s ease;
+}
+.station-card .stled {
+    width: 12px;
+    height: 12px;
     border-radius: 50%;
     display: inline-block;
-    margin-right: 3px;
-    vertical-align: middle;
     background: #6c757d;
     border: 1px solid rgba(0, 0, 0, .25);
+    flex: 0 0 auto;
+}
+.station-card.etat-lecture   { border-left-color: #198754; }
+.station-card.etat-lecture   .stled { background: #198754; }
+.station-card.etat-arret     { border-left-color: #ffc107; background: #fffbea; }
+.station-card.etat-arret     .stled { background: #ffc107; }
+.station-card.etat-erreur    { border-left-color: #dc3545; background: #fdf0ef; }
+.station-card.etat-erreur    .stled { background: #dc3545; }
+.station-card.etat-demarrage { border-left-color: #0d6efd; background: #f0f6ff; }
+.station-card.etat-demarrage .stled { background: #0d6efd; }
+.station-card.etat-inconnu   { border-left-color: #6c757d; }
+.station-card.etat-inconnu   .stled { background: #6c757d; }
+
+/* Puce d'état en TEXTE CLAIR (plus de point seul à interpréter) */
+.stchip {
+    font-size: .68em;
+    font-weight: 700;
+    letter-spacing: .02em;
+    padding: .3em .6em;
+    border-radius: 1em;
+    white-space: nowrap;
+    text-transform: uppercase;
 }
-.player-tab-dot.etat-actif    { background: #198754; }
-.player-tab-dot.etat-arrete  { background: #ffc107; }
-.player-tab-dot.etat-erreur  { background: #dc3545; }
-.player-tab-dot.etat-inconnu { background: #6c757d; }
+.stchip.lecture   { background: #d1e7dd; color: #0f5132; }
+.stchip.arret     { background: #fff3cd; color: #664d03; }
+.stchip.erreur    { background: #f8d7da; color: #842029; }
+.stchip.demarrage { background: #cfe2ff; color: #084298; }
+.stchip.inconnu   { background: #e2e3e5; color: #41464b; }
 
-#player_streams_tabs .nav-link { color: #495057; }
-#player_streams_tabs .nav-link.active {
-    font-weight: 700;
-    box-shadow: inset 0 -3px 0 #0d6efd;
+/* Zone Détails : entête explicite (quelle station est affichée dessous) */
+.monitoring-details-head {
+    background: #eef2f7;
+    border: 1px solid #d6dbe3;
 }
-#player_streams_tabs .badge.tabhost { font-weight: 600; }
+.monitoring-details-head .btn.st-detail-tab.active {
+    background: #0d6efd;
+    color: #fff;
+}
+
+/* Stepper de bascule : les VRAIES étapes, avec leur durée réelle */
+.st-switch {
+    border: 1px dashed #0d6efd;
+    border-radius: .4rem;
+    padding: .5rem .6rem;
+    background: #f0f6ff;
+    margin-top: .5rem;
+}
+.st-stepper { font-size: .8em; line-height: 1.5; }
+.st-stepper .st-step-ok      { color: #198754; }
+.st-stepper .st-step-run     { color: #0d6efd; font-weight: 700; }
+.st-stepper .st-step-run::after {
+    content: '…';
+    animation: stPulse 1.2s ease-in-out infinite;
+}
+.st-stepper .st-step-pending { color: #6c757d; }
+.st-stepper .st-step-fail    { color: #dc3545; font-weight: 700; }
+.st-stepper .st-chrono {
+    color: #495057;
+    font-weight: 600;
+    margin-bottom: .2em;
+    display: inline-block;
+}
+@keyframes stPulse { 50% { opacity: .25; } }
+
+/* Volume : slider désactivé quand la station n'a pas de machine */
+.station-card input[type="range"].st-vol-inactif { opacity: .35; }
diff --git a/airvs_dashboard_v2/static/js/modules/pont-player.js b/airvs_dashboard_v2/static/js/modules/pont-player.js
index e0b23fa..135f92b 100644
--- a/airvs_dashboard_v2/static/js/modules/pont-player.js
+++ b/airvs_dashboard_v2/static/js/modules/pont-player.js
@@ -1,37 +1,49 @@
 // [P3-S3] Phase 3 Étape 3 — Extraction JS shazam-animateurs + pont-player
-// MONITORING_UI_VERSION = "2026.12.28-A"
+// MONITORING_UI_VERSION = "2026.12.29-A"
 /**
  * pont-player.js — Module Pont AzuraCast / RadioDJ
  * Gère : contrôle du player service, archives M3U, flux actif,
  *         sélecteur de flux, spectre audio (Web Audio API),
  *         lecteur audio barre fixe.
  *
- * Lot 2026.12.27-A : résilience SSH monitoring (option « ⛔ Arrêté » dans le
- *   dropdown, rafraîchissements statut/journal décalés, libellés « stopped »).
- * Lot 2026.12.28-A (retours exploitant du 28/12) :
- *   - onglets de station : point d'état temps réel + hôte assigné visibles
- *     dans CHAQUE onglet (nouvelles routes /api/monitoring/overview) ;
- *   - bandeau « Affiché » sous les onglets (quelle station est affichée) ;
- *   - bascule d'hôte : progression étape par étape + chrono, pré-annonce
- *     des streams qui seront arrêtés (conflit carte son), réactivation
- *     en 1 clic, plus d'alert() bloquant ;
- *   - état « stopped » explicite dans la carte statut ;
- *   - volume : requêtes avec délai d'attente maîtrisé + messages clairs
- *     (fin des « NetworkError when attempting to fetch resource » nus).
+ * Lot 2026.12.29-A (retour exploitant du 28/12 : « retours peu clairs et
+ * peu ergonomiques — revois l'ensemble des outils de monitoring ») :
+ *   - FIN des onglets de station : UNE CARTE PAR STATION, toujours
+ *     visible (état, machine, titre, volume, boutons) — impossible de
+ *     se demander laquelle est active ou sur laquelle agissent les
+ *     boutons : chaque bouton vit DANS sa carte ;
+ *   - zone « Détails » à entête explicite : les boutons Station 7 /
+ *     Station 6 ne choisissent QUE la station dont le journal / spectre
+ *     / archives s'affichent en dessous — plus AUCUNE commande ne
+ *     dépend de la sélection ;
+ *   - bascule ASYNCHRONE : le serveur crée un job, l'UI suit les
+ *     VRAIES étapes (durée réelle de chacune) via
+ *     /api/monitoring/switch_job — fin de la progression FICTICE
+ *     déduite d'un chrono ; le suivi survit à un rechargement de page
+ *     (sessionStorage) ;
+ *   - volume PAR STATION (1 SSH), silencieux quand la machine est
+ *     lente + bouton ↻ pour relire — fin des NetworkError nus ;
+ *   - messages en français clair, DANS la carte concernée : fini le
+ *     jargon « assignment stopped », « sélecteur d'hôte », « stream ».
  *
  * Aucune fonction exposée sur window : tout est interne (addEventListener).
  */
 (function() {
     'use strict';
-    // Phase 1 multi-stations (2026-10-29) : stream actuellement sélectionné dans les tabs.
-    // 'stream12' = Station 7 (DELL .30), 'stream6' = Station 6 (K53SC .37).
-    // Toutes les routes de monitoring utilisent cette variable dans l'URL.
+    // Station affichée dans la zone DÉTAILS (journal, spectre, flux,
+    // archives). 'stream12' = Station 7, 'stream6' = Station 6.
+    // NOTE 29-A : cette variable ne pilote AUCUNE commande — les commandes
+    // vivent dans les cartes de station, chacune sur son propre stream.
     var currentStreamId = 'stream12';
-    // Lot 2026.12.28-A : dernier assignment connu (tous streams) — sert à
-    // pré-annoncer les streams qui seront arrêtés lors d'une bascule.
+    var STREAM_IDS = ['stream12', 'stream6'];
+    // Dernier état connu par station : overview (service, titre, machine)
+    var lastOverview = {};
+    // available_hosts + assigned_to par station (fichier local, pas de SSH)
     var lastAssignment = {};
+    // Bascule en cours de suivi : { sid, id, timer }
+    var bascule = null;
 
-    // ── Helpers lot 2026.12.28-A ──
+    // ── Helpers généraux ──
     function streamLabel(sid) {
         return sid === 'stream12' ? 'Station 7 (stream12)' : 'Station 6 (stream6)';
     }
@@ -39,10 +51,21 @@
     function hostLabel(hostKey) {
         if (hostKey === 'dell') return 'DELL .30';
         if (hostKey === 'k53sc') return 'K53SC .37';
-        if (hostKey === 'stopped') return 'Arrêté';
+        if (hostKey === 'stopped') return 'Arrêtée';
         return hostKey || '—';
     }
 
+    function esc(s) {
+        return String(s === undefined || s === null ? '' : s)
+            .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
+            .replace(/"/g, '&quot;').replace(/'/g, '&#39;');
+    }
+
+    // Élément d'une carte de station : stElt('stream6', 'chip') → stchip-stream6
+    function stElt(sid, suffixe) {
+        return document.getElementById('st' + suffixe + '-' + sid);
+    }
+
     // fetch avec délai d'attente maîtrisé (AbortController) : évite les
     // « NetworkError when attempting to fetch resource » nus quand la
     // machine cible tarde à répondre.
@@ -65,20 +88,19 @@
                ') — vérifiez la connexion puis réessayez.';
     }
 
-    // Bandeau de messages du panneau monitoring (remplace les alert bloquants)
-    var monitoringMessageTimer = null;
-    function monitoringMessage(html, type, dureeMs) {
-        var box = document.getElementById('monitoring_message');
-        var txt = document.getElementById('monitoring_message_text');
-        if (!box || !txt) return;
-        txt.innerHTML = html;
-        box.className = 'alert alert-dismissible fade show mb-2 alert-' + (type || 'info');
+    // Message DANS la carte d'une station (fin des bandeaux globaux dont
+    // on ne savait pas à quelle station ils se rapportaient).
+    var stMsgTimers = {};
+    function stMessage(sid, type, html, dureeMs) {
+        var box = stElt(sid, 'msg');
+        if (!box) return;
+        box.className = 'alert alert-' + (type || 'info') + ' mb-0 mt-2';
         box.style.display = '';
-        if (monitoringMessageTimer) clearTimeout(monitoringMessageTimer);
+        box.innerHTML = html;
+        if (stMsgTimers[sid]) clearTimeout(stMsgTimers[sid]);
         if (dureeMs !== 0) {
-            monitoringMessageTimer = setTimeout(function() {
-                box.style.display = 'none';
-            }, dureeMs || 9000);
+            stMsgTimers[sid] = setTimeout(function() { box.style.display = 'none'; },
+                                          dureeMs || 9000);
         }
     }
 
@@ -92,69 +114,536 @@
     var lecteurTitre = document.getElementById('lecteur_titre');
     var lecteurClose = document.getElementById('lecteur_close');
 
-    // ════════════════════════════════════
-    // PONT AZURACAST / RADIODJ — PLAYER
-    // ════════════════════════════════════
+    // ════════════════════════════════════════════════════════════════
+    // Lot 2026.12.29-A — CARTES DE STATION (remplacent les onglets)
+    // ════════════════════════════════════════════════════════════════
+
+    // État dérivé d'une station : lecture / arret (aucune machine) /
+    // arret_service (machine OK mais service arrêté) / erreur / demarrage
+    // (bascule en cours) / inconnu.
+    function etatStation(sid) {
+        if (bascule && bascule.sid === sid) return 'demarrage';
+        var o = lastOverview[sid];
+        if (!o || !o.label) return 'inconnu';
+        if (o.erreur === 'stopped') return 'arret';
+        if (o.erreur === 'ssh') return 'erreur';
+        if (o.service_actif) return 'lecture';
+        return 'arret_service';
+    }
+
+    var ETAT_CHIP = {
+        lecture:      ['lecture',   'En lecture'],
+        arret:        ['arret',     'À l\u2019arrêt'],
+        arret_service:['arret',     'Service arrêté'],
+        erreur:       ['erreur',    'Injoignable'],
+        demarrage:    ['demarrage', 'Bascule…'],
+        inconnu:      ['inconnu',  'Vérification…']
+    };
+
+    function renderStationCard(sid) {
+        var o = lastOverview[sid] || {};
+        var a = lastAssignment[sid] || {};
+        var carte = stElt(sid, 'card');
+        if (!carte) return;
+        var etat = etatStation(sid);
+        var cls = ETAT_CHIP[etat][0];
+
+        carte.className = 'station-card etat-' + (etat === 'arret_service' ? 'arret' : etat);
+        var chip = stElt(sid, 'chip');
+        if (chip) { chip.textContent = ETAT_CHIP[etat][1]; chip.className = 'stchip ' + cls; }
+
+        // Machine qui assure le monitoring
+        var hote = stElt(sid, 'host');
+        if (hote) {
+            hote.textContent = o.erreur === 'stopped'
+                ? 'aucune — station arrêtée'
+                : (o.host_label || a.assigned_to || '…');
+        }
+
+        // Titre en cours + depuis
+        var titre = stElt(sid, 'titre');
+        if (titre) {
+            var t = etat === 'lecture' ? (o.titre_en_cours || '(aucun titre détecté)') : '—';
+            titre.textContent = '🎵 ' + t;
+            titre.title = t;
+        }
+        var dep = stElt(sid, 'depuis');
+        if (dep) {
+            if (etat === 'lecture' && o.depuis) {
+                dep.textContent = 'Depuis : ' + o.depuis;
+            } else if (etat === 'arret_service') {
+                dep.textContent = 'Le service ne tourne pas sur ' +
+                    (o.host_label || '?') + ' — bouton ▶ Démarrer ci-dessous.';
+            } else if (etat === 'erreur') {
+                dep.textContent = 'La machine ne répond pas (chargée ou éteinte ?).';
+            } else if (etat === 'arret') {
+                dep.textContent = 'Choisissez une machine ci-dessous puis « ⇄ Basculer » pour la relancer.';
+            } else {
+                dep.textContent = '';
+            }
+        }
+
+        // Sélecteur de machine (options figées par la config, valeur = assignation)
+        var sel = stElt(sid, 'host-select');
+        if (sel) {
+            var hosts = (a.available_hosts || []).join(',');
+            if (sel.dataset.hosts !== hosts) {
+                var html = '';
+                (a.available_hosts || []).forEach(function(h) {
+                    html += '<option value="' + esc(h) + '">' + esc(hostLabel(h)) + '</option>';
+                });
+                html += '<option value="stopped">⛔ Arrêtée (aucune machine)</option>';
+                sel.innerHTML = html;
+                sel.dataset.hosts = hosts;
+            }
+            sel.value = o.assigned_to || a.assigned_to || '';
+            sel.disabled = !!bascule;
+        }
+        var sw = stElt(sid, 'btn-switch');
+        if (sw) sw.disabled = !!bascule;
+
+        // Boutons de service : grisés selon l'état, jamais de commande surprise
+        var bStart = stElt(sid, 'btn-start');
+        var bStop = stElt(sid, 'btn-stop');
+        var bRe = stElt(sid, 'btn-restart');
+        if (bStart) bStart.disabled = (etat === 'lecture' || etat === 'inconnu') || !!bascule;
+        if (bStop) bStop.disabled = (etat !== 'lecture') || !!bascule;
+        if (bRe) bRe.disabled = (etat === 'arret' || etat === 'inconnu') || !!bascule;
+
+        // Bouton Détails : marque la station affichée en dessous
+        var tab = document.getElementById('sttab-' + sid);
+        if (tab) tab.classList.toggle('active', sid === currentStreamId);
+    }
+
+    function renderSynthese() {
+        var el = document.getElementById('monitoring_synthese_badge');
+        if (!el) return;
+        var actives = STREAM_IDS.filter(function(sid) {
+            var o = lastOverview[sid];
+            return o && o.service_actif;
+        }).length;
+        el.textContent = actives + '/' + STREAM_IDS.length + ' stations en diffusion';
+        el.className = 'badge ' + (actives === STREAM_IDS.length ? 'text-bg-success'
+                          : (actives === 0 ? 'text-bg-danger' : 'text-bg-warning'));
+    }
+
+    function renderDetailsLine() {
+        var ligne = document.getElementById('monitoring_details_line');
+        if (!ligne) return;
+        var o = lastOverview[currentStreamId] || {};
+        var machine = o.erreur === 'stopped' ? 'aucune (station arrêtée)'
+                    : (o.host_label || '…');
+        var etatTxt = o.service_actif ? 'en lecture'
+                    : (o.erreur === 'stopped' ? 'à l\u2019arrêt'
+                    : (o.erreur === 'ssh' ? 'machine injoignable' : 'service arrêté'));
+        ligne.innerHTML = 'Journal, spectre, flux et archives affichés pour : <strong>'
+            + esc(streamLabel(currentStreamId)) + '</strong> · machine : <strong>'
+            + esc(machine) + '</strong> · ' + esc(etatTxt);
+    }
+
+    // ── Overview : les 2 cartes vivent en continu (1 SSH par station) ──
+    var overviewEnCours = false;
+    function fetchOverview() {
+        if (overviewEnCours) return;
+        overviewEnCours = true;
+        fetchAvecTimeout('/api/monitoring/overview?t=' + Date.now(), null, 35000)
+            .then(function(r) { return r.json(); })
+            .then(function(data) {
+                overviewEnCours = false;
+                if (data.status !== 'ok') return;
+                lastOverview = data.overview || {};
+                STREAM_IDS.forEach(function(sid) {
+                    if (!lastAssignment[sid]) lastAssignment[sid] = {};
+                    lastAssignment[sid].assigned_to = (lastOverview[sid] || {}).assigned_to;
+                    renderStationCard(sid);
+                });
+                renderSynthese();
+                renderDetailsLine();
+            })
+            .catch(function(err) {
+                overviewEnCours = false;
+                console.warn('[monitoring] fetchOverview error:', err);
+            });
+    }
 
-    // ── Status du player ──
-    function fetchPlayerStatus() {
-        fetch('/api/airvs_player/' + currentStreamId + '/status?t=' + Date.now())
+    // ── Assignment (fichier local, aucun SSH) : available_hosts ──
+    function fetchAssignment() {
+        fetchAvecTimeout('/api/monitoring/assignment?t=' + Date.now(), null, 10000)
             .then(function(r) { return r.json(); })
             .then(function(data) {
-                let dot = document.getElementById('player_status_dot');
-                let txt = document.getElementById('player_status_text');
-                let uptime = document.getElementById('player_uptime');
-                let titreEncours = document.getElementById('player_titre_en_cours');
-
-                // Lot 2026.12.28-A : assignment « stopped » — état EXPLICITE
-                // (avant : « Inaccessible » rouge, source de confusion).
-                // Préfixe au lieu d'égalité : le message 27-A est plus long.
-                if (String(data.erreur || '').indexOf('Stream arrêté') === 0) {
-                    dot.style.background = '#ffc107';
-                    txt.textContent = 'Monitoring arrêté';
-                    uptime.innerHTML = 'Stream arrêté (assignment « stopped ») — choisissez '
-                        + 'un hôte dans « Monitoring par » ci-dessous pour le réactiver.';
-                    titreEncours.textContent = '—';
-                } else if (data.erreur) {
-                    dot.style.background = '#dc3545';
-                    txt.textContent = 'Inaccessible';
-                    uptime.textContent = data.erreur;
-                    titreEncours.textContent = '—';
-                } else if (data.service_actif) {
-                    dot.style.background = '#198754';
-                    txt.textContent = 'En lecture';
-                    uptime.textContent = data.service_depuis ? 'Depuis : ' + data.service_depuis : '';
-                    titreEncours.textContent = data.titre_en_cours || '(aucun titre détecté)';
+                if (data.status !== 'ok') return;
+                var assignment = data.assignment || {};
+                STREAM_IDS.forEach(function(sid) {
+                    var info = assignment[sid] || {};
+                    if (!lastAssignment[sid]) lastAssignment[sid] = {};
+                    lastAssignment[sid].available_hosts = info.available_hosts || [];
+                    lastAssignment[sid].assigned_to = info.assigned_to
+                        || lastAssignment[sid].assigned_to;
+                    renderStationCard(sid);
+                });
+            })
+            .catch(function(err) {
+                console.warn('[monitoring] fetchAssignment error:', err);
+            });
+    }
+
+    // ── Volume PAR STATION (lecture silencieuse, réglage explicite) ──
+    function chargerVolume(sid) {
+        var slider = stElt(sid, 'vol');
+        var label = stElt(sid, 'vol-label');
+        if (!slider || !label) return;
+        var o = lastOverview[sid] || {};
+        if (o.erreur === 'stopped') {
+            slider.value = 0;
+            slider.disabled = true;
+            slider.classList.add('st-vol-inactif');
+            label.textContent = 'Arrêtée';
+            label.title = '';
+            return;
+        }
+        label.textContent = '…';
+        fetchAvecTimeout('/api/monitoring/volume/' + sid + '?t=' + Date.now(), null, 15000)
+            .then(function(r) { return r.json(); })
+            .then(function(data) {
+                if (data.status === 'ok' && data.volume !== null && data.volume !== undefined) {
+                    slider.value = data.volume;
+                    slider.disabled = false;
+                    slider.classList.remove('st-vol-inactif');
+                    label.textContent = data.volume + '%';
+                    label.title = '';
                 } else {
-                    dot.style.background = '#ffc107';
-                    txt.textContent = 'Arrêté';
-                    uptime.textContent = data.service_statut || '';
-                    titreEncours.textContent = '—';
+                    slider.disabled = true;
+                    slider.classList.add('st-vol-inactif');
+                    // course : l'overview peut ne pas être encore arrivée quand
+                    // cette réponse revient — reconnaître « Stream arrêté ».
+                    label.textContent = (data.message && data.message.indexOf('Stream arrêté') === 0)
+                        ? 'Arrêtée' : '—';
+                    label.title = data.message || 'Volume indisponible';
                 }
-                majBandeauAffiche();
             })
             .catch(function() {
-                document.getElementById('player_status_dot').style.background = '#6c757d';
-                document.getElementById('player_status_text').textContent = 'Erreur SSH';
+                slider.disabled = true;
+                slider.classList.add('st-vol-inactif');
+                label.textContent = '—';
+                label.title = 'Machine lente — bouton ↻ pour relire le volume';
+            });
+    }
+
+    function reglerVolume(sid, valeur) {
+        var slider = stElt(sid, 'vol');
+        var label = stElt(sid, 'vol-label');
+        var hote = hostLabel((lastAssignment[sid] || {}).assigned_to);
+        if (label) label.textContent = valeur + '%…';
+        if (slider) slider.disabled = true;
+        fetchAvecTimeout('/api/monitoring/volume/' + sid, {
+            method: 'POST',
+            headers: {'Content-Type': 'application/json'},
+            body: JSON.stringify({ volume: parseInt(valeur) })
+        }, 15000)
+            .then(function(r) { return r.json(); })
+            .then(function(data) {
+                if (slider) slider.disabled = false;
+                if (data.status === 'ok') {
+                    if (label) { label.textContent = data.volume + '%'; label.title = ''; }
+                } else {
+                    stMessage(sid, 'warning',
+                              '⚠ ' + esc(data.message || 'Réglage du volume refusé.'), 12000);
+                    chargerVolume(sid);
+                }
+            })
+            .catch(function(err) {
+                if (slider) slider.disabled = false;
+                stMessage(sid, 'danger', '⚠ ' + esc(messageVolume(err, hote)), 12000);
+                chargerVolume(sid);
+            });
+    }
+
+    // ── Actions service PAR STATION (boutons DANS la carte) ──
+    function actionService(sid, action) {
+        var o = lastOverview[sid] || {};
+        if (action === 'start' && o.erreur === 'stopped') {
+            stMessage(sid, 'info',
+                      'Cette station n\u2019a pas de machine : choisissez-en une (menu « Machine ») '
+                      + 'puis « ⇄ Basculer » pour la relancer.', 0);
+            return;
+        }
+        if (bascule) {
+            stMessage(sid, 'info', 'Une bascule est en cours — attendez la fin des étapes affichées.', 5000);
+            return;
+        }
+        var libelles = { start: 'Démarrer', stop: 'Arrêter', restart: 'Relancer' };
+        var hote = hostLabel((lastAssignment[sid] || {}).assigned_to);
+        ['start', 'stop', 'restart'].forEach(function(a) {
+            var b = stElt(sid, 'btn-' + a);
+            if (b) b.disabled = true;
+        });
+        stMessage(sid, 'info',
+                  'Commande « ' + libelles[action] + ' » envoyée à ' + esc(hote)
+                  + ' — vérification en cours…', 0);
+        fetchAvecTimeout('/api/airvs_player/' + sid + '/' + action, { method: 'POST' }, 50000)
+            .then(function(r) { return r.json(); })
+            .then(function(data) {
+                stMessage(sid, data.status === 'success' ? 'success' : 'danger',
+                          (data.status === 'success' ? '✓ ' : '⚠ ')
+                          + esc(data.message || 'Réponse du serveur sans message.'), 12000);
+                setTimeout(function() {
+                    fetchOverview();
+                    chargerVolume(sid);
+                    if (currentStreamId === sid) fetchPlayerJournal();
+                }, 1500);
+            })
+            .catch(function(err) {
+                stMessage(sid, 'danger',
+                          '⚠ ' + esc(hote) + ' n\u2019a pas répondu à temps — machine chargée ? '
+                          + 'Réessayez.', 12000);
+                fetchOverview();
+            });
+    }
+
+    // ── Bascule de machine : job asynchrone + VRAIES étapes en direct ──
+    function majControlesBascule(desactive) {
+        STREAM_IDS.forEach(function(sid) {
+            var sel = stElt(sid, 'host-select');
+            var sw = stElt(sid, 'btn-switch');
+            if (sel) sel.disabled = desactive;
+            if (sw) sw.disabled = desactive;
+        });
+    }
+
+    function rendreStepper(sid, job) {
+        var box = stElt(sid, 'switch');
+        var inner = stElt(sid, 'steps');
+        if (!box || !inner) return;
+        box.style.display = '';
+        var html = '<span class="st-chrono">Bascule en cours — '
+                 + Math.round(job.elapsed) + ' s écoulées</span>';
+        job.steps.forEach(function(e) {
+            var cls = e.state === 'ok' ? 'st-step-ok'
+                    : e.state === 'running' ? 'st-step-run'
+                    : e.state === 'echec' ? 'st-step-fail' : 'st-step-pending';
+            var icone = e.state === 'ok' ? '✓'
+                      : e.state === 'running' ? '⏳'
+                      : e.state === 'echec' ? '✗' : '·';
+            var duree = (e.duree !== null && e.duree !== undefined)
+                ? ' (' + e.duree + ' s)'
+                : (e.en_cours_depuis ? ' (' + Math.round(e.en_cours_depuis) + ' s…)' : '');
+            html += '<div class="' + cls + '">' + icone + ' ' + esc(e.label) + duree + '</div>';
+        });
+        inner.innerHTML = html;
+    }
+
+    function terminerBascule(sid, job) {
+        var res = (job && job.result) || {};
+        if (bascule && bascule.timer) clearTimeout(bascule.timer);
+        bascule = null;
+        try { sessionStorage.removeItem('airvs_bascule'); } catch (e) {}
+        majControlesBascule(false);
+        // laisser lire les étapes avant de replier le stepper
+        setTimeout(function() {
+            var box = stElt(sid, 'switch');
+            if (box) box.style.display = 'none';
+        }, job && job.state === 'failed' ? 15000 : 6000);
+
+        if (job && job.state === 'failed') {
+            stMessage(sid, 'danger', '✗ ' + esc(job.message || 'La bascule a échoué.'), 0);
+        } else if (job) {
+            stMessage(sid, 'success', '✓ ' + esc(job.message || 'Bascule terminée.'), 0);
+            // Stations arrêtées sur la machine cible (conflit carte son) :
+            // consigne + machine libérée PRÉSÉLECTIONNÉE → 1 clic re-bascule.
+            (res.stopped_streams || []).forEach(function(autre) {
+                var libere = (res.old_host && res.old_host !== 'stopped') ? res.old_host : null;
+                if (libere) {
+                    var sel = stElt(autre, 'host-select');
+                    if (sel) sel.value = libere;
+                }
+                stMessage(autre, 'warning',
+                          'Arrêtée par la bascule (une seule station par machine). Machine '
+                          + (libere ? '<strong>' + esc(hostLabel(libere)) + '</strong> présélectionnée'
+                                    : 'à choisir')
+                          + ' ci-dessus — un clic sur « ⇄ Basculer » la relance.', 0);
             });
+        }
+        fetchOverview();
+        fetchAssignment();
+        chargerVolume(sid);
+        if (currentStreamId === sid) {
+            fetchPlayerJournal();
+            fetchArchivesList();
+            fetchFluxStatus();
+        }
     }
 
-    // ── Journal du player ──
+    function demarrerSuiviBascule(sid, jobId) {
+        bascule = { sid: sid, id: jobId, timer: null };
+        try {
+            sessionStorage.setItem('airvs_bascule',
+                                   JSON.stringify({ sid: sid, id: jobId }));
+        } catch (e) {}
+        majControlesBascule(true);
+        renderStationCard(sid);
+        var box = stElt(sid, 'switch');
+        var inner = stElt(sid, 'steps');
+        if (box && inner) {
+            box.style.display = '';
+            inner.innerHTML = '<span class="st-chrono">Bascule démarrée…</span>';
+        }
+
+        function planifier() { bascule.timer = setTimeout(tick, 1500); }
+        function tick() {
+            fetchAvecTimeout('/api/monitoring/switch_job/' + jobId + '?t=' + Date.now(), null, 12000)
+                .then(function(r) {
+                    if (r.status === 404) throw { inconnu: true };
+                    return r.json();
+                })
+                .then(function(data) {
+                    if (data.status !== 'ok' || !data.job) {
+                        throw new Error(data.message || 'réponse illisible');
+                    }
+                    var job = data.job;
+                    rendreStepper(sid, job);
+                    if (job.state === 'running') { planifier(); return; }
+                    terminerBascule(sid, job);
+                })
+                .catch(function(err) {
+                    if (err && err.inconnu) { terminerBascule(sid, null); return; }
+                    planifier();  // erreur transitoire : on retente
+                });
+        }
+        tick();
+    }
+
+    function basculer(sid) {
+        if (bascule) {
+            stMessage(sid, 'info',
+                      'Une bascule est déjà en cours — attendez la fin des étapes affichées.', 5000);
+            return;
+        }
+        var sel = stElt(sid, 'host-select');
+        if (!sel || !sel.value) return;
+        var cible = sel.value;
+        var actuel = (lastAssignment[sid] || {}).assigned_to
+                  || (lastOverview[sid] || {}).assigned_to;
+        if (cible === actuel) {
+            stMessage(sid, 'info',
+                      streamLabel(sid) + ' est déjà sur ' + esc(hostLabel(cible)) + '.', 6000);
+            return;
+        }
+
+        // Pré-annonce des stations qui seront ARRÊTÉES sur la machine cible
+        // (conflit carte son ALSA — une seule station par machine).
+        var arretes = STREAM_IDS.filter(function(o) {
+            return o !== sid && ((lastAssignment[o] || {}).assigned_to) === cible;
+        });
+        var arretTxt = arretes.length
+            ? '\n\n⚠ ' + arretes.map(streamLabel).join(', ')
+              + (arretes.length > 1 ? ' seront ARRÊTÉES' : ' sera ARRÊTÉE')
+              + ' sur ' + hostLabel(cible) + ' (une seule station par machine — carte son).'
+            : '';
+        var actionTxt = cible === 'stopped'
+            ? 'La station sera ARRÊTÉE (aucun redémarrage ailleurs).'
+            : 'Le service actuel sera arrêté, puis celui de la station démarrera sur '
+              + hostLabel(cible) + '.\nL\'audio peut être coupé quelques secondes.';
+
+        if (!confirm('Basculer ' + streamLabel(sid)
+                     + '\nde « ' + hostLabel(actuel) + ' » vers « ' + hostLabel(cible) + ' » ?\n\n'
+                     + actionTxt
+                     + '\n\nLes étapes s\'afficheront en direct dans la carte de la station.'
+                     + arretTxt)) {
+            renderStationCard(sid);   // remet le menu sur la valeur réelle
+            return;
+        }
+
+        fetchAvecTimeout('/api/monitoring/switch/' + sid + '/' + cible,
+                         { method: 'POST' }, 12000)
+            .then(function(r) { return r.json(); })
+            .then(function(data) {
+                if (data.status === 'accepted') {
+                    demarrerSuiviBascule(sid, data.job_id);
+                    return;
+                }
+                if (data.status === 'ok' && data.changed === false) {
+                    stMessage(sid, 'info', esc(data.message), 6000);
+                    return;
+                }
+                stMessage(sid, 'danger',
+                          '⚠ ' + esc(data.message || 'Bascule refusée.'), 0);
+                renderStationCard(sid);
+            })
+            .catch(function(err) {
+                stMessage(sid, 'danger',
+                          '⚠ Bascule interrompue : '
+                          + esc(err && err.message ? err.message : 'erreur réseau')
+                          + '. Vérifiez l\u2019état des cartes puis réessayez.', 0);
+                renderStationCard(sid);
+            });
+    }
+
+    // ── Zone DÉTAILS : quelle station alimente journal / spectre / archives ──
+    function changerDetails(sid) {
+        if (currentStreamId === sid) return;
+        currentStreamId = sid;
+        try { history.replaceState(null, '', '#' + sid); } catch (e) {}
+        STREAM_IDS.forEach(renderStationCard);
+        renderDetailsLine();
+        var lien = document.getElementById('btn_export_flux_actif');
+        if (lien) lien.href = '/export_flux_actif/' + sid;
+        var term = document.getElementById('terminal_player_journal');
+        if (term) term.textContent = 'Chargement…';
+        if (archiveContent) archiveContent.textContent = 'Chargement…';
+        fetchPlayerJournal();
+        fetchArchivesList();
+        fetchFluxStatus();
+    }
+
+    STREAM_IDS.forEach(function(sid) {
+        var bSw = stElt(sid, 'btn-switch');
+        var bStart = stElt(sid, 'btn-start');
+        var bStop = stElt(sid, 'btn-stop');
+        var bRe = stElt(sid, 'btn-restart');
+        var bDet = stElt(sid, 'btn-details');
+        var vol = stElt(sid, 'vol');
+        var volR = stElt(sid, 'vol-refresh');
+        if (bSw) bSw.addEventListener('click', function() { basculer(sid); });
+        if (bStart) bStart.addEventListener('click', function() { actionService(sid, 'start'); });
+        if (bStop) bStop.addEventListener('click', function() {
+            if (confirm('Arrêter le monitoring de ' + streamLabel(sid) + ' sur '
+                        + hostLabel((lastAssignment[sid] || {}).assigned_to) + ' ?')) {
+                actionService(sid, 'stop');
+            }
+        });
+        if (bRe) bRe.addEventListener('click', function() {
+            if (confirm('Redémarrer le monitoring de ' + streamLabel(sid) + ' ?')) {
+                actionService(sid, 'restart');
+            }
+        });
+        if (bDet) bDet.addEventListener('click', function() { changerDetails(sid); });
+        if (vol) vol.addEventListener('change', function() { reglerVolume(sid, this.value); });
+        if (volR) volR.addEventListener('click', function() { chargerVolume(sid); });
+    });
+    ['stream12', 'stream6'].forEach(function(sid) {
+        var tab = document.getElementById('sttab-' + sid);
+        if (tab) tab.addEventListener('click', function() { changerDetails(sid); });
+    });
+
+    // ════════════════════════════════════
+    // PONT AZURACAST / RADIODJ — DÉTAILS
+    // ════════════════════════════════════
+
+    // ── Journal du player (station des Détails) ──
     function fetchPlayerJournal() {
-        fetch('/api/airvs_player/' + currentStreamId + '/journal?lignes=50&t=' + Date.now())
+        fetchAvecTimeout('/api/airvs_player/' + currentStreamId + '/journal?lignes=50&t=' + Date.now(),
+                         null, 45000)
             .then(function(r) { return r.json(); })
             .then(function(data) {
                 let terminal = document.getElementById('terminal_player_journal');
                 // On affiche TOUJOURS data.journal même s'il est "vide" visuellement,
-                // car le backend y met maintenant un message explicite quand stdout est vide.
-                // Le fallback ci-dessous ne se déclenche que si data lui-même est cassé.
+                // car le backend y met un message explicite quand stdout est vide.
                 let contenu = data.journal;
                 if (!contenu) {
                     contenu = '[Réponse inattendue du serveur]\n' +
                               'status=' + (data.status || '?') + '\n' +
                               'Le backend n\'a renvoyé aucun champ "journal".';
                 }
-                // Préfixe visuel pour distinguer erreur / ok
                 if (data.status === 'error') {
                     terminal.innerHTML = '<span style="color:#ff6b6b;">⚠ ' +
                                          contenu.replace(/</g, '&lt;').replace(/\n/g, '<br>') +
@@ -166,7 +655,8 @@
             })
             .catch(function(err) {
                 document.getElementById('terminal_player_journal').textContent =
-                    'Erreur réseau lors de la récupération du journal : ' + err;
+                    'Journal : la machine n\u2019a pas répondu à temps — machine chargée ? ' +
+                    'Réessayez (🔄).';
             });
     }
 
@@ -175,65 +665,7 @@
         fetchPlayerJournal();
     });
 
-    // ── Boutons de contrôle du service ──
-    // Helper (v6.6 fix) : récupère le label du host actuellement assigné au currentStreamId.
-    // Utilise le dataset du dropdown monitoring_host_select qui est peuplé par fetchMonitoringAssignment().
-    // Retourne "DELL .30", "K53SC .37", ou fallback générique "le serveur" si pas encore chargé.
-    function getCurrentHostLabel() {
-        var sel = document.getElementById('monitoring_host_select');
-        if (!sel) return 'le serveur';
-        var currentHost = sel.dataset.currentHost || '';
-        if (currentHost === 'dell') return 'DELL .30';
-        if (currentHost === 'k53sc') return 'K53SC .37';
-        return 'le serveur';
-    }
-
-    function playerAction(action, btn) {
-        let originalText = btn.innerHTML;
-        btn.disabled = true;
-        btn.innerHTML = '⏳...';
-        fetch('/api/airvs_player/' + currentStreamId + '/' + action, { method: 'POST' })
-            .then(function(r) { return r.json(); })
-            .then(function(data) {
-                btn.innerHTML = originalText;
-                btn.disabled = false;
-                // Lot 2026.12.28-A : bandeau dans le panneau au lieu d'un alert bloquant
-                monitoringMessage((data.status === 'success' ? '✓ ' : '⚠ ') +
-                                  (data.message || 'Réponse du serveur sans message.'),
-                                  data.status === 'success' ? 'success' : 'danger');
-                // Lot 2026.12.27-A conservé : délais DÉCALÉS — juste après une
-                // relance, la machine cible est chargée (mpv, ALSA, DB) :
-                // statut à 1,5 s, journal à 4 s, onglets (28-A) à 4 s aussi.
-                setTimeout(function() {
-                    fetchPlayerStatus();
-                }, 1500);
-                setTimeout(function() {
-                    fetchPlayerJournal();
-                    fetchMonitoringOverview();
-                }, 4000);
-            })
-            .catch(function() {
-                btn.innerHTML = originalText;
-                btn.disabled = false;
-                monitoringMessage('Erreur de communication avec ' + getCurrentHostLabel() + '.', 'danger');
-            });
-    }
-
-    document.getElementById('btn_player_start').addEventListener('click', function() {
-        playerAction('start', this);
-    });
-    document.getElementById('btn_player_stop').addEventListener('click', function() {
-        if (confirm("Arrêter le player sur " + getCurrentHostLabel() + " ?")) {
-            playerAction('stop', this);
-        }
-    });
-    document.getElementById('btn_player_restart').addEventListener('click', function() {
-        if (confirm("Redémarrer le player sur " + getCurrentHostLabel() + " ?")) {
-            playerAction('restart', this);
-        }
-    });
-
-    // ── Archives M3U ──
+    // ── Archives M3U (station des Détails) ──
     function fetchArchivesList() {
         fetch('/api/airvs_archives/' + currentStreamId + '?t=' + Date.now())
             .then(function(r) { return r.json(); })
@@ -318,7 +750,7 @@
                         msg += 'Le flux actif contient ' + data.nb_titres_actif + ' titre(s).\n';
                         msg += 'L\'archive journalière est générée automatiquement\n';
                         msg += 'par le service airvs-radio (généralement en fin de journée).\n\n';
-                        msg += '→ Utilisez le bouton « Flux actif .m3u » pour télécharger\n   le fichier live en attendant.';
+                        msg += '→ Utilisez le bouton « Flux actif .m3u » pour télécharger\n  le fichier live en attendant.';
                     } else {
                         msg += 'Aucun titre en archive ni en flux actif pour le moment.\n';
                         msg += 'Le service airvs-radio est peut-être arrêté.';
@@ -333,7 +765,7 @@
             });
     });
 
-    // ── Flux actif (M3U live) ──
+    // ── Flux actif (M3U live, station des Détails) ──
     function fetchFluxStatus() {
         fetch('/api/flux_status/' + currentStreamId + '?t=' + Date.now())
             .then(function(res) { return res.json(); })
@@ -411,22 +843,22 @@
             headers: { 'Content-Type': 'application/json' },
             body: JSON.stringify({ flux_actif: newFluxId })
         })
-        .then(function(r) { return r.json(); })
-        .then(function(data) {
-            btn.disabled = false;
-            btn.innerHTML = '🔄 Changer de flux';
-            alert(data.message);
-            fetchFluxConfig();
-            setTimeout(function() {
-                fetchPlayerStatus();
-                fetchPlayerJournal();
-            }, 2000);
-        })
-        .catch(function() {
-            btn.disabled = false;
-            btn.innerHTML = '🔄 Changer de flux';
-            alert('Erreur de communication.');
-        });
+            .then(function(r) { return r.json(); })
+            .then(function(data) {
+                btn.disabled = false;
+                btn.innerHTML = '🔄 Changer de flux';
+                alert(data.message);
+                fetchFluxConfig();
+                setTimeout(function() {
+                    fetchOverview();
+                    fetchPlayerJournal();
+                }, 2000);
+            })
+            .catch(function() {
+                btn.disabled = false;
+                btn.innerHTML = '🔄 Changer de flux';
+                alert('Erreur de communication.');
+            });
     });
 
     // ── Ajouter un flux ──
@@ -449,24 +881,24 @@
             headers: { 'Content-Type': 'application/json' },
             body: JSON.stringify(payload)
         })
-        .then(function(r) { return r.json(); })
-        .then(function(data) {
-            if (data.status === 'ok') {
-                alert(data.message);
-                document.getElementById('flux_add_id').value = '';
-                document.getElementById('flux_add_nom').value = '';
-                document.getElementById('flux_add_url').value = '';
-                document.getElementById('flux_add_bitrate').value = '';
-                document.getElementById('flux_add_detail').value = '';
-                document.getElementById('flux_add_form').classList.remove('show');
-                fetchFluxConfig();
-            } else {
-                alert('Erreur : ' + data.message);
-            }
-        })
-        .catch(function() {
-            alert('Erreur de communication.');
-        });
+            .then(function(r) { return r.json(); })
+            .then(function(data) {
+                if (data.status === 'ok') {
+                    alert(data.message);
+                    document.getElementById('flux_add_id').value = '';
+                    document.getElementById('flux_add_nom').value = '';
+                    document.getElementById('flux_add_url').value = '';
+                    document.getElementById('flux_add_bitrate').value = '';
+                    document.getElementById('flux_add_detail').value = '';
+                    document.getElementById('flux_add_form').classList.remove('show');
+                    fetchFluxConfig();
+                } else {
+                    alert('Erreur : ' + data.message);
+                }
+            })
+            .catch(function() {
+                alert('Erreur de communication.');
+            });
     });
 
     // ── Vérifier CORS Icecast ──
@@ -550,7 +982,7 @@
                 alert(data.message);
                 if (data.status === 'ok') {
                     setTimeout(function() {
-                        fetchPlayerStatus();
+                        fetchOverview();
                         fetchPlayerJournal();
                     }, 2000);
                 }
@@ -790,378 +1222,35 @@
     }
 
     // ════════════════════════════════════
-    // Phase 1 multi-stations (2026-10-29) : handler tab switching
-    // Lot 2026.12.28-A : mémorise l'onglet dans l'URL (rechargement) et met
-    // à jour le bandeau « Affiché » — on sait TOUJOURS quelle station est
-    // affichée en dessous.
-    function changerStreamAffiche(sid) {
-        currentStreamId = sid;
-        try { history.replaceState(null, '', '#' + sid); } catch (e) {}
-        majBandeauAffiche();
-        fetchPlayerStatus();
-        fetchPlayerJournal();
-        fetchArchivesList();
-        fetchFluxStatus();
-        fetchMonitoringAssignment();
-        fetchMonitoringVolume();
-    }
-
-    document.querySelectorAll('#player_streams_tabs a').forEach(function(tab) {
-        tab.addEventListener('click', function(e) {
-            e.preventDefault();
-            document.querySelectorAll('#player_streams_tabs a').forEach(function(t) {
-                t.classList.remove('active');
-            });
-            this.classList.add('active');
-            changerStreamAffiche(this.dataset.stream);
-        });
-    });
-
-    // Lot 2026.12.28-A : bandeau « Affiché » sous les onglets
-    function majBandeauAffiche() {
-        var elStream = document.getElementById('monitoring_displayed_stream');
-        var elHost = document.getElementById('monitoring_displayed_host');
-        var elState = document.getElementById('monitoring_displayed_state');
-        if (!elStream || !elHost || !elState) return;
-        elStream.textContent = streamLabel(currentStreamId);
-        var info = lastAssignment[currentStreamId];
-        var hostKey = info ? info.assigned_to : '';
-        elHost.textContent = hostLabel(hostKey);
-        // État : lu sur l'onglet correspondant (maj par fetchMonitoringOverview)
-        var dot = document.getElementById('tabdot-' + currentStreamId);
-        if (dot && dot.classList.contains('etat-actif')) {
-            elState.textContent = 'SERVICE ACTIF';
-            elState.className = 'badge text-bg-success';
-        } else if (hostKey === 'stopped') {
-            elState.textContent = 'ARRÊTÉ (stopped)';
-            elState.className = 'badge text-bg-warning';
-        } else if (dot && dot.classList.contains('etat-erreur')) {
-            elState.textContent = 'INJOIGNABLE';
-            elState.className = 'badge text-bg-danger';
-        } else {
-            elState.textContent = '…';
-            elState.className = 'badge text-bg-secondary';
-        }
-    }
-
-    // Lot 2026.12.28-A : état des DEUX stations (onglets) en un appel
-    function fetchMonitoringOverview() {
-        fetchAvecTimeout('/api/monitoring/overview?t=' + Date.now(), null, 15000)
-            .then(function(r) { return r.json(); })
-            .then(function(data) {
-                if (data.status !== 'ok') return;
-                var overview = data.overview || {};
-                Object.keys(overview).forEach(function(sid) {
-                    var info = overview[sid];
-                    var dot = document.getElementById('tabdot-' + sid);
-                    var host = document.getElementById('tabhost-' + sid);
-                    if (host) host.textContent = info.host_label || info.assigned_to || '—';
-                    if (!dot) return;
-                    dot.className = 'player-tab-dot ' + (
-                        info.erreur === 'stopped' ? 'etat-arrete' :
-                        (info.service_actif ? 'etat-actif' :
-                         (info.erreur === 'ssh' ? 'etat-erreur' : 'etat-inconnu'))
-                    );
-                    dot.title = 'Service ' + (info.service_actif ? 'ACTIF' : 'arrêté') +
-                                ' sur ' + (info.host_label || '?');
-                });
-                majBandeauAffiche();
-            })
-            .catch(function(err) {
-                console.warn('[monitoring] fetchOverview error:', err);
-            });
-    }
-
-    // Phase 2 (2026-10-29) : fetch l'assignment courant + populate le dropdown
-    // Lot 2026.12.28-A : garde aussi un snapshot complet (lastAssignment) pour
-    // pré-annoncer les streams qui seront arrêtés lors d'une bascule.
-    function fetchMonitoringAssignment() {
-        fetch('/api/monitoring/assignment?t=' + Date.now())
-            .then(function(r) { return r.json(); })
-            .then(function(data) {
-                if (data.status !== 'ok') return;
-                var assignment = data.assignment || {};
-                lastAssignment = assignment;
-                var streamInfo = assignment[currentStreamId];
-                if (!streamInfo) { majBandeauAffiche(); return; }
-
-                var sel = document.getElementById('monitoring_host_select');
-                if (sel) {
-                    // Stocker le host courant dans le dataset
-                    sel.dataset.currentHost = streamInfo.assigned_to;
-
-                    // Peupler le dropdown avec les hosts disponibles
-                    var html = '';
-                    (streamInfo.available_hosts || []).forEach(function(h) {
-                        var selected = (h === streamInfo.assigned_to) ? ' selected' : '';
-                        html += '<option value="' + h + '"' + selected + '>' + hostLabel(h) + '</option>';
-                    });
-                    // Lot 2026.12.27-A conservé : option « ⛔ Arrêté » TOUJOURS
-                    // visible et sélectionnée quand c'est l'état réel.
-                    html += '<option value="stopped"'
-                          + (streamInfo.assigned_to === 'stopped' ? ' selected' : '')
-                          + '>⛔ Arrêté (aucun hôte)</option>';
-                    sel.innerHTML = html;
-                }
-                majBandeauAffiche();
-            })
-            .catch(function(err) {
-                console.warn('[monitoring] fetchAssignment error:', err);
-            });
-    }
-
-    // Phase 2 (2026-10-30) : fetch le volume ALSA du stream courant
-    // Lot 2026.12.28-A : délai d'attente maîtrisé côté navigateur (la lecture
-    // serveur tient en 1 SSH rapide depuis ce lot) + message d'aide si échec.
-    function fetchMonitoringVolume() {
-        var slider = document.getElementById('monitoring_volume_slider');
-        var label = document.getElementById('monitoring_volume_label');
-        if (!slider || !label) return;
-
-        fetchAvecTimeout('/api/monitoring/volume/' + currentStreamId + '?t=' + Date.now(), null, 15000)
-            .then(function(r) { return r.json(); })
-            .then(function(data) {
-                if (data.status === 'ok' && data.volume !== null && data.volume !== undefined) {
-                    slider.value = data.volume;
-                    slider.disabled = false;
-                    label.textContent = data.volume + '%';
-                } else {
-                    slider.value = 0;
-                    slider.disabled = true;
-                    // Lot 2026.12.27-A : préfixe au lieu d'égalité stricte
-                    // (le message backend « Stream arrêté (… » est plus long).
-                    label.textContent = String(data.message || '').indexOf('Stream arrêté') === 0 ? 'Arrêté' : '—';
-                }
-            })
-            .catch(function(err) {
-                console.warn('[monitoring] fetchVolume error:', err);
-                label.textContent = '—';
-            });
-    }
-
-    // Phase 2 (2026-10-30) : set le volume ALSA
-    // Lot 2026.12.28-A : délai d'attente maîtrisé + messages explicites —
-    // fini le « NetworkError when attempting to fetch resource » brut.
-    window._setMonitoringVolume = function(volume) {
-        var slider = document.getElementById('monitoring_volume_slider');
-        var label = document.getElementById('monitoring_volume_label');
-        var hote = hostLabel(lastAssignment[currentStreamId] ?
-                             lastAssignment[currentStreamId].assigned_to : '');
-        if (label) label.textContent = volume + '%';
-        if (slider) slider.disabled = true;
-
-        fetchAvecTimeout('/api/monitoring/volume/' + currentStreamId, {
-            method: 'POST',
-            headers: {'Content-Type': 'application/json'},
-            body: JSON.stringify({ volume: parseInt(volume) })
-        }, 15000)
-            .then(function(r) { return r.json(); })
-            .then(function(data) {
-                if (slider) slider.disabled = false;
-                if (data.status === 'ok') {
-                    if (label) label.textContent = data.volume + '%';
-                } else {
-                    monitoringMessage('⚠ ' + (data.message || 'Réglage du volume refusé.'), 'warning', 12000);
-                    fetchMonitoringVolume();
-                }
-            })
-            .catch(function(err) {
-                if (slider) slider.disabled = false;
-                monitoringMessage('⚠ ' + messageVolume(err, hote), 'danger', 12000);
-                fetchMonitoringVolume();
-            });
-    };
-
-    // ─────────────────────────────────────────────────────────────
-    // Lot 2026.12.28-A : bascule d'hôte RÉVISÉE.
-    // Retour exploitant : « cela met du temps donc pas simple d'identifier
-    // ce qui se déroule ». Désormais :
-    //   1. AVANT la bascule : les streams qui seront ARRÊTÉS sur l'hôte
-    //      cible (conflit carte son ALSA) sont pré-annoncés dans le confirm ;
-    //   2. PENDANT : barre de progression + étapes pré-annoncées + chrono
-    //      (les 3 SSH successifs peuvent prendre jusqu'à ~75 s) ;
-    //   3. APRÈS : résultat dans le bandeau du panneau (plus d'alert
-    //      bloquant) + bouton de réactivation en 1 clic du stream arrêté.
-    // ─────────────────────────────────────────────────────────────
-    var switchProgressTimer = null;
-
-    function afficherProgressionBascule(etapes) {
-        var box = document.getElementById('monitoring_switch_progress');
-        var steps = document.getElementById('monitoring_switch_steps');
-        if (!box || !steps) return;
-        box.style.display = '';
-        var debut = Date.now();
-        var numEtape = 0;
-        var avancement = function() {
-            var ecoule = Math.round((Date.now() - debut) / 1000);
-            var rendu = '';
-            for (var i = 0; i < etapes.length; i++) {
-                rendu += (i < numEtape ? '✓ ' : (i === numEtape ? '⏳ ' : '· ')) + etapes[i] + '<br>';
-            }
-            steps.innerHTML = 'Bascule en cours — ' + ecoule + ' s écoulées<br>' + rendu;
-        };
-        avancement();
-        switchProgressTimer = setInterval(function() {
-            // avancement indicatif : une étape toutes les ~10 s (3 SSH × 25 s max)
-            if (numEtape < etapes.length - 1 && Date.now() - debut > (numEtape + 1) * 10000) {
-                numEtape++;
-            }
-            avancement();
-        }, 1000);
-    }
-
-    function masquerProgressionBascule() {
-        if (switchProgressTimer) clearInterval(switchProgressTimer);
-        var box = document.getElementById('monitoring_switch_progress');
-        if (box) box.style.display = 'none';
-    }
-
-    function boutonReactiver(sid, hostCible) {
-        return ' <button type="button" class="btn btn-sm btn-outline-success py-0 px-2" ' +
-               'style="font-size:.85em;" ' +
-               'onclick="window._switchMonitoringStream(\'' + sid + '\', \'' + hostCible + '\')">' +
-               'Réactiver ' + sid + ' sur ' + hostLabel(hostCible) + '</button>';
-    }
-
-    function _switchMonitoring(streamId, newHost) {
-        if (!newHost || !streamId) return;
-
-        var sel = document.getElementById('monitoring_host_select');
-        var info = lastAssignment[streamId] || {};
-        var currentHost = info.assigned_to || (sel ? (sel.dataset.currentHost || '') : '');
-
-        if (newHost === currentHost) return;
-
-        // Streams qui seront ARRÊTÉS sur l'hôte cible (Option C : une seule
-        // station par machine — conflit carte son ALSA). Pré-annonce AVANT
-        // la bascule pour lever toute surprise (« stream12 est passé stopped »).
-        var arretes = [];
-        Object.keys(lastAssignment).forEach(function(sid) {
-            if (sid !== streamId && lastAssignment[sid].assigned_to === newHost) {
-                arretes.push(sid);
-            }
-        });
-
-        var avertissement = arretes.length
-            ? '\n\n⚠ ' + arretes.map(function(s) { return streamLabel(s); }).join(', ') +
-              (arretes.length > 1 ? ' seront ARRÊTÉS' : ' sera ARRÊTÉ') +
-              ' sur ' + hostLabel(newHost) + ' (une seule station par machine — carte son).'
-            : '';
-
-        // Lot 2026.12.27-A conservé : message adapté quand on ARRÊTE le stream
-        var actionTxt = newHost === 'stopped'
-            ? 'Le service actuel sera ARRÊTÉ (aucun redémarrage ailleurs).'
-            : 'Le service actuel sera arrêté et le nouveau sera démarré.\n' +
-              'L\'audio peut être coupé pendant quelques secondes.';
-
-        if (!confirm(
-            'Basculer le monitoring de ' + streamLabel(streamId) + '\n' +
-            'de ' + hostLabel(currentHost) + ' vers ' + hostLabel(newHost) + ' ?\n\n' +
-            actionTxt + avertissement
-        )) {
-            // Annulé : remettre le dropdown à la valeur courante
-            fetchMonitoringAssignment();
-            return;
-        }
-
-        // Étapes pré-annoncées (celles du backend, dans l'ordre)
-        var etapes = [];
-        if (currentHost && currentHost !== 'stopped') {
-            etapes.push('Arrêt du service sur ' + hostLabel(currentHost));
-        }
-        if (arretes.length) {
-            etapes.push('Arrêt de ' + arretes.join(', ') + ' sur ' + hostLabel(newHost) + ' (conflit carte son)');
-        }
-        if (newHost !== 'stopped') {
-            etapes.push('Démarrage du service sur ' + hostLabel(newHost) + ' (jusqu\u2019à 25 s si machine chargée)');
-        }
-        etapes.push('Mise à jour de l\u2019assignment (monitoring_assignment.json)');
-        afficherProgressionBascule(etapes);
-
-        // Désactiver le dropdown pendant la bascule
-        if (sel) sel.disabled = true;
-
-        fetchAvecTimeout('/api/monitoring/switch/' + streamId + '/' + newHost,
-                         { method: 'POST' }, 90000)
-            .then(function(r) { return r.json(); })
-            .then(function(data) {
-                if (sel) sel.disabled = false;
-                masquerProgressionBascule();
-                if (data.status === 'success' || (data.status === 'ok' && data.changed === false)) {
-                    var html = '✓ ' + (data.message || 'Bascule effectuée.') +
-                               '<br><small>Les informations ci-dessous concernent désormais ' +
-                               streamLabel(streamId) + '.</small>';
-                    // Proposition de réactivation des streams arrêtés (le
-                    // stream stoppé repart sur l'AUTRE machine, celle qui
-                    // vient d'être libérée)
-                    (data.stopped_streams || []).forEach(function(sid) {
-                        var infoAutre = lastAssignment[sid] || {};
-                        var autre = infoAutre.assigned_to === 'dell' ? 'k53sc' : 'dell';
-                        html += '<br>' + boutonReactiver(sid, autre);
-                    });
-                    monitoringMessage(html, 'success', 0);
-                    // Re-fetch toutes les données depuis le nouveau host
-                    fetchPlayerStatus();
-                    fetchPlayerJournal();
-                    fetchArchivesList();
-                    fetchFluxStatus();
-                    fetchMonitoringAssignment();
-                    fetchMonitoringVolume();
-                    fetchMonitoringOverview();
-                } else {
-                    monitoringMessage('⚠ ' + (data.message || 'Échec de la bascule'), 'danger', 0);
-                    fetchMonitoringAssignment();
-                    fetchMonitoringOverview();
-                }
-            })
-            .catch(function(err) {
-                if (sel) sel.disabled = false;
-                masquerProgressionBascule();
-                monitoringMessage('⚠ Bascule interrompue : ' +
-                                 (err && err.message ? err.message : 'erreur réseau') +
-                                 '. Vérifiez l\u2019état des stations ci-dessus puis réessayez.', 'danger', 0);
-                fetchMonitoringAssignment();
-                fetchMonitoringOverview();
-            });
-    }
-
-    // Handler du dropdown « Monitoring par » (stream affiché)
-    window._switchMonitoringHost = function(newHost) {
-        _switchMonitoring(currentStreamId, newHost);
-    };
-
-    // Lot 2026.12.28-A : bascule d'un stream précis (bouton de réactivation)
-    window._switchMonitoringStream = function(streamId, newHost) {
-        _switchMonitoring(streamId, newHost);
-    };
-
-    // INITIALISATION DU PONT
+    // INITIALISATION
     // ════════════════════════════════════
-    setInterval(fetchPlayerStatus, 15000);
-    setInterval(fetchFluxStatus, 10000);
-    // Lot 2026.12.28-A : état des 2 stations (onglets) toutes les 20 s
-    setInterval(fetchMonitoringOverview, 20000);
 
-    // Lot 2026.12.28-A : restaurer l'onglet mémorisé dans l'URL (#stream6)
+    // Station des Détails mémorisée dans l'URL (#stream6), conservée au
+    // rechargement — héritage 28-A, désormais sans effet sur les commandes.
     var hashInitial = (location.hash || '').replace('#', '');
     if (hashInitial === 'stream6' || hashInitial === 'stream12') {
-        var onglet = document.querySelector('#player_streams_tabs a[data-stream="' + hashInitial + '"]');
-        if (onglet) {
-            document.querySelectorAll('#player_streams_tabs a').forEach(function(t) {
-                t.classList.remove('active');
-            });
-            onglet.classList.add('active');
-            currentStreamId = hashInitial;
-        }
+        currentStreamId = hashInitial;
     }
 
-    fetchPlayerStatus();
+    // Reprise d'une bascule lancée avant un rechargement de page
+    try {
+        var jobSauve = JSON.parse(sessionStorage.getItem('airvs_bascule') || 'null');
+        if (jobSauve && jobSauve.id && STREAM_IDS.indexOf(jobSauve.sid) >= 0) {
+            demarrerSuiviBascule(jobSauve.sid, jobSauve.id);
+        }
+    } catch (e) { /* sessionStorage indisponible — tant pis */ }
+
+    fetchAssignment();
+    fetchOverview();
+    fetchFluxConfig();
+    STREAM_IDS.forEach(chargerVolume);
     fetchPlayerJournal();
     fetchArchivesList();
     fetchFluxStatus();
-    fetchFluxConfig();
-    fetchMonitoringAssignment();
-    fetchMonitoringVolume();
-    fetchMonitoringOverview();
+    renderDetailsLine();
 
+    // Les 2 cartes vivent en continu (overview) ; le flux actif (zone
+    // Détails) reste rafraîchi comme avant.
+    setInterval(fetchOverview, 15000);
+    setInterval(fetchFluxStatus, 10000);
 })();
-- 
2.47.3

FIN_EMBARQUE_0001
cat > "$TMP/0002.patch" <<'FIN_EMBARQUE_0002'
From 773ac9a0b449fc652f409ac1f7fc06358d5242aa Mon Sep 17 00:00:00 2001
From: Z <z@container>
Date: Sun, 27 Dec 2026 17:48:41 +0000
Subject: [PATCH 2/2] docs(cr): CR remplace - lot 2026.12.29-A carte par
 station

---
 comptes_rendus/CR_COURANT.md | 319 ++++++++++++++++++-----------------
 1 file changed, 166 insertions(+), 153 deletions(-)

diff --git a/comptes_rendus/CR_COURANT.md b/comptes_rendus/CR_COURANT.md
index 9672fbe..4585b72 100644
--- a/comptes_rendus/CR_COURANT.md
+++ b/comptes_rendus/CR_COURANT.md
@@ -2,159 +2,172 @@
 
 > Fichier roulant : remplacé à chaque étape importante (jamais empilé).
 > Historique complet : `git log -p -- comptes_rendus/CR_COURANT.md`.
-> **Mis à jour : 28/12/2026 — lot « 2026.12.28-A » (monitoring antenne :
-> visibilité des onglets de station, bascule d'hôte robuste, volume en
-> 1 SSH, overview temps réel) — livré par INSTALLATEUR AUTOCONTENU, en
-> attente d'application** · base : lot 2026.12.27-A APPLIQUÉ en local
-> (non poussé — origin/main est à a29d150, lot 26-A) · les commits 27-A
-> et 28-A partiront ENSEMBLE au push · Rédaction : session agent IA du
-> 28/12.
-
-## Dernière étape — Lot 2026.12.28-A : le panneau Monitoring antenne répond aux 4 retours d'exploitation
-
-### 0. Origine (28/12)
-
-Recette du lot 27-A (résilience SSH monitoring) par l'exploitant :
-quatre retours, après la reprise manuelle du monitoring du 27/12
-(réécriture de `monitoring_assignment.json` : stream12 sur dell,
-stream6 sur k53sc) :
-
-1. **« ⚠ Stream arrêté (assignment « stopped ») — réactivez-le via le
-   sélecteur d'hôte du panneau monitoring »** (message 27-A, validé)
-   pour la station 6 basculée sur .30 : la réactivation par le
-   sélecteur est LENTE et sans retour — « pas simple d'identifier ce
-   qui se déroule ».
-2. **« Échec démarrage sur dell : Timeout SSH (10s) —
-   sebastien@192.168.1.30 ne repond pas assez vite (machine chargée ?) »**
-   alors que le monitoring FINIT par se lancer : faux échec —
-   l'implémentation 27-A n'a pas touché la route de bascule
-   (`api_monitoring_switch` reste à 10 s, sans relecture d'état), et
-   le rollback redémarrait alors l'ancien service en double.
-3. **« Erreur réseau volume : NetworkError when attempting to fetch
-   resource »** : la lecture du volume faisait jusqu'à 4 SSH de 10 s
-   (détection Master/Speaker/PCM + lecture) = jusqu'à 40 s de réponse
-   — le navigateur coupait la requête.
-4. **Visibilité des 2 onglets de station** : impossible de savoir
-   lequel est actif et lequel affiche ses informations en dessous.
-
-### 1. Contenu livré — 2 commits (1 feat + 1 docs(cr), protocole §4)
+> **Mis à jour : 28/12/2026 (soir) — lot « 2026.12.29-A » (monitoring
+> antenne : une carte par station + bascule asynchrone à étapes réelles)
+> — livré par INSTALLATEUR AUTOCONTENU, en attente d'application** ·
+> base : le lot 2026.12.28-A appliqué en local (4 commits 27-A + 28-A
+> non poussés au-dessus d'origin/main a29d150) · Rédaction : session
+> agent IA du 28/12 au soir.
+
+## Dernière étape — Lot 2026.12.29-A : « revois l'ensemble des outils de monitoring »
+
+### 0. Origine (retour exploitant du 28/12 au soir, après recette du 28-A)
+
+« **RETOURS PEU CLAIRS ET PEU ERGONOMIQUES, REVOIS L'ENSEMBLE DES OUTILS
+DE MONITORING.** » Le lot 28-A avait corrigé le fond (timeout SSH 25 s +
+garde is-active, volume en 1 SSH, overview) mais l'exploitant reste
+insatisfait de la FORME :
+
+1. **Onglets de station toujours ambigus** : malgré les points d'état,
+   le bandeau « Affiché » et l'onglet mémorisé, il faut réfléchir pour
+   savoir quelle station est affichée, et les boutons
+   Démarrer/Arrêter/Relancer — placés en tête de carte, donc d'apparence
+   « globale » — agissent en réalité sur l'onglet sélectionné.
+2. **Bascule toujours opaque** : la barre de progression du 28-A est
+   FICTIVE (étapes déduites d'un chrono, pas de la réalité) et le fetch
+   unique peut tenir ~90 s sans nouvelle réelle de ce qui se déroule.
+3. **Messages avec jargon** : « assignment « stopped » », « sélecteur
+   d'hôte », « stream » — du vocabulaire interne, pas de français clair.
+4. **Timeouts toujours trop courts sur dell chargée** : 25 s ne
+   suffisent pas toujours alors que l'opération finit par réussir.
+
+### 1. Décision de conception : UNE CARTE PAR STATION
+
+- Les onglets disparaissent : chaque station est une **carte toujours
+  visible**, qui porte SON état (liseré coloré + puce texte EN LECTURE /
+  À L'ARRÊT / SERVICE ARRÊTÉ / INJOIGNABLE / BASCULE…), SA machine, SON
+  titre en cours, SON volume et SES boutons. **Impossible de se demander
+  quelle station est active ou sur laquelle on agit** : chaque bouton
+  vit dans sa carte.
+- La zone « Détails » (journal, spectre, flux, archives) garde une
+  entête EXPLICITE : « Journal, spectre, flux et archives affichés
+  pour : Station 6 · machine : K53SC .37 · en lecture » + 2 boutons
+  Station 7 / Station 6 qui ne pilotent RIEN d'autre que cette
+  sélection — plus AUCUNE commande ne dépend de la sélection.
+- Station arrêtée : la carte dit « À l'arrêt — choisissez une machine
+  puis Basculer » ; le menu Machine (DELL .30 / K53SC .37 / ⛔ Arrêtée)
+  remplace le « sélecteur d'hôte » ; la réactivation = choisir + un
+  clic. Le bouton ▶ Démarrer sur une station sans machine répond par
+  une consigne au lieu d'un message d'erreur SSH.
+
+### 2. Contenu livré — 2 commits (1 feat + 1 docs(cr), protocole §4)
 
 | Fichier | Nature |
 |---|---|
-| `airvs_dashboard_v2/blueprints/player.py` | `PLAYER_BP_VERSION = "2026.12.28-A"` (marqueur de base pour le lot suivant) ; `SSH_SYSTEMCTL_TIMEOUT = 25` : start/stop/restart/switch/relancer_flux passent par le helper `_systemctl_ssh` ; **garde anti-faux-échec** : sur timeout au start, RELECTURE `is-active` — service actif => succès assumé et AUCUN rollback (le piège du 28/12) ; rollback seulement sur échec réel, avec message complet « Échec démarrage sur DELL .30 (sebastien@192.168.1.30) : … » ; **volume ALSA en 1 SEULE commande SSH** (lecture « Master\|45% » et réglage, clamp 0-100 conservé) ; **NOUVELLE route `/api/monitoring/overview`** : état des 2 streams + assignment en un appel (1 SSH `is-active` par stream non stoppé, timeout lecture) ; `_host_label` (DELL .30 / K53SC .37 / Arrêté). Tout le lot 27-A est conservé (journal 30 s, garde stopped, message actionnable) |
-| `airvs_dashboard_v2/index.html` | onglets de station : **point d'état temps réel** (vert actif / jaune arrêté / rouge injoignable / gris inconnu) + **badge hôte dans chaque onglet** ; **bandeau « Affiché »** (station + hôte + état) sous les onglets ; **zone de progression de bascule** (barre animée + étapes + chrono) ; **zone de messages** (remplace les alert bloquants) ; cache-buster `pont-player.js?v=3` (le ?v=2 était pris par le 27-A) |
-| `airvs_dashboard_v2/static/css/style.css` | `.player-tab-dot` + 4 états ; onglet sélectionné souligné bleu franc (inset 3 px #0d6efd) |
-| `airvs_dashboard_v2/static/js/modules/pont-player.js` | `MONITORING_UI_VERSION = "2026.12.28-A"` ; polling **overview toutes les 20 s** (les 2 onglets vivent en continu) ; onglet mémorisé dans l'URL (`#stream6`) et restauré au chargement ; état « stopped » EXPLICITE dans la carte statut (« Monitoring arrêté — choisissez un hôte pour réactiver »), détection par préfixe ; bascule : **pré-annonce des streams qui seront arrêtés** (conflit carte son ALSA) AVANT le confirm, progression étape par étape + chrono PENDANT, résultat en bandeau + **bouton « Réactiver stream12 sur K53SC .37 » en 1 clic** APRÈS ; volume : `fetchAvecTimeout` (AbortController 15 s) + messages explicites (« machine chargée ? réessayez ») — fin des NetworkError nus ; l'option « ⛔ Arrêté (aucun hôte) » et les rafraîchissements décalés du 27-A sont CONSERVÉS |
-
-`utils.py` n'est PAS retouché : le lot 27-A y a déjà mis les timeouts
-paramétrables + ConnectTimeout — le 28-A vérifie leur présence
-(non-régression testée M2).
-
-### 2. Pourquoi ça marchera (mécanique)
-
-- Le faux échec du 28/12 disparaît : `systemctl start` dans la bascule
-  dispose de 25 s (au lieu de 10) ; s'il expire quand même, `is-active`
-  tranche — le service démarre réellement => la bascule est un succès
-  et l'ancien service n'est PAS relancé en double sur l'hôte libéré.
-- La réactivation d'un stream « stopped » (retour n° 1) devient lisible :
-  l'onglet de la station montre en continu son état ET son hôte
-  (badge + point coloré) ; la carte statut dit « Monitoring arrêté » ;
-  la bascule affiche ses étapes et son chrono, et propose la
-  réactivation de l'autre station en 1 clic.
-- Le bandeau « Affiché » lève l'ambiguïté entre l'onglet sélectionné
-  et les infos en dessous (retour n° 4).
-- Le NetworkError du volume (retour n° 3) disparaît à la racine : la
-  lecture ET le réglage tiennent en 1 SSH de 10 s (réponse < ~11 s au
-  lieu de 40 s), et côté navigateur le fetch est borné à 15 s avec un
-  message explicite en cas de dépassement.
-
-### 3. Tests hors-ligne — 70/70 PASS (rejoués sur témoin)
-
-`test_lot_20261228a.py` (embarqué dans l'installateur) : M1 marqueurs
-de version (JS + PLAYER_BP_VERSION 28-A + ?v=3) · M2 base 27-A
-conservée dans utils.py (timeouts paramétrables, ConnectTimeout ×2,
-message « machine chargee ») · M3 `_systemctl_ssh` (timeout 25 + garde
-is-active ; stop exclu de la garde) · M4 `api_monitoring_switch`
-COMPORTEMENTAL : bascule avec start lent => SUCCÈS sans rollback ni
-double démarrage ; échec réel => rollback 1 fois sur l'ancien hôte +
-assignment intact + message complet · M5 volume : lecture et réglage
-en 1 SSH, parse « Master\|45% », clamp 150→100 · M6
-`/api/monitoring/overview` : 2 stations actives en 1 appel, stopped
-sans SSH, machine injoignable => erreur=ssh · M7 index.html (ids
-onglets, bandeau, progression, messages, badges conservés) · M8
-style.css · M9 pont-player.js (polling 20 s, hash, stopped explicite
-par préfixe, AbortController, réactivation 1 clic, pré-annonce carte
-son, fin des alert nus, option ⛔ et délais décalés 27-A conservés) ·
-M10 non-régression (routes, assignment.json intact, journal 30 s,
-garde stopped, CR).
-
-### 4. Livraison — installateur autocontenu (protocole §5)
-
-- **`installe_lot_20261228A.sh`** : UN fichier contenant les 2 patchs
-  git + la recette 70 tests ; `bash installe_lot_20261228A.sh` fait
-  tout (contrôle md5 interne, nettoyage d'une session git am
-  interrompue le cas échéant, contrôle de base sur PLAYER_BP_VERSION,
-  git am des 2 commits — LOCAUX, rien n'est poussé —, recette depuis
-  la racine de la repo). Ré-exécutable sans risque (2ᵉ passage : lot
-  détecté, recette seule). md5 publié dans le chat.
-- Prérequis : lot 2026.12.27-A appliqué (PLAYER_BP_VERSION
-  « 2026.12.27-A » détecté — le contrôleur refuse sinon). Annulation
-  du lot seul : `git reset --hard HEAD~2` (les 2 commits 27-A restent).
-
-### 5. Déploiement et recette (protocole §1/§2)
+| `airvs_dashboard_v2/blueprints/player.py` | `PLAYER_BP_VERSION 29-A` ; `SSH_SYSTEMCTL_TIMEOUT = 40` (dell chargée) + `SSH_OVERVIEW_TIMEOUT = 15` ; **bascule ASYNCHRONE** : `POST /api/monitoring/switch/<sid>/<host>` rend la main immédiatement (202 + `job_id`), un thread exécute la mécanique 28-A (Option C stop-and-replace, garde is-active, rollback uniquement sur échec réel) **étape par étape** ; NOUVELLE route `GET /api/monitoring/switch_job/<job_id>` (états + durées réelles + chrono) ; registre de jobs en mémoire (verrou, purge des jobs finis > 30 min, UNE bascule à la fois — 409 sinon) ; **overview ENRICHI** : titre en cours + `depuis` + `sub_state` par station, toujours 1 SSH par station (systemctl show + journalctl combinés) ; messages en français clair sur start/stop/restart/relancer_flux d'une station arrêtée ; `_ssh_stream` : fini « assignment « stopped » » |
+| `airvs_dashboard_v2/index.html` | **onglets supprimés** (avec points/bandeau/progression/messages globaux du 28-A) ; 2 cartes de station complètes (ids `stcard-<sid>`, `stchip-<sid>`, `sthost-<sid>`, `sttitre-<sid>`, sélecteur Machine + `⇄ Basculer`, volume + `↻`, 4 boutons, stepper `ststeps-<sid>`, message `stmsg-<sid>`) ; badge de synthèse `X/2 stations en diffusion` en tête ; entête Détails (2 boutons + ligne explicite) ; carte statut globale supprimée (doublon des cartes) ; export « Flux actif .m3u » suit la station des Détails ; cache-buster `pont-player.js?v=4` |
+| `airvs_dashboard_v2/static/css/style.css` | `.station-card` + 5 états (liseré coloré gauche + pastille), `.stchip` (puces texte), `.st-switch` / `.st-stepper` (vraies étapes : ✓ / ⏳ pulsé / ✗ / ·, durées), `.monitoring-details-head` ; styles d'onglets 28-A supprimés |
+| `airvs_dashboard_v2/static/js/modules/pont-player.js` | `MONITORING_UI_VERSION 29-A` ; rendu des 2 cartes depuis l'overview (polling 15 s, garde anti-recouvrement) ; bascule : POST → job → **polling 1,5 s des VRAIES étapes** (durée réelle par étape + chrono global), reprise après rechargement de page (sessionStorage `airvs_bascule`), stations arrêtées par la bascule reçoivent la machine libérée PRÉSÉLECTIONNÉE (réactivation en 1 clic) ; actions service par carte (boutons grisés selon l'état, « Commande envoyée — vérification… ») ; volume par station silencieux en cas de machine lente (↻ pour relire) ; fetch bornés partout (AbortController) ; plus AUCUNE fonction `window.*` ; plus aucune référence aux anciens onglets |
+
+### 3. Pourquoi ça répond au retour (mécanique)
+
+- « Peu clair » → l'état de chaque station est écrit EN MOTS dans sa
+  carte, rafraîchi toutes les 15 s ; la synthèse X/2 est en tête de
+  panneau ; la zone Détails nomme la station qu'elle affiche.
+- « Peu ergonomique » → plus d'onglets du tout, plus de boutons globaux
+  à portée ambiguë, plus de dropdown « Monitoring par » : les commandes
+  sont physiquement DANS la carte qu'elles concernent.
+- « Bascule opaque » → le serveur exécute la bascule en tâche de fond
+  et publie ses étapes réelles ; l'UI affiche ✓/⏳/· avec la durée
+  réelle de chaque étape ; un rechargement de page ne perd pas le fil
+  (reprise via sessionStorage). Le navigateur n'attend plus 90 s un
+  fetch unique.
+- « Timeout 10 s / 25 s insuffisant » → 40 s, SANS inconvénient
+  d'attente puisque la bascule est asynchrone et affichée en direct ;
+  la garde is-active du 28-A est conservée (un timeout qui finit actif
+  reste un succès, pas de rollback en double).
+
+### 4. Tests hors-ligne — 132/132 PASS
+
+`test_lot_20261229a.py` (embarqué dans l'installateur) : M1 marqueurs
+(29-A, timeout 40, ?v=4) · M2 base 27-A/28-A (utils.py intact, garde
+is-active, stop exclu de la garde) · M3 cycle de vie des jobs (étapes,
+durées, rollback dynamique, GC 30 min) · M4 étapes annoncées (conflit
+carte son, stop, réactivation sans arrêt fantôme) · M5 `_tache_bascule`
+COMPORTEMENTAL : bascule OK, conflit (Station 6 stoppée + annoncée),
+échec réel → rollback affiché + affectation intacte, timeout finissant
+actif → SUCCÈS, passage à l'arrêt sans démarrage · M6 route ASYNCHRONE
+(202 + job_id, 409 si bascule en cours, 404 machine inconnue, no-op)
+· M7 route switch_job (snapshot, 404) · M8 overview enrichi (titre +
+depuis + sub_state, 1 SSH/station, erreur ssh, stopped sans SSH) ·
+M9 index.html (16 ids présents, 8 anciens supprimés, div équilibrés) ·
+M10 CSS · M11 JS (14 marqueurs, plus de window.*, plus d'onglets) ·
+M12 non-régression (16 routes, assignment.json intact, worker intact,
+CR remplacé).
+
+### 5. Livraison — installateur autocontenu (protocole §5)
+
+- **`installe_lot_20261229A.sh`** : UN fichier contenant les 2 patchs
+  git + la recette (132 tests) ; contrôle md5 interne, nettoyage d'une
+  session `git am` interrompue, contrôle de base (`PLAYER_BP_VERSION
+  2026.12.28-A` requis — le lot 28-A appliqué), `git am` des 2 commits
+  (LOCAUX, rien n'est poussé), recette depuis la racine. Ré-exécutable
+  sans risque (2ᵉ passage : lot détecté, recette seule). md5 publié
+  dans le chat. Annulation du lot seul : `git reset --hard HEAD~2`.
+- Prérequis : lot 2026.12.28-A APPLIQUÉ (PLAYER_BP_VERSION 28-A détecté
+  — les 4 commits 27-A+28-A au-dessus d'origin/main a29d150).
+
+### 6. Déploiement et recette (protocole §1/§2)
 
 1. Worker .17 : NON modifié par ce lot — aucun redémarrage requis.
 2. `airvs_dashboard_v2/deploy_dashboard_vers_windows.sh` + relance
-   Flask sur .39 (player.py, index.html, pont-player.js?v=3,
-   style.css — utils.py est inchangé par le lot mais le déploiement
-   le recopie à l'identique).
-3. Recette navigateur (Ctrl+Shift+R) : onglets monitoring — chaque
-   station montre un point d'état + son hôte ; bandeau « Affiché »
-   cohérent avec l'onglet cliqué ; l'URL porte #stream6 après clic,
-   conservée au rechargement. Bascule stream6 → DELL .30 : le confirm
-   pré-annonce l'arrêt de stream12 ; barre de progression + étapes ;
-   à la fin, bandeau + bouton « Réactiver stream12 sur K53SC .37 » → 1
-   clic re-bascule. Le slider volume répond en ~1 s (1 SSH) et ne
-   produit plus de NetworkError ; en cas de machine chargée, message
-   explicite. Sur une station « stopped » : carte statut jaune
-   « Monitoring arrêté » + consigne de réactivation.
-4. Push unique après recette OK (`git push origin main`) : les 4
-   commits locaux (27-A feat+docs et 28-A feat+docs) partent
-   ENSEMBLE.
-
-### 6. Points de vigilance
-
-1. `monitoring_assignment.json` n'est PAS modifié par le lot (le
-   fichier de prod garde l'état réel écrit le 27/12 à la main) — la
-   recette vérifie sa structure intacte.
-2. `/api/monitoring/overview` fait 2 SSH `is-active` toutes les 20 s
-   (un par stream non stoppé) : négligeable devant le polling existant
-   (statut 15 s + flux 10 s), et le stream « stopped » ne déclenche
-   AUCUN SSH.
-3. La garde is-active s'applique uniquement à start/restart : un STOP
-   lent reste un échec retourné tel quel (systemctl finit de toute
-   façon sa file — pas de double arrêt possible).
-4. Les navigateurs doivent accepter AbortController (Firefox 57+) —
-   déjà requis par le reste du dashboard (Bootstrap 5.2+).
-5. `categories_radiodj.json` : modification locale non commitée
-   (dossier 22/12) — toujours hors périmètre, aucun patch du lot ne
-   la touche.
+   Flask sur .39 (player.py, index.html, pont-player.js?v=4,
+   style.css).
+3. Recette navigateur (Ctrl+Shift+R), panneau Monitoring antenne :
+   a. **Plus d'onglets** : Station 7 et Station 6 sont DEUX cartes
+      côte à côte ; chacune affiche son état en mots + sa machine +
+      son titre ; le badge de tête dit « X/2 stations en diffusion » ;
+   b. cliquer « 🔎 Détails » d'une carte : l'entête de la zone du bas
+      nomme la station (journal, spectre, flux, archives) ; les
+      boutons Démarrer/Arrêter/Relancer des cartes ne changent PAS de
+      cible ;
+   c. bascule Station 6 → DELL .30 : le confirm pré-annonce l'arrêt de
+      Station 7 (carte son) ; les VRAIES étapes défilent DANS la carte
+      avec leur durée réelle ; pendant ce temps le panneau reste
+      utilisable ; à la fin, la carte de Station 7 annonce l'arrêt avec
+      la machine libérée présélectionnée — 1 clic la relance ;
+   d. station arrêtée : carte jaune « À L'ARRÊT » + consigne ; ▶
+      Démarrer sur une station sans machine répond par la consigne
+      (pas d'erreur SSH) ;
+   e. volume : par station, ~1 s, silencieux si machine lente (↻) ;
+   f. recharger la page pendant une bascule : le suivi REPART (les
+      étapes s'affichent à nouveau dans la carte).
+4. Push unique après recette OK (`git push origin main`) — partent
+   ensemble les 6 commits locaux (27-A, 28-A, 29-A feat+docs).
+
+### 7. Points de vigilance
+
+1. `monitoring_assignment.json` n'est PAS modifié par le lot (l'état
+   réel écrit le 27/12 à la main reste tel quel) — la recette vérifie
+   sa structure intacte.
+2. Le registre de jobs vit en MÉMOIRE Flask : un redémarrage de Flask
+   pendant une bascule perd le suivi (l'UI le détecte et repart sur
+   l'état réel via overview). Pas de fichier, pas de base — voulu.
+3. `SSH_SYSTEMCTL_TIMEOUT = 40` : un Démarrer/Arrêter direct peut
+   maintenant prendre jusqu'à ~41 s à s'afficher — compensé par le
+   message « Commande envoyée — vérification… » dans la carte.
+4. L'overview fait 2 SSH (1 par station non stoppée) toutes les 15 s :
+   remplacer le polling de statut 15 s + overview 20 s du 28-A par UN
+   seul cycle 15 s — charge SSH équivalente ou moindre.
+5. Le pool `airvs_mirror` et les autres onglets du dashboard ne sont
+   pas touchés (périmètre : carte « Monitoring antenne » uniquement).
 
 ## Contexte antérieur (clos — détail dans `git log`)
 
-- **Lot 2026.12.27-A (résilience SSH monitoring player)** : appliqué
-  en local (base du présent lot), NON POUSSÉ — recette exploitation
-  en cours → les retours du 28/12 ci-dessus en découlent ; pousse
-  avec le présent lot.
-- **Lot 2026.12.26-A (ergonomie de la grille)** + lot 2026.12.25-B :
-  POUSSÉS (origin/main a29d150) — recette exploitation OK.
-- Lot 22/12-A + hotfix 22/12-B (onglet Séquences) : POUSSÉS le 25/12.
+- **Lot 2026.12.28-A** (onglets temps réel + bascule robuste + volume
+  1 SSH) : APPLIQUÉ le 27/12 au soir, recette exploitant MITIGÉE —
+  le fond fonctionne (plus de faux échec SSH, plus de NetworkError
+  volume) mais la forme reste insuffisante → à l'origine du présent
+  lot. À pousser ENSEMBLE avec le présent lot après recette.
+- Lot 2026.12.27-A (résilience SSH : ConnectTimeout, timeout
+  paramétrable) : appliqué — inchangé par le présent lot.
+- Lots 2026.12.25-B + 26-A, lot 22/12-A + hotfix 22/12-B : POUSSÉS
+  (origin/main a29d150).
 - Incident livraison 25-26/12 : clos par la norme installateur
-  autocontenu (§5 amendé) — installateurs 25-B, 26-A puis 27-A
-  exécutés avec succès.
-- 27/12 : reprise manuelle du monitoring par l'exploitant
-  (monitoring_assignment.json réécrit — stream12 sur dell, stream6
-  sur k53sc ; player relancé).
+  autocontenu (§5) — installateurs 25-B, 26-A, 27-A, 28-A exécutés
+  avec succès.
+- 27/12 : reprise manuelle du monitoring (monitoring_assignment.json
+  réécrit — stream12 sur dell, stream6 sur k53sc ; player relancé).
 - Lots 2026.12.10-A/B/C, 2026.12.17-A : clos, poussés. Diagnostic FLAC
   : en attente exploitant. 21.4-a auto-purge : observation active.
   Vigilance clé API worker ~ligne 211 : lot dédié.
@@ -162,13 +175,13 @@ garde stopped, CR).
 ## État Phase 21
 
 - 21.1 FAIT · 21.3 FAIT · 21.2 CLOS · **21.4-a OBSERVATION ACTIVE** ;
-  lots 11.30, 12.10, 12.17, 22/12, 25-B, 26-A : clos/poussés ; **lot
-  27-A appliqué (non poussé) · lot 2026.12.28-A LIVRÉ (installateur)
-  — application, déploiement, recette puis push unique des 4 commits
-  EN ATTENTE** ; 21.5 mis de côté ; reste 21.6 (~2-3 j) ; 21.7 P3/P4.
-- **Prochaines étapes** : (1) `bash installe_lot_20261228A.sh` →
-  déploiement §5 → recette → push unique ; (2) diagnostic FLAC → lot D
-  éventuel ; (3) promotion nocturne, enquête crons/backup AzuraCast #2,
-  orphelin « GINETTE KOLINKA », /tmp 50478 ; (4) runs 21.4-a puis
-  bascule execution ; (5) décision clé API worker ; (6) jumeaux
-  AzuraCast 27418 (21.5) ; (7) 21.7 P3, annexe A, P4 ; (8) 21.6.
+  lots 11.30, 12.10, 12.17, 22/12, 25-B, 26-A, 27-A, 28-A : clos ;
+  **lot 2026.12.29-A LIVRÉ (installateur) — application, déploiement,
+  recette puis push EN ATTENTE** ; 21.5 mis de côté ; reste 21.6
+  (~2-3 j) ; 21.7 P3/P4.
+- **Prochaines étapes** : (1) `bash installe_lot_20261229A.sh` →
+  déploiement §6 → recette → push unique (6 commits) ; (2) diagnostic
+  FLAC → lot D éventuel ; (3) promotion nocturne, enquête crons/backup
+  AzuraCast #2, orphelin « GINETTE KOLINKA », /tmp 50478 ; (4) runs
+  21.4-a puis bascule execution ; (5) décision clé API worker ; (6)
+  jumeaux AzuraCast 27418 (21.5) ; (7) 21.7 P3, annexe A, P4 ; (8) 21.6.
-- 
2.47.3

FIN_EMBARQUE_0002
cat > "$TMP/test_lot_20261229a.py" <<'FIN_EMBARQUE_TEST'
#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Recette — lot 2026.12.29-A (monitoring : une carte par station + bascule
asynchrone avec étapes réelles + overview enrichi + messages en français clair).

À lancer depuis la RACINE de la repo, APRÈS git am des patchs du lot :
    bash installe_lot_20261229A.sh  (la recette y est embarquée)

Aucun réseau, aucun SSH réel, aucune base : les fonctions de player.py
sont extraites par TEXTE (pattern des lots 26-A/28-A) et exécutées dans
un espace instrumenté (_ssh_generic factice piloté par scénarios, thread
de bascule exécuté de manière synchrone).

Couvre le retour exploitant du 28/12 au soir : « RETOURS PEU CLAIRS ET
PEU ERGONOMIQUES, REVOIS L'ENSEMBLE DES OUTILS DE MONITORING » :
  M1   : marqueurs de version (player.py 29-A, JS 29-A, ?v=4, timeout 40)
  M2   : base 27-A/28-A conservée (utils.py intact, garde is-active)
  M3   : jobs de bascule — cycle de vie (étapes, durées, purge 30 min)
  M4   : _plan_bascule — étapes annoncées (conflit carte son, stop, stop→host)
  M5   : _tache_bascule — bascule OK / conflit / échec réel + rollback /
         timeout qui finit actif (garde 28-A) / passage à « stopped »
  M6   : api_monitoring_switch ASYNCHRONE (202 + job_id, 409 si déjà
         en cours, 404 machine inconnue, no-op si déjà en place)
  M7   : api_monitoring_switch_job — snapshot des VRAIES étapes
  M8   : /api/monitoring/overview ENRICHI (titre + depuis + sub_state,
         1 SSH par station, erreur ssh propre)
  M9   : index.html — cartes de station, zone Détails, plus d'onglets
  M10  : style.css — .station-card/.stchip/.st-stepper
  M11  : pont-player.js — cartes, polling overview, suivi de job,
         volume par station, plus de jargon
  M12  : non-régression (routes, assignment.json intact, worker intact,
         CR remplacé)
"""

import ast
import json
import subprocess as _sp_reel
import sys
import time
from pathlib import Path

ICI = Path(__file__).resolve().parent

_ERREURS = []
_TOTAL = [0]


def verif(condition, etiquette, detail):
    _TOTAL[0] += 1
    print(("PASS  " if condition else "FAIL  ") + etiquette + " — " + detail)
    if not condition:
        _ERREURS.append(etiquette)


def _trouver_repo():
    candidats = [Path.cwd()] + [ICI] + list(ICI.parents)
    for base in candidats:
        if (base / "airvs_dashboard_v2" / "blueprints" / "player.py").is_file() \
                and (base / "airvs_worker").is_dir():
            return base
    raise SystemExit("repo introuvable — lancer la recette depuis la racine "
                     "(airvs_dashboard_v2/ et airvs_worker/ attendus à côté).")


REPO = _trouver_repo()
PLY = (REPO / "airvs_dashboard_v2" / "blueprints" / "player.py").read_text(encoding="utf-8")
UTL = (REPO / "airvs_dashboard_v2" / "utils.py").read_text(encoding="utf-8")
JS = (REPO / "airvs_dashboard_v2" / "static" / "js" / "modules" / "pont-player.js").read_text(encoding="utf-8")
HTML = (REPO / "airvs_dashboard_v2" / "index.html").read_text(encoding="utf-8")
CSS = (REPO / "airvs_dashboard_v2" / "static" / "css" / "style.css").read_text(encoding="utf-8")
CR = (REPO / "comptes_rendus" / "CR_COURANT.md").read_text(encoding="utf-8")


def _extraire_def(source, nom):
    """Fonction réelle extraite par TEXTE (coupe au 1er retour colonne 0)."""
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


class SSHScenario:
    """Mock de _ssh_generic : règles motif->réponses (files) + journal."""

    def __init__(self, regles=None):
        self.appels = []            # (user, host, commande, timeout)
        self.regles = regles or {}

    def __call__(self, user, host, commande, timeout=10):
        self.appels.append((user, host, commande, timeout))
        for motif, reponses in self.regles.items():
            if motif in commande:
                return reponses.pop(0) if reponses else (0, "", "")
        return (0, "", "")

    def commandes(self, motif=""):
        return [a[2] for a in self.appels if motif in a[2]]

    def timeouts(self):
        return {a[2]: a[3] for a in self.appels}


# Constantes de config réaliste (celles de config.py, sans l'importer)
STREAMS = {
    "stream12": {"label": "Station 7", "flux_url": "x", "color": "#1DB954",
                 "hosts": {
                     "dell": {"ssh_host": "192.168.1.30", "ssh_user": "sebastien",
                              "service_name": "airvs-monitor-stream12.service",
                              "m3u_dir": "/home/sebastien/radio_bridge/monitoring/stream12"},
                     "k53sc": {"ssh_host": "192.168.1.37", "ssh_user": "ubuntu",
                               "service_name": "airvs-monitor-stream12.service",
                               "m3u_dir": "/srv/radio_bridge/monitoring/stream12"}}},
    "stream6": {"label": "Station 6", "flux_url": "y", "color": "#3498DB",
                "hosts": {
                    "dell": {"ssh_host": "192.168.1.30", "ssh_user": "sebastien",
                             "service_name": "airvs-monitor-stream6.service",
                             "m3u_dir": "/home/sebastien/radio_bridge/monitoring/stream6"},
                     "k53sc": {"ssh_host": "192.168.1.37", "ssh_user": "ubuntu",
                               "service_name": "airvs-monitor-stream6.service",
                               "m3u_dir": "/srv/radio_bridge/monitoring/stream6"}}},
}
DEFAUT_HOSTS = {"stream12": "dell", "stream6": "k53sc"}


def _deballer(rep):
    """Déballe la réponse d'une route : (corps_dict, code_http)."""
    if isinstance(rep, tuple) and len(rep) == 2 and isinstance(rep[1], int):
        return rep[0], rep[1]
    return rep, 200


def _jsonify_factice(x):
    return x


# ════════════════════════════════════════════════════════════════════
# M1 — marqueurs de version
# ════════════════════════════════════════════════════════════════════
verif('MONITORING_UI_VERSION = "2026.12.29-A"' in JS, "M1a",
      'pont-player.js porte le marqueur MONITORING_UI_VERSION = "2026.12.29-A"')
verif('PLAYER_BP_VERSION = "2026.12.29-A"' in PLY, "M1b",
      'player.py : PLAYER_BP_VERSION = "2026.12.29-A" (bump du marqueur 28-A)')
verif("SSH_SYSTEMCTL_TIMEOUT = 40" in PLY, "M1c",
      "player.py : SSH_SYSTEMCTL_TIMEOUT = 40 (dell chargée — 25 s ne suffisaient pas)")
verif("SSH_OVERVIEW_TIMEOUT = 15" in PLY, "M1d",
      "player.py : SSH_OVERVIEW_TIMEOUT = 15 (systemctl show + journalctl en 1 SSH)")
verif("pont-player.js?v=4" in HTML and "pont-player.js?v=3" not in HTML, "M1e",
      "index.html : cache-buster pont-player.js?v=4 (v3 était le lot 28-A)")

# ════════════════════════════════════════════════════════════════════
# M2 — base 27-A/28-A conservée : utils.py intact + garde is-active
# ════════════════════════════════════════════════════════════════════
verif("def _ssh_generic(user, host, commande, timeout=10):" in UTL, "M2a",
      "signature _ssh_generic(user, host, commande, timeout=10) — lot 27-A intact")
verif("def _ssh_debian3(commande, timeout=10):" in UTL, "M2b",
      "_ssh_debian3 : timeout paramétrable conservé (lot 27-A)")
verif(UTL.count("ConnectTimeout=") >= 2, "M2c",
      "ConnectTimeout présent dans les 2 fonctions SSH (un hôte injoignable échoue VITE — 27-A)")

_seg_sys = _extraire_def(PLY, "_systemctl_ssh")
verif(_seg_sys is not None, "M2d", "_systemctl_ssh extraite du source (parse texte)")
if _seg_sys:
    ast.parse(_seg_sys)

    # timeout au start, puis is-active -> active : SUCCÈS assumé (garde 28-A)
    _ssh = SSHScenario({
        "systemctl start airvs-monitor-stream6.service":
            [(-1, "", "Timeout SSH (40s) — sebastien@192.168.1.30 n'a pas répondu à temps")],
        "systemctl is-active airvs-monitor-stream6.service": [(0, "active", "")],
    })
    _ns = {"_ssh_generic": _ssh, "SSH_SYSTEMCTL_TIMEOUT": 40, "SSH_TIMEOUT_LECTURE": 10}
    exec(_seg_sys, _ns)
    _rc, _out, _err = _ns["_systemctl_ssh"]("sebastien", "192.168.1.30",
                                             "airvs-monitor-stream6.service", "start")
    verif(_rc == 0 and len(_ssh.appels) == 2, "M2e",
          "start timeout puis is-active=active -> rc=0 (succès assumé, garde 28-A conservée)")
    verif(_ssh.timeouts().get("sudo systemctl start airvs-monitor-stream6.service") == 40, "M2f",
          "la commande systemctl start part avec timeout=40")

    # timeout au STOP : la garde ne s'applique pas
    _ssh = SSHScenario({
        "systemctl stop airvs-monitor-stream6.service":
            [(-1, "", "Timeout SSH (40s) — ubuntu@192.168.1.37 n'a pas répondu à temps")],
    })
    _ns = {"_ssh_generic": _ssh, "SSH_SYSTEMCTL_TIMEOUT": 40, "SSH_TIMEOUT_LECTURE": 10}
    exec(_seg_sys, _ns)
    _rc, _out, _err = _ns["_systemctl_ssh"]("ubuntu", "192.168.1.37",
                                             "airvs-monitor-stream6.service", "stop")
    verif(_rc != 0 and len(_ssh.appels) == 1, "M2g",
          "stop timeout -> retourné tel quel, AUCUNE re-lecture is-active (garde start/restart seulement)")

# ════════════════════════════════════════════════════════════════════
# M3 — jobs de bascule : cycle de vie des étapes
# ════════════════════════════════════════════════════════════════════
_NOMS_JOB = ["_switch_job_cree", "_switch_job_etape", "_switch_job_ajoute_etape",
             "_switch_job_termine", "_switch_job_snapshot", "_switch_job_en_cours",
             "_switch_job_nettoie"]
_segs_job = {n: _extraire_def(PLY, n) for n in _NOMS_JOB}
verif(all(_segs_job.values()), "M3a",
      "helpers job extraits de player.py (parse OK) : %s" % ", ".join(_NOMS_JOB))
for _s in _segs_job.values():
    if _s:
        ast.parse(_s)

_ns_job = {"threading": __import__("threading"), "time": time,
           "uuid": __import__("uuid"),
           "_SWITCH_JOBS": {}, "_SWITCH_JOB_DUREE_VIE": 30 * 60,
           "_SWITCH_JOBS_LOCK": __import__("threading").Lock()}
for _n in _NOMS_JOB:
    exec(_segs_job[_n], _ns_job)

_job = _ns_job["_switch_job_cree"]( ["Étape un", "Étape deux", "Étape trois"])
verif(_job["state"] == "running" and len(_job["steps"]) == 3
      and all(e["state"] == "pending" for e in _job["steps"]), "M3b",
      "job créé running avec 3 étapes en attente")
_ns_job["_switch_job_etape"](_job["id"], 0, "running")
_ns_job["_switch_job_etape"](_job["id"], 0, "ok")
_snap = _ns_job["_switch_job_snapshot"](_job["id"])
verif(_snap["steps"][0]["state"] == "ok" and _snap["steps"][0]["duree"] is not None
      and _snap["steps"][1]["state"] == "pending", "M3c",
      "étape 0 terminée avec durée, étape 1 toujours en attente")
verif(_ns_job["_switch_job_en_cours"]() is True, "M3d", "job en cours détecté")
_ns_job["_switch_job_termine"](_job["id"], True, "Bascule OK", {"x": 1})
_snap = _ns_job["_switch_job_snapshot"](_job["id"])
verif(_snap["state"] == "done" and _snap["message"] == "Bascule OK"
      and _snap["result"] == {"x": 1}, "M3e",
      "job terminé avec message + résultat consultables (polling UI)")
verif(_ns_job["_switch_job_en_cours"]() is False, "M3f", "plus aucun job en cours")
_idx_rb = _ns_job["_switch_job_ajoute_etape"](_job["id"], "Rollback (sécurité)")
_snap = _ns_job["_switch_job_snapshot"](_job["id"])
verif(_idx_rb == 3 and _snap["steps"][3]["label"] == "Rollback (sécurité)", "M3g",
      "étape de rollback ajoutée dynamiquement après échec")

# purge des jobs terminés de plus de 30 min
_job2 = _ns_job["_switch_job_cree"](["A"])
_ns_job["_switch_job_termine"](_job2["id"], False, "échec")
with _ns_job["_SWITCH_JOBS_LOCK"]:
    _ns_job["_SWITCH_JOBS"][_job2["id"]]["fini_a"] = time.time() - 31 * 60
_job3 = _ns_job["_switch_job_cree"](["B"])
with _ns_job["_SWITCH_JOBS_LOCK"]:
    _restants = dict(_ns_job["_SWITCH_JOBS"])
verif(_job2["id"] not in _restants and _job["id"] in _restants, "M3h",
      "GC : le job de +30 min est purgé, le récent (fini il y a <30 min) reste")
# ne pas laisser de job « running » (M6 teste le refus à 409 si un job tourne)
_ns_job["_switch_job_termine"](_job3["id"], True, "fin de test")

# ════════════════════════════════════════════════════════════════════
# M4 — _plan_bascule : les étapes annoncées (français clair)
# ════════════════════════════════════════════════════════════════════
_seg_plan = _extraire_def(PLY, "_plan_bascule")
verif(_seg_plan is not None, "M4a", "_plan_bascule extraite (parse OK)")
if _seg_plan:
    ast.parse(_seg_plan)
    _ns_plan = {"MONITORING_STREAMS": STREAMS, "_host_label": None}
    exec(_extraire_def(PLY, "_host_label"), _ns_plan)
    exec(_seg_plan, _ns_plan)

    # bascule simple sans conflit : dell -> k53sc pour stream12
    # (stream6 « stopped » : personne d'autre sur la machine cible)
    plan = _ns_plan["_plan_bascule"]("stream12", "k53sc", "dell",
                                    {"stream12": "dell", "stream6": "stopped"})
    libelles = [l for _c, l in plan]
    verif(len(plan) == 3 and "Arrêt du service sur DELL .30" in libelles[0]
          and libelles[1].startswith("Démarrage du service sur K53SC .37")
          and "40 s" in libelles[1], "M4b",
          "bascule simple : 3 étapes (arrêt / démarrage 40 s / enregistrement)")

    # conflit carte son : stream12 -> dell alors que stream6 y est
    plan = _ns_plan["_plan_bascule"]("stream12", "dell", "k53sc",
                                     {"stream12": "k53sc", "stream6": "dell"})
    libelles = [l for _c, l in plan]
    verif(any("Arrêt de Station 6 sur DELL .30" in l for l in libelles), "M4c",
          "conflit carte son pré-annoncé : « Arrêt de Station 6 sur DELL .30 »")

    # passage à l'arrêt : pas d'étape de démarrage
    plan = _ns_plan["_plan_bascule"]("stream6", "stopped", "k53sc",
                                     {"stream12": "dell", "stream6": "k53sc"})
    libelles = [l for _c, l in plan]
    verif(len(plan) == 2 and "Arrêt du service sur K53SC .37" in libelles[0]
          and "arrêt" in libelles[1].lower(), "M4d",
          "passage à l'arrêt : arrêt puis enregistrement, AUCUN démarrage")

    # réactivation depuis « stopped » : pas d'arrêt d'un ancien service
    plan = _ns_plan["_plan_bascule"]("stream6", "dell", "stopped",
                                     {"stream12": "dell", "stream6": "stopped"})
    libelles = [l for _c, l in plan]
    verif(all(not l.startswith("Arrêt du service") for l in libelles)
          and any(l.startswith("Démarrage") for l in libelles), "M4e",
          "réactivation d'une station arrêtée : démarrage direct, pas d'arrêt fantôme")

# ════════════════════════════════════════════════════════════════════
# M5 — _tache_bascule : comportement (thread exécuté en direct)
# ════════════════════════════════════════════════════════════════════
_seg_tache = _extraire_def(PLY, "_tache_bascule")
verif(_seg_tache is not None, "M5a", "_tache_bascule extraite (parse OK)")


def _montre_tache():
    """Monte l'espace d'exécution de _tache_bascule avec les mocks."""
    ns = {
        "MONITORING_STREAMS": STREAMS, "MONITORING_DEFAULT_HOST": DEFAUT_HOSTS,
        "_host_label": None, "_systemctl_ssh": None,
        "_read_assignment": None, "_write_assignment": None,
        # helpers job réels (déjà extraits) + registre isolé
        "_switch_job_etape": _ns_job["_switch_job_etape"],
        "_switch_job_ajoute_etape": _ns_job["_switch_job_ajoute_etape"],
        "_switch_job_termine": _ns_job["_switch_job_termine"],
        "_switch_job_cree": _ns_job["_switch_job_cree"],
        "_switch_job_snapshot": _ns_job["_switch_job_snapshot"],
        "_plan_bascule": _ns_plan["_plan_bascule"],
        "_SWITCH_JOBS_LOCK": _ns_job["_SWITCH_JOBS_LOCK"],
        "time": time, "threading": __import__("threading"),
    }
    exec(_extraire_def(PLY, "_host_label"), ns)
    return ns


def _run_tache(assignment_initial, scenario_ssh, sid="stream12", cible="k53sc"):
    """Exécute la VRAIE _tache_bascule avec un mock _systemctl_ssh + _ssh_generic."""
    etat = {"assignment": dict(assignment_initial)}
    ecrits = []

    def read_assignment():
        return dict(etat["assignment"])

    def write_assignment(a):
        etat["assignment"] = dict(a)
        ecrits.append(dict(a))

    def systemctl_ssh(user, host, service, action):
        return scenario_ssh(user, host, f"sudo systemctl {action} {service}",
                            timeout=40)

    ns = _montre_tache()
    ns["_read_assignment"] = read_assignment
    ns["_write_assignment"] = write_assignment
    ns["_systemctl_ssh"] = systemctl_ssh
    exec(_seg_tache, ns)
    old = ns["_host_label"]
    ns["_host_label"] = old
    job = ns["_switch_job_cree"](
        [l for _c, l in ns["_plan_bascule"](sid, cible,
                                            etat["assignment"].get(sid, "dell"),
                                            etat["assignment"])])
    ns["_tache_bascule"](job["id"], sid, cible,
                         etat["assignment"].get(sid, "dell"))
    return ns, job["id"], etat["assignment"], scenario_ssh


# a) bascule normale : stop dell, start k53sc OK, assignment mis à jour
_ssh = SSHScenario({
    "systemctl stop airvs-monitor-stream12.service": [(0, "", "")],
    "systemctl start airvs-monitor-stream12.service": [(0, "", "")],
})
_ns5, jid, affect, _ssh = _run_tache({"stream12": "dell", "stream6": "k53sc"}, _ssh)
snap = _ns_job["_switch_job_snapshot"](jid)
verif(snap["state"] == "done" and affect["stream12"] == "k53sc"
      and all(e["state"] == "ok" for e in snap["steps"]), "M5b",
      "bascule normale : toutes les étapes ok, affectation k53sc enregistrée")
verif("Station 7" in snap["message"] and "K53SC .37" in snap["message"], "M5c",
      "message final en français clair : « Monitoring de Station 7 assuré par K53SC .37 »")

# b) conflit carte son : stream12 -> dell alors que stream6 y tourne
_ssh = SSHScenario({
    "systemctl stop airvs-monitor-stream12.service": [(0, "", "")],
    "systemctl stop airvs-monitor-stream6.service": [(0, "", "")],
    "systemctl start airvs-monitor-stream12.service": [(0, "", "")],
})
_ns5, jid, affect, _ssh = _run_tache({"stream12": "k53sc", "stream6": "dell"},
                                     _ssh, sid="stream12", cible="dell")
snap = _ns_job["_switch_job_snapshot"](jid)
verif(affect["stream12"] == "dell" and affect["stream6"] == "stopped", "M5d",
      "conflit carte son : stream6 passe à stopped dans l'affectation")
verif(snap["result"]["stopped_streams"] == ["stream6"]
      and "Station 6" in snap["message"], "M5e",
      "le résultat annonce Station 6 arrêtée (réactivable depuis sa carte)")

# c) échec RÉEL au démarrage -> rollback annoncé + job failed
_ssh = SSHScenario({
    "systemctl stop airvs-monitor-stream12.service": [(0, "", "")],
    "systemctl start airvs-monitor-stream12.service": [(1, "sortie", "Unit not found")],
    "systemctl start airvs-monitor-stream12.service": [(1, "sortie", "Unit not found")],
})
# NB : rollback = re-START de l'ancien service (dell) — même motif que le start
_ssh.regles["systemctl start airvs-monitor-stream12.service"] = [
    (1, "sortie", "Unit not found"), (0, "", "")]
_ns5, jid, affect, _ssh = _run_tache({"stream12": "dell", "stream6": "k53sc"}, _ssh,
                                     sid="stream12", cible="k53sc")
snap = _ns_job["_switch_job_snapshot"](jid)
_etapes = [e["label"] for e in snap["steps"]]
verif(snap["state"] == "failed" and any("a échoué" in snap["message"] for _ in range(1)), "M5f",
      "échec réel : job failed avec message « Le démarrage sur K53SC .37 a échoué »")
verif(any("Redémarrage de l'ancien service" in l for l in _etapes), "M5g",
      "le rollback apparaît comme une ÉTAPE annoncée (plus un effet invisible)")
verif(affect["stream12"] == "dell", "M5h",
      "échec réel : l'affectation n'est PAS modifiée (stream12 reste sur dell)")

# d) timeout au start MAIS service finalement actif : garde 28-A => succès
# (stream6 « stopped » : aucun conflit carte son pour ce scénario)
_seg_sys2 = _extraire_def(PLY, "_systemctl_ssh")
_ssh = SSHScenario({
    "systemctl stop airvs-monitor-stream12.service": [(0, "", "")],
    "systemctl start airvs-monitor-stream12.service":
        [(-1, "", "Timeout SSH (40s) — ubuntu@192.168.1.37 n'a pas répondu à temps")],
    "systemctl is-active airvs-monitor-stream12.service": [(0, "active", "")],
})
_ns5 = _montre_tache()
etat5 = {"assignment": {"stream12": "dell", "stream6": "stopped"}}
ecrits5 = []
_ns5["_read_assignment"] = lambda: dict(etat5["assignment"])
_ns5["_write_assignment"] = lambda a: (ecrits5.append(dict(a)) or etat5.update(assignment=dict(a)))
_ns5["_ssh_generic"] = _ssh
_ns5["SSH_SYSTEMCTL_TIMEOUT"] = 40
_ns5["SSH_TIMEOUT_LECTURE"] = 10
exec(_seg_sys2, _ns5)   # la VRAIE _systemctl_ssh (garde is-active)
exec(_seg_tache, _ns5)
_plan5 = [l for _c, l in _ns5["_plan_bascule"]("stream12", "k53sc", "dell",
                                               etat5["assignment"])]
job5 = _ns5["_switch_job_cree"](_plan5)
_ns5["_tache_bascule"](job5["id"], "stream12", "k53sc", "dell")
snap = _ns_job["_switch_job_snapshot"](job5["id"])
verif(snap["state"] == "done" and etat5["assignment"]["stream12"] == "k53sc", "M5i",
      "start lent (timeout 40 s) mais service ACTIF : bascule SUCCÈS (garde 28-A) — "
      "plus de « Timeout SSH » présenté comme échec alors que ça finit par marcher")
verif(not _ssh.commandes("systemctl stop airvs-monitor-stream6.service"), "M5j",
      "aucun arrêt parasite de l'autre station pendant la bascule simple")

# e) passage à « stopped » : arrêt + enregistrement, PAS de démarrage
_ssh = SSHScenario({
    "systemctl stop airvs-monitor-stream6.service": [(0, "", "")],
})
_ns5, jid, affect, _ssh = _run_tache({"stream12": "dell", "stream6": "k53sc"}, _ssh,
                                     sid="stream6", cible="stopped")
snap = _ns_job["_switch_job_snapshot"](jid)
verif(affect["stream6"] == "stopped" and snap["state"] == "done"
      and "à l'arrêt" in snap["message"], "M5k",
      "passage à l'arrêt : service arrêté, affectation stopped, message clair")
verif(not _ssh.commandes("start"), "M5l",
      "passage à l'arrêt : AUCUNE commande de démarrage envoyée")

# ════════════════════════════════════════════════════════════════════
# M6 — api_monitoring_switch ASYNCHRONE (202 + job_id)
# ════════════════════════════════════════════════════════════════════
_seg_sw = _extraire_def(PLY, "api_monitoring_switch")
verif(_seg_sw is not None, "M6a", "api_monitoring_switch extraite (parse OK)")


class _ThreadSynchrone:
    """threading.Thread factice : exécute la cible immédiatement (recette)."""

    def __init__(self, target=None, args=(), daemon=None, name=None):
        self._target = target
        self._args = args

    def start(self):
        self._target(*self._args)


def _montre_route_switch(assignment_initial):
    etat = {"assignment": dict(assignment_initial)}
    ecrits = []
    ns = {
        "MONITORING_STREAMS": STREAMS, "MONITORING_DEFAULT_HOST": DEFAUT_HOSTS,
        "jsonify": _jsonify_factice,
        "_read_assignment": lambda: dict(etat["assignment"]),
        "_write_assignment": lambda a: (ecrits.append(dict(a)) or etat.update(assignment=dict(a))),
        "_host_label": None, "_systemctl_ssh": None,
        "_switch_job_cree": _ns_job["_switch_job_cree"],
        "_switch_job_etape": _ns_job["_switch_job_etape"],
        "_switch_job_ajoute_etape": _ns_job["_switch_job_ajoute_etape"],
        "_switch_job_termine": _ns_job["_switch_job_termine"],
        "_switch_job_en_cours": _ns_job["_switch_job_en_cours"],
        "_switch_job_snapshot": _ns_job["_switch_job_snapshot"],
        "_plan_bascule": _ns_plan["_plan_bascule"],
        "_tache_bascule": None, "threading": type("T", (), {"Thread": _ThreadSynchrone}),
    }
    exec(_extraire_def(PLY, "_host_label"), ns)
    exec(_seg_tache, ns)
    exec(_seg_sw, ns)
    return ns, etat, ecrits


# no-op : même machine
_ssh6 = SSHScenario({})
ns6, etat6, _ = _montre_route_switch({"stream12": "dell", "stream6": "k53sc"})
rep, code = _deballer(ns6["api_monitoring_switch"]("stream12", "dell"))
verif(code == 200 and rep["status"] == "ok" and rep.get("changed") is False, "M6b",
      "déjà sur la machine : réponse ok/changed=False sans job")

# machine inconnue : 404
rep, code = _deballer(ns6["api_monitoring_switch"]("stream12", "inconnue"))
verif(code == 404 and rep["status"] == "error", "M6c", "machine inconnue : 404 immédiat")

# bascule acceptée : 202 + job_id, thread exécuté → job terminé
_ssh6 = SSHScenario({
    "systemctl stop airvs-monitor-stream12.service": [(0, "", "")],
    "systemctl start airvs-monitor-stream12.service": [(0, "", "")],
})
ns6["_systemctl_ssh"] = lambda u, h, s, a: _ssh6(u, h, f"sudo systemctl {a} {s}", timeout=40)
rep, code = _deballer(ns6["api_monitoring_switch"]("stream12", "k53sc"))
verif(code == 202 and rep["status"] == "accepted" and "job_id" in rep, "M6d",
      "bascule : 202 accepted + job_id — le navigateur n'attend plus 90 s")
snap = _ns_job["_switch_job_snapshot"](rep["job_id"])
verif(snap["state"] == "done" and etat6["assignment"]["stream12"] == "k53sc", "M6e",
      "le job s'est exécuté (thread) : état done + affectation à jour")

# une seule bascule à la fois : 409 pendant qu'un job tourne
ns6b, etat6b, _ = _montre_route_switch({"stream12": "dell", "stream6": "k53sc"})
_job6 = _ns_job["_switch_job_cree"](["En cours…"])
rep, code = _deballer(ns6b["api_monitoring_switch"]("stream12", "k53sc"))
verif(code == 409 and "déjà en cours" in rep["message"], "M6f",
      "bascule refusée pendant qu'une autre tourne (409) — elles se marcheraient dessus")

# ════════════════════════════════════════════════════════════════════
# M7 — api_monitoring_switch_job : snapshot pour l'UI
# ════════════════════════════════════════════════════════════════════
_seg_sj = _extraire_def(PLY, "api_monitoring_switch_job")
verif(_seg_sj is not None, "M7a", "api_monitoring_switch_job extraite (parse OK)")
if _seg_sj:
    ast.parse(_seg_sj)
    ns7 = {"jsonify": _jsonify_factice,
           "_switch_job_snapshot": _ns_job["_switch_job_snapshot"]}
    exec(_seg_sj, ns7)
    rep, code = _deballer(ns7["api_monitoring_switch_job"](_job["id"]))
    verif(code == 200 and rep["status"] == "ok"
          and rep["job"]["state"] == "done"
          and all("duree" in e for e in rep["job"]["steps"]), "M7b",
          "snapshot du job lisible par l'UI (étapes + durées réelles)")
    rep, code = _deballer(ns7["api_monitoring_switch_job"]("inexistant"))
    verif(code == 404 and rep["status"] == "error", "M7c",
          "job inconnu : 404 (bascule purgée ou jamais lancée)")

# ════════════════════════════════════════════════════════════════════
# M8 — /api/monitoring/overview ENRICHI
# ════════════════════════════════════════════════════════════════════
_seg_ov = _extraire_def(PLY, "api_monitoring_overview")
verif(_seg_ov is not None, "M8a", "api_monitoring_overview extraite (parse OK)")


def _montre_overview(assignment_initial, scenario):
    ns = {
        "MONITORING_STREAMS": STREAMS, "MONITORING_DEFAULT_HOST": DEFAUT_HOSTS,
        "jsonify": _jsonify_factice, "_host_label": None,
        "_read_assignment": lambda: dict(assignment_initial),
        "_ssh_generic": scenario, "SSH_OVERVIEW_TIMEOUT": 15,
    }
    exec(_extraire_def(PLY, "_host_label"), ns)
    exec(_seg_ov, ns)
    return ns


_sortie_stream12 = ("ActiveState=active\nSubState=running\n"
                    "ActiveEnterTimestamp=Sun 2026-12-27 18:09:52 CET\n"
                    "---TITRE---\nTitre : 1, 2, 3 (feat. Jason Derulo) - Sofia Reyes")
_sortie_stream6 = "ActiveState=inactive\nSubState=dead\nActiveEnterTimestamp=\n---TITRE---\n"
_ssh8 = SSHScenario({
    "systemctl show airvs-monitor-stream12.service": [(0, _sortie_stream12, "")],
    "systemctl show airvs-monitor-stream6.service": [(0, _sortie_stream6, "")],
})
ns8 = _montre_overview({"stream12": "dell", "stream6": "k53sc"}, _ssh8)
rep, code = _deballer(ns8["api_monitoring_overview"]())
ov = rep["overview"]
verif(ov["stream12"]["service_actif"] is True
      and ov["stream12"]["titre_en_cours"] == "1, 2, 3 (feat. Jason Derulo) - Sofia Reyes"
      and "18:09:52" in ov["stream12"]["depuis"], "M8b",
      "overview enrichi : service actif + TITRE en cours + depuis (1 SSH)")
verif(ov["stream6"]["service_actif"] is False and ov["stream6"]["sub_state"] == "dead"
      and ov["stream6"]["titre_en_cours"] == "", "M8c",
      "station inactive : sub_state remonté (distinction arrêt service / injoignable)")
verif(len([a for a in _ssh8.appels if "stream12" in a[2]]) == 1
      and len([a for a in _ssh8.appels if "stream6" in a[2]]) == 1, "M8d",
      "1 SEUL SSH par station (systemctl show + journalctl combinés)")
verif(_ssh8.timeouts().get(_ssh8.commandes("systemctl show airvs-monitor-stream12.service")[0]) == 15,
      "M8e", "l'overview utilise SSH_OVERVIEW_TIMEOUT = 15 s")

# machine injoignable -> erreur=ssh ; stopped -> AUCUN SSH
_ssh8b = SSHScenario({
    "systemctl show airvs-monitor-stream12.service": [(-1, "", "Timeout SSH (15s)")],
    "systemctl show airvs-monitor-stream6.service": [(-1, "", "Timeout SSH (15s)")],
})
ns8 = _montre_overview({"stream12": "dell", "stream6": "k53sc"}, _ssh8b)
rep, _ = _deballer(ns8["api_monitoring_overview"]())
ov = rep["overview"]
verif(ov["stream12"]["erreur"] == "ssh" and ov["stream6"]["erreur"] == "ssh", "M8f",
      "machine injoignable : erreur=ssh (la carte affichera INJOIGNABLE, pas « inconnu »)")
_ssh8c = SSHScenario({})
ns8 = _montre_overview({"stream12": "stopped", "stream6": "k53sc"}, _ssh8c)
rep, _ = _deballer(ns8["api_monitoring_overview"]())
verif(rep["overview"]["stream12"]["erreur"] == "stopped" and len(_ssh8c.appels) == 1, "M8g",
      "station « stopped » : aucun SSH vers elle, erreur=stopped")

# ════════════════════════════════════════════════════════════════════
# M9 — index.html : une carte par station + zone Détails
# ════════════════════════════════════════════════════════════════════
_presents = {
    "stcard-stream12": "carte Station 7",
    "stcard-stream6": "carte Station 6",
    "stchip-stream12": "puce d'état Station 7",
    "sthost-select-stream6": "sélecteur de machine Station 6",
    "stbtn-switch-stream12": "bouton Basculer Station 7",
    "stbtn-start-stream6": "bouton Démarrer Station 6",
    "stbtn-details-stream6": "bouton Détails Station 6",
    "stvol-stream12": "volume Station 7",
    "stvol-refresh-stream6": "relire volume Station 6",
    "ststeps-stream12": "stepper de bascule Station 7",
    "stmsg-stream6": "zone de message Station 6",
    "monitoring_details_line": "ligne Détails (station affichée)",
    "monitoring_synthese_badge": "badge de synthèse",
    "sttab-stream12": "bouton Détails Station 7",
    "sttab-stream6": "bouton Détails Station 6",
    "btn_export_flux_actif": "lien export flux actif (suit la station)",
}
for _id, _desc in _presents.items():
    verif(f'id="{_id}"' in HTML, "M9a", f"index.html : {_desc} présent ({_id})")

_absents = {
    "player_streams_tabs": "onglets de station supprimés",
    "monitoring_displayed_banner": "bandeau « Affiché » supprimé",
    "monitoring_switch_progress": "progression factice supprimée",
    "monitoring_message": "zone de message globale supprimée",
    "monitoring_host_select": "dropdown global « Monitoring par » supprimé",
    "monitoring_volume_slider": "slider volume global supprimé",
    "btn_player_start": "bouton Démarrer global supprimé",
    "player_status_card": "carte statut globale supprimée",
}
for _id, _desc in _absents.items():
    verif(f'id="{_id}"' not in HTML and _id not in HTML, "M9b", f"index.html : {_desc}")

_section = HTML[HTML.index("<!-- Carte : Monitoring antenne (Player) -->"):
               HTML.index("<!-- Carte : Purge SQL -->")]
verif(_section.count("<div") == _section.count("</div>"), "M9c",
      "section monitoring : %d <div> / %d </div> équilibrés"
      % (_section.count("<div"), _section.count("</div>")))
verif("une carte PAR STATION" in HTML, "M9d",
      "le commentaire d'origine du retour 28/12 est tracé dans le HTML")

# ════════════════════════════════════════════════════════════════════
# M10 — style.css : cartes / puces / stepper
# ════════════════════════════════════════════════════════════════════
for _m in [".station-card", ".station-card.etat-lecture", ".station-card.etat-arret",
           ".station-card.etat-erreur", ".station-card.etat-demarrage",
           ".stchip.lecture", ".stchip.arret", ".stchip.erreur", ".stchip.demarrage",
           ".st-switch", ".st-stepper", ".st-step-ok", ".st-step-run",
           ".st-step-fail", ".st-step-pending", ".monitoring-details-head"]:
    verif(_m in CSS, "M10a", "style.css : %s présent" % _m)
verif(".player-tab-dot" not in CSS and "#player_streams_tabs" not in CSS, "M10b",
      "style.css : les styles d'onglets 28-A ont disparu")

# ════════════════════════════════════════════════════════════════════
# M11 — pont-player.js : cartes, job, volume par station
# ════════════════════════════════════════════════════════════════════
_markers = {
    "M11a": ("switch_job", "polling du job de bascule (/api/monitoring/switch_job)"),
    "M11b": ("demarrerSuiviBascule", "suivi de bascule en direct"),
    "M11c": ("airvs_bascule", "reprise de bascule après rechargement (sessionStorage)"),
    "M11d": ("renderStationCard", "rendu des cartes de station"),
    "M11e": ("ETAT_CHIP", "puces d'état en texte clair"),
    "M11f": ("chargerVolume(sid)", None) if "chargerVolume(sid)" in JS else ("chargerVolume", "volume par station"),
    "M11g": ("actionService(sid, action)", "actions service par station"),
    "M11h": ("fetchAvecTimeout", "fetch borné (fin des NetworkError nus)"),
    "M11i": ("monitoring_details_line", "ligne Détails pilotée par le JS"),
    "M11j": ("export_flux_actif/' + sid", "export flux actif suit la station des Détails") if ("export_flux_actif/' + sid" in JS) else ("/export_flux_actif/' + sid", "export flux actif suit la station des Détails"),
    "M11k": ("fetchOverview", "polling overview"),
}
for _e, (_m, _d) in _markers.items():
    verif(_m in JS, _e, "pont-player.js : %s" % _d)

verif("_switchMonitoringHost" not in JS and "_setMonitoringVolume" not in JS, "M11l",
      "pont-player.js : plus de handlers globaux window.* — tout est interne")
verif("player_streams_tabs" not in JS and "monitoring_host_select" not in JS
      and "btn_player_start" not in JS, "M11m",
      "pont-player.js : aucune référence aux éléments d'onglets supprimés")
verif("setInterval(fetchOverview, 15000)" in JS, "M11n",
      "polling overview toutes les 15 s (les 2 cartes vivent en continu)")

# ════════════════════════════════════════════════════════════════════
# M12 — non-régression
# ════════════════════════════════════════════════════════════════════
_routes = ["/api/flux_status", "/relancer_flux", "/export_archive", "/export_flux_actif",
           "/api/airvs_player/status", "/api/airvs_player/start", "/api/airvs_player/stop",
           "/api/airvs_player/restart", "/api/airvs_player/journal", "/api/airvs_archives",
           "/api/monitoring/assignment", "/api/monitoring/switch", "/api/monitoring/volume",
           "/api/monitoring/overview", "/api/audience/realtime", "/api/audience/history"]
for _r in _routes:
    verif(f"'{_r}" in PLY, "M12a", "route conservée : %s" % _r)
verif("def api_monitoring_switch_job(" in PLY
      and "'/api/monitoring/switch_job/" in PLY, "M12b",
      "NOUVELLE route /api/monitoring/switch_job/<job_id> (polling UI)")
verif("import threading" in PLY and "import uuid" in PLY, "M12c",
      "imports threading/uuid présents (jobs)")

_fassign = REPO / "airvs_dashboard_v2" / "monitoring_assignment.json"
if _fassign.exists():
    try:
        _a = json.loads(_fassign.read_text(encoding="utf-8"))
        veris = all(isinstance(_a.get(k), str) for k in ("stream12", "stream6"))
        verif(veris, "M12d", "monitoring_assignment.json : structure intacte (non modifié par le lot)")
    except Exception as _e:
        verif(False, "M12d", f"monitoring_assignment.json illisible : {_e}")
else:
    verif(True, "M12d", "monitoring_assignment.json absent (état prod préservé)")

verif("def _ssh_debian3(commande, timeout=10):" in UTL
      and "def _ssh_generic(user, host, commande, timeout=10):" in UTL, "M12e",
      "utils.py : les 2 signatures SSH sont inchangées (le lot ne retouche pas utils.py)")
verif("lot 2026.12.29-A" in CR.lower() or "lot 2026.12.29-A" in CR, "M12f",
      "CR_COURANT.md remplacé pour le lot 2026.12.29-A")

_worker = REPO / "airvs_worker" / "worker_ubuntu.py"
verif(_worker.exists(), "M12g", "airvs_worker/worker_ubuntu.py présent (worker non touché)")

# ════════════════════════════════════════════════════════════════════
# BILAN
# ════════════════════════════════════════════════════════════════════
print()
print("=" * 64)
if _ERREURS:
    print("RECETTE EN ÉCHEC — %d test(s) sur %d :" % (len(_ERREURS), _TOTAL[0]))
    for e in _ERREURS:
        print("   FAIL " + e)
    sys.exit(1)
print("RECETTE OK — %d/%d tests PASS" % (_TOTAL[0], _TOTAL[0]))
print("Lot 2026.12.29-A : cartes de station + bascule asynchrone")
print("=" * 64)
FIN_EMBARQUE_TEST
cat > "$TMP/CHECKSUMS" <<'FIN_EMBARQUE_CHK'
d25c66e3efb11b2eec6160ba4db59f75  0001.patch
39fc986df99258ab020ea0abefd2b2c4  0002.patch
7129527d52d81f791e838a44cfcace73  test_lot_20261229a.py

FIN_EMBARQUE_CHK
( cd "$TMP" && md5sum -c CHECKSUMS > /dev/null ) \
    || die "empreintes du contenu embarqué incorrectes — téléchargement corrompu : retéléchargez le script"

echo "== [5/5] application des 2 commits + recette =="
if [ "$DEJA" != "1" ]; then
    git am "$TMP/0001.patch" \
        || { git am --abort 2>/dev/null; die "git am 0001 a échoué — envoyez-moi la sortie complète"; }
    git am "$TMP/0002.patch" \
        || { git am --abort 2>/dev/null; die "git am 0002 a échoué — envoyez-moi la sortie complète"; }
    echo "   2 commits créés (LOCAUX — rien n'est poussé)"
else
    echo "   git am ignoré (lot déjà appliqué)"
fi
echo "   recette — 132 tests, lancée depuis la racine de la repo :"
echo
python3 "$TMP/test_lot_20261229a.py" \
    || die "recette échouée — envoyez-moi la sortie complète"

echo
echo "====================================================================="
echo " LOT 2026.12.29-A APPLIQUÉ — RECETTE OK — RIEN N'EST POUSSÉ"
echo "====================================================================="
echo " Suite (protocole §1) :"
echo "  1. Worker .17 : NON modifié par ce lot — aucun redémarrage requis."
echo "  2. Déployer le dashboard : airvs_dashboard_v2/deploy_dashboard_vers_windows.sh"
echo "     puis relancer Flask sur .39 (blueprints/player.py, index.html,"
echo "     pont-player.js?v=4, style.css — utils.py est inchangé par le lot"
echo "     mais le déploiement le recopie à l'identique)."
echo "  3. Recette navigateur (Ctrl+Shift+R), panneau Monitoring antenne :"
echo "     a. PLUS D'ONGLETS : Station 7 et Station 6 sont DEUX cartes côte à"
echo "        côte ; chaque carte montre son état EN MOTS (EN LECTURE /"
echo "        À L'ARRÊT / SERVICE ARRÊTÉ / INJOIGNABLE), sa machine, son"
echo "        titre et ses boutons ; le badge de tête dit « X/2 stations en"
echo "        diffusion » ;"
echo "     b. cliquer « 🔎 Détails » d'une carte : l'entête de la zone du bas"
echo "        nomme la station affichée (journal, spectre, flux, archives) ;"
echo "        les boutons des cartes ne changent PAS de cible ;"
echo "     c. bascule Station 6 → DELL .30 : le confirm PRÉ-ANNONCE l'arrêt de"
echo "        Station 7 (carte son) ; les VRAIES étapes défilent DANS la carte"
echo "        avec leur durée réelle et un chrono ; le panneau reste"
echo "        utilisable pendant la bascule ; à la fin, la carte de Station 7"
echo "        annonce l'arrêt avec la machine libérée PRÉSÉLECTIONNÉE —"
echo "        1 clic sur « ⇄ Basculer » la relance ;"
echo "     d. station arrêtée : carte jaune « À L'ARRÊT » + consigne ; ▶"
echo "        Démarrer sur une station sans machine répond par la consigne ;"
echo "     e. volume : par station, ~1 s, silencieux si machine lente (↻) ;"
echo "     f. recharger la page PENDANT une bascule : le suivi repart tout"
echo "        seul (les étapes s'affichent à nouveau dans la carte)."
echo "  4. Si recette OK : git push origin main"
echo "     → partent ENSEMBLE les 6 commits locaux : 27-A feat+docs,"
echo "     28-A feat+docs et 29-A feat+docs (origin/main est encore à"
echo "     a29d150)."
echo "     Annulation du présent lot seul : git reset --hard HEAD~2"
echo "====================================================================="
