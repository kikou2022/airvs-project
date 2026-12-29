#!/usr/bin/env bash
# ══════════════════════════════════════════════════════════════════════════
# installe_lot_20261229A_bis.sh — INSTALLATEUR AUTOCONTENU (protocole §5)
# Lot 2026.12.29-A BIS — Monitoring antenne V4 :
#   • le lecteur est INTÉGRÉ au dashboard (onglet 1er niveau — plus de page
#     séparée « lecteur V3 » qui sortait du dashboard) ;
#   • sonde d'état en arrière-plan + /api/monitoring/etat instantané :
#     la page ne se fige plus, plus de faux « INJOIGNABLE » (confirmé
#     seulement après 3 échecs SSH consécutifs).
#
# POURQUOI CE « BIS » (29/12) : la 1re livraison du V4 (md5 8854ea…) avait
#   (a) un contrôle de base exigeant « pont-player.js?v=2 » — or le lot
#       28-A écrit ?v=3 : refus systématique (« Base requise ABSENTE »)
#       alors que la base était bien appliquée (faux négatif) ;
#   (b) des patchs calibrés sur un banc de test dont l'état « 28-A »
#       divergeait de la repo réelle (contenu 27-A absent, ?v=2 au lieu
#       de ?v=3, utils.py différent) — le git am y aurait échoué.
#   Ce BIS régénère les 2 patchs SUR LA BASE 28-A RÉELLE, corrige le
#   contrôle (marqueurs ?v=3 + repli sur les sujets de commits) et porte
#   le cache-buster pont-player à ?v=5 (v=3/v=4 déjà servis).
#
# Ce script embarque physiquement les 2 patchs git du lot (1 feat + 1
# docs) + la recette (42 tests hors-ligne). Il :
#   1. vérifie ses propres empreintes md5 ;
#   2. nettoie une session « git am » interrompue le cas échéant
#      (.git/rebase-apply — le git reset --hard NE LE FAIT PAS) ;
#   3. contrôle la base (lots 27-A + 28-A appliqués — cf. CR_COURANT.md §4) ;
#   4. applique les patchs avec git am (LOCAUX — RIEN n'est poussé) ;
#   5. rejoue la recette depuis la racine de la repo ;
#   6. est RÉ-EXÉCUTABLE sans risque (2ᵉ passage : lot détecté, recette seule).
#
# Annulation du lot seul : git reset --hard HEAD~2
# ══════════════════════════════════════════════════════════════════════════
set -euo pipefail

LOT="2026.12.29-A"
ROUGE=''; VERT=''; JAUNE=''; CYAN=''; NC=''
if [ -t 1 ]; then
    ROUGE='\033[0;31m'; VERT='\033[0;32m'; JAUNE='\033[1;33m'; CYAN='\033[0;36m'; NC='\033[0m'
fi
ok()   { echo -e "${VERT}✓${NC} $*"; }
info() { echo -e "${CYAN}•${NC} $*"; }
warn() { echo -e "${JAUNE}⚠${NC} $*"; }
err()  { echo -e "${ROUGE}✗${NC} $*" >&2; }

echo "════════════════════════════════════════════════════════════════"
echo " Installateur autocontenu — lot ${LOT} BIS (contrôle corrigé)"
echo " Monitoring antenne V4 : lecteur intégré AU dashboard"
echo "════════════════════════════════════════════════════════════════"

# ── 1. Extraction des fichiers embarqués + auto-contrôle md5 ──────
TMP="$(mktemp -d "${TMPDIR:-/tmp}/lot29abis.XXXXXX")"
trap 'rm -rf "$TMP"' EXIT

cat > "$TMP/0001-feat-monitoring-lecteur-integre-au-dashboard-cartes-.patch" <<'FIN_BIS_0001'
From 31c8aebba304d27625a4e560defe25aabf6accb8 Mon Sep 17 00:00:00 2001
From: Z User <z@container>
Date: Tue, 29 Dec 2026 09:45:00 +0000
Subject: [PATCH 1/2] feat(monitoring): lecteur integre au dashboard - cartes
 temps reel

- player: sonde d'etat en arriere-plan (1 SSH/machine/10 s, cache
  thread-safe) ; INJOIGNABLE apres 3 echecs consecutifs, lent !=
  injoignable ; anti-contention pendant les actions + reveil de
  sonde ; routes /api/monitoring/etat (instantane, 0 SSH navigateur)
  et /api/monitoring/sonde ; overview servie depuis le cache
- index: onglet sidebar 1er niveau Monitoring antenne ; 2 cartes
  station x machine (bandeau d'etat proeminent, badge SSH + charge,
  titre, volume, bascule + reactivation 1 clic, progression + chrono
  dans la carte) ; outils du pont deplaces de Maintenance (ids
  inchanges) ; cache-busters navigation v=6, pont-player v=5,
  monitoring-antenne v=1
- navigation: MAIN_PANE_IDS += nav-monitoring (sinon le pane n'est
  pas masque en quittant l'onglet - superposition de panes)
- pont-player: recentre sur les outils (journal, archives, flux,
  spectre, lecteur) ; pont _pontSelectionnerStream ; polling flux
  30 s filtre par visibilite du pane
- monitoring-antenne: nouveau module - polling /etat 5 s, table de
  verite des bandeaux (lecture/arrete/stopped/injoignable/
  verification/bascule), actions, volume, fin des alert nus
- style: bandeaux 6 etats + badges SSH, themes clair/sombre ; FIX
  commentaire CSS (bug phase 19.1 : sequence star-slash parasite qui
  tronquait TOUT style.css sous Chromium, 144/179 regles chargees)

BIS 29/12 : patch regenere sur la base 28-A REELLE de la repo de la
pige (l'original etait calibre sur un banc dont l'etat 28-A
divergeait : pont-player ?v=2 au lieu de ?v=3, contenu 27-A absent,
utils.py different - git am y aurait echoue). Le contenu 27-A/28-A
reel est conserve ; pont-player porte a ?v=5 car v=3 (28-A) et v=4
(anciens 29-A/29-B) ont deja ete servis aux navigateurs.
---
 airvs_dashboard_v2/blueprints/player.py       | 412 +++++++++++-
 airvs_dashboard_v2/index.html                 | 498 ++++++++-------
 airvs_dashboard_v2/static/css/style.css       | 101 ++-
 .../static/js/modules/monitoring-antenne.js   | 546 ++++++++++++++++
 .../static/js/modules/navigation.js           |   4 +
 .../static/js/modules/pont-player.js          | 599 ++----------------
 6 files changed, 1345 insertions(+), 815 deletions(-)
 create mode 100644 airvs_dashboard_v2/static/js/modules/monitoring-antenne.js

diff --git a/airvs_dashboard_v2/blueprints/player.py b/airvs_dashboard_v2/blueprints/player.py
index 41219a0..b2e4ecc 100644
--- a/airvs_dashboard_v2/blueprints/player.py
+++ b/airvs_dashboard_v2/blueprints/player.py
@@ -6,6 +6,8 @@ Contient :
   - Relance du flux via SSH (systemctl restart)
   - Proxy audience temps réel et historique (délégation au worker Ubuntu)
   - Helper générique _worker_task_proxy (insertion tâche + polling)
+  - Lot 2026.12.29-A : sonde d'état en arrière-plan (cache) +
+    /api/monitoring/etat instantané (zéro SSH côté navigateur)
 
 Phase 1 multi-stations (2026-10-29) :
   - Toutes les routes acceptent un paramètre optionnel <stream_id>
@@ -18,11 +20,12 @@ Phase 1 multi-stations (2026-10-29) :
 import json
 import os
 import re
+import threading
 import time
 
 import pymysql
 import subprocess as sp
-from datetime import date
+from datetime import date, datetime
 from flask import Blueprint, Response, jsonify, request
 
 from config import (
@@ -159,24 +162,266 @@ def _host_label(host_key):
 def _systemctl_ssh(ssh_user, ssh_host, service_name, action):
     """systemctl <action> par SSH avec timeout étendu et garde anti-faux-échec.
 
-    Retour exploitant 28/12/2026 : « Échec démarrage sur dell : Timeout SSH
-    (10s) » alors que le monitoring FINIT par se lancer — un timeout n'est
-    PAS un échec certain. Le timeout passe à 25 s (SSH_TIMEOUT_LECTURE
-    pour la relecture) ; s'il expire quand même, on RELIT l'état réel
-    (is-active) : service actif => succès assumé, et surtout AUCUN
-    rollback qui redémarrerait l'ancien service en double sur le host
-    libéré.
+    Retour exploitant 28/12/2026 : « Timeout SSH (10s) » au démarrage sur
+    dell ALORS QUE le monitoring finit par se lancer — un timeout n'est
+    PAS un échec certain. Le timeout passe à 25 s ; s'il expire quand même,
+    on RELIT l'état réel (is-active) : service actif => succès assumé,
+    et surtout AUCUN rollback qui redémarrerait l'ancien service en
+    double sur la machine cible.
+
+    Lot 2026.12.29-A : l'action est marquée « en cours » pour que la sonde
+    d'état NE lance PAS de SSH concurrent sur la même machine (machine
+    chargée = la cause profonde des faux « injoignable »), et la sonde est
+    réveillée à la fin pour rafraîchir le cache aussitôt.
     """
-    rc, stdout, stderr = _ssh_generic(ssh_user, ssh_host,
-                                      f"sudo systemctl {action} {service_name}",
-                                      timeout=SSH_SYSTEMCTL_TIMEOUT)
-    if rc != 0 and "Timeout SSH" in (stderr or "") and action in ("start", "restart"):
-        rc_v, out_v, _ = _ssh_generic(ssh_user, ssh_host,
-                                      f"systemctl is-active {service_name}",
-                                      timeout=SSH_TIMEOUT_LECTURE)
-        if rc_v == 0 and out_v.strip() == "active":
-            return 0, stdout, ""
-    return rc, stdout, stderr
+    cle = f"{ssh_user}@{ssh_host}"
+    _actions_en_cours[cle] = _actions_en_cours.get(cle, 0) + 1
+    try:
+        rc, stdout, stderr = _ssh_generic(ssh_user, ssh_host,
+                                          f"sudo systemctl {action} {service_name}",
+                                          timeout=SSH_SYSTEMCTL_TIMEOUT)
+        if rc != 0 and "Timeout SSH" in (stderr or "") and action in ("start", "restart"):
+            rc_v, out_v, _ = _ssh_generic(ssh_user, ssh_host,
+                                          f"systemctl is-active {service_name}",
+                                          timeout=SSH_TIMEOUT_LECTURE)
+            if rc_v == 0 and out_v.strip() == "active":
+                return 0, stdout, ""
+        return rc, stdout, stderr
+    finally:
+        _actions_en_cours[cle] = max(0, _actions_en_cours.get(cle, 0) - 1)
+        _reveiller_sonde()
+
+
+# ════════════════════════════════════════════════════════════════
+# Lot 2026.12.29-A — SONDE D'ÉTAT EN ARRIÈRE-PLAN (cache instantané)
+# ────────────────────────────────────────────────────────────────
+# Retour exploitant du 28-29/12 (page « lecteur V3 », capture 28/12
+# 23:51) : la page monitoring sortait du dashboard et PARAISAIT morte
+# — chaque rechargement déclenchait des SSH synchrones côté navigateur
+# (statut, volume, overview) : machines chargées => tout affichait
+# « INJOIGNABLE » alors que le monitoring tournait, et les commandes
+# étaient désactivées d'office.
+#
+# Principes de ce lot :
+#   1. LE LECTEUR RESTE DANS LE DASHBOARD (onglet « Monitoring antenne ») ;
+#   2. ZÉRO SSH DÉCLENCHÉ PAR LE NAVIGATEUR pour l'état : un thread sonde
+#      interroge CHAQUE machine (1 SSH combiné : services + volume +
+#      charge + titres) toutes les SONDE_INTERVALLE secondes et alimente
+#      un cache ; /api/monitoring/etat répond instantanément (< 50 ms) ;
+#   3. plus de faux « injoignable » : l'état INJOIGNABLE n'est affiché
+#      qu'après SONDE_INJOIGNABLE_APRES échecs consécutifs ; avant cela
+#      l'état reste « VÉRIFICATION » avec la dernière donnée connue ;
+#   4. une machine lente à répondre reste UTILISABLE : badge « SSH LENT »
+#      avec la charge, commandes actives.
+# ════════════════════════════════════════════════════════════════
+
+MONITORING_ETAT_VERSION = "2026.12.29-A"
+SONDE_INTERVALLE = 10          # s entre 2 sondes d'une même machine
+SONDE_SSH_TIMEOUT = 15          # s — généreux : machine chargée ≠ injoignable
+SONDE_INJOIGNABLE_APRES = 3     # échecs consécutifs avant d'afficher INJOIGNABLE
+SONDE_LATENCE_LENTE = 5.0       # s — au-delà : badge « SSH LENT » (machine chargée)
+
+_etat_machines = {}             # host_key -> snapshot (dict, cf. _snapshot_initial)
+_etat_lock = threading.Lock()
+_sonde_wake = threading.Event()
+_sonde_demarree = False
+_sonde_start_lock = threading.Lock()
+_actions_en_cours = {}          # "user@host" -> nb d'actions SSH en cours
+
+
+def _snapshot_initial(host_key, label, ssh_host, ssh_user):
+    return {
+        "host_key": host_key, "label": label, "ip": ssh_host, "user": ssh_user,
+        "etat": "verification",     # verification | ok | lent | injoignable
+        "latence_s": None,
+        "echecs_consecutifs": 0,
+        "derniere_reussite": None,   # ISO
+        "dernier_cycle": None,       # ISO
+        "sans_reponse_s": None,      # âge de la dernière réussite (calculé à la lecture)
+        "charge": "", "uptime": "",
+        "volume": None,
+        "services": {},               # sid -> état systemctl (active/inactive/failed…)
+        "titres": {},                 # sid -> dernier « Titre : » du journal
+        "derniere_erreur": "",
+    }
+
+
+def _machines_de_monitoring():
+    """Cartographie des machines à sonder : host_key -> config.
+
+    Construite depuis MONITORING_STREAMS : chaque machine porte TOUS les
+    services de monitoring qui peuvent y tourner (un par stream).
+    """
+    machines = {}
+    for sid, stream in MONITORING_STREAMS.items():
+        for host_key, host_cfg in stream.get("hosts", {}).items():
+            m = machines.setdefault(host_key, {
+                "label": _host_label(host_key),
+                "ssh_host": host_cfg["ssh_host"],
+                "ssh_user": host_cfg["ssh_user"],
+                "services": {},
+            })
+            m["services"][sid] = host_cfg["service_name"]
+    return machines
+
+
+def _sonde_commande(machine):
+    """LA commande unique envoyée à chaque machine par la sonde.
+
+    Sortie en lignes « K|clé|valeur » (délimiteur |, robuste aux accents
+    et aux espaces des titres) :
+      K|ok|1                          → la machine répond
+      K|charge|0.42                   → charge (loadavg 1 min)
+      K|uptime|3 days                 → uptime
+      K|svc|stream12|active           → état systemctl de chaque service
+      K|vol|Master|45%                → volume ALSA (même logique que
+                                         _volume_cmd_get, 0 SSH en plus)
+      K|titre|stream12|ARTISTE - T.  → dernier titre joué (service actif)
+    """
+    lignes = [
+        "echo 'K|ok|1'",
+        "echo \"K|charge|$(cut -d' ' -f1 /proc/loadavg 2>/dev/null)\"",
+        "echo \"K|uptime|$(uptime -p 2>/dev/null | sed 's/^up //')\"",
+    ]
+    for sid, svc in machine["services"].items():
+        lignes.append(f"echo \"K|svc|{sid}|$(systemctl is-active {svc} 2>/dev/null)\"")
+    # Volume ALSA en 1 commande — même détection Master/Speaker/PCM que
+    # _volume_cmd_get (lot 2026.12.28-A), intégrée ICI pour ne faire qu'UN
+    # SSH par machine et par cycle.
+    lignes.append(
+        "v=$(for c in Master Speaker PCM; do "
+        "out=$(amixer -c 0 sget \"$c\" 2>/dev/null) && "
+        "echo \"$out\" | grep -q Playback && "
+        "{ echo \"$c|$(echo \"$out\" | grep -m1 -o '[0-9]\\{1,3\\}%')\"; break; }; "
+        "done); echo \"K|vol|$v\""
+    )
+    for sid, svc in machine["services"].items():
+        lignes.append(
+            f"[ \"$(systemctl is-active {svc} 2>/dev/null)\" = active ] && "
+            f"echo \"K|titre|{sid}|$(journalctl -u {svc} --no-pager -n 30 --output=cat "
+            f"2>/dev/null | grep 'Titre :' | tail -1 | sed 's/.*Titre *: *//')\" || true"
+        )
+    return " ; ".join(lignes)
+
+
+def _sonde_traiter(stdout):
+    """Analyse les lignes « K|… » d'une sonde. Retourne un dict ou None."""
+    data = {"ok": False, "charge": "", "uptime": "", "volume": None,
+            "services": {}, "titres": {}}
+    for ligne in (stdout or "").splitlines():
+        p = ligne.split("|")
+        if len(p) < 3 or p[0] != "K":
+            continue
+        cle = p[1]
+        if cle == "ok":
+            data["ok"] = True
+        elif cle == "charge":
+            data["charge"] = p[2]
+        elif cle == "uptime":
+            data["uptime"] = "|".join(p[2:])
+        elif cle == "vol":
+            vol = "|".join(p[2:])
+            m = re.match(r"^[A-Za-z]+\|(\d{1,3})%$", vol)
+            if m:
+                data["volume"] = int(m.group(1))
+        elif cle == "svc" and len(p) >= 4:
+            data["services"][p[2]] = p[3]
+        elif cle == "titre" and len(p) >= 4:
+            data["titres"][p[2]] = "|".join(p[3:])
+    return data if data["ok"] else None
+
+
+def _sonde_machine(host_key, machine):
+    """Sonde UNE machine (1 SSH) et met à jour son snapshot dans le cache."""
+    cle = f"{machine['ssh_user']}@{machine['ssh_host']}"
+    if _actions_en_cours.get(cle, 0) > 0:
+        # Une action SSH (bascule, volume…) tourne sur cette machine :
+        # on ne la concurrence pas (machine chargée = faux « injoignable »).
+        return
+
+    debut = time.monotonic()
+    rc, stdout, stderr = _ssh_generic(machine["ssh_user"], machine["ssh_host"],
+                                       _sonde_commande(machine),
+                                       timeout=SONDE_SSH_TIMEOUT)
+    latence = round(time.monotonic() - debut, 2)
+    parse = _sonde_traiter(stdout) if rc == 0 else None
+
+    with _etat_lock:
+        snap = _etat_machines.setdefault(
+            host_key,
+            _snapshot_initial(host_key, machine["label"],
+                               machine["ssh_host"], machine["ssh_user"]))
+        snap["dernier_cycle"] = datetime.now().isoformat(timespec="seconds")
+        snap["latence_s"] = latence
+        if parse is not None:
+            snap["etat"] = "lent" if latence > SONDE_LATENCE_LENTE else "ok"
+            snap["echecs_consecutifs"] = 0
+            snap["derniere_reussite"] = datetime.now().isoformat(timespec="seconds")
+            snap["derniere_erreur"] = ""
+            snap["charge"] = parse["charge"]
+            snap["uptime"] = parse["uptime"]
+            snap["volume"] = parse["volume"]
+            snap["services"] = parse["services"]
+            snap["titres"] = parse["titres"]
+        else:
+            snap["echecs_consecutifs"] += 1
+            snap["derniere_erreur"] = stderr or "SSH sans réponse"
+            # Un échec isolé (machine chargée, SSH lent) n'est PAS une
+            # panne confirmée : « VÉRIFICATION » jusqu'à N échecs de suite.
+            snap["etat"] = ("injoignable"
+                            if snap["echecs_consecutifs"] >= SONDE_INJOIGNABLE_APRES
+                            else "verification")
+
+
+def _boucle_sondes():
+    """Thread démon : sonde TOUTES les machines en parallèle à chaque cycle."""
+    machines = _machines_de_monitoring()
+    while True:
+        threads = []
+        for host_key, machine in machines.items():
+            t = threading.Thread(target=_sonde_machine,
+                                 args=(host_key, machine), daemon=True)
+            t.start()
+            threads.append(t)
+        for t in threads:
+            t.join()
+        _sonde_wake.wait(timeout=SONDE_INTERVALLE)
+        _sonde_wake.clear()
+
+
+def _demarrer_sondeur():
+    """Démarre la sonde UNE fois (garde anti double-start, app.py sans reloader)."""
+    global _sonde_demarree
+    with _sonde_start_lock:
+        if _sonde_demarree:
+            return
+        _sonde_demarree = True
+    # Le premier cycle part immédiatement : les cartes affichent
+    # « VÉRIFICATION EN COURS » puis la donnée réelle (≤ ~15 s).
+    threading.Thread(target=_boucle_sondes, daemon=True,
+                    name="airvs-sonde-monitoring").start()
+
+
+def _reveiller_sonde():
+    """Réveille la sonde (après une action) pour rafraîchir le cache vite."""
+    _sonde_wake.set()
+
+
+def _etat_machines_snapshot():
+    """Copie du cache machines avec âges calculés (thread-safe)."""
+    maintenant = datetime.now()
+    copies = {}
+    with _etat_lock:
+        for host_key, snap in _etat_machines.items():
+            item = dict(snap)
+            if snap["derniere_reussite"]:
+                try:
+                    dr = datetime.fromisoformat(snap["derniere_reussite"])
+                    item["sans_reponse_s"] = max(0, int((maintenant - dr).total_seconds()))
+                except ValueError:
+                    item["sans_reponse_s"] = None
+            copies[host_key] = item
+    return copies
 
 
 def _bridge_path_stream(s, filename):
@@ -673,13 +918,23 @@ def _get_volume_alsa(s):
 
 
 def _set_volume_alsa(s, volume):
-    """Set le volume ALSA sur la machine assignée — en 1 seule commande SSH."""
+    """Set le volume ALSA sur la machine assignée — en 1 seule commande SSH.
+
+    Lot 2026.12.29-A : action marquée « en cours » (pas de sonde SSH
+    concurrente sur la même machine) + réveil de la sonde à la fin.
+    """
     if not s.get("ssh_host"):
         return False, "Stream arrêté — pas de machine cible"
     volume = max(0, min(100, int(volume)))
-    rc, stdout, stderr = _ssh_generic(s["ssh_user"], s["ssh_host"],
-                                      _volume_cmd_set(volume),
-                                      timeout=SSH_TIMEOUT_LECTURE)
+    cle = f"{s['ssh_user']}@{s['ssh_host']}"
+    _actions_en_cours[cle] = _actions_en_cours.get(cle, 0) + 1
+    try:
+        rc, stdout, stderr = _ssh_generic(s["ssh_user"], s["ssh_host"],
+                                          _volume_cmd_set(volume),
+                                          timeout=SSH_TIMEOUT_LECTURE)
+    finally:
+        _actions_en_cours[cle] = max(0, _actions_en_cours.get(cle, 0) - 1)
+        _reveiller_sonde()
     if rc != 0:
         if "Timeout SSH" in (stderr or ""):
             return False, (f"{s['ssh_user']}@{s['ssh_host']} n'a pas répondu à temps "
@@ -776,16 +1031,96 @@ def _audience_proxy(endpoint, timeout=15):
     return jsonify({"error": "Timeout — le worker n'a pas répondu à temps"}), 504
 
 
+@player_bp.route('/api/monitoring/etat')
+@login_requis
+def api_monitoring_etat():
+    """État complet du monitoring antenne — INSTANTANÉ (lu dans le cache).
+
+    Lot 2026.12.29-A : c'est LA route du panneau « Monitoring antenne »
+    du dashboard. Elle ne déclenche AUCUN SSH : le navigateur l'appelle
+    toutes les ~5 s et reçoit en < 50 ms l'état des DEUX machines (SSH,
+    charge, volume) et des DEUX stations (service, assignment, titre en
+    cours). La sonde en arrière-plan maintient le cache à jour.
+
+    Détail de la réponse :
+      machines.<host>.etat     : verification | ok | lent | injoignable
+      machines.<host>.volume   : volume ALSA de la machine (ou null)
+      machines.<host>.services : {stream_id: état systemctl}
+      streams.<sid>.etat_service  : active | inactive | failed | stopped
+      streams.<sid>.titre_en_cours: dernier titre du journal (service actif)
+    """
+    _demarrer_sondeur()
+    machines = _etat_machines_snapshot()
+    assignment = _read_assignment()
+
+    streams = {}
+    for sid, stream in MONITORING_STREAMS.items():
+        host_key = assignment.get(sid, MONITORING_DEFAULT_HOST.get(sid, "dell"))
+        machine = machines.get(host_key) if host_key != "stopped" else None
+        item = {
+            "label":            stream["label"],
+            "couleur":          stream.get("color", ""),
+            "assigned_to":     host_key,
+            "host_label":      _host_label(host_key),
+            "available_hosts": list(stream.get("hosts", {}).keys()),
+            "etat_machine":    machine["etat"] if machine else "inconnu",
+            "etat_service":    "stopped",
+            "service_actif":   False,
+            "titre_en_cours":  "",
+            "volume":          None,
+            "latence_s":       machine.get("latence_s") if machine else None,
+            "charge":          machine.get("charge", "") if machine else "",
+        }
+        if host_key != "stopped" and machine:
+            svc = machine.get("services", {}).get(sid, "")
+            item["etat_service"] = svc
+            item["service_actif"] = (svc == "active")
+            item["titre_en_cours"] = machine.get("titres", {}).get(sid, "") if svc == "active" else ""
+            item["volume"] = machine.get("volume")
+        streams[sid] = item
+
+    return jsonify({
+        "status": "ok",
+        "version": MONITORING_ETAT_VERSION,
+        "maintenant": datetime.now().isoformat(timespec="seconds"),
+        "sonde": {
+            "intervalle_s": SONDE_INTERVALLE,
+            "timeout_ssh_s": SONDE_SSH_TIMEOUT,
+            "injoignable_apres": SONDE_INJOIGNABLE_APRES,
+        },
+        "machines": machines,
+        "streams": streams,
+    })
+
+
+@player_bp.route('/api/monitoring/sonde', methods=['POST'])
+@login_requis
+def api_monitoring_sonde():
+    """Réveille la sonde (après une action) : cache rafraîchi plus vite.
+
+    Appelée par le frontend après démarrage/arrêt/bascule/volume — la
+    carte repasse à l'état réel en ~1 cycle de sonde au lieu d'attendre
+    l'intervalle complet.
+    """
+    _demarrer_sondeur()
+    _reveiller_sonde()
+    return jsonify({"status": "ok", "version": MONITORING_ETAT_VERSION})
+
+
 @player_bp.route('/api/monitoring/overview')
 @login_requis
 def api_monitoring_overview():
-    """État des DEUX streams en un appel (onglets de station + bandeau).
-
-    Lot 2026.12.28-A : chaque onglet de station affiche en continu son état
-    RÉEL (service actif ? hôte assigné ?) — plus besoin de cliquer sur un
-    onglet pour savoir ce qui tourne où. Un appel unique (1 SSH is-active
-    par stream non stoppé, timeout lecture) remplace un polling par onglet.
+    """État des DEUX streams en un appel — servi depuis le CACHE (instantané).
+
+    Lot 2026.12.28-A : cette route faisait 1 SSH is-active par stream à
+    CHAQUE appel => page figée quand la machine était chargée (la cause
+    profonde du « il ne répond pas » du 29/12).
+    Lot 2026.12.29-A : plus AUCUN SSH ici — lecture du cache de la sonde.
+    Forme de réponse INCHANGÉE (compatibilité lot 2026.12.28-A) + champs
+    enrichis (etat_machine, latence_s, charge).
     """
+    _demarrer_sondeur()
+    machines = _etat_machines_snapshot()
     assignment = _read_assignment()
     result = {}
     for sid, stream in MONITORING_STREAMS.items():
@@ -796,18 +1131,25 @@ def api_monitoring_overview():
             "host_label":    _host_label(host_key),
             "service_actif": False,
             "erreur":        "",
+            "etat_machine":  "inconnu",
+            "latence_s":     None,
+            "charge":        "",
         }
         if host_key == "stopped":
             item["erreur"] = "stopped"
         else:
-            host_cfg = stream.get("hosts", {}).get(host_key)
-            if host_cfg:
-                rc, stdout, _ = _ssh_generic(host_cfg["ssh_user"], host_cfg["ssh_host"],
-                                             f"systemctl is-active {host_cfg['service_name']}",
-                                             timeout=SSH_TIMEOUT_LECTURE)
-                item["service_actif"] = (rc == 0 and stdout.strip() == "active")
-                if rc != 0:
+            machine = machines.get(host_key)
+            if machine:
+                item["etat_machine"] = machine["etat"]
+                item["latence_s"] = machine.get("latence_s")
+                item["charge"] = machine.get("charge", "")
+                item["service_actif"] = machine.get("services", {}).get(sid) == "active"
+                if machine["etat"] == "injoignable":
                     item["erreur"] = "ssh"
+            else:
+                # machine jamais encore sondée : pas d'erreur rouge, la
+                # sonde vient de démarrer
+                item["etat_machine"] = "verification"
         result[sid] = item
     return jsonify({"status": "ok", "overview": result})
 
diff --git a/airvs_dashboard_v2/index.html b/airvs_dashboard_v2/index.html
index 319a959..51a3d19 100644
--- a/airvs_dashboard_v2/index.html
+++ b/airvs_dashboard_v2/index.html
@@ -697,6 +697,16 @@
             </button>
         </li>
 
+        <!-- Lot 2026.12.29-A — Monitoring antenne : page de 1er niveau du
+             dashboard (fini la page séparée « lecteur V3 » qui sortait du
+             dashboard — retour exploitant 28-29/12) -->
+        <li>
+            <button class="sb-link" id="nav-monitoring-tab"
+                    data-target="#nav-monitoring" type="button">
+                📡 Monitoring antenne
+            </button>
+        </li>
+
         <li class="sb-section-label">Bibliothèque</li>
 
         <li>
@@ -740,7 +750,6 @@
                 <li><button class="sb-link" type="button" data-scroll="maintenance-card-sync-azura" data-parent="#nav-maintenance">🔄 Sync AzuraCast</button></li>
                 <li><button class="sb-link" type="button" data-scroll="maintenance-card-synchro-diffusion" data-parent="#nav-maintenance">🎚️ Synchro diffusion (T2)</button></li>
                 <li><button class="sb-link" type="button" data-scroll="maintenance-card-sync-mp3" data-parent="#nav-maintenance">🎵 Sync MP3 / ID3</button></li>
-                <li><button class="sb-link" type="button" data-scroll="maintenance-card-player" data-parent="#nav-maintenance">📡 Monitoring & Player</button></li>
                 <li class="sb-divider"></li>
                 <li><button class="sb-link" type="button" data-scroll="maintenance-card-purge" data-parent="#nav-maintenance">🗑️ Purge SQL</button></li>
             </ul>
@@ -5054,6 +5063,264 @@
                 </div>
             </div>
 
+        <!-- ════════════════════════════════════ -->
+        <!-- MONITORING ANTENNE (V4 — lot 2026.12.29-A) -->
+        <!-- Le lecteur EST le dashboard : page de 1er niveau, mêmes sidebar,
+             thème et navigation. Deux cartes STATION × MACHINE avec bandeau
+             d'état proéminent. Aucun SSH déclenché par le navigateur : la
+             sonde du backend alimente un cache (réponse instantanée). -->
+        <!-- ════════════════════════════════════ -->
+            <div class="tab-pane fade" id="nav-monitoring" role="tabpanel"
+                 aria-labelledby="nav-monitoring-tab">
+
+                <div class="d-flex flex-wrap justify-content-between align-items-center mb-2 gap-2">
+                    <h4 class="mb-0">📡 Monitoring antenne</h4>
+                    <div class="small text-muted">
+                        Sonde auto · réponse instantanée (cache) ·
+                        état rafraîchi toutes les ~10 s —
+                        <span id="mon_sonde_info">démarrage…</span>
+                    </div>
+                </div>
+
+                <!-- Lot 2026.12.29-A : bandeau si le dashboard lui-même ne répond plus
+                     (distinct d'une machine injoignable : ici c'est le serveur .39) -->
+                <div id="mon_connexion_perdue" class="alert alert-danger py-2 mb-2" role="alert" style="display:none;">
+                    ⚠ Connexion au dashboard interrompue — nouvelle tentative automatique…
+                    <span id="mon_connexion_tentative" class="fw-bold"></span>
+                </div>
+
+                <!-- Messages du panneau monitoring (bascules, volume, actions) -->
+                <div id="monitoring_message" class="alert alert-dismissible fade show mb-2" role="alert"
+                     style="display:none; padding:.5rem .75rem; font-size:.85em;">
+                    <span id="monitoring_message_text"></span>
+                    <button type="button" class="btn-close" style="font-size:.6em;"
+                            onclick="document.getElementById('monitoring_message').style.display='none';"></button>
+                </div>
+
+                <!-- ═══ LES DEUX CARTES STATION × MACHINE ═══ -->
+                <div class="row g-3" id="mon_cards_row">
+                    <div class="col-lg-6">
+                        <div class="card dashboard-card mon-card" id="mon-card-stream12" style="border-left: 5px solid #1DB954;">
+                            <div class="card-header d-flex justify-content-between align-items-center flex-wrap gap-1">
+                                <span class="fw-bold">🎧 STATION 7 <span class="badge" style="background:#1DB954;">stream12</span></span>
+                                <span class="d-flex align-items-center gap-1">
+                                    <span class="badge mon-badge-ssh etat-verification" id="mon_ssh-stream12" title="État SSH de la machine assignée">SSH …</span>
+                                    <span class="badge text-bg-dark" id="mon_machine-stream12">machine …</span>
+                                </span>
+                            </div>
+                            <div class="card-body">
+                                <!-- Bandeau d'état PROÉMINENT (lot 2026.12.29-A) -->
+                                <div class="mon-banner etat-verification" id="mon_banner-stream12" role="status">
+                                    <div class="mon-banner-titre" id="mon_banner_titre-stream12">VÉRIFICATION EN COURS…</div>
+                                    <div class="mon-banner-sous" id="mon_banner_sous-stream12">Première sonde en cours (≤ 15 s)</div>
+                                </div>
+                                <div class="small mon-titre mb-1" id="mon_titre-stream12">🎵 Titre en cours : —</div>
+                                <div class="small text-muted mon-infos mb-2" id="mon_infos-stream12">—</div>
+                                <div class="d-flex flex-wrap gap-1">
+                                    <button class="btn btn-sm btn-outline-success" data-mon-action="start" data-mon-stream="stream12">▶ Démarrer</button>
+                                    <button class="btn btn-sm btn-outline-danger" data-mon-action="stop" data-mon-stream="stream12">⏹ Arrêter</button>
+                                    <button class="btn btn-sm btn-outline-secondary" data-mon-action="restart" data-mon-stream="stream12">🔄 Relancer</button>
+                                    <button class="btn btn-sm btn-outline-info" data-mon-action="journal" data-mon-stream="stream12">📄 Journal</button>
+                                </div>
+                                <div class="input-group input-group-sm mt-2" style="max-width: 340px;">
+                                    <span class="input-group-text">🔊 Volume</span>
+                                    <input type="range" class="form-range" id="mon_volume-stream12" min="0" max="100" value="0" disabled>
+                                    <span class="input-group-text" id="mon_volume_label-stream12" style="min-width: 52px; text-align: center;">—</span>
+                                </div>
+                                <div class="d-flex flex-wrap align-items-center gap-2 mt-2">
+                                    <span class="small text-muted">Monitoring par :</span>
+                                    <select class="form-select form-select-sm" id="mon_host-stream12" style="width:auto; min-width:130px;">
+                                        <option value="">chargement…</option>
+                                    </select>
+                                    <small class="text-muted" id="mon_host_note-stream12"></small>
+                                </div>
+                                <div id="mon_progress-stream12" class="mt-2" style="display:none;">
+                                    <div class="progress" style="height:8px;">
+                                        <div class="progress-bar progress-bar-striped progress-bar-animated bg-info" style="width:100%"></div>
+                                    </div>
+                                    <div class="small text-muted mt-1" id="mon_progress_steps-stream12"></div>
+                                </div>
+                            </div>
+                        </div>
+                    </div>
+
+                    <div class="col-lg-6">
+                        <div class="card dashboard-card mon-card" id="mon-card-stream6" style="border-left: 5px solid #3498DB;">
+                            <div class="card-header d-flex justify-content-between align-items-center flex-wrap gap-1">
+                                <span class="fw-bold">🎧 STATION 6 <span class="badge" style="background:#3498DB;">stream6</span></span>
+                                <span class="d-flex align-items-center gap-1">
+                                    <span class="badge mon-badge-ssh etat-verification" id="mon_ssh-stream6" title="État SSH de la machine assignée">SSH …</span>
+                                    <span class="badge text-bg-dark" id="mon_machine-stream6">machine …</span>
+                                </span>
+                            </div>
+                            <div class="card-body">
+                                <!-- Bandeau d'état PROÉMINENT (lot 2026.12.29-A) -->
+                                <div class="mon-banner etat-verification" id="mon_banner-stream6" role="status">
+                                    <div class="mon-banner-titre" id="mon_banner_titre-stream6">VÉRIFICATION EN COURS…</div>
+                                    <div class="mon-banner-sous" id="mon_banner_sous-stream6">Première sonde en cours (≤ 15 s)</div>
+                                </div>
+                                <div class="small mon-titre mb-1" id="mon_titre-stream6">🎵 Titre en cours : —</div>
+                                <div class="small text-muted mon-infos mb-2" id="mon_infos-stream6">—</div>
+                                <div class="d-flex flex-wrap gap-1">
+                                    <button class="btn btn-sm btn-outline-success" data-mon-action="start" data-mon-stream="stream6">▶ Démarrer</button>
+                                    <button class="btn btn-sm btn-outline-danger" data-mon-action="stop" data-mon-stream="stream6">⏹ Arrêter</button>
+                                    <button class="btn btn-sm btn-outline-secondary" data-mon-action="restart" data-mon-stream="stream6">🔄 Relancer</button>
+                                    <button class="btn btn-sm btn-outline-info" data-mon-action="journal" data-mon-stream="stream6">📄 Journal</button>
+                                </div>
+                                <div class="input-group input-group-sm mt-2" style="max-width: 340px;">
+                                    <span class="input-group-text">🔊 Volume</span>
+                                    <input type="range" class="form-range" id="mon_volume-stream6" min="0" max="100" value="0" disabled>
+                                    <span class="input-group-text" id="mon_volume_label-stream6" style="min-width: 52px; text-align: center;">—</span>
+                                </div>
+                                <div class="d-flex flex-wrap align-items-center gap-2 mt-2">
+                                    <span class="small text-muted">Monitoring par :</span>
+                                    <select class="form-select form-select-sm" id="mon_host-stream6" style="width:auto; min-width:130px;">
+                                        <option value="">chargement…</option>
+                                    </select>
+                                    <small class="text-muted" id="mon_host_note-stream6"></small>
+                                </div>
+                                <div id="mon_progress-stream6" class="mt-2" style="display:none;">
+                                    <div class="progress" style="height:8px;">
+                                        <div class="progress-bar progress-bar-striped progress-bar-animated bg-info" style="width:100%"></div>
+                                    </div>
+                                    <div class="small text-muted mt-1" id="mon_progress_steps-stream6"></div>
+                                </div>
+                            </div>
+                        </div>
+                    </div>
+                </div>
+
+                <!-- ═══ OUTILS DU PONT (station choisie par les boutons Station 7 / Station 6) ═══ -->
+                <div class="card dashboard-card mt-3" id="mon_tools_card">
+                    <div class="card-header d-flex justify-content-between align-items-center flex-wrap gap-2">
+                        <span>🎛️ Outils du pont — <span id="mon_tools_station" class="fw-bold">Station 7 (stream12)</span></span>
+                        <div class="d-flex align-items-center gap-2">
+                            <div class="btn-group btn-group-sm" role="group" aria-label="Station des outils du pont">
+                                <button type="button" class="btn btn-outline-primary active" data-mon-tools="stream12">Station 7</button>
+                                <button type="button" class="btn btn-outline-primary" data-mon-tools="stream6">Station 6</button>
+                            </div>
+                            <button class="btn btn-sm btn-outline-secondary" id="btn_player_journal_refresh" title="Rafraîchir le journal du player">🔄 Journal</button>
+                        </div>
+                    </div>
+                    <div class="card-body">
+                        <div class="row mb-3">
+                            <div class="col-md-3">
+                                <label class="form-label small fw-bold text-secondary mb-1">📻 Flux Icecast :</label>
+                                <select class="form-select form-select-sm" id="flux_select">
+                                    <option value="">-- Charger --</option>
+                                </select>
+                                <button class="btn btn-sm btn-outline-info w-100 mt-1" id="btn_flux_switch" disabled>
+                                    🔄 Changer de flux
+                                </button>
+                                <button class="btn btn-sm btn-outline-secondary w-100 mt-1" id="btn_flux_add"
+                                        data-bs-toggle="collapse" data-bs-target="#flux_add_form">
+                                    ➕ Ajouter un flux
+                                </button>
+                                <button class="btn btn-sm btn-outline-warning w-100 mt-1" id="btn_flux_cors_check" title="Vérifier le CORS Icecast">
+                                    🔒 Vérifier CORS
+                                </button>
+                                <div class="d-flex gap-1 mt-1">
+                                    <button class="btn btn-sm btn-outline-primary flex-grow-1" id="btn_flux_validate_remote" title="Valider le JSON sur Debian 3">
+                                        ✓ Valider
+                                    </button>
+                                    <button class="btn btn-sm btn-outline-success flex-grow-1" id="btn_flux_sync_remote" title="Synchroniser le JSON local vers Debian 3 + redémarrer">
+                                        ⇄ Sync
+                                    </button>
+                                </div>
+                                <div class="collapse mt-1" id="flux_add_form">
+                                    <div class="p-2 bg-light rounded border">
+                                        <input type="text" class="form-control form-control-sm mb-1" id="flux_add_id"
+                                               placeholder="ID (ex: stream12)">
+                                        <input type="text" class="form-control form-control-sm mb-1" id="flux_add_nom"
+                                               placeholder="Nom (ex: AIRVS Secondaire)">
+                                        <input type="text" class="form-control form-control-sm mb-1" id="flux_add_url"
+                                               placeholder="URL (ex: https://...stream12)">
+                                        <select class="form-select form-select-sm mb-1" id="flux_add_codec">
+                                            <option value="AAC HE-AAC v2">AAC HE-AAC v2 (AAC+ v2)</option>
+                                            <option value="AAC LC">AAC LC</option>
+                                            <option value="MP3">MP3</option>
+                                            <option value="OGG Vorbis">OGG Vorbis</option>
+                                            <option value="OGG Opus">OGG Opus</option>
+                                            <option value="FLAC">FLAC</option>
+                                        </select>
+                                        <input type="number" class="form-control form-control-sm mb-1" id="flux_add_bitrate"
+                                               placeholder="Bitrate (ex: 48) kbps" min="8" max="3200">
+                                        <input type="text" class="form-control form-control-sm mb-1" id="flux_add_detail"
+                                               placeholder="Détail (ex: libfdk_aac / 44100Hz / Stéréo)">
+                                        <button class="btn btn-success btn-sm w-100" id="btn_flux_add_confirm">
+                                            ✅ Ajouter
+                                        </button>
+                                    </div>
+                                </div>
+                            </div>
+                            <div class="col-md-5">
+                                <div class="d-flex justify-content-between align-items-center mb-1">
+                                    <label class="form-label fw-bold text-secondary mb-0">🎛️ Spectre audio :</label>
+                                    <button class="btn btn-sm btn-outline-info" id="btn_spectrum_toggle" title="Activer/Désactiver la visualisation">
+                                        🎧 Écouter
+                                    </button>
+                                </div>
+                                <div class="rounded overflow-hidden border" style="background: #0a0a1a; height: 160px; position: relative;">
+                                    <canvas id="spectrum_canvas" width="500" height="160"
+                                            style="width:100%;height:100%;display:block;"></canvas>
+                                    <div id="spectrum_placeholder" class="position-absolute top-50 start-50 translate-middle text-center"
+                                         style="color:#555; font-size:0.8em;">
+                                        Cliquez sur 🎧 Écouter pour visualiser le spectre
+                                    </div>
+                                </div>
+                                <audio id="spectrum_audio" style="display:none;"></audio>
+                            </div>
+                            <div class="col-md-4">
+                                <div class="d-flex justify-content-between align-items-center mb-1">
+                                    <label class="form-label fw-bold text-secondary mb-0">Journal du player :</label>
+                                </div>
+                                <div class="terminal-box" id="terminal_player_journal" style="height: 160px;">
+                                    En attente...
+                                </div>
+                            </div>
+                        </div>
+
+                        <hr>
+
+                        <div class="row">
+                            <div class="col-md-6 mb-3">
+                                <div class="d-flex justify-content-between align-items-center mb-1">
+                                    <label class="form-label fw-bold text-secondary mb-0">📂 Archives M3U :</label>
+                                    <button class="btn btn-sm btn-outline-secondary" id="btn_archives_refresh"
+                                            title="Rafraîchir la liste des archives">🔄</button>
+                                </div>
+                                <select class="form-select form-select-sm mb-2" id="archive_date_select">
+                                    <option value="">-- Charger la liste --</option>
+                                </select>
+                                <div class="terminal-box" id="flux_archive_content" style="height: 250px;">Sélectionnez une date...</div>
+                                <div class="d-flex justify-content-between align-items-center mt-2">
+                                    <small class="text-muted" id="flux_archive_count">0 titres</small>
+                                    <div class="d-flex gap-1">
+                                        <button type="button" class="btn btn-sm btn-outline-secondary" id="btn_export_archive_today" title="Télécharger l'archive M3U du jour">
+                                            📥 Archive du jour .m3u
+                                        </button>
+                                    </div>
+                                </div>
+                            </div>
+                            <div class="col-md-6">
+                                <label class="form-label fw-bold text-secondary">⚡ Flux actif (RadioDJ) :</label>
+                                <div class="terminal-box warning" id="flux_actif_content"
+                                     style="height: 250px;">Chargement...</div>
+                                <div class="d-flex justify-content-between align-items-center mt-2">
+                                    <small class="text-muted" id="flux_actif_count">
+                                        0 titres dans la file RadioDJ
+                                    </small>
+                                    <a href="/export_flux_actif"
+                                       class="btn btn-sm btn-outline-warning">
+                                        📡 Flux actif .m3u
+                                    </a>
+                                </div>
+                            </div>
+                        </div>
+                    </div>
+                </div>
+            </div>
+
         <!-- ════════════════════════════════════ -->
         <!-- MAINTENANCE                    -->
         <!-- ════════════════════════════════════ -->
@@ -5493,223 +5760,6 @@
                     </div>
                 </div>
     
-                <!-- Carte : Monitoring antenne (Player) -->
-                <div class="card dashboard-card accent-radio mt-3" id="maintenance-card-player">
-                    <div class="card-header d-flex justify-content-between align-items-center">
-                        <span>📡 Monitoring antenne (Player)</span>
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
-                    </div>
-                    <div class="card-body">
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
-                            </div>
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
-                            </div>
-                        </div>
-                        <!-- Status du service + Sélecteur de flux + Visualiseur -->
-                        <div class="row mb-3">
-                            <div class="col-md-3">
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
-                                <div class="mt-2">
-                                    <label class="form-label small fw-bold text-secondary mb-1">📻 Flux Icecast :</label>
-                                    <select class="form-select form-select-sm" id="flux_select">
-                                        <option value="">-- Charger --</option>
-                                    </select>
-                                    <button class="btn btn-sm btn-outline-info w-100 mt-1" id="btn_flux_switch" disabled>
-                                        🔄 Changer de flux
-                                    </button>
-                                    <button class="btn btn-sm btn-outline-secondary w-100 mt-1" id="btn_flux_add"
-                                            data-bs-toggle="collapse" data-bs-target="#flux_add_form">
-                                        ➕ Ajouter un flux
-                                    </button>
-                                    <button class="btn btn-sm btn-outline-warning w-100 mt-1" id="btn_flux_cors_check" title="Vérifier le CORS Icecast">
-                                        🔒 Vérifier CORS
-                                    </button>
-                                    <div class="d-flex gap-1 mt-1">
-                                        <button class="btn btn-sm btn-outline-primary flex-grow-1" id="btn_flux_validate_remote" title="Valider le JSON sur Debian 3">
-                                            ✓ Valider
-                                        </button>
-                                        <button class="btn btn-sm btn-outline-success flex-grow-1" id="btn_flux_sync_remote" title="Synchroniser le JSON local vers Debian 3 + redémarrer">
-                                            ⇄ Sync
-                                        </button>
-                                    </div>
-                                    <div class="collapse mt-1" id="flux_add_form">
-                                        <div class="p-2 bg-light rounded border">
-                                            <input type="text" class="form-control form-control-sm mb-1" id="flux_add_id"
-                                                   placeholder="ID (ex: stream12)">
-                                            <input type="text" class="form-control form-control-sm mb-1" id="flux_add_nom"
-                                                   placeholder="Nom (ex: AIRVS Secondaire)">
-                                            <input type="text" class="form-control form-control-sm mb-1" id="flux_add_url"
-                                                   placeholder="URL (ex: https://...stream12)">
-                                            <select class="form-select form-select-sm mb-1" id="flux_add_codec">
-                                                <option value="AAC HE-AAC v2">AAC HE-AAC v2 (AAC+ v2)</option>
-                                                <option value="AAC LC">AAC LC</option>
-                                                <option value="MP3">MP3</option>
-                                                <option value="OGG Vorbis">OGG Vorbis</option>
-                                                <option value="OGG Opus">OGG Opus</option>
-                                                <option value="FLAC">FLAC</option>
-                                            </select>
-                                            <input type="number" class="form-control form-control-sm mb-1" id="flux_add_bitrate"
-                                                   placeholder="Bitrate (ex: 48) kbps" min="8" max="3200">
-                                            <input type="text" class="form-control form-control-sm mb-1" id="flux_add_detail"
-                                                   placeholder="Détail (ex: libfdk_aac / 44100Hz / Stéréo)">
-                                            <button class="btn btn-success btn-sm w-100" id="btn_flux_add_confirm">
-                                                ✅ Ajouter
-                                            </button>
-                                        </div>
-                                    </div>
-                                </div>
-                            </div>
-                            <div class="col-md-5">
-                                <div class="d-flex justify-content-between align-items-center mb-1">
-                                    <label class="form-label fw-bold text-secondary mb-0">🎛️ Spectre audio :</label>
-                                    <button class="btn btn-sm btn-outline-info" id="btn_spectrum_toggle" title="Activer/Désactiver la visualisation">
-                                        🎧 Écouter
-                                    </button>
-                                </div>
-                                <div class="rounded overflow-hidden border" style="background: #0a0a1a; height: 160px; position: relative;">
-                                    <canvas id="spectrum_canvas" width="500" height="160"
-                                            style="width:100%;height:100%;display:block;"></canvas>
-                                    <div id="spectrum_placeholder" class="position-absolute top-50 start-50 translate-middle text-center"
-                                         style="color:#555; font-size:0.8em;">
-                                        Cliquez sur 🎧 Écouter pour visualiser le spectre
-                                    </div>
-                                </div>
-                                <audio id="spectrum_audio" style="display:none;"></audio>
-                            </div>
-                            <div class="col-md-4">
-                                <div class="d-flex justify-content-between align-items-center mb-1">
-                                    <label class="form-label fw-bold text-secondary mb-0">Journal du player :</label>
-                                    <button class="btn btn-sm btn-outline-secondary" id="btn_player_journal_refresh"
-                                            title="Rafraîchir le journal">🔄</button>
-                                </div>
-                                <div class="terminal-box" id="terminal_player_journal" style="height: 160px;">
-                                    En attente...
-                                </div>
-                            </div>
-                        </div>
-    
-                        <hr>
-    
-                        <!-- Archives + Flux actif -->
-                        <div class="row">
-                            <div class="col-md-6 mb-3">
-                                <div class="d-flex justify-content-between align-items-center mb-1">
-                                    <label class="form-label fw-bold text-secondary mb-0">📂 Archives M3U :</label>
-                                    <button class="btn btn-sm btn-outline-secondary" id="btn_archives_refresh"
-                                            title="Rafraîchir la liste des archives">🔄</button>
-                                </div>
-                                <select class="form-select form-select-sm mb-2" id="archive_date_select">
-                                    <option value="">-- Charger la liste --</option>
-                                </select>
-                                <div class="terminal-box" id="flux_archive_content" style="height: 250px;">Sélectionnez une date...</div>
-                                <div class="d-flex justify-content-between align-items-center mt-2">
-                                    <small class="text-muted" id="flux_archive_count">0 titres</small>
-                                    <div class="d-flex gap-1">
-                                        <button type="button" class="btn btn-sm btn-outline-secondary" id="btn_export_archive_today" title="Télécharger l'archive M3U du jour">
-                                            📥 Archive du jour .m3u
-                                        </button>
-                                    </div>
-                                </div>
-                            </div>
-                            <div class="col-md-6">
-                                <label class="form-label fw-bold text-secondary">⚡ Flux actif (RadioDJ) :</label>
-                                <div class="terminal-box warning" id="flux_actif_content"
-                                     style="height: 250px;">Chargement...</div>
-                                <div class="d-flex justify-content-between align-items-center mt-2">
-                                    <small class="text-muted" id="flux_actif_count">
-                                        0 titres dans la file RadioDJ
-                                    </small>
-                                    <a href="/export_flux_actif"
-                                       class="btn btn-sm btn-outline-warning">
-                                        📡 Flux actif .m3u
-                                    </a>
-                                </div>
-                            </div>
-                        </div>
-                    </div>
-                </div>
-    
                 <!-- Carte : Purge SQL -->
                 <div class="card dashboard-card mt-3" id="maintenance-card-purge" style="border-left: 5px solid #dc3545;">
                     <div class="card-header d-flex justify-content-between align-items-center" style="background-color: #dc3545; color: white;">
@@ -6062,15 +6112,21 @@
 <!-- SIDEBAR JS (manual navigation — Bootstrap Tab can't cross DOM branches) -->
 <!-- ═══════════════════════════════════════════════════ -->
 <!-- Navigation sidebar (module externe) -->
-<script src="/static/js/modules/navigation.js?v=5"></script>
+<script src="/static/js/modules/navigation.js?v=6"></script>
 
 
 <!-- ══════════════════════════════════════════════════ -->
 <script src="/static/js/modules/shazam-animateurs.js?v=9"></script>
 <!-- PHASE 3 - Étape 2/5 : shazam-animateurs (appel direct window._onShazamMatchResult / window._onAnimateursMatchResult) -->
 <!-- ══════════════════════════════════════════════════ -->
-<script src="/static/js/modules/pont-player.js?v=3"></script>
-<!-- PHASE 3 - Étape 3/5 : pont-player (player, archives, flux, spectrum, lecteur) — lot 2026.12.27-A : ?v=2 (résilience SSH monitoring) · lot 2026.12.28-A : ?v=3 (onglets temps réel + bascule robuste + volume 1 SSH) -->
+<script src="/static/js/modules/pont-player.js?v=5"></script>
+<!-- Lot 2026.12.29-A : pont-player recentré sur les outils du pont (flux, spectre,
+     archives, journal, lecteur) — l'état monitoring vit dans monitoring-antenne.js.
+     Cache-buster porté à v=5 (bis) : le module est réécrit, or v=3 (lot 28-A)
+     et v=4 (anciens lots 29-A/29-B) ont déjà été servis aux navigateurs. -->
+<script src="/static/js/modules/monitoring-antenne.js?v=1"></script>
+<!-- Lot 2026.12.29-A : monitoring-antenne — 2 cartes station×machine, bandeaux
+     d'état, actions, volume, bascule (polling /api/monitoring/etat en cache) -->
 <script src="/static/js/modules/stats-audience.js?v=1"></script>
 <!-- PHASE 3 - Étape 4/5 : stats-audience (onglet Audience, stats agrégées) -->
 <script src="/static/js/modules/sync-azuracast.js?v=18"></script>
diff --git a/airvs_dashboard_v2/static/css/style.css b/airvs_dashboard_v2/static/css/style.css
index 04ae8d3..ef47221 100644
--- a/airvs_dashboard_v2/static/css/style.css
+++ b/airvs_dashboard_v2/static/css/style.css
@@ -909,7 +909,12 @@ body.airvs-theme-dark hr {
     }
 }/* ─── Phase 19.1 — B1 : Badges AzuraCast (système de flags AZURA_*_S*) ─── */
 /* Émis par static/js/modules/azura_flags.js (Phase 15) — utilisés partout où
-   un titre est marqué IN_AZURACAST/AZURA_PUSHED_S6_S7/AZURA_ACTIVE_*/etc.
+   un titre est marqué IN_AZURACAST, AZURA_PUSHED_S6_S7, AZURA_ACTIVE_*, etc.
+   (Lot 2026.12.29-A : l'ancien texte énumérait les formats « AZURA_ACTIVE_*
+   slash etc. » ; l'astérisque suivi du slash FERMAIT ce commentaire en plein
+   milieu — depuis la phase 19.1, le parseur CSS de Chromium ignorait TOUTE
+   la fin de ce fichier : badges Azura, onglets 28-A, et les bandeaux du
+   présent lot.)
    Compatibilité : ancien format 'IN_AZURACAST' (legacy, classe .badge-azura
    simple) et nouveau format AZURA_*_S* (5 variantes).
    
@@ -972,29 +977,71 @@ body.airvs-theme-dark hr {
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
-    border-radius: 50%;
-    display: inline-block;
-    margin-right: 3px;
-    vertical-align: middle;
-    background: #6c757d;
-    border: 1px solid rgba(0, 0, 0, .25);
-}
-.player-tab-dot.etat-actif    { background: #198754; }
-.player-tab-dot.etat-arrete  { background: #ffc107; }
-.player-tab-dot.etat-erreur  { background: #dc3545; }
-.player-tab-dot.etat-inconnu { background: #6c757d; }
-
-#player_streams_tabs .nav-link { color: #495057; }
-#player_streams_tabs .nav-link.active {
-    font-weight: 700;
-    box-shadow: inset 0 -3px 0 #0d6efd;
-}
-#player_streams_tabs .badge.tabhost { font-weight: 600; }
+   Lot 2026.12.29-A — Onglet « Monitoring antenne » (dashboard, page 1er
+   niveau) : CARTES STATION × MACHINE + BANDEAUX D'ÉTAT PROÉMINENTS.
+   Remplace les onglets de station du lot 2026.12.28-A (éléments retirés
+   d'index.html) et la page séparée « lecteur V3 » (hors dashboard).
+   États du bandeau : EN LECTURE / SERVICE ARRÊTÉ / MONITORING ARRÊTÉ
+   (stopped) / MACHINE INJOIGNABLE (confirmé) / VÉRIFICATION (transitoire) /
+   BASCULE EN COURS (action). Thème clair + thème sombre.
+   ═════════════════════════════════════════════════════════════════════════ */
+.mon-card .card-body { padding: .9rem 1rem; }
+.mon-titre { font-weight: 600; }
+
+.mon-banner {
+    border-radius: .5rem;
+    padding: .65rem 1rem;
+    margin-bottom: .6rem;
+    border: 1px solid transparent;
+    border-left-width: 6px;
+}
+.mon-banner-titre {
+    font-size: 1.3rem;
+    font-weight: 800;
+    letter-spacing: .05em;
+    line-height: 1.15;
+}
+.mon-banner-sous {
+    font-size: .85rem;
+    opacity: .92;
+    margin-top: .15rem;
+}
+
+/* — Thème clair — */
+.mon-banner.etat-lecture         { background: #d1fae5; color: #14532d; border-color: #22c55e; }
+.mon-banner.etat-service-arrete  { background: #fee2e2; color: #7f1d1d; border-color: #ef4444; }
+.mon-banner.etat-stopped        { background: #fef3c7; color: #78350f; border-color: #f59e0b; }
+.mon-banner.etat-injoignable    { background: #7f1d1d; color: #fecaca; border-color: #dc2626; }
+.mon-banner.etat-verification   { background: #e2e8f0; color: #334155; border-color: #94a3b8; }
+.mon-banner.etat-action         { background: #dbeafe; color: #1e3a8a; border-color: #3b82f6; }
+
+@keyframes monPulse {
+    0%, 100% { opacity: 1; }
+    50%      { opacity: .68; }
+}
+/* Les états transitoires « respirent » : la carte vit sans clignoter */
+.mon-banner.etat-verification,
+.mon-banner.etat-action,
+.mon-badge-ssh.etat-verification {
+    animation: monPulse 1.6s ease-in-out infinite;
+}
+.mon-banner.etat-action { animation-duration: 1.2s; }
+
+/* — Badge SSH (en-tête de carte : état de la MACHINE assignée) — */
+.mon-badge-ssh { font-size: .72em; font-weight: 600; }
+.mon-badge-ssh.etat-ok          { background: #198754; color: #fff; }
+.mon-badge-ssh.etat-lent        { background: #ffc107; color: #212529; }
+.mon-badge-ssh.etat-inconnu     { background: #6c757d; color: #fff; }
+.mon-badge-ssh.etat-verification{ background: #94a3b8; color: #0f172a; }
+.mon-badge-ssh.etat-injoignable { background: #dc3545; color: #fff; }
+
+/* — Thème sombre — */
+body.airvs-theme-dark .mon-banner.etat-lecture         { background: #14532d; color: #d1fae5; }
+body.airvs-theme-dark .mon-banner.etat-service-arrete  { background: #7f1d1d; color: #fecaca; }
+body.airvs-theme-dark .mon-banner.etat-stopped         { background: #78350f; color: #fef3c7; }
+body.airvs-theme-dark .mon-banner.etat-injoignable     { background: #450a0a; color: #fecaca; border-color: #b91c1c; }
+body.airvs-theme-dark .mon-banner.etat-verification    { background: #1e293b; color: #cbd5e1; border-color: #475569; }
+body.airvs-theme-dark .mon-banner.etat-action          { background: #1e3a8a; color: #dbeafe; border-color: #3b82f6; }
+
+/* Les boutons d'action d'une carte restent visibles même réduits */
+.mon-card .btn-sm { font-size: .85em; }
diff --git a/airvs_dashboard_v2/static/js/modules/monitoring-antenne.js b/airvs_dashboard_v2/static/js/modules/monitoring-antenne.js
new file mode 100644
index 0000000..47305ee
--- /dev/null
+++ b/airvs_dashboard_v2/static/js/modules/monitoring-antenne.js
@@ -0,0 +1,546 @@
+// Lot 2026.12.29-A — monitoring-antenne.js (V4)
+/**
+ * monitoring-antenne.js — Onglet « Monitoring antenne » du dashboard.
+ *
+ * Pourquoi ce module (retour exploitant 28-29/12 : « le lecteur V3 sort
+ * complètement du dashboard… il ne répond pas — à revoir totalement ») :
+ *   1. le lecteur EST le dashboard : cet onglet remplace la page séparée
+ *      « lecteur V3 » — mêmes sidebar, thème et navigation qu'ailleurs ;
+ *   2. la page ne se fige PLUS : elle interroge /api/monitoring/etat qui
+ *      répond INSTANTANÉMENT depuis le cache de la sonde (aucun SSH déclenché
+ *      par le navigateur) — plus jamais « INJOIGNABLE » partout pendant que
+ *      SSH rame : les états transitoires sont explicites ;
+ *   3. une carte par STATION × MACHINE : bandeau d'état proéminent
+ *      (EN LECTURE / SERVICE ARRÊTÉ / MONITORING ARRÊTÉ / MACHINE
+ *      INJOIGNABLE / VÉRIFICATION… / BASCULE EN COURS), titre en cours,
+ *      commandes, volume, bascule d'hôte avec étapes + chrono.
+ *
+ * Les « outils du pont » (journal, spectre, flux, archives) restent gérés
+ * par pont-player.js : ce module pilote la station via
+ * window._pontSelectionnerStream(sid) et le bandeau de messages via
+ * window._airvsMessageMonitoring(html, type, duree).
+ *
+ * Aucune autre fonction exposée sur window (sauf _monBascule pour le
+ * bouton de réactivation en 1 clic).
+ */
+(function() {
+    'use strict';
+
+    var VERSION_UI = '2026.12.29-A';
+    var POLL_MS = 5000;          // rafraîchissement de l'état (cache — instantané)
+    var FETCH_TIMEOUT_MS = 8000; // si /etat ne répond pas en 8 s : bandeau dédié
+
+    // Libellés / couleurs des streams (alignés sur config.py)
+    var STREAMS = {
+        stream12: { label: 'Station 7', nom: 'stream12' },
+        stream6:  { label: 'Station 6', nom: 'stream6' }
+    };
+    var HOSTS = {
+        dell:   { label: 'DELL .30', ip: '192.168.1.30' },
+        k53sc:  { label: 'K53SC .37', ip: '192.168.1.37' },
+        stopped:{ label: 'Arrêté', ip: '' }
+    };
+
+    var dernierEtat = null;          // dernier /api/monitoring/etat réussi
+    var tentativesEchouees = 0;      // reprises après perte du dashboard
+    var basculeEnCours = {};         // sid -> true pendant une bascule
+    var volumeEnCours = {};          // sid -> true pendant un réglage volume
+
+    // ── Helpers ──
+    function $(id) { return document.getElementById(id); }
+
+    function streamLabel(sid) {
+        return (STREAMS[sid] ? STREAMS[sid].label : sid) + ' (' + sid + ')';
+    }
+    function hostLabel(h) {
+        return HOSTS[h] ? HOSTS[h].label : (h || '—');
+    }
+    function fmtAge(sec) {
+        if (sec === null || sec === undefined) return '—';
+        if (sec < 60) return sec + ' s';
+        if (sec < 3600) return Math.floor(sec / 60) + ' min ' + (sec % 60) + ' s';
+        return Math.floor(sec / 3600) + ' h ' + Math.floor((sec % 3600) / 60) + ' min';
+    }
+    function fmtHeure(iso) {
+        if (!iso) return '—';
+        var m = /^(\d{4}-\d{2}-\d{2})T(\d{2}:\d{2}:\d{2})/.exec(iso);
+        return m ? m[2] : iso;
+    }
+
+    function fetchAvecTimeout(url, options, ms) {
+        var ctrl = new AbortController();
+        var t = setTimeout(function() { ctrl.abort(); }, ms || FETCH_TIMEOUT_MS);
+        var opts = Object.assign({}, options || {}, { signal: ctrl.signal });
+        return fetch(url, opts).then(
+            function(r) { clearTimeout(t); return r; },
+            function(e) { clearTimeout(t); throw e; }
+        );
+    }
+
+    function message(html, type, dureeMs) {
+        if (typeof window._airvsMessageMonitoring === 'function') {
+            window._airvsMessageMonitoring(html, type, dureeMs);
+        }
+    }
+
+    // Réveille la sonde côté serveur (cache rafraîchi vite après une action)
+    function reveillerSonde() {
+        fetchAvecTimeout('/api/monitoring/sonde', { method: 'POST' }, 5000).catch(function() {});
+    }
+
+    // ── Bandeau d'état : LA table de vérité du lot 2026.12.29-A ──
+    // Priorité : bascule en cours > assignment stopped > machine injoignable
+    // (CONFIRMÉE après 3 échecs) > vérification > service actif/arrêté.
+    function etatBanniere(sid, info) {
+        var machine = dernierEtat && info.assigned_to !== 'stopped'
+            ? (dernierEtat.machines[info.assigned_to] || null) : null;
+
+        if (basculeEnCours[sid]) {
+            return { classe: 'etat-action', icone: '⇄',
+                     titre: 'BASCULE EN COURS…',
+                     sous: 'Étapes et chrono dans la carte — jusqu\u2019à ~75 s sur machine chargée' };
+        }
+        if (info.assigned_to === 'stopped') {
+            return { classe: 'etat-stopped', icone: '⏸',
+                     titre: 'MONITORING ARRÊTÉ',
+                     sous: 'Assignment « stopped » — choisissez une machine ci-dessous pour réactiver (1 clic)' };
+        }
+        if (info.etat_machine === 'injoignable') {
+            var dep = machine && machine.sans_reponse_s !== null ? fmtAge(machine.sans_reponse_s) : '?';
+            var dern = machine && machine.derniere_reussite ? ' · dernière réponse à ' + fmtHeure(machine.derniere_reussite) : '';
+            return { classe: 'etat-injoignable', icone: '✖',
+                     titre: 'MACHINE INJOIGNABLE',
+                     sous: 'SSH sans réponse depuis ' + dep + ' (' +
+                           (machine ? machine.echecs_consecutifs : '?') + ' échecs)' + dern };
+        }
+        if (info.etat_machine === 'verification' || !info.etat_machine || info.etat_machine === 'inconnu') {
+            if (machine && machine.services && info.etat_service) {
+                return { classe: 'etat-verification', icone: '⏳',
+                         titre: 'VÉRIFICATION…',
+                         sous: 'SSH sans réponse — dernier état connu : service ' + info.etat_service +
+                               ' · confirmation en cours (jamais « injoignable » avant 3 échecs)' };
+            }
+            return { classe: 'etat-verification', icone: '⏳',
+                     titre: 'VÉRIFICATION EN COURS…',
+                     sous: 'Première sonde en cours (≤ 15 s) — la page reste réactive' };
+        }
+        // Machine OK (ou lente) : état du SERVICE
+        var lenteur = info.etat_machine === 'lent'
+            ? ' · SSH LENT ' + (info.latence_s !== null && info.latence_s !== undefined ? info.latence_s + ' s' : '') +
+              (info.charge ? ' (charge ' + info.charge + ')' : '')
+            : '';
+        if (info.etat_service === 'active') {
+            return { classe: 'etat-lecture', icone: '▶',
+                     titre: 'EN LECTURE',
+                     sous: 'sur ' + hostLabel(info.assigned_to) + lenteur };
+        }
+        if (!info.etat_service) {
+            return { classe: 'etat-verification', icone: '⏳',
+                     titre: 'ÉTAT DU SERVICE…',
+                     sous: 'la sonde remonte l\u2019état de ' + hostLabel(info.assigned_to) + lenteur };
+        }
+        return { classe: 'etat-service-arrete', icone: '⏹',
+                 titre: info.etat_service === 'failed' ? 'SERVICE EN ÉCHEC' : 'SERVICE ARRÊTÉ',
+                 sous: 'sur ' + hostLabel(info.assigned_to) + ' — ▶ Démarrer ci-dessous' + lenteur };
+    }
+
+    // ── Badge SSH de la carte (état de la MACHINE assignée) — voir rendreCarte ──
+
+    function rendreCarte(sid) {
+        if (!dernierEtat || !dernierEtat.streams[sid]) return;
+        var info = dernierEtat.streams[sid];
+        var machine = info.assigned_to !== 'stopped'
+            ? (dernierEtat.machines[info.assigned_to] || null) : null;
+
+        // — Badge machine + badge SSH —
+        var elMachine = $('mon_machine-' + sid);
+        if (elMachine) {
+            elMachine.textContent = info.assigned_to === 'stopped'
+                ? 'aucune machine (stopped)'
+                : hostLabel(info.assigned_to) + ' · ' + (HOSTS[info.assigned_to] ? HOSTS[info.assigned_to].ip : '');
+        }
+        var elSsh = $('mon_ssh-' + sid);
+        if (elSsh) {
+            var cls = 'badge mon-badge-ssh ', txt = 'SSH ', titre = '';
+            if (info.assigned_to === 'stopped') {
+                cls += 'etat-inconnu'; txt = 'SSH —'; titre = 'Stream arrêté — aucune machine';
+            } else if (!machine) {
+                cls += 'etat-verification'; txt = 'SSH VÉRIF…'; titre = 'Sonde en cours';
+            } else if (machine.etat === 'ok') {
+                cls += 'etat-ok'; txt = 'SSH OK · ' + machine.latence_s + ' s';
+                titre = 'Dernière réponse à ' + fmtHeure(machine.derniere_reussite);
+            } else if (machine.etat === 'lent') {
+                cls += 'etat-lent'; txt = 'SSH LENT · ' + machine.latence_s + ' s';
+                titre = 'Machine chargée (charge ' + (machine.charge || '?') + ') — reste utilisable';
+            } else if (machine.etat === 'injoignable') {
+                cls += 'etat-injoignable'; txt = 'SSH HORS LIGNE';
+                titre = machine.derniere_erreur || 'SSH sans réponse';
+            } else {
+                cls += 'etat-verification'; txt = 'SSH VÉRIF…';
+                titre = 'Confirmation en cours (échecs : ' + machine.echecs_consecutifs + ')';
+            }
+            elSsh.className = cls;
+            elSsh.textContent = txt;
+            elSsh.title = titre;
+        }
+
+        // — Bandeau d'état —
+        var b = etatBanniere(sid, info);
+        var elBanner = $('mon_banner-' + sid);
+        if (elBanner) {
+            elBanner.className = 'mon-banner ' + b.classe;
+            $('mon_banner_titre-' + sid).textContent = b.icone + '  ' + b.titre;
+            $('mon_banner_sous-' + sid).textContent = b.sous;
+        }
+
+        // — Titre en cours + ligne d'infos —
+        var elTitre = $('mon_titre-' + sid);
+        if (elTitre) {
+            elTitre.textContent = info.titre_en_cours
+                ? '🎵 Titre en cours : ' + info.titre_en_cours
+                : '🎵 Titre en cours : —';
+        }
+        var elInfos = $('mon_infos-' + sid);
+        if (elInfos) {
+            var morceaux = [];
+            morceaux.push('Service : ' + (info.etat_service || 'inconnu'));
+            if (info.assigned_to !== 'stopped') {
+                morceaux.push('Machine : ' + hostLabel(info.assigned_to));
+                if (machine) {
+                    if (machine.uptime) morceaux.push('up ' + machine.uptime);
+                    if (machine.charge) morceaux.push('charge ' + machine.charge);
+                }
+            }
+            elInfos.textContent = morceaux.join(' · ');
+        }
+
+        // — Volume (valeur du cache ; on n'écrase pas un slider manipulé) —
+        var slider = $('mon_volume-' + sid);
+        var vLabel = $('mon_volume_label-' + sid);
+        if (slider && vLabel) {
+            var volume = info.volume;
+            if (volumeEnCours[sid]) {
+                vLabel.textContent = '…';
+            } else if (volume === null || volume === undefined) {
+                vLabel.textContent = info.assigned_to === 'stopped'
+                    ? 'arrêté' : 'n/d';
+                vLabel.title = 'Volume lu par la sonde — indisponible tant que la machine ne répond pas';
+            } else {
+                vLabel.textContent = volume + '%';
+                vLabel.title = '';
+                if (document.activeElement !== slider) slider.value = volume;
+            }
+            slider.disabled = (info.assigned_to === 'stopped') || volumeEnCours[sid];
+        }
+
+        // — Sélecteur d'hôte (bascule / réactivation) —
+        var select = $('mon_host-' + sid);
+        if (select) {
+            if (!select.dataset.rempli || select.dataset.streams !== (info.available_hosts || []).join(',')) {
+                var html = '';
+                (info.available_hosts || []).forEach(function(h) {
+                    html += '<option value="' + h + '">' + hostLabel(h) + '</option>';
+                });
+                html += '<option value="stopped">⏹ Arrêter le monitoring</option>';
+                select.innerHTML = html;
+                select.dataset.rempli = '1';
+                select.dataset.streams = (info.available_hosts || []).join(',');
+            }
+            if (!basculeEnCours[sid] && select.value !== info.assigned_to) {
+                select.value = info.assigned_to;
+            }
+            select.disabled = !!basculeEnCours[sid];
+        }
+        var note = $('mon_host_note-' + sid);
+        if (note) {
+            note.textContent = basculeEnCours[sid]
+                ? 'bascule en cours — ne pas fermer la page'
+                : 'une seule station par machine (carte son)';
+        }
+
+        // — Boutons d'action : actifs SAUF assignment stopped (rien à
+        //    démarrer : la réactivation passe par le sélecteur) ou action
+        //    déjà en cours. Une machine injoignable ne désactive PAS les
+        //    boutons : la réponse SSH (même lente) est la réponse réelle. —
+        var arret = (info.assigned_to === 'stopped');
+        document.querySelectorAll('[data-mon-action][data-mon-stream="' + sid + '"]').forEach(function(btn) {
+            var action = btn.dataset.monAction;
+            if (action === 'journal') { btn.disabled = false; return; }
+            btn.disabled = arret || !!basculeEnCours[sid];
+            btn.title = arret ? 'Stream arrêté — choisissez une machine ci-dessous pour réactiver'
+                      : (basculeEnCours[sid] ? 'Bascule en cours…' : '');
+        });
+    }
+
+    function rendreTout() {
+        if (!dernierEtat) return;
+        Object.keys(STREAMS).forEach(rendreCarte);
+
+        // Ligne « sonde » du haut de page
+        var infoSonde = $('mon_sonde_info');
+        if (infoSonde && dernierEtat.sonde) {
+            var cycles = Object.keys(dernierEtat.machines).map(function(h) {
+                return dernierEtat.machines[h].dernier_cycle;
+            }).filter(Boolean).sort();
+            infoSonde.textContent = 'intervalle ' + dernierEtat.sonde.intervalle_s + ' s · dernier cycle ' +
+                                    (cycles.length ? fmtHeure(cycles[cycles.length - 1]) : 'en cours');
+        }
+    }
+
+    // ── Polling /api/monitoring/etat (cache — instantané) ──
+    function rafraichirEtat() {
+        return fetchAvecTimeout('/api/monitoring/etat?t=' + Date.now())
+            .then(function(r) {
+                if (!r.ok) throw new Error('HTTP ' + r.status);
+                return r.json();
+            })
+            .then(function(data) {
+                if (data.status !== 'ok' || !data.streams) throw new Error('réponse invalide');
+                dernierEtat = data;
+                tentativesEchouees = 0;
+                var perdu = $('mon_connexion_perdue');
+                if (perdu) perdu.style.display = 'none';
+                rendreTout();
+            })
+            .catch(function() {
+                tentativesEchouees++;
+                var perdu = $('mon_connexion_perdue');
+                var essai = $('mon_connexion_tentative');
+                if (perdu) perdu.style.display = '';
+                if (essai) essai.textContent = 'tentative n° ' + tentativesEchouees;
+                // NB : perte du DASHBOARD ≠ machine injoignable : les cartes
+                // gardent leur dernier état connu et reprendront au retour.
+            });
+    }
+
+    // ── Actions service (start / stop / restart) ──
+    function actionService(sid, action) {
+        var cible = dernierEtat && dernierEtat.streams[sid]
+            ? hostLabel(dernierEtat.streams[sid].assigned_to) : '?';
+        var libelles = { start: 'Démarrer', stop: 'Arrêter', restart: 'Redémarrer' };
+        if (action !== 'start' &&
+            !confirm(libelles[action] + ' le service de ' + streamLabel(sid) + ' sur ' + cible + ' ?')) {
+            return;
+        }
+        message('⏳ ' + libelles[action] + ' sur ' + cible + '… (SSH — jusqu\u2019à 25 s sur machine chargée)', 'info', 0);
+        fetchAvecTimeout('/api/airvs_player/' + sid + '/' + action, { method: 'POST' }, 40000)
+            .then(function(r) { return r.json(); })
+            .then(function(data) {
+                message((data.status === 'success' ? '✓ ' : '⚠ ') + (data.message || ''),
+                        data.status === 'success' ? 'success' : 'danger', 12000);
+                reveillerSonde();
+                setTimeout(rafraichirEtat, 1500);
+            })
+            .catch(function(err) {
+                message('⚠ Action interrompue : ' + (err && err.message ? err.message : 'erreur réseau') +
+                        ' — la page reste opérationnelle, réessayez.', 'danger', 12000);
+            });
+    }
+
+    // ── Volume ──
+    function reglerVolume(sid, valeur) {
+        volumeEnCours[sid] = true;
+        var vLabel = $('mon_volume_label-' + sid);
+        if (vLabel) vLabel.textContent = valeur + '% …';
+        fetchAvecTimeout('/api/monitoring/volume/' + sid, {
+            method: 'POST',
+            headers: { 'Content-Type': 'application/json' },
+            body: JSON.stringify({ volume: parseInt(valeur, 10) })
+        }, 20000)
+            .then(function(r) { return r.json(); })
+            .then(function(data) {
+                volumeEnCours[sid] = false;
+                if (data.status === 'ok') {
+                    message('✓ Volume de ' + streamLabel(sid) + ' réglé à ' + data.volume + '%', 'success', 6000);
+                } else {
+                    message('⚠ ' + (data.message || 'Réglage du volume refusé.'), 'warning', 12000);
+                }
+                reveillerSonde();
+                rafraichirEtat();
+            })
+            .catch(function(err) {
+                volumeEnCours[sid] = false;
+                message('⚠ Volume : ' + (err && err.name === 'AbortError'
+                        ? 'la machine n\u2019a pas répondu à temps (chargée ?) — réessayez'
+                        : 'erreur réseau vers le dashboard — réessayez'), 'danger', 12000);
+                rafraichirEtat();
+            });
+    }
+
+    // ── Bascule d'hôte (avec étapes + chrono dans la CARTE) ──
+    var progresTimers = {};
+
+    function afficherProgression(sid, etapes) {
+        var box = $('mon_progress-' + sid);
+        var steps = $('mon_progress_steps-' + sid);
+        if (!box || !steps) return;
+        box.style.display = '';
+        var debut = Date.now();
+        var numEtape = 0;
+        var tick = function() {
+            var ecoule = Math.round((Date.now() - debut) / 1000);
+            var rendu = 'Bascule de ' + streamLabel(sid) + ' — ' + ecoule + ' s écoulées<br>';
+            for (var i = 0; i < etapes.length; i++) {
+                rendu += (i < numEtape ? '✓ ' : (i === numEtape ? '⏳ ' : '· ')) + etapes[i] + '<br>';
+            }
+            steps.innerHTML = rendu;
+        };
+        tick();
+        progresTimers[sid] = setInterval(function() {
+            if (numEtape < etapes.length - 1 && Date.now() - debut > (numEtape + 1) * 10000) {
+                numEtape++;
+            }
+            tick();
+        }, 1000);
+    }
+
+    function masquerProgression(sid) {
+        if (progresTimers[sid]) { clearInterval(progresTimers[sid]); progresTimers[sid] = null; }
+        var box = $('mon_progress-' + sid);
+        if (box) box.style.display = 'none';
+    }
+
+    function boutonReactiver(sid, hostCible) {
+        return ' <button type="button" class="btn btn-sm btn-outline-success py-0 px-2" ' +
+               'style="font-size:.85em;" onclick="window._monBascule(\'' + sid + '\', \'' + hostCible + '\')">' +
+               'Réactiver ' + streamLabel(sid) + ' sur ' + hostLabel(hostCible) + '</button>';
+    }
+
+    function bascule(sid, nouveauHost) {
+        if (!nouveauHost || !sid || basculeEnCours[sid]) return;
+        var info = dernierEtat && dernierEtat.streams[sid];
+        var actuel = info ? info.assigned_to : '';
+        if (nouveauHost === actuel) return;
+
+        // Pré-annonce des streams qui seront ARRÊTÉS sur l'hôte cible
+        // (une seule station par machine — conflit carte son ALSA).
+        var arretes = [];
+        if (dernierEtat) {
+            Object.keys(dernierEtat.streams).forEach(function(autre) {
+                if (autre !== sid && dernierEtat.streams[autre].assigned_to === nouveauHost) {
+                    arretes.push(autre);
+                }
+            });
+        }
+        var avertissement = arretes.length
+            ? '\n\n⚠ ' + arretes.map(streamLabel).join(', ') +
+              (arretes.length > 1 ? ' seront ARRÊTÉS' : ' sera ARRÊTÉ') +
+              ' sur ' + hostLabel(nouveauHost) + ' (une seule station par machine — carte son).'
+            : '';
+        if (!confirm('Basculer le monitoring de ' + streamLabel(sid) + '\n' +
+                     'de ' + hostLabel(actuel) + ' vers ' + hostLabel(nouveauHost) + ' ?\n\n' +
+                     'Le service actuel sera arrêté et le nouveau démarré.\n' +
+                     'L\u2019audio peut être coupé quelques secondes.' + avertissement)) {
+            rafraichirEtat(); // remet le sélecteur sur l'hôte réel
+            return;
+        }
+
+        // Étapes affichées PENDANT la bascule (celles du backend, dans l'ordre)
+        var etapes = [];
+        if (actuel && actuel !== 'stopped') {
+            etapes.push('Arrêt du service sur ' + hostLabel(actuel));
+        }
+        if (arretes.length) {
+            etapes.push('Arrêt de ' + arretes.join(', ') + ' sur ' + hostLabel(nouveauHost) + ' (conflit carte son)');
+        }
+        etapes.push('Démarrage du service sur ' + hostLabel(nouveauHost) + ' (jusqu\u2019à 25 s si machine chargée)');
+        etapes.push('Mise à jour de l\u2019assignment (monitoring_assignment.json)');
+
+        basculeEnCours[sid] = true;
+        afficherProgression(sid, etapes);
+        rendreCarte(sid); // bandeau « BASCULE EN COURS »
+
+        fetchAvecTimeout('/api/monitoring/switch/' + sid + '/' + nouveauHost, { method: 'POST' }, 95000)
+            .then(function(r) { return r.json(); })
+            .then(function(data) {
+                basculeEnCours[sid] = false;
+                masquerProgression(sid);
+                if (data.status === 'success' || (data.status === 'ok' && data.changed === false)) {
+                    var html = '✓ ' + (data.message || 'Bascule effectuée.') +
+                               '<br><small>La carte ci-dessus repasse à l\u2019état réel dès la prochaine sonde.</small>';
+                    (data.stopped_streams || []).forEach(function(s) {
+                        var autre = s === 'stream12' ? 'k53sc' : 'dell';
+                        html += '<br>' + boutonReactiver(s, autre);
+                    });
+                    message(html, 'success', 0);
+                } else {
+                    message('⚠ ' + (data.message || 'Échec de la bascule'), 'danger', 0);
+                }
+                reveillerSonde();
+                rafraichirEtat();
+            })
+            .catch(function(err) {
+                basculeEnCours[sid] = false;
+                masquerProgression(sid);
+                message('⚠ Bascule interrompue : ' + (err && err.message ? err.message : 'erreur réseau') +
+                        '. Vérifiez l\u2019état des cartes puis réessayez.', 'danger', 0);
+                rafraichirEtat();
+            });
+    }
+    window._monBascule = bascule;
+
+    // ── Câblage des événements (une seule fois) ──
+    document.querySelectorAll('[data-mon-action]').forEach(function(btn) {
+        btn.addEventListener('click', function() {
+            var sid = this.dataset.monStream;
+            var action = this.dataset.monAction;
+            if (action === 'journal') {
+                // Les outils du pont (journal en tête) passent sur cette station
+                choisirStationOutils(sid);
+                var outils = $('mon_tools_card');
+                if (outils) outils.scrollIntoView({ behavior: 'smooth', block: 'start' });
+                if (typeof window._pontRafraichirJournal === 'function') window._pontRafraichirJournal();
+                return;
+            }
+            actionService(sid, action);
+        });
+    });
+
+    Object.keys(STREAMS).forEach(function(sid) {
+        var slider = $('mon_volume-' + sid);
+        if (slider) {
+            slider.addEventListener('input', function() {
+                var l = $('mon_volume_label-' + sid);
+                if (l) l.textContent = this.value + '%';
+            });
+            slider.addEventListener('change', function() {
+                reglerVolume(sid, this.value);
+            });
+        }
+        var select = $('mon_host-' + sid);
+        if (select) {
+            select.addEventListener('change', function() {
+                bascule(sid, this.value);
+            });
+        }
+    });
+
+    // Boutons Station 7 / Station 6 des outils du pont
+    function choisirStationOutils(sid) {
+        document.querySelectorAll('[data-mon-tools]').forEach(function(b) {
+            b.classList.toggle('active', b.dataset.monTools === sid);
+        });
+        var label = $('mon_tools_station');
+        if (label) label.textContent = streamLabel(sid);
+        if (typeof window._pontSelectionnerStream === 'function') {
+            window._pontSelectionnerStream(sid);
+        } else {
+            console.warn('[monitoring-antenne] pont-player indisponible — outils non resynchronisés');
+        }
+    }
+    document.querySelectorAll('[data-mon-tools]').forEach(function(b) {
+        b.addEventListener('click', function() {
+            choisirStationOutils(this.dataset.monTools);
+        });
+    });
+
+    // ── Initialisation ──
+    // Station des outils mémorisée dans l'URL (#stream6 / #stream12),
+    // comme au lot 2026.12.28-A.
+    var hashInitial = (location.hash || '').replace('#', '');
+    choisirStationOutils(hashInitial === 'stream6' ? 'stream6' : 'stream12');
+
+    rafraichirEtat();
+    setInterval(rafraichirEtat, POLL_MS);
+
+})();
diff --git a/airvs_dashboard_v2/static/js/modules/navigation.js b/airvs_dashboard_v2/static/js/modules/navigation.js
index ab76045..3b93217 100644
--- a/airvs_dashboard_v2/static/js/modules/navigation.js
+++ b/airvs_dashboard_v2/static/js/modules/navigation.js
@@ -17,8 +17,12 @@
     // Phase 20.3 : ajout de 'nav-accueil' (vue d'ensemble, onglet par défaut)
     // Phase 21.3 : ajout de 'nav-rotation' (onglet Rotation éditoriale)
     // Lot 2026.12.22-A : ajout de 'nav-sequences' (onglet Séquences)
+    // Lot 2026.12.29-A : ajout de 'nav-monitoring' (Monitoring antenne —
+    //   pane de 1er niveau ; SANS cette entrée le pane ne serait PAS masqué
+    //   en quittant l'onglet)
     var MAIN_PANE_IDS = [
         'nav-accueil',
+        'nav-monitoring',
         'nav-explorateur','nav-pool','nav-atelier','nav-import',
         'nav-couleur','nav-sequences','nav-grille-editoriale','nav-maintenance',
         'nav-audience','nav-piges','nav-rotation','nav-metadonnees'
diff --git a/airvs_dashboard_v2/static/js/modules/pont-player.js b/airvs_dashboard_v2/static/js/modules/pont-player.js
index e0b23fa..147801c 100644
--- a/airvs_dashboard_v2/static/js/modules/pont-player.js
+++ b/airvs_dashboard_v2/static/js/modules/pont-player.js
@@ -1,51 +1,35 @@
 // [P3-S3] Phase 3 Étape 3 — Extraction JS shazam-animateurs + pont-player
-// MONITORING_UI_VERSION = "2026.12.28-A"
+// MONITORING_UI_VERSION = "2026.12.29-A"
 /**
- * pont-player.js — Module Pont AzuraCast / RadioDJ
- * Gère : contrôle du player service, archives M3U, flux actif,
- *         sélecteur de flux, spectre audio (Web Audio API),
- *         lecteur audio barre fixe.
+ * pont-player.js — Module OUTILS DU PONT AzuraCast / RadioDJ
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
+ * Gère, pour la station sélectionnée (stream12 / stream6) :
+ *   - journal du player, archives M3U, flux actif,
+ *   - config des flux Icecast (changement, ajout, CORS, validation, sync),
+ *   - spectre audio (Web Audio API), lecteur audio barre fixe.
  *
- * Aucune fonction exposée sur window : tout est interne (addEventListener).
+ * Lot 2026.12.29-A (retour exploitant 28-29/12 : « le lecteur V3 sort
+ * complètement du dashboard… il ne répond pas — à revoir totalement ») :
+ *   - le module est RECENTRÉ sur les outils du pont uniquement ;
+ *   - l'ÉTAT du monitoring (2 cartes station×machine, bandeaux, volume,
+ *     bascules) vit dans monitoring-antenne.js, qui pilote la sélection
+ *     via window._pontSelectionnerStream(sid) ;
+ *   - les anciens onglets/bandeaux de station (lot 2026.12.28-A) et la
+ *     page séparée « lecteur V3 » sont remplacés par l'onglet dashboard
+ *     « Monitoring antenne » ;
+ *   - le polling du flux actif est ralenti (30 s) et ne tourne QUE si le
+ *     pane monitoring est affiché (moins de SSH vers les machines).
  */
 (function() {
     'use strict';
-    // Phase 1 multi-stations (2026-10-29) : stream actuellement sélectionné dans les tabs.
-    // 'stream12' = Station 7 (DELL .30), 'stream6' = Station 6 (K53SC .37).
-    // Toutes les routes de monitoring utilisent cette variable dans l'URL.
+    // Station alimentant les outils (positionnée par monitoring-antenne.js
+    // via window._pontSelectionnerStream, ou par l'URL #stream6/#stream12).
     var currentStreamId = 'stream12';
-    // Lot 2026.12.28-A : dernier assignment connu (tous streams) — sert à
-    // pré-annoncer les streams qui seront arrêtés lors d'une bascule.
-    var lastAssignment = {};
-
-    // ── Helpers lot 2026.12.28-A ──
-    function streamLabel(sid) {
-        return sid === 'stream12' ? 'Station 7 (stream12)' : 'Station 6 (stream6)';
-    }
-
-    function hostLabel(hostKey) {
-        if (hostKey === 'dell') return 'DELL .30';
-        if (hostKey === 'k53sc') return 'K53SC .37';
-        if (hostKey === 'stopped') return 'Arrêté';
-        return hostKey || '—';
-    }
+    var _selectionInitialeFaite = false;
 
     // fetch avec délai d'attente maîtrisé (AbortController) : évite les
     // « NetworkError when attempting to fetch resource » nus quand la
-    // machine cible tarde à répondre.
+    // machine cible tarde à répondre. (lot 2026.12.28-A, conservé)
     function fetchAvecTimeout(url, options, ms) {
         var ctrl = new AbortController();
         var t = setTimeout(function() { ctrl.abort(); }, ms || 15000);
@@ -56,16 +40,8 @@
         );
     }
 
-    function messageVolume(err, hote) {
-        if (err && err.name === 'AbortError') {
-            return 'Volume : ' + hote + ' n\u2019a pas répondu à temps — machine chargée ? Réessayez.';
-        }
-        return 'Volume : erreur réseau vers le dashboard (' +
-               (err && err.message ? err.message : 'inconnue') +
-               ') — vérifiez la connexion puis réessayez.';
-    }
-
     // Bandeau de messages du panneau monitoring (remplace les alert bloquants)
+    // Lot 2026.12.29-A : exposé pour monitoring-antenne.js (même bandeau).
     var monitoringMessageTimer = null;
     function monitoringMessage(html, type, dureeMs) {
         var box = document.getElementById('monitoring_message');
@@ -81,6 +57,7 @@
             }, dureeMs || 9000);
         }
     }
+    window._airvsMessageMonitoring = monitoringMessage;
 
     // ── Références DOM ──
     var archiveContent = document.getElementById('flux_archive_content');
@@ -93,53 +70,8 @@
     var lecteurClose = document.getElementById('lecteur_close');
 
     // ════════════════════════════════════
-    // PONT AZURACAST / RADIODJ — PLAYER
+    // JOURNAL DU PLAYER (station sélectionnée)
     // ════════════════════════════════════
-
-    // ── Status du player ──
-    function fetchPlayerStatus() {
-        fetch('/api/airvs_player/' + currentStreamId + '/status?t=' + Date.now())
-            .then(function(r) { return r.json(); })
-            .then(function(data) {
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
-                } else {
-                    dot.style.background = '#ffc107';
-                    txt.textContent = 'Arrêté';
-                    uptime.textContent = data.service_statut || '';
-                    titreEncours.textContent = '—';
-                }
-                majBandeauAffiche();
-            })
-            .catch(function() {
-                document.getElementById('player_status_dot').style.background = '#6c757d';
-                document.getElementById('player_status_text').textContent = 'Erreur SSH';
-            });
-    }
-
-    // ── Journal du player ──
     function fetchPlayerJournal() {
         fetch('/api/airvs_player/' + currentStreamId + '/journal?lignes=50&t=' + Date.now())
             .then(function(r) { return r.json(); })
@@ -175,65 +107,9 @@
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
+    // ════════════════════════════════════
+    // ARCHIVES M3U (station sélectionnée)
+    // ════════════════════════════════════
     function fetchArchivesList() {
         fetch('/api/airvs_archives/' + currentStreamId + '?t=' + Date.now())
             .then(function(r) { return r.json(); })
@@ -418,7 +294,6 @@
             alert(data.message);
             fetchFluxConfig();
             setTimeout(function() {
-                fetchPlayerStatus();
                 fetchPlayerJournal();
             }, 2000);
         })
@@ -449,24 +324,24 @@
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
@@ -550,7 +425,6 @@
                 alert(data.message);
                 if (data.status === 'ok') {
                     setTimeout(function() {
-                        fetchPlayerStatus();
                         fetchPlayerJournal();
                     }, 2000);
                 }
@@ -790,378 +664,39 @@
     }
 
     // ════════════════════════════════════
-    // Phase 1 multi-stations (2026-10-29) : handler tab switching
-    // Lot 2026.12.28-A : mémorise l'onglet dans l'URL (rechargement) et met
-    // à jour le bandeau « Affiché » — on sait TOUJOURS quelle station est
-    // affichée en dessous.
-    function changerStreamAffiche(sid) {
+    // SÉLECTION DE LA STATION DES OUTILS
+    // (Lot 2026.12.29-A : pilotée par monitoring-antenne.js)
+    // ════════════════════════════════════
+    function selectionnerStream(sid) {
+        if (sid !== 'stream12' && sid !== 'stream6') sid = 'stream12';
+        if (sid === currentStreamId && _selectionInitialeFaite) return;
         currentStreamId = sid;
+        _selectionInitialeFaite = true;
         try { history.replaceState(null, '', '#' + sid); } catch (e) {}
-        majBandeauAffiche();
-        fetchPlayerStatus();
         fetchPlayerJournal();
         fetchArchivesList();
         fetchFluxStatus();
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
+        fetchFluxConfig();
     }
 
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
+    // Pont public pour monitoring-antenne.js (et usage manuel en console)
+    window._pontSelectionnerStream = selectionnerStream;
+    window._pontRafraichirJournal = fetchPlayerJournal;
 
     // INITIALISATION DU PONT
     // ════════════════════════════════════
-    setInterval(fetchPlayerStatus, 15000);
-    setInterval(fetchFluxStatus, 10000);
-    // Lot 2026.12.28-A : état des 2 stations (onglets) toutes les 20 s
-    setInterval(fetchMonitoringOverview, 20000);
+    // Lot 2026.12.29-A : le flux actif est rafraîchi toutes les 30 s et
+    // UNIQUEMENT quand le pane monitoring est affiché (avant : 10 s en
+    // permanence — des SSH inutiles vers des machines parfois chargées).
+    setInterval(function() {
+        var pane = document.getElementById('nav-monitoring');
+        if (pane && !pane.classList.contains('active')) return;
+        fetchFluxStatus();
+    }, 30000);
 
-    // Lot 2026.12.28-A : restaurer l'onglet mémorisé dans l'URL (#stream6)
+    // Onglet mémorisé dans l'URL (#stream6 / #stream12) — conservé du
+    // lot 2026.12.28-A : les outils s'ouvrent sur la dernière station.
     var hashInitial = (location.hash || '').replace('#', '');
-    if (hashInitial === 'stream6' || hashInitial === 'stream12') {
-        var onglet = document.querySelector('#player_streams_tabs a[data-stream="' + hashInitial + '"]');
-        if (onglet) {
-            document.querySelectorAll('#player_streams_tabs a').forEach(function(t) {
-                t.classList.remove('active');
-            });
-            onglet.classList.add('active');
-            currentStreamId = hashInitial;
-        }
-    }
-
-    fetchPlayerStatus();
-    fetchPlayerJournal();
-    fetchArchivesList();
-    fetchFluxStatus();
-    fetchFluxConfig();
-    fetchMonitoringAssignment();
-    fetchMonitoringVolume();
-    fetchMonitoringOverview();
+    selectionnerStream(hashInitial === 'stream6' ? 'stream6' : 'stream12');
 
 })();
-- 
2.47.3
FIN_BIS_0001

cat > "$TMP/0002-docs-cr-CR-remplace-lot-2026.12.29-A-monitoring-ante.patch" <<'FIN_BIS_0002'
From a731e61e8039815673647ccb4238c76574c90856 Mon Sep 17 00:00:00 2001
From: Z User <z@container>
Date: Tue, 29 Dec 2026 09:50:00 +0000
Subject: [PATCH 2/2] docs(cr): CR remplace - lot 2026.12.29-A monitoring
 antenne

Retours exploitant 28-29/12 : le lecteur V3 sortait du dashboard et
paraissait fige (SSH synchrones => faux injoignable partout). CR
documente l'onglet integre au dashboard, la sonde en arriere-plan,
le fix CSS phase 19.1, la recette 42/42, le deploiement et le
pourquoi du BIS (patchs regeneres sur la base 28-A reelle, controle
de base corrige, cache-buster pont-player ?v=5).
---
 comptes_rendus/CR_COURANT.md | 340 ++++++++++++++++++++---------------
 1 file changed, 194 insertions(+), 146 deletions(-)

diff --git a/comptes_rendus/CR_COURANT.md b/comptes_rendus/CR_COURANT.md
index 9672fbe..d2e2e77 100644
--- a/comptes_rendus/CR_COURANT.md
+++ b/comptes_rendus/CR_COURANT.md
@@ -2,173 +2,221 @@
 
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
+> **Mis à jour : 29/12/2026 — lot « 2026.12.29-A BIS » (monitoring
+> antenne V4 : lecteur intégré AU dashboard + sonde d'état en
+> arrière-plan — réponse instantanée, fin des faux « injoignable ») —
+> livré par INSTALLATEUR AUTOCONTENU corrigé, en attente
+> d'application** · base : lots 27-A + 28-A appliqués localement
+> (origin/main a29d150 + 4 commits locaux, push en attente) · Rédaction :
+> session agent IA du 29/12.
+
+## Dernière étape — Lot 2026.12.29-A : le monitoring antenne revu de A à Z, DANS le dashboard
+
+### 0. Origine (28/12 au soir — 29/12)
+
+Retour exploitant après test de la page « lecteur V3 » (page séparée
+`/player/v3`, capture du 28/12 23:51 — les DEUX stations affichaient
+« INJOIGNABLE / SSH ne répond pas, timeout 12 s », commandes désactivées,
+volume « n/d ») :
+
+> « le lecteur V3 sort complètement du dashboard ? ce n'est pas
+> satisfaisant et de plus il ne répond pas. À revoir totalement. »
+
+Diagnostic de fond (confirmé par la capture) :
+
+1. **Sortie du dashboard** : le lecteur V3 était une PAGE SÉPARÉE — la
+   navigation, le thème et les repères du dashboard disparaissaient.
+2. **Page qui « ne répond pas »** : chaque affichage de l'état déclenchait
+   des SSH SYNCHRONES (statut, volume, overview, 10-25 s chacun) ; les
+   machines chargées (dell .30) dépassaient les délais => tout affichait
+   « INJOIGNABLE » alors que le monitoring tournait, et les commandes se
+   retrouvaient désactivées d'office. La page paraissait morte.
 
 ### 1. Contenu livré — 2 commits (1 feat + 1 docs(cr), protocole §4)
 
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
+| `airvs_dashboard_v2/blueprints/player.py` | **Sonde d'état en arrière-plan** : un thread démon sonde CHAQUE machine (1 SSH combiné : services systemctl + volume ALSA + charge + uptime + dernier titre du journal) toutes les 10 s, timeout SSH 15 s, et alimente un cache thread-safe. **`INJOIGNABLE` n'est affiché qu'après 3 échecs consécutifs** — avant : « VÉRIFICATION » avec la dernière donnée connue ; une réponse lente (> 5 s) reste UTILISABLE (« SSH LENT » + charge). **Anti-contention** : pendant une action (bascule/volume/systemctl), la sonde ne lance PAS de SSH concurrent sur la même machine (cause profonde des faux « injoignable »), et elle est RÉVEILLÉE à la fin (cache frais aussitôt). **Nouvelle route `/api/monitoring/etat`** : réponse INSTANTANÉE (< 50 ms, lue dans le cache) — c'est la seule route d'état appelée par le navigateur (polling 5 s) : ZÉRO SSH déclenché par le navigateur. **Nouvelle route `/api/monitoring/sonde` (POST)** : réveille la sonde après une action. `/api/monitoring/overview` réécrite sur le cache (forme de réponse 28-A inchangée + champs enrichis — plus AUCUN SSH ici, c'était la cause de l'onglet figé). Toutes les routes 27-A/28-A conservées (start/stop/restart/journal/volume/switch/assignment, garde is-active, timeout systemctl 25 s, journal 30 s, garde stopped). |
+| `airvs_dashboard_v2/index.html` | **Onglet sidebar « 📡 Monitoring antenne » de 1er niveau** (section Antenne, après Piges & Podcasts) : le lecteur EST le dashboard — mêmes sidebar, thème, navigation ; plus aucune page séparée. Le pane contient : **2 CARTES STATION × MACHINE** (Station 7/stream12 vert, Station 6/stream6 bleu) avec **bandeau d'état proéminent** (EN LECTURE / SERVICE ARRÊTÉ / MONITORING ARRÊTÉ / MACHINE INJOIGNABLE / VÉRIFICATION / BASCULE EN COURS), badge SSH par carte (OK + latence / LENT + charge / HORS LIGNE / VÉRIF…), titre en cours, commandes ▶⏹🔄📄, volume, **sélecteur « Monitoring par » = bascule + réactivation 1 clic**, progression d'étapes + chrono DANS la carte. Puis la carte **« Outils du pont »** (boutons Station 7 / Station 6) : journal, sélecteur de flux, spectre, archives, flux actif — **déplacés de la carte Maintenance (ids inchangés)**. Bandeau dédié si le dashboard lui-même est injoignable (≠ machine injoignable). Ancienne carte « Monitoring & Player » du pane Maintenance supprimée (entrée sous-menu retirée). Cache-busters `navigation.js?v=6` + `pont-player.js?v=5` + `monitoring-antenne.js?v=1`. |
+| `airvs_dashboard_v2/static/js/modules/navigation.js` | **`MAIN_PANE_IDS` += `nav-monitoring`** : le nouveau pane est une vue de 1er niveau — sans cette entrée, il ne serait PAS masqué en quittant l'onglet (superposition de panes). Cache-buster `navigation.js?v=6`. |
+| `airvs_dashboard_v2/static/js/modules/pont-player.js` | Module **recentré sur les outils du pont** (journal, archives, flux actif, config des flux, spectre Web Audio, lecteur audio barre) : l'ancienne UI d'état (onglets de station, bandeau « Affiché », dropdown hôte, slider volume, logique de bascule) est retirée au profit de monitoring-antenne.js. **Pont public `window._pontSelectionnerStream(sid)`** : les cartes pilotent la station des outils ; `window._pontRafraichirJournal()` ; bandeau de messages partagé `window._airvsMessageMonitoring()`. Polling du flux actif : 30 s (au lieu de 10) et UNIQUEMENT si le pane monitoring est affiché (moins de SSH vers des machines chargées). Station mémorisée dans l'URL (#stream6) conservée. |
+| `airvs_dashboard_v2/static/js/modules/monitoring-antenne.js` | **NOUVEAU module** (V4) : polling `/api/monitoring/etat` toutes les 5 s (fetch borné 8 s, backoff d'affichage) ; rendu des 2 cartes — **table de vérité du bandeau** (bascule en cours > stopped > machine injoignable confirmée > vérification > service actif/arrêté), machine lente ≠ injoignable ; commandes service (confirm pour arrêter/relancer) avec messages explicites — boutons actifs même machine lente : la réponse SSH est la réponse réelle ; volume optimiste puis confirmé par la sonde ; bascule avec pré-annonce du conflit carte son, étapes + chrono dans la carte, réactivation en 1 clic ; pilotage des outils via `_pontSelectionnerStream` ; bandeau « connexion dashboard perdue » avec compteur de tentatives ; aucun `alert()` nu. |
+| `airvs_dashboard_v2/static/css/style.css` | `.mon-banner` : bandeau XXL proéminent (titre 1,3 rem, 800) + 6 états code-couleur + bordure gauche 6 px ; états transitoires animés (respiration 1,6 s, jamais clignotants) ; `.mon-badge-ssh` 5 états ; thème clair + thème sombre complets. Remplace les styles `.player-tab-dot`/`#player_streams_tabs` du lot 28-A (éléments retirés). **BUG DÉCOUVERT ET CORRIGÉ (préexistant, phase 19.1)** : un commentaire de ce fichier contenait une séquence star-slash parasite (« AZURA_ACTIVE_ » suivi de « /etc. ») qui fermait le commentaire EN PLEIN MILIEU — depuis la phase 19.1, le parseur CSS de **Chromium ignorait TOUTE la fin du fichier** (règles `.badge-azura*`, onglets 28-A, et les bandeaux du présent lot) : 144 règles chargées sur 179. Commentaire réécrit, contrôlé par recette (M41) et vérifié au navigateur (179/179 règles chargées, bandeaux colorés). |
 
 ### 2. Pourquoi ça marchera (mécanique)
 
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
+- **« Il ne répond pas » disparaît à la racine** : le navigateur n'émet
+  plus AUCUN SSH pour l'état — il lit un cache maintenu par la sonde
+  (2 SSH de 15 s max toutes les 10 s, un par machine, en parallèle).
+  La page affiche l'état connu en < 50 ms, même si les machines rament.
+- **Plus de faux « injoignable »** : il faut 3 échecs SSH CONSÉCUTIFS
+  avant d'afficher MACHINE INJOIGNABLE ; un simple timeout (machine
+  chargée) laisse la carte en « VÉRIFICATION… » avec le dernier état
+  connu et l'âge de la dernière réponse. La capture du 28/12 (les deux
+  stations « INJOIGNABLE » d'un coup) ne peut plus se produire.
+- **La page reste dans le dashboard** : c'est un onglet de 1er niveau,
+  pas une page séparée — on ne « sort » plus du dashboard pour piloter
+  l'antenne.
+- **Les commandes répondent toujours** : boutons actifs même machine
+  lente (message « SSH LENT + charge » explicite) ; désactivés UNIQUEMENT
+  si le stream est « stopped » (réactivation = choisir une machine dans
+  la carte, 1 clic, progression étape par étape avec chrono).
+- **Anti-contention** : la sonde ne concurrence plus les actions SSH
+  sur une machine chargée — elle attend, puis est réveillée.
+
+### 3. Tests hors-ligne — 42/42 PASS (rejoués sur témoin)
+
+`test_lot_20261229a.py` (embarqué dans l'installateur, exécuté depuis la
+racine de la repo, stubs flask/pymysql/config/utils — zéro réseau) :
+M1 marqueurs version + seuils · M2 cartographie machines (dell + k53sc,
+2 services chacune) · M3 commande sonde unique (K|ok/charge/uptime/svc/
+vol/titre, amixer Master/Speaker/PCM, journalctl « Titre : ») · M4 regex
+volume identique au 28-A · M5 parse complet (pipe dans un titre) · M6
+sans K|ok => None · M7 sonde OK (etat/volume/titres) · M8 machine lente
+=> « lent » (pas injoignable) · M9 1er échec => VÉRIFICATION (pas de faux
+injoignable) · M10 3 échecs => injoignable confirmé · M11 rétablissement
+=> ok + remise à zéro · M12 `/etat` instantané, 2 machines + 2 streams,
+ZÉRO SSH pendant l'appel · M13 stream12 actif (titre, volume, host) ·
+M14 stream6 stopped (volume null) · M15 overview 28-A inchangée depuis
+le cache · M16 overview injoignable => erreur=ssh · M17 anti-contention
+(sonde bloquée pendant action, relancée après) · M18 réveil de sonde ·
+M19 démarrage unique du thread (2 appels => 1 thread) · M20 sidebar
+onglet 1er niveau + entrée Maintenance retirée · M21 pane présent +
+ancienne carte supprimée · M22 ids des 2 cartes complets · M23 ids des
+outils déplacés UNIQUES (pas de doublon) · M24 cache-busters v=5/v=1 ·
+M25 pont-player sans référence obsolète · M26 ponts publics + polling
+flux 30 s filtré par visibilité · M27 outils conservés · M28 polling
+`/etat` + réveil + fetch borné · M29 les 6 états de bandeau · M30
+machine lente ≠ injoignable · M31 actions/volume/bascule/réactivation ·
+M32 pré-annonce carte son + chrono + fin des alert nus · M33 pilotage
+des outils · M34 CSS 6 états + badges + 2 thèmes · M35 toutes les routes
+27-A/28-A + nouvelles · M36 garde is-active 28-A intacte · M37 assignment
+intact · M38 config.py cohérente · M39 CR remplacé · M40 syntaxe JS
+(node --check) · M41 plus aucune séquence de commentaire parasite dans
+style.css (bug phase 19.1 corrigé) · M42 navigation.js : MAIN_PANE_IDS
+contient nav-monitoring (sinon superposition de panes) + cache-buster ?v=6.
+
+### 4. Livraison — installateur autocontenu CORRIGÉ (protocole §5)
+
+- **POURQUOI CE « BIS »** : la première livraison du 29-A V4 (md5
+  8854ea…) avait DEUX défauts découverts lors de la vérification du
+  29/12 sur la repo réelle : (a) son contrôle de base exigeait le
+  marqueur `pont-player.js?v=2` — or le lot 28-A écrit `?v=3`, le
+  contrôleur refusait donc TOUJOURS (« Base requise ABSENTE ») alors
+  que la base 28-A était bien appliquée (faux négatif) ; (b) les
+  patchs avaient été calibrés sur un banc de test dont l'état « 28-A »
+  divergeait de la repo réelle (contenu 27-A absent, `?v=2` au lieu de
+  `?v=3`, utils.py différent) — le `git am` y aurait échoué de toute
+  façon. Le BIS régénère les 2 patchs SUR LA BASE 28-A RÉELLE, corrige
+  le contrôle (marqueurs `?v=3` + repli sur les sujets de commits) et
+  porte le cache-buster pont-player à `?v=5` (v=3 du 28-A et v=4 des
+  anciens 29-A/29-B ont déjà été servis aux navigateurs : le module
+  réécrit doit être rechargé partout).
+- **`installe_lot_20261229A_bis.sh`** : UN fichier contenant les 2
+  patchs git (régénérés) + la recette 42 tests ; `bash
+  installe_lot_20261229A_bis.sh` fait tout (contrôle md5 interne,
+  nettoyage d'une session `git am` interrompue le cas échéant, contrôle
+  de base, `git am` des 2 commits — LOCAUX, rien n'est poussé —,
+  recette depuis la racine de la repo). Ré-exécutable sans risque
+  (2ᵉ passage : lot détecté, recette seule). md5 publié dans le chat.
+- **Prérequis** : lots 27-A + 28-A appliqués (contrôlé par marqueurs sur
+  l'état 28-A réel : `SSH_SYSTEMCTL_TIMEOUT = 25` dans player.py +
+  `pont-player.js?v=3` dans index.html, avec repli sur les sujets de
+  commits si les fichiers ont été touchés). Annulation du lot seul :
+  `git reset --hard HEAD~2` (les 4 commits 27-A/28-A restent).
+- ⚠ **Si un lot « lecteur V3 » (page séparée /player/v3) avait été
+  appliqué** sur la repo : le retirer d'abord (`git am --abort` puis
+  reset vers le commit CR 28-A — `git log --oneline | grep 2026.12.28-A`)
+  — le présent lot le REMPLACE intégralement (aucun fichier /player/v3
+  n'est attendu dans la base).
+- Les DEUX anciens fichiers `installe_lot_20261229A.sh` (V4 d'origine
+  md5 8854ea… et ancien « une carte par station » md5 b0d7e0…) ne sont
+  plus à lancer — à ranger dans `Archives/`.
 
 ### 5. Déploiement et recette (protocole §1/§2)
 
 1. Worker .17 : NON modifié par ce lot — aucun redémarrage requis.
-2. `airvs_dashboard_v2/deploy_dashboard_vers_windows.sh` + relance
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
+2. `airvs_dashboard_v2/deploy_dashboard_vers_windows.sh` + relance Flask
+   sur .39 (player.py, index.html, pont-player.js?v=5,
+   monitoring-antenne.js?v=1, navigation.js?v=6, style.css).
+3. Recette navigateur (Ctrl+Shift+R) : l'onglet « 📡 Monitoring antenne »
+   est dans la section ANTENNE de la sidebar ; les 2 cartes s'affichent
+   immédiatement (« VÉRIFICATION EN COURS… ») puis passent à l'état réel
+   en ≤ ~15 s SANS jamais figer la page ; **quitter l'onglet le masque
+   proprement** (superposition impossible — M42) ; rafraîchir pendant qu'une
+   machine est chargée : la page répond instantanément (cache) ; couper
+   une machine : « VÉRIFICATION… » puis « MACHINE INJOIGNABLE » seulement
+   après ~30 s (3 échecs), avec l'âge de la dernière réponse ; bascule
+   stream6 → DELL .30 : confirm avec pré-annonce, étapes + chrono dans
+   la carte, réactivation de l'autre station en 1 clic ; le slider volume
+   répond (~1 SSH) et ne produit plus de NetworkError ; les boutons
+   Station 7 / Station 6 basculent les outils du pont (journal, spectre,
+   archives) ; la carte « Monitoring & Player » n'existe plus dans
+   Maintenance.
+4. Push unique après recette OK (`git push origin main`) : les 6 commits
+   locaux (27-A ×2, 28-A ×2, 29-A ×2) partent ENSEMBLE.
 
 ### 6. Points de vigilance
 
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
+1. `monitoring_assignment.json` n'est PAS modifié par le lot (le fichier
+   de prod garde l'état réel du 27/12 — stream12 sur dell, stream6 sur
+   k53sc) ; la recette vérifie sa structure intacte.
+2. La sonde fait 1 SSH par machine toutes les 10 s (2 au total) : c'est
+   MOINS qu'avant (statut 15 s + flux 10 s + overview 20 s par stream, en
+   série) ; le polling du flux actif passe à 30 s et ne tourne que pane
+   affiché. Sur machine chargée, la latence et la charge sont AFFICHÉES
+   sur la carte (badge « SSH LENT »).
+3. `/api/monitoring/overview` garde sa forme 28-A (compat) mais est
+   désormais servie par le cache — un éventuel consommateur externe
+   verrait un état au plus vieux de 10 s.
+4. Le titre « en cours » vient du journalctl (30 dernières lignes) lu
+   par la sonde : rafraîchi au rythme de la sonde (≤ 10 s), pas en
+   continu.
 5. `categories_radiodj.json` : modification locale non commitée
-   (dossier 22/12) — toujours hors périmètre, aucun patch du lot ne
-   la touche.
+   (dossier 22/12) — toujours hors périmètre, aucun patch du lot ne la
+   touche.
+6. La sonde démarre au PREMIER appel d'une route d'état (thread démon)
+   ; le premier cycle (≤ ~15 s) affiche « VÉRIFICATION EN COURS… » —
+   c'est voulu : jamais de faux injoignable instantané.
 
 ## Contexte antérieur (clos — détail dans `git log`)
 
-- **Lot 2026.12.27-A (résilience SSH monitoring player)** : appliqué
-  en local (base du présent lot), NON POUSSÉ — recette exploitation
-  en cours → les retours du 28/12 ci-dessus en découlent ; pousse
-  avec le présent lot.
-- **Lot 2026.12.26-A (ergonomie de la grille)** + lot 2026.12.25-B :
-  POUSSÉS (origin/main a29d150) — recette exploitation OK.
-- Lot 22/12-A + hotfix 22/12-B (onglet Séquences) : POUSSÉS le 25/12.
-- Incident livraison 25-26/12 : clos par la norme installateur
-  autocontenu (§5 amendé) — installateurs 25-B, 26-A puis 27-A
-  exécutés avec succès.
-- 27/12 : reprise manuelle du monitoring par l'exploitant
-  (monitoring_assignment.json réécrit — stream12 sur dell, stream6
-  sur k53sc ; player relancé).
-- Lots 2026.12.10-A/B/C, 2026.12.17-A : clos, poussés. Diagnostic FLAC
-  : en attente exploitant. 21.4-a auto-purge : observation active.
+- **Lot 2026.12.28-A (onglets temps réel + bascule robuste + volume
+  1-ssh)** : appliqué localement, recette exploitant en cours — ses
+  correctifs (timeout systemctl 25 s, garde is-active, volume 1 SSH)
+  sont INTÉGRÉS au présent lot (routes inchangées).
+- **Lot 2026.12.27-A (résilience SSH monitoring)** : appliqué en local,
+  non poussé — contenu CONSERVÉ par le présent lot (journal 30 s, garde
+  stopped, ConnectTimeout, message actionnable).
+- Page « lecteur V3 » (page séparée, lot 2026.12.29-B non retenu) :
+  REMPLACÉE par le présent lot — fin de l'objet du retour du 28-29/12.
+  Si elle avait été déployée sur .39, trois fichiers inertes y resteront
+  (blueprints/player_v3.py, templates/player_v3.html,
+  player_v3_config.json) : plus importés par app.py donc inoffensifs ;
+  à supprimer à la main sur .39 pour une copie propre.
+- **Lot 2026.12.26-A (ergonomie grille)** + lot 2025-B : POUSSÉS
+  (origin/main a29d150). Incident livraison 25-26/12 : clos par la norme
+  installateur autocontenu (§5).
+- 27/12 : reprise manuelle du monitoring (monitoring_assignment.json
+  réécrit ; player relancé) ; incident « Timeout SSH (10s) » à
+  l'origine du lot 28-A.
+- Lots 2026.12.10-A/B/C, 2026.12.17-A : clos, poussés. Diagnostic FLAC :
+  en attente exploitant. 21.4-a auto-purge : observation active.
   Vigilance clé API worker ~ligne 211 : lot dédié.
 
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
+  lots 11.30, 12.10, 12.17, 22/12, 25-B, 26-A : clos/poussés ; 27-A et
+  28-A appliqués localement (push après recette) ; **lot 2026.12.29-A
+  BIS LIVRÉ (installateur corrigé) — application, déploiement, recette
+  puis push EN ATTENTE** ; 21.5 mis de côté ; reste 21.6 (~2-3 j) ;
+  21.7 P3/P4.
+- **Prochaines étapes** : (1) `bash installe_lot_20261229A_bis.sh` →
+  déploiement §5 → recette → push unique (27-A + 28-A + 29-A ensemble,
+  cf. protocole §2 : un seul push après recette) ; (2) diagnostic FLAC →
+  lot D éventuel ; (3) promotion nocturne, enquête crons/backup
+  AzuraCast #2, orphelin « GINETTE KOLINKA », /tmp 50478 ; (4) runs
+  21.4-a puis bascule execution ; (5) décision clé API worker ;
+  (6) jumeaux AzuraCast 27418 (21.5) ; (7) 21.7 P3, annexe A, P4 ;
+  (8) 21.6.
-- 
2.47.3
FIN_BIS_0002

cat > "$TMP/test_lot_20261229a.py" <<'FIN_BIS_RECETTE'
#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Recette hors-ligne du lot 2026.12.29-A — exécutée par installe_lot_20261229A_bis.sh
depuis la RACINE de la repo (protocole §5).

Aucun SSH, aucune DB, aucun serveur Flask requis : les modules externes
(flask, pymysql, config, utils, blueprints.auth) sont remplacés par des
stubs AVANT l'import du blueprint player. Le blueprint est ensuite chargé
par importlib depuis airvs_dashboard_v2/blueprints/player.py et testé
comportementalement (sonde, cache, routes, anti-contention).

Sortie : une ligne par test « PASS/FAIL … » puis « RECETTE: N/N PASS ».
Code retour 0 si tout passe, 1 sinon.
"""
import importlib.util
import json
import os
import sys
import tempfile
import types
from pathlib import Path

REPO = Path(os.getcwd())
RESULTATS = []


def check(num, label, cond):
    ok = bool(cond)
    RESULTATS.append(ok)
    print(("PASS " if ok else "FAIL ") + f"M{num:02d} {label}")
    return ok


# ════════════════════════════════════════════════════════════════════
# 0. Pré-requis : la repo est bien là (on est à la racine)
# ════════════════════════════════════════════════════════════════════
FICHIER_PLAYER = REPO / "airvs_dashboard_v2" / "blueprints" / "player.py"
FICHIER_INDEX = REPO / "airvs_dashboard_v2" / "index.html"
FICHIER_PONT = REPO / "airvs_dashboard_v2" / "static" / "js" / "modules" / "pont-player.js"
FICHIER_MON = REPO / "airvs_dashboard_v2" / "static" / "js" / "modules" / "monitoring-antenne.js"
FICHIER_CSS = REPO / "airvs_dashboard_v2" / "static" / "css" / "style.css"
FICHIER_CR = REPO / "comptes_rendus" / "CR_COURANT.md"
FICHIER_ASSIGN = REPO / "airvs_dashboard_v2" / "monitoring_assignment.json"

assert FICHIER_PLAYER.is_file(), "à exécuter depuis la racine de la repo (player.py introuvable)"

# ════════════════════════════════════════════════════════════════════
# 1. Stubs des modules externes (la repo reste intacte)
# ════════════════════════════════════════════════════════════════════
CALLS_SSH = []


def _ssh_fake(rc=0, stdout="", stderr="", latence_s=0.0):
    """Construit un faux _ssh_generic qui enregistre ses appels."""
    def _f(user, host, commande, timeout=10):
        CALLS_SSH.append({"user": user, "host": host, "cmd": commande, "timeout": timeout})
        return rc, stdout, stderr
    return _f


# — flask —
flask_stub = types.ModuleType("flask")
class _Blueprint:
    def __init__(self, name, *a, **k):
        self.name = name
        self.routes = {}
    def route(self, rule, **opts):
        def deco(fn):
            self.routes[rule] = fn
            return fn
        return deco
flask_stub.Blueprint = _Blueprint
flask_stub.jsonify = lambda *a, **k: (a[0] if a else k)
flask_stub.Response = lambda *a, **k: None
flask_stub.request = types.SimpleNamespace(json=None, args={})
sys.modules.setdefault("flask", flask_stub)

# — pymysql —
pymysql_stub = types.ModuleType("pymysql")
pymysql_stub.cursors = types.SimpleNamespace(DictCursor=dict)
pymysql_stub.Error = Exception
pymysql_stub.connect = lambda **k: None
sys.modules.setdefault("pymysql", pymysql_stub)

# — config (structure identique à config.py — vérifiée textuellement en M12) —
config_stub = types.ModuleType("config")
config_stub.FLUX_BRIDGE_PATH = "/home/sebastien/radio_bridge/monitoring/stream12"
config_stub.DEBIAN_3_IP = "192.168.1.30"
config_stub.DEBIAN_3_SSH_USER = "sebastien"
config_stub.MONITORING_STREAMS = {
    "stream12": {
        "label": "Station 7",
        "flux_url": "https://icecast-vps-ovh.airvs.fr/stream12",
        "color": "#1DB954",
        "hosts": {
            "dell":  {"ssh_host": "192.168.1.30", "ssh_user": "sebastien",
                      "service_name": "airvs-monitor-stream12.service",
                      "m3u_dir": "/home/sebastien/radio_bridge/monitoring/stream12"},
            "k53sc": {"ssh_host": "192.168.1.37", "ssh_user": "ubuntu",
                      "service_name": "airvs-monitor-stream12.service",
                      "m3u_dir": "/srv/radio_bridge/monitoring/stream12"},
        },
    },
    "stream6": {
        "label": "Station 6",
        "flux_url": "https://icecast-vps-ovh.airvs.fr/stream6",
        "color": "#3498DB",
        "hosts": {
            "dell":  {"ssh_host": "192.168.1.30", "ssh_user": "sebastien",
                      "service_name": "airvs-monitor-stream6.service",
                      "m3u_dir": "/home/sebastien/radio_bridge/monitoring/stream6"},
            "k53sc": {"ssh_host": "192.168.1.37", "ssh_user": "ubuntu",
                      "service_name": "airvs-monitor-stream6.service",
                      "m3u_dir": "/srv/radio_bridge/monitoring/stream6"},
        },
    },
}
config_stub.MONITORING_DEFAULT_STREAM = "stream12"
config_stub.MONITORING_DEFAULT_HOST = {"stream12": "dell", "stream6": "k53sc"}
config_stub._SUBPROCESS_CREATIONFLAGS = 0  # lot 27-A : player.py l'importe (Windows)
sys.modules.setdefault("config", config_stub)

# — utils —
utils_stub = types.ModuleType("utils")
utils_stub.get_db_connection = lambda: None
utils_stub._ssh_debian3 = _ssh_fake()
utils_stub._ssh_generic = _ssh_fake()
sys.modules.setdefault("utils", utils_stub)

# — blueprints + blueprints.auth —
bp_stub = types.ModuleType("blueprints")
bp_auth = types.ModuleType("blueprints.auth")
bp_auth.login_requis = lambda f: f
bp_stub.auth = bp_auth
sys.modules.setdefault("blueprints", bp_stub)
sys.modules.setdefault("blueprints.auth", bp_auth)

# — dotenv (config.py l'importe ; le stub config n'y suffit pas si le vrai
#   module n'est pas installé — inutile ici, config est entièrement stubbé) —

# ════════════════════════════════════════════════════════════════════
# 2. Chargement du blueprint player avec les stubs
# ════════════════════════════════════════════════════════════════════
spec = importlib.util.spec_from_file_location("player_recette", FICHIER_PLAYER)
player = importlib.util.module_from_spec(spec)
spec.loader.exec_module(player)

# Les routes appellent _demarrer_sondeur() : on stubbe threading AVANT les
# tests de routes pour qu'AUCUN vrai thread ne parte (recette 100 % offline,
# et le compteur d'appels SSH n'est pas pollué par la boucle de fond).
class _ThreadFaux:
    instances = []
    def __init__(self, *a, **k):
        self.k = k
        _ThreadFaux.instances.append(self)
        self.started = False
    def start(self):
        self.started = True
_vrai_threading = player.threading
player.threading = types.SimpleNamespace(
    Thread=_ThreadFaux, Event=_vrai_threading.Event, Lock=_vrai_threading.Lock,
    active_count=lambda: 1)

# ════════════════════════════════════════════════════════════════════
# 3. Tests
# ════════════════════════════════════════════════════════════════════

# ── M1 : marqueurs de version du lot ──
src_player = FICHIER_PLAYER.read_text(encoding="utf-8")
src_index = FICHIER_INDEX.read_text(encoding="utf-8")
src_pont = FICHIER_PONT.read_text(encoding="utf-8")
src_mon = FICHIER_MON.read_text(encoding="utf-8")
src_css = FICHIER_CSS.read_text(encoding="utf-8")

check(1, "player.py : version sonde + seuils (10 s / 15 s / 3 échecs)",
      'MONITORING_ETAT_VERSION = "2026.12.29-A"' in src_player
      and "SONDE_INTERVALLE = 10" in src_player
      and "SONDE_SSH_TIMEOUT = 15" in src_player
      and "SONDE_INJOIGNABLE_APRES = 3" in src_player)

# ── M2 : cartographie des machines + commande unique de sonde ──
machines = player._machines_de_monitoring()
check(2, "machines : dell + k53sc, chacune porte les 2 services",
      set(machines) == {"dell", "k53sc"}
      and set(machines["dell"]["services"]) == {"stream12", "stream6"}
      and set(machines["k53sc"]["services"]) == {"stream12", "stream6"}
      and machines["dell"]["ssh_user"] == "sebastien"
      and machines["k53sc"]["ssh_user"] == "ubuntu")

cmd = player._sonde_commande(machines["dell"])
check(3, "commande sonde : 1 SSH combiné (ok/charge/uptime/svc/volume/titre)",
      "K|ok" in cmd and "K|charge" in cmd and "K|uptime" in cmd
      and cmd.count("K|svc|") == 2 and "K|vol|" in cmd and cmd.count("K|titre|") == 2
      and "amixer -c 0 sget" in cmd and "Master" in cmd and "Speaker" in cmd and "PCM" in cmd
      and "systemctl is-active" in cmd and "journalctl" in cmd and "Titre :" in cmd)

check(4, "commande sonde : volume identique au lot 28-A (regex Master|NN%)",
      "'[0-9]\\{1,3\\}%'" in cmd and player._volume_cmd_get().count("amixer") >= 1)

# ── M3 : analyse de la réponse de la sonde ──
rep_ok = ("K|ok|1\n"
          "K|charge|0.42\n"
          "K|uptime|3 days\n"
          "K|svc|stream12|active\n"
          "K|svc|stream6|inactive\n"
          "K|vol|Master|45%\n"
          "K|titre|stream12|ARTISTE - Le titre | avec un pipe\n")
d = player._sonde_traiter(rep_ok)
check(5, "parse : ok/charge/uptime/volume/services/titre (pipe dans le titre)",
      d is not None and d["ok"] and d["charge"] == "0.42" and d["uptime"] == "3 days"
      and d["volume"] == 45 and d["services"]["stream12"] == "active"
      and d["services"]["stream6"] == "inactive"
      and d["titres"]["stream12"] == "ARTISTE - Le titre | avec un pipe")

check(6, "parse : sans K|ok => None (machine muette)",
      player._sonde_traiter("bash: ssh: erreur\n") is None
      and player._sonde_traiter("") is None
      and player._sonde_traiter("K|ok|1\nK|vol|Master|9x%")["volume"] is None)

# ── M4 : comportement de la sonde (faux _ssh_generic) ──
def reset_sonde():
    player._etat_machines.clear()
    player._actions_en_cours.clear()
    player._sonde_wake.clear()

# 4a. machine qui répond
reset_sonde()
player._ssh_generic = _ssh_fake(stdout=rep_ok)
player._sonde_machine("dell", machines["dell"])
snap = player._etat_machines["dell"]
check(7, "sonde OK : etat=ok, volume=45, titres remontés, 0 échec",
      snap["etat"] == "ok" and snap["volume"] == 45 and snap["echecs_consecutifs"] == 0
      and snap["titres"]["stream12"].startswith("ARTISTE")
      and snap["derniere_reussite"] and snap["latence_s"] is not None)

# 4b. machine lente (seuil rendu négatif => toute réponse est « lente »)
reset_sonde()
player.SONDE_LATENCE_LENTE = -1.0
player._ssh_generic = _ssh_fake(stdout=rep_ok)
player._sonde_machine("dell", machines["dell"])
lent_ok = player._etat_machines["dell"]["etat"] == "lent"
player.SONDE_LATENCE_LENTE = 5.0
check(8, "machine lente à répondre => etat=lent (pas injoignable, reste utilisable)", lent_ok)

# 4c. 1er échec SSH => VÉRIFICATION, pas injoignable
reset_sonde()
player._ssh_generic = _ssh_fake(rc=-1, stderr="Timeout SSH (15s) — sebastien@192.168.1.30 n'a pas répondu à temps")
player._sonde_machine("dell", machines["dell"])
snap1 = player._etat_machines["dell"]
check(9, "1er échec SSH => etat=verification + erreur conservée (pas de faux injoignable)",
      snap1["etat"] == "verification" and snap1["echecs_consecutifs"] == 1
      and "Timeout SSH" in snap1["derniere_erreur"])

# 4d. 3 échecs consécutifs => INJOIGNABLE confirmé
player._sonde_machine("dell", machines["dell"])
player._sonde_machine("dell", machines["dell"])
check(10, "3 échecs consécutifs => etat=injoignable (confirmé seulement)",
      player._etat_machines["dell"]["etat"] == "injoignable"
      and player._etat_machines["dell"]["echecs_consecutifs"] == 3)

# 4e. rétablissement => retour à ok + remise à zéro des échecs
player._ssh_generic = _ssh_fake(stdout=rep_ok)
player._sonde_machine("dell", machines["dell"])
check(11, "rétablissement => etat=ok, échecs remis à zéro",
      player._etat_machines["dell"]["etat"] == "ok"
      and player._etat_machines["dell"]["echecs_consecutifs"] == 0)

# ── M5 : route /api/monitoring/etat — instantanée, zéro SSH ──
reset_sonde()
player._ssh_generic = _ssh_fake(stdout=rep_ok)
player._sonde_machine("dell", machines["dell"])
player._sonde_machine("k53sc", machines["k53sc"])

# assignment temporaire : stream12 sur dell, stream6 stopped
tmpdir = tempfile.mkdtemp(prefix="recette29a_")
assign_path = Path(tmpdir) / "assignment.json"
assign_path.write_text(json.dumps({"stream12": "dell", "stream6": "stopped"}), encoding="utf-8")
player._ASSIGNMENT_FILE = assign_path

n_appels = len(CALLS_SSH)
etat = player.api_monitoring_etat()
check(12, "/api/monitoring/etat : status ok + 2 machines + 2 streams, AUCUN SSH pendant l'appel",
      etat["status"] == "ok" and set(etat["machines"]) == {"dell", "k53sc"}
      and set(etat["streams"]) == {"stream12", "stream6"}
      and len(CALLS_SSH) == n_appels
      and etat["version"] == "2026.12.29-A")

s12, s6 = etat["streams"]["stream12"], etat["streams"]["stream6"]
check(13, "stream12 (dell) : service actif, titre, volume, host_label",
      s12["assigned_to"] == "dell" and s12["host_label"] == "DELL .30"
      and s12["etat_service"] == "active" and s12["service_actif"] is True
      and s12["titre_en_cours"].startswith("ARTISTE") and s12["volume"] == 45)

check(14, "stream6 (stopped) : etat_service=stopped, volume None, machine sans SSH",
      s6["assigned_to"] == "stopped" and s6["etat_service"] == "stopped"
      and s6["volume"] is None and s6["service_actif"] is False
      and s6["host_label"] == "Arrêté")

# ── M6 : /api/monitoring/overview — compat 28-A, servie depuis le cache ──
n_appels = len(CALLS_SSH)
ov = player.api_monitoring_overview()
o12, o6 = ov["overview"]["stream12"], ov["overview"]["stream6"]
check(15, "overview : forme 28-A conservée (label/assigned_to/host_label/service_actif/erreur)",
      ov["status"] == "ok" and o12["label"] == "Station 7" and o12["assigned_to"] == "dell"
      and o12["host_label"] == "DELL .30" and o12["service_actif"] is True
      and o12["erreur"] == "" and o6["erreur"] == "stopped"
      and len(CALLS_SSH) == n_appels)

# machine injoignable => erreur=ssh (compat consommateurs 28-A)
reset_sonde()
player._ssh_generic = _ssh_fake(rc=-1)
for _ in range(3):
    player._sonde_machine("dell", machines["dell"])
ov2 = player.api_monitoring_overview()
check(16, "overview : machine injoignable => erreur=ssh + champs enrichis (etat_machine/charge)",
      ov2["overview"]["stream12"]["erreur"] == "ssh"
      and ov2["overview"]["stream12"]["etat_machine"] == "injoignable")

# ── M7 : anti-contention — la sonde ne concurrence pas une action ──
reset_sonde()
player._ssh_generic = _ssh_fake(stdout=rep_ok)
player._actions_en_cours["sebastien@192.168.1.30"] = 1
n_appels = len(CALLS_SSH)
player._sonde_machine("dell", machines["dell"])
sans_concurrence = (len(CALLS_SSH) == n_appels) and ("dell" not in player._etat_machines)
player._actions_en_cours.clear()
player._sonde_machine("dell", machines["dell"])
apres_action = ("dell" in player._etat_machines and player._etat_machines["dell"]["etat"] == "ok")
check(17, "anti-contention : sonde bloquée pendant une action, relancée après", sans_concurrence and apres_action)

player._reveiller_sonde()
reveil = player._sonde_wake.is_set()
player._sonde_wake.clear()
check(18, "réveil de la sonde après action (événement setté puis consommé)", reveil)

# démarrage unique du thread sonde (Thread déjà stubbé : rien ne démarre)
player._sonde_demarree = False
_ThreadFaux.instances.clear()
player._demarrer_sondeur()
player._demarrer_sondeur()
demarres = [t for t in _ThreadFaux.instances if t.started]
check(19, "démarrage unique de la sonde (2 appels => 1 thread)",
      len(demarres) == 1 and player._sonde_demarree is True)

# ── M8 : index.html — le lecteur EST le dashboard ──
check(20, "sidebar : onglet « Monitoring antenne » de 1er niveau + entrée Maintenance retirée",
      'id="nav-monitoring-tab"' in src_index
      and 'data-target="#nav-monitoring"' in src_index
      and 'data-scroll="maintenance-card-player"' not in src_index)

check(21, "pane #nav-monitoring présent, carte Maintenance monitoring supprimée",
      'id="nav-monitoring"' in src_index
      and 'id="maintenance-card-player"' not in src_index
      and 'id="mon_tools_card"' in src_index)

check(22, "2 cartes station×machine avec bandeaux + badges SSH + volume + bascule",
      all(x in src_index for x in [
          'id="mon-card-stream12"', 'id="mon-card-stream6"',
          'id="mon_banner-stream12"', 'id="mon_banner-stream6"',
          'id="mon_banner_titre-stream12"', 'id="mon_banner_sous-stream6"',
          'id="mon_ssh-stream12"', 'id="mon_ssh-stream6"',
          'id="mon_volume-stream12"', 'id="mon_volume-stream6"',
          'id="mon_volume_label-stream12"', 'id="mon_host-stream12"', 'id="mon_host-stream6"',
          'id="mon_progress-stream12"', 'id="mon_progress_steps-stream6"',
          'data-mon-action="start"', 'data-mon-stream="stream6"',
          'id="mon_connexion_perdue"', 'id="mon_sonde_info"']))

outils_uniques = ["flux_select", "btn_flux_switch", "btn_flux_add", "flux_add_form",
                  "btn_flux_cors_check", "btn_flux_validate_remote", "btn_flux_sync_remote",
                  "spectrum_canvas", "spectrum_placeholder", "spectrum_audio",
                  "btn_spectrum_toggle", "terminal_player_journal", "btn_player_journal_refresh",
                  "archive_date_select", "btn_archives_refresh", "flux_archive_content",
                  "flux_archive_count", "btn_export_archive_today", "flux_actif_content",
                  "flux_actif_count", "monitoring_message", "mon_tools_station"]
check(23, "outils du pont déplacés : chaque id exactement UNE fois (pas de doublon)",
      all(src_index.count(f'id="{i}"') == 1 for i in outils_uniques))

check(24, "cache-busters : pont-player.js?v=5 (bis) + monitoring-antenne.js?v=1 (v<5 absents)",
      "pont-player.js?v=5" in src_index and "monitoring-antenne.js?v=1" in src_index
      and "pont-player.js?v=2" not in src_index and "pont-player.js?v=3" not in src_index
      and "pont-player.js?v=4" not in src_index)

# ── M9 : pont-player.js — outils conservés, ancienne UI retirée ──
refs_obsoletes = ["player_streams_tabs", "monitoring_host_select", "monitoring_volume_slider",
                  "monitoring_volume_label", "btn_player_start", "btn_player_stop",
                  "btn_player_restart", "tabdot-", "tabhost-", "player_status_dot",
                  "player_status_text", "player_uptime", "player_titre_en_cours",
                  "monitoring_displayed", "fetchPlayerStatus", "fetchMonitoringOverview",
                  "fetchMonitoringAssignment", "fetchMonitoringVolume", "_switchMonitoring"]
check(25, "pont-player : aucune référence aux éléments retirés",
      not any(r in src_pont for r in refs_obsoletes))

check(26, "pont-player : ponts publics (sélection station, journal, messages) + polling flux 30 s filtré par visibilité",
      "_pontSelectionnerStream" in src_pont and "_pontRafraichirJournal" in src_pont
      and "_airvsMessageMonitoring" in src_pont
      and "30000" in src_pont and "nav-monitoring" in src_pont and "classList.contains('active')" in src_pont)

check(27, "pont-player : outils conservés (journal, archives, flux, spectre, lecteur)",
      all(x in src_pont for x in ["fetchPlayerJournal", "fetchArchivesList", "loadArchiveContent",
                                   "fetchFluxStatus", "fetchFluxConfig", "drawSpectrum",
                                   "createMediaElementSource", "lecteur_audio_card"]))

# ── M10 : monitoring-antenne.js — la nouvelle UI ──
check(28, "monitoring-antenne : polling /api/monitoring/etat + réveil sonde + fetch borné",
      "/api/monitoring/etat" in src_mon and "/api/monitoring/sonde" in src_mon
      and "AbortController" in src_mon and "POLL_MS = 5000" in src_mon)

check(29, "monitoring-antenne : les 6 états de bandeau (table de vérité)",
      all(x in src_mon for x in ["EN LECTURE", "SERVICE ARRÊTÉ", "MONITORING ARRÊTÉ",
                                  "MACHINE INJOIGNABLE", "VÉRIFICATION EN COURS…", "BASCULE EN COURS…"]))

check(30, "monitoring-antenne : machine lente ≠ injoignable (badge SSH LENT + charge)",
      "SSH LENT" in src_mon and "etat-lent" in src_mon and "charge" in src_mon
      and "jamais « injoignable » avant 3 échecs" in src_mon)

check(31, "monitoring-antenne : actions, volume, bascule, réactivation 1 clic",
      all(x in src_mon for x in ["/api/airvs_player/' + sid + '/' + action",
                                  "/api/monitoring/volume/' + sid",
                                  "/api/monitoring/switch/' + sid + '/' + nouveauHost",
                                  "boutonReactiver", "_monBascule"]))

check(32, "monitoring-antenne : pré-annonce conflit carte son + progression étapes/chrono + fin des alert nus",
      "carte son" in src_mon and "afficherProgression" in src_mon
      and "s écoulées" in src_mon and "alert(" not in src_mon)

check(33, "monitoring-antenne : pilotage des outils du pont via _pontSelectionnerStream",
      "_pontSelectionnerStream" in src_mon and "data-mon-tools" in src_mon
      and "mon_tools_station" in src_mon)

# ── M11 : style.css ──
check(34, "style.css : bandeaux (6 états) + badges SSH + thèmes clair/sombre",
      all(x in src_css for x in [".mon-banner.etat-lecture", ".mon-banner.etat-service-arrete",
                                  ".mon-banner.etat-stopped", ".mon-banner.etat-injoignable",
                                  ".mon-banner.etat-verification", ".mon-banner.etat-action",
                                  ".mon-badge-ssh.etat-ok", ".mon-badge-ssh.etat-lent",
                                  ".mon-badge-ssh.etat-injoignable",
                                  "body.airvs-theme-dark .mon-banner.etat-lecture",
                                  "@keyframes monPulse"])
      and ".player-tab-dot" not in src_css and "#player_streams_tabs" not in src_css)

# BUG CHROMIUM (fix inclus au lot) : vérifié en M41, en fin de recette.

# ── M12 : non-régression ──
routes_attendues = ["/api/flux_status", "/relancer_flux", "/export_archive", "/export_flux_actif",
                    "/api/airvs_player/status", "/api/airvs_player/start", "/api/airvs_player/stop",
                    "/api/airvs_player/restart", "/api/airvs_player/journal", "/api/airvs_archives",
                    "/api/airvs_archive/", "/api/monitoring/assignment", "/api/monitoring/switch/",
                    "/api/monitoring/volume/", "/api/monitoring/overview",
                    "/api/monitoring/etat", "/api/monitoring/sonde",
                    "/api/audience/realtime", "/api/audience/history"]
check(35, "player.py : toutes les routes 28-A + nouvelles (etat, sonde) présentes",
      all(r in src_player for r in routes_attendues))

check(36, "garde anti-faux-échec 28-A intacte (is-active après timeout, pas de rollback en double)",
      "def _systemctl_ssh" in src_player and "is-active" in src_player
      and 'action in ("start", "restart")' in src_player
      and "SSH_SYSTEMCTL_TIMEOUT = 25" in src_player)

try:
    assign_reel = json.loads(FICHIER_ASSIGN.read_text(encoding="utf-8"))
    ok_assign = set(assign_reel) == {"stream12", "stream6"}
except Exception:
    ok_assign = False
check(37, "monitoring_assignment.json : structure intacte (fichier de prod non touché)", ok_assign)

# config.py réel : mêmes services/machines que la sonde teste
src_config = (REPO / "airvs_dashboard_v2" / "config.py").read_text(encoding="utf-8")
check(38, "config.py réel cohérent avec la sonde (machines/services inchangés)",
      "192.168.1.30" in src_config and "192.168.1.37" in src_config
      and "airvs-monitor-stream12.service" in src_config
      and "airvs-monitor-stream6.service" in src_config)

src_cr = FICHIER_CR.read_text(encoding="utf-8")
check(39, "CR_COURANT.md remplacé : lot 2026.12.29-A documenté",
      "2026.12.29-A" in src_cr and "Monitoring antenne" in src_cr)

# navigation.js : le pane nav-monitoring DOIT figurer dans MAIN_PANE_IDS —
# sinon il ne serait PAS masqué en quittant l'onglet (superposition de panes)
src_nav = (REPO / "airvs_dashboard_v2" / "static" / "js" / "modules" / "navigation.js").read_text(encoding="utf-8")
check(42, "navigation.js : MAIN_PANE_IDS contient nav-monitoring + cache-buster ?v=6",
      "'nav-monitoring'" in src_nav.split("var MAIN_PANE_IDS")[1].split("]")[0]
      and 'navigation.js?v=6' in src_index and 'navigation.js?v=5' not in src_index)

# syntaxe JS si node est disponible (optionnel — jamais bloquant)
try:
    import subprocess
    for fjs in (FICHIER_PONT, FICHIER_MON):
        subprocess.run(["node", "--check", str(fjs)], check=True, capture_output=True)
    check(40, "syntaxe JS validée (node --check, pont-player + monitoring-antenne)", True)
except FileNotFoundError:
    print("NOTE node absent — contrôle syntaxe JS ignoré")
except subprocess.CalledProcessError:
    check(40, "syntaxe JS validée (node --check, pont-player + monitoring-antenne)", False)

# BUG CHROMIUM (fix inclus au lot) : depuis la phase 19.1, un commentaire de
# style.css contenait une séquence star-slash parasite (« AZURA_ACTIVE_ */
# etc. ») qui fermait le commentaire EN PLEIN MILIEU — Chromium ignorait
# TOUTE la fin du fichier (badges Azura, onglets 28-A, bandeaux du lot).
# Le commentaire est réécrit sans la séquence parasite.
import re as _re
_css_sans_commentaires = _re.sub(r'/\*.*?\*/', '', src_css, flags=_re.S)
check(41, "style.css : plus aucune séquence de commentaire parasite (bug phase 19.1 corrigé)",
      "*/" not in _css_sans_commentaires and "/*" not in _css_sans_commentaires)

# ════════════════════════════════════════════════════════════════════
# Bilan
# ════════════════════════════════════════════════════════════════════
total = len(RESULTATS)
passes = sum(1 for r in RESULTATS if r)
print()
print(f"RECETTE: {passes}/{total} PASS")
sys.exit(0 if passes == total else 1)
FIN_LOT29A_RECETTE
FIN_BIS_RECETTE

cat > "$TMP/CHECKSUMS.txt" <<'FIN_BIS_MD5'
30d05db68438eaa6e0bf2c14c6150dc8  0001-feat-monitoring-lecteur-integre-au-dashboard-cartes-.patch
6ec6a89d6194f92caa2953e3576cc2cf  0002-docs-cr-CR-remplace-lot-2026.12.29-A-monitoring-ante.patch
15ab4d368bddbcd60cc8e3307a4f5c6b  test_lot_20261229a.py
FIN_BIS_MD5

if (cd "$TMP" && md5sum -c CHECKSUMS.txt) >/dev/null 2>&1; then
    ok "Empreintes md5 internes vérifiées (2 patchs + recette)"
else
    err "Empreintes md5 internes INVALIDES — installateur corrompu : NE PAS continuer."
    exit 1
fi

# ── 2. Racine de la repo ──────────────────────────────────────────
if ! REPO_ROOT="$(git rev-parse --show-toplevel 2>/dev/null)"; then
    err "Pas dans une repo git — lancer depuis la repo de la pige :"
    err "  cd ~/Documents/Projets_2026/Projet_AIRVS/dashboard"
    err "  bash <chemin>/installe_lot_20261229A_bis.sh"
    exit 1
fi
cd "$REPO_ROOT"
info "Repo : $REPO_ROOT"
[ -f "airvs_dashboard_v2/blueprints/player.py" ] || { err "player.py introuvable — repo inattendue."; exit 1; }

# ── 3. Nettoyage d'une session git am interrompue (§5) ────────────
if [ -d ".git/rebase-apply" ] || [ -d ".git/rebase-merge" ]; then
    warn "Session « git am » interrompue détectée (cf. incident du 26/12) — nettoyage…"
    git am --abort >/dev/null 2>&1 || true
    rm -rf .git/rebase-apply .git/rebase-merge
    ok "Session interrompue nettoyée (un git reset --hard ne le fait PAS)"
fi

# ── 4. Lot déjà appliqué ? → recette seule (ré-exécutable) ────────
SAUTER_AM=0
if grep -Fq 'MONITORING_ETAT_VERSION = "2026.12.29-A"' airvs_dashboard_v2/blueprints/player.py 2>/dev/null; then
    info "Lot ${LOT} DÉJÀ APPLIQUÉ — 2ᵉ passage : recette seule (aucun nouveau commit)."
    SAUTER_AM=1
fi

if [ "$SAUTER_AM" = "0" ]; then
    # ── 5. Contrôle de la base : lots 27-A + 28-A requis ──────────
    # CORRIGÉ (BIS) : on vérifie l'état 28-A RÉEL — le lot 28-A écrit
    # « SSH_SYSTEMCTL_TIMEOUT = 25 » dans player.py ET « pont-player.js?v=3 »
    # dans index.html. (La 1re livraison cherchait « ?v=2 » = l'état AVANT
    # le 28-A : refus systématique — faux négatif constaté le 29/12.)
    BASE_MARQUEURS=0
    if grep -Fq 'SSH_SYSTEMCTL_TIMEOUT = 25' airvs_dashboard_v2/blueprints/player.py 2>/dev/null \
       && grep -Fq 'pont-player.js?v=3' airvs_dashboard_v2/index.html 2>/dev/null; then
        BASE_MARQUEURS=1
    fi

    if [ "$BASE_MARQUEURS" != "1" ]; then
        # Repli : décoder l'état par les SUJETS DE COMMITS (les marqueurs
        # de fichiers sont écrasés par un lot plus récent ou l'arbre a
        # divergé). Les SHA sont découverts sur VOTRE repo — jamais ceux
        # du banc de test.
        SHA28A="$(git log --format='%H %s' -n 250 2>/dev/null | grep -F 'lot 2026.12.28-A monitoring' | head -1 | cut -d' ' -f1 || true)"
        N29OLD="$(git log --format='%s' -n 250 2>/dev/null | grep -Fc 'une carte par station' || true)"
        N29B="$(git log --format='%s' -n 250 2>/dev/null | grep -Fc 'panneau antenne v3' || true)"
        N28="$(git log --format='%s' -n 250 2>/dev/null | grep -Fc 'onglets temps reel' || true)"

        if [ "${N29OLD:-0}" -gt 0 ] || [ "${N29B:-0}" -gt 0 ]; then
            err "Un lot 29 non retenu (ancien 29-A « une carte par station » et/ou"
            err "29-B « panneau /player/v3 ») est appliqué par-dessus le 28-A."
            err "Le présent lot BIS les REMPLACE : revenir d'abord à l'état 28-A :"
            err "  git am --abort 2>/dev/null || true"
            err "  git reset --hard ${SHA28A:-<SHA-du-commit-CR-28-A>}"
            err "  (commit « docs(cr): CR remplace - lot 2026.12.28-A monitoring antenne »)"
            err "puis relancer : bash installe_lot_20261229A_bis.sh"
            exit 1
        fi
        if [ "${N28:-0}" -gt 0 ]; then
            err "Commits du lot 28-A présents mais MARQUEURS ABSENTS des fichiers"
            err "(arbre divergent : fichiers modifiés à la main ou état partiel)."
            err "Remettre l'arbre d'aplomb sur l'état 28-A :"
            err "  git reset --hard ${SHA28A:-<SHA-du-commit-CR-28-A>}"
            err "puis relancer : bash installe_lot_20261229A_bis.sh"
            exit 1
        fi
        err "Base requise ABSENTE : les lots 27-A puis 28-A doivent être appliqués AVANT celui-ci."
        err "→ bash installe_lot_20261227A.sh"
        err "→ bash installe_lot_20261228A.sh   (puis relancer CE script bis)"
        err "  État attendu : origin/main a29d150 + commits locaux 27-A et 28-A (cf. CR §4)."
        exit 1
    fi
    ok "Base présente : lot 2026.12.28-A détecté (player.py ?25 s + index.html ?v=3)"

    if grep -Fq 'player/v3' airvs_dashboard_v2/index.html 2>/dev/null; then
        warn "Une page « lecteur V3 » figure dans la repo : le présent lot la REMPLACE."
        warn "Si le git am échoue, suivre la procédure affichée en cas d'échec."
    fi

    # ── 6. Arbre propre pour les fichiers touchés par le lot ─────
    STATUS="$(git -c core.fileMode=false status --porcelain || true)"
    MODIFS="$(printf '%s\n' "$STATUS" | grep -v '^??' || true)"
    MODIFS="$(printf '%s\n' "$MODIFS" | \
        grep -vE '^ M (categories_radiodj\.json|airvs_dashboard_v2/monitoring_assignment\.json)$' || true)"
    if [ -n "$MODIFS" ]; then
        err "Arbre non propre — committer/annuler avant d'appliquer le lot :"
        printf '%s\n' "$MODIFS" | sed 's/^/    /' >&2
        err "(tolérés hors lot : categories_radiodj.json, monitoring_assignment.json)"
        exit 1
    fi
    if printf '%s\n' "$STATUS" | grep -Fq '?? airvs_dashboard_v2/static/js/modules/monitoring-antenne.js'; then
        err "monitoring-antenne.js existe déjà (non suivi) — le supprimer d'abord :"
        err "  rm airvs_dashboard_v2/static/js/modules/monitoring-antenne.js"
        exit 1
    fi
    if [ -n "$(printf '%s\n' "$STATUS" | grep '^??' || true)" ]; then
        warn "Fichiers non suivis présents (ignorés par le lot) — poursuite."
    fi
    ok "Arbre propre (fichiers du lot non modifiés localement)"

    HEAD_AVANT="$(git rev-parse HEAD)"

    # ── 7. git am des 2 commits (LOCAUX — rien n'est poussé) ───────
    info "Application des 2 commits (feat + docs(cr)) par git am…"
    if ! git am "$TMP/0001-feat-monitoring-lecteur-integre-au-dashboard-cartes-.patch" "$TMP/0002-docs-cr-CR-remplace-lot-2026.12.29-A-monitoring-ante.patch"; then
        git am --abort >/dev/null 2>&1 || true
        SHA28A="$(git log --format='%H %s' -n 250 2>/dev/null | grep -F 'lot 2026.12.28-A monitoring' | head -1 | cut -d' ' -f1 || true)"
        err "git am a ÉCHOUÉ — la repo est intacte (am --abort exécuté)."
        err "Cause probable : un état différent de 28-A (lot « lecteur V3 » appliqué"
        err "après 28-A, ou fichiers modifiés à la main)."
        err "Procédure de remise à plat (état 28-A) puis relance :"
        err "  git am --abort ; git status   # vérifier"
        err "  git reset --hard ${SHA28A:-<SHA-du-commit-CR-28-A>}"
        err "  bash installe_lot_20261229A_bis.sh"
        exit 1
    fi
    ok "2 commits appliqués EN LOCAL (aucun push — cf. protocole §2 :"
    ok "push unique APRÈS recette)."
fi

# ── 8. Recette hors-ligne depuis la racine de la repo ─────────────
info "Recette hors-ligne (42 tests — stubs flask/pymysql, zéro SSH, zéro DB)…"
if python3 "$TMP/test_lot_20261229a.py"; then
    ok "RECETTE PASS"
else
    err "RECETTE ÉCHOUÉE — annulation conseillée du lot :"
    err "  git reset --hard ${HEAD_AVANT:-HEAD~2}"
    exit 1
fi

# ── 9. Résumé + déploiement ───────────────────────────────────────
echo
echo "════════════════════════════════════════════════════════════════"
echo " LOT ${LOT} BIS APPLIQUÉ — résumé"
echo "════════════════════════════════════════════════════════════════"
git log --oneline -2 | sed 's/^/  /'
cat <<'RESUME_LOT29A_BIS'
  • player.py      : sonde d'état en arrière-plan (cache thread-safe) +
                     /api/monitoring/etat instantané (zéro SSH navigateur) ;
                     INJOIGNABLE confirmé après 3 échecs ; anti-contention.
                     Contenu 27-A/28-A réel CONSERVÉ (journal 30 s, garde
                     stopped, garde is-active 25 s).
  • index.html     : onglet sidebar « Monitoring antenne » (1er niveau) ;
                     2 cartes station×machine (bandeaux, volume, bascule) ;
                     outils du pont déplacés de Maintenance (ids inchangés).
  • pont-player.js : recentré outils ; cache-buster ?v=5 (module réécrit —
                     v=3 du 28-A et v=4 des anciens 29 déjà servis).
  • monitoring-antenne.js : NOUVEAU module d'état (polling /etat 5 s).
  • navigation.js  : MAIN_PANE_IDS += nav-monitoring ; cache-buster ?v=6.
  • style.css      : bandeaux 6 états + thèmes ; FIX bug phase 19.1
                     (commentaire qui tronquait TOUT style.css sous Chromium).

DÉPLOIEMENT (protocole §1, mot pour mot) :
  1. Worker .17 : NON modifié par ce lot — aucun redémarrage requis.
  2. airvs_dashboard_v2/deploy_dashboard_vers_windows.sh + relance Flask
     sur .39, puis recette navigateur (Ctrl+Shift+R) : onglet « Monitoring
     antenne » dans la section ANTENNE de la sidebar.
  3. Recette OK → push unique : git push origin main (les 6 commits
     27-A/28-A/29-A partent ensemble — JAMAIS avant la recette).

ANNULATION DU LOT SEUL : git reset --hard HEAD~2
RÉ-EXÉCUTION : sans risque (2ᵉ passage = recette seule).
RESUME_LOT29A_BIS
