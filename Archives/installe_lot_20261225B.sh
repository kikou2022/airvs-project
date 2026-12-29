#!/usr/bin/env bash
# ============================================================================
#  INSTALLEUR AUTOCONTENU — Lot 2026.12.25-B « horloge 24 h + thème noir »
# ----------------------------------------------------------------------------
#  CE FICHIER CONTIENT TOUT : les 2 patchs git + la recette (60 tests).
#  Rien d'autre à télécharger. Rien à extraire. Aucun dossier de lot requis.
#
#  Usage  : bash installe_lot_20261225B.sh [chemin-de-la-repo]
#  Défaut : ~/Documents/Projets_2026/Projet_AIRVS/dashboard
#
#  Il exécute les étapes ①-④ du LISEZMOI v2 (contrôle d'intégrité, contrôle
#  de base, application des 2 commits — LOCAUX, rien n'est poussé —, recette).
#  Les étapes ⑤⑥⑧ (worker .17, dashboard .39, recette navigateur, push)
#  restent les vôtres. Ré-exécutable sans risque (2e passage : détecté, sauté).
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

echo "== [3/5] contrôle de la base (les 3 commits du 22/12 poussés) =="
BASE_OK=0
git log --format=%s | grep -q "date_export ISO" && BASE_OK=1
if [ "$BASE_OK" = "0" ]; then
    { [ -f airvs_worker/generateur_grille_sequences.py ] \
      && grep -q "airvs_sequences_cache" airvs_worker/worker_ubuntu.py 2>/dev/null; } \
        && BASE_OK=1
fi
[ "$BASE_OK" = "1" ] \
    || die "base inattendue — ni le commit « fix(sequences): date_export ISO -> DATETIME » ni la fonctionnalité Séquences du 22/12 ne sont présents. Faites : git checkout main && git pull, puis relancez"
if git log --format=%s | grep -q "theme sombre Bootstrap"; then
    DEJA=1
    echo "   base OK — le lot est DÉJÀ appliqué : passage direct à la recette"
else
    echo "   base OK — HEAD : $(git log --oneline -1)"
fi

echo "== [4/5] écriture des fichiers embarqués + contrôle md5 =="
TMP="$(mktemp -d /tmp/lot25b.XXXXXX)" || die "mktemp impossible"
trap 'rm -rf "$TMP"' EXIT
cat > "$TMP/0001.patch" <<'FIN_EMBARQUE_0001'
From 6d6ecd0dc1734c1a045cb6f55238d9436a791251 Mon Sep 17 00:00:00 2001
From: Z User <z@container>
Date: Fri, 25 Dec 2026 15:47:03 +0000
Subject: feat(sequences): horloge 24 h + theme sombre Bootstrap + garde
 generateur
MIME-Version: 1.0
Content-Type: text/plain; charset=UTF-8
Content-Transfer-Encoding: 8bit

- generateur v2026.12.25-B : vue HORLOGE par defaut (cadran 24 h en
  tranches / anneaux par type / lignes horaires, pictogrammes par
  famille, cloches TOTH, arc relais mercredi, aiguille « maintenant »),
  theme sombre Bootstrap 5 embarque (fond slate-900 #0F172A, aucune
  dependance reseau), noms des jours ENTIERS partout, info-bulles
  explicites (fenetre du predicat : declenchement au DEBUT puis lecture
  continue / instant / sommet horaire TOTH superpose / relais
  schedule_switch) identiques dans les trois modes
- worker : GARDE GENERATEUR — le md5-skip compare AUSSI meta
  'generateur' du cache a VERSION_GENERATEUR : sans cela, un cache ecrit
  par l'ancienne version du generateur serait conserve (le .liq source
  ne changeant pas) et la nouvelle grille n'apparaitrait jamais
- worker : SELECT source_md5, meta ; meta 'generateur' stockee a
  l'UPSERT ; _version_generateur() (import sans effet de bord) ;
  WORKER_VERSION 2026.12.25-B ; WORKER_VERSION_ATTENDUE aligne (config.py)
- dashboard : page de substitution et iframe #seq-iframe sur fond
  slate-900 #0f172a (homogene avec le chrome du dashboard)
- API du generateur inchangee (construire_donnees/construire_html/CLI)
---
 airvs_dashboard_v2/blueprints/sequences.py  |   4 +-
 airvs_dashboard_v2/config.py                |   2 +-
 airvs_dashboard_v2/index.html               |   2 +-
 airvs_worker/generateur_grille_sequences.py | 717 +++++++++++++++++---
 airvs_worker/worker_ubuntu.py               |  43 +-
 5 files changed, 653 insertions(+), 115 deletions(-)

diff --git a/airvs_dashboard_v2/blueprints/sequences.py b/airvs_dashboard_v2/blueprints/sequences.py
index be4fd81..a10814f 100644
--- a/airvs_dashboard_v2/blueprints/sequences.py
+++ b/airvs_dashboard_v2/blueprints/sequences.py
@@ -86,8 +86,8 @@ def _page_message(titre):
     """Petite page HTML de substitution pour l'iframe (message unique)."""
     return (
         "<!doctype html><html><head><meta charset='utf-8'>"
-        "<style>body{font-family:sans-serif;padding:2rem;color:#334155;"
-        "background:#f8fafc}</style></head><body>"
+        "<style>body{font-family:sans-serif;padding:2rem;color:#E2E8F0;"
+        "background:#0F172A}</style></head><body>"
         f"<p>{titre}</p></body></html>"
     )
 
diff --git a/airvs_dashboard_v2/config.py b/airvs_dashboard_v2/config.py
index 51e84e8..c75b88a 100644
--- a/airvs_dashboard_v2/config.py
+++ b/airvs_dashboard_v2/config.py
@@ -267,7 +267,7 @@
 # Worker
 # ═══════════════════════════════════════════════════════════════════════
 
-WORKER_VERSION_ATTENDUE = os.getenv('WORKER_VERSION_ATTENDUE', '2026.12.22-A')  # 2026.12.22-A : onglet Séquences — export Liquidsoap en lecture pure (serveur dédié OVH), grille en cache airvs_sequences_cache, tâche SEQUENCES_REGEN + contrôle auto 1x/jour 8h-20h md5-skip (lot 2026.12.22-A). 2026.12.17-A : promotion multi-heures piges→podcast (Début/Fin en heures réelles, concat fichiers horaires, garde-fou taille — lot 2026.12.17-A). 2026.11.28-A : FIX propagation AzuraCast (lecture obligatoire avant PUT, re-résolution si média 404, custom_fields en chaînes — HTTP 500 TypeError tâche #46969). 2026.11.27-A : HOTFIX genre (colonne songs.genre inexistante — RadioDJ v2 = songs.id_genre → table genre ; modal Métadonnées). 2026.11.26-A : 21.7 P2 tâche METADATA_UPDATE (modal édition média, SQL d'abord puis PUT delta par canal). 2026.11.25-A : Lot 21.2 : opérations retour (R2 move inter-playlists, R4 vidage playlist, R5 renommage fichier) + résolution media_id mutualisée (cache mapping). 2026.11.24-B : 21.4-a : auto-purge RETIRED (cron 1x/j + GF4, observation/execution, garde resync REMOVED). Historique : 2026.11.23-A (D4-a bis : cycle quotidien SYNCHRO_DIFFUSION avec rattrapage au démarrage), 2026.11.22-A (T2 SYNCHRO_DIFFUSION), + Phase 21.3 : rotation éditoriale (mapping + preview/execute) + regen miroir, C : hotfix cleanup orphelines
+WORKER_VERSION_ATTENDUE = os.getenv('WORKER_VERSION_ATTENDUE', '2026.12.25-B')  # 2026.12.25-B : horloge 24 h + thème sombre + garde générateur (lot 2026.12.25-B). Historique : 2026.12.22-A : onglet Séquences — export Liquidsoap en lecture pure (serveur dédié OVH), grille en cache airvs_sequences_cache, tâche SEQUENCES_REGEN + contrôle auto 1x/jour 8h-20h md5-skip (lot 2026.12.22-A). 2026.12.17-A : promotion multi-heures piges→podcast (Début/Fin en heures réelles, concat fichiers horaires, garde-fou taille — lot 2026.12.17-A). 2026.11.28-A : FIX propagation AzuraCast (lecture obligatoire avant PUT, re-résolution si média 404, custom_fields en chaînes — HTTP 500 TypeError tâche #46969). 2026.11.27-A : HOTFIX genre (colonne songs.genre inexistante — RadioDJ v2 = songs.id_genre → table genre ; modal Métadonnées). 2026.11.26-A : 21.7 P2 tâche METADATA_UPDATE (modal édition média, SQL d'abord puis PUT delta par canal). 2026.11.25-A : Lot 21.2 : opérations retour (R2 move inter-playlists, R4 vidage playlist, R5 renommage fichier) + résolution media_id mutualisée (cache mapping). 2026.11.24-B : 21.4-a : auto-purge RETIRED (cron 1x/j + GF4, observation/execution, garde resync REMOVED). Historique : 2026.11.23-A (D4-a bis : cycle quotidien SYNCHRO_DIFFUSION avec rattrapage au démarrage), 2026.11.22-A (T2 SYNCHRO_DIFFUSION), + Phase 21.3 : rotation éditoriale (mapping + preview/execute) + regen miroir, C : hotfix cleanup orphelines
 
 
 # ═══════════════════════════════════════════════════════════════════════
diff --git a/airvs_dashboard_v2/index.html b/airvs_dashboard_v2/index.html
index 974dca6..f98f341 100755
--- a/airvs_dashboard_v2/index.html
+++ b/airvs_dashboard_v2/index.html
@@ -4295,7 +4295,7 @@
                 <!-- Grille (page autonome servie par le cache worker) -->
                 <iframe id="seq-iframe" title="Grille des séquences"
                         src="/api/sequences/grille"
-                        style="width: 100%; height: calc(100vh - 250px); min-height: 480px; border: 1px solid rgba(148,163,184,0.35); border-radius: 6px; background: #fff;">
+                        style="width: 100%; height: calc(100vh - 250px); min-height: 480px; border: 1px solid rgba(148,163,184,0.35); border-radius: 6px; background: #0f172a;">
                 </iframe>
             </div>
 
diff --git a/airvs_worker/generateur_grille_sequences.py b/airvs_worker/generateur_grille_sequences.py
index 0625614..f5d7c49 100755
--- a/airvs_worker/generateur_grille_sequences.py
+++ b/airvs_worker/generateur_grille_sequences.py
@@ -7,7 +7,14 @@ Générateur de grille de visualisation des séquences — AIRVS 2025-2 (AzuraCa
 Analyse un script Liquidsoap de séquences OU l'EXPORT COMPLET de la station
 (liquidsoap_airvs_2025-2.liq exporté par AzuraCast — détection automatique)
 et produit une page HTML AUTONOME (aucune dépendance, aucun accès réseau,
-aucun CDN) qui visualise :
+aucun CDN — sous-ensemble de styles Bootstrap 5 sombre INTÉGRÉ, calqué sur le
+chrome sombre du dashboard AIRVS : fond slate-900, cartes slate-800, texte
+slate-200) qui visualise :
+
+  - l'HORLOGE   : le jour en cadran 24 h en tranches (une tranche = la fenêtre
+                  du prédicat thread.when, pictogramme par famille), ANNEAUX par
+                  type (un anneau par famille) et LIGNES horaires — trois modes
+                  de lecture du même jour ;
 
   - la SEMAINE  : matrice jours x heures de présence des séquences ;
   - la JOURNÉE  : timeline 24 h, une lane par séquence (fenêtres et instants) ;
@@ -71,8 +78,11 @@ Méthode :
     5. Assemble la page HTML avec les données embarquées en JSON.
 
 Granularité de la visualisation : LA MINUTE (celle des prédicats du script).
-Les fenêtres affichées sont celles des prédicats thread.when ; la durée réelle
-de diffusion d'une séquence dépend des pistes tirées (séquences continues).
+Les fenêtres affichées (arcs, rectangles, blocs) sont celles des prédicats
+thread.when : le déclencheur tire au DÉBUT de chaque fenêtre (predicate.activates
+se déclenche sur la transition faux → vrai), puis la séquence joue en continu
+jusqu'à épuisement de sa file. Les points et cloches de l'horloge sont des
+instants : le prédicat ne devient vrai qu'à cette minute précise.
 
 Le case 2 (anti-doublons) n'est pas représenté : il agit au moment des push,
 pas sur des créneaux horaires.
@@ -87,24 +97,50 @@ import sys
 from datetime import datetime
 from pathlib import Path
 
+VERSION_GENERATEUR = "2026.12.25-B"   # horloge 24 h + thème sombre Bootstrap
+
 JOURS = {1: "Lundi", 2: "Mardi", 3: "Mercredi", 4: "Jeudi",
          5: "Vendredi", 6: "Samedi", 7: "Dimanche"}
 JOURS_COURT = {1: "LUN", 2: "MAR", 3: "MER", 4: "JEU",
                5: "VEN", 6: "SAM", 7: "DIM"}
 
 # ------------------------------------------------------------------ familles
+# code : sigle affiché sur les tranches / lanes · picto : symbole SVG embarqué
+# groupe : regroupement de la légende (horloge) · desc : panneau de détail
 FAMILLES = {
-    "id_musique": {"label": "ID MUSIQUE / TOP 20", "couleur": "#0077BB"},
-    "music_bag": {"label": "MUSIC BAG", "couleur": "#33BBEE"},
-    "special": {"label": "PROMO SPECIAL", "couleur": "#EE7733"},
-    "live_event": {"label": "LIVE CONCERT / EVENT", "couleur": "#009988"},
-    "event_hebdo": {"label": "EVENT HEBDO", "couleur": "#CC3311"},
-    "annee": {"label": "PROMO ANNEE", "couleur": "#EE3377"},
-    "special_2": {"label": "PROMO SPECIAL 2", "couleur": "#AA3377"},
-    "toth": {"label": "TOP HORAIRE (TOTH)", "couleur": "#D97706"},
-    "relais": {"label": "RELAIS MERCREDI (flux distant)", "couleur": "#7C3AED"},
-    "rotation": {"label": "Rotation générale (AutoDJ)", "couleur": "#94A3B8"},
-    "autre": {"label": "AUTRE", "couleur": "#6B7280"},
+    "id_musique": {"label": "ID MUSIQUE / TOP 20", "couleur": "#0077BB",
+        "code": "ID20", "picto": "note", "groupe": "Musique",
+        "desc": "Jingles d'identité et lancements du TOP 20 — ponctuels réguliers dans la journée."},
+    "music_bag": {"label": "MUSIC BAG", "couleur": "#33BBEE",
+        "code": "BAG", "picto": "sac", "groupe": "Musique",
+        "desc": "Bloc musical continu tiré du sac MUSIC BAG."},
+    "special": {"label": "PROMO SPECIAL", "couleur": "#EE7733",
+        "code": "PRO", "picto": "mega", "groupe": "Promo",
+        "desc": "Promotion spéciale planifiée : fenêtre horaire et déclenchements réguliers."},
+    "live_event": {"label": "LIVE CONCERT / EVENT", "couleur": "#009988",
+        "code": "LIVE", "picto": "micro", "groupe": "Événement",
+        "desc": "Concert ou évènement en direct : bloc long, plutôt en soirée."},
+    "event_hebdo": {"label": "EVENT HEBDO", "couleur": "#CC3311",
+        "code": "HEB", "picto": "micro", "groupe": "Événement",
+        "desc": "Rendez-vous hebdomadaire fixe."},
+    "annee": {"label": "PROMO ANNEE", "couleur": "#EE3377",
+        "code": "ANN", "picto": "mega", "groupe": "Promo",
+        "desc": "Promotion annuelle thématique (année musicale mise en avant)."},
+    "special_2": {"label": "PROMO SPECIAL 2", "couleur": "#AA3377",
+        "code": "PRO2", "picto": "mega", "groupe": "Promo",
+        "desc": "Seconde promotion spéciale de la journée."},
+    "toth": {"label": "TOP HORAIRE (TOTH)", "couleur": "#D97706",
+        "code": "TOTH", "picto": "cloche", "groupe": "Signal",
+        "desc": "Jingle du sommet horaire : superposé au flux (smooth_add) à chaque heure pile."},
+    "relais": {"label": "RELAIS MERCREDI (flux distant)", "couleur": "#7C3AED",
+        "code": "REL", "picto": "sat", "groupe": "Technique",
+        "desc": "Relais du flux distant le mercredi — remplace toute la radio interne."},
+    "rotation": {"label": "Rotation générale (AutoDJ)", "couleur": "#94A3B8",
+        "code": "ADJ", "picto": "engr", "groupe": "Technique",
+        "desc": "Rotation générale AutoDJ : fond sonore en continu (source nextsong, API AzuraCast)."},
+    "autre": {"label": "AUTRE", "couleur": "#6B7280",
+        "code": "AUT", "picto": "note", "groupe": "Autre",
+        "desc": "Déclencheur hors familles connues du script."},
 }
 # familles présentes dans la chaîne fallback du script (priorité 1..7) ;
 # toth/relais/rotation : hors échelle (superposition / switch / fond sonore)
@@ -941,11 +977,12 @@ def construire_donnees(chemin_liq, m3u_dir=None, titre=None):
         d["nb_occ"] += sum(len(v) for v in t["occ"].values())
     familles_json = []
     for fam, meta in FAMILLES.items():
+        base = dict(cle=fam, label=meta["label"], couleur=meta["couleur"],
+                    code=meta["code"], picto=meta["picto"], groupe=meta["groupe"],
+                    desc=meta["desc"], ordre=ORDRE_FAMILLES.index(fam))
         if fam == "rotation":
-            entree = dict(cle=fam, label=meta["label"], couleur=meta["couleur"],
-                          prio=priorites.get(fam, 8), file="radio",
+            entree = dict(base, prio=priorites.get(fam, 8), file="radio",
                           file_lib=FILE_LIB_HORS_ECHELLE["rotation"],
-                          ordre=ORDRE_FAMILLES.index(fam),
                           nb_triggers=0, nb_occ=0)
         elif fam in familles_presentes:
             if fam in FILE_LIB_HORS_ECHELLE:
@@ -956,9 +993,7 @@ def construire_donnees(chemin_liq, m3u_dir=None, titre=None):
                 prio = priorites.get(fam, 99)
                 file_lib = "file priorité n°%d" % prio
                 file = next((k for k, v in FILE_VERS_FAMILLE.items() if v == fam), "")
-            entree = dict(cle=fam, label=meta["label"], couleur=meta["couleur"],
-                          prio=prio, file=file, file_lib=file_lib,
-                          ordre=ORDRE_FAMILLES.index(fam),
+            entree = dict(base, prio=prio, file=file, file_lib=file_lib,
                           **familles_presentes[fam])
         else:
             continue
@@ -1054,6 +1089,7 @@ def construire_donnees(chemin_liq, m3u_dir=None, titre=None):
             "titre": titre or ("Grille de la station — AIRVS 2025-2" if export
                                else "Grille des séquences — AIRVS 2025-2"),
             "fichier": Path(chemin_liq).name,
+            "generateur": VERSION_GENERATEUR,
             "version": ("v" + mv.group(1)) if mv else "",
             "date_script": md.group(1) if md else "",
             "genere": datetime.now().strftime("%d/%m/%Y %H:%M"),
@@ -1082,6 +1118,7 @@ def construire_donnees(chemin_liq, m3u_dir=None, titre=None):
 def rapport_verification(donnees):
     meta = donnees["meta"]
     print("=" * 72)
+    print("Générateur : %s" % VERSION_GENERATEUR)
     mode = "EXPORT COMPLET STATION" if meta.get("mode_export") else "script de séquences"
     print("RAPPORT DE VÉRIFICATION — %s (%s) — mode %s"
           % (meta["fichier"], meta["version"] or "version non lue", mode))
@@ -1157,50 +1194,77 @@ MODELE_HTML = r"""<!doctype html>
 <head>
 <meta charset="utf-8">
 <meta name="viewport" content="width=device-width, initial-scale=1">
-<meta name="color-scheme" content="light">
+<meta name="color-scheme" content="dark">
 <title>Grille des séquences</title>
 <style>
+/* ================================================================
+   Thème sombre intégré — sous-ensemble Bootstrap 5 (AUCUN CDN, page autonome).
+   Palette calquée sur le chrome sombre du dashboard AIRVS :
+   fond slate-900 #0F172A · cartes slate-800 #1E293B · bordures slate-700
+   texte slate-200 #E2E8F0 · accent sky-400 #38BDF8 (topbar dashboard).
+   Classes Bootstrap réelles fournies : card / card-body / btn / btn-sm /
+   btn-primary / btn-outline-light / form-control / form-select / badge.
+   ================================================================ */
 :root{
-  --bg:#F1F5F9; --panneau:#FFFFFF; --encre:#1E293B; --encre2:#475569;
-  --muet:#64748B; --ligne:#E2E8F0; --ligne2:#CBD5E1; --accent:#0F172A;
-  --rouge:#B91C1C; --orange:#B45309; --vert:#047857; --fond-clair:#F8FAFC;
+  --bg:#0F172A; --panneau:#1E293B; --panneau2:#0B1424; --surface:#24324A;
+  --encre:#E2E8F0; --encre2:#B6C2D6; --muet:#94A3B8;
+  --ligne:#334155; --ligne2:#46587A; --accent:#38BDF8;
+  --rouge:#F87171; --orange:#FBBF24; --vert:#34D399;
 }
 *{box-sizing:border-box}
 html,body{margin:0;padding:0}
 body{background:var(--bg);color:var(--encre);
   font:14px/1.55 "Segoe UI",system-ui,-apple-system,Roboto,"Helvetica Neue",Arial,sans-serif;
   font-variant-numeric:tabular-nums}
+/* ---- sous-ensemble Bootstrap 5 (sombre) ---- */
+.card{background:var(--panneau);border:1px solid var(--ligne);border-radius:12px;
+  box-shadow:0 1px 2px rgba(2,6,23,.5)}
+.card-body{padding:14px 18px;flex:1 1 auto}
+.btn{display:inline-block;border:1px solid var(--ligne2);background:var(--panneau2);
+  color:var(--encre2);border-radius:8px;padding:6px 12px;font-size:12.5px;cursor:pointer;
+  font-family:inherit;line-height:1.4;text-align:center}
+.btn:hover{background:var(--surface);color:var(--encre)}
+.btn-sm{padding:4px 10px;font-size:12px}
+.btn-primary{background:var(--accent);border-color:var(--accent);color:#04283F;font-weight:600}
+.btn-primary:hover{background:#0EA5E9;border-color:#0EA5E9;color:#04283F}
+.btn-outline-light{background:transparent;border-color:var(--ligne2);color:var(--encre2)}
+.btn-outline-light:hover{background:var(--surface);color:var(--encre)}
+.form-control{width:100%;border:1px solid var(--ligne2);border-radius:8px;padding:6px 11px;
+  font-size:13px;font-family:inherit;color:var(--encre);background:var(--panneau2)}
+.form-control::placeholder{color:var(--muet)}
+.form-select{border:1px solid var(--ligne2);border-radius:8px;padding:4px 8px;
+  font-size:12.5px;font-family:inherit;color:var(--encre);background:var(--panneau2)}
+/* ---- structure ---- */
 .page{max-width:1280px;margin:0 auto;padding:18px 20px 46px}
 h1{font-size:21px;margin:0;letter-spacing:-.2px}
 .entete{display:flex;flex-wrap:wrap;gap:8px 14px;align-items:baseline}
 .sous-titre{color:var(--muet);font-size:12.5px}
 .chips{display:flex;flex-wrap:wrap;gap:6px;margin-top:10px}
-.chip{display:inline-flex;align-items:center;gap:6px;background:var(--panneau);
+.chip{display:inline-flex;align-items:center;gap:6px;background:var(--surface);
   border:1px solid var(--ligne);border-radius:16px;padding:3px 11px;font-size:11.5px;color:var(--encre2)}
 .chip .pt{width:8px;height:8px;border-radius:50%}
-.chip.ok{border-color:#A7F3D0;background:#ECFDF5;color:var(--vert);font-weight:600}
-.chip.ko{border-color:#FECACA;background:#FEF2F2;color:var(--rouge);font-weight:600}
+.chip.ok{border-color:rgba(52,211,153,.4);background:rgba(52,211,153,.12);color:var(--vert);font-weight:600}
+.chip.ko{border-color:rgba(248,113,113,.4);background:rgba(248,113,113,.12);color:var(--rouge);font-weight:600}
 .onglets{display:flex;gap:6px;flex-wrap:wrap;margin-top:16px}
-.onglet{border:1px solid var(--ligne2);background:var(--panneau);border-radius:8px;
-  padding:7px 13px;cursor:pointer;font-size:13px;color:var(--encre2);font-family:inherit}
+.onglet{border:1px solid var(--ligne2);background:var(--panneau2);border-radius:999px;
+  padding:6px 14px;cursor:pointer;font-size:13px;color:var(--encre2);font-family:inherit}
 .onglet .n{font-size:10.5px;color:var(--muet);margin-left:5px}
-.onglet.actif{background:var(--accent);border-color:var(--accent);color:#fff}
-.onglet.actif .n{color:#CBD5E1}
+.onglet:hover{background:var(--surface);color:var(--encre)}
+.onglet.actif{background:var(--accent);border-color:var(--accent);color:#04283F;font-weight:600}
+.onglet.actif .n{color:#065F79}
 .barre{display:flex;gap:12px;align-items:center;flex-wrap:wrap;margin-top:14px}
-#recherche{flex:0 1 320px;border:1px solid var(--ligne2);border-radius:8px;
-  padding:7px 11px;font-size:13px;font-family:inherit;color:var(--encre);background:#fff}
+.barre #recherche{flex:0 1 320px}
 .filtres{display:flex;gap:6px;flex-wrap:wrap}
 .filtre{display:flex;align-items:center;gap:6px;border:1px solid var(--ligne2);border-radius:20px;
-  padding:3px 10px;font-size:11.5px;cursor:pointer;user-select:none;color:var(--encre2);background:#fff}
+  padding:3px 10px;font-size:11.5px;cursor:pointer;user-select:none;color:var(--encre2);background:var(--panneau2)}
 .filtre .pt{width:9px;height:9px;border-radius:50%}
+.filtre:hover{background:var(--surface)}
 .filtre.off{opacity:.38;border-style:dashed}
 .actions{margin-left:auto;display:flex;gap:8px}
-.btn{border:1px solid var(--ligne2);background:#fff;border-radius:8px;padding:7px 12px;
-  font-size:12.5px;cursor:pointer;color:var(--encre2);font-family:inherit}
-.btn-fonce{background:var(--accent);color:#fff;border-color:var(--accent)}
-.btn:hover,.onglet:hover{filter:brightness(.96)}
+.btn-fonce{background:var(--accent);color:#04283F;border-color:var(--accent);font-weight:600}
+.btn-fonce:hover{background:#0EA5E9;color:#04283F}
 .cadre{background:var(--panneau);border:1px solid var(--ligne);border-radius:12px;
-  padding:16px 18px;margin-top:14px;box-shadow:0 1px 2px rgba(15,23,42,.04)}
+  padding:16px 18px;margin-top:14px;box-shadow:0 1px 2px rgba(2,6,23,.5)}
 .cadre-titre{font-size:14.5px;font-weight:600;display:flex;flex-wrap:wrap;gap:4px 12px;align-items:baseline}
 .cadre-titre .sous{font-weight:400;font-size:12px;color:var(--muet)}
 .aide{font-size:11.5px;color:var(--muet);margin-top:4px}
@@ -1217,11 +1281,11 @@ h1{font-size:21px;margin:0;letter-spacing:-.2px}
 .lane-lib b{color:var(--encre);font-size:12px}
 .lane-lib .cnt{font-size:10.5px;color:var(--muet)}
 .lane-piste{position:relative;flex:1;height:38px}
-.lane-piste .grid{position:absolute;top:0;bottom:0;width:1px;background:rgba(148,163,184,.22)}
+.lane-piste .grid{position:absolute;top:0;bottom:0;width:1px;background:rgba(148,163,184,.18)}
 .bloc{position:absolute;top:7px;height:24px;border-radius:5px;border:1.5px solid;cursor:pointer;min-width:3px}
 .instant{position:absolute;top:14px;width:11px;height:11px;transform:translateX(-5.5px) rotate(45deg);
   border-radius:2.5px;cursor:pointer}
-.bloc:hover,.instant:hover{filter:brightness(.85);z-index:6}
+.bloc:hover,.instant:hover{filter:brightness(1.2);z-index:6}
 .attenu{opacity:.22}
 .vide-jour{padding:26px 10px;text-align:center;color:var(--encre2)}
 .vide-jour .gros{font-size:15px;font-weight:600;color:var(--encre)}
@@ -1229,32 +1293,31 @@ h1{font-size:21px;margin:0;letter-spacing:-.2px}
 /* ---- semaine ---- */
 .sem-grid{display:grid;grid-template-columns:108px repeat(24,1fr) 46px;gap:1px;
   background:var(--ligne);border:1px solid var(--ligne);border-radius:9px;overflow:hidden;margin-top:12px}
-.sem-head{background:var(--fond-clair);font-size:9px;color:var(--muet);text-align:center;padding:4px 0}
-.sem-jour{background:var(--fond-clair);font-size:11.5px;color:var(--encre2);
+.sem-head{background:var(--surface);font-size:9px;color:var(--muet);text-align:center;padding:4px 0}
+.sem-jour{background:var(--surface);font-size:11.5px;color:var(--encre2);
   padding:5px 7px;display:flex;flex-direction:column;justify-content:center;line-height:1.25}
 .sem-jour b{color:var(--encre);font-size:12px}
-.sem-cell{background:#fff;min-height:36px;padding:3px 2px;display:flex;flex-wrap:wrap;
+.sem-cell{background:var(--panneau2);min-height:36px;padding:3px 2px;display:flex;flex-wrap:wrap;
   gap:2px;align-content:center;justify-content:center;cursor:pointer}
 .sem-cell:hover{outline:2px solid #94A3B8;outline-offset:-2px;z-index:2;position:relative}
-.sem-cell.creux{background:#FBFCFD}
+.sem-cell.creux{background:#0B1220}
 .sem-cell.attenu{opacity:.25}
-.sem-total{background:#fff;font-size:11px;color:var(--muet);display:flex;align-items:center;justify-content:center}
+.sem-total{background:var(--panneau);font-size:11px;color:var(--muet);display:flex;align-items:center;justify-content:center}
 .sem-pt{width:7px;height:7px;border-radius:50%;display:inline-block}
 /* ---- heure ---- */
 .selecteurs{display:flex;flex-wrap:wrap;gap:10px;align-items:center;margin-top:12px}
 .sel-jours{display:flex;gap:4px;flex-wrap:wrap}
-.sel-j{border:1px solid var(--ligne2);background:#fff;border-radius:6px;padding:4px 9px;
+.sel-j{border:1px solid var(--ligne2);background:var(--panneau2);border-radius:6px;padding:4px 9px;
   font-size:11.5px;cursor:pointer;color:var(--encre2);font-family:inherit}
-.sel-j.actif{background:var(--accent);color:#fff;border-color:var(--accent)}
-select{border:1px solid var(--ligne2);border-radius:6px;padding:4px 8px;font-size:12.5px;font-family:inherit;color:var(--encre);background:#fff}
+.sel-j.actif{background:var(--accent);color:#04283F;border-color:var(--accent);font-weight:600}
 .patron-ligne{display:flex;align-items:center;border-top:1px dashed var(--ligne)}
 .patron-lib{flex:0 0 196px;padding:2px 10px 2px 2px;font-size:11px;color:var(--encre2);line-height:1.3}
 .patron-lib b{color:var(--encre);font-size:11.5px;display:block}
 .patron-cases{flex:1;display:grid;grid-template-columns:repeat(60,1fr);height:26px}
-.case{position:relative;border-left:1px solid rgba(148,163,184,.16)}
+.case{position:relative;border-left:1px solid rgba(148,163,184,.14)}
 .marque{position:absolute;left:1px;right:1px;top:5px;bottom:5px;border-radius:3px;cursor:pointer}
 .pointe{position:absolute;left:50%;top:50%;width:9px;height:9px;transform:translate(-50%,-50%) rotate(45deg);border-radius:2px;cursor:pointer}
-.bande-fond{position:relative;flex:1;height:66px;background:var(--fond-clair);
+.bande-fond{position:relative;flex:1;height:66px;background:var(--panneau2);
   border:1px solid var(--ligne);border-radius:9px;overflow:hidden}
 .rotation-fond{position:absolute;inset:0;display:flex;align-items:center;justify-content:center;
   color:#94A3B8;font-size:11px;letter-spacing:.6px;text-transform:uppercase}
@@ -1263,25 +1326,25 @@ select{border:1px solid var(--ligne2);border-radius:6px;padding:4px 8px;font-siz
   font-size:9.5px;font-weight:700;letter-spacing:.3px;white-space:nowrap}
 .instant-heure{position:absolute;top:22px;width:13px;height:13px;transform:translateX(-6.5px) rotate(45deg);
   border-radius:3px;cursor:pointer}
-.grad-min{position:absolute;bottom:0;height:16px;width:1px;background:rgba(148,163,184,.28)}
+.grad-min{position:absolute;bottom:0;height:16px;width:1px;background:rgba(148,163,184,.25)}
 .lbl-min{position:absolute;bottom:0;font-size:9.5px;color:var(--muet);transform:translateX(-50%)}
 .rapport-min{display:flex;margin-top:2px}
 .rapport-min .lib{flex:0 0 196px;font-size:10px;color:var(--muet)}
 .rapport-min .grad{position:relative;flex:1;height:14px}
-.evt{border:1px solid var(--ligne);border-radius:10px;padding:10px 13px;margin-top:10px;background:#fff}
+.evt{border:1px solid var(--ligne);border-radius:10px;padding:10px 13px;margin-top:10px;background:var(--panneau2)}
 .evt.attenu{opacity:.3}
 .evt-titre{display:flex;align-items:center;gap:9px;flex-wrap:wrap;font-size:13px}
 .pastille{width:11px;height:11px;border-radius:3.5px;flex:0 0 auto}
-.badge-n{font-size:10.5px;color:var(--encre2);background:var(--fond-clair);
+.badge-n{font-size:10.5px;color:var(--encre2);background:var(--surface);
   border:1px solid var(--ligne);border-radius:10px;padding:1px 8px}
 .evt-note{font-size:11px;color:var(--muet);width:100%;margin-top:1px;max-width:920px}
 .chaine{display:flex;flex-wrap:wrap;gap:5px;align-items:stretch;margin-top:9px}
 .segment{display:flex;align-items:center;gap:8px;border:1px solid var(--ligne2);
-  border-left:3px solid var(--c,#94A3B8);border-radius:8px;padding:5px 10px;background:#fff}
+  border-left:3px solid var(--c,#94A3B8);border-radius:8px;padding:5px 10px;background:var(--panneau2)}
 .segment .badge{font-size:9px;font-weight:700;color:#fff;border-radius:4px;padding:1px 5px;flex:0 0 auto}
 .segment[data-prio="haute"] .badge{background:#0F766E}
-.segment[data-prio="basse"] .badge{background:#94A3B8}
-.seg-nom{font-weight:600;font-size:12.5px}
+.segment[data-prio="basse"] .badge{background:#64748B}
+.seg-nom{font-weight:600;font-size:12.5px;color:var(--encre)}
 .seg-role{font-size:9.5px;color:var(--muet);text-transform:uppercase;letter-spacing:.5px}
 .seg-titres{font-size:10.5px;color:var(--encre2)}
 .seg-titres.vide{color:var(--orange);font-weight:700}
@@ -1289,87 +1352,176 @@ select{border:1px solid var(--ligne2);border-radius:6px;padding:4px 8px;font-siz
 .fleche{color:#94A3B8;font-size:12px;align-self:center}
 .echelle{display:flex;flex-wrap:wrap;gap:5px;align-items:center;margin-top:10px}
 .ech{display:flex;align-items:center;gap:6px;border:1px solid var(--ligne2);border-radius:6px;
-  padding:3px 8px;font-size:11px;background:var(--fond-clair);color:var(--encre2)}
+  padding:3px 8px;font-size:11px;background:var(--surface);color:var(--encre2)}
 .ech .num{font-weight:700;font-size:11.5px}
 .sous-cadre{margin-top:18px}
 /* ---- tableau ---- */
 .contour-tabl{overflow:auto;border:1px solid var(--ligne);border-radius:9px;margin-top:12px}
-table.tabl{width:100%;border-collapse:collapse;font-size:12px;background:#fff}
-.tabl th{position:sticky;top:0;background:var(--fond-clair);text-align:left;font-size:10.5px;
+table.tabl{width:100%;border-collapse:collapse;font-size:12px;background:var(--panneau)}
+.tabl th{position:sticky;top:0;background:var(--surface);text-align:left;font-size:10.5px;
   letter-spacing:.4px;color:var(--muet);padding:8px 10px;border-bottom:1px solid var(--ligne2);white-space:nowrap}
 .tabl td{padding:7px 10px;border-bottom:1px solid var(--ligne);vertical-align:top}
-.tabl tr:hover td{background:#FAFBFC}
+.tabl tr:hover td{background:var(--surface)}
 .col-ligne{color:var(--muet);font-size:11px;white-space:nowrap}
 .mono{font-family:ui-monospace,Consolas,"Courier New",monospace;font-size:11px;color:var(--encre2)}
 .mini-chip{display:inline-flex;align-items:center;gap:4px;border:1px solid var(--ligne2);
-  border-radius:4px;padding:0 5px;font-size:10.5px;margin:1px 2px 1px 0;background:#fff;color:var(--encre2)}
+  border-radius:4px;padding:0 5px;font-size:10.5px;margin:1px 2px 1px 0;background:var(--panneau2);color:var(--encre2)}
 .mini-chip .pt{width:6px;height:6px;border-radius:2px}
 .tabl-note{font-size:10.5px;color:var(--muet);margin-top:2px;max-width:420px}
 /* ---- chaîne audio ---- */
 .chaine-col{display:flex;flex-direction:column;margin-top:12px}
 .maillon{border:1px solid var(--ligne);border-left:4px solid var(--mc,#94A3B8);
-  border-radius:10px;background:#fff;padding:10px 14px}
+  border-radius:10px;background:var(--panneau2);padding:10px 14px}
 .maillon-tete{display:flex;align-items:center;gap:10px;flex-wrap:wrap}
 .maillon-num{font-weight:700;font-size:11px;color:#fff;background:var(--mc,#94A3B8);
   border-radius:50%;min-width:20px;height:20px;display:inline-flex;align-items:center;
   justify-content:center;flex:0 0 auto}
-.maillon-tete b{font-size:13.5px}
-.maillon-tag{font-size:10.5px;color:var(--encre2);background:var(--fond-clair);
+.maillon-tete b{font-size:13.5px;color:var(--encre)}
+.maillon-tag{font-size:10.5px;color:var(--encre2);background:var(--surface);
   border:1px solid var(--ligne);border-radius:10px;padding:1px 8px}
 .maillon-code{font-family:ui-monospace,Consolas,"Courier New",monospace;font-size:10.5px;
-  color:var(--encre2);background:var(--fond-clair);border:1px dashed var(--ligne2);
+  color:var(--encre2);background:var(--surface);border:1px dashed var(--ligne2);
   border-radius:6px;padding:4px 8px;margin-top:6px;overflow-wrap:anywhere}
 .maillon-note{font-size:11.5px;color:var(--encre2);margin-top:5px;line-height:1.5}
 .maillon-fleche{align-self:center;color:#94A3B8;font-size:11px;margin:2px 0;
   display:flex;align-items:center;gap:8px}
-.maillon-fleche::before{content:"";width:1px;height:10px;background:#CBD5E1;margin-left:11px}
+.maillon-fleche::before{content:"";width:1px;height:10px;background:var(--ligne2);margin-left:11px}
 .reglages{display:flex;flex-wrap:wrap;gap:6px;margin-top:10px}
-.regl{border:1px solid var(--ligne2);border-radius:8px;background:var(--fond-clair);
+.regl{border:1px solid var(--ligne2);border-radius:8px;background:var(--surface);
   padding:4px 10px;font-size:11.5px;color:var(--encre2)}
 .regl b{color:var(--encre)}
 /* ---- playlists ---- */
 .pl-barre{display:flex;gap:10px;flex-wrap:wrap;align-items:center;margin-top:12px}
-.pl-filtre{border:1px solid var(--ligne2);background:#fff;border-radius:20px;
+.pl-filtre{border:1px solid var(--ligne2);background:var(--panneau2);border-radius:20px;
   padding:4px 12px;font-size:11.5px;cursor:pointer;font-family:inherit;color:var(--encre2)}
-.pl-filtre.actif{background:var(--accent);color:#fff;border-color:var(--accent)}
-#pl-recherche{flex:0 1 280px;border:1px solid var(--ligne2);border-radius:8px;
-  padding:6px 10px;font-size:12.5px;font-family:inherit;color:var(--encre)}
+.pl-filtre.actif{background:var(--accent);color:#04283F;border-color:var(--accent);font-weight:600}
+.barre #pl-recherche{flex:0 1 280px}
 .role-chip{display:inline-flex;align-items:center;gap:5px;border-radius:5px;
   padding:1px 7px;font-size:10.5px;font-weight:600;border:1px solid transparent}
-.role-seq{background:#E0F2FE;color:#075985;border-color:#BAE6FD}
-.role-toth{background:#FEF3C7;color:#92400E;border-color:#FDE68A}
-.role-libre{background:#F1F5F9;color:#475569;border-color:#E2E8F0}
-.role-rot{background:#DCFCE7;color:#166534;border-color:#BBF7D0}
+.role-seq{background:rgba(56,189,248,.14);color:#7DD3FC;border-color:rgba(56,189,248,.4)}
+.role-toth{background:rgba(217,119,6,.18);color:var(--orange);border-color:rgba(217,119,6,.45)}
+.role-libre{background:var(--surface);color:var(--encre2);border-color:var(--ligne)}
+.role-rot{background:rgba(52,211,153,.14);color:var(--vert);border-color:rgba(52,211,153,.4)}
 .pl-note{font-size:10.5px;color:var(--muet);margin-top:1px;max-width:520px}
 /* ---- lane rotation ---- */
 .bloc.fond-rotation{border:1.5px dashed #94A3B8;background:rgba(148,163,184,.13);
-  display:flex;align-items:center;justify-content:center;font-size:9px;color:#64748B;
+  display:flex;align-items:center;justify-content:center;font-size:9px;color:var(--muet);
   letter-spacing:.6px;font-weight:700;overflow:hidden;white-space:nowrap}
+/* ---- horloge (cadran / anneaux / lignes) ---- */
+.h-jours{display:flex;flex-wrap:wrap;gap:8px;margin-top:12px}
+.h-jour{display:inline-flex;align-items:center;gap:8px;border:1px solid var(--ligne2);
+  background:var(--panneau2);color:var(--encre);border-radius:10px;padding:6px 13px;
+  font-size:13px;cursor:pointer;font-family:inherit;font-weight:600}
+.h-jour span{color:var(--muet);font-weight:400;font-size:11.5px}
+.h-jour:hover{background:var(--surface)}
+.h-jour.actif{background:var(--accent);border-color:var(--accent);color:#04283F}
+.h-jour.actif span{color:#065F79}
+.h-jour.vide{border-color:#8A5A0B;background:#2E2110;color:var(--orange)}
+.h-jour.vide span{color:var(--orange)}
+.h-vues{display:flex;gap:8px;flex-wrap:wrap;margin-top:10px}
+.h-vue{border:1px solid var(--ligne2);background:var(--panneau2);border-radius:999px;
+  padding:5px 15px;font-size:12.5px;cursor:pointer;font-family:inherit;color:var(--encre2)}
+.h-vue:hover{background:var(--surface);color:var(--encre)}
+.h-vue.actif{background:var(--accent);color:#04283F;border-color:var(--accent);font-weight:600}
+.alerte-mer{background:#33270E;border:1px solid #8A5A0B;color:var(--orange);
+  border-radius:10px;padding:10px 14px;margin-top:12px;font-size:12.5px}
+.h-flex{display:flex;gap:22px;flex-wrap:wrap;align-items:flex-start;margin-top:14px}
+.h-cadran-box{flex:0 0 auto;text-align:center}
+.h-legende{flex:1 1 320px;min-width:300px}
+.h-leg-titre{font-size:11px;letter-spacing:1px;text-transform:uppercase;
+  color:var(--muet);margin:10px 0 5px;font-weight:700}
+.h-leg-grille{display:grid;grid-template-columns:1fr 1fr;gap:4px 18px}
+.h-leg-item{display:flex;align-items:center;gap:8px;font-size:12.5px;padding:3px 6px;
+  border-radius:8px;cursor:pointer;border:1px solid transparent}
+.h-leg-item:hover{background:var(--surface);border-color:var(--ligne)}
+.h-leg-item .pu{width:17px;height:17px;flex:0 0 auto;border-radius:5px;
+  display:flex;align-items:center;justify-content:center;color:#fff}
+.h-leg-item .code{font-weight:700;font-size:11px;margin-right:2px}
+.h-leg-item .nb{margin-left:auto;color:var(--muet);font-variant-numeric:tabular-nums;
+  font-size:11px;padding-left:10px}
+.panneau-h{margin-top:14px;border-top:1px dashed var(--ligne);padding-top:12px;
+  display:flex;gap:12px;align-items:flex-start;min-height:54px}
+.panneau-h .picto-big{width:42px;height:42px;border-radius:10px;display:flex;
+  align-items:center;justify-content:center;color:#fff;flex:0 0 auto}
+.panneau-h h3{margin:0 0 3px;font-size:14.5px;color:var(--encre)}
+.panneau-h p{margin:0;font-size:12.5px;color:var(--muet)}
+.panneau-h .tags{margin-top:6px;display:flex;gap:6px;flex-wrap:wrap}
+.panneau-h .tag{background:var(--surface);border:1px solid var(--ligne);border-radius:999px;
+  padding:2px 9px;font-size:11px;color:var(--encre2)}
+.panneau-h .tag.ok{background:rgba(52,211,153,.14);border-color:rgba(52,211,153,.4);color:var(--vert)}
+.h-liste{flex:1 1 320px;min-width:280px}
+.h-lt{display:flex;align-items:center;gap:9px;padding:5px 8px;border-radius:8px;
+  font-size:12.5px;cursor:pointer;border:1px solid transparent}
+.h-lt:hover{background:var(--surface);border-color:var(--ligne)}
+.h-lt .pu{width:18px;height:18px;border-radius:5px;display:flex;align-items:center;
+  justify-content:center;color:#fff;flex:0 0 auto}
+.h-lt .code{font-weight:700;font-size:11px}
+.h-lt .fam{margin-left:auto;font-size:11px;color:var(--muet)}
+.h-entetes{display:flex;margin-left:210px;color:var(--muet);font-size:10.5px}
+.h-entetes div{flex:1;text-align:center;white-space:nowrap}
+.h-lane{display:flex;align-items:stretch;margin-bottom:8px}
+.h-lane .lab{width:210px;flex:0 0 auto;display:flex;align-items:center;gap:8px;
+  font-size:12px;padding-right:8px;color:var(--encre)}
+.h-lane .lab .pu{width:24px;height:24px;border-radius:6px;display:flex;align-items:center;
+  justify-content:center;color:#fff;flex:0 0 auto}
+.h-lane .lab .code{font-weight:700;font-size:10.5px;color:#fff;border-radius:5px;padding:2px 5px}
+.h-piste{flex:1;position:relative;height:44px;border:1px solid var(--ligne);
+  border-radius:9px;background:var(--panneau2);overflow:hidden}
+.h-piste .hh{position:absolute;top:0;bottom:0;width:1px;background:var(--ligne)}
+.h-fen{position:absolute;top:6px;bottom:6px;border-radius:6px;opacity:.92;
+  display:flex;align-items:center;justify-content:center;color:#fff;
+  font-size:10.5px;font-weight:700;letter-spacing:.3px;cursor:pointer}
+.h-pt{position:absolute;top:50%;width:9px;height:9px;margin:-4.5px 0 0 -4.5px;
+  border-radius:50%;border:1.5px solid #0F172A;box-shadow:0 0 0 1px rgba(226,232,240,.35);cursor:pointer}
+.h-cloche{position:absolute;top:50%;width:13px;height:13px;margin:-7px 0 0 -6.5px;
+  cursor:pointer;display:flex;align-items:center;justify-content:center}
+.h-now{position:absolute;top:0;bottom:0;width:2px;background:#EF4444;z-index:3}
+.h-fond-rot{background:repeating-linear-gradient(45deg,rgba(148,163,184,.16) 0 6px,rgba(148,163,184,.05) 6px 14px)}
+.it{cursor:pointer}
+svg text{font-family:"Segoe UI",system-ui,Arial,sans-serif}
+.svg-muet{fill:var(--muet)}
+.svg-fort{fill:var(--encre)}
 /* ---- pied / infobulle ---- */
 .pied{margin-top:20px;color:var(--muet);font-size:11.8px;line-height:1.65}
 .pied .legende{display:flex;flex-wrap:wrap;gap:7px;margin-bottom:9px}
-.leg-chip{display:inline-flex;align-items:center;gap:6px;background:#fff;border:1px solid var(--ligne);
-  border-radius:14px;padding:2px 10px;font-size:11px;color:var(--encre2)}
+.leg-chip{display:inline-flex;align-items:center;gap:6px;background:var(--panneau2);
+  border:1px solid var(--ligne);border-radius:14px;padding:2px 10px;font-size:11px;color:var(--encre2)}
 .leg-chip .pt{width:9px;height:9px;border-radius:3px}
-.infobulle{position:fixed;z-index:60;max-width:380px;background:#0F172A;color:#E2E8F0;
-  border-radius:9px;padding:10px 13px;font-size:11.8px;line-height:1.55;
-  box-shadow:0 10px 28px rgba(2,6,23,.4);pointer-events:none}
+.infobulle{position:fixed;z-index:60;max-width:380px;background:#020617;color:#E2E8F0;
+  border:1px solid var(--ligne2);border-radius:9px;padding:10px 13px;font-size:11.8px;line-height:1.55;
+  box-shadow:0 10px 28px rgba(0,0,0,.6);pointer-events:none}
 .infobulle h4{margin:0 0 4px;font-size:12.5px;color:#fff}
 .infobulle .tt-champ{color:#94A3B8}
 .infobulle .tt-chemin{color:#CBD5E1;word-break:break-all}
 @media print{
+  :root{--bg:#FFFFFF;--panneau:#FFFFFF;--panneau2:#FFFFFF;--surface:#F1F5F9;
+    --encre:#1E293B;--encre2:#334155;--muet:#64748B;--ligne:#E2E8F0;--ligne2:#CBD5E1;
+    --rouge:#B91C1C;--orange:#B45309;--vert:#047857}
   body{background:#fff}
-  .onglets,.barre,.actions{display:none!important}
+  .onglets,.barre,.actions,.h-jours,.h-vues{display:none!important}
   .cadre{box-shadow:none;break-inside:avoid}
   .page{padding:0}
 }
 @media (max-width:920px){
   .lane-lib,.patron-lib,.axe .lib,.rapport-min .lib{flex-basis:118px}
   .lane-lib b{font-size:11px}
+  .h-lane .lab{width:130px}
+  .h-entetes{margin-left:130px}
 }
 </style>
 </head>
 <body>
+<svg width="0" height="0" style="position:absolute" aria-hidden="true">
+  <defs>
+    <symbol id="p-note" viewBox="0 0 24 24"><path d="M9.4 16.8V6.2l7.2-1.8v3.1l-5.8 1.5v7.8" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"/><circle cx="7.3" cy="17" r="2.2" fill="currentColor"/><circle cx="14.7" cy="7.7" r="1.9" fill="currentColor"/></symbol>
+    <symbol id="p-sac" viewBox="0 0 24 24"><path d="M6.3 8.6h11.4l1.2 10.9H5.1z" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linejoin="round"/><path d="M9 8.6V7.2a3 3 0 0 1 6 0v1.4" fill="none" stroke="currentColor" stroke-width="1.7"/></symbol>
+    <symbol id="p-mega" viewBox="0 0 24 24"><path d="M3.5 10.3v3.4l10 4.6V5.7z" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linejoin="round"/><path d="M13.5 9.2a4.6 4.6 0 0 1 0 5.6" fill="none" stroke="currentColor" stroke-width="1.7"/><path d="M6.2 14.9v4.3h3v-3.4" fill="none" stroke="currentColor" stroke-width="1.7"/></symbol>
+    <symbol id="p-micro" viewBox="0 0 24 24"><rect x="9.2" y="3.4" width="5.6" height="10.2" rx="2.8" fill="none" stroke="currentColor" stroke-width="1.7"/><path d="M6.1 11.6a5.9 5.9 0 0 0 11.8 0" fill="none" stroke="currentColor" stroke-width="1.7"/><path d="M12 17.5v3M9.2 20.5h5.6" fill="none" stroke="currentColor" stroke-width="1.7"/></symbol>
+    <symbol id="p-cloche" viewBox="0 0 24 24"><path d="M12 3.8a6 6 0 0 1 6 6v4.1l1.8 2.6H4.2L6 13.9V9.8a6 6 0 0 1 6-6z" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linejoin="round"/><circle cx="12" cy="19.3" r="1.5" fill="currentColor"/></symbol>
+    <symbol id="p-sat" viewBox="0 0 24 24"><path d="M12 9.5v10.7M8.8 20.2h6.4" fill="none" stroke="currentColor" stroke-width="1.7"/><path d="M8.6 8.3a4.8 4.8 0 0 1 6.8 0" fill="none" stroke="currentColor" stroke-width="1.5"/><path d="M6.4 5.9a8 8 0 0 1 11.2 0" fill="none" stroke="currentColor" stroke-width="1.5"/><circle cx="12" cy="9" r="1.6" fill="currentColor"/></symbol>
+    <symbol id="p-engr" viewBox="0 0 24 24"><g fill="none" stroke="currentColor" stroke-width="1.6"><circle cx="12" cy="12" r="4.2"/><path d="M12 3v3M12 18v3M3 12h3M18 12h3M5.6 5.6l2.1 2.1M16.3 16.3l2.1 2.1M18.4 5.6l-2.1 2.1M7.7 16.3l-2.1 2.1"/></g><circle cx="12" cy="12" r="1.3" fill="currentColor"/></symbol>
+  </defs>
+</svg>
 <div class="page">
   <header>
     <div class="entete"><h1 id="titre"></h1><span class="sous-titre" id="sousTitre"></span></div>
@@ -1377,14 +1529,15 @@ table.tabl{width:100%;border-collapse:collapse;font-size:12px;background:#fff}
   </header>
   <nav class="onglets" id="onglets"></nav>
   <div class="barre">
-    <input id="recherche" type="search" placeholder="Rechercher : playlist, séquence, prédicat…">
+    <input id="recherche" class="form-control" type="search" placeholder="Rechercher : playlist, séquence, prédicat…">
     <div class="filtres" id="filtres"></div>
     <div class="actions">
-      <button id="btnCsv" class="btn" title="Occurrences du jour affiché">Exporter CSV (jour)</button>
-      <button id="btnImprimer" class="btn btn-fonce">Imprimer</button>
+      <button id="btnCsv" class="btn btn-sm btn-outline-light" title="Occurrences du jour affiché">Exporter CSV (jour)</button>
+      <button id="btnImprimer" class="btn btn-sm btn-primary">Imprimer</button>
     </div>
   </div>
   <main>
+    <section id="vue-horloge" class="vue"></section>
     <section id="vue-semaine" class="vue"></section>
     <section id="vue-jour" class="vue"></section>
     <section id="vue-heure" class="vue"></section>
@@ -1401,10 +1554,9 @@ table.tabl{width:100%;border-collapse:collapse;font-size:12px;background:#fff}
 "use strict";
 var D=JSON.parse(document.getElementById("donnees").textContent);
 var JJ=[null,"Lundi","Mardi","Mercredi","Jeudi","Vendredi","Samedi","Dimanche"];
-var JC=[null,"LUN","MAR","MER","JEU","VEN","SAM","DIM"];
 var FAM={}; D.familles.forEach(function(f){FAM[f.cle]=f;});
 
-var etat={vue:"jour",jour:1,heure:9,q:""};
+var etat={vue:"horloge",jour:1,heure:9,q:""};
 etat.filtres={}; D.familles.forEach(function(f){etat.filtres[f.cle]=true;});
 (function(){var d=new Date().getDay(); if(d>=1&&d<=7) etat.jour=d;})();
 if(!D.meta.total_par_jour[String(etat.jour)]){
@@ -1459,14 +1611,40 @@ function tip(el,html){
 }
 function el(tag,cls,parent){var d=document.createElement(tag);if(cls)d.className=cls;if(parent)parent.appendChild(d);return d;}
 
+/* sémantique des horaires affichés (info-bulles — valable dans les trois
+   modes de l'horloge ET dans les vues journée / heure / tableau) :
+   - fenêtre du prédicat  : thread.when est vrai de HHhMM à HHhMM ; le
+     déclencheur tire au DÉBUT de la fenêtre (transition faux → vrai),
+     la séquence joue ensuite en continu jusqu'à épuisement de sa file ;
+   - instant              : le prédicat ne devient vrai qu'à cette minute ;
+   - sommet horaire (TOTH): fenêtre d'une heure, piste poussée en tête,
+     superposée au flux (smooth_add) ;
+   - relais               : fenêtre du schedule_switch, flux distant. */
+function blocTemps(o){
+  var t=o.t;
+  if(t.famille==="toth")
+    return "<div><b>sommet horaire : "+fmt(o.s)+"</b></div>"
+      +"<div class='tt-chemin'>fenêtre du prédicat "+fmt(o.s)+" → "+fmt(o.e)
+      +" — la piste du TOP HORAIRE est poussée en tête de fenêtre et diffusée "
+      +"PAR-DESSUS le flux (smooth_add)</div>";
+  if(t.famille==="relais")
+    return "<div><b>relais : "+fmt(o.s)+" → "+fmt(o.e)+"</b></div>"
+      +"<div class='tt-chemin'>fenêtre du schedule_switch : le flux distant "
+      +"REMPLACE la radio interne (rotation et séquences)</div>";
+  if(o.s===o.e)
+    return "<div><b>instant : "+fmt(o.s)+"</b></div>"
+      +"<div class='tt-chemin'>le prédicat ne devient vrai qu'à cette minute — "
+      +"déclenchement ponctuel à ce moment précis</div>";
+  return "<div><b>fenêtre du prédicat : "+fmt(o.s)+" → "+fmt(o.e)+"</b></div>"
+    +"<div class='tt-chemin'>déclenchement au DÉBUT de la fenêtre ("+fmt(o.s)
+    +") — la séquence joue ensuite en continu jusqu'à épuisement de sa file</div>";
+}
 /* infobulle d'une occurrence */
 function infoOcc(o){
   var t=o.t,f=FAM[t.famille];
-  var fen=(o.s===o.e)?("déclenchement ponctuel à "+fmt(o.s))
-                     :(fmt(o.s)+" → "+fmt(o.e)+" (fenêtre du prédicat)");
   var ch=t.chaine.map(function(c){return c.court;}).join(" → ");
   var h="<h4>"+esc(t.label)+"</h4>"
-    +"<div><span class='tt-champ'>"+esc(f.label)+" · "+esc(fen)+"</span></div>";
+    +"<div><span class='tt-champ'>"+esc(f.label)+"</span></div>"+blocTemps(o);
   if(ch) h+="<div class='tt-chemin'>"+esc(ch)+"</div>";
   if(t.pistes) h+="<div><span class='tt-champ'>"+t.pistes+" piste(s) enfilée(s) — ordre réel des push</span></div>";
   if(t.note) h+="<div class='tt-chemin'>note : "+esc(t.note)+"</div>";
@@ -1482,8 +1660,8 @@ function infoOcc(o){
   for(var j=1;j<=7;j++) total+=st[String(j)];
   document.getElementById("sousTitre").textContent=
     D.meta.mode_export
-    ? "grille de la station — séquences dans l'heure et sur la journée, rotation AutoDJ, TOTH et relais"
-    : "séquences programmées du script Liquidsoap — vue heure et journée";
+    ? "horloge 24 h du jour, semaine et heure — séquences, TOTH, relais et rotation AutoDJ"
+    : "séquences programmées du script Liquidsoap — horloge du jour, vues heure et journée";
   var c=document.getElementById("chips"),h="";
   h+="<span class='chip'>"+esc(D.meta.fichier)+(D.meta.version?" · "+esc(D.meta.version):"")
     +(D.meta.date_script?" (du "+esc(D.meta.date_script)+")":"")+"</span>";
@@ -1518,11 +1696,12 @@ function renderOnglets(){
     b.innerHTML=esc(nom)+(badge!=null&&badge!==""?' <span class="n">'+badge+"</span>":"");
     b.onclick=fn;
   }
-  if(D.station) aj("CHAÎNE",etat.vue==="chaine","",function(){etat.vue="chaine";render();});
+  aj("HORLOGE",etat.vue==="horloge","",function(){etat.vue="horloge";render();});
   aj("SEMAINE",etat.vue==="semaine","",function(){etat.vue="semaine";render();});
+  if(D.station) aj("CHAÎNE",etat.vue==="chaine","",function(){etat.vue="chaine";render();});
   for(var j=1;j<=7;j++){
     (function(j){
-      aj(JC[j],etat.vue==="jour"&&etat.jour===j,D.meta.total_par_jour[String(j)],function(){
+      aj(JJ[j],etat.vue==="jour"&&etat.jour===j,D.meta.total_par_jour[String(j)],function(){
         etat.vue="jour";etat.jour=j;render();});
     })(j);
   }
@@ -1541,6 +1720,322 @@ function renderFiltres(){
   });
 }
 
+
+/* ---------------- vue HORLOGE : cadran / anneaux / lignes ---------------- */
+var NS="http://www.w3.org/2000/svg";
+var HL={mode:"cadran",panneau:null};
+function sv(tag,attrs){var e=document.createElementNS(NS,tag);
+  if(attrs)for(var k in attrs)e.setAttribute(k,attrs[k]);return e;}
+function polar(r,t){var a=((t/1440)*360-90)*Math.PI/180;
+  return [280+r*Math.cos(a),280+r*Math.sin(a)];}
+function pathArc(r,t0,t1){var p=polar(r,t0),q=polar(r,t1),large=(t1-t0)>720?1:0;
+  return "M"+p[0].toFixed(2)+" "+p[1].toFixed(2)+" A"+r+" "+r+" 0 "+large
+    +" 1 "+q[0].toFixed(2)+" "+q[1].toFixed(2);}
+function pictoSvg(fam,r,t,ech,coul){
+  var f=FAM[fam],p=polar(r,t),s=ech||1;
+  var u=sv("use",{href:"#p-"+f.picto,x:-12*s,y:-12*s,width:24*s,height:24*s});
+  u.setAttribute("transform","translate("+p[0].toFixed(1)+","+p[1].toFixed(1)+")");
+  u.setAttribute("color",coul||"#fff");
+  u.classList.add("it");u.dataset.famille=fam;
+  return u;
+}
+function rotationSegments(j){
+  if(D.station&&D.station.relais&&j===3)return [[0,359],[1410,1439]];
+  return [[0,1439]];
+}
+function tipRotation(j){
+  return "<h4>Rotation générale — AutoDJ</h4><div class='tt-champ'>fond sonore : "
+    +"source next_song (API « nextsong » AzuraCast), en continu</div>"
+    +((D.station&&D.station.relais&&j===3)
+      ?"<div class='tt-chemin'>mercredi : active seulement hors relais "
+       +"(00h00–06h00 et 23h30–24h00) — de 06h00 à 23h30 le flux distant remplace tout</div>"
+      :"");
+}
+function renderHorloge(){
+  var sec=document.getElementById("vue-horloge"),j=etat.jour;
+  var occs=parJour[j].filter(function(o){return visible(o.t);});
+  var h="<div class='cadre'><div class='cadre-titre'>Horloge 24 h — "+JJ[j]
+    +"<span class='sous'>trois lectures du même jour · arcs et rectangles = fenêtres des prédicats "
+    +"(déclenchement au début) · points = instants · cloches = sommets horaires TOTH</span></div>"
+    +"<div class='h-jours' id='hJours'></div>"
+    +"<div class='h-vues' id='hVues'>"
+    +"<button class='h-vue"+(HL.mode==="cadran"?" actif":"")+"' data-m='cadran'>Cadran en tranches</button>"
+    +"<button class='h-vue"+(HL.mode==="anneaux"?" actif":"")+"' data-m='anneaux'>Anneaux par type</button>"
+    +"<button class='h-vue"+(HL.mode==="lignes"?" actif":"")+"' data-m='lignes'>Lignes horaires</button>"
+    +"</div>";
+  if(j===3&&D.meta.note_mercredi) h+="<div class='alerte-mer'>"+esc(D.meta.note_mercredi)+"</div>";
+  h+="<div id='hZone'></div><div class='panneau-h' id='hPanneau'></div></div>";
+  sec.innerHTML=h;
+  var jb=document.getElementById("hJours");
+  for(var j2=1;j2<=7;j2++)(function(j2){
+    var n=D.meta.total_par_jour[String(j2)];
+    var b=el("button","h-jour"+(j2===j?" actif":"")+(n===0?" vide":""),jb);
+    b.innerHTML="<b>"+JJ[j2]+"</b><span>"+n+" décl.</span>";
+    b.onclick=function(){etat.jour=j2;render();};
+  })(j2);
+  Array.prototype.forEach.call(sec.querySelectorAll(".h-vue"),function(b){
+    b.onclick=function(){HL.mode=b.getAttribute("data-m");render();};
+  });
+  var zone=document.getElementById("hZone");
+  if(HL.mode==="cadran")dessCadran(zone,j,occs);
+  else if(HL.mode==="anneaux")dessAnneaux(zone,j,occs);
+  else dessLignesH(zone,j,occs);
+  if(!HL.panneau||!FAM[HL.panneau])
+    HL.panneau=occs.length?occs[0].t.famille:"rotation";
+  affPanneauH(HL.panneau,j);
+}
+/* ---- mode CADRAN : le jour en tranches autour d'un cadran 24 h ---- */
+function dessCadran(zone,j,occs){
+  zone.innerHTML="";
+  var box=el("div","h-flex",zone);
+  var svg=sv("svg",{width:560,height:560,viewBox:"0 0 560 560"});
+  box.appendChild(svg);
+  var leg=el("div","h-legende",box);
+  /* fond rotation AutoDJ (anneau pointillé) */
+  rotationSegments(j).forEach(function(sg){
+    var p=sv("path",{d:pathArc(218,sg[0],sg[1]+1),fill:"none",stroke:"#64748B",
+      "stroke-width":26,"stroke-dasharray":"3 8",opacity:.5});
+    tip(p,tipRotation(j));
+    svg.appendChild(p);
+  });
+  /* graduations horaires */
+  for(var t=0;t<1440;t+=60){
+    var a1=polar(244,t),b1=polar(252,t);
+    svg.appendChild(sv("line",{x1:a1[0],y1:a1[1],x2:b1[0],y2:b1[1],
+      stroke:"#64748B","stroke-width":(t%180===0)?1.6:1}));
+    if(t%180===0){
+      var lp=polar(262,t);
+      var tx=sv("text",{x:lp[0],y:lp[1]+4,"text-anchor":"middle","font-size":12,"class":"svg-muet"});
+      tx.textContent=fmt(t);svg.appendChild(tx);
+    }
+  }
+  /* tranches par famille (fenêtres) + points (instants) + cloches (TOTH) */
+  var pose=[];
+  occs.forEach(function(o){
+    var f=FAM[o.t.famille];
+    if(o.t.famille==="rotation")return;
+    if(o.t.famille==="toth"){
+      var u=pictoSvg("toth",138,o.s,0.8,FAM.toth.couleur);
+      tip(u,infoOcc(o));
+      svg.appendChild(u);
+      return;
+    }
+    if(o.t.famille==="relais"){
+      var pr=sv("path",{d:pathArc(201,o.s,o.e+1),fill:"none",stroke:f.couleur,
+        "stroke-width":30,"stroke-linecap":"butt",opacity:.9});
+      pr.classList.add("it");pr.dataset.famille="relais";
+      tip(pr,infoOcc(o));
+      svg.appendChild(pr);
+      svg.appendChild(pictoSvg("relais",201,(o.s+o.e)/2,0.72,"#fff"));
+      return;
+    }
+    if(o.s===o.e){
+      var q=polar(160,o.s);
+      var c=sv("circle",{cx:q[0],cy:q[1],r:3.6,fill:f.couleur,stroke:"#0F172A","stroke-width":1.2});
+      c.classList.add("it");c.dataset.famille=o.t.famille;
+      tip(c,infoOcc(o));
+      svg.appendChild(c);
+      return;
+    }
+    var longFen=(o.e-o.s+1)>=180;
+    var r=longFen?160:201;
+    if(!longFen){pose.forEach(function(g){if(o.s<=g[1]&&g[0]<=o.e)r=172;});}
+    var p=sv("path",{d:pathArc(r,o.s,o.e+1),fill:"none",stroke:f.couleur,
+      "stroke-width":(longFen?9:30),"stroke-linecap":"butt",opacity:.95});
+    p.classList.add("it");p.dataset.famille=o.t.famille;
+    tip(p,infoOcc(o));
+    svg.appendChild(p);
+    if(!longFen)svg.appendChild(pictoSvg(o.t.famille,r,(o.s+o.e)/2,0.72,"#fff"));
+    else pose.push([o.s,o.e]);
+  });
+  /* aiguille « maintenant » */
+  var d=new Date(),tm=d.getHours()*60+d.getMinutes();
+  var n1=polar(60,tm),n2=polar(250,tm);
+  svg.appendChild(sv("line",{x1:n1[0],y1:n1[1],x2:n2[0],y2:n2[1],stroke:"#EF4444",
+    "stroke-width":2,opacity:.85}));
+  svg.appendChild(sv("circle",{cx:n2[0],cy:n2[1],r:4,fill:"#EF4444"}));
+  /* centre : jour + total */
+  var c1=sv("text",{x:280,y:266,"text-anchor":"middle","font-size":15,"class":"svg-muet","font-weight":"600"});
+  c1.textContent=JJ[j];svg.appendChild(c1);
+  var c2=sv("text",{x:280,y:298,"text-anchor":"middle","font-size":34,"class":"svg-fort","font-weight":"700"});
+  c2.textContent=D.meta.total_par_jour[String(j)];svg.appendChild(c2);
+  var c3=sv("text",{x:280,y:318,"text-anchor":"middle","font-size":11,"class":"svg-muet"});
+  c3.textContent="déclenchements séquences";svg.appendChild(c3);
+  dessLegendeH(leg,j,occs);
+}
+/* ---- légende par groupes de familles ---- */
+function dessLegendeH(leg,j,occs){
+  leg.innerHTML="";
+  var groupes={};
+  D.familles.forEach(function(f){(groupes[f.groupe]=groupes[f.groupe]||[]).push(f);});
+  ["Musique","Promo","Événement","Signal","Technique","Autre"].forEach(function(g){
+    if(!groupes[g])return;
+    var t=el("div","h-leg-titre",leg);t.textContent=g;
+    var gr=el("div","h-leg-grille",leg);
+    groupes[g].forEach(function(f){
+      var occ=parJour[j].filter(function(o){return o.t.famille===f.cle&&visible(o.t);});
+      var nb;
+      if(f.cle==="rotation")nb="24 h continu";
+      else if(f.cle==="relais")nb=(j===3?"1 fenêtre (flux distant)":"absent ce jour");
+      else if(f.cle==="toth")nb=occ.length+" sommets";
+      else nb=occ.length+" décl.";
+      var item=el("div","h-leg-item",gr);
+      item.innerHTML="<span class='pu' style='background:"+f.couleur+"'>"
+        +"<svg width='13' height='13'><use href='#p-"+f.picto+"' width='24' height='24' transform='scale(0.55)'/></svg>"
+        +"</span><span class='code' style='color:"+f.couleur+"'>"+f.code+"</span>"
+        +"<span>"+esc(f.label)+"</span><span class='nb'>"+nb+"</span>";
+      item.onclick=function(){affPanneauH(f.cle,etat.jour);};
+    });
+  });
+}
+/* ---- mode ANNEAUX : un anneau par famille ---- */
+function dessAnneaux(zone,j,occs){
+  zone.innerHTML="";
+  var box=el("div","h-flex",zone);
+  var svg=sv("svg",{width:560,height:560,viewBox:"0 0 560 560"});
+  box.appendChild(svg);
+  var liste=el("div","h-liste",box);
+  D.familles.forEach(function(f,i){
+    var r=100+i*15;
+    if(f.cle==="rotation"){
+      rotationSegments(j).forEach(function(sg){
+        var p=sv("path",{d:pathArc(r,sg[0],sg[1]+1),fill:"none",stroke:f.couleur,
+          "stroke-width":9,"stroke-dasharray":"3 8",opacity:.6});
+        tip(p,tipRotation(j));
+        svg.appendChild(p);
+      });
+      return;
+    }
+    var g=sv("g",{"data-fam":f.cle});
+    occs.forEach(function(o){
+      if(o.t.famille!==f.cle)return;
+      if(o.s===o.e){
+        var q=polar(r,o.s);
+        var c=sv("circle",{cx:q[0],cy:q[1],r:3.2,fill:f.couleur,stroke:"#0F172A","stroke-width":1});
+        c.classList.add("it");c.dataset.famille=f.cle;
+        tip(c,infoOcc(o));g.appendChild(c);
+      }else if(f.cle==="toth"){
+        var u=pictoSvg("toth",r,o.s,0.7,FAM.toth.couleur);
+        tip(u,infoOcc(o));g.appendChild(u);
+      }else{
+        var p=sv("path",{d:pathArc(r,o.s,o.e+1),fill:"none",stroke:f.couleur,
+          "stroke-width":10,"stroke-linecap":"butt",opacity:.95});
+        p.classList.add("it");p.dataset.famille=f.cle;
+        tip(p,infoOcc(o));g.appendChild(p);
+      }
+    });
+    svg.appendChild(g);
+  });
+  /* aiguille + graduations 3 h */
+  var d=new Date(),tm=d.getHours()*60+d.getMinutes();
+  var n1=polar(60,tm),n2=polar(250,tm);
+  svg.appendChild(sv("line",{x1:n1[0],y1:n1[1],x2:n2[0],y2:n2[1],stroke:"#EF4444",
+    "stroke-width":2,opacity:.8}));
+  for(var t=0;t<1440;t+=180){
+    var lp=polar(262,t),tx=sv("text",{x:lp[0],y:lp[1]+4,"text-anchor":"middle",
+      "font-size":12,"class":"svg-muet"});
+    tx.textContent=fmt(t);svg.appendChild(tx);
+  }
+  /* liste des types : survol = éclaircir l'anneau, clic = panneau */
+  D.familles.forEach(function(f){
+    var occ=parJour[j].filter(function(o){return o.t.famille===f.cle&&visible(o.t);});
+    var nb=(f.cle==="rotation")?"continu":(occ.length+" décl.");
+    var li=el("div","h-lt",liste);
+    li.innerHTML="<span class='pu' style='background:"+f.couleur+"'>"
+      +"<svg width='14' height='14'><use href='#p-"+f.picto+"' width='24' height='24' transform='scale(0.58)'/></svg>"
+      +"</span><span class='code' style='color:"+f.couleur+"'>"+f.code+"</span>"
+      +"<span>"+esc(f.label)+"</span><span class='fam'>"+esc(f.groupe)+" · "+nb+"</span>";
+    li.onmouseenter=function(){hlAnneau(f.cle,true);};
+    li.onmouseleave=function(){hlAnneau(f.cle,false);};
+    li.onclick=function(){affPanneauH(f.cle,etat.jour);};
+  });
+}
+function hlAnneau(cle,on){
+  Array.prototype.forEach.call(document.querySelectorAll("#hZone g[data-fam='"+cle+"'] path"),
+    function(p){p.setAttribute("stroke-width",on?16:10);
+      p.setAttribute("opacity",on?1:.95);});
+}
+/* ---- mode LIGNES : une lane horaire par famille ---- */
+function dessLignesH(zone,j,occs){
+  zone.innerHTML="";
+  var cont=el("div","h-lignes",zone);
+  var ent=el("div","h-entetes",cont);
+  for(var hh=0;hh<24;hh++){var d=el("div",null,ent);d.textContent=(hh<10?"0":"")+hh+"h";}
+  D.familles.forEach(function(f){
+    var fo=occs.filter(function(o){return o.t.famille===f.cle;});
+    var lane=el("div","h-lane",cont);
+    var lab=el("div","lab",lane);
+    lab.innerHTML="<span class='pu' style='background:"+f.couleur+"'>"
+      +"<svg width='15' height='15'><use href='#p-"+f.picto+"' width='24' height='24' transform='scale(0.62)'/></svg>"
+      +"</span><span class='code' style='background:"+f.couleur+"'>"+f.code+"</span>"
+      +"<span>"+esc(f.label)+"</span>";
+    var piste=el("div","h-piste",lane);
+    if(f.cle==="rotation")piste.classList.add("h-fond-rot");
+    for(var g=1;g<24;g++){var hdiv=el("div","hh",piste);hdiv.style.left=(g/24*100)+"%";}
+    var now=el("div","h-now",piste);
+    var d2=new Date(),tm2=d2.getHours()*60+d2.getMinutes();
+    now.style.left=(tm2/1440*100)+"%";
+    if(f.cle==="rotation"){tip(piste,tipRotation(j));return;}
+    fo.forEach(function(o){
+      if(o.s===o.e){
+        var pt=el("div","h-pt",piste);
+        pt.style.left=(o.s/1440*100)+"%";
+        pt.style.background=f.couleur;
+        pt.classList.add("it");pt.dataset.famille=f.cle;
+        tip(pt,infoOcc(o));
+      }else if(f.cle==="toth"){
+        var cd=el("div","h-cloche",piste);
+        cd.style.left=(o.s/1440*100)+"%";
+        cd.style.color=f.couleur;
+        cd.innerHTML="<svg width='12' height='12'><use href='#p-cloche' width='24' height='24' transform='scale(0.5)'/></svg>";
+        cd.classList.add("it");cd.dataset.famille=f.cle;
+        tip(cd,infoOcc(o));
+      }else{
+        var fe=el("div","h-fen",piste);
+        fe.style.left=(o.s/1440*100)+"%";
+        fe.style.width=((o.e-o.s+1)/1440*100)+"%";
+        fe.style.background=f.couleur;
+        fe.classList.add("it");fe.dataset.famille=f.cle;
+        if((o.e-o.s+1)>=30)fe.textContent=f.code;
+        tip(fe,infoOcc(o));
+      }
+    });
+  });
+}
+/* ---- panneau de détail d'une famille ---- */
+function affPanneauH(cle,j){
+  var f=FAM[cle];if(!f)return;
+  var box=document.getElementById("hPanneau");if(!box)return;
+  HL.panneau=cle;
+  var occ=parJour[j].filter(function(o){return o.t.famille===cle&&visible(o.t);});
+  var fens=occ.filter(function(o){return o.s!==o.e;});
+  var plages,nb;
+  if(cle==="rotation"){plages="00h00 → 24h00 (continu)";nb="fond sonore continu";}
+  else if(!occ.length){plages="absent ce jour";nb="aucun déclenchement";}
+  else{
+    plages=fens.length?fens.map(function(o){return fmt(o.s)+" → "+fmt(o.e);}).join(" · "):"—";
+    nb=occ.length+" déclenchement(s) ce jour";
+  }
+  if(cle==="relais"&&occ.length)nb="1 fenêtre — flux distant, 0 déclenchement local";
+  box.innerHTML="<div class='picto-big' style='background:"+f.couleur+"'>"
+    +"<svg width='24' height='24'><use href='#p-"+f.picto+"' width='24' height='24'/></svg></div>"
+    +"<div><h3>"+esc(f.label)+"</h3><p>"+esc(f.desc)+"</p>"
+    +"<div class='tags'><span class='tag'>"+esc(f.groupe)+"</span>"
+    +(f.file_lib?"<span class='tag'>"+esc(f.file_lib)+"</span>":"")
+    +"<span class='tag'>"+esc(JJ[j])+" · "+esc(plages)+"</span>"
+    +"<span class='tag ok'>"+esc(nb)+"</span></div></div>";
+}
+/* clic sur un symbole -> panneau ; aiguille rafraîchie toutes les 30 s */
+(function(){
+  var sec=document.getElementById("vue-horloge");
+  sec.addEventListener("click",function(e){
+    var cible=e.target;
+    while(cible&&cible!==sec&&!(cible.classList&&cible.classList.contains("it")))cible=cible.parentNode;
+    if(cible&&cible.dataset&&cible.dataset.famille)affPanneauH(cible.dataset.famille,etat.jour);
+  });
+})();
+setInterval(function(){if(etat.vue==="horloge")renderHorloge();},30000);
+
 /* ---------------- vue SEMAINE ---------------- */
 function renderSemaine(){
   var sec=document.getElementById("vue-semaine");
@@ -1597,7 +2092,9 @@ function renderSemaine(){
     var noms=D.familles.filter(function(f){return fams[f.cle];})
       .map(function(f){return f.label;}).join(", ");
     if(noms) tip(cell,"<h4>"+JJ[j]+" "+fmt(hh*60)+" → "+fmt((hh+1)*60)+"</h4>"
-      +"<div class='tt-chemin'>"+esc(noms)+"</div>");
+      +"<div class='tt-chemin'>"+esc(noms)+"</div>"
+      +"<div class='tt-champ'>familles dont un prédicat est vrai dans cette heure "
+      +"— chaque fenêtre tire au début (voir l'horloge du jour)</div>");
     cell.onclick=function(){etat.vue="jour";etat.jour=j;etat.heure=hh;render();};
   });
 }
@@ -1614,7 +2111,8 @@ function renderJour(){
   var famsAffichees=D.familles.filter(function(f){return f.cle!=="rotation"&&parFam[f.cle];});
   var h="<div class='cadre'><div class='cadre-titre'>La journée — "+JJ[j]
     +"<span class='sous'>timeline 24 h, une lane par séquence — cliquez un bloc pour ouvrir son heure</span></div>"
-    +"<div class='aide'>▭ fenêtre du prédicat (plage horaire) · ◆ déclenchement ponctuel (instant)"
+    +"<div class='aide'>▭ fenêtre du prédicat (le déclencheur tire au DÉBUT de la fenêtre) "
+    +"· ◆ instant (le prédicat ne devient vrai qu'à cette minute)"
     +(D.station?" · bande grise pointillée = rotation AutoDJ (fond sonore)":"")+"</div>";
   if(!parJour[j].length){
     h+="<div class='vide-jour'><div class='gros'>Aucune séquence de ce script ne se déclenche le "+JJ[j].toLowerCase()+".</div>";
@@ -1731,8 +2229,8 @@ function renderHeure(){
   var h2="<div class='cadre'><div class='cadre-titre'>L'heure — "+JJ[j]+" "+fmt(h*60)+" → "+fmt((h+1)*60)
     +"<span class='sous'>"+occs.length+" déclenchement(s) dans cette heure</span></div>"
     +"<div class='selecteurs'><div class='sel-jours'>";
-  for(var j2=1;j2<=7;j2++) h2+="<button class='sel-j"+(j2===j?" actif":"")+"' data-j='"+j2+"'>"+JC[j2]+"</button>";
-  h2+="</div><select id='selHeure'>";
+  for(var j2=1;j2<=7;j2++) h2+="<button class='sel-j"+(j2===j?" actif":"")+"' data-j='"+j2+"'>"+JJ[j2]+"</button>";
+  h2+="</div><select id='selHeure' class='form-select'>";
   for(var hh=0;hh<24;hh++) h2+="<option value='"+hh+"'"+(hh===h?" selected":"")+">"+fmt(hh*60)+" – "+fmt((hh+1)*60)+"</option>";
   h2+="</select></div>";
 
@@ -1802,8 +2300,11 @@ function renderHeure(){
       var e=data[m];
       if(!e) continue;
       var heures=Object.keys(e.heures).map(function(x){return (x<10?"0":"")+x;}).join(", ");
-      var html="<h4>"+esc(f.label)+"</h4><div class='tt-champ'>minute :"+fmtMin(m)
-        +(e.inst?" (instant)":" (fenêtre)")+"</div><div class='tt-chemin'>heures : "+heures+"</div>";
+      var html="<h4>"+esc(f.label)+"</h4><div class='tt-champ'>minute "
+        +fmtMin(m)+(e.inst?" — instant récurrent":" — fenêtre récurrente")+"</div>"
+        +"<div class='tt-chemin'>le prédicat porte sur la MINUTE (valable aux heures "
+        +"listées) : tirage à cette minute de chaque heure concernée</div>"
+        +"<div class='tt-chemin'>heures : "+heures+"</div>";
       if(e.inst){
         var p=el("div","pointe",c);
         p.style.background=f.couleur;
@@ -1892,7 +2393,7 @@ function renderTableau(){
       var jours=[],occ=0;
       for(var j=1;j<=7;j++){
         var o=t.occ[String(j)]||[];
-        if(o.length){jours.push(JC[j]);occ+=o.length;}
+        if(o.length){jours.push(JJ[j]);occ+=o.length;}
       }
       var chaine=t.chaine.map(function(c){
         return "<span class='mini-chip"+(c.titres!=null&&c.titres<0?" absent":"")+"'>"
@@ -1974,7 +2475,7 @@ function renderPlaylists(){
   var h="<div class='cadre'><div class='cadre-titre'>Inventaire des sources playlist_* de l'export"
     +"<span class='sous'>"+P.length+" sources · rôles croisés avec les déclencheurs actifs (séquences, TOTH) et les affectations du script</span></div>"
     +"<div class='pl-barre'>"
-    +"<input id='pl-recherche' type='search' placeholder='Filtrer par nom…'>";
+    +"<input id='pl-recherche' class='form-control' type='search' placeholder='Filtrer par nom…'>";
   [["tous","Toutes ("+P.length+")"],["sequence","Séquences ("+comptes.sequence+")"],
    ["toth","TOTH ("+comptes.toth+")"],["libre","Libres ("+comptes.libre+")"],
    ["rotation_candidate","Candidates rotation ("+comptes.rotation_candidate+")"]]
@@ -2038,7 +2539,12 @@ function renderPlaylists(){
   h+="</div>";
   h+="<div>Généré le "+esc(D.meta.genere)+" depuis "+esc(D.meta.fichier)
     +(D.meta.version?" ("+esc(D.meta.version)+(D.meta.date_script?" du "+esc(D.meta.date_script):"")+")":"")
+    +(D.meta.generateur?" · générateur "+esc(D.meta.generateur):"")
     +" · granularité : la minute.</div>";
+  h+="<div>Horloge : tranche / arc / rectangle = fenêtre du prédicat "
+    +"thread.when (le déclencheur tire au DÉBUT de la fenêtre, la séquence joue ensuite "
+    +"en continu) · point = instant (le prédicat ne devient vrai qu'à cette minute) · "
+    +"cloche = sommet horaire TOTH · anneau pointillé = rotation AutoDJ.</div>";
   h+="<div>Les fenêtres affichées sont celles des prédicats "+ "thread.when"
     +" ; la durée réelle de diffusion d'une séquence dépend des pistes tirées (enchaînement continu jusqu'à épuisement de la file). "
     +"Chaîne = ordre réel d'enfilement des push · H = priorité haute (pick_random_and_push) · B = priorité basse (pick_random_and_push_low).</div>";
@@ -2067,15 +2573,16 @@ document.getElementById("btnCsv").onclick=function(){
   var blob=new Blob(["\ufeff"+lignes.join("\n")],{type:"text/csv;charset=utf-8"});
   var a=document.createElement("a");
   a.href=URL.createObjectURL(blob);
-  a.download="grille_sequences_"+JC[j].toLowerCase()+".csv";
+  a.download="grille_sequences_"+JJ[j].toLowerCase()+".csv";
   document.body.appendChild(a);a.click();a.remove();
 };
 
 function render(){
   renderOnglets();
-  ["semaine","jour","heure","tableau","chaine","playlists"].forEach(function(v){
+  ["horloge","semaine","jour","heure","tableau","chaine","playlists"].forEach(function(v){
     document.getElementById("vue-"+v).style.display=(etat.vue===v)?"":"none";
   });
+  if(etat.vue==="horloge")renderHorloge();
   if(etat.vue==="semaine")renderSemaine();
   if(etat.vue==="jour")renderJour();
   if(etat.vue==="heure")renderHeure();
diff --git a/airvs_worker/worker_ubuntu.py b/airvs_worker/worker_ubuntu.py
index 1072ab2..e88064c 100644
--- a/airvs_worker/worker_ubuntu.py
+++ b/airvs_worker/worker_ubuntu.py
@@ -44,7 +44,7 @@
 #                 • Réutilisation du moteur de matching flou de executer_prefill_sheets
 #                 • Dépendance : validation_pool_multiformat.py (même dossier)
 # ═══════════════════════════════════════════════════════════════════
-WORKER_VERSION = "2026.12.22-A"  # FEAT 2026.12.22-A : onglet « Séquences » — le worker télécharge l'export Liquidsoap de la station sur le serveur dédié OVH (GET /api/station/{id}/liquidsoap-config/export — lecture pure, aucun paramètre modifié, gel créneaux/séquences/jingles), régénère la grille via airvs_worker/generateur_grille_sequences.py (livré le 22/12, stdlib seule, importé tel quel) et UPSERT html + data_json + meta dans airvs_sequences_cache (nouvelle table, modèle Phase 20.1) ; tâche SEQUENCES_REGEN interactive GF1 + contrôle auto 1x/jour plage 8h-20h avec md5-skip (le bouton dashboard reste le canal principal — décision exploitant du 22/12) ; data_json stocké dès le lot 1 (prépare le rendu natif Bootstrap — option B — sans migration). Historique : FEAT 2026.12.17-A : promotion multi-heures piges→podcast — le modal saisit Début/Fin en heures RÉELLES (ex 20:07→21:03, passage de minuit géré), le dashboard calcule la fenêtre (fichiers horaires couverts + taille estimée @192k) et le worker CONCATÈNE les fichiers horaires (demuxer ffmpeg) avant la découpe ; pré-vérification d'existence des sources (stat SSH, fail fast), timeout ffmpeg dynamique (180 s fixes → 90+durée/8), garde-fou taille AVANT scp/upload (config.json azuracast2.upload_taille_max_mo, défaut 250 Mo — cohérent avec NGINX_CLIENT_MAX_BODY_SIZE/PHP_MAX_FILE_SIZE à relever dans azuracast.env, procédure CR), interprétation NON destructive du champ Début (l'ancien handler blur réécrivait l'heure horloge en offset), polling modal 35→60 min. Rétro-compatible : source_files absent = comportement d'avant-lot. FIX 2026.11.30-A (lot 30-A) : déplacement BATCH des titres cochés (AZURA_MOVE_MEDIA_BATCH — panneau Programmation, décision exploitant 30/11) + REALIGNEMENT liste blanche polling : AZURA_MOVE_MEDIA/AZURA_EMPTY_PLAYLIST/AZURA_RENAME_MEDIA étaient dans le fichier déployé 25/11 mais jamais commités (tâches restées « en attente » si redéploiement depuis le dépôt) + GF1 pour les 4 opérations retour interactives + fix s.path du flux METADATA_UPDATE (l'indice path du résolveur était toujours vide — passe basename muette pour les éditions du modal, constat étape d du 29/11). Historique : 2026.11.28-A : édition de titre — la résolution AzuraCast s'effectue AVANT l'écriture SQL, sur les valeurs d'AVANT enregistrement (rechercher le NOUVEAU titre = échec systématique : AzuraCast porte encore l'ancien, constat tâche #47141 du 28/11 song 68799 « test ») + auto-réparation du cache mapping après une résolution par recherche (upsert identique au module rotation 21.3 → éditions suivantes instantanées, plus de list_media_all ~35 s) + METADATA_UPDATE en priorité haute GF1. — FIX 28/11 : propagation AzuraCast durcie — 1) lecture OBLIGATOIRE avant écriture : plus aucun PUT « sans fusion » (il aurait écrasé les custom_fields non édités) ni PUT sur média introuvable → nouveau statut echec_get (libellé déjà prévu au blueprint dashboard) ; 2) GET 404 → re-résolution par recherche (le cache mapping peut pointer un média supprimé/déplacé — sonde 28/11 : média 5937 en 404 sur stations 6/7 alors qu'il répondait aux runs du 27/11) ; 3) custom_fields : delta réel (seuls les champs réellement différents partent dans le PUT) + valeurs FORCÉES en chaînes (_cf_pour_put — l'API exige ?string : HTTP 500 TypeError StationMediaCustomField::$value::set() avec un int, tâche #46969 du 28/11). Historique : 2026.11.27-A : hotfix genre (songs.genre inexistant, MySQL 1054 → RadioDJ v2 = songs.id_genre → table genre : lecture LEFT JOIN, écriture nom→id_genre, aucun INSERT, MEDIA_FIELDS genre normalisées fallback+surcharge) ; 2026.11.26-A : 21.7 P2 : tâche METADATA_UPDATE — modal édition média (UPDATE songs SQL d'abord puis PUT AzuraCast delta par station, statuts par canal, marqueur __METADATA_RESULT__) ; + Lot 21.2 : opérations retour (R2 move inter-playlists, R4 vidage playlist, R5 renommage fichier) + résolution media_id mutualisée (cache mapping 21.3 d'abord, fallback list_media) ; 2026.11.25-B : plus aucune clé API dans le dépôt (config.json sanitizés + fallbacks azuracast_api alignés env/config). 2026.11.24-B : 21.4-a : auto-purge RETIRED > seuil — cron 1x/jour 8h-20h + rattrapage GF4, modes observation/execution débrayables (config.json relu par run), plafond + titres_proteges_ids + dossiers_proteges, journal auto_purge (« à supprimer manuellement »), garde resync : REMOVED non dégradé tant que le fichier est présent, journalisation playlist_remove du retrait sticky-bar. Historique : 2026.11.23-A : + D4-a bis : cycle quotidien SYNCHRO_DIFFUSION avec rattrapage au démarrage (machines studio éteintes la nuit) + fix garde journalier (manuelles exclues via trigger_source). Historique antérieur : + T2 SYNCHRO_DIFFUSION : compteurs RadioDJ depuis historique AzuraCast (D1/D2 écrasement+delta, D3 résolveur P3→P4→P5→P6→N1→N2 + ambiguïté +1 tous, D4-a cron quotidien, snapshot bak_songs_counters avant 1er run, journal synchro_diffusion). Plus ancien : Phase 21.3 résolveur mapping/moteur rotation. B : hotfix whitelist SQL. C : hotfix cleanup orphelines (date_debut_execution)
+WORKER_VERSION = "2026.12.25-B"  # FEAT 2026.12.25-B : horloge 24 h + thème sombre + garde générateur (md5-skip : cache régénéré si la version du générateur a changé). Précédemment : FEAT 2026.12.22-A : onglet « Séquences » — le worker télécharge l'export Liquidsoap de la station sur le serveur dédié OVH (GET /api/station/{id}/liquidsoap-config/export — lecture pure, aucun paramètre modifié, gel créneaux/séquences/jingles), régénère la grille via airvs_worker/generateur_grille_sequences.py (livré le 22/12, stdlib seule, importé tel quel) et UPSERT html + data_json + meta dans airvs_sequences_cache (nouvelle table, modèle Phase 20.1) ; tâche SEQUENCES_REGEN interactive GF1 + contrôle auto 1x/jour plage 8h-20h avec md5-skip (le bouton dashboard reste le canal principal — décision exploitant du 22/12) ; data_json stocké dès le lot 1 (prépare le rendu natif Bootstrap — option B — sans migration). Historique : FEAT 2026.12.17-A : promotion multi-heures piges→podcast — le modal saisit Début/Fin en heures RÉELLES (ex 20:07→21:03, passage de minuit géré), le dashboard calcule la fenêtre (fichiers horaires couverts + taille estimée @192k) et le worker CONCATÈNE les fichiers horaires (demuxer ffmpeg) avant la découpe ; pré-vérification d'existence des sources (stat SSH, fail fast), timeout ffmpeg dynamique (180 s fixes → 90+durée/8), garde-fou taille AVANT scp/upload (config.json azuracast2.upload_taille_max_mo, défaut 250 Mo — cohérent avec NGINX_CLIENT_MAX_BODY_SIZE/PHP_MAX_FILE_SIZE à relever dans azuracast.env, procédure CR), interprétation NON destructive du champ Début (l'ancien handler blur réécrivait l'heure horloge en offset), polling modal 35→60 min. Rétro-compatible : source_files absent = comportement d'avant-lot. FIX 2026.11.30-A (lot 30-A) : déplacement BATCH des titres cochés (AZURA_MOVE_MEDIA_BATCH — panneau Programmation, décision exploitant 30/11) + REALIGNEMENT liste blanche polling : AZURA_MOVE_MEDIA/AZURA_EMPTY_PLAYLIST/AZURA_RENAME_MEDIA étaient dans le fichier déployé 25/11 mais jamais commités (tâches restées « en attente » si redéploiement depuis le dépôt) + GF1 pour les 4 opérations retour interactives + fix s.path du flux METADATA_UPDATE (l'indice path du résolveur était toujours vide — passe basename muette pour les éditions du modal, constat étape d du 29/11). Historique : 2026.11.28-A : édition de titre — la résolution AzuraCast s'effectue AVANT l'écriture SQL, sur les valeurs d'AVANT enregistrement (rechercher le NOUVEAU titre = échec systématique : AzuraCast porte encore l'ancien, constat tâche #47141 du 28/11 song 68799 « test ») + auto-réparation du cache mapping après une résolution par recherche (upsert identique au module rotation 21.3 → éditions suivantes instantanées, plus de list_media_all ~35 s) + METADATA_UPDATE en priorité haute GF1. — FIX 28/11 : propagation AzuraCast durcie — 1) lecture OBLIGATOIRE avant écriture : plus aucun PUT « sans fusion » (il aurait écrasé les custom_fields non édités) ni PUT sur média introuvable → nouveau statut echec_get (libellé déjà prévu au blueprint dashboard) ; 2) GET 404 → re-résolution par recherche (le cache mapping peut pointer un média supprimé/déplacé — sonde 28/11 : média 5937 en 404 sur stations 6/7 alors qu'il répondait aux runs du 27/11) ; 3) custom_fields : delta réel (seuls les champs réellement différents partent dans le PUT) + valeurs FORCÉES en chaînes (_cf_pour_put — l'API exige ?string : HTTP 500 TypeError StationMediaCustomField::$value::set() avec un int, tâche #46969 du 28/11). Historique : 2026.11.27-A : hotfix genre (songs.genre inexistant, MySQL 1054 → RadioDJ v2 = songs.id_genre → table genre : lecture LEFT JOIN, écriture nom→id_genre, aucun INSERT, MEDIA_FIELDS genre normalisées fallback+surcharge) ; 2026.11.26-A : 21.7 P2 : tâche METADATA_UPDATE — modal édition média (UPDATE songs SQL d'abord puis PUT AzuraCast delta par station, statuts par canal, marqueur __METADATA_RESULT__) ; + Lot 21.2 : opérations retour (R2 move inter-playlists, R4 vidage playlist, R5 renommage fichier) + résolution media_id mutualisée (cache mapping 21.3 d'abord, fallback list_media) ; 2026.11.25-B : plus aucune clé API dans le dépôt (config.json sanitizés + fallbacks azuracast_api alignés env/config). 2026.11.24-B : 21.4-a : auto-purge RETIRED > seuil — cron 1x/jour 8h-20h + rattrapage GF4, modes observation/execution débrayables (config.json relu par run), plafond + titres_proteges_ids + dossiers_proteges, journal auto_purge (« à supprimer manuellement »), garde resync : REMOVED non dégradé tant que le fichier est présent, journalisation playlist_remove du retrait sticky-bar. Historique : 2026.11.23-A : + D4-a bis : cycle quotidien SYNCHRO_DIFFUSION avec rattrapage au démarrage (machines studio éteintes la nuit) + fix garde journalier (manuelles exclues via trigger_source). Historique antérieur : + T2 SYNCHRO_DIFFUSION : compteurs RadioDJ depuis historique AzuraCast (D1/D2 écrasement+delta, D3 résolveur P3→P4→P5→P6→N1→N2 + ambiguïté +1 tous, D4-a cron quotidien, snapshot bak_songs_counters avant 1er run, journal synchro_diffusion). Plus ancien : Phase 21.3 résolveur mapping/moteur rotation. B : hotfix whitelist SQL. C : hotfix cleanup orphelines (date_debut_execution)
 
 import time
 import datetime
@@ -10396,6 +10396,25 @@ def _md5_export_stable(texte):
     return hashlib.md5(corps.encode('utf-8')).hexdigest()
 
 
+def _version_generateur():
+    """Lot 2026.12.25-B — version (VERSION_GENERATEUR) du générateur déployé
+    à côté du worker. Sert au md5-skip (garde générateur) : la version du
+    cache (meta 'generateur') est comparée à celle du générateur installé.
+    Import sans effet de bord : le générateur n'agit qu'en __main__.
+    Retourne '' si le fichier est illisible (comparaison conservatrice :
+    différent de la version du cache → régénération)."""
+    import importlib.util
+    try:
+        spec = importlib.util.spec_from_file_location(
+            "generateur_sequences", SEQUENCES_GENERATEUR)
+        module = importlib.util.module_from_spec(spec)
+        spec.loader.exec_module(module)
+        return getattr(module, "VERSION_GENERATEUR", "")
+    except Exception:
+        return ""
+
+
+
 def executer_sequences_regen(tache_id, parametres):
     """Lot 2026.12.22-A — SEQUENCES_REGEN : régénère la grille Séquences.
     ① GET export .liq (lecture pure) ② md5 vs cache → si identique :
@@ -10428,7 +10447,7 @@ def executer_sequences_regen(tache_id, parametres):
     cursor = db.cursor(pymysql.cursors.DictCursor)
     try:
         cursor.execute(
-            "SELECT source_md5 FROM airvs_sequences_cache "
+            "SELECT source_md5, meta FROM airvs_sequences_cache "
             "WHERE station_id = %s",
             (station_id,)
         )
@@ -10437,10 +10456,21 @@ def executer_sequences_regen(tache_id, parametres):
         cursor.close()
         db.close()
     if ligne and ligne.get('source_md5') == source_md5:
-        logger(tache_id, "[SEQUENCES] Inchangé (md5 identique) — cache conservé, "
-                         "aucune écriture.")
-        logger(tache_id, "=== TERMINÉ SEQUENCES REGEN (inchangé) ===")
-        return
+        # Lot 2026.12.25-B — garde générateur : un cache écrit par une
+        # ANCIENNE version du générateur est régénéré même si le .liq
+        # n'a pas changé (sinon la nouvelle grille n'apparaîtrait jamais
+        # tant que la config station est stable). Version lue dans la
+        # colonne meta (clé 'generateur', stockée à l'UPSERT).
+        meta_cache = json.loads(ligne.get('meta') or '{}')
+        gen_v = _version_generateur()
+        if meta_cache.get('generateur') == gen_v:
+            logger(tache_id, f"[SEQUENCES] Inchangé (md5 identique, générateur "
+                             f"{gen_v}) — cache conservé, aucune écriture.")
+            logger(tache_id, "=== TERMINÉ SEQUENCES REGEN (inchangé) ===")
+            return
+        logger(tache_id, f"[SEQUENCES] Générateur mis à jour "
+                         f"({meta_cache.get('generateur') or 'inconnu'} → {gen_v}) "
+                         f"— régénération du cache.")
 
     if not os.path.exists(SEQUENCES_GENERATEUR):
         raise RuntimeError(f"Générateur introuvable : {SEQUENCES_GENERATEUR}")
@@ -10499,6 +10529,7 @@ def executer_sequences_regen(tache_id, parametres):
                  json.dumps(donnees, ensure_ascii=False),
                  json.dumps({
                      'nb_triggers': meta.get('nb_triggers'),
+                     'generateur': meta.get('generateur'),
                      'totaux': meta.get('totaux'),
                      'version': meta.get('version'),
                      'fichier': meta.get('fichier'),
-- 
2.47.3

FIN_EMBARQUE_0001
cat > "$TMP/0002.patch" <<'FIN_EMBARQUE_0002'
From 83ef45378d072918c61685a4f269a3c4b3fa159e Mon Sep 17 00:00:00 2001
From: Z User <z@container>
Date: Fri, 25 Dec 2026 15:47:03 +0000
Subject: =?UTF-8?q?docs(cr):=20CR=20remplace=20=E2=80=94=20lot=202026.12.2?=
 =?UTF-8?q?5-B=20+=20protocole=20LISEZMOI=20verifies?=
MIME-Version: 1.0
Content-Type: text/plain; charset=UTF-8
Content-Transfer-Encoding: 8bit

- CR_COURANT.md : lot 2026.12.25-B (horloge 24 h + theme sombre + garde
  generateur), incident LISEZMOI v1 et correctif structurel, recette
  54/54, contexte anterieur compresse
- PROTOCOLE_LIVRAISONS.md §5 : amendement exploitant du 25/12 — tout
  LISEZMOI est verifie mecaniquement avant livraison (commandes executees
  telles quelles sur temoin, chemins reels, etat git en commande de
  controle, deploiement repris du §1) ; un LISEZMOI non verifie ne part
  pas
---
 PROTOCOLE_LIVRAISONS.md      |  12 ++
 comptes_rendus/CR_COURANT.md | 329 ++++++++++++-----------------------
 2 files changed, 123 insertions(+), 218 deletions(-)

diff --git a/PROTOCOLE_LIVRAISONS.md b/PROTOCOLE_LIVRAISONS.md
index e11303f..76891af 100755
--- a/PROTOCOLE_LIVRAISONS.md
+++ b/PROTOCOLE_LIVRAISONS.md
@@ -99,6 +99,18 @@ Dépôt git sur la pige (.17) : `~/Documents/Projets_2026/Projet_AIRVS/dashboard
   bien sur origin/main.
 - LISEZMOI standard (cycle §2), CR remplacé, CHECKSUMS md5 : la forme
   d'une livraison ne se discute plus.
+- **LISEZMOI vérifiés mécaniquement avant livraison (ajout du 25/12/2026,
+  à la demande de l'exploitant : « trouve définitivement un moyen de
+  corriger cela »)** : chaque commande du LISEZMOI exécutable hors pige
+  (empreintes md5, `git apply --check` des patchs sur un dépôt témoin
+  reconstruit à l'état de départ cité, tests du lot rejoués) est exécutée
+  TELLE QUELLE avant livraison ; les commandes propres à la pige (git am,
+  push, redémarrages) voient leurs arguments vérifiés — fichiers du lot
+  présents, chemins complets (jamais de raccourci « lot/ ») ; l'état git
+  de départ est énoncé en commande de CONTRÔLE avec la sortie attendue,
+  jamais en supposition figée ; le déploiement est repris mot pour mot
+  du §1 (le worker lit la repo en place — aucun « cp » à inventer). Un
+  LISEZMOI non vérifié ne part pas.
 
 ## 6. Ce que le protocole a clos (pour mémoire)
 
diff --git a/comptes_rendus/CR_COURANT.md b/comptes_rendus/CR_COURANT.md
index 371e9ce..f53d54f 100755
--- a/comptes_rendus/CR_COURANT.md
+++ b/comptes_rendus/CR_COURANT.md
@@ -2,233 +2,126 @@
 
 > Fichier roulant : remplacé à chaque étape importante (jamais empilé).
 > Historique complet : `git log -p -- comptes_rendus/CR_COURANT.md`.
-> **Mis à jour** : 22/12/2026 (soir, 2ᵉ vague) — **Lot 2026.12.22-A
-> (onglet Séquences) : patchs appliqués (53/53 hors-ligne), worker .17
-> redémarré + dashboard .39 déployé, MAIS 1ᵉʳ passage réel EN ERREUR
-> (MySQL 1292 — date ISO « +00:00 » refusée en DATETIME) → HOTFIX
-> 2026.12.22-B LIVRÉ EN PATCH, EN ATTENTE (git am + redémarrage worker
-> + re-recette + push unique A+B)** — intégration des deux outils du 22/12 (générateur
-> + grille) dans le dashboard, option A validée (iframe + cache MySQL
-> worker), trois décisions tranchées par l'exploitant le 22/12 (position
-> de l'onglet, contrôle auto 1×/jour 8h-20h md5-skip, data_json dès le
-> lot 1) · **Correction de dénomination enregistrée : la machine
-> AzuraCast de production est un « SERVEUR DÉDIÉ OVH SPÉCIFIQUE » et non
-> un « VPS OVH »** (AzuraCast v0.24.1, station 7 « AIRVS 2025-2 ») — le
-> vocabulaire « VPS » historique du code (SYNC_VPS_*, automate__vps_OVH,
-> libellés « Shazam (VPS) ») désigne la même machine, harmonisation
-> éventuelle en lot dédié · Lots 2026.12.17-A OBS + 17-A PROMO +
-> 2026.12.10-A/B/C : CLOS ET POUSSÉS · **Base git** : `597a54f` (21/12)
-> = dernier commit poussé sur GitHub = base du présent lot · En attente
-> exploitant : diagnostic FLAC (`ls -l` + `file`), évolution UI
-> monitoring (onglet actif Station 6/7) · **Vigilance constatée par le
-> test E3 du lot : clé API de repli en dur dans worker_ubuntu.py
-> (préexistante, ~ligne 211 — cf. §5)** · Rédaction : session agent IA
-> du 22/12.
-
-## Dernière étape — Onglet « Séquences » : grille Liquidsoap en cache worker (lot 2026.12.22-A)
-
-### 0. Origine et décisions (22/12)
-
-- Les deux outils livrés le 22/12 — le générateur
-  (`generateur_grille_sequences.py` v2.0, stdlib seule, accepte
-  l'export .liq complet de la station) et la grille HTML autonome
-  (203 Ko, 6 vues : chaîne audio, journée, semaine, heure, tableau,
-  playlists ; 102 déclencheurs + 19 TOTH + 1 relais) — intègrent le
-  dashboard. Pré-étude livrée le 22/12 midi ; l'exploitant a validé
-  **l'option A** (iframe alimentée par un cache MySQL régénéré côté
-  worker) et tranché les trois points en suspens :
-  1. **Position de l'onglet** : section « Antenne », **entre
-     « Programmation avancée » et « Grille éditoriale »** (thème : ce
-     qui est programmé → ce qui se déclenche → ce qui tourne) ;
-  2. **Contrôle auto** : **1×/jour, plage 8h-20h, avec md5-skip**
-     (coût quasi nul) ; le bouton « Régénérer » reste le canal
-     principal ;
-  3. **data_json stocké dès le lot 1** (colonne `data_json`) —
-     gratuit, prépare l'option B (rendu natif Bootstrap) sans
-     migration.
-- **Gel respecté par construction** : créneaux / séquences / jingles
-  intouchables — le lot n'écrit RIEN dans AzuraCast (aucun POST/PUT ;
-  un seul GET d'export en lecture).
-
-### 1. La chaîne de données (lecture pure)
-
-```
-SERVEUR DÉDIÉ OVH — AzuraCast v0.24.1 (station 7 « AIRVS 2025-2 »)
-   │ GET /api/station/7/liquidsoap-config/export (Bearer, clé
-   │ existante du config.json §azuracast ; %include aplatis,
-   │ mots de passe masqués)
-   ▼
-WORKER .17 — tâche SEQUENCES_REGEN (GF1)
-   │ md5 de l'export vs cache → si inchangé : log + arrêt (aucune
-   │ écriture) ; sinon : generateur_grille_sequences.py --verifier
-   │ puis -o html --json ; UPSERT airvs_sequences_cache
-   ▼
-MySQL .30 — table airvs_sequences_cache (1 ligne/station :
-   source_md5, source_taille, date_export, html, data_json, meta,
-   maj_le) ; contrôle auto 1×/jour 8h-20h (garde de file + garde
-   journalière, débrayable sequences.auto_regen_actif=false)
-   ▼
-DASHBOARD .39 (isolé d'internet) — onglet « Séquences » :
-   iframe /api/sequences/grille?v=<md5-8> + en-tête méta + bouton
-   « Régénérer » + statut de la tâche en direct (polling 2 s)
-```
-
-### 2. Contenu du lot — 1 commit feat (`b934b48`, +2999/−8)
+> **Mis à jour : 25/12/2026 (soir) — lot « 2026.12.25-B » (horloge 24 h +
+> thème sombre Bootstrap + garde générateur) : LIVRÉ EN PATCHS v2, EN
+> ATTENTE d'application par l'exploitant (git am + déploiement + recette
+> + push)** · les 3 commits du lot 22/12 (onglet Séquences + hotfix
+> date_export) SONT POUSSÉS — ils forment la base du présent lot ·
+> **Amendement protocole §5 : LISEZMOI vérifiés mécaniquement avant
+> livraison (commit docs du présent lot)**, cf. §2 · Rédaction : session
+> agent IA du 25/12.
+
+## Dernière étape — Lot 2026.12.25-B : horloge 24 h, thème sombre, garde générateur (onglet Séquences)
+
+### 0. Origine (25/12)
+
+- Suite au 1ᵉʳ déploiement de l'onglet Séquences (lot 22/12, poussé),
+  l'exploitant demande : (1) les noms de jours écrits ENTIÈREMENT ;
+  (2) des info-bulles explicites sur les horaires affichés, dans les
+  trois modes d'affichage ; (3) finaliser l'intégration Bootstrap SANS
+  fond blanc — fond noir inversé comme les autres pages du dashboard ;
+  (4) reprise sur le fichier générateur fourni en pièce jointe. Le rendu
+  « horloge 24 h en tranches » avait été validé en maquette le matin
+  même (lot 2026.12.25-A, non commité — donnée d'entrée).
+
+### 1. Contenu livré — 2 commits (1 feat + 1 docs(cr), protocole §4)
 
 | Fichier | Nature |
 |---|---|
-| `airvs_worker/generateur_grille_sequences.py` | NOUVEAU — l'outil v2.0 importé TEL QUEL (livraison 22/12, stdlib seule) |
-| `airvs_worker/worker_ubuntu.py` | section 2026.12.22-A : `lire_config_sequences()`, `_assurer_schema_sequences_cache()`, `_fetch_liquidsoap_export()`, `executer_sequences_regen()` (md5-skip, --verifier puis -o/--json, UPSERT), `_sequences_regen_automatique()` (1×/jour 8h-20h, gardes file+journalière) ; SELECT priorisé + TYPES_PRIORITE_HAUTE + dispatch elif + appel schéma au démarrage ; version 2026.12.22-A |
-| `airvs_dashboard_v2/blueprints/sequences.py` | NOUVEAU — 5 routes (grille, meta, regenerer, task/<id>, task/last), `login_requis`, aucun appel réseau |
-| `airvs_dashboard_v2/app.py` | import + register (15 blueprints, bannière) |
-| `airvs_dashboard_v2/index.html` | item sidebar (entre Programmation avancée et Grille éditoriale) + pane `#nav-sequences` (méta, bouton, zone log, iframe) + `sequences.js?v=1` + `navigation.js?v=5` |
-| `airvs_dashboard_v2/static/js/modules/sequences.js` | NOUVEAU — méta, régénérer + polling 2 s (modèle rotation.js), iframe cache-buster `?v=<md5-8>` |
-| `airvs_dashboard_v2/static/js/modules/navigation.js` | `MAIN_PANE_IDS += 'nav-sequences'` |
-| `airvs_dashboard_v2/deploy_dashboard_vers_windows.sh` | `BLUEPRINT_FILES += blueprints/sequences.py` + `check_cache_buster "sequences.js" 1` |
-| `airvs_worker/config.json.exemple` | §`sequences` : `station_id` (défaut 7), `auto_regen_actif` (défaut true) + note |
-| `airvs_dashboard_v2/config.py` | `WORKER_VERSION_ATTENDUE = '2026.12.22-A'` |
-
-### 3. Tests hors-ligne — 53/53 PASS
-
-`test_lot_20261222.py` (dossier de lot, avec fixture
-`data/liquidsoap_airvs_2025-2.liq` — l'export réel) : A. générateur
-sur l'export réel (vérificateur 102 déclencheurs, 6 vues, autonomie
-réseau, JSON 102/19/1, export_le) · B. worker SEQUENCES_REGEN avec DB
-et fetch simulés (UPSERT complet, md5-skip sans écriture, branchage
-SELECT/GF1/dispatch, contrôle auto débrayable + garde journalière) ·
-C. blueprint Flask (login_requis, méta, grille, regenerer → tâche,
-polling, task/last) · D. DOM/statique (ordre sidebar, pane, includes
-?v=, deploy, config, versions) · E. protocole/sécurité (GET
-uniquement, dashboard sans appel réseau, aucune clé en dur dans les
-fichiers du lot). **Aucun réseau, aucune base, aucun AzuraCast
-requis.**
-
-### 4. Déploiement et recette (protocole §1/§2)
-
-- Déploiement = ① redémarrage du worker (il lit la repo en place —
-  crée `airvs_sequences_cache` au démarrage) ; ② script
-  `deploy_dashboard_vers_windows.sh` + relance Flask sur .39 ; ③
-  recette. Rien d'autre.
-- Recette proposée : (1) worker redémarré → log « Table
-  airvs_sequences_cache créée/vérifiée » ; (2) 1er passage (bouton ou
-  auto 8h-20h) → export récupéré, tâche terminée, `meta.nb_triggers` =
-  102 ; (3) onglet « Séquences » : grille complète dans l'iframe, 6
-  vues navigables, en-tête méta (export .liq <md5-8> · exporté le
-  22/12 11:58) ; (4) second clic sans changement du .liq → tâche
-  terminée « Inchangé (md5 identique) », aucune écriture ; (5)
-  Ctrl+Shift+R : version affichée = version du cache ; (6) KO simulé :
-  `git reset --hard origin/main` + redémarrages → retour à l'état
-  GitHub.
-- **Point confirmé au 1er passage (22/12)** : le GET d'export répond
-  HTTP 200 avec la clé worker — **pas de 403** (§5.3 CLOS).
-
-### 4bis. Hotfix 2026.12.22-B — date_export ISO → DATETIME (erreur 1292)
-
-- **Constat au 1er passage réel (22/12 soir, tâche #54715)** : export
-  récupéré (183 337 octets, md5 65fde382…), parsage OK, puis
-  `OperationalError: (1292, "Incorrect datetime value:
-  '2026-12-22T15:11:26+00:00' for column date_export")` — l'ISO 8601
-  de l'en-tête « # Exported » (suffixe fuseau) est refusé par MySQL
-  pour une colonne DATETIME. **Les tests hors-ligne ne pouvaient pas
-  l'attraper** : le faux curseur n'interprète pas les types SQL
-  (limite assumée de la recette sans base — un conteneur MySQL de
-  test pourrait l'équilibrer, à décider en lot dédié si l'exploitant
-  le souhaite).
-- **Complément découvert au 1er passage — en-tête horodaté à chaque
-  GET** : la fixture porte « # Exported 2026-12-22T11:58:31+00:00 »
-  (heure de sa capture) et l'export live « 2026-12-22T15:11:26+00:00 »
-  (heure de la tâche) — AzuraCast régénère l'export à chaque requête
-  avec un horodatage neuf → le md5 du texte brut changerait à chaque
-  GET et le md5-skip (décision 22/12) ne se déclencherait jamais.
-  Le hotfix hashe donc le CONTENU seul (lignes « # Exported »
-  retirées — `_md5_export_stable()`) : empreinte stable à config
-  identique ; en cas d'écart, régénération de trop, jamais de cache
-  périmé.
-- **Correctif (worker seul — dashboard inchangé, version
-  2026.12.22-A conservée)** : nouvelles fonctions
-  `_iso_vers_datetime_mysql()` (en-tête normalisé en
-  « YYYY-MM-DD HH:MM:SS » UTC avant l'UPSERT ; None si invalide →
-  colonne NULL ; l'ISO d'origine reste dans data_json) et
-  `_md5_export_stable()` (md5 du contenu).
-  sequences.js affichait déjà les deux formats (.replace('T',' ')) —
-  rien à redéployer sur .39. Schéma inchangé (la colonne était déjà
-  DATETIME) : aucune migration. Log « Cache mis à jour » enrichi de
-  la date d'export.
-- **Tests étendus 53 → 55** : B4 attend le format DATETIME MySQL ;
-  B4b verrouille la normalisation (UTC, « Z », « +01:00 », invalide,
-  None) ; B4c verrouille le md5 de contenu (même contenu ≠
-  horodatage → même md5). **55/55 PASS vérifiés sur base 597a54f +
-  patchs A + B.**
-- **Déploiement du hotfix = `git am` + redémarrage du worker .17,
-  RIEN sur .39** ; puis re-recette (points 2-5 du §4). Le md5
-  affiché en méta devient l'empreinte du CONTENU (stable à config
-  inchangée — log worker : « md5 contenu … ») ; l'en-tête
-  « exporté le » porte, lui, l'heure du dernier GET d'export.
+| `airvs_worker/generateur_grille_sequences.py` | v2026.12.25-B — vue HORLOGE (cadran en tranches / anneaux / lignes), thème sombre Bootstrap autonome (aucun CDN), jours entiers, info-bulles explicites, familles enrichies (code/picto/groupe/desc) |
+| `airvs_worker/worker_ubuntu.py` | GARDE GÉNÉRATEUR : le md5-skip compare AUSSI la clé `meta 'generateur'` du cache à `VERSION_GENERATEUR` — un cache écrit par une ancienne version du générateur est RÉGÉNÉRÉ même si le .liq source n'a pas changé ; `SELECT source_md5, meta` ; méta `generateur` stockée à l'UPSERT ; `_version_generateur()` (import sans effet de bord) ; `WORKER_VERSION 2026.12.25-B` |
+| `airvs_dashboard_v2/config.py` | `WORKER_VERSION_ATTENDUE = 2026.12.25-B` |
+| `airvs_dashboard_v2/blueprints/sequences.py` | `_page_message` sombre (#0F172A / #E2E8F0) |
+| `airvs_dashboard_v2/index.html` | iframe `#seq-iframe` : fond `#fff` → `#0f172a` |
+| `PROTOCOLE_LIVRAISONS.md` | amendement §5 (voir §2) |
+
+### 2. L'incident LISEZMOI — et le correctif structurel (demande exploitant : « trouve définitivement un moyen de corriger cela »)
+
+- Le LISEZMOI v1 du lot contenait des erreurs de commandes et de
+  consignes : chemins raccourcis « lot/ » (le dossier réel étant
+  `lot_2026.12.25-B_horloge_theme_noir`), état git supposé « 3 commits
+  non poussés » alors qu'ils VENAIENT d'être poussés, consigne « cp du
+  générateur dans airvs_worker/ » CONTRAIRE au protocole §1 (la repo est
+  le dossier de production du worker — le git am suffit, aucune copie),
+  absence du contrôle d'empreintes et d'une annulation en une commande,
+  test lançable depuis un dossier ambigu.
+- **Correctif structurel (amendement protocole §5, présent lot)** :
+  tout LISEZMOI est désormais vérifié MÉCANIQUEMENT avant livraison —
+  les commandes exécutables hors pige sont exécutées telles quelles sur
+  un dépôt témoin reconstruit à l'état de départ cité (git apply --
+  check, git am, tests rejoués) ; les chemins cités existent réellement
+  ; l'état git de départ devient une commande de contrôle avec sortie
+  attendue. La v2 du LISEZMOI du présent lot est la première à passer ce
+  contrôle (vérificateur rejoué : 0 erreur).
+- **Constat associé, corrigé dans le même lot** : sans la garde
+  générateur, le md5-skip aurait conservé l'ANCIENNE grille claire en
+  cache (le .liq source ne changeant pas à config stationnaire) — la
+  recette « Régénérer → grille sombre » aurait échoué. C'est en
+  rédigeant le contrôle mécanique que le piège a été détecté.
+
+### 3. Tests hors-ligne — 54/54 PASS (rejoués sur témoin)
+
+`test_lot_20261225b.py` (dossier du lot, export .liq de recette
+EMBARQUÉ — aucun fichier externe, aucun réseau, aucune base réelle) :
+H1–H9 générateur (version, horloge 3 modes, Bootstrap réel sans CDN,
+jours entiers aux 4 points d'usage, info-bulles, familles, API
+inchangée, CLI --verifier/-o/--json, rétro-compatibilité des vues du lot
+22) + **W1–W4 worker** (garde : régénération quand la version du
+générateur diffère, skip quand tout est identique, `_version_generateur()`
+renvoie 2026.12.25-B, méta `generateur` stockée dans l'UPSERT).
+
+### 4. Déploiement et recette (protocole §1/§2, repris mot pour mot)
+
+- Déploiement : ① redémarrage du worker .17 (la repo est son dossier de
+  production — le git am a déjà tout mis à jour, AUCUNE copie) ;
+  ② `deploy_dashboard_vers_windows.sh` + relance Flask sur .39 ;
+  ③ recette. Rien d'autre.
+- Recette : « 🔄 Régénérer » → log « [SEQUENCES] Générateur mis à jour
+  (2026.12.22-A → 2026.12.25-B) — régénération du cache » puis
+  « Cache mis à jour : 102 déclencheurs… » — la grille NOIRE en horloge
+  remplace l'ancienne dans l'iframe ; jours en toutes lettres ;
+  2ᵉ clic → « Inchangé (md5 identique, générateur 2026.12.25-B) — cache
+  conservé, aucune écriture » ; Ctrl+Shift+R ; KO simulé : `git reset
+  --hard origin/main` + redémarrages. Push unique ensuite.
 
 ### 5. Points de vigilance
 
-1. **Clé API de repli en dur dans worker_ubuntu.py (~ligne 211)** —
-   constatée par le test E3 du lot (le scan est donc limité à la
-   nouvelle section). PRÉEXISTANTE sur origin/main : elle échappe au
-   hotfix 2026.11.25-B (« plus aucune clé API dans le dépôt »).
-   Hors périmètre du présent lot — à traiter en lot dédié si l'exploitant
-   le décide (retrait du repli, clé uniquement via config.json/env).
-2. **Contrat API au tag exact** (protocole §3) : vérifié sur le code
-   v0.24.1 Stable (identique au déployé — en-tête de l'export réel à
-   l'appui). Si AzuraCast est mis à jour entre-temps, reverrouiller
-   `ExportAction.php` au nouveau tag avant d'appliquer le lot.
-3. **Rôle de la clé API** : l'export est un GET station-scoped ; la
-   clé worker devrait suffire — **CONFIRMÉ au 1er passage du 22/12
-   (HTTP 200, pas de 403)**.
-4. **iframe** : page interne (pas de sandbox), hauteur
-   `calc(100vh − 250px)`, src suffixée `?v=<md5-8>` (cache-buster).
-5. **Déclencheur TEST « Lundi — C4 test 19h45-19h59 »** : il apparaît
-   dans la grille (marqué TEST par le générateur) — cohérent avec le
-   dossier du 22/12 ; il disparaîtra de l'affichage le jour où il
-   sera nettoyé côté station.
-6. **Station 6** : paramétrable (`sequences.station_id`) mais hors
-   périmètre du lot (station 7 par défaut).
-7. **Dénomination** : « serveur dédié OVH » partout dans le lot ; le
-   vocabulaire « VPS » historique du code (SYNC_VPS_*,
-   `automate__vps_OVH`, libellés sidebar) désigne la même machine —
-   harmonisation éventuelle en lot dédié.
+1. `categories_radiodj.json` : modification locale non commitée (dossier
+   22/12) — hors périmètre, aucun patch du lot ne la touche.
+2. `WORKER_VERSION` (worker) et `WORKER_VERSION_ATTENDUE` (dashboard)
+   montent ENSEMBLE à 2026.12.25-B : redémarrer le worker APRÈS le git
+   am et AVANT de servir la nouvelle page (l'appariement des versions
+   reste le garde-fou de déploiement).
+3. Le md5 comparé reste celui du CONTENU du .liq (hotfix 22/12-B
+   inchangé) : la garde générateur s'y AJOUTE sans le modifier.
+4. La v1 du lot (LISEZMOI erroné + 2 patchs séparés générateur /
+   dashboard, sans garde) est REMPLACÉE par la v2 : si des patchs v1
+   avaient déjà été appliqués, `git reset --hard origin/main` avant
+   d'appliquer la v2 (rien n'avait été poussé).
 
 ## Contexte antérieur (clos — détail dans `git log`)
 
-- **Lot 2026.12.17-A OBS (player K53SC)** — CLOS, POUSSÉ : fix v2
-  (`--quiet`, exit codes, garde fantôme, socket 30 s) déployé sur
-  .37, recettes PASSÉES ; évolution UI monitoring reportée (cf.
-  en-tête).
-- **Lot 2026.12.17-A PROMO (promotion multi-heures piges→podcast)** —
-  CLOS, POUSSÉ : recette 6/6 (dont garde-fou taille 19 Mo vs seuil 5)
-  ; nettoyage fait le 20/12 ; la faiblesse « cache-buster
-  piges-podcasts.js non incrémenté » a été CLOS par `597a54f`
-  (v1→v2, contrôle au deploy). En observation : promotion nocturne,
-  enquête crons/backup AzuraCast #2, épisode orphelin
-  « GINETTE KOLINKA », nettoyage /tmp 50478 (worker + serveur dédié).
-- **Lots 2026.12.10-A/B/C** — CLOS, POUSSÉS : timeouts scp/upload,
-  extraction erreur ffmpeg ; **diagnostic FLAC (`ls -l` + `file`)
-  EN ATTENTE de l'exploitant** → décidera du lot D.
-- **21.4-a auto-purge RETIRED** — observation active (runs
-  journaliers) ; bascule `execution` après 2-3 runs conformes.
+- **Lot 22/12-A + hotfix 22/12-B (onglet Séquences)** : POUSSÉS le
+  25/12 (recette 55/55, md5-skip réel vérifié) — base du présent lot.
+- 2026.12.25-A (maquette horloge) : donnée d'entrée du présent lot, non
+  commitée.
+- Lots 2026.12.10-A/B/C, 2026.12.17-A OBS/PROMO : clos, poussés.
+  Diagnostic FLAC (`ls -l` + `file`) et évolution UI monitoring : en
+  attente exploitant. 21.4-a auto-purge : observation active (runs
+  journaliers conformes). Vigilance clé API worker ~ligne 211 : lot
+  dédié à décider.
 
 ## État Phase 21
 
-- 21.1 FAIT · 21.3 FAIT · 21.2 CLOS · **21.4-a OBSERVATION ACTIVE** ·
-  21.7 : P1 CLOSE · P2 VALIDÉE ; **lots 2026.11.30-A/30-B, 12.10-A/B/C,
-  17-A OBS, 17-A PROMO : CLOS ET POUSSÉS** ; **lot 2026.12.22-A
-  (onglet Séquences) : appliqué + déployé le 22/12, 1er passage en
-  erreur 1292 → hotfix 2026.12.22-B LIVRÉ — application, re-recette
-  et push EN ATTENTE** ; 21.5 mis de côté (jumeaux AzuraCast
-  + fusion genres à cadrer) ; reste 21.6 (~2-3 j) ; 21.7 P3 (onglet
-  « Fichier »), P4 ensuite.
-- **Prochaines étapes** : (1) appliquer le hotfix 2026.12.22-B (git
-  am → redémarrage worker .17 — RIEN sur .39 → re-recette §4/§4bis →
-  push unique A+B) ; (2) `ls -l` + `file` sur
-  les 6 FLAC en cause → lot D éventuel ; (3) **évolution UI
-  monitoring** (onglet actif distinct par station — cadrage en lot
-  dédié) ; (4) promotion nocturne + enquête crons/backup AzuraCast
-  #2, épisode orphelin « GINETTE KOLINKA », /tmp 50478 ; (5) runs
-  journaliers 21.4-a puis bascule execution ; (6) décision clé API
-  en dur worker (§5.1) ; (7) jumeaux AzuraCast 27418 (21.5) ;
-  (8) 21.7 P3, annexe A, P4 ; (9) 21.6.
+- 21.1 FAIT · 21.3 FAIT · 21.2 CLOS · **21.4-a OBSERVATION ACTIVE** ;
+  lots 11.30, 12.10, 12.17, 22/12 : clos/poussés ; **lot 2026.12.25-B
+  : LIVRÉ EN PATCHS v2 — application, déploiement, recette et push EN
+  ATTENTE** ; 21.5 mis de côté ; reste 21.6 (~2-3 j) ; 21.7 P3/P4.
+- **Prochaines étapes** : (1) appliquer le lot 2026.12.25-B (checkout
+  main → pull → git am 0001+0002 → redémarrage worker → deploy
+  Windows-39 → recette §4 → push unique) ; (2) diagnostic FLAC → lot D
+  éventuel ; (3) évolution UI monitoring ; (4) promotion nocturne,
+  enquête crons/backup AzuraCast #2, orphelin « GINETTE KOLINKA »,
+  /tmp 50478 ; (5) runs 21.4-a puis bascule execution ; (6) décision
+  clé API worker ; (7) jumeaux AzuraCast 27418 (21.5) ; (8) 21.7 P3,
+  annexe A, P4 ; (9) 21.6.
-- 
2.47.3

FIN_EMBARQUE_0002
cat > "$TMP/test_lot_20261225b.py" <<'FIN_EMBARQUE_TEST'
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
FIN_EMBARQUE_TEST
cat > "$TMP/CHECKSUMS" <<'FIN_EMBARQUE_CHK'
0784b6a535d5dcce19a73a970d401804  0001.patch
a4ff2a6623aa7b3dc64d16d2c6e1f55b  0002.patch
e5add183024ecbcff28cfd47f97288e8  test_lot_20261225b.py
FIN_EMBARQUE_CHK
( cd "$TMP" && md5sum -c CHECKSUMS > /dev/null ) \
    || die "empreintes du contenu embarqué incorrectes — téléchargement corrompu : retéléchargez le script"

echo "== [5/5] application des 2 commits + recette =="
if [ "${DEJA:-0}" != "1" ]; then
    git am "$TMP/0001.patch" \
        || { git am --abort 2>/dev/null; die "git am 0001 a échoué — envoyez-moi la sortie complète"; }
    git am "$TMP/0002.patch" \
        || { git am --abort 2>/dev/null; die "git am 0002 a échoué — envoyez-moi la sortie complète"; }
    echo "   2 commits créés (LOCAUX — rien n'est poussé)"
else
    echo "   git am ignoré (lot déjà appliqué)"
fi
echo "   recette — 60 tests, lancée depuis la racine de la repo :"
echo
python3 "$TMP/test_lot_20261225b.py" \
    || die "recette échouée — envoyez-moi la sortie complète"

echo
echo "====================================================================="
echo " LOT 2026.12.25-B APPLIQUÉ — RECETTE OK — RIEN N'EST POUSSÉ"
echo "====================================================================="
echo " Suite (LISEZMOI v2 ⑤⑥⑧) :"
echo "  5. Redémarrer le worker sur .17 — la repo est son dossier de"
echo "     production : le git am ci-dessus a DÉJÀ mis à jour générateur +"
echo "     worker. AUCUNE copie de fichier à faire."
echo "  6. Déployer le dashboard : airvs_dashboard_v2/deploy_dashboard_vers_windows.sh"
echo "     puis relancer Flask. Recette navigateur : onglet « Séquences » →"
echo "     bouton « Régénérer » → grille NOIRE en horloge 24 h ; second clic →"
echo "     log « Inchangé (md5 identique, générateur 2026.12.25-B) »."
echo "  8. Si recette OK : git push origin main"
echo "     Annulation à tout moment : git reset --hard origin/main"
echo "====================================================================="
