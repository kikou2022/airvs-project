#!/usr/bin/env bash
# ============================================================================
#  INSTALLEUR AUTOCONTENU — Lot 2026.12.27-A « résilience SSH monitoring player »
# ----------------------------------------------------------------------------
#  garde « stopped » sur toutes les relances (fin du ssh None@None et du
#  message sec) · journal du player lu avec timeout 30 s + ConnectTimeout 8 s
#  (fin du « ⚠ Timeout SSH (10s) » après une relance réussie) · option
#  « ⛔ Arrêté » visible dans le sélecteur d'hôte · rafraîchissements
#  statut/journal décalés · pont-player.js ?v=2 (cache-buster).
#
#  CE FICHIER CONTIENT TOUT : les 2 patchs git + la recette (31 tests).
#  Rien d'autre à télécharger. Rien à extraire. Aucun dossier de lot requis.
#
#  Usage  : bash installe_lot_20261227A.sh [chemin-de-la-repo]
#  Défaut : ~/Documents/Projets_2026/Projet_AIRVS/dashboard
#
#  Prérequis : lot 2026.12.26-A APPLIQUÉ (et poussé) — le contrôleur
#  vérifie le générateur 2026.12.26-A et le marqueur PLAYER_BP_VERSION,
#  il refuse sinon. Les 2 commits créés restent LOCAUX.
#  Ré-exécutable sans risque (2e passage : lot détecté, recette seule).
#  Annulation juste après installation : git reset --hard HEAD~2
#  (retire les 2 commits du lot 27-A uniquement).
#
#  CE LOT NE TOUCHE AUCUN FICHIER airvs_worker/ — le worker .17 n'a PAS
#  besoin d'être redémarré (seul le dashboard .39 est à redéployer).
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

echo "== [3/5] contrôle de la base : lot 2026.12.26-A appliqué =="
PLAYER="airvs_dashboard_v2/blueprints/player.py"
GEN="airvs_worker/generateur_grille_sequences.py"
[ -f "$PLAYER" ] || die "blueprint player introuvable — ce n'est pas la bonne repo"
[ -f "$GEN" ] || die "générateur introuvable — les lots 25-B/26-A ne sont pas appliqués ici"
DEJA=0
if grep -q 'PLAYER_BP_VERSION = "2026.12.27-A"' "$PLAYER"; then
    DEJA=1
    echo "   base OK — le lot 27-A est DÉJÀ appliqué : passage direct à la recette"
elif grep -q 'VERSION_GENERATEUR = "2026.12.26-A"' "$GEN"; then
    echo "   base OK (générateur 2026.12.26-A présent) — HEAD : $(git log --oneline -1)"
else
    die "générateur ni 26-A ni lot 27-A détecté — appliquer d'abord le lot 2026.12.26-A (bash installe_lot_20261226A.sh)"
fi

echo "== [4/5] écriture des fichiers embarqués + contrôle md5 =="
TMP="$(mktemp -d /tmp/lot27a.XXXXXX)" || die "mktemp impossible"
trap 'rm -rf "$TMP"' EXIT
cat > "$TMP/0001.patch" <<'FIN_EMBARQUE_0001'
From 3b4a2aa0139abafd8399da8cab6241a5ea9a8f9b Mon Sep 17 00:00:00 2001
From: Z <z@container>
Date: Sun, 27 Dec 2026 14:54:55 +0000
Subject: [PATCH 1/2] =?UTF-8?q?fix(player):=20resilience=20SSH=20monitorin?=
 =?UTF-8?q?g=20=E2=80=94=20ConnectTimeout=20+=20journal=2030=20s=20+=20gar?=
 =?UTF-8?q?de=20stopped?=
MIME-Version: 1.0
Content-Type: text/plain; charset=UTF-8
Content-Transfer-Encoding: 8bit

- utils.py : _ssh_debian3/_ssh_generic timeout PARAMETRABLE (10 s defaut)
  + ConnectTimeout=8 dans la commande (hote injoignable echoue VITE avec
  le message de ssh) ; le message de timeout cite le delai ET l'hote
- player.py : journal du player lu avec timeout=30 (journalctl pouvait
  depasser 10 s juste apres une relance reussie -> « Timeout SSH (10s) »
  dans la page) ; garde « stopped » sur relancer_flux (avant : ssh
  None@None) ; message « Stream arrete » actionnable ; PLAYER_BP_VERSION
- pont-player.js : statut puis journal DECales apres action/changement
  de flux (plus de poignees de main SSH concurrentes sur machine
  chargee) ; option « Arrete » toujours visible dans le dropdown (l'etat
  « stopped » etait invisible — cause du correctif manuel du 27/12) ;
  libelles bascule ; libelle volume au prefixe
- index.html : pont-player.js ?v=1 -> ?v=2 (cache-buster)
---
 airvs_dashboard_v2/blueprints/player.py       | 44 +++++++++++++------
 airvs_dashboard_v2/index.html                 |  4 +-
 .../static/js/modules/pont-player.js          | 43 ++++++++++++++----
 airvs_dashboard_v2/utils.py                   | 31 ++++++++++---
 4 files changed, 91 insertions(+), 31 deletions(-)

diff --git a/airvs_dashboard_v2/blueprints/player.py b/airvs_dashboard_v2/blueprints/player.py
index ca43d90..9302a21 100644
--- a/airvs_dashboard_v2/blueprints/player.py
+++ b/airvs_dashboard_v2/blueprints/player.py
@@ -40,6 +40,11 @@ _logging2 = _logging2.getLogger(__name__)
 
 player_bp = Blueprint('player', __name__)
 
+# Lot 2026.12.27-A — résilience SSH du monitoring player (CR du lot) :
+# garde « stopped » sur relancer_flux, timeout paramétrable du journal (30 s),
+# message « Stream arrêté » actionnable, option « ⛔ Arrêté » dans le dropdown.
+PLAYER_BP_VERSION = "2026.12.27-A"
+
 
 # ═══════════════════════════════════════════
 # Helpers multi-stations
@@ -105,11 +110,14 @@ def _get_stream_config(stream_id=None):
     }
 
 
-def _ssh_stream(s, cmd):
+def _ssh_stream(s, cmd, timeout=10):
     if not s.get("ssh_host"):
-        return -1, "", "Stream arrêté"
-    """SSH vers la machine du stream config s."""
-    return _ssh_generic(s['ssh_user'], s['ssh_host'], cmd)
+        # Lot 2026.12.27-A : message actionnable (avant : « Stream arrêté » sec,
+        # sans dire comment réactiver — l'exploitant a dû éditer le JSON à la main).
+        return -1, "", ("Stream arrêté (assignment « stopped ») — réactivez-le "
+                        "via le sélecteur d'hôte du panneau monitoring")
+    """SSH vers la machine du stream config s (timeout paramétrable)."""
+    return _ssh_generic(s['ssh_user'], s['ssh_host'], cmd, timeout=timeout)
 
 
 def _ssh_cat_file_stream(s, remote_path):
@@ -198,17 +206,21 @@ def relancer_flux(stream_id=None):
     s = _get_stream_config(stream_id)
     if not s:
         return jsonify({"status": "error", "message": f"Stream inconnu: {stream_id}"}), 404
+    if not s.get("ssh_host"):
+        # Lot 2026.12.27-A : garde « stopped » — avant, la commande SSH était
+        # construite avec None@None (ssh_host vide pour un stream arrêté).
+        return jsonify({"status": "error",
+                        "message": "Stream arrêté (assignment « stopped ») — "
+                                   "réactivez-le via le sélecteur d'hôte du "
+                                   "panneau monitoring"}), 400
     try:
-        cmd = [
-            "ssh", f"{s['ssh_user']}@{s['ssh_host']}",
-            f"sudo systemctl restart {s['service_name']}"
-        ]
-        result = sp.run(cmd, capture_output=True, text=True, timeout=10,
-                        creationflags=_SUBPROCESS_CREATIONFLAGS)
-        if result.returncode == 0:
+        # Lot 2026.12.27-A : passe par _ssh_stream (BatchMode, StrictHostKeyChecking,
+        # ConnectTimeout, timeout paramétrable) au lieu d'un sp.run direct.
+        rc, stdout, stderr = _ssh_stream(s, f"sudo systemctl restart {s['service_name']}")
+        if rc == 0:
             return jsonify({"status": "success", "message": f"Redémarrage envoyé à {s['label']}."})
         else:
-            return jsonify({"status": "error", "message": f"Erreur SSH : {result.stderr or 'sortie vide'}"}), 500
+            return jsonify({"status": "error", "message": f"Erreur SSH : {stderr or stdout or 'sortie vide'}"}), 500
     except Exception as e:
         return jsonify({"status": "error", "message": str(e)}), 500
 
@@ -348,9 +360,13 @@ def api_airvs_player_journal(stream_id=None):
         return jsonify({"status": "error", "journal": f"Stream inconnu: {stream_id}"}), 404
     lignes = request.args.get('lignes', 50, type=int)
     lignes = min(lignes, 200)
+    # Lot 2026.12.27-A : 30 s au lieu de 10 — juste après une relance du service,
+    # la machine cible est chargée (mpv, ALSA, DB) et la lecture journalctl
+    # pouvait dépasser 10 s : la page affichait « ⚠ Timeout SSH (10s) » après
+    # une relance pourtant RÉUSSIE.
     rc, stdout, stderr = _ssh_stream(s,
-        f"journalctl -u {s['service_name']} --no-pager -n {lignes} --output=cat"
-    )
+        f"journalctl -u {s['service_name']} --no-pager -n {lignes} --output=cat",
+        timeout=30)
     if rc == 0:
         if stdout:
             return jsonify({"status": "ok", "journal": stdout})
diff --git a/airvs_dashboard_v2/index.html b/airvs_dashboard_v2/index.html
index fa5711b..595c71a 100644
--- a/airvs_dashboard_v2/index.html
+++ b/airvs_dashboard_v2/index.html
@@ -6032,8 +6032,8 @@
 <script src="/static/js/modules/shazam-animateurs.js?v=9"></script>
 <!-- PHASE 3 - Étape 2/5 : shazam-animateurs (appel direct window._onShazamMatchResult / window._onAnimateursMatchResult) -->
 <!-- ══════════════════════════════════════════════════ -->
-<script src="/static/js/modules/pont-player.js?v=1"></script>
-<!-- PHASE 3 - Étape 3/5 : pont-player (player, archives, flux, spectrum, lecteur) -->
+<script src="/static/js/modules/pont-player.js?v=2"></script>
+<!-- PHASE 3 - Étape 3/5 : pont-player (player, archives, flux, spectrum, lecteur) — lot 2026.12.27-A : ?v=2 (résilience SSH monitoring) -->
 <script src="/static/js/modules/stats-audience.js?v=1"></script>
 <!-- PHASE 3 - Étape 4/5 : stats-audience (onglet Audience, stats agrégées) -->
 <script src="/static/js/modules/sync-azuracast.js?v=18"></script>
diff --git a/airvs_dashboard_v2/static/js/modules/pont-player.js b/airvs_dashboard_v2/static/js/modules/pont-player.js
index 1ab5a49..63965b8 100644
--- a/airvs_dashboard_v2/static/js/modules/pont-player.js
+++ b/airvs_dashboard_v2/static/js/modules/pont-player.js
@@ -107,6 +107,7 @@
         var currentHost = sel.dataset.currentHost || '';
         if (currentHost === 'dell') return 'DELL .30';
         if (currentHost === 'k53sc') return 'K53SC .37';
+        if (currentHost === 'stopped') return 'aucun hôte (stream arrêté)';
         return 'le serveur';
     }
 
@@ -119,11 +120,17 @@
             .then(function(data) {
                 btn.innerHTML = originalText;
                 btn.disabled = false;
-                // Petit délai avant de refresh le status
+                // Lot 2026.12.27-A : délai AVANT de rafraîchir le statut, puis le
+                // journal un peu plus tard — juste après une relance, la machine
+                // cible est chargée (mpv, ALSA, DB) : décaler les deux appels SSH
+                // évite de faire concourir deux poignées de main SSH et le
+                // « ⚠ Timeout SSH » dans le journal.
                 setTimeout(function() {
                     fetchPlayerStatus();
-                    fetchPlayerJournal();
                 }, 1500);
+                setTimeout(function() {
+                    fetchPlayerJournal();
+                }, 4000);
                 alert(data.message);
             })
             .catch(function() {
@@ -331,10 +338,14 @@
             btn.innerHTML = '🔄 Changer de flux';
             alert(data.message);
             fetchFluxConfig();
+            // Lot 2026.12.27-A : statut puis journal décalés (machine chargée
+            // juste après le changement de flux — même motif que playerAction).
             setTimeout(function() {
                 fetchPlayerStatus();
-                fetchPlayerJournal();
             }, 2000);
+            setTimeout(function() {
+                fetchPlayerJournal();
+            }, 4500);
         })
         .catch(function() {
             btn.disabled = false;
@@ -745,6 +756,14 @@
                     var label = h === 'dell' ? 'DELL .30' : (h === 'k53sc' ? 'K53SC .37' : h);
                     html += '<option value="' + h + '"' + selected + '>' + label + '</option>';
                 });
+                // Lot 2026.12.27-A : option « ⛔ Arrêté » TOUJOURS visible et
+                // sélectionnée quand c'est l'état réel — avant, un stream assigné
+                // « stopped » n'apparaissait nulle part dans le dropdown (aucune
+                // option sélectionnée → le navigateur affichait le 1er hôte :
+                // confusion, l'exploitant a dû éditer le JSON à la main).
+                html += '<option value="stopped"'
+                      + (streamInfo.assigned_to === 'stopped' ? ' selected' : '')
+                      + '>⛔ Arrêté (aucun hôte)</option>';
                 sel.innerHTML = html;
             })
             .catch(function(err) {
@@ -768,7 +787,9 @@
                 } else {
                     slider.value = 0;
                     slider.disabled = true;
-                    label.textContent = data.message === 'Stream arrêté' ? 'Arrêté' : '—';
+                    // Lot 2026.12.27-A : le message backend « Stream arrêté (… » est
+                    // désormais plus long — préfixe au lieu d'égalité stricte.
+                    label.textContent = String(data.message || '').indexOf('Stream arrêté') === 0 ? 'Arrêté' : '—';
                 }
             })
             .catch(function(err) {
@@ -816,14 +837,20 @@
         if (newHost === currentHost) return;
 
         var streamLabel = currentStreamId === 'stream12' ? 'Station 7 (stream12)' : 'Station 6 (stream6)';
-        var newHostLabel = newHost === 'dell' ? 'DELL .30' : 'K53SC .37';
-        var currentHostLabel = currentHost === 'dell' ? 'DELL .30' : 'K53SC .37';
+        // Lot 2026.12.27-A : libellés et message adaptés à « stopped »
+        var newHostLabel = newHost === 'dell' ? 'DELL .30'
+            : (newHost === 'k53sc' ? 'K53SC .37' : '⛔ Arrêté (aucun hôte)');
+        var currentHostLabel = currentHost === 'dell' ? 'DELL .30'
+            : (currentHost === 'k53sc' ? 'K53SC .37'
+            : (currentHost === 'stopped' ? '⛔ Arrêté' : 'le serveur'));
+        var actionTxt = newHost === 'stopped'
+            ? 'Le service actuel sera ARRÊTÉ (aucun redémarrage ailleurs).'
+            : 'Le service actuel sera arrêté et le nouveau sera démarré.\nL\'audio peut être coupé pendant quelques secondes.';
 
         if (!confirm(
             'Basculer le monitoring de ' + streamLabel + '\n' +
             'de ' + currentHostLabel + ' vers ' + newHostLabel + ' ?\n\n' +
-            'Le service actuel sera arrêté et le nouveau sera démarré.\n' +
-            'L\'audio peut être coupé pendant quelques secondes.'
+            actionTxt
         )) {
             // Annulé : remettre le dropdown à la valeur courante
             fetchMonitoringAssignment();
diff --git a/airvs_dashboard_v2/utils.py b/airvs_dashboard_v2/utils.py
index 6ea4274..929a22f 100644
--- a/airvs_dashboard_v2/utils.py
+++ b/airvs_dashboard_v2/utils.py
@@ -147,40 +147,57 @@ def _charger_config_json():
         return {}
 
 
-def _ssh_debian3(commande):
-    """Execute une commande SSH sur Debian 3 et retourne (returncode, stdout, stderr)."""
+def _ssh_debian3(commande, timeout=10):
+    """Execute une commande SSH sur Debian 3 et retourne (returncode, stdout, stderr).
+
+    Lot 2026.12.27-A : timeout PARAMETRABLE (10 s par defaut) et
+    ConnectTimeout=8 — une machine injoignable echoue VITE avec un message
+    ssh explicite, au lieu d'attendre le timeout global du subprocess ;
+    le message de timeout cite le delai reellement accorde.
+    """
     from config import DEBIAN_3_SSH_USER, DEBIAN_3_IP, _SUBPROCESS_CREATIONFLAGS
     try:
         cmd = ["ssh", "-o", "BatchMode=yes", "-o", "StrictHostKeyChecking=no",
+               "-o", f"ConnectTimeout={min(8, timeout)}",
        f"{DEBIAN_3_SSH_USER}@{DEBIAN_3_IP}", commande]
         result = sp.run(cmd, capture_output=True, text=True,
                         encoding='utf-8', errors='replace',
-                        timeout=10, creationflags=_SUBPROCESS_CREATIONFLAGS)
+                        timeout=timeout, creationflags=_SUBPROCESS_CREATIONFLAGS)
         # Defensif : stdout/stderr peuvent etre None dans certains cas limites
         return result.returncode, (result.stdout or "").strip(), (result.stderr or "").strip()
     except sp.TimeoutExpired:
-        return -1, "", "Timeout SSH (10s)"
+        return -1, "", (f"Timeout SSH ({timeout}s) — {DEBIAN_3_SSH_USER}@{DEBIAN_3_IP} "
+                        "ne repond pas assez vite (machine chargee ?)")
     except Exception as e:
         return -1, "", str(e)
 
 
-def _ssh_generic(user, host, commande):
+def _ssh_generic(user, host, commande, timeout=10):
     """Execute une commande SSH sur n'importe quelle machine.
     Version generique de _ssh_debian3 (qui est hardcodee pour Debian 3).
 
     Phase 1 multi-stations (2026-10-29) : utilisee par player.py pour
     monitorer stream6 (K53SC .37) en plus de stream12 (DELL .30).
+
+    Lot 2026.12.27-A : timeout PARAMETRABLE (10 s par defaut — le journal
+    du player demande 30 s : juste apres un redemarrage de service, la
+    machine cible est chargee (mpv, ALSA, DB) et une poignee de main SSH
+    pouvait depasser les 10 s, ce qui affichait « Timeout SSH (10s) »
+    dans le journal du player). ConnectTimeout=8 : un hote injoignable
+    echoue vite avec le message de ssh, distinguable du timeout global.
     """
     from config import _SUBPROCESS_CREATIONFLAGS
     try:
         cmd = ["ssh", "-o", "BatchMode=yes", "-o", "StrictHostKeyChecking=no",
+               "-o", f"ConnectTimeout={min(8, timeout)}",
                f"{user}@{host}", commande]
         result = sp.run(cmd, capture_output=True, text=True,
                         encoding='utf-8', errors='replace',
-                        timeout=10, creationflags=_SUBPROCESS_CREATIONFLAGS)
+                        timeout=timeout, creationflags=_SUBPROCESS_CREATIONFLAGS)
         return result.returncode, (result.stdout or "").strip(), (result.stderr or "").strip()
     except sp.TimeoutExpired:
-        return -1, "", "Timeout SSH (10s)"
+        return -1, "", (f"Timeout SSH ({timeout}s) — {user}@{host} ne repond pas "
+                        "assez vite (machine chargee ?)")
     except Exception as e:
         return -1, "", str(e)
 
-- 
2.47.3

FIN_EMBARQUE_0001
cat > "$TMP/0002.patch" <<'FIN_EMBARQUE_0002'
From f5a9d3e480fa0140d3599d8713c60fb68cc12ccf Mon Sep 17 00:00:00 2001
From: Z <z@container>
Date: Sun, 27 Dec 2026 14:55:31 +0000
Subject: [PATCH 2/2] =?UTF-8?q?docs(cr):=20CR=20remplace=20=E2=80=94=20lot?=
 =?UTF-8?q?=202026.12.27-A=20resilience=20SSH=20player?=
MIME-Version: 1.0
Content-Type: text/plain; charset=UTF-8
Content-Transfer-Encoding: 8bit

---
 comptes_rendus/CR_COURANT.md | 237 ++++++++++++++++++++---------------
 1 file changed, 135 insertions(+), 102 deletions(-)

diff --git a/comptes_rendus/CR_COURANT.md b/comptes_rendus/CR_COURANT.md
index 46dd1e7..9dfac50 100644
--- a/comptes_rendus/CR_COURANT.md
+++ b/comptes_rendus/CR_COURANT.md
@@ -2,123 +2,156 @@
 
 > Fichier roulant : remplacé à chaque étape importante (jamais empilé).
 > Historique complet : `git log -p -- comptes_rendus/CR_COURANT.md`.
-> **Mis à jour : 26/12/2026 — lot « 2026.12.26-A » (ergonomie de lecture
-> de la grille : séparation des lignes, détourage des cadrans, fenêtre
-> doublée) — livré par INSTALLATEUR AUTOCONTENU, en attente
-> d'application** · base : lot 25-B appliqué localement (non poussé —
-> les 2 commits 25-B + les 2 commits 26-A partiront ENSEMBLE au push ·
-> les 3 commits du 22/12 sont poussés) · Rédaction : session agent IA
-> du 26/12.
-
-## Dernière étape — Lot 2026.12.26-A : ergonomie de la grille Séquences
-
-### 0. Origine (26/12)
-
-- Recette 25-B PASSÉE côté exploitation (cadran + tableau OK avec les
-  données réelles). Avant le push, l'exploitant demande trois retouches
-  de lecture : (1) séparation visuelle de chaque ligne de séquence dans
-  chaque mode ; (2) détourage des cadrans par un cercle bien marqué ;
-  (3) hauteur de la fenêtre d'affichage de la grille AU MOINS DOUBLÉE
-  (ne plus dépendre de l'ascenseur du navigateur). Même message :
-  l'exploitant VALIDE l'installateur autocontenu comme norme de
-  livraison des lots à venir.
-
-### 1. Contenu livré — 2 commits (1 feat + 1 docs(cr), protocole §4)
+> **Mis à jour : 27/12/2026 — lot « 2026.12.27-A » (résilience SSH du
+> monitoring player : garde « stopped », timeout journal 30 s +
+> ConnectTimeout 8 s, option « ⛔ Arrêté » visible dans le sélecteur,
+> rafraîchissements statut/journal décalés) — livré par INSTALLATEUR
+> AUTOCONTENU, en attente d'application** · base : lots 25-B et 26-A
+> APPLIQUÉS ET POUSSÉS (origin/main à jour) · Rédaction : session agent
+> IA du 27/12.
+
+## Dernière étape — Lot 2026.12.27-A : résilience SSH du monitoring player (onglet Pont Player)
+
+### 0. Origine (27/12)
+
+- Incident en deux temps sur l'onglet Pont Player :
+  (1) `monitoring_assignment.json` portait `stream12: "stopped"`
+  (arrêt volontaire, Option C) — la relance du player .30 depuis l'UI
+  était impossible : le dropdown d'hôte n'affiche PAS l'état « arrêté »
+  (aucune option sélectionnée → le navigateur montre le premier hôte,
+  DELL, qui n'est PAS l'état réel), les boutons renvoient un « Stream
+  arrêté » sec sans recette, et la route `/relancer_flux` construisait
+  carrément `ssh None@None`. Correctif rapide manuel (PowerShell) :
+  `stream12 → "dell"` → la relance du player .30 a fonctionné.
+  (2) juste après, le journal du player affichait « ⚠ Timeout SSH
+  (10s) » : le journalctl est lu par SSH avec un timeout subprocess de
+  10 s non paramétrable, et la page rafraîchit statut ET journal 1,5 s
+  après l'action — deux poignées de main SSH simultanées vers une
+  machine alors chargée (démarrage du service : mpv, ALSA, DB), le tout
+  sur un flux permanent (statut toutes les 15 s, flux toutes les 10 s —
+  chaque appel ouvre une NOUVELLE session SSH ; l'OpenSSH de Windows ne
+  fait pas de multiplexage).
+- L'exploitant demande le lot de correctif conforme à la norme
+  installateur autocontenu (§5).
+
+### 1. Contenu livré — 2 commits (1 fix + 1 docs(cr), protocole §4)
 
 | Fichier | Nature |
 |---|---|
-| `airvs_worker/generateur_grille_sequences.py` | v2026.12.26-A — **séparation des lignes** : filets renforcés (var(--ligne2)) + zébrure alternée (une ligne sur deux) sur journée, patron de l'heure, tableau et horloge « lignes horaires » ; maille semaine doublée (2 px) ; **détourage** : cercle extérieur bien marqué (r 237) + cercle du moyeu (r 120) en mode cadran, cercle r 242 + graduations dégagées (r 254) en mode anneaux (anneaux compactés pas 13) ; VERSION_GENERATEUR 2026.12.26-A |
-| `airvs_dashboard_v2/index.html` | iframe `#seq-iframe` : hauteur DOUBLÉE — `calc(100vh - 250px)` → `calc(200vh - 500px)`, `min-height` 480 → 960 px |
-| `PROTOCOLE_LIVRAISONS.md` | amendement §5 : la livraison d'un lot devient un INSTALLATEUR AUTOCONTENU (1 fichier, 1 commande) — remplace le dossier multi-fichiers + LISEZMOI |
-
-### 2. La garde générateur joue (pourquoi la recette marchera)
-
-Le cache .17 a été écrit par le générateur 2026.12.25-B (méta
-`generateur`). Au premier « Régénérer » après redémarrage du worker,
-le md5-skip détecte `2026.12.25-B ≠ 2026.12.26-A` → régénération
-complète (log « Générateur mis à jour (2026.12.25-B → 2026.12.26-A) »)
-→ la grille avec filets/zébrures/cercles remplace l'actuelle dans
-l'iframe doublée. Second clic : « Inchangé (md5 identique, générateur
-2026.12.26-A) ».
-
-### 3. Tests hors-ligne — 68/68 PASS (rejoués sur témoin)
-
-`test_lot_20261226a.py` (embarqué dans l'installateur — export .liq de
-recette intégré, aucun fichier externe) : H1–H9 + W1–W4 = recette 25-B
-inchangée aux versions près (la non-régression est re-testée à chaque
-lot) + **E1–E8** : filets/zébrures journée (E1), maille semaine (E2),
-patron heure (E3), tableau (E4), horloge lignes avec piste teintée
-(E5), cercles cadran r 237/r 120 (E6), cercle anneaux r 242 +
-graduations r 254 + pas 13 (E7), iframe doublée `calc(200vh - 500px)`/
-960 px (E8). Contrôle visuel (captures des 7 vues) : cercles confirmés
-cadran + anneaux, filets confirmés partout, zébrure vérifiée aux styles
-calculés et au pixel.
-
-### 4. Livraison — installateur autocontenu (nouvelle norme)
-
-- **`installe_lot_20261226A.sh`** : UN fichier contenant les 2 patchs
-  git + la recette 68 tests ; `bash installe_lot_20261226A.sh` fait
-  tout (contrôle md5 interne, nettoyage d'une session git am
-  interrompue le cas échéant, git am des 2 commits — LOCAUX, rien n'est
-  poussé —, recette depuis la racine de la repo). Ré-exécutable sans
-  risque (2ᵉ passage : lot détecté, recette seule). md5 publié dans le
-  chat.
-- Prérequis : lot 25-B appliqué (le contrôleur refuse sinon, message
-  explicite). Annulation : `git reset --hard` à l'état d'avant-lot
-  (les 2 commits 25-B restent, non poussés).
+| `airvs_dashboard_v2/utils.py` | `_ssh_debian3` / `_ssh_generic` : timeout **paramétrable** (10 s par défaut) ; **`ConnectTimeout=8`** dans la commande ssh (un hôte injoignable échoue VITE avec le message propre de ssh, distinguable du timeout global) ; le message de timeout cite le délai ET l'hôte — plus de « Timeout SSH (10s) » brut |
+| `airvs_dashboard_v2/blueprints/player.py` | journal du player lu avec **timeout=30** (journalctl sur machine chargée pouvait dépasser 10 s → « ⚠ Timeout SSH (10s) » juste après une relance RÉUSSIE) ; **garde « stopped »** sur `relancer_flux` (avant : `ssh None@None`) ; message « Stream arrêté » **actionnable** (« réactivez-le via le sélecteur d'hôte du panneau monitoring ») ; `PLAYER_BP_VERSION = "2026.12.27-A"` (marqueur du lot) |
+| `airvs_dashboard_v2/static/js/modules/pont-player.js` | statut puis journal **décalés** après une action (1500/4000 ms) et après un changement de flux (2000/4500 ms) — plus de poignées de main SSH concurrentes sur une machine chargée ; option **« ⛔ Arrêté (aucun hôte) »** toujours construite dans le dropdown et sélectionnée quand l'assignment est « stopped » ; libellés de bascule adaptés (arrêt pur vs stop-and-replace) ; libellé volume testé au préfixe |
+| `airvs_dashboard_v2/index.html` | `pont-player.js ?v=1 → ?v=2` (cache-buster — le navigateur ne servira plus l'ancien JS) |
+
+### 2. Pourquoi ça marche
+
+- La relance sur un stream « stopped » dit désormais exactement quoi
+  faire (le sélecteur d'hôte) — plus jamais d'édition manuelle du JSON ;
+  l'option « ⛔ Arrêté » affiche l'état RÉEL dans le dropdown (fin de la
+  confusion du 27/12 : le dropdown montrait DELL alors que l'assignment
+  était « stopped »).
+- Journal à 30 s + ConnectTimeout 8 s : un journalctl lent sur une
+  machine qui vient de relancer son service passe ; un hôte réellement
+  injoignable est signalé en 8 s avec le message de ssh (et non plus le
+  timeout brut du subprocess).
+- Rafraîchissements décalés : plus jamais deux SSH simultanés vers la
+  même machine juste après une action.
+
+### 3. Tests hors-ligne — 31/31 PASS (rejoués sur témoin)
+
+`test_lot_20261227a.py` (embarqué dans l'installateur — stdlib seule,
+aucun réseau, aucun module externe : la repo de la pige n'a pas
+flask/dotenv) : **V1-V3** versions (marqueur du lot ; générateur
+2026.12.26-A et WORKER_VERSION 2026.12.25-B inchangés — aucun fichier
+worker modifié) · **C1** config réelle du dépôt (Debian 3 =
+sebastien@192.168.1.30) · **S1-S6** helpers SSH réels de utils.py
+(extraction texte + instrumentation : signature timeout,
+ConnectTimeout=8, `min(8, timeout)`, message « Timeout SSH (30s) —
+user@host … », passthrough des défauts) · **P0-P6** helpers player
+réels avec la VRAIE config MONITORING_STREAMS extraite de config.py
+(assignment « stopped » → config minimale ; hosts réels dell/k53sc ;
+message actionnable ; transmission du timeout ; fallback du fichier
+d'assignment absent) · **R1-R3** routes (garde dans relancer_flux, plus
+de `None@None`, journal timeout=30, les 28 routes du blueprint toujours
+là) · **J1-J7** frontend (rafraîchissements décalés 1500/4000 et
+2000/4500, option « ⛔ Arrêté », libellés bascule, polling 15 s intact,
+cache-buster ?v=2, libellé volume au préfixe) · **N1** non-régression
+26-A (iframe Séquences toujours doublée).
+
+### 4. Livraison — installateur autocontenu (norme §5)
+
+- **`installe_lot_20261227A.sh`** : UN fichier contenant les 2 patchs
+  git + la recette 31 tests ; `bash installe_lot_20261227A.sh` fait tout
+  (contrôle md5 interne, nettoyage d'une session git am interrompue le
+  cas échéant, git am des 2 commits — LOCAUX, rien n'est poussé —,
+  recette depuis la racine de la repo). Ré-exécutable sans risque
+  (2ᵉ passage : lot détecté, recette seule). md5 publié dans le chat.
+- Prérequis : lot 2026.12.26-A appliqué (le contrôleur vérifie le
+  générateur 2026.12.26-A et le marqueur PLAYER_BP_VERSION, il refuse
+  sinon avec un message explicite). Annulation : `git reset --hard
+  HEAD~2` (retire les 2 commits du lot 27-A uniquement).
 
 ### 5. Déploiement et recette (protocole §1/§2)
 
-1. Redémarrer le worker .17 (repo = dossier de production, le git am a
-   déjà mis à jour le générateur — AUCUNE copie).
-2. `deploy_dashboard_vers_windows.sh` + relance Flask sur .39
-   (index.html : iframe doublée).
-3. Recette navigateur : onglet « Séquences » → « 🔄 Régénérer » →
-   log worker « Générateur mis à jour (2026.12.25-B → 2026.12.26-A) »
-   → grille actualisée dans la fenêtre DOUBLÉE ; vérifier : filets
-   entre lignes (journée/patron/tableau/lignes horaires), cercles de
-   détourage (cadran + anneaux) ; 2ᵉ clic → « Inchangé (md5
-   identique, générateur 2026.12.26-A) ».
-4. Push unique : les 4 commits (25-B feat+docs, 26-A feat+docs)
-   partent ENSEMBLE (`git push origin main`) une fois la recette OK.
+1. **AUCUN redémarrage du worker .17** : le lot ne touche AUCUN fichier
+   `airvs_worker/` (le git am ne fait qu'avancer la repo — le worker
+   tourne en place, rien ne change pour lui).
+2. Déployer le dashboard : `airvs_dashboard_v2/deploy_dashboard_vers_windows.sh`
+   puis relancer Flask sur .39 (utils.py, player.py, pont-player.js,
+   index.html).
+3. Recette navigateur (Ctrl+Shift+R d'abord — pont-player.js ?v=2) :
+   onglet « Pont Player » → (a) dropdown hôte de stream12 : « DELL
+   .30 » ET « ⛔ Arrêté (aucun hôte) » listés, la valeur affichée =
+   l'état réel ; (b) « 🔄 Redémarrer le player » → alert de succès →
+   journal rafraîchi à +4 s SANS « ⚠ Timeout SSH » ; (c) bascule
+   « ⛔ Arrêté » → « DELL .30 » → service démarré + assignment réécrit
+   par l'UI (plus jamais à la main) ; (d) sur un stream arrêté :
+   libellé volume « Arrêté ».
+4. Push : `git push origin main` — les 2 commits du lot 27-A partent
+   seuls (25-B et 26-A sont déjà poussés).
 
 ### 6. Points de vigilance
 
-1. WORKER_VERSION reste 2026.12.25-B : le worker n'est PAS modifié par
-   ce lot (seuls générateur + index.html changent) — l'appariement
-   worker/dashboard reste apparié ; seul VERSION_GENERATEUR monte à
-   2026.12.26-A (c'est lui qui déclenche la régénération du cache).
-2. `categories_radiodj.json` : modification locale non commitée (dossier
-   22/12) — toujours hors périmètre, aucun patch du lot ne la touche.
-3. La hauteur doublée de l'iframe se combine avec l'ascenseur propre de
-   la page (barre de défilement DANS la fenêtre), pas avec une page
-   dashboard étirée : le chrome du dashboard reste visible.
+1. Worker non modifié : WORKER_VERSION 2026.12.25-B et
+   VERSION_GENERATEUR 2026.12.26-A inchangés — l'appariement
+   worker/dashboard reste en place (aucune garde de déploiement jouée).
+2. `categories_radiodj.json` : modification locale non commitée
+   (dossier 22/12) — toujours hors périmètre, aucun patch du lot ne la
+   touche.
+3. Le lot rend la page RÉSILIENTE, il ne change pas la machine cible :
+   si des timeouts persistent AU REPOS (hors relance), investiguer
+   .30 (charge, sshd : UseDNS, MaxStartups) — le nouveau message cite
+   désormais l'hôte et le délai accordé, ce qui distinguera « connexion
+   impossible » (échec ssh à 8 s) de « machine lente » (timeout à 30 s).
+4. `monitoring_assignment.json` reste le fichier de vérité (édité à la
+   main le 27/12 : stream12 → dell) — depuis ce lot, l'UI le réécrit
+   proprement via `/api/monitoring/switch` dans les deux sens
+   (host ↔ stopped).
 
 ## Contexte antérieur (clos — détail dans `git log`)
 
-- **Lot 2026.12.25-B (horloge 24 h + thème sombre + garde générateur)** :
-  APPLIQUÉ sur la pige (recette exploitation OK — base du présent lot),
-  NON POUSSÉ — pousse avec le présent lot.
-- Lot 22/12-A + hotfix 22/12-B (onglet Séquences) : POUSSÉS le 25/12.
+- **Lots 2026.12.25-B et 2026.12.26-A** : appliqués, recettes OK,
+  POUSSÉS — origin/main à jour (base du présent lot).
 - Incident livraison 25-26/12 (dossier multi-fichiers incomplet sur la
   pige + session git am interrompue) : clos par la norme installateur
-  autocontenu (§5 amendé) — l'installateur 25-B a été validé par
-  l'exploitant puis exécuté avec succès.
-- Lots 2026.12.10-A/B/C, 2026.12.17-A : clos, poussés. Diagnostic FLAC,
-  évolution UI monitoring : en attente exploitant. 21.4-a auto-purge :
-  observation active. Vigilance clé API worker ~ligne 211 : lot dédié.
+  autocontenu (§5).
+- Lot 22/12-A + hotfix 22/12-B (onglet Séquences) : poussés le 25/12.
+- Lots 2026.12.10-A/B/C, 2026.12.17-A : clos, poussés. Diagnostic FLAC :
+  en attente exploitant. 21.4-a auto-purge : observation active.
+  Vigilance clé API worker ~ligne 211 : lot dédié.
 
 ## État Phase 21
 
 - 21.1 FAIT · 21.3 FAIT · 21.2 CLOS · **21.4-a OBSERVATION ACTIVE** ;
-  lots 11.30, 12.10, 12.17, 22/12 : clos/poussés ; **lot 25-B appliqué
-  (non poussé) · lot 26-A LIVRÉ (installateur) — application,
-  déploiement, recette puis push unique des 4 commits EN ATTENTE** ;
-  21.5 mis de côté ; reste 21.6 (~2-3 j) ; 21.7 P3/P4.
-- **Prochaines étapes** : (1) `bash installe_lot_20261226A.sh` →
-  déploiement §5 → recette → push unique ; (2) diagnostic FLAC → lot D
-  éventuel ; (3) évolution UI monitoring ; (4) promotion nocturne,
-  enquête crons/backup AzuraCast #2, orphelin « GINETTE KOLINKA »,
-  /tmp 50478 ; (5) runs 21.4-a puis bascule execution ; (6) décision
-  clé API worker ; (7) jumeaux AzuraCast 27418 (21.5) ; (8) 21.7 P3,
-  annexe A, P4 ; (9) 21.6.
+  lots 11.30, 12.10, 12.17, 22/12, 25-B, 26-A : clos/poussés ;
+  **lot 27-A LIVRÉ (installateur) — application, déploiement, recette
+  puis push EN ATTENTE** ; 21.5 mis de côté ; reste 21.6 (~2-3 j) ;
+  21.7 P3/P4.
+- **Prochaines étapes** : (1) `bash installe_lot_20261227A.sh` →
+  déploiement §5 → recette → push ; (2) diagnostic FLAC → lot D
+  éventuel ; (3) évolution UI monitoring (le présent lot couvre la
+  résilience SSH ; les demandes d'affichage restent ouvertes) ;
+  (4) promotion nocturne, enquête crons/backup AzuraCast #2, orphelin
+  « GINETTE KOLINKA », /tmp 50478 ; (5) runs 21.4-a puis bascule
+  execution ; (6) décision clé API worker ; (7) jumeaux AzuraCast
+  27418 (21.5) ; (8) 21.7 P3, annexe A, P4 ; (9) 21.6.
-- 
2.47.3

FIN_EMBARQUE_0002
cat > "$TMP/test_lot_20261227a.py" <<'FIN_EMBARQUE_TEST'
#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Recette — lot 2026.12.27-A (résilience SSH du monitoring player).

À lancer depuis la RACINE de la repo, APRÈS git am des patchs du lot :
    bash installe_lot_20261227A.sh  (la recette y est embarquée)

Contexte de l'incident (27/12) :
  I1 — monitoring_assignment.json portait stream12="stopped" : la relance du
       player .30 depuis l'UI échouait (dropdown sans état « arrêté » visible,
       message « Stream arrêté » sans recette, route relancer_flux construisant
       ssh None@None) — l'exploitant a dû corriger le JSON à la main.
  I2 — après la relance RÉUSSIE, le journal du player affichait
       « ⚠ Timeout SSH (10s) » : le journalctl est lu par SSH avec un timeout
       subprocess de 10 s non paramétrable, et la page rafraîchit statut +
       journal 1,5 s après l'action, sur une machine cible alors chargée
       (démarrage service, mpv, ALSA, DB).

Vérifie, SANS réseau et SANS module externe (stdlib seule — la repo de la
pige n'a pas flask/dotenv) :
  V1-V3 : versions — PLAYER_BP_VERSION 2026.12.27-A (marqueur du lot) ;
        générateur 2026.12.26-A et WORKER_VERSION 2026.12.25-B inchangés
        (aucun fichier worker modifié par ce lot).
  C1    : la config citée par les tests (DEBIAN_3 = sebastien@192.168.1.30)
        est bien celle du dépôt.
  S1-S6 : helpers SSH réels de utils.py (extraction texte + instrumentation) :
        timeout PARAMÉTRABLE (défaut 10 s), ConnectTimeout=8 dans la commande
        (min(8, timeout)), message de timeout citant le délai ET l'hôte.
  P1-P6 : helpers player réels de player.py (extraction texte + vraie config
        MONITORING_STREAMS extraite de config.py) : assignment « stopped » →
        config minimale ; hosts réels dell/k53sc ; message « Stream arrêté »
        ACTIONNABLE ; _ssh_stream transmet le timeout au _ssh_generic ;
        _read_assignment retombe sur les défauts.
  R1-R3 : routes — garde « stopped » dans relancer_flux (plus de ssh None@None,
        passage par _ssh_stream), journal lu avec timeout=30, les 28 routes
        du blueprint sont toujours là.
  J1-J7 : pont-player.js — rafraîchissements statut/journal DÉCALÉS après
        action (1500/4000 ms) et changement de flux (2000/4500 ms), option
        « ⛔ Arrêté (aucun hôte) » toujours présente dans le dropdown,
        libellés « stopped » de la bascule, libellé volume au préfixe,
        polling 15 s intact, cache-buster ?v=2 dans index.html.
  N1    : non-régression 26-A — iframe Séquences toujours doublée.
"""

import ast
import inspect
import json
import re
import subprocess
import sys
import tempfile
import types
from pathlib import Path

# ---------------------------------------------------------------- localisation
ICI = Path(__file__).resolve().parent
RACINE = None
for _base in (Path.cwd(), ICI, ICI.parent, ICI.parent.parent):
    if (_base / "airvs_dashboard_v2" / "blueprints" / "player.py").is_file():
        RACINE = _base
        break
if RACINE is None:
    raise SystemExit("repo dashboard introuvable (airvs_dashboard_v2/) — "
                     "lancer la recette depuis la racine de la repo.")


def _lire(rel):
    return (RACINE / rel).read_text(encoding="utf-8")


src_player = _lire("airvs_dashboard_v2/blueprints/player.py")
src_utils = _lire("airvs_dashboard_v2/utils.py")
src_js = _lire("airvs_dashboard_v2/static/js/modules/pont-player.js")
src_index = _lire("airvs_dashboard_v2/index.html")
src_config = _lire("airvs_dashboard_v2/config.py")
src_worker = _lire("airvs_worker/worker_ubuntu.py")
src_gen = _lire("airvs_worker/generateur_grille_sequences.py")

# ---------------------------------------------------------------- recette
_ERREURS = []
_TOTAL = [0]


def _verif(condition, etiquette, detail):
    _TOTAL[0] += 1
    print(("PASS  " if condition else "FAIL  ") + etiquette + " — " + detail)
    if not condition:
        _ERREURS.append(etiquette)


verif = lambda c, e, d: _verif(c, e, d)  # noqa: E731


def _extraire_def(source, nom):
    """Fonction réelle extraite par TEXTE (même méthode que la recette du
    lot 26-A) : les définitions top-level se coupent au premier retour en
    colonne 0."""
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


# ══════════════════════════════════════════════════════════════════════
# V — versions / C — config citée
# ══════════════════════════════════════════════════════════════════════

verif('PLAYER_BP_VERSION = "2026.12.27-A"' in src_player, "V1",
      "marqueur du lot présent : PLAYER_BP_VERSION = 2026.12.27-A")
verif('VERSION_GENERATEUR = "2026.12.26-A"' in src_gen, "V2",
      "générateur 2026.12.26-A INCHANGÉ (le lot ne touche aucun fichier worker)")
verif('WORKER_VERSION = "2026.12.25-B"' in src_worker, "V3",
      "WORKER_VERSION 2026.12.25-B inchangé — appariement worker/dashboard intact")
verif("DEBIAN_3_IP = '192.168.1.30'" in src_config
      and "DEBIAN_3_SSH_USER = 'sebastien'" in src_config, "C1",
      "config réelle du dépôt : Debian 3 = sebastien@192.168.1.30")

# ══════════════════════════════════════════════════════════════════════
# S — helpers SSH réels de utils.py (extraction + instrumentation)
# ══════════════════════════════════════════════════════════════════════

_voulues = {"_ssh_debian3", "_ssh_generic"}
_segs = {n: _extraire_def(src_utils, n) for n in _voulues}
_segs = {n: s for n, s in _segs.items() if s}
for _n, _s in _segs.items():
    ast.parse(_s)  # chaque fonction extraite est du Python valide
verif(set(_voulues) == set(_segs), "S1a",
      "fonctions SSH réelles de utils.py extraites (parse OK) : %s"
      % ", ".join(sorted(_segs)))


class _FakeSP:
    """subprocess factice : capture la commande OU lève un TimeoutExpired."""
    TimeoutExpired = subprocess.TimeoutExpired

    def __init__(self):
        self.mode = "ok"
        self.appels = []

    def run(self, cmd, **kw):
        self.appels.append((list(cmd), dict(kw)))
        if self.mode == "timeout":
            raise subprocess.TimeoutExpired(cmd, kw.get("timeout", 10))
        return types.SimpleNamespace(returncode=0, stdout="  OK  ", stderr="e")


_fakesp = _FakeSP()

# Stub du module « config » (le vrai importe python-dotenv, absent de la
# pige) : valeurs vérifiées contre le source réel par le test C1.
_mod_cfg = types.ModuleType("config")
_mod_cfg.DEBIAN_3_SSH_USER = "sebastien"
_mod_cfg.DEBIAN_3_IP = "192.168.1.30"
_mod_cfg._SUBPROCESS_CREATIONFLAGS = 0
sys.modules["config"] = _mod_cfg

nsu = {"sp": _fakesp}
exec("\n\n\n".join(_segs[n] for n in sorted(_segs)), nsu)  # noqa: S102

_parametres = inspect.signature(nsu["_ssh_generic"]).parameters
verif(list(_parametres) == ["user", "host", "commande", "timeout"]
      and _parametres["timeout"].default == 10, "S1b",
      "_ssh_generic(user, host, commande, timeout=10) — timeout paramétrable "
      "(trouvé : %s)" % list(_parametres))
_parametres_d3 = inspect.signature(nsu["_ssh_debian3"]).parameters
verif("timeout" in _parametres_d3
      and _parametres_d3["timeout"].default == 10, "S1c",
      "_ssh_debian3(commande, timeout=10) — idem")

# S2 : commande construite + passthrough du timeout
_fakesp.mode = "ok"
rc, out, err = nsu["_ssh_generic"]("sebastien", "192.168.1.30", "uptime",
                                   timeout=30)
_cmd, _kw = _fakesp.appels[-1]
verif(rc == 0 and out == "OK" and _kw.get("timeout") == 30
      and "sebastien@192.168.1.30" in _cmd, "S2a",
      "timeout transmis au subprocess (30) + cible user@host dans la commande")
verif("-o" in _cmd and "ConnectTimeout=8" in _cmd, "S2b",
      "ConnectTimeout=8 présent dans la commande ssh (échec de connexion "
      "signalé VITE par ssh lui-même, distinguable du timeout global)")

# S3 : ConnectTimeout suit min(8, timeout)
_fakesp.mode = "ok"
nsu["_ssh_generic"]("u", "h", "c", timeout=5)
_cmd5, _kw5 = _fakesp.appels[-1]
verif("ConnectTimeout=5" in _cmd5 and _kw5.get("timeout") == 5, "S3",
      "ConnectTimeout = min(8, timeout) — timeout=5 → ConnectTimeout=5")

# S4 : message de timeout actionnable (délai + hôte)
_fakesp.mode = "timeout"
rc, out, msg = nsu["_ssh_generic"]("sebastien", "192.168.1.30", "journalctl",
                                   timeout=30)
verif(rc == -1 and "Timeout SSH (30s)" in msg and "192.168.1.30" in msg, "S4",
      "TimeoutExpired → « Timeout SSH (30s) — sebastien@192.168.1.30 … » "
      "(log réel : %s)" % (msg or "vide")[:60])

# S5/S6 : _ssh_debian3 — défauts + timeout paramétrable
_fakesp.mode = "ok"
rc, out, err = nsu["_ssh_debian3"]("uptime")
_cmdD, _kwD = _fakesp.appels[-1]
verif(rc == 0 and _kwD.get("timeout") == 10
      and "sebastien@192.168.1.30" in _cmdD
      and "ConnectTimeout=8" in _cmdD, "S5",
      "_ssh_debian3 : défaut 10 s + ConnectTimeout=8 + cible Debian 3 réelle")
_fakesp.mode = "timeout"
rc, out, msg = nsu["_ssh_debian3"]("uptime", timeout=30)
verif(rc == -1 and "Timeout SSH (30s)" in msg, "S6",
      "_ssh_debian3(timeout=30) → message « Timeout SSH (30s) — … »")

# ══════════════════════════════════════════════════════════════════════
# P — helpers player réels (vraie config MONITORING_STREAMS du dépôt)
# ══════════════════════════════════════════════════════════════════════


def _extraire_const(source, nom):
    """Extrait l'instruction d'affectation `nom = ...` (dictionnaire par
    équilibre des accolades, scalaire jusqu'en fin de ligne)."""
    m = re.search(r"(?m)^%s\s*=\s*" % nom, source)
    if not m:
        return None
    i = m.end()
    if source[i] in "{[":
        prof = 0
        for j in range(i, len(source)):
            if source[j] in "{[":
                prof += 1
            elif source[j] in "}]":
                prof -= 1
                if prof == 0:
                    return source[m.start():j + 1]
        return None
    j = source.find("\n", i)
    return source[m.start():j if j != -1 else len(source)]


_nsc = {}
for _const in ("MONITORING_STREAMS", "MONITORING_DEFAULT_STREAM",
               "MONITORING_DEFAULT_HOST"):
    _instr = _extraire_const(src_config, _const)
    if _instr:
        exec(_instr, _nsc)  # noqa: S102 — littéraux uniquement
verif({"MONITORING_STREAMS", "MONITORING_DEFAULT_HOST"} <= set(_nsc), "P0",
      "vraie config extraite de config.py : %s"
      % ", ".join(sorted(_nsc)))

_voulues_p = {"_read_assignment", "_write_assignment", "_get_stream_config",
              "_ssh_stream"}
_segs_p = {n: _extraire_def(src_player, n) for n in _voulues_p}
_segs_p = {n: s for n, s in _segs_p.items() if s}
for _n, _s in _segs_p.items():
    ast.parse(_s)

tmp = Path(tempfile.mkdtemp(prefix="lot20261227a_"))
ASSIGN = tmp / "monitoring_assignment.json"
_ssh_appels = []


def _ssh_generic_record(user, host, commande, timeout=10):
    _ssh_appels.append((user, host, commande, timeout))
    return 0, "ok", ""


pns = {
    "MONITORING_STREAMS": _nsc["MONITORING_STREAMS"],
    "MONITORING_DEFAULT_STREAM": _nsc["MONITORING_DEFAULT_STREAM"],
    "MONITORING_DEFAULT_HOST": _nsc["MONITORING_DEFAULT_HOST"],
    "_json": json, "_Path": Path,
    "_logging2": types.SimpleNamespace(warning=lambda *a: None,
                                       error=lambda *a: None),
    "_ssh_generic": _ssh_generic_record,
    "_ASSIGNMENT_FILE": ASSIGN,
}
exec("\n\n\n".join(_segs_p[n] for n in sorted(_segs_p)), pns)  # noqa: S102

# P1 : assignment « stopped » → config minimale (comportement Option C intact)
ASSIGN.write_text(json.dumps({"stream12": "stopped", "stream6": "k53sc"}),
                  encoding="utf-8")
c12s = pns["_get_stream_config"]("stream12")
verif(c12s.get("host_key") == "stopped" and c12s.get("ssh_host") is None
      and c12s.get("service_name") is None and c12s.get("m3u_dir") is None
      and c12s.get("label") == "Station 7", "P1",
      "stream12 « stopped » → config minimale (ssh_host None, service None) "
      "— label conservé")

# P2 : stream6 sur k53sc → vraie machine .37
c6 = pns["_get_stream_config"]("stream6")
verif(c6.get("ssh_user") == "ubuntu" and c6.get("ssh_host") == "192.168.1.37"
      and c6.get("service_name") == "airvs-monitor-stream6.service", "P2",
      "stream6 → ubuntu@192.168.1.37 (airvs-monitor-stream6.service)")

# P3 : stream12 sur dell → vraie machine .30
ASSIGN.write_text(json.dumps({"stream12": "dell", "stream6": "k53sc"}),
                  encoding="utf-8")
c12 = pns["_get_stream_config"]("stream12")
verif(c12.get("ssh_user") == "sebastien" and c12.get("ssh_host") == "192.168.1.30"
      and c12.get("service_name") == "airvs-monitor-stream12.service"
      and c12.get("m3u_dir") == "/home/sebastien/radio_bridge/monitoring/stream12",
      "P3",
      "stream12 → sebastien@192.168.1.30 (airvs-monitor-stream12.service)")

# P4 : _ssh_stream sur stream arrêté → message ACTIONNABLE
rc, out, msg = pns["_ssh_stream"](c12s, "systemctl status")
verif(rc == -1 and "Stream arrêté" in msg and "sélecteur d'hôte" in msg, "P4",
      "stream arrêté → « Stream arrêté (assignment « stopped ») — réactivez-le "
      "via le sélecteur d'hôte… » (log réel : %s)" % (msg or "vide")[:60])

# P5 : _ssh_stream transmet le timeout au _ssh_generic
rc, out, msg = pns["_ssh_stream"](c12, "journalctl -n 50", timeout=30)
verif(rc == 0 and _ssh_appels[-1] == ("sebastien", "192.168.1.30",
                                       "journalctl -n 50", 30), "P5",
      "_ssh_stream(s, cmd, timeout=30) → _ssh_generic reçoit timeout=30")

# P6 : fichier d'assignment absent → défauts du dépôt
ASSIGN.unlink()
verif(pns["_read_assignment"]() == {"stream12": "dell", "stream6": "k53sc"}, "P6",
      "assignment absent → MONITORING_DEFAULT_HOST (dell/k53sc) — comportement "
      "d'avant-lot conservé")

# ══════════════════════════════════════════════════════════════════════
# R — routes (le blueprint exige Flask : contrôles sur le source réel)
# ══════════════════════════════════════════════════════════════════════

_corps_relancer = _extraire_def(src_player, "relancer_flux") or ""
verif('if not s.get("ssh_host")' in _corps_relancer
      and "_ssh_stream(" in _corps_relancer
      and "s['ssh_user']}@{s['ssh_host']" not in _corps_relancer
      and "sélecteur d'hôte" in _corps_relancer, "R1",
      "relancer_flux : garde « stopped » AVANT toute SSH (plus de None@None), "
      "commande passée par _ssh_stream, message actionnable")

_corps_journal = _extraire_def(src_player, "api_airvs_player_journal") or ""
verif(re.search(r"_ssh_stream\(\s*s,.*timeout=30", _corps_journal, re.S) is not None,
      "R2",
      "journal du player lu avec timeout=30 (10 s avant : « ⚠ Timeout SSH "
      "(10s) » juste après une relance réussie)")

_nb_routes = src_player.count("@player_bp.route")
verif(_nb_routes == 28, "R3",
      "28 routes déclarées sur le blueprint player (trouvé : %d) — aucune "
      "route perdue" % _nb_routes)

# ══════════════════════════════════════════════════════════════════════
# J — pont-player.js + index.html (cache-buster)
# ══════════════════════════════════════════════════════════════════════

verif(re.search(r"setTimeout\(function\(\)\s*\{\s*fetchPlayerStatus\(\);\s*\},\s*1500\)",
                src_js) is not None
      and re.search(r"setTimeout\(function\(\)\s*\{\s*fetchPlayerJournal\(\);\s*\},\s*4000\)",
                    src_js) is not None, "J1",
      "après action player : statut à 1500 ms puis journal à 4000 ms (décalés "
      "— plus de poignées de main SSH concurrentes sur une machine chargée)")
verif(re.search(r"setTimeout\(function\(\)\s*\{\s*fetchPlayerStatus\(\);\s*\},\s*2000\)",
                src_js) is not None
      and re.search(r"setTimeout\(function\(\)\s*\{\s*fetchPlayerJournal\(\);\s*\},\s*4500\)",
                    src_js) is not None, "J2",
      "après changement de flux : statut à 2000 ms puis journal à 4500 ms")

verif("'<option value=\"stopped\"'" in src_js
      and "⛔ Arrêté (aucun hôte)" in src_js, "J3",
      "dropdown hôte : option « ⛔ Arrêté (aucun hôte) » TOUJOURS construite "
      "et sélectionnée quand l'assignment est « stopped »")

verif("currentHost === 'stopped'" in src_js and "actionTxt" in src_js
      and "ARRÊTÉ (aucun redémarrage ailleurs)" in src_js, "J4",
      "bascule : libellés « stopped » adaptés + message dédié (arrêt pur vs "
      "stop-and-replace)")

verif("setInterval(fetchPlayerStatus, 15000)" in src_js, "J5",
      "polling statut toutes les 15 s intact (comportement d'avant-lot)")

verif(re.search(r"pont-player\.js\?v=2", src_index) is not None
      and re.search(r"pont-player\.js\?v=1", src_index) is None, "J6",
      "index.html charge pont-player.js?v=2 (cache-buster monté — le "
      "navigateur ne servira plus l'ancien JS)")

verif("indexOf('Stream arrêté') === 0" in src_js, "J7",
      "libellé volume : test au PRÉFIXE « Stream arrêté » (message backend "
      "désormais long, l'égalité stricte cassait)")

# ══════════════════════════════════════════════════════════════════════
# N — non-régression du lot 2026.12.26-A
# ══════════════════════════════════════════════════════════════════════

verif("height: calc(200vh - 500px)" in src_index
      and "min-height: 960px" in src_index, "N1",
      "iframe Séquences toujours DOUBLÉE (calc(200vh - 500px) / 960 px) — "
      "lot 26-A intact")


print()
print("=" * 72)
print("RÉSULTAT : %d/%d" % (_TOTAL[0], _TOTAL[0] - len(_ERREURS)))
if _ERREURS:
    print("ÉCHECS :", ", ".join(_ERREURS))
    sys.exit(1)
print("RECETTE LOT 2026.12.27-A : OK")
FIN_EMBARQUE_TEST
cat > "$TMP/CHECKSUMS" <<'FIN_EMBARQUE_CHK'
b37273c2159859d8e21de0aee08b2a75  0001.patch
4074e441cc740b4df12fcc066e2145d2  0002.patch
607ccf8f904717ce70ebec974be22a50  test_lot_20261227a.py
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
echo "   recette — 31 tests, lancée depuis la racine de la repo :"
echo
python3 "$TMP/test_lot_20261227a.py" \
    || die "recette échouée — envoyez-moi la sortie complète"

echo
echo "====================================================================="
echo " LOT 2026.12.27-A APPLIQUÉ — RECETTE OK — RIEN N'EST POUSSÉ"
echo "====================================================================="
echo " Suite (protocole §1) :"
echo "  1. Worker .17 : AUCUN redémarrage nécessaire — ce lot ne touche"
echo "     AUCUN fichier airvs_worker/ (la repo avance, le worker tourne"
echo "     en place sur des fichiers inchangés)."
echo "  2. Déployer le dashboard : airvs_dashboard_v2/deploy_dashboard_vers_windows.sh"
echo "     puis relancer Flask sur .39 (utils.py, player.py,"
echo "     pont-player.js ?v=2, index.html)."
echo "  3. Recette navigateur (Ctrl+Shift+R d'abord) : onglet « Pont Player » →"
echo "     (a) dropdown hôte stream12 : « DELL .30 » ET « ⛔ Arrêté (aucun hôte) »"
echo "         listés — la valeur affichée = l'état réel de l'assignment ;"
echo "     (b) « Redémarrer le player » → succès → journal rafraîchi à +4 s"
echo "         SANS « ⚠ Timeout SSH » ;"
echo "     (c) bascule ⛔ Arrêté ↔ DELL .30 → service stoppé/démarré et"
echo "         assignment réécrit par l'UI (plus jamais le JSON à la main) ;"
echo "     (d) stream arrêté → libellé volume « Arrêté »."
echo "  4. Si recette OK : git push origin main"
echo "     → partent les 2 commits du lot 27-A (25-B et 26-A déjà poussés)."
echo "     Annulation du présent lot seul : git reset --hard HEAD~2"
echo "====================================================================="
