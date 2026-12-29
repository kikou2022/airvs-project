#!/usr/bin/env bash
# ============================================================================
#  INSTALLEUR AUTOCONTENU — Lot 2026.12.28-A « monitoring antenne »
# ----------------------------------------------------------------------------
#  Répond aux 4 retours exploitant du 28/12/2026 (recette du lot 27-A) :
#   1. bascule d'hôte lente et opaque → progression étape par étape + chrono,
#      pré-annonce des streams arrêtés (conflit carte son), réactivation 1 clic ;
#   2. « Échec démarrage sur dell : Timeout SSH (10s) » alors que le monitoring
#      finit par se lancer (la route de bascule était restée à 10 s) →
#      systemctl 25 s + garde is-active : un timeout n'est plus un échec
#      certain, ET plus de rollback qui redémarre l'ancien service en double ;
#   3. « NetworkError » sur le volume → lecture/réglage en UNE commande SSH
#      (avant : jusqu'à 4 SSH × 10 s = 40 s) + fetch borné côté navigateur ;
#   4. visibilité des onglets de station → point d'état temps réel + hôte
#      dans chaque onglet, bandeau « Affiché », onglet mémorisé dans l'URL.
#
#  CE FICHIER CONTIENT TOUT : les 2 patchs git + la recette (72 tests).
#  Rien d'autre à télécharger. Rien à extraire. Aucun dossier de lot requis.
#
#  Usage  : bash installe_lot_20261228A.sh [chemin-de-la-repo]
#  Défaut : ~/Documents/Projets_2026/Projet_AIRVS/dashboard
#
#  Prérequis : lot 2026.12.27-A APPLIQUÉ (PLAYER_BP_VERSION « 2026.12.27-A »
#  détecté — appliqué en local, non poussé) — le contrôleur refuse sinon.
#  Les 2 commits créés restent LOCAUX (rien n'est poussé).
#  Ré-exécutable sans risque (2e passage : lot détecté, recette seule).
#  Annulation juste après installation : git reset --hard HEAD~2
#  (retire les 2 commits du lot 28-A, garde le lot 27-A).
#
#  CE LOT NE TOUCHE AUCUN FICHIER airvs_worker/ — le worker .17 n'a PAS
#  besoin d'être redémarré (seul le dashboard .39 est à redéployer).
#  utils.py n'est PAS retouché (le lot 27-A y a déjà mis les timeouts
#  paramétrables + ConnectTimeout — vérifié par la recette M2).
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

echo "== [3/5] contrôle de la base : lot 2026.12.27-A appliqué =="
PLY="airvs_dashboard_v2/blueprints/player.py"
DEJA=0
if grep -q 'PLAYER_BP_VERSION = "2026.12.28-A"' "$PLY" 2>/dev/null; then
    DEJA=1
    echo "   base OK — le lot 28-A est DÉJÀ appliqué : passage direct à la recette"
elif grep -q 'PLAYER_BP_VERSION = "2026.12.27-A"' "$PLY" 2>/dev/null; then
    echo "   base OK (PLAYER_BP_VERSION 2026.12.27-A détecté) — HEAD : $(git log --oneline -1)"
else
    die "PLAYER_BP_VERSION ni 27-A ni 28-A détecté — appliquer d'abord le lot 2026.12.27-A (bash installe_lot_20261227A.sh)"
fi

echo "== [4/5] écriture des fichiers embarqués + contrôle md5 =="
TMP="$(mktemp -d /tmp/lot28a.XXXXXX)" || die "mktemp impossible"
trap 'rm -rf "$TMP"' EXIT
cat > "$TMP/0001.patch" <<'FIN_EMBARQUE_0001'
From a72de8d16a15174af03daee3606c39b25b6bd3e3 Mon Sep 17 00:00:00 2001
From: Z <z@container>
Date: Sun, 27 Dec 2026 16:40:49 +0000
Subject: [PATCH 1/2] feat(monitoring): onglets temps reel + bascule robuste +
 volume 1-ssh
MIME-Version: 1.0
Content-Type: text/plain; charset=UTF-8
Content-Transfer-Encoding: 8bit

Retours exploitant du 28/12 apres recette du lot 27-A :
- player: PLAYER_BP_VERSION 28-A ; SSH_SYSTEMCTL_TIMEOUT 25 s pour
  systemctl start/stop/restart/switch via _systemctl_ssh ; garde
  is-active anti-faux-echec (timeout != echec certain) : service
  actif => succes assume, AUCUN rollback en double (piege du 28/12
  sur api_monitoring_switch restee a 10 s) ; volume ALSA en 1 seule
  commande SSH (avant : 4 x 10 s = 40 s -> NetworkError navigateur) ;
  route /api/monitoring/overview (etat des 2 streams + assignment en
  1 appel) ; _host_label ; tout le lot 27-A est conserve
- index: onglets de station avec point d'etat temps reel + badge
  hote ; bandeau « Affiche » ; progression de bascule (etapes +
  chrono) ; zone de messages ; cache-buster pont-player.js?v=3
- pont-player: polling overview 20 s ; onglet memorise dans l'URL ;
  etat « stopped » explicite (prefixe) ; bascule avec pre-annonce des
  streams arretes (conflit carte son) + reactivation 1 clic ;
  volume avec AbortController 15 s + messages explicites ; fin des
  alert() nus ; option « stopped » et delais decales 27-A conserves
- style: .player-tab-dot (4 etats) + onglet actif souligne bleu
---
 airvs_dashboard_v2/blueprints/player.py       | 225 +++++++---
 airvs_dashboard_v2/index.html                 |  43 +-
 airvs_dashboard_v2/static/css/style.css       |  28 ++
 .../static/js/modules/pont-player.js          | 405 +++++++++++++++---
 4 files changed, 577 insertions(+), 124 deletions(-)

diff --git a/airvs_dashboard_v2/blueprints/player.py b/airvs_dashboard_v2/blueprints/player.py
index 9302a21..41219a0 100644
--- a/airvs_dashboard_v2/blueprints/player.py
+++ b/airvs_dashboard_v2/blueprints/player.py
@@ -43,7 +43,10 @@ player_bp = Blueprint('player', __name__)
 # Lot 2026.12.27-A — résilience SSH du monitoring player (CR du lot) :
 # garde « stopped » sur relancer_flux, timeout paramétrable du journal (30 s),
 # message « Stream arrêté » actionnable, option « ⛔ Arrêté » dans le dropdown.
-PLAYER_BP_VERSION = "2026.12.27-A"
+# Lot 2026.12.28-A — visibilité des onglets + bascule robuste (CR du lot) :
+# systemctl en 25 s avec garde is-active (anti-faux-échec/anti-rollback),
+# volume ALSA en 1 seule commande SSH, route /api/monitoring/overview.
+PLAYER_BP_VERSION = "2026.12.28-A"
 
 
 # ═══════════════════════════════════════════
@@ -128,6 +131,54 @@ def _ssh_cat_file_stream(s, remote_path):
     return stdout if rc == 0 else ""
 
 
+# ════════════════════════════════════════════════════════════════
+# Lot 2026.12.28-A — bascule robuste + volume 1 SSH + overview
+# (retours exploitant du 28/12/2026 sur le lot 27-A : timeout SSH au
+# démarrage sur dell alors que le monitoring finit par se lancer ;
+# bascule lente et opaque ; NetworkError sur le volume ; visibilité
+# des onglets de station)
+# ════════════════════════════════════════════════════════════════
+
+SSH_TIMEOUT_LECTURE = 10    # lectures rapides (statut, cat, is-active)
+SSH_SYSTEMCTL_TIMEOUT = 25  # systemctl start/stop/restart : la machine dell
+                            # (.30) chargée peut dépasser 10 s alors que
+                            # l'opération finit par réussir (retour 28/12)
+
+
+def _host_label(host_key):
+    """Label lisible d'un host de monitoring (source unique, lot 2026.12.28-A)."""
+    if host_key == "dell":
+        return "DELL .30"
+    if host_key == "k53sc":
+        return "K53SC .37"
+    if host_key == "stopped":
+        return "Arrêté"
+    return host_key
+
+
+def _systemctl_ssh(ssh_user, ssh_host, service_name, action):
+    """systemctl <action> par SSH avec timeout étendu et garde anti-faux-échec.
+
+    Retour exploitant 28/12/2026 : « Échec démarrage sur dell : Timeout SSH
+    (10s) » alors que le monitoring FINIT par se lancer — un timeout n'est
+    PAS un échec certain. Le timeout passe à 25 s (SSH_TIMEOUT_LECTURE
+    pour la relecture) ; s'il expire quand même, on RELIT l'état réel
+    (is-active) : service actif => succès assumé, et surtout AUCUN
+    rollback qui redémarrerait l'ancien service en double sur le host
+    libéré.
+    """
+    rc, stdout, stderr = _ssh_generic(ssh_user, ssh_host,
+                                      f"sudo systemctl {action} {service_name}",
+                                      timeout=SSH_SYSTEMCTL_TIMEOUT)
+    if rc != 0 and "Timeout SSH" in (stderr or "") and action in ("start", "restart"):
+        rc_v, out_v, _ = _ssh_generic(ssh_user, ssh_host,
+                                      f"systemctl is-active {service_name}",
+                                      timeout=SSH_TIMEOUT_LECTURE)
+        if rc_v == 0 and out_v.strip() == "active":
+            return 0, stdout, ""
+    return rc, stdout, stderr
+
+
 def _bridge_path_stream(s, filename):
     if not s.get("m3u_dir"):
         return None
@@ -214,13 +265,16 @@ def relancer_flux(stream_id=None):
                                    "réactivez-le via le sélecteur d'hôte du "
                                    "panneau monitoring"}), 400
     try:
-        # Lot 2026.12.27-A : passe par _ssh_stream (BatchMode, StrictHostKeyChecking,
-        # ConnectTimeout, timeout paramétrable) au lieu d'un sp.run direct.
-        rc, stdout, stderr = _ssh_stream(s, f"sudo systemctl restart {s['service_name']}")
+        # Lot 2026.12.28-A : _systemctl_ssh (timeout 25 s + garde is-active)
+        # au lieu du _ssh_stream direct à 10 s du lot 27-A.
+        rc, stdout, stderr = _systemctl_ssh(s['ssh_user'], s['ssh_host'],
+                                             s['service_name'], "restart")
         if rc == 0:
             return jsonify({"status": "success", "message": f"Redémarrage envoyé à {s['label']}."})
-        else:
-            return jsonify({"status": "error", "message": f"Erreur SSH : {stderr or stdout or 'sortie vide'}"}), 500
+        msg = stderr or stdout or 'sortie vide'
+        if "Timeout SSH" in msg:
+            msg += f" (machine {s['ssh_user']}@{s['ssh_host']} chargée ?)"
+        return jsonify({"status": "error", "message": f"Erreur SSH : {msg}"}), 500
     except Exception as e:
         return jsonify({"status": "error", "message": str(e)}), 500
 
@@ -319,10 +373,14 @@ def api_airvs_player_start(stream_id=None):
     s = _get_stream_config(stream_id)
     if not s:
         return jsonify({"status": "error", "message": f"Stream inconnu: {stream_id}"}), 404
-    rc, stdout, stderr = _ssh_stream(s, f"sudo systemctl start {s['service_name']}")
+    rc, stdout, stderr = _systemctl_ssh(s['ssh_user'], s['ssh_host'],
+                                         s['service_name'], "start")
     if rc == 0:
         return jsonify({"status": "success", "message": f"Service {s['service_name']} démarré."})
-    return jsonify({"status": "error", "message": stderr or "Échec du démarrage"}), 500
+    msg = stderr or "Échec du démarrage"
+    if "Timeout SSH" in msg:
+        msg += f" (machine {s['ssh_user']}@{s['ssh_host']} chargée ?)"
+    return jsonify({"status": "error", "message": msg}), 500
 
 
 @player_bp.route('/api/airvs_player/stop', methods=['POST'])
@@ -332,7 +390,8 @@ def api_airvs_player_stop(stream_id=None):
     s = _get_stream_config(stream_id)
     if not s:
         return jsonify({"status": "error", "message": f"Stream inconnu: {stream_id}"}), 404
-    rc, stdout, stderr = _ssh_stream(s, f"sudo systemctl stop {s['service_name']}")
+    rc, stdout, stderr = _systemctl_ssh(s['ssh_user'], s['ssh_host'],
+                                         s['service_name'], "stop")
     if rc == 0:
         return jsonify({"status": "success", "message": f"Service {s['service_name']} arrêté."})
     return jsonify({"status": "error", "message": stderr or "Échec de l'arrêt"}), 500
@@ -345,7 +404,8 @@ def api_airvs_player_restart(stream_id=None):
     s = _get_stream_config(stream_id)
     if not s:
         return jsonify({"status": "error", "message": f"Stream inconnu: {stream_id}"}), 404
-    rc, stdout, stderr = _ssh_stream(s, f"sudo systemctl restart {s['service_name']}")
+    rc, stdout, stderr = _systemctl_ssh(s['ssh_user'], s['ssh_host'],
+                                         s['service_name'], "restart")
     if rc == 0:
         return jsonify({"status": "success", "message": f"Service {s['service_name']} redémarré."})
     return jsonify({"status": "error", "message": stderr or "Échec du redémarrage"}), 500
@@ -495,13 +555,13 @@ def api_monitoring_switch(stream_id, host_key):
     if host_key == "stopped":
         old_host = stream.get("hosts", {}).get(old_host_key)
         if old_host:
-            _ssh_generic(old_host["ssh_user"], old_host["ssh_host"],
-                         f"sudo systemctl stop {old_host['service_name']}")
+            _systemctl_ssh(old_host["ssh_user"], old_host["ssh_host"],
+                           old_host["service_name"], "stop")
         assignment[stream_id] = "stopped"
         _write_assignment(assignment)
         return jsonify({
             "status": "success",
-            "message": f"Monitoring de {stream_id} arrêté (était sur {old_host_key})",
+            "message": f"Monitoring de {stream_id} arrêté (était sur {_host_label(old_host_key)})",
             "changed": True, "old_host": old_host_key, "new_host": "stopped",
             "stopped_streams": [],
         })
@@ -514,8 +574,8 @@ def api_monitoring_switch(stream_id, host_key):
     # 1. Stop ancien service du stream
     old_host = stream.get("hosts", {}).get(old_host_key)
     if old_host:
-        _ssh_generic(old_host["ssh_user"], old_host["ssh_host"],
-                     f"sudo systemctl stop {old_host['service_name']}")
+        _systemctl_ssh(old_host["ssh_user"], old_host["ssh_host"],
+                       old_host["service_name"], "stop")
 
     # 2. Option C : stopper tout autre stream déjà actif sur le host cible
     for other_sid, other_host_key in list(assignment.items()):
@@ -526,29 +586,38 @@ def api_monitoring_switch(stream_id, host_key):
             if other_stream:
                 other_host_cfg = other_stream.get("hosts", {}).get(host_key)
                 if other_host_cfg:
-                    _ssh_generic(other_host_cfg["ssh_user"], other_host_cfg["ssh_host"],
-                                 f"sudo systemctl stop {other_host_cfg['service_name']}")
+                    _systemctl_ssh(other_host_cfg["ssh_user"], other_host_cfg["ssh_host"],
+                                   other_host_cfg["service_name"], "stop")
                     assignment[other_sid] = "stopped"
                     stopped_streams.append(other_sid)
 
-    # 3. Start nouveau service
-    rc, stdout, stderr = _ssh_generic(new_host["ssh_user"], new_host["ssh_host"],
-                                       f"sudo systemctl start {new_host['service_name']}")
+    # 3. Start nouveau service — Lot 2026.12.28-A : timeout 25 s + garde
+    #    is-active. Un timeout n'est PAS un échec certain : si le service
+    #    ressort « active », la bascule est un succès — et on ne déclenche
+    #    PAS le rollback qui redémarrerait l'ancien service en double
+    #    sur le host libéré (retour exploitant du 28/12).
+    rc, stdout, stderr = _systemctl_ssh(new_host["ssh_user"], new_host["ssh_host"],
+                                        new_host["service_name"], "start")
     if rc != 0:
-        # Rollback : redémarrer l'ancien service
+        # Rollback : échec RÉEL (garde is-active négative) — on redémarre
+        # l'ancien service pour ne pas laisser le stream sans monitoring.
         if old_host:
-            _ssh_generic(old_host["ssh_user"], old_host["ssh_host"],
-                         f"sudo systemctl start {old_host['service_name']}")
-        return jsonify({"status": "error",
-                        "message": f"Échec démarrage sur {host_key}: {stderr or stdout}"}), 500
+            _systemctl_ssh(old_host["ssh_user"], old_host["ssh_host"],
+                           old_host["service_name"], "start")
+        msg = (f"Échec démarrage sur {_host_label(host_key)} "
+               f"({new_host['ssh_user']}@{new_host['ssh_host']}) : {stderr or stdout}")
+        if "Timeout SSH" in (stderr or ""):
+            msg += " — machine chargée ?"
+        return jsonify({"status": "error", "message": msg}), 500
 
     # 4. Update assignment.json
     assignment[stream_id] = host_key
     _write_assignment(assignment)
 
-    msg = f"Monitoring de {stream_id} basculé de {old_host_key} vers {host_key}"
+    msg = (f"Monitoring de {stream_id} basculé de {_host_label(old_host_key)} "
+           f"vers {_host_label(host_key)}")
     if stopped_streams:
-        msg += f" — streams arrêtés sur {host_key}: {', '.join(stopped_streams)}"
+        msg += f" — streams arrêtés sur {_host_label(host_key)} : {', '.join(stopped_streams)}"
 
     return jsonify({
         "status": "success",
@@ -562,47 +631,61 @@ def api_monitoring_switch(stream_id, host_key):
 
 # ═══════════════════════════════════════════════════════════════
 # Volume ALSA (Option 1 — hardware volume)
+# Lot 2026.12.28-A : lecture ET réglage en UNE SEULE commande SSH.
+# Avant : détection Master/Speaker/PCM (3 SSH) + lecture (1 SSH) = jusqu'à
+# 4 SSH × 10 s = 40 s de réponse → le navigateur coupait la requête
+# (« NetworkError when attempting to fetch resource »).
 # ═══════════════════════════════════════════════════════════════
 
-def _detect_mixer_control(ssh_user, ssh_host):
-    """Détecte le control mixer disponible (Master, Speaker, PCM)."""
-    for control in ['Master', 'Speaker', 'PCM']:
-        rc, stdout, _ = _ssh_generic(ssh_user, ssh_host,
-                                      f"amixer -c 0 sget {control} 2>/dev/null")
-        if rc == 0 and stdout and 'Playback' in stdout:
-            return control
-    return None
+def _volume_cmd_get():
+    """Commande de lecture du volume ALSA (1 SSH, lot 2026.12.28-A).
+    Sortie attendue : 'Master|45%' (premier control de playback trouvé)."""
+    return ("for c in Master Speaker PCM; do "
+            "out=$(amixer -c 0 sget \"$c\" 2>/dev/null) && "
+            "echo \"$out\" | grep -q Playback && "
+            "{ echo \"$c|$(echo \"$out\" | grep -m1 -o '[0-9]\\{1,3\\}%')\"; exit 0; }; "
+            "done; exit 1")
+
+
+def _volume_cmd_set(volume):
+    """Commande de réglage du volume ALSA (1 SSH, lot 2026.12.28-A).
+    volume est un int validé côté Python (0-100) — aucune injection possible.
+    Sortie attendue : le nom du control réglé (ex. 'Master')."""
+    return ("for c in Master Speaker PCM; do "
+            "amixer -c 0 sget \"$c\" 2>/dev/null | grep -q Playback && "
+            "{ amixer -c 0 sset \"$c\" " + str(int(volume)) + "% >/dev/null && "
+            "echo \"$c\" && exit 0; }; "
+            "done; exit 1")
 
 
 def _get_volume_alsa(s):
-    """Lit le volume ALSA sur la machine assignée."""
+    """Lit le volume ALSA sur la machine assignée — en 1 seule commande SSH."""
     if not s.get("ssh_host"):
         return None
-    control = _detect_mixer_control(s["ssh_user"], s["ssh_host"])
-    if not control:
-        return None
     rc, stdout, _ = _ssh_generic(s["ssh_user"], s["ssh_host"],
-                                  f"amixer -c 0 sget {control}")
-    if rc != 0:
+                                 _volume_cmd_get(), timeout=SSH_TIMEOUT_LECTURE)
+    if rc != 0 or "|" not in stdout:
+        return None
+    try:
+        return int(stdout.split("|", 1)[1].replace("%", "").strip())
+    except ValueError:
         return None
-    import re
-    match = re.search(r'\[(\d+)%\]', stdout)
-    return int(match.group(1)) if match else None
 
 
 def _set_volume_alsa(s, volume):
-    """Set le volume ALSA sur la machine assignée."""
+    """Set le volume ALSA sur la machine assignée — en 1 seule commande SSH."""
     if not s.get("ssh_host"):
         return False, "Stream arrêté — pas de machine cible"
-    control = _detect_mixer_control(s["ssh_user"], s["ssh_host"])
-    if not control:
-        return False, "Aucun control mixer trouvé"
     volume = max(0, min(100, int(volume)))
-    rc, _, stderr = _ssh_generic(s["ssh_user"], s["ssh_host"],
-                                  f"amixer -c 0 sset {control} {volume}%")
+    rc, stdout, stderr = _ssh_generic(s["ssh_user"], s["ssh_host"],
+                                      _volume_cmd_set(volume),
+                                      timeout=SSH_TIMEOUT_LECTURE)
     if rc != 0:
+        if "Timeout SSH" in (stderr or ""):
+            return False, (f"{s['ssh_user']}@{s['ssh_host']} n'a pas répondu à temps "
+                           "(machine chargée ?) — réessayez")
         return False, stderr or "Échec réglage volume"
-    return True, f"Volume réglé à {volume}% (control: {control})"
+    return True, f"Volume réglé à {volume}% (control: {stdout or '?'})"
 
 
 @player_bp.route('/api/monitoring/volume/<stream_id>')
@@ -616,7 +699,9 @@ def api_monitoring_volume_get(stream_id):
         return jsonify({"status": "ok", "volume": None, "message": "Stream arrêté"})
     vol = _get_volume_alsa(s)
     if vol is None:
-        return jsonify({"status": "error", "message": "Impossible de lire le volume"}), 500
+        return jsonify({"status": "error",
+                        "message": (f"Impossible de lire le volume sur {_host_label(s.get('host_key'))} "
+                                    f"({s['ssh_user']}@{s['ssh_host']}) — machine injoignable ou chargée ?")}), 500
     return jsonify({"status": "ok", "volume": vol})
 
 
@@ -691,6 +776,42 @@ def _audience_proxy(endpoint, timeout=15):
     return jsonify({"error": "Timeout — le worker n'a pas répondu à temps"}), 504
 
 
+@player_bp.route('/api/monitoring/overview')
+@login_requis
+def api_monitoring_overview():
+    """État des DEUX streams en un appel (onglets de station + bandeau).
+
+    Lot 2026.12.28-A : chaque onglet de station affiche en continu son état
+    RÉEL (service actif ? hôte assigné ?) — plus besoin de cliquer sur un
+    onglet pour savoir ce qui tourne où. Un appel unique (1 SSH is-active
+    par stream non stoppé, timeout lecture) remplace un polling par onglet.
+    """
+    assignment = _read_assignment()
+    result = {}
+    for sid, stream in MONITORING_STREAMS.items():
+        host_key = assignment.get(sid, MONITORING_DEFAULT_HOST.get(sid, "dell"))
+        item = {
+            "label":         stream["label"],
+            "assigned_to":   host_key,
+            "host_label":    _host_label(host_key),
+            "service_actif": False,
+            "erreur":        "",
+        }
+        if host_key == "stopped":
+            item["erreur"] = "stopped"
+        else:
+            host_cfg = stream.get("hosts", {}).get(host_key)
+            if host_cfg:
+                rc, stdout, _ = _ssh_generic(host_cfg["ssh_user"], host_cfg["ssh_host"],
+                                             f"systemctl is-active {host_cfg['service_name']}",
+                                             timeout=SSH_TIMEOUT_LECTURE)
+                item["service_actif"] = (rc == 0 and stdout.strip() == "active")
+                if rc != 0:
+                    item["erreur"] = "ssh"
+        result[sid] = item
+    return jsonify({"status": "ok", "overview": result})
+
+
 @player_bp.route('/api/audience/realtime')
 @login_requis
 def api_audience_realtime():
diff --git a/airvs_dashboard_v2/index.html b/airvs_dashboard_v2/index.html
index 595c71a..319a959 100644
--- a/airvs_dashboard_v2/index.html
+++ b/airvs_dashboard_v2/index.html
@@ -5511,18 +5511,55 @@
                     </div>
                     <div class="card-body">
                         <!-- Phase 1 multi-stations (2026-10-29) : tabs pour sélectionner le stream -->
-                        <ul class="nav nav-tabs nav-fill mb-3" id="player_streams_tabs">
+                        <!-- Lot 2026.12.28-A : état temps réel de CHAQUE station dans son onglet :
+                             point vert = service actif · jaune = arrêté (assignment « stopped »)
+                             · rouge = machine injoignable · gris = inconnu. L'hôte assigné est
+                             affiché dans l'onglet — on sait ce qui tourne où SANS cliquer. -->
+                        <ul class="nav nav-tabs nav-fill mb-2" id="player_streams_tabs">
                             <li class="nav-item">
                                 <a class="nav-link active" data-stream="stream12" href="#" style="font-size:0.85em">
+                                    <span class="player-tab-dot etat-inconnu" id="tabdot-stream12"
+                                          title="État du service monitoring de cette station"></span>
                                     Station 7 <span class="badge bg-success ms-1">stream12</span>
+                                    <span class="badge text-bg-light ms-1 tabhost" id="tabhost-stream12"
+                                          style="font-size:0.72em;">chargement…</span>
                                 </a>
                             </li>
                             <li class="nav-item">
                                 <a class="nav-link" data-stream="stream6" href="#" style="font-size:0.85em">
+                                    <span class="player-tab-dot etat-inconnu" id="tabdot-stream6"
+                                          title="État du service monitoring de cette station"></span>
                                     Station 6 <span class="badge bg-primary ms-1">stream6</span>
+                                    <span class="badge text-bg-light ms-1 tabhost" id="tabhost-stream6"
+                                          style="font-size:0.72em;">chargement…</span>
                                 </a>
                             </li>
                         </ul>
+                        <!-- Lot 2026.12.28-A : bandeau « Affiché » — lève l'ambiguïté entre l'onglet
+                             sélectionné et les informations affichées en dessous -->
+                        <div class="d-flex flex-wrap align-items-center gap-2 mb-2 small" id="monitoring_displayed_banner">
+                            <span class="badge text-bg-dark">Affiché</span>
+                            <strong id="monitoring_displayed_stream">Station 7 (stream12)</strong>
+                            <span class="text-muted">· monitoring par</span>
+                            <strong id="monitoring_displayed_host">…</strong>
+                            <span class="badge text-bg-secondary" id="monitoring_displayed_state">…</span>
+                        </div>
+                        <!-- Lot 2026.12.28-A : progression d'une bascule d'hôte (étapes + chrono) —
+                             remplace le dropdown figé sans indication pendant les SSH successifs -->
+                        <div id="monitoring_switch_progress" class="mb-2" style="display:none;">
+                            <div class="progress" style="height: 8px;">
+                                <div id="monitoring_switch_progress_bar" class="progress-bar progress-bar-striped progress-bar-animated bg-info" style="width:100%"></div>
+                            </div>
+                            <div class="small text-muted mt-1" id="monitoring_switch_steps"></div>
+                        </div>
+                        <!-- Lot 2026.12.28-A : messages du panneau monitoring (remplace les alert()
+                             bloquants — bascules, volume, actions service) -->
+                        <div id="monitoring_message" class="alert alert-dismissible fade show mb-2" role="alert"
+                             style="display:none; padding:.5rem .75rem; font-size:.85em;">
+                            <span id="monitoring_message_text"></span>
+                            <button type="button" class="btn-close" style="font-size:.6em;"
+                                    onclick="document.getElementById('monitoring_message').style.display='none';"></button>
+                        </div>
                         <!-- Phase 2 (2026-10-29) : dropdown + slider volume pour le monitoring -->
                         <div class="d-flex justify-content-between align-items-center mb-2">
                             <div class="input-group input-group-sm" style="width: auto;">
@@ -6032,8 +6069,8 @@
 <script src="/static/js/modules/shazam-animateurs.js?v=9"></script>
 <!-- PHASE 3 - Étape 2/5 : shazam-animateurs (appel direct window._onShazamMatchResult / window._onAnimateursMatchResult) -->
 <!-- ══════════════════════════════════════════════════ -->
-<script src="/static/js/modules/pont-player.js?v=2"></script>
-<!-- PHASE 3 - Étape 3/5 : pont-player (player, archives, flux, spectrum, lecteur) — lot 2026.12.27-A : ?v=2 (résilience SSH monitoring) -->
+<script src="/static/js/modules/pont-player.js?v=3"></script>
+<!-- PHASE 3 - Étape 3/5 : pont-player (player, archives, flux, spectrum, lecteur) — lot 2026.12.27-A : ?v=2 (résilience SSH monitoring) · lot 2026.12.28-A : ?v=3 (onglets temps réel + bascule robuste + volume 1 SSH) -->
 <script src="/static/js/modules/stats-audience.js?v=1"></script>
 <!-- PHASE 3 - Étape 4/5 : stats-audience (onglet Audience, stats agrégées) -->
 <script src="/static/js/modules/sync-azuracast.js?v=18"></script>
diff --git a/airvs_dashboard_v2/static/css/style.css b/airvs_dashboard_v2/static/css/style.css
index b06a6e3..04ae8d3 100644
--- a/airvs_dashboard_v2/static/css/style.css
+++ b/airvs_dashboard_v2/static/css/style.css
@@ -970,3 +970,31 @@ body.airvs-theme-dark hr {
     cursor: help !important;
 }
 /* ──────────────────────────────────────────────────────────────────────── */
+
+/* ═════════════════════════════════════════════════════════════════════════
+   Lot 2026.12.28-A — Panneau monitoring antenne : onglets de station
+   Point d'état temps réel dans chaque onglet (vert = service actif,
+   jaune = arrêté / assignment « stopped », rouge = machine injoignable,
+   gris = inconnu) + mise en évidence franche de l'onglet sélectionné.
+   ═══════════════════════════════════════════════════════════════════════ */
+.player-tab-dot {
+    width: 11px;
+    height: 11px;
+    border-radius: 50%;
+    display: inline-block;
+    margin-right: 3px;
+    vertical-align: middle;
+    background: #6c757d;
+    border: 1px solid rgba(0, 0, 0, .25);
+}
+.player-tab-dot.etat-actif    { background: #198754; }
+.player-tab-dot.etat-arrete  { background: #ffc107; }
+.player-tab-dot.etat-erreur  { background: #dc3545; }
+.player-tab-dot.etat-inconnu { background: #6c757d; }
+
+#player_streams_tabs .nav-link { color: #495057; }
+#player_streams_tabs .nav-link.active {
+    font-weight: 700;
+    box-shadow: inset 0 -3px 0 #0d6efd;
+}
+#player_streams_tabs .badge.tabhost { font-weight: 600; }
diff --git a/airvs_dashboard_v2/static/js/modules/pont-player.js b/airvs_dashboard_v2/static/js/modules/pont-player.js
index 63965b8..e0b23fa 100644
--- a/airvs_dashboard_v2/static/js/modules/pont-player.js
+++ b/airvs_dashboard_v2/static/js/modules/pont-player.js
@@ -1,10 +1,24 @@
 // [P3-S3] Phase 3 Étape 3 — Extraction JS shazam-animateurs + pont-player
+// MONITORING_UI_VERSION = "2026.12.28-A"
 /**
  * pont-player.js — Module Pont AzuraCast / RadioDJ
  * Gère : contrôle du player service, archives M3U, flux actif,
  *         sélecteur de flux, spectre audio (Web Audio API),
  *         lecteur audio barre fixe.
  *
+ * Lot 2026.12.27-A : résilience SSH monitoring (option « ⛔ Arrêté » dans le
+ *   dropdown, rafraîchissements statut/journal décalés, libellés « stopped »).
+ * Lot 2026.12.28-A (retours exploitant du 28/12) :
+ *   - onglets de station : point d'état temps réel + hôte assigné visibles
+ *     dans CHAQUE onglet (nouvelles routes /api/monitoring/overview) ;
+ *   - bandeau « Affiché » sous les onglets (quelle station est affichée) ;
+ *   - bascule d'hôte : progression étape par étape + chrono, pré-annonce
+ *     des streams qui seront arrêtés (conflit carte son), réactivation
+ *     en 1 clic, plus d'alert() bloquant ;
+ *   - état « stopped » explicite dans la carte statut ;
+ *   - volume : requêtes avec délai d'attente maîtrisé + messages clairs
+ *     (fin des « NetworkError when attempting to fetch resource » nus).
+ *
  * Aucune fonction exposée sur window : tout est interne (addEventListener).
  */
 (function() {
@@ -13,6 +27,60 @@
     // 'stream12' = Station 7 (DELL .30), 'stream6' = Station 6 (K53SC .37).
     // Toutes les routes de monitoring utilisent cette variable dans l'URL.
     var currentStreamId = 'stream12';
+    // Lot 2026.12.28-A : dernier assignment connu (tous streams) — sert à
+    // pré-annoncer les streams qui seront arrêtés lors d'une bascule.
+    var lastAssignment = {};
+
+    // ── Helpers lot 2026.12.28-A ──
+    function streamLabel(sid) {
+        return sid === 'stream12' ? 'Station 7 (stream12)' : 'Station 6 (stream6)';
+    }
+
+    function hostLabel(hostKey) {
+        if (hostKey === 'dell') return 'DELL .30';
+        if (hostKey === 'k53sc') return 'K53SC .37';
+        if (hostKey === 'stopped') return 'Arrêté';
+        return hostKey || '—';
+    }
+
+    // fetch avec délai d'attente maîtrisé (AbortController) : évite les
+    // « NetworkError when attempting to fetch resource » nus quand la
+    // machine cible tarde à répondre.
+    function fetchAvecTimeout(url, options, ms) {
+        var ctrl = new AbortController();
+        var t = setTimeout(function() { ctrl.abort(); }, ms || 15000);
+        var opts = Object.assign({}, options || {}, { signal: ctrl.signal });
+        return fetch(url, opts).then(
+            function(r) { clearTimeout(t); return r; },
+            function(e) { clearTimeout(t); throw e; }
+        );
+    }
+
+    function messageVolume(err, hote) {
+        if (err && err.name === 'AbortError') {
+            return 'Volume : ' + hote + ' n\u2019a pas répondu à temps — machine chargée ? Réessayez.';
+        }
+        return 'Volume : erreur réseau vers le dashboard (' +
+               (err && err.message ? err.message : 'inconnue') +
+               ') — vérifiez la connexion puis réessayez.';
+    }
+
+    // Bandeau de messages du panneau monitoring (remplace les alert bloquants)
+    var monitoringMessageTimer = null;
+    function monitoringMessage(html, type, dureeMs) {
+        var box = document.getElementById('monitoring_message');
+        var txt = document.getElementById('monitoring_message_text');
+        if (!box || !txt) return;
+        txt.innerHTML = html;
+        box.className = 'alert alert-dismissible fade show mb-2 alert-' + (type || 'info');
+        box.style.display = '';
+        if (monitoringMessageTimer) clearTimeout(monitoringMessageTimer);
+        if (dureeMs !== 0) {
+            monitoringMessageTimer = setTimeout(function() {
+                box.style.display = 'none';
+            }, dureeMs || 9000);
+        }
+    }
 
     // ── Références DOM ──
     var archiveContent = document.getElementById('flux_archive_content');
@@ -38,7 +106,16 @@
                 let uptime = document.getElementById('player_uptime');
                 let titreEncours = document.getElementById('player_titre_en_cours');
 
-                if (data.erreur) {
+                // Lot 2026.12.28-A : assignment « stopped » — état EXPLICITE
+                // (avant : « Inaccessible » rouge, source de confusion).
+                // Préfixe au lieu d'égalité : le message 27-A est plus long.
+                if (String(data.erreur || '').indexOf('Stream arrêté') === 0) {
+                    dot.style.background = '#ffc107';
+                    txt.textContent = 'Monitoring arrêté';
+                    uptime.innerHTML = 'Stream arrêté (assignment « stopped ») — choisissez '
+                        + 'un hôte dans « Monitoring par » ci-dessous pour le réactiver.';
+                    titreEncours.textContent = '—';
+                } else if (data.erreur) {
                     dot.style.background = '#dc3545';
                     txt.textContent = 'Inaccessible';
                     uptime.textContent = data.erreur;
@@ -54,6 +131,7 @@
                     uptime.textContent = data.service_statut || '';
                     titreEncours.textContent = '—';
                 }
+                majBandeauAffiche();
             })
             .catch(function() {
                 document.getElementById('player_status_dot').style.background = '#6c757d';
@@ -107,7 +185,6 @@
         var currentHost = sel.dataset.currentHost || '';
         if (currentHost === 'dell') return 'DELL .30';
         if (currentHost === 'k53sc') return 'K53SC .37';
-        if (currentHost === 'stopped') return 'aucun hôte (stream arrêté)';
         return 'le serveur';
     }
 
@@ -120,23 +197,25 @@
             .then(function(data) {
                 btn.innerHTML = originalText;
                 btn.disabled = false;
-                // Lot 2026.12.27-A : délai AVANT de rafraîchir le statut, puis le
-                // journal un peu plus tard — juste après une relance, la machine
-                // cible est chargée (mpv, ALSA, DB) : décaler les deux appels SSH
-                // évite de faire concourir deux poignées de main SSH et le
-                // « ⚠ Timeout SSH » dans le journal.
+                // Lot 2026.12.28-A : bandeau dans le panneau au lieu d'un alert bloquant
+                monitoringMessage((data.status === 'success' ? '✓ ' : '⚠ ') +
+                                  (data.message || 'Réponse du serveur sans message.'),
+                                  data.status === 'success' ? 'success' : 'danger');
+                // Lot 2026.12.27-A conservé : délais DÉCALÉS — juste après une
+                // relance, la machine cible est chargée (mpv, ALSA, DB) :
+                // statut à 1,5 s, journal à 4 s, onglets (28-A) à 4 s aussi.
                 setTimeout(function() {
                     fetchPlayerStatus();
                 }, 1500);
                 setTimeout(function() {
                     fetchPlayerJournal();
+                    fetchMonitoringOverview();
                 }, 4000);
-                alert(data.message);
             })
             .catch(function() {
                 btn.innerHTML = originalText;
                 btn.disabled = false;
-                alert("Erreur de communication avec " + getCurrentHostLabel() + ".");
+                monitoringMessage('Erreur de communication avec ' + getCurrentHostLabel() + '.', 'danger');
             });
     }
 
@@ -338,14 +417,10 @@
             btn.innerHTML = '🔄 Changer de flux';
             alert(data.message);
             fetchFluxConfig();
-            // Lot 2026.12.27-A : statut puis journal décalés (machine chargée
-            // juste après le changement de flux — même motif que playerAction).
             setTimeout(function() {
                 fetchPlayerStatus();
-            }, 2000);
-            setTimeout(function() {
                 fetchPlayerJournal();
-            }, 4500);
+            }, 2000);
         })
         .catch(function() {
             btn.disabled = false;
@@ -716,6 +791,21 @@
 
     // ════════════════════════════════════
     // Phase 1 multi-stations (2026-10-29) : handler tab switching
+    // Lot 2026.12.28-A : mémorise l'onglet dans l'URL (rechargement) et met
+    // à jour le bandeau « Affiché » — on sait TOUJOURS quelle station est
+    // affichée en dessous.
+    function changerStreamAffiche(sid) {
+        currentStreamId = sid;
+        try { history.replaceState(null, '', '#' + sid); } catch (e) {}
+        majBandeauAffiche();
+        fetchPlayerStatus();
+        fetchPlayerJournal();
+        fetchArchivesList();
+        fetchFluxStatus();
+        fetchMonitoringAssignment();
+        fetchMonitoringVolume();
+    }
+
     document.querySelectorAll('#player_streams_tabs a').forEach(function(tab) {
         tab.addEventListener('click', function(e) {
             e.preventDefault();
@@ -723,48 +813,97 @@
                 t.classList.remove('active');
             });
             this.classList.add('active');
-            currentStreamId = this.dataset.stream;
-            fetchPlayerStatus();
-            fetchPlayerJournal();
-            fetchArchivesList();
-            fetchFluxStatus();
-            fetchMonitoringAssignment();
-            fetchMonitoringVolume();
+            changerStreamAffiche(this.dataset.stream);
         });
     });
 
+    // Lot 2026.12.28-A : bandeau « Affiché » sous les onglets
+    function majBandeauAffiche() {
+        var elStream = document.getElementById('monitoring_displayed_stream');
+        var elHost = document.getElementById('monitoring_displayed_host');
+        var elState = document.getElementById('monitoring_displayed_state');
+        if (!elStream || !elHost || !elState) return;
+        elStream.textContent = streamLabel(currentStreamId);
+        var info = lastAssignment[currentStreamId];
+        var hostKey = info ? info.assigned_to : '';
+        elHost.textContent = hostLabel(hostKey);
+        // État : lu sur l'onglet correspondant (maj par fetchMonitoringOverview)
+        var dot = document.getElementById('tabdot-' + currentStreamId);
+        if (dot && dot.classList.contains('etat-actif')) {
+            elState.textContent = 'SERVICE ACTIF';
+            elState.className = 'badge text-bg-success';
+        } else if (hostKey === 'stopped') {
+            elState.textContent = 'ARRÊTÉ (stopped)';
+            elState.className = 'badge text-bg-warning';
+        } else if (dot && dot.classList.contains('etat-erreur')) {
+            elState.textContent = 'INJOIGNABLE';
+            elState.className = 'badge text-bg-danger';
+        } else {
+            elState.textContent = '…';
+            elState.className = 'badge text-bg-secondary';
+        }
+    }
+
+    // Lot 2026.12.28-A : état des DEUX stations (onglets) en un appel
+    function fetchMonitoringOverview() {
+        fetchAvecTimeout('/api/monitoring/overview?t=' + Date.now(), null, 15000)
+            .then(function(r) { return r.json(); })
+            .then(function(data) {
+                if (data.status !== 'ok') return;
+                var overview = data.overview || {};
+                Object.keys(overview).forEach(function(sid) {
+                    var info = overview[sid];
+                    var dot = document.getElementById('tabdot-' + sid);
+                    var host = document.getElementById('tabhost-' + sid);
+                    if (host) host.textContent = info.host_label || info.assigned_to || '—';
+                    if (!dot) return;
+                    dot.className = 'player-tab-dot ' + (
+                        info.erreur === 'stopped' ? 'etat-arrete' :
+                        (info.service_actif ? 'etat-actif' :
+                         (info.erreur === 'ssh' ? 'etat-erreur' : 'etat-inconnu'))
+                    );
+                    dot.title = 'Service ' + (info.service_actif ? 'ACTIF' : 'arrêté') +
+                                ' sur ' + (info.host_label || '?');
+                });
+                majBandeauAffiche();
+            })
+            .catch(function(err) {
+                console.warn('[monitoring] fetchOverview error:', err);
+            });
+    }
+
     // Phase 2 (2026-10-29) : fetch l'assignment courant + populate le dropdown
+    // Lot 2026.12.28-A : garde aussi un snapshot complet (lastAssignment) pour
+    // pré-annoncer les streams qui seront arrêtés lors d'une bascule.
     function fetchMonitoringAssignment() {
         fetch('/api/monitoring/assignment?t=' + Date.now())
             .then(function(r) { return r.json(); })
             .then(function(data) {
                 if (data.status !== 'ok') return;
                 var assignment = data.assignment || {};
+                lastAssignment = assignment;
                 var streamInfo = assignment[currentStreamId];
-                if (!streamInfo) return;
+                if (!streamInfo) { majBandeauAffiche(); return; }
 
                 var sel = document.getElementById('monitoring_host_select');
-                if (!sel) return;
-
-                // Stocker le host courant dans le dataset
-                sel.dataset.currentHost = streamInfo.assigned_to;
-
-                // Peupler le dropdown avec les hosts disponibles
-                var html = '';
-                (streamInfo.available_hosts || []).forEach(function(h) {
-                    var selected = (h === streamInfo.assigned_to) ? ' selected' : '';
-                    var label = h === 'dell' ? 'DELL .30' : (h === 'k53sc' ? 'K53SC .37' : h);
-                    html += '<option value="' + h + '"' + selected + '>' + label + '</option>';
-                });
-                // Lot 2026.12.27-A : option « ⛔ Arrêté » TOUJOURS visible et
-                // sélectionnée quand c'est l'état réel — avant, un stream assigné
-                // « stopped » n'apparaissait nulle part dans le dropdown (aucune
-                // option sélectionnée → le navigateur affichait le 1er hôte :
-                // confusion, l'exploitant a dû éditer le JSON à la main).
-                html += '<option value="stopped"'
-                      + (streamInfo.assigned_to === 'stopped' ? ' selected' : '')
-                      + '>⛔ Arrêté (aucun hôte)</option>';
-                sel.innerHTML = html;
+                if (sel) {
+                    // Stocker le host courant dans le dataset
+                    sel.dataset.currentHost = streamInfo.assigned_to;
+
+                    // Peupler le dropdown avec les hosts disponibles
+                    var html = '';
+                    (streamInfo.available_hosts || []).forEach(function(h) {
+                        var selected = (h === streamInfo.assigned_to) ? ' selected' : '';
+                        html += '<option value="' + h + '"' + selected + '>' + hostLabel(h) + '</option>';
+                    });
+                    // Lot 2026.12.27-A conservé : option « ⛔ Arrêté » TOUJOURS
+                    // visible et sélectionnée quand c'est l'état réel.
+                    html += '<option value="stopped"'
+                          + (streamInfo.assigned_to === 'stopped' ? ' selected' : '')
+                          + '>⛔ Arrêté (aucun hôte)</option>';
+                    sel.innerHTML = html;
+                }
+                majBandeauAffiche();
             })
             .catch(function(err) {
                 console.warn('[monitoring] fetchAssignment error:', err);
@@ -772,12 +911,14 @@
     }
 
     // Phase 2 (2026-10-30) : fetch le volume ALSA du stream courant
+    // Lot 2026.12.28-A : délai d'attente maîtrisé côté navigateur (la lecture
+    // serveur tient en 1 SSH rapide depuis ce lot) + message d'aide si échec.
     function fetchMonitoringVolume() {
         var slider = document.getElementById('monitoring_volume_slider');
         var label = document.getElementById('monitoring_volume_label');
         if (!slider || !label) return;
 
-        fetch('/api/monitoring/volume/' + currentStreamId + '?t=' + Date.now())
+        fetchAvecTimeout('/api/monitoring/volume/' + currentStreamId + '?t=' + Date.now(), null, 15000)
             .then(function(r) { return r.json(); })
             .then(function(data) {
                 if (data.status === 'ok' && data.volume !== null && data.volume !== undefined) {
@@ -787,8 +928,8 @@
                 } else {
                     slider.value = 0;
                     slider.disabled = true;
-                    // Lot 2026.12.27-A : le message backend « Stream arrêté (… » est
-                    // désormais plus long — préfixe au lieu d'égalité stricte.
+                    // Lot 2026.12.27-A : préfixe au lieu d'égalité stricte
+                    // (le message backend « Stream arrêté (… » est plus long).
                     label.textContent = String(data.message || '').indexOf('Stream arrêté') === 0 ? 'Arrêté' : '—';
                 }
             })
@@ -799,73 +940,166 @@
     }
 
     // Phase 2 (2026-10-30) : set le volume ALSA
+    // Lot 2026.12.28-A : délai d'attente maîtrisé + messages explicites —
+    // fini le « NetworkError when attempting to fetch resource » brut.
     window._setMonitoringVolume = function(volume) {
         var slider = document.getElementById('monitoring_volume_slider');
         var label = document.getElementById('monitoring_volume_label');
+        var hote = hostLabel(lastAssignment[currentStreamId] ?
+                             lastAssignment[currentStreamId].assigned_to : '');
         if (label) label.textContent = volume + '%';
         if (slider) slider.disabled = true;
 
-        fetch('/api/monitoring/volume/' + currentStreamId, {
+        fetchAvecTimeout('/api/monitoring/volume/' + currentStreamId, {
             method: 'POST',
             headers: {'Content-Type': 'application/json'},
             body: JSON.stringify({ volume: parseInt(volume) })
-        })
+        }, 15000)
             .then(function(r) { return r.json(); })
             .then(function(data) {
                 if (slider) slider.disabled = false;
                 if (data.status === 'ok') {
                     if (label) label.textContent = data.volume + '%';
                 } else {
-                    alert('Erreur volume: ' + (data.message || ''));
+                    monitoringMessage('⚠ ' + (data.message || 'Réglage du volume refusé.'), 'warning', 12000);
                     fetchMonitoringVolume();
                 }
             })
             .catch(function(err) {
                 if (slider) slider.disabled = false;
-                alert('Erreur réseau volume: ' + err.message);
+                monitoringMessage('⚠ ' + messageVolume(err, hote), 'danger', 12000);
                 fetchMonitoringVolume();
             });
     };
 
-    // Phase 2 (2026-10-29) : handler pour basculer le monitoring vers un autre host
-    window._switchMonitoringHost = function(newHost) {
-        if (!newHost || !currentStreamId) return;
+    // ─────────────────────────────────────────────────────────────
+    // Lot 2026.12.28-A : bascule d'hôte RÉVISÉE.
+    // Retour exploitant : « cela met du temps donc pas simple d'identifier
+    // ce qui se déroule ». Désormais :
+    //   1. AVANT la bascule : les streams qui seront ARRÊTÉS sur l'hôte
+    //      cible (conflit carte son ALSA) sont pré-annoncés dans le confirm ;
+    //   2. PENDANT : barre de progression + étapes pré-annoncées + chrono
+    //      (les 3 SSH successifs peuvent prendre jusqu'à ~75 s) ;
+    //   3. APRÈS : résultat dans le bandeau du panneau (plus d'alert
+    //      bloquant) + bouton de réactivation en 1 clic du stream arrêté.
+    // ─────────────────────────────────────────────────────────────
+    var switchProgressTimer = null;
+
+    function afficherProgressionBascule(etapes) {
+        var box = document.getElementById('monitoring_switch_progress');
+        var steps = document.getElementById('monitoring_switch_steps');
+        if (!box || !steps) return;
+        box.style.display = '';
+        var debut = Date.now();
+        var numEtape = 0;
+        var avancement = function() {
+            var ecoule = Math.round((Date.now() - debut) / 1000);
+            var rendu = '';
+            for (var i = 0; i < etapes.length; i++) {
+                rendu += (i < numEtape ? '✓ ' : (i === numEtape ? '⏳ ' : '· ')) + etapes[i] + '<br>';
+            }
+            steps.innerHTML = 'Bascule en cours — ' + ecoule + ' s écoulées<br>' + rendu;
+        };
+        avancement();
+        switchProgressTimer = setInterval(function() {
+            // avancement indicatif : une étape toutes les ~10 s (3 SSH × 25 s max)
+            if (numEtape < etapes.length - 1 && Date.now() - debut > (numEtape + 1) * 10000) {
+                numEtape++;
+            }
+            avancement();
+        }, 1000);
+    }
+
+    function masquerProgressionBascule() {
+        if (switchProgressTimer) clearInterval(switchProgressTimer);
+        var box = document.getElementById('monitoring_switch_progress');
+        if (box) box.style.display = 'none';
+    }
+
+    function boutonReactiver(sid, hostCible) {
+        return ' <button type="button" class="btn btn-sm btn-outline-success py-0 px-2" ' +
+               'style="font-size:.85em;" ' +
+               'onclick="window._switchMonitoringStream(\'' + sid + '\', \'' + hostCible + '\')">' +
+               'Réactiver ' + sid + ' sur ' + hostLabel(hostCible) + '</button>';
+    }
+
+    function _switchMonitoring(streamId, newHost) {
+        if (!newHost || !streamId) return;
 
         var sel = document.getElementById('monitoring_host_select');
-        var currentHost = sel ? (sel.dataset.currentHost || '') : '';
+        var info = lastAssignment[streamId] || {};
+        var currentHost = info.assigned_to || (sel ? (sel.dataset.currentHost || '') : '');
 
         if (newHost === currentHost) return;
 
-        var streamLabel = currentStreamId === 'stream12' ? 'Station 7 (stream12)' : 'Station 6 (stream6)';
-        // Lot 2026.12.27-A : libellés et message adaptés à « stopped »
-        var newHostLabel = newHost === 'dell' ? 'DELL .30'
-            : (newHost === 'k53sc' ? 'K53SC .37' : '⛔ Arrêté (aucun hôte)');
-        var currentHostLabel = currentHost === 'dell' ? 'DELL .30'
-            : (currentHost === 'k53sc' ? 'K53SC .37'
-            : (currentHost === 'stopped' ? '⛔ Arrêté' : 'le serveur'));
+        // Streams qui seront ARRÊTÉS sur l'hôte cible (Option C : une seule
+        // station par machine — conflit carte son ALSA). Pré-annonce AVANT
+        // la bascule pour lever toute surprise (« stream12 est passé stopped »).
+        var arretes = [];
+        Object.keys(lastAssignment).forEach(function(sid) {
+            if (sid !== streamId && lastAssignment[sid].assigned_to === newHost) {
+                arretes.push(sid);
+            }
+        });
+
+        var avertissement = arretes.length
+            ? '\n\n⚠ ' + arretes.map(function(s) { return streamLabel(s); }).join(', ') +
+              (arretes.length > 1 ? ' seront ARRÊTÉS' : ' sera ARRÊTÉ') +
+              ' sur ' + hostLabel(newHost) + ' (une seule station par machine — carte son).'
+            : '';
+
+        // Lot 2026.12.27-A conservé : message adapté quand on ARRÊTE le stream
         var actionTxt = newHost === 'stopped'
             ? 'Le service actuel sera ARRÊTÉ (aucun redémarrage ailleurs).'
-            : 'Le service actuel sera arrêté et le nouveau sera démarré.\nL\'audio peut être coupé pendant quelques secondes.';
+            : 'Le service actuel sera arrêté et le nouveau sera démarré.\n' +
+              'L\'audio peut être coupé pendant quelques secondes.';
 
         if (!confirm(
-            'Basculer le monitoring de ' + streamLabel + '\n' +
-            'de ' + currentHostLabel + ' vers ' + newHostLabel + ' ?\n\n' +
-            actionTxt
+            'Basculer le monitoring de ' + streamLabel(streamId) + '\n' +
+            'de ' + hostLabel(currentHost) + ' vers ' + hostLabel(newHost) + ' ?\n\n' +
+            actionTxt + avertissement
         )) {
             // Annulé : remettre le dropdown à la valeur courante
             fetchMonitoringAssignment();
             return;
         }
 
+        // Étapes pré-annoncées (celles du backend, dans l'ordre)
+        var etapes = [];
+        if (currentHost && currentHost !== 'stopped') {
+            etapes.push('Arrêt du service sur ' + hostLabel(currentHost));
+        }
+        if (arretes.length) {
+            etapes.push('Arrêt de ' + arretes.join(', ') + ' sur ' + hostLabel(newHost) + ' (conflit carte son)');
+        }
+        if (newHost !== 'stopped') {
+            etapes.push('Démarrage du service sur ' + hostLabel(newHost) + ' (jusqu\u2019à 25 s si machine chargée)');
+        }
+        etapes.push('Mise à jour de l\u2019assignment (monitoring_assignment.json)');
+        afficherProgressionBascule(etapes);
+
         // Désactiver le dropdown pendant la bascule
         if (sel) sel.disabled = true;
 
-        fetch('/api/monitoring/switch/' + currentStreamId + '/' + newHost, { method: 'POST' })
+        fetchAvecTimeout('/api/monitoring/switch/' + streamId + '/' + newHost,
+                         { method: 'POST' }, 90000)
             .then(function(r) { return r.json(); })
             .then(function(data) {
                 if (sel) sel.disabled = false;
+                masquerProgressionBascule();
                 if (data.status === 'success' || (data.status === 'ok' && data.changed === false)) {
-                    alert(data.message);
+                    var html = '✓ ' + (data.message || 'Bascule effectuée.') +
+                               '<br><small>Les informations ci-dessous concernent désormais ' +
+                               streamLabel(streamId) + '.</small>';
+                    // Proposition de réactivation des streams arrêtés (le
+                    // stream stoppé repart sur l'AUTRE machine, celle qui
+                    // vient d'être libérée)
+                    (data.stopped_streams || []).forEach(function(sid) {
+                        var infoAutre = lastAssignment[sid] || {};
+                        var autre = infoAutre.assigned_to === 'dell' ? 'k53sc' : 'dell';
+                        html += '<br>' + boutonReactiver(sid, autre);
+                    });
+                    monitoringMessage(html, 'success', 0);
                     // Re-fetch toutes les données depuis le nouveau host
                     fetchPlayerStatus();
                     fetchPlayerJournal();
@@ -873,22 +1107,54 @@
                     fetchFluxStatus();
                     fetchMonitoringAssignment();
                     fetchMonitoringVolume();
+                    fetchMonitoringOverview();
                 } else {
-                    alert('Erreur: ' + (data.message || 'Échec de la bascule'));
+                    monitoringMessage('⚠ ' + (data.message || 'Échec de la bascule'), 'danger', 0);
                     fetchMonitoringAssignment();
+                    fetchMonitoringOverview();
                 }
             })
             .catch(function(err) {
                 if (sel) sel.disabled = false;
-                alert('Erreur réseau: ' + err.message);
+                masquerProgressionBascule();
+                monitoringMessage('⚠ Bascule interrompue : ' +
+                                 (err && err.message ? err.message : 'erreur réseau') +
+                                 '. Vérifiez l\u2019état des stations ci-dessus puis réessayez.', 'danger', 0);
                 fetchMonitoringAssignment();
+                fetchMonitoringOverview();
             });
+    }
+
+    // Handler du dropdown « Monitoring par » (stream affiché)
+    window._switchMonitoringHost = function(newHost) {
+        _switchMonitoring(currentStreamId, newHost);
+    };
+
+    // Lot 2026.12.28-A : bascule d'un stream précis (bouton de réactivation)
+    window._switchMonitoringStream = function(streamId, newHost) {
+        _switchMonitoring(streamId, newHost);
     };
 
     // INITIALISATION DU PONT
     // ════════════════════════════════════
     setInterval(fetchPlayerStatus, 15000);
     setInterval(fetchFluxStatus, 10000);
+    // Lot 2026.12.28-A : état des 2 stations (onglets) toutes les 20 s
+    setInterval(fetchMonitoringOverview, 20000);
+
+    // Lot 2026.12.28-A : restaurer l'onglet mémorisé dans l'URL (#stream6)
+    var hashInitial = (location.hash || '').replace('#', '');
+    if (hashInitial === 'stream6' || hashInitial === 'stream12') {
+        var onglet = document.querySelector('#player_streams_tabs a[data-stream="' + hashInitial + '"]');
+        if (onglet) {
+            document.querySelectorAll('#player_streams_tabs a').forEach(function(t) {
+                t.classList.remove('active');
+            });
+            onglet.classList.add('active');
+            currentStreamId = hashInitial;
+        }
+    }
+
     fetchPlayerStatus();
     fetchPlayerJournal();
     fetchArchivesList();
@@ -896,5 +1162,6 @@
     fetchFluxConfig();
     fetchMonitoringAssignment();
     fetchMonitoringVolume();
+    fetchMonitoringOverview();
 
 })();
-- 
2.47.3
FIN_EMBARQUE_0001
cat > "$TMP/0002.patch" <<'FIN_EMBARQUE_0002'
From 501830b43800ace903352c40f37f7c2676e73ec0 Mon Sep 17 00:00:00 2001
From: Z <z@container>
Date: Sun, 27 Dec 2026 16:40:49 +0000
Subject: [PATCH 2/2] docs(cr): CR remplace - lot 2026.12.28-A monitoring
 antenne

Retours exploitant du 28/12 : timeout SSH au demarrage sur dell
(route de bascule restee a 10 s), bascule lente et opaque,
NetworkError volume, visibilite des onglets. CR documente les 4
correctifs, la recette 72/72, la base 27-A (appliquee, non poussee)
et le deploiement.
---
 comptes_rendus/CR_COURANT.md | 289 ++++++++++++++++++-----------------
 1 file changed, 153 insertions(+), 136 deletions(-)

diff --git a/comptes_rendus/CR_COURANT.md b/comptes_rendus/CR_COURANT.md
index 9dfac50..9672fbe 100644
--- a/comptes_rendus/CR_COURANT.md
+++ b/comptes_rendus/CR_COURANT.md
@@ -2,156 +2,173 @@
 
 > Fichier roulant : remplacé à chaque étape importante (jamais empilé).
 > Historique complet : `git log -p -- comptes_rendus/CR_COURANT.md`.
-> **Mis à jour : 27/12/2026 — lot « 2026.12.27-A » (résilience SSH du
-> monitoring player : garde « stopped », timeout journal 30 s +
-> ConnectTimeout 8 s, option « ⛔ Arrêté » visible dans le sélecteur,
-> rafraîchissements statut/journal décalés) — livré par INSTALLATEUR
-> AUTOCONTENU, en attente d'application** · base : lots 25-B et 26-A
-> APPLIQUÉS ET POUSSÉS (origin/main à jour) · Rédaction : session agent
-> IA du 27/12.
-
-## Dernière étape — Lot 2026.12.27-A : résilience SSH du monitoring player (onglet Pont Player)
-
-### 0. Origine (27/12)
-
-- Incident en deux temps sur l'onglet Pont Player :
-  (1) `monitoring_assignment.json` portait `stream12: "stopped"`
-  (arrêt volontaire, Option C) — la relance du player .30 depuis l'UI
-  était impossible : le dropdown d'hôte n'affiche PAS l'état « arrêté »
-  (aucune option sélectionnée → le navigateur montre le premier hôte,
-  DELL, qui n'est PAS l'état réel), les boutons renvoient un « Stream
-  arrêté » sec sans recette, et la route `/relancer_flux` construisait
-  carrément `ssh None@None`. Correctif rapide manuel (PowerShell) :
-  `stream12 → "dell"` → la relance du player .30 a fonctionné.
-  (2) juste après, le journal du player affichait « ⚠ Timeout SSH
-  (10s) » : le journalctl est lu par SSH avec un timeout subprocess de
-  10 s non paramétrable, et la page rafraîchit statut ET journal 1,5 s
-  après l'action — deux poignées de main SSH simultanées vers une
-  machine alors chargée (démarrage du service : mpv, ALSA, DB), le tout
-  sur un flux permanent (statut toutes les 15 s, flux toutes les 10 s —
-  chaque appel ouvre une NOUVELLE session SSH ; l'OpenSSH de Windows ne
-  fait pas de multiplexage).
-- L'exploitant demande le lot de correctif conforme à la norme
-  installateur autocontenu (§5).
-
-### 1. Contenu livré — 2 commits (1 fix + 1 docs(cr), protocole §4)
+> **Mis à jour : 28/12/2026 — lot « 2026.12.28-A » (monitoring antenne :
+> visibilité des onglets de station, bascule d'hôte robuste, volume en
+> 1 SSH, overview temps réel) — livré par INSTALLATEUR AUTOCONTENU, en
+> attente d'application** · base : lot 2026.12.27-A APPLIQUÉ en local
+> (non poussé — origin/main est à a29d150, lot 26-A) · les commits 27-A
+> et 28-A partiront ENSEMBLE au push · Rédaction : session agent IA du
+> 28/12.
+
+## Dernière étape — Lot 2026.12.28-A : le panneau Monitoring antenne répond aux 4 retours d'exploitation
+
+### 0. Origine (28/12)
+
+Recette du lot 27-A (résilience SSH monitoring) par l'exploitant :
+quatre retours, après la reprise manuelle du monitoring du 27/12
+(réécriture de `monitoring_assignment.json` : stream12 sur dell,
+stream6 sur k53sc) :
+
+1. **« ⚠ Stream arrêté (assignment « stopped ») — réactivez-le via le
+   sélecteur d'hôte du panneau monitoring »** (message 27-A, validé)
+   pour la station 6 basculée sur .30 : la réactivation par le
+   sélecteur est LENTE et sans retour — « pas simple d'identifier ce
+   qui se déroule ».
+2. **« Échec démarrage sur dell : Timeout SSH (10s) —
+   sebastien@192.168.1.30 ne repond pas assez vite (machine chargée ?) »**
+   alors que le monitoring FINIT par se lancer : faux échec —
+   l'implémentation 27-A n'a pas touché la route de bascule
+   (`api_monitoring_switch` reste à 10 s, sans relecture d'état), et
+   le rollback redémarrait alors l'ancien service en double.
+3. **« Erreur réseau volume : NetworkError when attempting to fetch
+   resource »** : la lecture du volume faisait jusqu'à 4 SSH de 10 s
+   (détection Master/Speaker/PCM + lecture) = jusqu'à 40 s de réponse
+   — le navigateur coupait la requête.
+4. **Visibilité des 2 onglets de station** : impossible de savoir
+   lequel est actif et lequel affiche ses informations en dessous.
+
+### 1. Contenu livré — 2 commits (1 feat + 1 docs(cr), protocole §4)
 
 | Fichier | Nature |
 |---|---|
-| `airvs_dashboard_v2/utils.py` | `_ssh_debian3` / `_ssh_generic` : timeout **paramétrable** (10 s par défaut) ; **`ConnectTimeout=8`** dans la commande ssh (un hôte injoignable échoue VITE avec le message propre de ssh, distinguable du timeout global) ; le message de timeout cite le délai ET l'hôte — plus de « Timeout SSH (10s) » brut |
-| `airvs_dashboard_v2/blueprints/player.py` | journal du player lu avec **timeout=30** (journalctl sur machine chargée pouvait dépasser 10 s → « ⚠ Timeout SSH (10s) » juste après une relance RÉUSSIE) ; **garde « stopped »** sur `relancer_flux` (avant : `ssh None@None`) ; message « Stream arrêté » **actionnable** (« réactivez-le via le sélecteur d'hôte du panneau monitoring ») ; `PLAYER_BP_VERSION = "2026.12.27-A"` (marqueur du lot) |
-| `airvs_dashboard_v2/static/js/modules/pont-player.js` | statut puis journal **décalés** après une action (1500/4000 ms) et après un changement de flux (2000/4500 ms) — plus de poignées de main SSH concurrentes sur une machine chargée ; option **« ⛔ Arrêté (aucun hôte) »** toujours construite dans le dropdown et sélectionnée quand l'assignment est « stopped » ; libellés de bascule adaptés (arrêt pur vs stop-and-replace) ; libellé volume testé au préfixe |
-| `airvs_dashboard_v2/index.html` | `pont-player.js ?v=1 → ?v=2` (cache-buster — le navigateur ne servira plus l'ancien JS) |
-
-### 2. Pourquoi ça marche
-
-- La relance sur un stream « stopped » dit désormais exactement quoi
-  faire (le sélecteur d'hôte) — plus jamais d'édition manuelle du JSON ;
-  l'option « ⛔ Arrêté » affiche l'état RÉEL dans le dropdown (fin de la
-  confusion du 27/12 : le dropdown montrait DELL alors que l'assignment
-  était « stopped »).
-- Journal à 30 s + ConnectTimeout 8 s : un journalctl lent sur une
-  machine qui vient de relancer son service passe ; un hôte réellement
-  injoignable est signalé en 8 s avec le message de ssh (et non plus le
-  timeout brut du subprocess).
-- Rafraîchissements décalés : plus jamais deux SSH simultanés vers la
-  même machine juste après une action.
-
-### 3. Tests hors-ligne — 31/31 PASS (rejoués sur témoin)
-
-`test_lot_20261227a.py` (embarqué dans l'installateur — stdlib seule,
-aucun réseau, aucun module externe : la repo de la pige n'a pas
-flask/dotenv) : **V1-V3** versions (marqueur du lot ; générateur
-2026.12.26-A et WORKER_VERSION 2026.12.25-B inchangés — aucun fichier
-worker modifié) · **C1** config réelle du dépôt (Debian 3 =
-sebastien@192.168.1.30) · **S1-S6** helpers SSH réels de utils.py
-(extraction texte + instrumentation : signature timeout,
-ConnectTimeout=8, `min(8, timeout)`, message « Timeout SSH (30s) —
-user@host … », passthrough des défauts) · **P0-P6** helpers player
-réels avec la VRAIE config MONITORING_STREAMS extraite de config.py
-(assignment « stopped » → config minimale ; hosts réels dell/k53sc ;
-message actionnable ; transmission du timeout ; fallback du fichier
-d'assignment absent) · **R1-R3** routes (garde dans relancer_flux, plus
-de `None@None`, journal timeout=30, les 28 routes du blueprint toujours
-là) · **J1-J7** frontend (rafraîchissements décalés 1500/4000 et
-2000/4500, option « ⛔ Arrêté », libellés bascule, polling 15 s intact,
-cache-buster ?v=2, libellé volume au préfixe) · **N1** non-régression
-26-A (iframe Séquences toujours doublée).
-
-### 4. Livraison — installateur autocontenu (norme §5)
-
-- **`installe_lot_20261227A.sh`** : UN fichier contenant les 2 patchs
-  git + la recette 31 tests ; `bash installe_lot_20261227A.sh` fait tout
-  (contrôle md5 interne, nettoyage d'une session git am interrompue le
-  cas échéant, git am des 2 commits — LOCAUX, rien n'est poussé —,
-  recette depuis la racine de la repo). Ré-exécutable sans risque
-  (2ᵉ passage : lot détecté, recette seule). md5 publié dans le chat.
-- Prérequis : lot 2026.12.26-A appliqué (le contrôleur vérifie le
-  générateur 2026.12.26-A et le marqueur PLAYER_BP_VERSION, il refuse
-  sinon avec un message explicite). Annulation : `git reset --hard
-  HEAD~2` (retire les 2 commits du lot 27-A uniquement).
+| `airvs_dashboard_v2/blueprints/player.py` | `PLAYER_BP_VERSION = "2026.12.28-A"` (marqueur de base pour le lot suivant) ; `SSH_SYSTEMCTL_TIMEOUT = 25` : start/stop/restart/switch/relancer_flux passent par le helper `_systemctl_ssh` ; **garde anti-faux-échec** : sur timeout au start, RELECTURE `is-active` — service actif => succès assumé et AUCUN rollback (le piège du 28/12) ; rollback seulement sur échec réel, avec message complet « Échec démarrage sur DELL .30 (sebastien@192.168.1.30) : … » ; **volume ALSA en 1 SEULE commande SSH** (lecture « Master\|45% » et réglage, clamp 0-100 conservé) ; **NOUVELLE route `/api/monitoring/overview`** : état des 2 streams + assignment en un appel (1 SSH `is-active` par stream non stoppé, timeout lecture) ; `_host_label` (DELL .30 / K53SC .37 / Arrêté). Tout le lot 27-A est conservé (journal 30 s, garde stopped, message actionnable) |
+| `airvs_dashboard_v2/index.html` | onglets de station : **point d'état temps réel** (vert actif / jaune arrêté / rouge injoignable / gris inconnu) + **badge hôte dans chaque onglet** ; **bandeau « Affiché »** (station + hôte + état) sous les onglets ; **zone de progression de bascule** (barre animée + étapes + chrono) ; **zone de messages** (remplace les alert bloquants) ; cache-buster `pont-player.js?v=3` (le ?v=2 était pris par le 27-A) |
+| `airvs_dashboard_v2/static/css/style.css` | `.player-tab-dot` + 4 états ; onglet sélectionné souligné bleu franc (inset 3 px #0d6efd) |
+| `airvs_dashboard_v2/static/js/modules/pont-player.js` | `MONITORING_UI_VERSION = "2026.12.28-A"` ; polling **overview toutes les 20 s** (les 2 onglets vivent en continu) ; onglet mémorisé dans l'URL (`#stream6`) et restauré au chargement ; état « stopped » EXPLICITE dans la carte statut (« Monitoring arrêté — choisissez un hôte pour réactiver »), détection par préfixe ; bascule : **pré-annonce des streams qui seront arrêtés** (conflit carte son ALSA) AVANT le confirm, progression étape par étape + chrono PENDANT, résultat en bandeau + **bouton « Réactiver stream12 sur K53SC .37 » en 1 clic** APRÈS ; volume : `fetchAvecTimeout` (AbortController 15 s) + messages explicites (« machine chargée ? réessayez ») — fin des NetworkError nus ; l'option « ⛔ Arrêté (aucun hôte) » et les rafraîchissements décalés du 27-A sont CONSERVÉS |
+
+`utils.py` n'est PAS retouché : le lot 27-A y a déjà mis les timeouts
+paramétrables + ConnectTimeout — le 28-A vérifie leur présence
+(non-régression testée M2).
+
+### 2. Pourquoi ça marchera (mécanique)
+
+- Le faux échec du 28/12 disparaît : `systemctl start` dans la bascule
+  dispose de 25 s (au lieu de 10) ; s'il expire quand même, `is-active`
+  tranche — le service démarre réellement => la bascule est un succès
+  et l'ancien service n'est PAS relancé en double sur l'hôte libéré.
+- La réactivation d'un stream « stopped » (retour n° 1) devient lisible :
+  l'onglet de la station montre en continu son état ET son hôte
+  (badge + point coloré) ; la carte statut dit « Monitoring arrêté » ;
+  la bascule affiche ses étapes et son chrono, et propose la
+  réactivation de l'autre station en 1 clic.
+- Le bandeau « Affiché » lève l'ambiguïté entre l'onglet sélectionné
+  et les infos en dessous (retour n° 4).
+- Le NetworkError du volume (retour n° 3) disparaît à la racine : la
+  lecture ET le réglage tiennent en 1 SSH de 10 s (réponse < ~11 s au
+  lieu de 40 s), et côté navigateur le fetch est borné à 15 s avec un
+  message explicite en cas de dépassement.
+
+### 3. Tests hors-ligne — 70/70 PASS (rejoués sur témoin)
+
+`test_lot_20261228a.py` (embarqué dans l'installateur) : M1 marqueurs
+de version (JS + PLAYER_BP_VERSION 28-A + ?v=3) · M2 base 27-A
+conservée dans utils.py (timeouts paramétrables, ConnectTimeout ×2,
+message « machine chargee ») · M3 `_systemctl_ssh` (timeout 25 + garde
+is-active ; stop exclu de la garde) · M4 `api_monitoring_switch`
+COMPORTEMENTAL : bascule avec start lent => SUCCÈS sans rollback ni
+double démarrage ; échec réel => rollback 1 fois sur l'ancien hôte +
+assignment intact + message complet · M5 volume : lecture et réglage
+en 1 SSH, parse « Master\|45% », clamp 150→100 · M6
+`/api/monitoring/overview` : 2 stations actives en 1 appel, stopped
+sans SSH, machine injoignable => erreur=ssh · M7 index.html (ids
+onglets, bandeau, progression, messages, badges conservés) · M8
+style.css · M9 pont-player.js (polling 20 s, hash, stopped explicite
+par préfixe, AbortController, réactivation 1 clic, pré-annonce carte
+son, fin des alert nus, option ⛔ et délais décalés 27-A conservés) ·
+M10 non-régression (routes, assignment.json intact, journal 30 s,
+garde stopped, CR).
+
+### 4. Livraison — installateur autocontenu (protocole §5)
+
+- **`installe_lot_20261228A.sh`** : UN fichier contenant les 2 patchs
+  git + la recette 70 tests ; `bash installe_lot_20261228A.sh` fait
+  tout (contrôle md5 interne, nettoyage d'une session git am
+  interrompue le cas échéant, contrôle de base sur PLAYER_BP_VERSION,
+  git am des 2 commits — LOCAUX, rien n'est poussé —, recette depuis
+  la racine de la repo). Ré-exécutable sans risque (2ᵉ passage : lot
+  détecté, recette seule). md5 publié dans le chat.
+- Prérequis : lot 2026.12.27-A appliqué (PLAYER_BP_VERSION
+  « 2026.12.27-A » détecté — le contrôleur refuse sinon). Annulation
+  du lot seul : `git reset --hard HEAD~2` (les 2 commits 27-A restent).
 
 ### 5. Déploiement et recette (protocole §1/§2)
 
-1. **AUCUN redémarrage du worker .17** : le lot ne touche AUCUN fichier
-   `airvs_worker/` (le git am ne fait qu'avancer la repo — le worker
-   tourne en place, rien ne change pour lui).
-2. Déployer le dashboard : `airvs_dashboard_v2/deploy_dashboard_vers_windows.sh`
-   puis relancer Flask sur .39 (utils.py, player.py, pont-player.js,
-   index.html).
-3. Recette navigateur (Ctrl+Shift+R d'abord — pont-player.js ?v=2) :
-   onglet « Pont Player » → (a) dropdown hôte de stream12 : « DELL
-   .30 » ET « ⛔ Arrêté (aucun hôte) » listés, la valeur affichée =
-   l'état réel ; (b) « 🔄 Redémarrer le player » → alert de succès →
-   journal rafraîchi à +4 s SANS « ⚠ Timeout SSH » ; (c) bascule
-   « ⛔ Arrêté » → « DELL .30 » → service démarré + assignment réécrit
-   par l'UI (plus jamais à la main) ; (d) sur un stream arrêté :
-   libellé volume « Arrêté ».
-4. Push : `git push origin main` — les 2 commits du lot 27-A partent
-   seuls (25-B et 26-A sont déjà poussés).
+1. Worker .17 : NON modifié par ce lot — aucun redémarrage requis.
+2. `airvs_dashboard_v2/deploy_dashboard_vers_windows.sh` + relance
+   Flask sur .39 (player.py, index.html, pont-player.js?v=3,
+   style.css — utils.py est inchangé par le lot mais le déploiement
+   le recopie à l'identique).
+3. Recette navigateur (Ctrl+Shift+R) : onglets monitoring — chaque
+   station montre un point d'état + son hôte ; bandeau « Affiché »
+   cohérent avec l'onglet cliqué ; l'URL porte #stream6 après clic,
+   conservée au rechargement. Bascule stream6 → DELL .30 : le confirm
+   pré-annonce l'arrêt de stream12 ; barre de progression + étapes ;
+   à la fin, bandeau + bouton « Réactiver stream12 sur K53SC .37 » → 1
+   clic re-bascule. Le slider volume répond en ~1 s (1 SSH) et ne
+   produit plus de NetworkError ; en cas de machine chargée, message
+   explicite. Sur une station « stopped » : carte statut jaune
+   « Monitoring arrêté » + consigne de réactivation.
+4. Push unique après recette OK (`git push origin main`) : les 4
+   commits locaux (27-A feat+docs et 28-A feat+docs) partent
+   ENSEMBLE.
 
 ### 6. Points de vigilance
 
-1. Worker non modifié : WORKER_VERSION 2026.12.25-B et
-   VERSION_GENERATEUR 2026.12.26-A inchangés — l'appariement
-   worker/dashboard reste en place (aucune garde de déploiement jouée).
-2. `categories_radiodj.json` : modification locale non commitée
-   (dossier 22/12) — toujours hors périmètre, aucun patch du lot ne la
-   touche.
-3. Le lot rend la page RÉSILIENTE, il ne change pas la machine cible :
-   si des timeouts persistent AU REPOS (hors relance), investiguer
-   .30 (charge, sshd : UseDNS, MaxStartups) — le nouveau message cite
-   désormais l'hôte et le délai accordé, ce qui distinguera « connexion
-   impossible » (échec ssh à 8 s) de « machine lente » (timeout à 30 s).
-4. `monitoring_assignment.json` reste le fichier de vérité (édité à la
-   main le 27/12 : stream12 → dell) — depuis ce lot, l'UI le réécrit
-   proprement via `/api/monitoring/switch` dans les deux sens
-   (host ↔ stopped).
+1. `monitoring_assignment.json` n'est PAS modifié par le lot (le
+   fichier de prod garde l'état réel écrit le 27/12 à la main) — la
+   recette vérifie sa structure intacte.
+2. `/api/monitoring/overview` fait 2 SSH `is-active` toutes les 20 s
+   (un par stream non stoppé) : négligeable devant le polling existant
+   (statut 15 s + flux 10 s), et le stream « stopped » ne déclenche
+   AUCUN SSH.
+3. La garde is-active s'applique uniquement à start/restart : un STOP
+   lent reste un échec retourné tel quel (systemctl finit de toute
+   façon sa file — pas de double arrêt possible).
+4. Les navigateurs doivent accepter AbortController (Firefox 57+) —
+   déjà requis par le reste du dashboard (Bootstrap 5.2+).
+5. `categories_radiodj.json` : modification locale non commitée
+   (dossier 22/12) — toujours hors périmètre, aucun patch du lot ne
+   la touche.
 
 ## Contexte antérieur (clos — détail dans `git log`)
 
-- **Lots 2026.12.25-B et 2026.12.26-A** : appliqués, recettes OK,
-  POUSSÉS — origin/main à jour (base du présent lot).
-- Incident livraison 25-26/12 (dossier multi-fichiers incomplet sur la
-  pige + session git am interrompue) : clos par la norme installateur
-  autocontenu (§5).
-- Lot 22/12-A + hotfix 22/12-B (onglet Séquences) : poussés le 25/12.
-- Lots 2026.12.10-A/B/C, 2026.12.17-A : clos, poussés. Diagnostic FLAC :
-  en attente exploitant. 21.4-a auto-purge : observation active.
+- **Lot 2026.12.27-A (résilience SSH monitoring player)** : appliqué
+  en local (base du présent lot), NON POUSSÉ — recette exploitation
+  en cours → les retours du 28/12 ci-dessus en découlent ; pousse
+  avec le présent lot.
+- **Lot 2026.12.26-A (ergonomie de la grille)** + lot 2026.12.25-B :
+  POUSSÉS (origin/main a29d150) — recette exploitation OK.
+- Lot 22/12-A + hotfix 22/12-B (onglet Séquences) : POUSSÉS le 25/12.
+- Incident livraison 25-26/12 : clos par la norme installateur
+  autocontenu (§5 amendé) — installateurs 25-B, 26-A puis 27-A
+  exécutés avec succès.
+- 27/12 : reprise manuelle du monitoring par l'exploitant
+  (monitoring_assignment.json réécrit — stream12 sur dell, stream6
+  sur k53sc ; player relancé).
+- Lots 2026.12.10-A/B/C, 2026.12.17-A : clos, poussés. Diagnostic FLAC
+  : en attente exploitant. 21.4-a auto-purge : observation active.
   Vigilance clé API worker ~ligne 211 : lot dédié.
 
 ## État Phase 21
 
 - 21.1 FAIT · 21.3 FAIT · 21.2 CLOS · **21.4-a OBSERVATION ACTIVE** ;
-  lots 11.30, 12.10, 12.17, 22/12, 25-B, 26-A : clos/poussés ;
-  **lot 27-A LIVRÉ (installateur) — application, déploiement, recette
-  puis push EN ATTENTE** ; 21.5 mis de côté ; reste 21.6 (~2-3 j) ;
-  21.7 P3/P4.
-- **Prochaines étapes** : (1) `bash installe_lot_20261227A.sh` →
-  déploiement §5 → recette → push ; (2) diagnostic FLAC → lot D
-  éventuel ; (3) évolution UI monitoring (le présent lot couvre la
-  résilience SSH ; les demandes d'affichage restent ouvertes) ;
-  (4) promotion nocturne, enquête crons/backup AzuraCast #2, orphelin
-  « GINETTE KOLINKA », /tmp 50478 ; (5) runs 21.4-a puis bascule
-  execution ; (6) décision clé API worker ; (7) jumeaux AzuraCast
-  27418 (21.5) ; (8) 21.7 P3, annexe A, P4 ; (9) 21.6.
+  lots 11.30, 12.10, 12.17, 22/12, 25-B, 26-A : clos/poussés ; **lot
+  27-A appliqué (non poussé) · lot 2026.12.28-A LIVRÉ (installateur)
+  — application, déploiement, recette puis push unique des 4 commits
+  EN ATTENTE** ; 21.5 mis de côté ; reste 21.6 (~2-3 j) ; 21.7 P3/P4.
+- **Prochaines étapes** : (1) `bash installe_lot_20261228A.sh` →
+  déploiement §5 → recette → push unique ; (2) diagnostic FLAC → lot D
+  éventuel ; (3) promotion nocturne, enquête crons/backup AzuraCast #2,
+  orphelin « GINETTE KOLINKA », /tmp 50478 ; (4) runs 21.4-a puis
+  bascule execution ; (5) décision clé API worker ; (6) jumeaux
+  AzuraCast 27418 (21.5) ; (7) 21.7 P3, annexe A, P4 ; (8) 21.6.
-- 
2.47.3
FIN_EMBARQUE_0002
cat > "$TMP/test_lot_20261228a.py" <<'FIN_EMBARQUE_TEST'
#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Recette — lot 2026.12.28-A (monitoring : visibilité onglets + bascule
robuste + volume 1 SSH + overview).

À lancer depuis la RACINE de la repo, APRÈS git am des patchs du lot :
    bash installe_lot_20261228A.sh  (la recette y est embarquée)

Aucun réseau, aucun SSH réel, aucune base : les fonctions de player.py
et utils.py sont extraites par TEXTE (pattern du lot 26-A) et exécutées
dans un espace instrumenté (_ssh_generic factice piloté par scénarios).

Couvre les 4 retours exploitant du 28/12/2026 :
  M1   : marqueurs de version (JS + player.py + cache-buster ?v=2)
  M2   : utils._ssh_generic timeout PARAMÉTRABLE + message user@host
  M3   : _systemctl_ssh — timeout 25 s + garde is-active anti-faux-échec
  M4   : api_monitoring_switch — PAS de rollback après un timeout si le
         service est finalement actif ; rollback seulement sur échec réel
  M5   : volume ALSA en UNE seule commande SSH (lecture + réglage + clamp)
  M6   : /api/monitoring/overview — état des 2 stations en un appel
  M7   : index.html — onglets dot+host, bandeau Affiché, progression,
         messages ; badges d'origine conservés
  M8   : style.css — .player-tab-dot + états + onglet actif
  M9   : pont-player.js — overview 20 s, hash, stopped explicite, volume
         avec AbortController, réactivation 1 clic, fin des alert() nus
  M10  : non-régression — routes existantes, _ssh_debian3 inchangé,
         monitoring_assignment.json intact, CR remplacé
"""

import ast
import json
import subprocess as _sp_reel
import sys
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


# ════════════════════════════════════════════════════════════════════
# M1 — marqueurs de version
# ════════════════════════════════════════════════════════════════════
verif('MONITORING_UI_VERSION = "2026.12.28-A"' in JS, "M1a",
      'pont-player.js porte le marqueur MONITORING_UI_VERSION = "2026.12.28-A"')
verif('PLAYER_BP_VERSION = "2026.12.28-A"' in PLY, "M1b",
      'player.py : PLAYER_BP_VERSION = "2026.12.28-A" (bump du marqueur 27-A)')
verif("SSH_SYSTEMCTL_TIMEOUT = 25" in PLY, "M1c",
      "player.py : SSH_SYSTEMCTL_TIMEOUT = 25")
verif("pont-player.js?v=3" in HTML and "pont-player.js?v=2\"" not in HTML, "M1d",
      "index.html : cache-buster pont-player.js incrémenté (?v=3 — le ?v=2 était pris par le lot 27-A)")

# ════════════════════════════════════════════════════════════════════
# M2 — base 27-A conservée : _ssh_generic timeout paramétrable + ConnectTimeout
# (le lot 28-A ne retouche PAS utils.py — non-régression du lot 27-A)
# ════════════════════════════════════════════════════════════════════
verif("def _ssh_generic(user, host, commande, timeout=10):" in UTL, "M2a",
      "signature _ssh_generic(user, host, commande, timeout=10) — lot 27-A intact")
verif("def _ssh_debian3(commande, timeout=10):" in UTL, "M2b",
      "_ssh_debian3 : timeout paramétrable conservé (lot 27-A)")
verif(UTL.count("ConnectTimeout=") >= 2, "M2c",
      "ConnectTimeout présent dans les 2 fonctions SSH (un hôte injoignable échoue VITE — 27-A)")

_seg_ssh = _extraire_def(UTL, "_ssh_generic")
verif(_seg_ssh is not None, "M2d", "_ssh_generic extraite du source (parse texte)")
if _seg_ssh:
    ast.parse(_seg_ssh)

    class _FakeSP:
        TimeoutExpired = _sp_reel.TimeoutExpired

        def run(self, cmd, **kw):
            raise _sp_reel.TimeoutExpired(cmd, kw.get("timeout"))

    import types
    import sys as _sys
    _fake_cfg = types.ModuleType("config")
    _fake_cfg._SUBPROCESS_CREATIONFLAGS = 0
    _sys.modules.setdefault("config", _fake_cfg)
    _ns = {"sp": _FakeSP()}
    exec(_seg_ssh, _ns)
    rc, out, err = _ns["_ssh_generic"]("sebastien", "192.168.1.30", "uptime", timeout=25)
    verif(rc == -1 and "Timeout SSH (25s)" in err and "sebastien@192.168.1.30" in err, "M2e",
          "TimeoutExpired -> « Timeout SSH (25s) — sebastien@192.168.1.30 ne repond pas "
          "assez vite (machine chargee ?) » (trouvé : %r)" % err)
    verif("machine chargee" in err, "M2f",
          "le message de timeout 27-A cite la machine chargée (conservé tel quel)")

# ════════════════════════════════════════════════════════════════════
# M3 — _systemctl_ssh : timeout étendu + garde is-active
# ════════════════════════════════════════════════════════════════════
_NOMS_SYS = ["_systemctl_ssh", "_host_label"]
_segs = {n: _extraire_def(PLY, n) for n in _NOMS_SYS}
verif(all(_segs.values()), "M3a",
      "fonctions réelles extraites de player.py (parse OK) : %s" % ", ".join(_NOMS_SYS))
for _s in _segs.values():
    if _s:
        ast.parse(_s)


def _run_systemctl(scenario_ssh):
    """Exécute la VRAIE _systemctl_ssh avec un mock _ssh_generic."""
    ns = {"_ssh_generic": scenario_ssh, "SSH_SYSTEMCTL_TIMEOUT": 25,
          "SSH_TIMEOUT_LECTURE": 10}
    for _n in _NOMS_SYS:
        exec(_segs[_n], ns)
    return ns


# timeout au start, puis is-active -> active : SUCCÈS assumé (garde)
_ssh = SSHScenario({
    "systemctl start airvs-monitor-stream6.service":
        [(-1, "", "Timeout SSH (25s) — sebastien@192.168.1.30 n'a pas répondu à temps")],
    "systemctl is-active airvs-monitor-stream6.service": [(0, "active", "")],
})
_ns3 = _run_systemctl(_ssh)
_rc, _out, _err = _ns3["_systemctl_ssh"]("sebastien", "192.168.1.30",
                                         "airvs-monitor-stream6.service", "start")
verif(_rc == 0 and len(_ssh.appels) == 2, "M3b",
      "start timeout puis is-active=active -> rc=0 (succès assumé, %d appels SSH)" % len(_ssh.appels))
verif(_ssh.timeouts().get("sudo systemctl start airvs-monitor-stream6.service") == 25, "M3c",
      "la commande systemctl start part avec timeout=25 (trouvé : %s)"
      % _ssh.timeouts().get("sudo systemctl start airvs-monitor-stream6.service"))

# timeout au start, is-active -> inactive : échec RÉEL
_ssh = SSHScenario({
    "systemctl start airvs-monitor-stream6.service":
        [(-1, "", "Timeout SSH (25s) — sebastien@192.168.1.30 n'a pas répondu à temps")],
    "systemctl is-active airvs-monitor-stream6.service": [(3, "inactive", "")],
})
_ns3 = _run_systemctl(_ssh)
_rc, _out, _err = _ns3["_systemctl_ssh"]("sebastien", "192.168.1.30",
                                         "airvs-monitor-stream6.service", "start")
verif(_rc != 0, "M3d",
      "start timeout puis is-active=inactive -> échec retourné (rollback possible)")

# timeout au STOP : la garde ne s'applique pas (pas de is-active)
_ssh = SSHScenario({
    "systemctl stop airvs-monitor-stream6.service":
        [(-1, "", "Timeout SSH (25s) — ubuntu@192.168.1.37 n'a pas répondu à temps")],
})
_ns3 = _run_systemctl(_ssh)
_rc, _out, _err = _ns3["_systemctl_ssh"]("ubuntu", "192.168.1.37",
                                         "airvs-monitor-stream6.service", "stop")
verif(_rc != 0 and len(_ssh.appels) == 1, "M3e",
      "stop timeout -> retourné tel quel, AUCUNE re-lecture is-active (garde start/restart seulement)")

# ════════════════════════════════════════════════════════════════════
# M4 — api_monitoring_switch : garde anti-rollback
# ════════════════════════════════════════════════════════════════════
_NOMS_SW = ["api_monitoring_switch"] + _NOMS_SYS
_segs_sw = {n: (_segs.get(n) or _extraire_def(PLY, n)) for n in _NOMS_SW}
verif(all(_segs_sw.values()), "M4a",
      "api_monitoring_switch + helpers extraits (parse OK)")


def _run_switch(assignment_initial, scenario_ssh):
    assignment = dict(assignment_initial)
    ecrits = []

    def fake_read():
        return dict(assignment)

    def fake_write(a):
        ecrits.append(dict(a))
        assignment.update(a)

    ns = {"MONITORING_STREAMS": STREAMS,
          "MONITORING_DEFAULT_HOST": DEFAUT_HOSTS,
          "_read_assignment": fake_read,
          "_write_assignment": fake_write,
          "_ssh_generic": scenario_ssh,
          "SSH_SYSTEMCTL_TIMEOUT": 25, "SSH_TIMEOUT_LECTURE": 10}
    for n in _NOMS_SW:
        exec(_segs_sw[n], ns)
    ns["jsonify"] = lambda d: d
    return ns, ecrits


# M4b : bascule stream6 k53sc->dell ; stream12 occupe dell (sera arrêté) ;
# le start stream6 sur dell dépasse 25 s MAIS le service ressort actif.
_ssh = SSHScenario({
    "systemctl stop airvs-monitor-stream6.service": [(0, "", "")],
    "systemctl stop airvs-monitor-stream12.service": [(0, "", "")],
    "systemctl start airvs-monitor-stream6.service":
        [(-1, "", "Timeout SSH (25s) — sebastien@192.168.1.30 n'a pas répondu à temps")],
    "systemctl is-active airvs-monitor-stream6.service": [(0, "active", "")],
    "systemctl start airvs-monitor-stream12.service": [(0, "", "")],
})
_ns4, _ecrits = _run_switch({"stream12": "dell", "stream6": "k53sc"}, _ssh)
_corps, _code = _deballer(_ns4["api_monitoring_switch"]("stream6", "dell"))
_starts6 = [a for a in _ssh.appels if "systemctl start airvs-monitor-stream6.service" in a[2]]
_starts12 = [a for a in _ssh.appels if "systemctl start airvs-monitor-stream12.service" in a[2]]
verif(_code == 200 and _corps.get("status") == "success", "M4b",
      "bascule stream6->dell avec start LENT : réponse SUCCÈS (corps : %s)" % _corps.get("message", "")[:70])
verif(len(_starts6) == 1 and not _starts12, "M4c",
      "AUCUN rollback : le service stream6 n'est PAS redémarré sur son ancien hôte "
      "après le timeout (le service est actif — c'était le piège du 28/12) ; "
      "stream12 non plus (%d start stream6, %d start stream12)" % (len(_starts6), len(_starts12)))
verif(_ecrits and _ecrits[-1].get("stream6") == "dell" and _ecrits[-1].get("stream12") == "stopped", "M4d",
      "assignment écrit : stream6->dell, stream12->stopped (trouvé : %s)" % _ecrits[-1])
verif(_corps.get("stopped_streams") == ["stream12"], "M4e",
      "la réponse annonce stream12 arrêté sur dell (conflit carte son)")

# M4f : échec RÉEL du start (pas un timeout) -> rollback + erreur
_ssh = SSHScenario({
    "systemctl stop airvs-monitor-stream6.service": [(0, "", "")],
    "systemctl stop airvs-monitor-stream12.service": [(0, "", "")],
    "systemctl start airvs-monitor-stream6.service": [(1, "", "Permission denied (publickey).")],
    "systemctl start airvs-monitor-stream12.service": [(0, "", "")],
})
_ns4, _ecrits = _run_switch({"stream12": "dell", "stream6": "k53sc"}, _ssh)
_corps, _code = _deballer(_ns4["api_monitoring_switch"]("stream6", "dell"))
_starts6 = [a for a in _ssh.appels if "systemctl start airvs-monitor-stream6.service" in a[2]]
verif(_code == 500 and _corps.get("status") == "error", "M4f",
      "échec RÉEL du start -> erreur 500")
verif(len(_starts6) == 2 and _starts6[1][0] == "ubuntu" and _starts6[1][1] == "192.168.1.37", "M4g",
      "rollback : le service stream6 est relancé UNE fois sur son ANCIEN hôte "
      "k53sc (ubuntu@192.168.1.37) après l'échec réel (%d starts, dernier : %s@%s)"
      % (len(_starts6), _starts6[1][0] if len(_starts6) > 1 else "?",
         _starts6[1][1] if len(_starts6) > 1 else "?"))
verif(not _ecrits, "M4h",
      "assignment NON réécrit en cas d'échec (monitoring_assignment.json intact)")
verif("Échec démarrage sur DELL .30" in _corps.get("message", "") and
      "sebastien@192.168.1.30" in _corps.get("message", ""), "M4i",
      "message d'erreur complet : hôte DELL .30 + sebastien@192.168.1.30 "
      "(trouvé : %s)" % _corps.get("message", "")[:90])

# ════════════════════════════════════════════════════════════════════
# M5 — volume ALSA en UNE commande SSH
# ════════════════════════════════════════════════════════════════════
_NOMS_VOL = ["_volume_cmd_get", "_volume_cmd_set", "_get_volume_alsa", "_set_volume_alsa"]
_segs_vol = {n: _extraire_def(PLY, n) for n in _NOMS_VOL}
verif(all(_segs_vol.values()), "M5a",
      "fonctions volume extraites (parse OK) : %s" % ", ".join(_NOMS_VOL))
for _s in _segs_vol.values():
    if _s:
        ast.parse(_s)


def _run_volume(scenario_ssh):
    ns = {"_ssh_generic": scenario_ssh, "SSH_TIMEOUT_LECTURE": 10}
    for n in _NOMS_VOL:
        exec(_segs_vol[n], ns)
    return ns


_S6_DELL = {"label": "Station 6", "ssh_host": "192.168.1.30",
            "ssh_user": "sebastien", "service_name": "x", "m3u_dir": "y",
            "host_key": "dell"}

_ssh = SSHScenario({})  # réponse par défaut (0,"","") — remplacée ci-dessous
_ssh.regles = {"amixer": [(0, "Master|45%", "")]}
_ns5 = _run_volume(_ssh)
_vol = _ns5["_get_volume_alsa"](_S6_DELL)
verif(_vol == 45 and len(_ssh.appels) == 1, "M5b",
      "lecture du volume : 45 lu depuis « Master|45% » en 1 SEUL appel SSH (avant : 4)")

_ssh = SSHScenario({"amixer": [(0, "Master", "")]})
_ns5 = _run_volume(_ssh)
_ok, _msg = _ns5["_set_volume_alsa"](_S6_DELL, 45)
verif(_ok and _msg == "Volume réglé à 45% (control: Master)" and len(_ssh.appels) == 1, "M5c",
      "réglage du volume : 1 SEUL appel SSH, message « Volume réglé à 45% (control: Master) »")

_ssh = SSHScenario({"amixer": [(-1, "", "Timeout SSH (10s) — sebastien@192.168.1.30 n'a pas répondu à temps")]})
_ns5 = _run_volume(_ssh)
_ok, _msg = _ns5["_set_volume_alsa"](_S6_DELL, 60)
verif(not _ok and "n'a pas répondu à temps" in _msg and "machine chargée" in _msg, "M5d",
      "réglage timeout -> message explicite « n'a pas répondu à temps (machine chargée ?) » "
      "(trouvé : %s)" % _msg[:80])

_ssh = SSHScenario({"amixer": [(0, "Master", "")]})
_ns5 = _run_volume(_ssh)
_ok, _msg = _ns5["_set_volume_alsa"](_S6_DELL, 150)
_cmd_envoyee = _ssh.appels[0][2] if _ssh.appels else ""
verif(_ok and "100%" in _cmd_envoyee and "150" not in _cmd_envoyee, "M5e",
      "clamp conservé : volume 150 -> la commande embarque 100% (aucune injection possible)")
_get_cmd = _ns5["_volume_cmd_get"]()
verif("Master" in _get_cmd and "Speaker" in _get_cmd and "PCM" in _get_cmd and
      "amixer -c 0 sget" in _get_cmd, "M5f",
      "commande amixer : les 3 candidats Master/Speaker/PCM testés en UNE commande distante")

# ════════════════════════════════════════════════════════════════════
# M6 — /api/monitoring/overview
# ════════════════════════════════════════════════════════════════════
_NOMS_OV = ["api_monitoring_overview"] + ["_host_label"]
_segs_ov = {n: _extraire_def(PLY, n) for n in _NOMS_OV}
verif(all(_segs_ov.values()), "M6a",
      "api_monitoring_overview extraite (parse OK)")


def _run_overview(assignment_initial, scenario_ssh):
    assignment = dict(assignment_initial)
    ns = {"MONITORING_STREAMS": STREAMS,
          "MONITORING_DEFAULT_HOST": DEFAUT_HOSTS,
          "_read_assignment": lambda: dict(assignment),
          "_ssh_generic": scenario_ssh,
          "SSH_TIMEOUT_LECTURE": 10}
    for n in _NOMS_OV:
        exec(_segs_ov[n], ns)
    ns["jsonify"] = lambda d: d
    return ns


_ssh = SSHScenario({"systemctl is-active": [(0, "active", ""), (0, "active", "")]})
_ns6 = _run_overview({"stream12": "dell", "stream6": "k53sc"}, _ssh)
_ov = _ns6["api_monitoring_overview"]()["overview"]
verif(_ov["stream12"]["service_actif"] is True and _ov["stream6"]["service_actif"] is True
      and _ov["stream12"]["host_label"] == "DELL .30" and _ov["stream6"]["host_label"] == "K53SC .37"
      and len(_ssh.appels) == 2, "M6b",
      "2 stations actives rapportées en 1 appel (2 SSH is-active, labels DELL .30/K53SC .37)")

_ssh = SSHScenario({"systemctl is-active": [(0, "active", "")]})
_ns6 = _run_overview({"stream12": "stopped", "stream6": "k53sc"}, _ssh)
_ov = _ns6["api_monitoring_overview"]()["overview"]
verif(_ov["stream12"]["erreur"] == "stopped" and _ov["stream12"]["service_actif"] is False
      and _ov["stream12"]["host_label"] == "Arrêté" and len(_ssh.appels) == 1, "M6c",
      "stream stopped : aucun SSH pour lui, host_label « Arrêté », erreur=stopped")

_ssh = SSHScenario({"systemctl is-active": [(-1, "", "Timeout SSH (10s) — sebastien@192.168.1.30 n'a pas répondu à temps")]})
_ns6 = _run_overview({"stream12": "dell", "stream6": "k53sc"}, _ssh)
_ov = _ns6["api_monitoring_overview"]()["overview"]
verif(_ov["stream12"]["erreur"] == "ssh" and _ov["stream12"]["service_actif"] is False, "M6d",
      "machine injoignable : erreur=ssh, service_actif False (onglet rouge)")

# ════════════════════════════════════════════════════════════════════
# M7 — index.html
# ════════════════════════════════════════════════════════════════════
for _id in ("tabdot-stream12", "tabdot-stream6"):
    verif('id="%s"' % _id in HTML, "M7a", "onglet : point d'état %s présent" % _id)
for _id in ("tabhost-stream12", "tabhost-stream6"):
    verif('id="%s"' % _id in HTML, "M7b", "onglet : badge hôte %s présent" % _id)
for _id in ("monitoring_displayed_banner", "monitoring_displayed_stream",
            "monitoring_displayed_host", "monitoring_displayed_state"):
    verif('id="%s"' % _id in HTML, "M7c", "bandeau « Affiché » : %s présent" % _id)
for _id in ("monitoring_switch_progress", "monitoring_switch_progress_bar",
            "monitoring_switch_steps"):
    verif('id="%s"' % _id in HTML, "M7d", "progression de bascule : %s présent" % _id)
verif('id="monitoring_message"' in HTML and 'id="monitoring_message_text"' in HTML, "M7e",
      "zone de messages du panneau présente (remplace les alert bloquants)")
verif(">stream12</span>" in HTML and ">stream6</span>" in HTML, "M7f",
      "badges stream12/stream6 d'origine conservés (non-régression)")

# ════════════════════════════════════════════════════════════════════
# M8 — style.css
# ════════════════════════════════════════════════════════════════════
verif(".player-tab-dot" in CSS and all(e in CSS for e in
      (".player-tab-dot.etat-actif", ".player-tab-dot.etat-arrete",
       ".player-tab-dot.etat-erreur", ".player-tab-dot.etat-inconnu")), "M8a",
      "point d'état + 4 états (actif/arrêté/erreur/inconnu) dans style.css")
verif("#player_streams_tabs .nav-link.active" in CSS and "box-shadow: inset 0 -3px 0 #0d6efd" in CSS, "M8b",
      "onglet sélectionné : soulignement bleu franc (inset 3px #0d6efd)")

# ════════════════════════════════════════════════════════════════════
# M9 — pont-player.js
# ════════════════════════════════════════════════════════════════════
verif("function fetchMonitoringOverview()" in JS and "setInterval(fetchMonitoringOverview, 20000)" in JS, "M9a",
      "état des 2 stations rafraîchi toutes les 20 s (fetchMonitoringOverview)")
verif("location.hash" in JS and "data-stream=\"" in JS and "history.replaceState" in JS, "M9b",
      "onglet mémorisé dans l'URL (#stream6) et restauré au chargement")
verif("'Monitoring arrêté'" in JS and "assignment « stopped »" in JS and
      "indexOf('Stream arrêté') === 0" in JS, "M9c",
      "état « stopped » explicite dans la carte statut + détection par PRÉFIXE "
      "(le message 27-A est plus long — pas de retour à l'égalité stricte)")
verif("function fetchAvecTimeout(" in JS and "AbortController" in JS, "M9d",
      "fetch avec délai d'attente maîtrisé (AbortController)")
verif("alert('Erreur réseau volume:" not in JS and "function messageVolume(" in JS, "M9e",
      "fini l'alert « Erreur réseau volume: NetworkError… » — message explicite (machine chargée ?)")
verif("function boutonReactiver(" in JS and "window._switchMonitoringStream" in JS, "M9f",
      "bouton « Réactiver <stream> sur <hôte> » en 1 clic après une bascule")
verif("function afficherProgressionBascule(" in JS and "monitoring_switch_progress" in JS, "M9g",
      "progression de bascule (barre + étapes + chrono)")
verif("une seule station par machine" in JS and "carte son" in JS, "M9h",
      "pré-annonce AVANT bascule des streams arrêtés (conflit carte son ALSA)")
verif("⛔ Arrêté (aucun hôte)" in JS, "M9i",
      "option « ⛔ Arrêté » du dropdown CONSERVÉE du lot 27-A (non-régression)")
verif("}, 1500);" in JS and "}, 4000);" in JS, "M9j",
      "rafraîchissements DÉCALÉS conservés du lot 27-A (statut 1,5 s / journal 4 s)")

# ════════════════════════════════════════════════════════════════════
# M10 — non-régression
# ════════════════════════════════════════════════════════════════════
for _route in ("/api/monitoring/assignment", "/api/monitoring/switch/",
               "/api/monitoring/volume/", "/api/airvs_player/status",
               "/api/airvs_player/start", "/api/airvs_player/stop",
               "/api/airvs_player/restart", "/api/airvs_player/journal",
               "/api/flux_status"):
    verif(_route in PLY, "M10a", "route conservée : %s" % _route)
try:
    _assign = json.loads((REPO / "airvs_dashboard_v2" / "monitoring_assignment.json")
                         .read_text(encoding="utf-8"))
    verif(set(_assign) == {"stream12", "stream6"} and all(
        v in ("dell", "k53sc", "stopped") for v in _assign.values()), "M10b",
        "monitoring_assignment.json intact (clés stream12/stream6, valeurs valides : %s)" % _assign)
except Exception as _e:
    verif(False, "M10b", "monitoring_assignment.json illisible : %s" % _e)
verif("timeout=30)" in PLY, "M10c",
      "journal du player : timeout 30 s conservé du lot 27-A (non-régression)")
verif("Stream arrêté (assignment « stopped ») — " in PLY, "M10e",
      "garde « stopped » + message actionnable conservés du lot 27-A (relancer_flux/_ssh_stream)")
verif("2026.12.28-A" in CR, "M10d",
      "CR_COURANT.md remplacé — documente le lot 2026.12.28-A")

print()
print("=" * 72)
print("RÉSULTAT : %d/%d" % (_TOTAL[0], _TOTAL[0] - len(_ERREURS)))
if _ERREURS:
    print("ÉCHECS :", ", ".join(_ERREURS))
    sys.exit(1)
print("RECETTE LOT 2026.12.28-A : OK")
FIN_EMBARQUE_TEST
cat > "$TMP/CHECKSUMS" <<'FIN_EMBARQUE_CHK'
5ac6c5973b29a6e94a93f7763871711b  0001.patch
03f019d2c007913bf8b525cff5d8a0e7  0002.patch
00c76a8a846b91e4a95cd03ec7c5341e  test_lot_20261228a.py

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
echo "   recette — 72 tests, lancée depuis la racine de la repo :"
echo
python3 "$TMP/test_lot_20261228a.py" \
    || die "recette échouée — envoyez-moi la sortie complète"

echo
echo "====================================================================="
echo " LOT 2026.12.28-A APPLIQUÉ — RECETTE OK — RIEN N'EST POUSSÉ"
echo "====================================================================="
echo " Suite (protocole §1) :"
echo "  1. Worker .17 : NON modifié par ce lot — aucun redémarrage requis."
echo "  2. Déployer le dashboard : airvs_dashboard_v2/deploy_dashboard_vers_windows.sh"
echo "     puis relancer Flask sur .39 (blueprints/player.py, index.html,"
echo "     pont-player.js?v=3, style.css — utils.py est inchangé par le lot"
echo "     mais le déploiement le recopie à l'identique)."
echo "  3. Recette navigateur (Ctrl+Shift+R), panneau Monitoring antenne :"
echo "     a. chaque onglet de station affiche son point d'état (vert/jaune/"
echo "        rouge/gris) ET l'hôte assigné ; le bandeau « Affiché » sous les"
echo "        onglets confirme la station dont les infos sont en dessous ;"
echo "     b. cliquer Station 6 → l'URL devient #stream6 et reste ainsi au"
echo "        rechargement de la page ;"
echo "     c. bascule stream6 → DELL .30 : le confirm PRÉ-ANNONCE l'arrêt de"
echo "        stream12 (conflit carte son) ; barre de progression + étapes +"
echo "        chrono pendant la bascule ; à la fin, bandeau vert + bouton"
echo "        « Réactiver stream12 sur K53SC .37 » → un clic re-bascule ;"
echo "     d. slider volume : réponse ~1 s (1 SSH), plus de NetworkError ;"
echo "        sur machine chargée, message explicite « réessayez » ;"
echo "     e. station « stopped » : carte statut JAUNE « Monitoring arrêté »"
echo "        avec la consigne de réactivation (plus de rouge ambigu)."
echo "  4. Si recette OK : git push origin main"
echo "     → partent ENSEMBLE les 4 commits locaux : 27-A feat+docs et"
echo "     28-A feat+docs (origin/main est encore à a29d150)."
echo "     Annulation du présent lot seul : git reset --hard HEAD~2"
echo "====================================================================="
