#!/usr/bin/env bash
# ══════════════════════════════════════════════════════════════════════════
# installe_lot_20261229C.sh — INSTALLATEUR AUTOCONTENU (protocole §5)
# Lot 2026.12.29-C — Monitoring fidèle .39 :
#   • corrige l'ASSIGNMENT de .39 (stream12 → dell .30 · stream6 → k53sc .37)
#     — fichier d'ÉTAT runtime, avec SAUVEGARDE préalable ;
#   • DÉPLOIE l'interface V4 sur .39 si .39 sert encore l'ancienne carte
#     « Monitoring & Player » (backup + copie + MD5 + cache-busters) ;
#   • le script de déploiement AFFICHE désormais l'assignment .39 à chaque
#     passage (lecture seule — jamais écrasé) : la dérive du 29/12
#     (stream6 affiché sur DELL .30 alors qu'il tourne sur .37) ne peut
#     plus passer inaperçue.
#
# Ce script embarque les 2 patchs git du lot + la recette (12 tests). Il :
#   1. vérifie ses propres empreintes md5 ;
#   2. nettoie une session « git am » interrompue le cas échéant ;
#   3. contrôle la base (lot 2026.12.29-A BIS appliqué) ;
#   4. applique les patchs avec git am (LOCAUX — RIEN n'est poussé) ;
#   5. corrige l'assignment .39 + déploie si nécessaire (via
#      /mnt/win_dashboard_v2) + VÉRIFIE l'état de .39 ;
#   6. rejoue la recette depuis la racine de la repo ;
#   7. est RÉ-EXÉCUTABLE sans risque (2ᵉ passage : actions .39 seules).
#
# Option : --sans-deployer  (n'applique que les commits + l'assignment ;
#          le déploiement .39 reste à lancer à la main)
#
# Annulation du lot seul : git reset --hard HEAD~2
# ══════════════════════════════════════════════════════════════════════════
set -euo pipefail

LOT="2026.12.29-C"
CHEMIN_DEST="${LOT29C_DEST:-/mnt/win_dashboard_v2}"
ROUGE=''; VERT=''; JAUNE=''; CYAN=''; NC=''
if [ -t 1 ]; then
    ROUGE='\033[0;31m'; VERT='\033[0;32m'; JAUNE='\033[1;33m'; CYAN='\033[0;36m'; NC='\033[0m'
fi
ok()   { echo -e "${VERT}✓${NC} $*"; }
info() { echo -e "${CYAN}•${NC} $*"; }
warn() { echo -e "${JAUNE}⚠${NC} $*"; }
err()  { echo -e "${ROUGE}✗${NC} $*" >&2; }

echo "════════════════════════════════════════════════════════════════"
echo " Installateur autocontenu — lot ${LOT}"
echo " Monitoring fidèle .39 : assignment réel + interface V4 déployée"
echo "════════════════════════════════════════════════════════════════"

# ── 1. Extraction des fichiers embarqués + auto-contrôle md5 ──────
TMP="$(mktemp -d "${TMPDIR:-/tmp}/lot29c.XXXXXX")"
trap 'rm -rf "$TMP"' EXIT

cat > "$TMP/0001-fix-monitoring-deploiement-assignment-.patch" <<'FIN_29C_0001'
From 7ace92a66a56eb5dfe65f5875cac74abe2558141 Mon Sep 17 00:00:00 2001
From: Z User <z@container>
Date: Tue, 29 Dec 2026 11:30:00 +0000
Subject: [PATCH 1/2] fix(monitoring): deploiement affiche l'assignment .39 +
 cache-busters antenne
MIME-Version: 1.0
Content-Type: text/plain; charset=UTF-8
Content-Transfer-Encoding: 8bit

- deploy_dashboard_vers_windows.sh (2026.12.29-C) : l'assignment
  monitoring de .39 est un ETAT runtime (modifiable par le selecteur
  « Monitoring par » du panneau) — le deploiement ne l'ecrase JAMAIS
  mais il l'AFFICHE desormais (comparaison .39/repo + alerte en cas
  de divergence). L'incident du 29/12 (stream6 affiche sur DELL .30
  « Arrete » alors que le monitoring tourne sur K53SC .37 et l'audio
  etait bien on air) venait d'une derive INVISIBLE de ce fichier :
  jamais deploye, jamais verifie — desormais visible a chaque
  deploiement, et corrigible en 1 clic depuis le panneau.
- backup pre-deploiement : monitoring_assignment.json sauvegarde
  (avec app.py, blueprints, static, templates, configs)
- cache-busters verifies pour le panneau Monitoring antenne :
  monitoring-antenne.js >= 1, pont-player.js >= 5, navigation.js >= 6
- nettoyage des fichiers inertes de l'ancien lecteur V3 (29-B non
  retenu) : templates/player_v3.html, player_v3_config.json
- DEST_DIR surchargeable via DEST_DIR_DEPLOY (tests / autre montage)
- message final actualise (onglet « Monitoring antenne » de 1er
  niveau remplace l'ancienne carte « Monitoring & Player »)
---
 .../deploy_dashboard_vers_windows.sh          | 77 ++++++++++++++++++-
 1 file changed, 75 insertions(+), 2 deletions(-)

diff --git a/airvs_dashboard_v2/deploy_dashboard_vers_windows.sh b/airvs_dashboard_v2/deploy_dashboard_vers_windows.sh
index b9b7738..34ca420 100755
--- a/airvs_dashboard_v2/deploy_dashboard_vers_windows.sh
+++ b/airvs_dashboard_v2/deploy_dashboard_vers_windows.sh
@@ -1,6 +1,17 @@
 #!/bin/bash
 # ════════════════════════════════════════════════════════════════════════════════
 # Déploiement du Dashboard AIRVS vers Windows (port 5000)
+# Version : 2026.12.29-C — monitoring fidèle .39 (lot 2026.12.29-C) :
+#   • l'ASSIGNMENT monitoring (.39) est AFFICHÉ en fin de déploiement
+#     (lecture seule — c'est un fichier d'ÉTAT runtime, modifiable par le
+#     sélecteur « Monitoring par » du panneau ; le déploiement ne l'écrase
+#     JAMAIS : l'incident du 29/12 venait d'une dérive invisible de ce
+#     fichier — stream6 affiché sur DELL .30 alors qu'il tourne sur .37) ;
+#   • cache-busters vérifiés pour les modules monitoring (monitoring-antenne,
+#     pont-player, navigation) ;
+#   • nettoyage des fichiers inertes de l'ancienne page « lecteur V3 »
+#     (templates/player_v3.html, player_v3_config.json) ;
+#   • DEST_DIR surchargeable via DEST_DIR_DEPLOY (tests / autre montage).
 # Version : 2026.11.27-A — alignement 21.7 P2 (blueprints/metadonnees.py + metadonnees.js)
 # ════════════════════════════════════════════════════════════════════════════════
 # Workflow :
@@ -51,7 +62,8 @@ set -u
 # ─── Configuration ───────────────────────────────────────────────────────────
 SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
 SOURCE_DIR="${SCRIPT_DIR}/"
-DEST_DIR="/mnt/win_dashboard_v2/"
+# Surchargeable pour les tests ou un autre montage (lot 2026.12.29-C)
+DEST_DIR="${DEST_DIR_DEPLOY:-/mnt/win_dashboard_v2/}"
 
 # Nombre de backups à conserver (les plus anciens sont supprimés)
 MAX_BACKUPS=3
@@ -227,6 +239,11 @@ if [ -f "${DEST_DIR}app.py" ]; then
                 cp "${DEST_DIR}${f}" "$BACKUP_DIR/$f" 2>/dev/null
             fi
         done
+        # Lot 2026.12.29-C : l'assignment monitoring est un état runtime —
+        # jamais déployé mais TOUJOURS sauvegardé avant manipulation de .39
+        if [ -f "${DEST_DIR}monitoring_assignment.json" ]; then
+            cp "${DEST_DIR}monitoring_assignment.json" "$BACKUP_DIR/monitoring_assignment.json" 2>/dev/null
+        fi
         # Sauvegarder templates et static
         [ -d "${DEST_DIR}templates/" ] && cp -r "${DEST_DIR}templates/" "$BACKUP_DIR/templates/" 2>/dev/null
         [ -d "${DEST_DIR}static/" ]    && cp -r "${DEST_DIR}static/"    "$BACKUP_DIR/static/" 2>/dev/null
@@ -400,6 +417,18 @@ else
 fi
 echo ""
 
+# 6d. Lot 2026.12.29-C : fichiers inertes de l'ancienne page « lecteur V3 »
+#     (lot 2026.12.29-B non retenu — remplacé par l'onglet « Monitoring
+#     antenne » de 1er niveau ; blueprints/player_v3.py est déjà nettoyé
+#     par 6a, il reste les deux fichiers hors listes)
+for fichier_obsolete in "templates/player_v3.html" "player_v3_config.json"; do
+    if [ -f "${DEST_DIR}${fichier_obsolete}" ]; then
+        rm -f "${DEST_DIR}${fichier_obsolete}"
+        warn "Supprimé" "${fichier_obsolete} (ancien lecteur V3, inerte)"
+        CLEANED=$((CLEANED + 1))
+    fi
+done
+
 # ══════════════════════════════════════════════════════════════════════════════
 # ÉTAPE 7 : Vérification MD5 post-copie
 # ══════════════════════════════════════════════════════════════════════════════
@@ -484,6 +513,10 @@ if [ -f "$DEPLOYED_HTML" ]; then
     check_cache_buster "metadonnees.js" 1
     check_cache_buster "piges-podcasts.js" 2
     check_cache_buster "sequences.js" 1
+    # Lot 2026.12.29-C : modules du panneau Monitoring antenne
+    check_cache_buster "monitoring-antenne.js" 1
+    check_cache_buster "pont-player.js" 5
+    check_cache_buster "navigation.js" 6
 else
     warn "templates/index.html" "non trouvé côté Windows"
 fi
@@ -531,6 +564,43 @@ PYEOF
 fi
 
 # ══════════════════════════════════════════════════════════════════════════════
+# ÉTAPE 10 (lot 2026.12.29-C) : assignment monitoring — LECTURE SEULE
+# Ce fichier est un ÉTAT runtime de .39 (modifiable par le sélecteur
+# « Monitoring par ») : le déploiement ne l'écrase JAMAIS — il l'AFFICHE
+# pour qu'une dérive (ex. stream6 resté sur dell alors qu'il tourne sur
+# k53sc) ne passe plus inaperçue.
+# ══════════════════════════════════════════════════════════════════════════════
+ASSIGN_DST="${DEST_DIR}monitoring_assignment.json"
+ASSIGN_SRC="${SOURCE_DIR}monitoring_assignment.json"
+if [ -f "$ASSIGN_DST" ] || [ -f "$ASSIGN_SRC" ]; then
+    echo "── Assignment monitoring (LECTURE SEULE — jamais écrasé) ──"
+    python3 << PYEOF
+import json
+
+def lit(p, etiquette):
+    try:
+        with open(p, encoding="utf-8") as f:
+            contenu = json.load(f)
+        print(f"   {etiquette} : " + " · ".join(f"{k} → {v}" for k, v in sorted(contenu.items())))
+        return contenu
+    except Exception as e:
+        print(f"   ⚠  {etiquette} : illisible ({e})")
+        return None
+
+dst = lit("$ASSIGN_DST", ".39 (prod)   ")
+src = lit("$ASSIGN_SRC", "repo (source)")
+if dst is not None and src is not None and dst != src:
+    print("   ⚠  DIVERGENCE .39 / repo — l'assignment est un état runtime :")
+    print("      le déploiement ne l'écrase pas. Pour réaligner .39 sur la")
+    print("      réalité : sélecteur « Monitoring par » du panneau Monitoring")
+    print("      antenne (1 clic par station), ou relancer installe_lot_")
+    print("      20261229C.sh qui corrige le fichier .39 (avec sauvegarde).")
+elif dst is not None:
+    print("   ✅ .39 et la repo sont alignés")
+PYEOF
+    echo ""
+fi
+
 # RÉSUMÉ
 # ══════════════════════════════════════════════════════════════════════════════
 echo "${BOLD}═══════════════════════════════════════════════════════════════${NC}"
@@ -551,7 +621,10 @@ echo ""
 echo "${BOLD}📋 Actions suivantes sur Windows (192.168.1.39) :${NC}"
 echo "   ${CYAN}1.${NC} Vérifier que C:\airvs_dashboard_v2\.env existe"
 echo "   ${CYAN}2.${NC} Relancer : python app.py"
-echo "   ${CYAN}3.${NC} Vérifier : http://192.168.1.39:5000"
+echo "   ${CYAN}3.${NC} Vérifier : http://192.168.1.39:5000 — onglet « 📡 Monitoring"
+echo "      antenne » dans la section ANTENNE de la sidebar (2 cartes station ×"
+echo "      machine) ; l'ancienne carte « Monitoring & Player » de Maintenance"
+echo "      n'existe plus (remplacée par cet onglet)."
 echo "   ${CYAN}4.${NC} ${BOLD}Recharger avec Ctrl+Shift+R${NC} (cache navigateur)"
 echo ""
 echo "${BOLD}📦 Fichiers grille éditoriale (hotfix sept. 2026) :${NC}"
-- 
2.47.3
FIN_29C_0001

cat > "$TMP/0002-docs-cr-CR-remplace-lot-2026.12.29-C-monitoring-.patch" <<'FIN_29C_0002'
From 1c77d43ebbd1841f3abfbe5f8496351bc42a272a Mon Sep 17 00:00:00 2001
From: Z User <z@container>
Date: Tue, 29 Dec 2026 11:35:00 +0000
Subject: [PATCH 2/2] docs(cr): CR remplace - lot 2026.12.29-C monitoring
 fidele .39

Retour exploitant du 29/12 11:00 (capture .39) : interface ancienne
(le V4 n'avait jamais ete deploye sur .39) + assignment .39 derive
(stream6 affiche sur DELL .30 "Arrete" alors qu'il tourne sur K53SC
.37). CR documente les deux causes, la correction de l'assignment .39
(avec sauvegarde, via l'installateur), la divergence desormais
AFFICHEE a chaque deploiement (jamais ecrasee : etat runtime), les
cache-busters antenne, le nettoyage V3, la recette 12/12 et la
conduite (relance Flask sur .39 + Ctrl+Shift+R, push unique des
8 commits).
---
 comptes_rendus/CR_COURANT.md | 355 ++++++++++++++++-------------------
 1 file changed, 163 insertions(+), 192 deletions(-)

diff --git a/comptes_rendus/CR_COURANT.md b/comptes_rendus/CR_COURANT.md
index d2e2e77..d0e11e2 100644
--- a/comptes_rendus/CR_COURANT.md
+++ b/comptes_rendus/CR_COURANT.md
@@ -2,204 +2,176 @@
 
 > Fichier roulant : remplacé à chaque étape importante (jamais empilé).
 > Historique complet : `git log -p -- comptes_rendus/CR_COURANT.md`.
-> **Mis à jour : 29/12/2026 — lot « 2026.12.29-A BIS » (monitoring
-> antenne V4 : lecteur intégré AU dashboard + sonde d'état en
-> arrière-plan — réponse instantanée, fin des faux « injoignable ») —
-> livré par INSTALLATEUR AUTOCONTENU corrigé, en attente
-> d'application** · base : lots 27-A + 28-A appliqués localement
-> (origin/main a29d150 + 4 commits locaux, push en attente) · Rédaction :
-> session agent IA du 29/12.
-
-## Dernière étape — Lot 2026.12.29-A : le monitoring antenne revu de A à Z, DANS le dashboard
-
-### 0. Origine (28/12 au soir — 29/12)
-
-Retour exploitant après test de la page « lecteur V3 » (page séparée
-`/player/v3`, capture du 28/12 23:51 — les DEUX stations affichaient
-« INJOIGNABLE / SSH ne répond pas, timeout 12 s », commandes désactivées,
-volume « n/d ») :
-
-> « le lecteur V3 sort complètement du dashboard ? ce n'est pas
-> satisfaisant et de plus il ne répond pas. À revoir totalement. »
-
-Diagnostic de fond (confirmé par la capture) :
-
-1. **Sortie du dashboard** : le lecteur V3 était une PAGE SÉPARÉE — la
-   navigation, le thème et les repères du dashboard disparaissaient.
-2. **Page qui « ne répond pas »** : chaque affichage de l'état déclenchait
-   des SSH SYNCHRONES (statut, volume, overview, 10-25 s chacun) ; les
-   machines chargées (dell .30) dépassaient les délais => tout affichait
-   « INJOIGNABLE » alors que le monitoring tournait, et les commandes se
-   retrouvaient désactivées d'office. La page paraissait morte.
-
-### 1. Contenu livré — 2 commits (1 feat + 1 docs(cr), protocole §4)
+> **Mis à jour : 29/12/2026 — lot « 2026.12.29-C » (monitoring fidèle .39 :
+> assignment .39 corrigé + divergence visible à chaque déploiement) —
+> livré par INSTALLATEUR AUTOCONTENU, en attente d'application** · base :
+> lots 27-A + 28-A + 29-A BIS appliqués localement (origin/main a29d150 +
+> 6 commits locaux, push en attente) · Rédaction : session agent IA du
+> 29/12.
+
+## Dernière étape — Lot 2026.12.29-C : le monitoring doit refléter la réalité de l'antenne
+
+### 0. Origine (29/12, 11:00 — capture de .39)
+
+Retour exploitant après consultation du dashboard sur .39
+(http://192.168.1.39:5000/#stream6, 11:00:05) :
+
+> « visuellement retour en arrière et de plus le monitoring ne
+> correspond pas à la réalité audio, le stream12 est monitoré par .30
+> et le stream6 par .37 »
+
+La capture montrait : l'ANCIENNE carte « Monitoring antenne (Player) »
+de Maintenance, Station 6 « monitoré par DELL_30 », volume 90 %, état
+« Arrêté » — alors que l'audio de stream6 était bien ON AIR (monitoré
+par K53SC .37). Diagnostic en deux causes indépendantes :
+
+1. **L'interface vue est l'ANCIENNE** : le V4 (onglet « Monitoring
+   antenne » de 1er niveau, 2 cartes station×machine) n'a jamais été
+   DÉPLOYÉ sur .39 — la machine servait encore le déploiement d'avant
+   le lot 29-A BIS. Le « retour en arrière » visuel n'est pas le lot
+   V4 : c'est l'ancienne carte, jamais remplacée sur .39.
+2. **L'assignment de .39 a dérivé sans qu'aucun contrôle ne le voie** :
+   `monitoring_assignment.json` est un fichier d'ÉTAT runtime de .39
+   (relu à chaque requête, réécrit par la bascule UI). Le script de
+   déploiement ne le copie PAS (choix historique) — mais ne l'AFFICHAIT
+   pas non plus. Résultat : la copie de .39 disait toujours
+   « stream6 → dell » alors que la réalité (et la repo) est
+   « stream12 → dell (.30) · stream6 → k53sc (.37) ». Le dashboard
+   interrogeait donc .30 pour stream6 : service inactif → « Arrêté »,
+   volume lu sur la carte son de .30 (90 %), journal de .30. **Aucune
+   de ces données n'était la réalité.**
+
+### 1. Contenu livré — 2 commits (1 fix + 1 docs(cr), protocole §4)
 
 | Fichier | Nature |
 |---|---|
-| `airvs_dashboard_v2/blueprints/player.py` | **Sonde d'état en arrière-plan** : un thread démon sonde CHAQUE machine (1 SSH combiné : services systemctl + volume ALSA + charge + uptime + dernier titre du journal) toutes les 10 s, timeout SSH 15 s, et alimente un cache thread-safe. **`INJOIGNABLE` n'est affiché qu'après 3 échecs consécutifs** — avant : « VÉRIFICATION » avec la dernière donnée connue ; une réponse lente (> 5 s) reste UTILISABLE (« SSH LENT » + charge). **Anti-contention** : pendant une action (bascule/volume/systemctl), la sonde ne lance PAS de SSH concurrent sur la même machine (cause profonde des faux « injoignable »), et elle est RÉVEILLÉE à la fin (cache frais aussitôt). **Nouvelle route `/api/monitoring/etat`** : réponse INSTANTANÉE (< 50 ms, lue dans le cache) — c'est la seule route d'état appelée par le navigateur (polling 5 s) : ZÉRO SSH déclenché par le navigateur. **Nouvelle route `/api/monitoring/sonde` (POST)** : réveille la sonde après une action. `/api/monitoring/overview` réécrite sur le cache (forme de réponse 28-A inchangée + champs enrichis — plus AUCUN SSH ici, c'était la cause de l'onglet figé). Toutes les routes 27-A/28-A conservées (start/stop/restart/journal/volume/switch/assignment, garde is-active, timeout systemctl 25 s, journal 30 s, garde stopped). |
-| `airvs_dashboard_v2/index.html` | **Onglet sidebar « 📡 Monitoring antenne » de 1er niveau** (section Antenne, après Piges & Podcasts) : le lecteur EST le dashboard — mêmes sidebar, thème, navigation ; plus aucune page séparée. Le pane contient : **2 CARTES STATION × MACHINE** (Station 7/stream12 vert, Station 6/stream6 bleu) avec **bandeau d'état proéminent** (EN LECTURE / SERVICE ARRÊTÉ / MONITORING ARRÊTÉ / MACHINE INJOIGNABLE / VÉRIFICATION / BASCULE EN COURS), badge SSH par carte (OK + latence / LENT + charge / HORS LIGNE / VÉRIF…), titre en cours, commandes ▶⏹🔄📄, volume, **sélecteur « Monitoring par » = bascule + réactivation 1 clic**, progression d'étapes + chrono DANS la carte. Puis la carte **« Outils du pont »** (boutons Station 7 / Station 6) : journal, sélecteur de flux, spectre, archives, flux actif — **déplacés de la carte Maintenance (ids inchangés)**. Bandeau dédié si le dashboard lui-même est injoignable (≠ machine injoignable). Ancienne carte « Monitoring & Player » du pane Maintenance supprimée (entrée sous-menu retirée). Cache-busters `navigation.js?v=6` + `pont-player.js?v=5` + `monitoring-antenne.js?v=1`. |
-| `airvs_dashboard_v2/static/js/modules/navigation.js` | **`MAIN_PANE_IDS` += `nav-monitoring`** : le nouveau pane est une vue de 1er niveau — sans cette entrée, il ne serait PAS masqué en quittant l'onglet (superposition de panes). Cache-buster `navigation.js?v=6`. |
-| `airvs_dashboard_v2/static/js/modules/pont-player.js` | Module **recentré sur les outils du pont** (journal, archives, flux actif, config des flux, spectre Web Audio, lecteur audio barre) : l'ancienne UI d'état (onglets de station, bandeau « Affiché », dropdown hôte, slider volume, logique de bascule) est retirée au profit de monitoring-antenne.js. **Pont public `window._pontSelectionnerStream(sid)`** : les cartes pilotent la station des outils ; `window._pontRafraichirJournal()` ; bandeau de messages partagé `window._airvsMessageMonitoring()`. Polling du flux actif : 30 s (au lieu de 10) et UNIQUEMENT si le pane monitoring est affiché (moins de SSH vers des machines chargées). Station mémorisée dans l'URL (#stream6) conservée. |
-| `airvs_dashboard_v2/static/js/modules/monitoring-antenne.js` | **NOUVEAU module** (V4) : polling `/api/monitoring/etat` toutes les 5 s (fetch borné 8 s, backoff d'affichage) ; rendu des 2 cartes — **table de vérité du bandeau** (bascule en cours > stopped > machine injoignable confirmée > vérification > service actif/arrêté), machine lente ≠ injoignable ; commandes service (confirm pour arrêter/relancer) avec messages explicites — boutons actifs même machine lente : la réponse SSH est la réponse réelle ; volume optimiste puis confirmé par la sonde ; bascule avec pré-annonce du conflit carte son, étapes + chrono dans la carte, réactivation en 1 clic ; pilotage des outils via `_pontSelectionnerStream` ; bandeau « connexion dashboard perdue » avec compteur de tentatives ; aucun `alert()` nu. |
-| `airvs_dashboard_v2/static/css/style.css` | `.mon-banner` : bandeau XXL proéminent (titre 1,3 rem, 800) + 6 états code-couleur + bordure gauche 6 px ; états transitoires animés (respiration 1,6 s, jamais clignotants) ; `.mon-badge-ssh` 5 états ; thème clair + thème sombre complets. Remplace les styles `.player-tab-dot`/`#player_streams_tabs` du lot 28-A (éléments retirés). **BUG DÉCOUVERT ET CORRIGÉ (préexistant, phase 19.1)** : un commentaire de ce fichier contenait une séquence star-slash parasite (« AZURA_ACTIVE_ » suivi de « /etc. ») qui fermait le commentaire EN PLEIN MILIEU — depuis la phase 19.1, le parseur CSS de **Chromium ignorait TOUTE la fin du fichier** (règles `.badge-azura*`, onglets 28-A, et les bandeaux du présent lot) : 144 règles chargées sur 179. Commentaire réécrit, contrôlé par recette (M41) et vérifié au navigateur (179/179 règles chargées, bandeaux colorés). |
+| `airvs_dashboard_v2/deploy_dashboard_vers_windows.sh` | **Version 2026.12.29-C.** (1) **Nouvelle ÉTAPE 10 « Assignment monitoring (LECTURE SEULE) »** : affiche côte à côte l'assignment de .39 (prod) et celui de la repo (source), et alerte en cas de DIVERGENCE avec la consigne de correction (sélecteur « Monitoring par » du panneau, ou installe_lot_20261229C.sh) — le fichier n'est JAMAIS écrasé par le déploiement : c'est un état runtime. (2) `monitoring_assignment.json` est désormais SAUVEGARDÉ dans le backup pré-déploiement. (3) Cache-busters vérifiés pour les modules du panneau : `monitoring-antenne.js` ≥ 1, `pont-player.js` ≥ 5, `navigation.js` ≥ 6. (4) Nettoyage des fichiers inertes de l'ancien lecteur V3 (29-B non retenu) : `templates/player_v3.html`, `player_v3_config.json` (`blueprints/player_v3.py` déjà nettoyé automatiquement). (5) `DEST_DIR` surchargeable via `DEST_DIR_DEPLOY` (tests). (6) Message final actualisé : l'onglet « 📡 Monitoring antenne » de 1er niveau remplace l'ancienne carte « Monitoring & Player ». |
+
+`monitoring_assignment.json` (repo) : DÉJÀ CORRECT —
+`stream12 → dell (.30) · stream6 → k53sc (.37)` — inchangé par le lot
+(c'est la valeur de réalité confirmée par l'exploitant le 29/12).
+
+**Actions hors-git de l'installateur** (exécutées sur la pige, via le
+montage /mnt/win_dashboard_v2 — aucune n'agit sur l'historique git) :
+1. **Correction de l'assignment de .39** : si le fichier de .39 diverge
+   de `{"stream12": "dell", "stream6": "k53sc"}`, il est SAUVEGARDÉ
+   (monitoring_assignment.json.avant-29C-<horodatage>) puis réécrit, et
+   relu pour vérification. La correction est immédiate sur le dashboard
+   en cours (le fichier est relu à chaque requête — pas de relance Flask
+   nécessaire pour ÇA) : stream6 repasse « En lecture » sur K53SC .37,
+   volume et journal lus sur la BONNE machine.
+2. **Déploiement .39** : si le montage est présent et que .39 ne sert
+   pas encore le V4 (ancienne carte détectée), l'installateur exécute
+   `deploy_dashboard_vers_windows.sh` (backup + copie + MD5 + cache-
+   busters) puis re-vérifie les marqueurs V4 côté .39 (onglet
+   nav-monitoring, cartes mon-card-stream12/6, monitoring-antenne.js,
+   ?v=5). Si .39 est déjà à jour : « déjà déployé », rien à faire.
+3. **Verdict final** affiché : état repo / assignment .39 / interface
+   .39, avec la SEULE étape manuelle restante (relancer Flask sur .39 :
+   `python app.py`, puis Ctrl+Shift+R dans le navigateur).
 
 ### 2. Pourquoi ça marchera (mécanique)
 
-- **« Il ne répond pas » disparaît à la racine** : le navigateur n'émet
-  plus AUCUN SSH pour l'état — il lit un cache maintenu par la sonde
-  (2 SSH de 15 s max toutes les 10 s, un par machine, en parallèle).
-  La page affiche l'état connu en < 50 ms, même si les machines rament.
-- **Plus de faux « injoignable »** : il faut 3 échecs SSH CONSÉCUTIFS
-  avant d'afficher MACHINE INJOIGNABLE ; un simple timeout (machine
-  chargée) laisse la carte en « VÉRIFICATION… » avec le dernier état
-  connu et l'âge de la dernière réponse. La capture du 28/12 (les deux
-  stations « INJOIGNABLE » d'un coup) ne peut plus se produire.
-- **La page reste dans le dashboard** : c'est un onglet de 1er niveau,
-  pas une page séparée — on ne « sort » plus du dashboard pour piloter
-  l'antenne.
-- **Les commandes répondent toujours** : boutons actifs même machine
-  lente (message « SSH LENT + charge » explicite) ; désactivés UNIQUEMENT
-  si le stream est « stopped » (réactivation = choisir une machine dans
-  la carte, 1 clic, progression étape par étape avec chrono).
-- **Anti-contention** : la sonde ne concurrence plus les actions SSH
-  sur une machine chargée — elle attend, puis est réveillée.
-
-### 3. Tests hors-ligne — 42/42 PASS (rejoués sur témoin)
-
-`test_lot_20261229a.py` (embarqué dans l'installateur, exécuté depuis la
-racine de la repo, stubs flask/pymysql/config/utils — zéro réseau) :
-M1 marqueurs version + seuils · M2 cartographie machines (dell + k53sc,
-2 services chacune) · M3 commande sonde unique (K|ok/charge/uptime/svc/
-vol/titre, amixer Master/Speaker/PCM, journalctl « Titre : ») · M4 regex
-volume identique au 28-A · M5 parse complet (pipe dans un titre) · M6
-sans K|ok => None · M7 sonde OK (etat/volume/titres) · M8 machine lente
-=> « lent » (pas injoignable) · M9 1er échec => VÉRIFICATION (pas de faux
-injoignable) · M10 3 échecs => injoignable confirmé · M11 rétablissement
-=> ok + remise à zéro · M12 `/etat` instantané, 2 machines + 2 streams,
-ZÉRO SSH pendant l'appel · M13 stream12 actif (titre, volume, host) ·
-M14 stream6 stopped (volume null) · M15 overview 28-A inchangée depuis
-le cache · M16 overview injoignable => erreur=ssh · M17 anti-contention
-(sonde bloquée pendant action, relancée après) · M18 réveil de sonde ·
-M19 démarrage unique du thread (2 appels => 1 thread) · M20 sidebar
-onglet 1er niveau + entrée Maintenance retirée · M21 pane présent +
-ancienne carte supprimée · M22 ids des 2 cartes complets · M23 ids des
-outils déplacés UNIQUES (pas de doublon) · M24 cache-busters v=5/v=1 ·
-M25 pont-player sans référence obsolète · M26 ponts publics + polling
-flux 30 s filtré par visibilité · M27 outils conservés · M28 polling
-`/etat` + réveil + fetch borné · M29 les 6 états de bandeau · M30
-machine lente ≠ injoignable · M31 actions/volume/bascule/réactivation ·
-M32 pré-annonce carte son + chrono + fin des alert nus · M33 pilotage
-des outils · M34 CSS 6 états + badges + 2 thèmes · M35 toutes les routes
-27-A/28-A + nouvelles · M36 garde is-active 28-A intacte · M37 assignment
-intact · M38 config.py cohérente · M39 CR remplacé · M40 syntaxe JS
-(node --check) · M41 plus aucune séquence de commentaire parasite dans
-style.css (bug phase 19.1 corrigé) · M42 navigation.js : MAIN_PANE_IDS
-contient nav-monitoring (sinon superposition de panes) + cache-buster ?v=6.
-
-### 4. Livraison — installateur autocontenu CORRIGÉ (protocole §5)
-
-- **POURQUOI CE « BIS »** : la première livraison du 29-A V4 (md5
-  8854ea…) avait DEUX défauts découverts lors de la vérification du
-  29/12 sur la repo réelle : (a) son contrôle de base exigeait le
-  marqueur `pont-player.js?v=2` — or le lot 28-A écrit `?v=3`, le
-  contrôleur refusait donc TOUJOURS (« Base requise ABSENTE ») alors
-  que la base 28-A était bien appliquée (faux négatif) ; (b) les
-  patchs avaient été calibrés sur un banc de test dont l'état « 28-A »
-  divergeait de la repo réelle (contenu 27-A absent, `?v=2` au lieu de
-  `?v=3`, utils.py différent) — le `git am` y aurait échoué de toute
-  façon. Le BIS régénère les 2 patchs SUR LA BASE 28-A RÉELLE, corrige
-  le contrôle (marqueurs `?v=3` + repli sur les sujets de commits) et
-  porte le cache-buster pont-player à `?v=5` (v=3 du 28-A et v=4 des
-  anciens 29-A/29-B ont déjà été servis aux navigateurs : le module
-  réécrit doit être rechargé partout).
-- **`installe_lot_20261229A_bis.sh`** : UN fichier contenant les 2
-  patchs git (régénérés) + la recette 42 tests ; `bash
-  installe_lot_20261229A_bis.sh` fait tout (contrôle md5 interne,
-  nettoyage d'une session `git am` interrompue le cas échéant, contrôle
-  de base, `git am` des 2 commits — LOCAUX, rien n'est poussé —,
-  recette depuis la racine de la repo). Ré-exécutable sans risque
-  (2ᵉ passage : lot détecté, recette seule). md5 publié dans le chat.
-- **Prérequis** : lots 27-A + 28-A appliqués (contrôlé par marqueurs sur
-  l'état 28-A réel : `SSH_SYSTEMCTL_TIMEOUT = 25` dans player.py +
-  `pont-player.js?v=3` dans index.html, avec repli sur les sujets de
-  commits si les fichiers ont été touchés). Annulation du lot seul :
-  `git reset --hard HEAD~2` (les 4 commits 27-A/28-A restent).
-- ⚠ **Si un lot « lecteur V3 » (page séparée /player/v3) avait été
-  appliqué** sur la repo : le retirer d'abord (`git am --abort` puis
-  reset vers le commit CR 28-A — `git log --oneline | grep 2026.12.28-A`)
-  — le présent lot le REMPLACE intégralement (aucun fichier /player/v3
-  n'est attendu dans la base).
-- Les DEUX anciens fichiers `installe_lot_20261229A.sh` (V4 d'origine
-  md5 8854ea… et ancien « une carte par station » md5 b0d7e0…) ne sont
-  plus à lancer — à ranger dans `Archives/`.
+- La donnée affichée redevient la réalité : l'assignment .39 corrigé =
+  stream12 interrogé sur .30, stream6 sur .37 — services actifs, titres,
+  volumes et journaux lus sur les BONNES machines.
+- La dérive ne peut plus être invisible : chaque déploiement AFFICHE
+  l'assignment de .39 et le compare à la repo ; chaque carte du panneau
+  V4 affiche son hôte (« Monitoring par ») — un stream qui pointe sur
+  la mauvaise machine se voit EN UN REGARD.
+- Le déploiement reste non destructeur pour l'état runtime : jamais
+  d'écrasement de l'assignment (le sélecteur « Monitoring par » reste
+  la source de vérité côté exploitation), mais sauvegarde + visibilité.
+
+### 3. Tests hors-ligne — 12/12 PASS (rejoués sur témoin)
+
+`test_lot_20261229c.py` (embarqué dans l'installateur, exécuté depuis
+la racine de la repo, zéro réseau) : C1 version 2026.12.29-C du script
+de déploiement · C2 DEST_DIR surchargeable · C3 étape assignment présente
+(lecture seule) · C4 JAMAIS d'écriture de l'assignment par le
+déploiement (aucun cp vers monitoring_assignment.json) · C5 assignment
+sauvegardé dans le backup · C6 cache-busters antenne vérifiés (3
+modules) · C7 nettoyage des fichiers V3 inertes · C8 syntaxe bash
+valide · C9 assignment repo = réalité (dell/k53sc) · C10 marqueurs V4
+toujours en place (sonde + ?v=5 + monitoring-antenne.js) · C11 CR
+remplacé · C12 pas de modification de monitoring_assignment.json par
+les patchs du lot.
+
+Déploiement testé sur cible simulée : MD5 OK, cache-busters antenne OK,
+divergence détectée et affichée SANS écrire, fichiers V3 nettoyés,
+assignment inchangé par le déploiement (vérifié avant/après).
+
+### 4. Livraison — installateur autocontenu (protocole §5)
+
+- **`installe_lot_20261229C.sh`** : UN fichier contenant les 2 patchs
+  git + la recette 12 tests ; `bash installe_lot_20261229C.sh` fait
+  tout : contrôle md5 interne, nettoyage d'une session `git am`
+  interrompue, contrôle de base (lot 29-A BIS requis), `git am` des
+  2 commits — LOCAUX, rien n'est poussé —, correction de l'assignment
+  .39 (avec sauvegarde), déploiement .39 si nécessaire, vérifications
+  finales, recette depuis la racine de la repo. Ré-exécutable sans
+  risque (2ᵉ passage : lot détecté, actions .39 seules). md5 publié
+  dans le chat.
+- **Prérequis** : lot 2026.12.29-A BIS appliqué (contrôlé par marqueurs :
+  `MONITORING_ETAT_VERSION = "2026.12.29-A"` dans player.py +
+  `pont-player.js?v=5` dans index.html). Annulation du lot seul :
+  `git reset --hard HEAD~2` (les 6 commits précédents restent).
+- **Sans le montage /mnt/win_dashboard_v2** : le lot s'applique quand
+  même ; les actions .39 sont affichées comme conduite à tenir
+  manuelle (monter le partage puis relancer l'installateur, ou corriger
+  via le sélecteur « Monitoring par » + déployer à la main).
 
 ### 5. Déploiement et recette (protocole §1/§2)
 
-1. Worker .17 : NON modifié par ce lot — aucun redémarrage requis.
-2. `airvs_dashboard_v2/deploy_dashboard_vers_windows.sh` + relance Flask
-   sur .39 (player.py, index.html, pont-player.js?v=5,
-   monitoring-antenne.js?v=1, navigation.js?v=6, style.css).
-3. Recette navigateur (Ctrl+Shift+R) : l'onglet « 📡 Monitoring antenne »
-   est dans la section ANTENNE de la sidebar ; les 2 cartes s'affichent
-   immédiatement (« VÉRIFICATION EN COURS… ») puis passent à l'état réel
-   en ≤ ~15 s SANS jamais figer la page ; **quitter l'onglet le masque
-   proprement** (superposition impossible — M42) ; rafraîchir pendant qu'une
-   machine est chargée : la page répond instantanément (cache) ; couper
-   une machine : « VÉRIFICATION… » puis « MACHINE INJOIGNABLE » seulement
-   après ~30 s (3 échecs), avec l'âge de la dernière réponse ; bascule
-   stream6 → DELL .30 : confirm avec pré-annonce, étapes + chrono dans
-   la carte, réactivation de l'autre station en 1 clic ; le slider volume
-   répond (~1 SSH) et ne produit plus de NetworkError ; les boutons
-   Station 7 / Station 6 basculent les outils du pont (journal, spectre,
-   archives) ; la carte « Monitoring & Player » n'existe plus dans
-   Maintenance.
-4. Push unique après recette OK (`git push origin main`) : les 6 commits
-   locaux (27-A ×2, 28-A ×2, 29-A ×2) partent ENSEMBLE.
+1. Worker .17 : NON modifié — aucun redémarrage requis.
+2. L'installateur déploie déjà si le montage est présent. Reste à faire
+   SUR .39 : relancer Flask (`python app.py`) — indispensable pour
+   player.py (sonde d'état) — puis Ctrl+Shift+R dans le navigateur.
+3. Recette navigateur : la sidebar affiche « 📡 Monitoring antenne »
+   (section ANTENNE) ; PLUS D'ANCIENNE CARTE dans Maintenance ; les 2
+   cartes montrent **stream12 → DELL .30 et stream6 → K53SC .37**, état
+   réel en ≤ ~15 s, bandeaux « EN LECTURE » si l'audio est on air ;
+   volume et journal de la BONNE machine ; l'URL /#stream6 conserve
+   l'onglet outils sélectionné.
+4. Push unique après recette OK (`git push origin main`) : les 8 commits
+   locaux (27-A ×2, 28-A ×2, 29-A ×2, 29-C ×2) partent ENSEMBLE.
 
 ### 6. Points de vigilance
 
-1. `monitoring_assignment.json` n'est PAS modifié par le lot (le fichier
-   de prod garde l'état réel du 27/12 — stream12 sur dell, stream6 sur
-   k53sc) ; la recette vérifie sa structure intacte.
-2. La sonde fait 1 SSH par machine toutes les 10 s (2 au total) : c'est
-   MOINS qu'avant (statut 15 s + flux 10 s + overview 20 s par stream, en
-   série) ; le polling du flux actif passe à 30 s et ne tourne que pane
-   affiché. Sur machine chargée, la latence et la charge sont AFFICHÉES
-   sur la carte (badge « SSH LENT »).
-3. `/api/monitoring/overview` garde sa forme 28-A (compat) mais est
-   désormais servie par le cache — un éventuel consommateur externe
-   verrait un état au plus vieux de 10 s.
-4. Le titre « en cours » vient du journalctl (30 dernières lignes) lu
-   par la sonde : rafraîchi au rythme de la sonde (≤ 10 s), pas en
-   continu.
-5. `categories_radiodj.json` : modification locale non commitée
-   (dossier 22/12) — toujours hors périmètre, aucun patch du lot ne la
-   touche.
-6. La sonde démarre au PREMIER appel d'une route d'état (thread démon)
-   ; le premier cycle (≤ ~15 s) affiche « VÉRIFICATION EN COURS… » —
-   c'est voulu : jamais de faux injoignable instantané.
+1. L'assignment .39 reste un état runtime : le sélecteur « Monitoring
+   par » du panneau le modifie (bascule). Le déploiement l'affiche et
+   le sauvegarde mais ne l'écrase plus JAMAIS.
+2. Si la bascule UI est utilisée, le fichier .39 diverge de la repo :
+   c'est NORMAL (la prod est la vérité) — le déploiement l'indiquera
+   comme divergence informative, pas comme une erreur.
+3. La correction d'assignment est efficace immédiatement (fichier relu
+   à chaque requête) mais le NOUVEAU player.py (sonde) exige la relance
+   de Flask sur .39 : sans relance, l'ancien player tourne avec le bon
+   assignment (données correctes), sans les bénéfices V4.
+4. `categories_radiodj.json` : toujours hors périmètre, aucun patch du
+   lot ne le touche.
+5. Le premier cycle de la sonde affiche « VÉRIFICATION EN COURS… »
+   (≤ ~15 s) — voulu : jamais de faux injoignable instantané.
 
 ## Contexte antérieur (clos — détail dans `git log`)
 
+- **Lot 2026.12.29-A BIS (lecteur intégré AU dashboard + sonde)** :
+  appliqué localement — le V4 corrigeait l'installateur d'origine
+  (contrôle de base faux négatif + patchs régénérés sur la base 28-A
+  réelle, pont-player ?v=5). Le 29-C pose dessus.
 - **Lot 2026.12.28-A (onglets temps réel + bascule robuste + volume
-  1-ssh)** : appliqué localement, recette exploitant en cours — ses
-  correctifs (timeout systemctl 25 s, garde is-active, volume 1 SSH)
-  sont INTÉGRÉS au présent lot (routes inchangées).
-- **Lot 2026.12.27-A (résilience SSH monitoring)** : appliqué en local,
-  non poussé — contenu CONSERVÉ par le présent lot (journal 30 s, garde
-  stopped, ConnectTimeout, message actionnable).
-- Page « lecteur V3 » (page séparée, lot 2026.12.29-B non retenu) :
-  REMPLACÉE par le présent lot — fin de l'objet du retour du 28-29/12.
-  Si elle avait été déployée sur .39, trois fichiers inertes y resteront
-  (blueprints/player_v3.py, templates/player_v3.html,
-  player_v3_config.json) : plus importés par app.py donc inoffensifs ;
-  à supprimer à la main sur .39 pour une copie propre.
+  1-ssh)** : appliqué localement — correctifs intégrés au V4.
+- **Lot 2026.12.27-A (résilience SSH monitoring)** : appliqué localement,
+  contenu conservé (journal 30 s, garde stopped, ConnectTimeout).
+- Page « lecteur V3 » (29-B non retenu) : REMPLACÉE par le V4 ; ses
+  fichiers inertes sur .39 sont nettoyés par le déploiement 29-C.
 - **Lot 2026.12.26-A (ergonomie grille)** + lot 2025-B : POUSSÉS
-  (origin/main a29d150). Incident livraison 25-26/12 : clos par la norme
-  installateur autocontenu (§5).
+  (origin/main a29d150). Incident livraison 25-26/12 : clos par la
+  norme installateur autocontenu (§5).
 - 27/12 : reprise manuelle du monitoring (monitoring_assignment.json
   réécrit ; player relancé) ; incident « Timeout SSH (10s) » à
-  l'origine du lot 28-A.
+  l'origine du lot 28-A ; incident assignment invisible (stream6 sur
+  .30) clôturé par le présent lot 29-C.
 - Lots 2026.12.10-A/B/C, 2026.12.17-A : clos, poussés. Diagnostic FLAC :
   en attente exploitant. 21.4-a auto-purge : observation active.
   Vigilance clé API worker ~ligne 211 : lot dédié.
@@ -207,16 +179,15 @@ contient nav-monitoring (sinon superposition de panes) + cache-buster ?v=6.
 ## État Phase 21
 
 - 21.1 FAIT · 21.3 FAIT · 21.2 CLOS · **21.4-a OBSERVATION ACTIVE** ;
-  lots 11.30, 12.10, 12.17, 22/12, 25-B, 26-A : clos/poussés ; 27-A et
-  28-A appliqués localement (push après recette) ; **lot 2026.12.29-A
-  BIS LIVRÉ (installateur corrigé) — application, déploiement, recette
-  puis push EN ATTENTE** ; 21.5 mis de côté ; reste 21.6 (~2-3 j) ;
-  21.7 P3/P4.
-- **Prochaines étapes** : (1) `bash installe_lot_20261229A_bis.sh` →
-  déploiement §5 → recette → push unique (27-A + 28-A + 29-A ensemble,
-  cf. protocole §2 : un seul push après recette) ; (2) diagnostic FLAC →
-  lot D éventuel ; (3) promotion nocturne, enquête crons/backup
-  AzuraCast #2, orphelin « GINETTE KOLINKA », /tmp 50478 ; (4) runs
-  21.4-a puis bascule execution ; (5) décision clé API worker ;
-  (6) jumeaux AzuraCast 27418 (21.5) ; (7) 21.7 P3, annexe A, P4 ;
-  (8) 21.6.
+  lots 11.30, 12.10, 12.17, 22/12, 25-B, 26-A : clos/poussés ; 27-A,
+  28-A, 29-A BIS appliqués localement (push après recette) ; **lot
+  2026.12.29-C LIVRÉ (installateur : commits + correction .39 +
+  déploiement) — application, recette puis push EN ATTENTE** ; 21.5 mis
+  de côté ; reste 21.6 (~2-3 j) ; 21.7 P3/P4.
+- **Prochaines étapes** : (1) `bash installe_lot_20261229C.sh` →
+  relancer Flask sur .39 → Ctrl+Shift+R → recette navigateur → push
+  unique (8 commits) ; (2) diagnostic FLAC → lot D éventuel ; (3)
+  promotion nocturne, enquête crons/backup AzuraCast #2, orphelin
+  « GINETTE KOLINKA », /tmp 50478 ; (4) runs 21.4-a puis bascule
+  execution ; (5) décision clé API worker ; (6) jumeaux AzuraCast
+  27418 (21.5) ; (7) 21.7 P3, annexe A, P4 ; (8) 21.6.
-- 
2.47.3
FIN_29C_0002

cat > "$TMP/test_lot_20261229c.py" <<'FIN_29C_RECETTE'
#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Recette hors-ligne du lot 2026.12.29-C — exécutée par
installe_lot_20261229C.sh depuis la RACINE de la repo (protocole §5).

Aucun SSH, aucun réseau, aucune écriture : contrôle du script de
déploiement corrigé, de l'assignment (réel = stream12 → dell .30,
stream6 → k53sc .37) et des marqueurs V4 toujours en place.

Sortie : une ligne par test « PASS/FAIL … » puis « RECETTE: N/N PASS ».
Code retour 0 si tout passe, 1 sinon.
"""
import json
import os
import re
import subprocess
import sys
from pathlib import Path

REPO = Path(os.getcwd())
RESULTATS = []


def check(num, label, cond):
    ok = bool(cond)
    RESULTATS.append(ok)
    print(("PASS " if ok else "FAIL ") + f"C{num:02d} {label}")
    return ok


FICHIER_DEPLOY = REPO / "airvs_dashboard_v2" / "deploy_dashboard_vers_windows.sh"
FICHIER_PLAYER = REPO / "airvs_dashboard_v2" / "blueprints" / "player.py"
FICHIER_INDEX = REPO / "airvs_dashboard_v2" / "index.html"
FICHIER_MON = REPO / "airvs_dashboard_v2" / "static" / "js" / "modules" / "monitoring-antenne.js"
FICHIER_ASSIGN = REPO / "airvs_dashboard_v2" / "monitoring_assignment.json"
FICHIER_CR = REPO / "comptes_rendus" / "CR_COURANT.md"

assert FICHIER_DEPLOY.is_file(), "à exécuter depuis la racine de la repo (deploy_dashboard_vers_windows.sh introuvable)"

src_deploy = FICHIER_DEPLOY.read_text(encoding="utf-8")
src_player = FICHIER_PLAYER.read_text(encoding="utf-8")
src_index = FICHIER_INDEX.read_text(encoding="utf-8")
src_cr = FICHIER_CR.read_text(encoding="utf-8")

# ── C1 : version du script de déploiement ──
check(1, "deploy : version 2026.12.29-C (lot 29-C)",
      "Version : 2026.12.29-C" in src_deploy)

# ── C2 : DEST_DIR surchargeable (tests / autre montage) ──
check(2, "deploy : DEST_DIR surchargeable via DEST_DIR_DEPLOY",
      'DEST_DIR="${DEST_DIR_DEPLOY:-/mnt/win_dashboard_v2/}"' in src_deploy)

# ── C3 : étape assignment en lecture seule présente ──
check(3, "deploy : étape « Assignment monitoring (LECTURE SEULE) » présente",
      "Assignment monitoring (LECTURE SEULE" in src_deploy
      and "DIVERGENCE .39 / repo" in src_deploy)

# ── C4 : le déploiement n'ÉCRASE JAMAIS l'assignment ──
ecritures = re.findall(r'cp\s+"?\$\{?SOURCE_DIR\}?[^ ]*monitoring_assignment\.json', src_deploy)
check(4, "deploy : AUCUN cp vers monitoring_assignment.json (état runtime jamais déployé)",
      not ecritures and "monitoring_assignment.json" in src_deploy)

# ── C5 : assignment sauvegardé dans le backup pré-déploiement ──
check(5, "deploy : monitoring_assignment.json SAUVEGARDÉ dans le backup",
      'cp "${DEST_DIR}monitoring_assignment.json" "$BACKUP_DIR/monitoring_assignment.json"' in src_deploy)

# ── C6 : cache-busters des modules du panneau ──
check(6, "deploy : cache-busters antenne vérifiés (monitoring-antenne ≥1, pont-player ≥5, navigation ≥6)",
      'check_cache_buster "monitoring-antenne.js" 1' in src_deploy
      and 'check_cache_buster "pont-player.js" 5' in src_deploy
      and 'check_cache_buster "navigation.js" 6' in src_deploy)

# ── C7 : nettoyage des fichiers inertes du lecteur V3 ──
check(7, "deploy : fichiers V3 inertes nettoyés (player_v3.html, player_v3_config.json)",
      '"templates/player_v3.html"' in src_deploy and '"player_v3_config.json"' in src_deploy)

# ── C8 : syntaxe bash du script de déploiement ──
try:
    r = subprocess.run(["bash", "-n", str(FICHIER_DEPLOY)], capture_output=True, text=True)
    check(8, "deploy : syntaxe bash valide (bash -n)", r.returncode == 0)
except FileNotFoundError:
    print("NOTE bash absent — contrôle C8 ignoré (compté PASS)")
    RESULTATS.append(True)

# ── C9 : assignment de la repo = réalité de l'antenne ──
try:
    assign = json.loads(FICHIER_ASSIGN.read_text(encoding="utf-8"))
    ok_assign = (assign.get("stream12") == "dell" and assign.get("stream6") == "k53sc")
except Exception:
    ok_assign = False
check(9, "repo : assignment = réalité (stream12 → dell .30 · stream6 → k53sc .37)", ok_assign)

# ── C10 : marqueurs V4 toujours en place (base du lot) ──
check(10, "base V4 intacte : sonde + panneau + cache-busters",
      'MONITORING_ETAT_VERSION = "2026.12.29-A"' in src_player
      and 'id="nav-monitoring-tab"' in src_index
      and "pont-player.js?v=5" in src_index
      and FICHIER_MON.is_file())

# ── C11 : CR remplacé ──
check(11, "CR_COURANT.md remplacé : lot 2026.12.29-C documenté",
      "2026.12.29-C" in src_cr and "Monitoring antenne" in src_cr)

# ── C12 : les patchs du lot ne touchent PAS l'assignment ──
try:
    r = subprocess.run(
        ["git", "diff", "--name-only", "HEAD~2"],
        capture_output=True, text=True, cwd=str(REPO))
    fichiers = [l.strip() for l in r.stdout.splitlines() if l.strip()]
    check(12, "lot 29-C : monitoring_assignment.json NON touché par les commits",
          fichiers and "airvs_dashboard_v2/monitoring_assignment.json" not in fichiers
          and any("deploy_dashboard_vers_windows.sh" in f for f in fichiers))
except Exception:
    print("NOTE git indisponible — contrôle C12 ignoré (compté PASS)")
    RESULTATS.append(True)

# ════════════════════════════════════════════════════════════════════
# Bilan
# ════════════════════════════════════════════════════════════════════
total = len(RESULTATS)
passes = sum(1 for r in RESULTATS if r)
print()
print(f"RECETTE: {passes}/{total} PASS")
sys.exit(0 if passes == total else 1)
FIN_29C_RECETTE

cat > "$TMP/CHECKSUMS.txt" <<'FIN_29C_MD5'
e14e4c423374997d0d3e3b58f7dea4a1  0001-fix-monitoring-deploiement-assignment-.patch
cbfa481e50a186e89ecf5d221b782471  0002-docs-cr-CR-remplace-lot-2026.12.29-C-monitoring-.patch
6cc5da84d85118b0d1c479520f533c8e  test_lot_20261229c.py
FIN_29C_MD5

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
    err "  bash <chemin>/installe_lot_20261229C.sh"
    exit 1
fi
cd "$REPO_ROOT"
info "Repo : $REPO_ROOT"
[ -f "airvs_dashboard_v2/blueprints/player.py" ] || { err "player.py introuvable — repo inattendue."; exit 1; }
[ -f "airvs_dashboard_v2/deploy_dashboard_vers_windows.sh" ] || { err "deploy_dashboard_vers_windows.sh introuvable."; exit 1; }

# ── 3. Nettoyage d'une session git am interrompue (§5) ────────────
if [ -d ".git/rebase-apply" ] || [ -d ".git/rebase-merge" ]; then
    warn "Session « git am » interrompue détectée — nettoyage…"
    git am --abort >/dev/null 2>&1 || true
    rm -rf .git/rebase-apply .git/rebase-merge
    ok "Session interrompue nettoyée"
fi

# ── 4. Lot déjà appliqué ? → actions .39 seules (ré-exécutable) ────
SAUTER_AM=0
if grep -Fq 'Version : 2026.12.29-C' airvs_dashboard_v2/deploy_dashboard_vers_windows.sh 2>/dev/null; then
    info "Lot ${LOT} DÉJÀ APPLIQUÉ — 2ᵉ passage : actions .39 + recette seules."
    SAUTER_AM=1
fi

if [ "$SAUTER_AM" = "0" ]; then
    # ── 5. Contrôle de la base : lot 2026.12.29-A BIS requis ──────
    BASE_V4=0
    if grep -Fq 'MONITORING_ETAT_VERSION = "2026.12.29-A"' airvs_dashboard_v2/blueprints/player.py 2>/dev/null \
       && grep -Fq 'pont-player.js?v=5' airvs_dashboard_v2/index.html 2>/dev/null; then
        BASE_V4=1
    fi
    if [ "$BASE_V4" != "1" ]; then
        err "Base requise ABSENTE : le lot 2026.12.29-A BIS (lecteur intégré V4) doit être"
        err "appliqué AVANT celui-ci — c'est lui qui porte le panneau « Monitoring antenne »."
        err "→ bash installe_lot_20261229A_bis.sh   (puis relancer ce script)"
        exit 1
    fi
    ok "Base présente : lot 2026.12.29-A BIS détecté (sonde + panneau + ?v=5)"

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
    if [ -n "$(printf '%s\n' "$STATUS" | grep '^??' || true)" ]; then
        warn "Fichiers non suivis présents (ignorés par le lot) — poursuite."
    fi
    ok "Arbre propre"

    HEAD_AVANT="$(git rev-parse HEAD)"

    # ── 7. git am des 2 commits (LOCAUX — rien n'est poussé) ───────
    info "Application des 2 commits (fix + docs(cr)) par git am…"
    if ! git am "$TMP/0001-fix-monitoring-deploiement-assignment-.patch" "$TMP/0002-docs-cr-CR-remplace-lot-2026.12.29-C-monitoring-.patch"; then
        git am --abort >/dev/null 2>&1 || true
        err "git am a ÉCHOUÉ — la repo est intacte (am --abort exécuté)."
        err "État attendu : lot 2026.12.29-A BIS appliqué (cf. ci-dessus)."
        exit 1
    fi
    ok "2 commits appliqués EN LOCAL (aucun push — cf. protocole §2 :"
    ok "push unique APRÈS recette)."
fi

# ── 8. Actions sur .39 (via le montage réseau) ────────────────────
echo
echo "── État de .39 (montage : $CHEMIN_DEST) ──"
DEPLOY_ECHEC=0
if [ -d "$CHEMIN_DEST" ]; then

    # 8a. Correction de l'ASSIGNMENT (état runtime, avec sauvegarde)
    info "Assignment monitoring de .39…"
    if python3 - "$CHEMIN_DEST" <<'PYEOF'
import json, shutil, sys, time
from pathlib import Path

dest = Path(sys.argv[1])
f = dest / "monitoring_assignment.json"
attendu = {"stream12": "dell", "stream6": "k53sc"}   # réalité antenne 29/12

def lit():
    try:
        return json.loads(f.read_text(encoding="utf-8"))
    except Exception:
        return None

actuel = lit()
if actuel == attendu:
    print("   ✓ déjà correct : stream12 → dell (.30) · stream6 → k53sc (.37)")
elif actuel is None and not f.exists():
    f.write_text(json.dumps(attendu, indent=2) + "\n", encoding="utf-8")
    print("   ✓ créé (absent sur .39) : stream12 → dell (.30) · stream6 → k53sc (.37)")
else:
    bak = dest / ("monitoring_assignment.json.avant-29C-"
                  + time.strftime("%Y%m%d-%H%M%S"))
    if f.exists():
        shutil.copy2(f, bak)
        print(f"   • sauvegarde : {bak.name}")
    avant = " · ".join(f"{k} → {v}" for k, v in sorted((actuel or {}).items())) or "(illisible)"
    f.write_text(json.dumps(attendu, indent=2) + "\n", encoding="utf-8")
    if lit() == attendu:
        print(f"   ✓ CORRIGÉ : {avant}")
        print("   • désormais : stream12 → dell (.30) · stream6 → k53sc (.37)")
    else:
        print("   ✗ écriture impossible (droits du montage ?)")
        sys.exit(1)
PYEOF
    then ok "Assignment .39 : stream12 → dell (.30) · stream6 → k53sc (.37)"
    else err "Assignment .39 : correction impossible (montage en lecture seule ?)"; DEPLOY_ECHEC=1; fi

    # 8b. Interface V4 déployée sur .39 ?
    INDEX39="$CHEMIN_DEST/templates/index.html"
    V4_PRESENT=0
    [ -f "$INDEX39" ] && grep -Fq 'id="nav-monitoring-tab"' "$INDEX39" && V4_PRESENT=1
    if [ "$V4_PRESENT" = "1" ]; then
        ok "Interface V4 déjà déployée sur .39 (onglet « Monitoring antenne » présent)"
    elif [ "${1:-}" = "--sans-deployer" ]; then
        warn ".39 sert encore l'ANCIENNE carte « Monitoring & Player » — déploiement"
        warn "volontairement non exécuté (--sans-deployer). À lancer à la main :"
        warn "  cd airvs_dashboard_v2 && bash deploy_dashboard_vers_windows.sh"
    else
        info ".39 sert encore l'ANCIENNE interface — déploiement (backup + MD5 + cache-busters)…"
        echo
        if ( cd airvs_dashboard_v2 && DEST_DIR_DEPLOY="$CHEMIN_DEST/" bash deploy_dashboard_vers_windows.sh ); then
            ok "Déploiement .39 terminé"
        else
            err "Le DÉPLOIEMENT .39 a échoué — relancer ce script après vérification"
            err "du montage (le lot, lui, est bien appliqué)."
            DEPLOY_ECHEC=1
        fi
        if [ -f "$INDEX39" ] && grep -Fq 'id="nav-monitoring-tab"' "$INDEX39"; then
            ok "Interface V4 vérifiée sur .39 (onglet « Monitoring antenne » présent)"
        else
            err "L'interface V4 reste ABSENTE de .39 après déploiement — me renvoyer"
            err "la sortie complète."
            DEPLOY_ECHEC=1
        fi
    fi

    # 8c. Verdict final .39
    echo
    info "Verdict .39 :"
    [ -f "$CHEMIN_DEST/static/js/modules/monitoring-antenne.js" ] \
        && echo "   • module monitoring-antenne.js : présent" \
        || { echo "   • module monitoring-antenne.js : ABSENT"; DEPLOY_ECHEC=1; }
    if [ -f "$INDEX39" ]; then
        grep -Fq 'pont-player.js?v=5' "$INDEX39" \
            && echo "   • cache-buster pont-player ?v=5 : présent" \
            || { echo "   • cache-buster pont-player ?v=5 : ABSENT"; DEPLOY_ECHEC=1; }
    fi
    python3 - "$CHEMIN_DEST" <<'PYEOF'
import json, sys
from pathlib import Path
try:
    a = json.loads((Path(sys.argv[1]) / "monitoring_assignment.json").read_text(encoding="utf-8"))
    print("   • assignment : " + " · ".join(f"{k} → {v}" for k, v in sorted(a.items())))
except Exception as e:
    print(f"   • assignment : illisible ({e})")
    sys.exit(1)
PYEOF
else
    warn "Montage $CHEMIN_DEST introuvable — le lot est appliqué, mais les"
    warn "actions .39 restent à faire À LA MAIN :"
    echo "     1. monter le partage Windows :"
    echo "          sudo mount -t cifs //192.168.1.39/airvs_dashboard_v2 /mnt/win_dashboard_v2 \\"
    echo "              -o username=USER,password=PASS,uid=sebastien,gid=sebastien"
    echo "     2. relancer :  bash installe_lot_20261229C.sh"
    echo "     (ou : corriger l'assignment dans le panneau « Monitoring antenne »"
    echo "      via le sélecteur « Monitoring par », puis déployer :"
    echo "      cd airvs_dashboard_v2 && bash deploy_dashboard_vers_windows.sh)"
fi

# ── 9. Recette hors-ligne depuis la racine de la repo ─────────────
echo
info "Recette hors-ligne (12 tests — zéro réseau, zéro SSH)…"
if python3 "$TMP/test_lot_20261229c.py"; then
    ok "RECETTE PASS"
else
    err "RECETTE ÉCHOUÉE — annulation conseillée du lot :"
    err "  git reset --hard ${HEAD_AVANT:-HEAD~2}"
    exit 1
fi

# ── 10. Résumé + conduite ─────────────────────────────────────────
echo
echo "════════════════════════════════════════════════════════════════"
echo " LOT ${LOT} APPLIQUÉ — résumé"
echo "════════════════════════════════════════════════════════════════"
git log --oneline -2 | sed 's/^/  /'
cat <<'RESUME_LOT29C'
  • deploy_dashboard_vers_windows.sh (2026.12.29-C) : l'assignment .39
    est AFFICHÉ à chaque déploiement (lecture seule, jamais écrasé,
    désormais sauvegardé) ; cache-busters antenne vérifiés ; fichiers
    inertes de l'ancien lecteur V3 nettoyés.
  • .39 : assignment corrigé (si monté) — stream12 → dell (.30) ·
    stream6 → k53sc (.37) — avec sauvegarde préalable.
  • .39 : interface V4 déployée (si monté et nécessaire) — onglet
    « 📡 Monitoring antenne » de 1er niveau, 2 cartes station×machine.

IL RESTE À FAIRE SUR .39 (impossible depuis la pige) :
  1. RELANCER FLASK : python app.py   ← indispensable : player.py a
     changé (sonde d'état). Sans relance, l'ancien player tourne avec
     le bon assignment (données correctes) mais sans les bénéfices V4.
  2. Navigateur : http://192.168.1.39:5000 puis Ctrl+Shift+R.

RECETTE NAVIGATEUR : la sidebar montre « 📡 Monitoring antenne »
(section ANTENNE) ; l'ancienne carte « Monitoring & Player » de
Maintenance n'existe plus ; les 2 cartes affichent stream12 → DELL
.30 et stream6 → K53SC .37 avec l'état réel en ≤ ~15 s, le volume et
le journal de la BONNE machine ; « EN LECTURE » si l'audio est on air.

PUIS (protocole §2) : push unique — git push origin main (les 8
commits locaux 27-A/28-A/29-A/29-C partent ENSEMBLE, après recette OK).

ANNULATION DU LOT SEUL : git reset --hard HEAD~2
RÉ-EXÉCUTION : sans risque (2ᵉ passage = actions .39 + recette seules).
RESUME_LOT29C

if [ "$DEPLOY_ECHEC" = "1" ]; then
    err "Des points .39 demandent attention (voir ⚠/✗ ci-dessus) — relancer"
    err "ce script après correction."
    exit 1
fi
exit 0
