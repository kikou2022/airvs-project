#!/usr/bin/env bash
# ============================================================================
#  INSTALLEUR AUTOCONTENU — Lot 2026.12.26-A « ergonomie de la grille »
# ----------------------------------------------------------------------------
#  séparation visuelle des lignes de séquence (chaque mode) · détourage des
#  cadrans par un cercle marqué · fenêtre d'affichage de la grille DOUBLÉE.
#
#  CE FICHIER CONTIENT TOUT : les 2 patchs git + la recette (68 tests).
#  Rien d'autre à télécharger. Rien à extraire. Aucun dossier de lot requis.
#
#  Usage  : bash installe_lot_20261226A.sh [chemin-de-la-repo]
#  Défaut : ~/Documents/Projets_2026/Projet_AIRVS/dashboard
#
#  Prérequis : lot 2026.12.25-B APPLIQUÉ (local, non poussé) — le
#  contrôleur refuse sinon. Les 2 commits créés restent LOCAUX.
#  Ré-exécutable sans risque (2e passage : lot détecté, recette seule).
#  Annulation juste après installation : git reset --hard HEAD~2
#  (retire les 2 commits du lot 26-A, garde le lot 25-B).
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

echo "== [3/5] contrôle de la base : lot 2026.12.25-B appliqué =="
GEN="airvs_worker/generateur_grille_sequences.py"
[ -f "$GEN" ] || die "générateur introuvable — le lot 2026.12.25-B n'est pas appliqué dans cette repo"
DEJA=0
if grep -q 'VERSION_GENERATEUR = "2026.12.26-A"' "$GEN"; then
    DEJA=1
    echo "   base OK — le lot 26-A est DÉJÀ appliqué : passage direct à la recette"
elif grep -q 'VERSION_GENERATEUR = "2026.12.25-B"' "$GEN"; then
    echo "   base OK (générateur 2026.12.25-B présent) — HEAD : $(git log --oneline -1)"
else
    die "générateur ni 25-B ni 26-A — appliquer d'abord le lot 2026.12.25-B (bash installe_lot_20261225B.sh)"
fi

echo "== [4/5] écriture des fichiers embarqués + contrôle md5 =="
TMP="$(mktemp -d /tmp/lot26a.XXXXXX)" || die "mktemp impossible"
trap 'rm -rf "$TMP"' EXIT
cat > "$TMP/0001.patch" <<'FIN_EMBARQUE_0001'
From 76eabdfd6b658779c256e123b28c0d167762460a Mon Sep 17 00:00:00 2001
From: Z <z@container>
Date: Fri, 25 Dec 2026 16:47:34 +0000
Subject: [PATCH 1/2] =?UTF-8?q?feat(sequences):=20ergonomie=20lecture=20?=
 =?UTF-8?q?=E2=80=94=20separation=20lignes=20+=20detourage=20cadrans=20+?=
 =?UTF-8?q?=20fenetre=20double?=
MIME-Version: 1.0
Content-Type: text/plain; charset=UTF-8
Content-Transfer-Encoding: 8bit

generateur v2026.12.26-A :
- filets renforces (var(--ligne2)) + zebrure alternee sur journée,
  patron de l'heure, tableau et horloge 'lignes horaires' (piste teinte
  comprise) ; maille semaine doublee (2 px)
- detourage : cercle exterieur r 237 + cercle du moyeu r 120 en mode
  cadran ; cercle r 242 + graduations degagees r 254 (anneaux compactes
  pas 13) en mode anneaux
- VERSION_GENERATEUR 2026.12.25-B -> 2026.12.26-A (la garde generateur
  declenche la regeneration du cache au premier Régénérer)

dashboard index.html : iframe #seq-iframe hauteur DOUBLÉE
calc(100vh - 250px) -> calc(200vh - 500px), min-height 480 -> 960 px
---
 airvs_dashboard_v2/index.html               |  4 +--
 airvs_worker/generateur_grille_sequences.py | 36 +++++++++++++++------
 2 files changed, 28 insertions(+), 12 deletions(-)

diff --git a/airvs_dashboard_v2/index.html b/airvs_dashboard_v2/index.html
index f98f341..f1c0bf6 100755
--- a/airvs_dashboard_v2/index.html
+++ b/airvs_dashboard_v2/index.html
@@ -4292,10 +4292,10 @@
                     </div>
                 </div>
 
-                <!-- Grille (page autonome servie par le cache worker) -->
+                <!-- Grille (page autonome servie par le cache worker) — fenêtre doublée (lot 2026.12.26-A) -->
                 <iframe id="seq-iframe" title="Grille des séquences"
                         src="/api/sequences/grille"
-                        style="width: 100%; height: calc(100vh - 250px); min-height: 480px; border: 1px solid rgba(148,163,184,0.35); border-radius: 6px; background: #0f172a;">
+                        style="width: 100%; height: calc(200vh - 500px); min-height: 960px; border: 1px solid rgba(148,163,184,0.35); border-radius: 6px; background: #0f172a;">
                 </iframe>
             </div>
 
diff --git a/airvs_worker/generateur_grille_sequences.py b/airvs_worker/generateur_grille_sequences.py
index f5d7c49..3c3429d 100755
--- a/airvs_worker/generateur_grille_sequences.py
+++ b/airvs_worker/generateur_grille_sequences.py
@@ -97,7 +97,7 @@ import sys
 from datetime import datetime
 from pathlib import Path
 
-VERSION_GENERATEUR = "2026.12.25-B"   # horloge 24 h + thème sombre Bootstrap
+VERSION_GENERATEUR = "2026.12.26-A"   # ergonomie : séparation des lignes + détourage des cadrans + fenêtre doublée
 
 JOURS = {1: "Lundi", 2: "Mardi", 3: "Mercredi", 4: "Jeudi",
          5: "Vendredi", 6: "Samedi", 7: "Dimanche"}
@@ -1275,8 +1275,9 @@ h1{font-size:21px;margin:0;letter-spacing:-.2px}
 .tick{position:absolute;bottom:12px;height:9px;width:1px;background:var(--ligne2)}
 .tick.majeur{bottom:8px;height:13px;background:#94A3B8}
 .tick-lbl{position:absolute;bottom:-2px;font-size:10px;color:var(--muet);transform:translateX(-50%)}
-.lane{display:flex;align-items:stretch;border-top:1px solid var(--ligne)}
-.lane:last-child{border-bottom:1px solid var(--ligne)}
+.lane{display:flex;align-items:stretch;border-top:1px solid var(--ligne2);padding:4px 0}
+.lane:nth-child(even){background:rgba(148,163,184,.14)}
+.lane:last-child{border-bottom:1px solid var(--ligne2)}
 .lane-lib{flex:0 0 196px;padding:5px 10px 5px 2px;display:flex;flex-direction:column;justify-content:center;gap:1px}
 .lane-lib b{color:var(--encre);font-size:12px}
 .lane-lib .cnt{font-size:10.5px;color:var(--muet)}
@@ -1291,8 +1292,8 @@ h1{font-size:21px;margin:0;letter-spacing:-.2px}
 .vide-jour .gros{font-size:15px;font-weight:600;color:var(--encre)}
 .vide-jour .note{font-size:12.5px;color:var(--muet);margin-top:6px;max-width:640px;margin-left:auto;margin-right:auto}
 /* ---- semaine ---- */
-.sem-grid{display:grid;grid-template-columns:108px repeat(24,1fr) 46px;gap:1px;
-  background:var(--ligne);border:1px solid var(--ligne);border-radius:9px;overflow:hidden;margin-top:12px}
+.sem-grid{display:grid;grid-template-columns:108px repeat(24,1fr) 46px;gap:2px;
+  background:var(--ligne2);border:1px solid var(--ligne2);border-radius:9px;overflow:hidden;margin-top:12px}
 .sem-head{background:var(--surface);font-size:9px;color:var(--muet);text-align:center;padding:4px 0}
 .sem-jour{background:var(--surface);font-size:11.5px;color:var(--encre2);
   padding:5px 7px;display:flex;flex-direction:column;justify-content:center;line-height:1.25}
@@ -1310,7 +1311,8 @@ h1{font-size:21px;margin:0;letter-spacing:-.2px}
 .sel-j{border:1px solid var(--ligne2);background:var(--panneau2);border-radius:6px;padding:4px 9px;
   font-size:11.5px;cursor:pointer;color:var(--encre2);font-family:inherit}
 .sel-j.actif{background:var(--accent);color:#04283F;border-color:var(--accent);font-weight:600}
-.patron-ligne{display:flex;align-items:center;border-top:1px dashed var(--ligne)}
+.patron-ligne{display:flex;align-items:center;border-top:1px solid var(--ligne2);padding:3px 0}
+.patron-ligne:nth-child(even){background:rgba(148,163,184,.14)}
 .patron-lib{flex:0 0 196px;padding:2px 10px 2px 2px;font-size:11px;color:var(--encre2);line-height:1.3}
 .patron-lib b{color:var(--encre);font-size:11.5px;display:block}
 .patron-cases{flex:1;display:grid;grid-template-columns:repeat(60,1fr);height:26px}
@@ -1360,7 +1362,8 @@ h1{font-size:21px;margin:0;letter-spacing:-.2px}
 table.tabl{width:100%;border-collapse:collapse;font-size:12px;background:var(--panneau)}
 .tabl th{position:sticky;top:0;background:var(--surface);text-align:left;font-size:10.5px;
   letter-spacing:.4px;color:var(--muet);padding:8px 10px;border-bottom:1px solid var(--ligne2);white-space:nowrap}
-.tabl td{padding:7px 10px;border-bottom:1px solid var(--ligne);vertical-align:top}
+.tabl td{padding:8px 10px;border-bottom:1px solid var(--ligne2);vertical-align:top}
+.tabl tbody tr:nth-child(even) td{background:#101A2E}
 .tabl tr:hover td{background:var(--surface)}
 .col-ligne{color:var(--muet);font-size:11px;white-space:nowrap}
 .mono{font-family:ui-monospace,Consolas,"Courier New",monospace;font-size:11px;color:var(--encre2)}
@@ -1459,7 +1462,10 @@ table.tabl{width:100%;border-collapse:collapse;font-size:12px;background:var(--p
 .h-lt .fam{margin-left:auto;font-size:11px;color:var(--muet)}
 .h-entetes{display:flex;margin-left:210px;color:var(--muet);font-size:10.5px}
 .h-entetes div{flex:1;text-align:center;white-space:nowrap}
-.h-lane{display:flex;align-items:stretch;margin-bottom:8px}
+.h-lane{display:flex;align-items:stretch;margin-bottom:6px;padding:6px 0 10px;
+  border-bottom:1px solid var(--ligne2)}
+.h-lane:nth-child(odd){background:rgba(148,163,184,.14)}
+.h-lane:nth-child(odd) .h-piste:not(.h-fond-rot){background:#132038}
 .h-lane .lab{width:210px;flex:0 0 auto;display:flex;align-items:center;gap:8px;
   font-size:12px;padding-right:8px;color:var(--encre)}
 .h-lane .lab .pu{width:24px;height:24px;border-radius:6px;display:flex;align-items:center;
@@ -1809,6 +1815,11 @@ function dessCadran(zone,j,occs){
       tx.textContent=fmt(t);svg.appendChild(tx);
     }
   }
+  /* détourage du cadran : cercle extérieur bien marqué + cercle du moyeu */
+  svg.appendChild(sv("circle",{cx:280,cy:280,r:237,fill:"none",
+    stroke:"#94A3B8","stroke-width":2.5}));
+  svg.appendChild(sv("circle",{cx:280,cy:280,r:120,fill:"none",
+    stroke:"#334155","stroke-width":1.5}));
   /* tranches par famille (fenêtres) + points (instants) + cloches (TOTH) */
   var pose=[];
   occs.forEach(function(o){
@@ -1896,7 +1907,7 @@ function dessAnneaux(zone,j,occs){
   box.appendChild(svg);
   var liste=el("div","h-liste",box);
   D.familles.forEach(function(f,i){
-    var r=100+i*15;
+    var r=100+i*13;
     if(f.cle==="rotation"){
       rotationSegments(j).forEach(function(sg){
         var p=sv("path",{d:pathArc(r,sg[0],sg[1]+1),fill:"none",stroke:f.couleur,
@@ -1926,13 +1937,18 @@ function dessAnneaux(zone,j,occs){
     });
     svg.appendChild(g);
   });
+  /* détourage : cercle extérieur bien marqué + cercle du moyeu */
+  svg.appendChild(sv("circle",{cx:280,cy:280,r:242,fill:"none",
+    stroke:"#94A3B8","stroke-width":2.5}));
+  svg.appendChild(sv("circle",{cx:280,cy:280,r:88,fill:"none",
+    stroke:"#334155","stroke-width":1.5}));
   /* aiguille + graduations 3 h */
   var d=new Date(),tm=d.getHours()*60+d.getMinutes();
   var n1=polar(60,tm),n2=polar(250,tm);
   svg.appendChild(sv("line",{x1:n1[0],y1:n1[1],x2:n2[0],y2:n2[1],stroke:"#EF4444",
     "stroke-width":2,opacity:.8}));
   for(var t=0;t<1440;t+=180){
-    var lp=polar(262,t),tx=sv("text",{x:lp[0],y:lp[1]+4,"text-anchor":"middle",
+    var lp=polar(254,t),tx=sv("text",{x:lp[0],y:lp[1]+4,"text-anchor":"middle",
       "font-size":12,"class":"svg-muet"});
     tx.textContent=fmt(t);svg.appendChild(tx);
   }
-- 
2.47.3

FIN_EMBARQUE_0001
cat > "$TMP/0002.patch" <<'FIN_EMBARQUE_0002'
From d9554d0c236a265a5d93fa396425237946cdd85f Mon Sep 17 00:00:00 2001
From: Z <z@container>
Date: Fri, 25 Dec 2026 16:47:34 +0000
Subject: [PATCH 2/2] =?UTF-8?q?docs(cr):=20CR=20remplace=20=E2=80=94=20lot?=
 =?UTF-8?q?=202026.12.26-A=20+=20protocole=20installateur=20autocontenu?=
MIME-Version: 1.0
Content-Type: text/plain; charset=UTF-8
Content-Transfer-Encoding: 8bit

---
 PROTOCOLE_LIVRAISONS.md      |  17 +++
 comptes_rendus/CR_COURANT.md | 209 +++++++++++++++++------------------
 2 files changed, 120 insertions(+), 106 deletions(-)

diff --git a/PROTOCOLE_LIVRAISONS.md b/PROTOCOLE_LIVRAISONS.md
index 76891af..2c81956 100755
--- a/PROTOCOLE_LIVRAISONS.md
+++ b/PROTOCOLE_LIVRAISONS.md
@@ -111,6 +111,23 @@ Dépôt git sur la pige (.17) : `~/Documents/Projets_2026/Projet_AIRVS/dashboard
   jamais en supposition figée ; le déploiement est repris mot pour mot
   du §1 (le worker lit la repo en place — aucun « cp » à inventer). Un
   LISEZMOI non vérifié ne part pas.
+- **LIVRAISON PAR INSTALLATEUR AUTOCONTENU (ajout du 26/12/2026, norme
+  validée par l'exploitant)** : chaque lot est livré sous forme d'UN
+  SEUL script bash embarquant physiquement les patchs git du lot + la
+  recette de tests (heredocs + md5 internes) — l'exploitant exécute
+  `bash installe_lot_<lot>.sh` et rien d'autre. Le script : vérifie ses
+  propres empreintes, nettoie une session `git am` interrompue
+  (`.git/rebase-apply` — le `git reset --hard` ne le fait PAS, cause de
+  l'incident du 26/12), contrôle la base (commit/état requis), applique
+  les patchs (LOCAUX — rien n'est poussé), rejoue la recette depuis la
+  racine de la repo, et est RÉ-EXÉCUTABLE sans risque (2ᵉ passage :
+  lot détecté, recette seule). Le md5 de l'installateur est publié dans
+  le chat avec le fichier ; le dossier multi-fichiers + LISEZMOI
+  téléchargeable pièce par pièce est ABOLI (cause des incidents 25-26/12 :
+  fichier oublié, copie périmée, dossier jamais extrait). L'installateur
+  est testé AVANT envoi sur une simulation de l'état exact de la pige
+  (base requise + 2 passages). Le CR du lot reste la documentation de
+  référence (commit docs).
 
 ## 6. Ce que le protocole a clos (pour mémoire)
 
diff --git a/comptes_rendus/CR_COURANT.md b/comptes_rendus/CR_COURANT.md
index f53d54f..46dd1e7 100755
--- a/comptes_rendus/CR_COURANT.md
+++ b/comptes_rendus/CR_COURANT.md
@@ -2,124 +2,121 @@
 
 > Fichier roulant : remplacé à chaque étape importante (jamais empilé).
 > Historique complet : `git log -p -- comptes_rendus/CR_COURANT.md`.
-> **Mis à jour : 25/12/2026 (soir) — lot « 2026.12.25-B » (horloge 24 h +
-> thème sombre Bootstrap + garde générateur) : LIVRÉ EN PATCHS v2, EN
-> ATTENTE d'application par l'exploitant (git am + déploiement + recette
-> + push)** · les 3 commits du lot 22/12 (onglet Séquences + hotfix
-> date_export) SONT POUSSÉS — ils forment la base du présent lot ·
-> **Amendement protocole §5 : LISEZMOI vérifiés mécaniquement avant
-> livraison (commit docs du présent lot)**, cf. §2 · Rédaction : session
-> agent IA du 25/12.
-
-## Dernière étape — Lot 2026.12.25-B : horloge 24 h, thème sombre, garde générateur (onglet Séquences)
-
-### 0. Origine (25/12)
-
-- Suite au 1ᵉʳ déploiement de l'onglet Séquences (lot 22/12, poussé),
-  l'exploitant demande : (1) les noms de jours écrits ENTIÈREMENT ;
-  (2) des info-bulles explicites sur les horaires affichés, dans les
-  trois modes d'affichage ; (3) finaliser l'intégration Bootstrap SANS
-  fond blanc — fond noir inversé comme les autres pages du dashboard ;
-  (4) reprise sur le fichier générateur fourni en pièce jointe. Le rendu
-  « horloge 24 h en tranches » avait été validé en maquette le matin
-  même (lot 2026.12.25-A, non commité — donnée d'entrée).
+> **Mis à jour : 26/12/2026 — lot « 2026.12.26-A » (ergonomie de lecture
+> de la grille : séparation des lignes, détourage des cadrans, fenêtre
+> doublée) — livré par INSTALLATEUR AUTOCONTENU, en attente
+> d'application** · base : lot 25-B appliqué localement (non poussé —
+> les 2 commits 25-B + les 2 commits 26-A partiront ENSEMBLE au push ·
+> les 3 commits du 22/12 sont poussés) · Rédaction : session agent IA
+> du 26/12.
+
+## Dernière étape — Lot 2026.12.26-A : ergonomie de la grille Séquences
+
+### 0. Origine (26/12)
+
+- Recette 25-B PASSÉE côté exploitation (cadran + tableau OK avec les
+  données réelles). Avant le push, l'exploitant demande trois retouches
+  de lecture : (1) séparation visuelle de chaque ligne de séquence dans
+  chaque mode ; (2) détourage des cadrans par un cercle bien marqué ;
+  (3) hauteur de la fenêtre d'affichage de la grille AU MOINS DOUBLÉE
+  (ne plus dépendre de l'ascenseur du navigateur). Même message :
+  l'exploitant VALIDE l'installateur autocontenu comme norme de
+  livraison des lots à venir.
 
 ### 1. Contenu livré — 2 commits (1 feat + 1 docs(cr), protocole §4)
 
 | Fichier | Nature |
 |---|---|
-| `airvs_worker/generateur_grille_sequences.py` | v2026.12.25-B — vue HORLOGE (cadran en tranches / anneaux / lignes), thème sombre Bootstrap autonome (aucun CDN), jours entiers, info-bulles explicites, familles enrichies (code/picto/groupe/desc) |
-| `airvs_worker/worker_ubuntu.py` | GARDE GÉNÉRATEUR : le md5-skip compare AUSSI la clé `meta 'generateur'` du cache à `VERSION_GENERATEUR` — un cache écrit par une ancienne version du générateur est RÉGÉNÉRÉ même si le .liq source n'a pas changé ; `SELECT source_md5, meta` ; méta `generateur` stockée à l'UPSERT ; `_version_generateur()` (import sans effet de bord) ; `WORKER_VERSION 2026.12.25-B` |
-| `airvs_dashboard_v2/config.py` | `WORKER_VERSION_ATTENDUE = 2026.12.25-B` |
-| `airvs_dashboard_v2/blueprints/sequences.py` | `_page_message` sombre (#0F172A / #E2E8F0) |
-| `airvs_dashboard_v2/index.html` | iframe `#seq-iframe` : fond `#fff` → `#0f172a` |
-| `PROTOCOLE_LIVRAISONS.md` | amendement §5 (voir §2) |
-
-### 2. L'incident LISEZMOI — et le correctif structurel (demande exploitant : « trouve définitivement un moyen de corriger cela »)
-
-- Le LISEZMOI v1 du lot contenait des erreurs de commandes et de
-  consignes : chemins raccourcis « lot/ » (le dossier réel étant
-  `lot_2026.12.25-B_horloge_theme_noir`), état git supposé « 3 commits
-  non poussés » alors qu'ils VENAIENT d'être poussés, consigne « cp du
-  générateur dans airvs_worker/ » CONTRAIRE au protocole §1 (la repo est
-  le dossier de production du worker — le git am suffit, aucune copie),
-  absence du contrôle d'empreintes et d'une annulation en une commande,
-  test lançable depuis un dossier ambigu.
-- **Correctif structurel (amendement protocole §5, présent lot)** :
-  tout LISEZMOI est désormais vérifié MÉCANIQUEMENT avant livraison —
-  les commandes exécutables hors pige sont exécutées telles quelles sur
-  un dépôt témoin reconstruit à l'état de départ cité (git apply --
-  check, git am, tests rejoués) ; les chemins cités existent réellement
-  ; l'état git de départ devient une commande de contrôle avec sortie
-  attendue. La v2 du LISEZMOI du présent lot est la première à passer ce
-  contrôle (vérificateur rejoué : 0 erreur).
-- **Constat associé, corrigé dans le même lot** : sans la garde
-  générateur, le md5-skip aurait conservé l'ANCIENNE grille claire en
-  cache (le .liq source ne changeant pas à config stationnaire) — la
-  recette « Régénérer → grille sombre » aurait échoué. C'est en
-  rédigeant le contrôle mécanique que le piège a été détecté.
-
-### 3. Tests hors-ligne — 54/54 PASS (rejoués sur témoin)
-
-`test_lot_20261225b.py` (dossier du lot, export .liq de recette
-EMBARQUÉ — aucun fichier externe, aucun réseau, aucune base réelle) :
-H1–H9 générateur (version, horloge 3 modes, Bootstrap réel sans CDN,
-jours entiers aux 4 points d'usage, info-bulles, familles, API
-inchangée, CLI --verifier/-o/--json, rétro-compatibilité des vues du lot
-22) + **W1–W4 worker** (garde : régénération quand la version du
-générateur diffère, skip quand tout est identique, `_version_generateur()`
-renvoie 2026.12.25-B, méta `generateur` stockée dans l'UPSERT).
-
-### 4. Déploiement et recette (protocole §1/§2, repris mot pour mot)
-
-- Déploiement : ① redémarrage du worker .17 (la repo est son dossier de
-  production — le git am a déjà tout mis à jour, AUCUNE copie) ;
-  ② `deploy_dashboard_vers_windows.sh` + relance Flask sur .39 ;
-  ③ recette. Rien d'autre.
-- Recette : « 🔄 Régénérer » → log « [SEQUENCES] Générateur mis à jour
-  (2026.12.22-A → 2026.12.25-B) — régénération du cache » puis
-  « Cache mis à jour : 102 déclencheurs… » — la grille NOIRE en horloge
-  remplace l'ancienne dans l'iframe ; jours en toutes lettres ;
-  2ᵉ clic → « Inchangé (md5 identique, générateur 2026.12.25-B) — cache
-  conservé, aucune écriture » ; Ctrl+Shift+R ; KO simulé : `git reset
-  --hard origin/main` + redémarrages. Push unique ensuite.
-
-### 5. Points de vigilance
-
-1. `categories_radiodj.json` : modification locale non commitée (dossier
-   22/12) — hors périmètre, aucun patch du lot ne la touche.
-2. `WORKER_VERSION` (worker) et `WORKER_VERSION_ATTENDUE` (dashboard)
-   montent ENSEMBLE à 2026.12.25-B : redémarrer le worker APRÈS le git
-   am et AVANT de servir la nouvelle page (l'appariement des versions
-   reste le garde-fou de déploiement).
-3. Le md5 comparé reste celui du CONTENU du .liq (hotfix 22/12-B
-   inchangé) : la garde générateur s'y AJOUTE sans le modifier.
-4. La v1 du lot (LISEZMOI erroné + 2 patchs séparés générateur /
-   dashboard, sans garde) est REMPLACÉE par la v2 : si des patchs v1
-   avaient déjà été appliqués, `git reset --hard origin/main` avant
-   d'appliquer la v2 (rien n'avait été poussé).
+| `airvs_worker/generateur_grille_sequences.py` | v2026.12.26-A — **séparation des lignes** : filets renforcés (var(--ligne2)) + zébrure alternée (une ligne sur deux) sur journée, patron de l'heure, tableau et horloge « lignes horaires » ; maille semaine doublée (2 px) ; **détourage** : cercle extérieur bien marqué (r 237) + cercle du moyeu (r 120) en mode cadran, cercle r 242 + graduations dégagées (r 254) en mode anneaux (anneaux compactés pas 13) ; VERSION_GENERATEUR 2026.12.26-A |
+| `airvs_dashboard_v2/index.html` | iframe `#seq-iframe` : hauteur DOUBLÉE — `calc(100vh - 250px)` → `calc(200vh - 500px)`, `min-height` 480 → 960 px |
+| `PROTOCOLE_LIVRAISONS.md` | amendement §5 : la livraison d'un lot devient un INSTALLATEUR AUTOCONTENU (1 fichier, 1 commande) — remplace le dossier multi-fichiers + LISEZMOI |
+
+### 2. La garde générateur joue (pourquoi la recette marchera)
+
+Le cache .17 a été écrit par le générateur 2026.12.25-B (méta
+`generateur`). Au premier « Régénérer » après redémarrage du worker,
+le md5-skip détecte `2026.12.25-B ≠ 2026.12.26-A` → régénération
+complète (log « Générateur mis à jour (2026.12.25-B → 2026.12.26-A) »)
+→ la grille avec filets/zébrures/cercles remplace l'actuelle dans
+l'iframe doublée. Second clic : « Inchangé (md5 identique, générateur
+2026.12.26-A) ».
+
+### 3. Tests hors-ligne — 68/68 PASS (rejoués sur témoin)
+
+`test_lot_20261226a.py` (embarqué dans l'installateur — export .liq de
+recette intégré, aucun fichier externe) : H1–H9 + W1–W4 = recette 25-B
+inchangée aux versions près (la non-régression est re-testée à chaque
+lot) + **E1–E8** : filets/zébrures journée (E1), maille semaine (E2),
+patron heure (E3), tableau (E4), horloge lignes avec piste teintée
+(E5), cercles cadran r 237/r 120 (E6), cercle anneaux r 242 +
+graduations r 254 + pas 13 (E7), iframe doublée `calc(200vh - 500px)`/
+960 px (E8). Contrôle visuel (captures des 7 vues) : cercles confirmés
+cadran + anneaux, filets confirmés partout, zébrure vérifiée aux styles
+calculés et au pixel.
+
+### 4. Livraison — installateur autocontenu (nouvelle norme)
+
+- **`installe_lot_20261226A.sh`** : UN fichier contenant les 2 patchs
+  git + la recette 68 tests ; `bash installe_lot_20261226A.sh` fait
+  tout (contrôle md5 interne, nettoyage d'une session git am
+  interrompue le cas échéant, git am des 2 commits — LOCAUX, rien n'est
+  poussé —, recette depuis la racine de la repo). Ré-exécutable sans
+  risque (2ᵉ passage : lot détecté, recette seule). md5 publié dans le
+  chat.
+- Prérequis : lot 25-B appliqué (le contrôleur refuse sinon, message
+  explicite). Annulation : `git reset --hard` à l'état d'avant-lot
+  (les 2 commits 25-B restent, non poussés).
+
+### 5. Déploiement et recette (protocole §1/§2)
+
+1. Redémarrer le worker .17 (repo = dossier de production, le git am a
+   déjà mis à jour le générateur — AUCUNE copie).
+2. `deploy_dashboard_vers_windows.sh` + relance Flask sur .39
+   (index.html : iframe doublée).
+3. Recette navigateur : onglet « Séquences » → « 🔄 Régénérer » →
+   log worker « Générateur mis à jour (2026.12.25-B → 2026.12.26-A) »
+   → grille actualisée dans la fenêtre DOUBLÉE ; vérifier : filets
+   entre lignes (journée/patron/tableau/lignes horaires), cercles de
+   détourage (cadran + anneaux) ; 2ᵉ clic → « Inchangé (md5
+   identique, générateur 2026.12.26-A) ».
+4. Push unique : les 4 commits (25-B feat+docs, 26-A feat+docs)
+   partent ENSEMBLE (`git push origin main`) une fois la recette OK.
+
+### 6. Points de vigilance
+
+1. WORKER_VERSION reste 2026.12.25-B : le worker n'est PAS modifié par
+   ce lot (seuls générateur + index.html changent) — l'appariement
+   worker/dashboard reste apparié ; seul VERSION_GENERATEUR monte à
+   2026.12.26-A (c'est lui qui déclenche la régénération du cache).
+2. `categories_radiodj.json` : modification locale non commitée (dossier
+   22/12) — toujours hors périmètre, aucun patch du lot ne la touche.
+3. La hauteur doublée de l'iframe se combine avec l'ascenseur propre de
+   la page (barre de défilement DANS la fenêtre), pas avec une page
+   dashboard étirée : le chrome du dashboard reste visible.
 
 ## Contexte antérieur (clos — détail dans `git log`)
 
-- **Lot 22/12-A + hotfix 22/12-B (onglet Séquences)** : POUSSÉS le
-  25/12 (recette 55/55, md5-skip réel vérifié) — base du présent lot.
-- 2026.12.25-A (maquette horloge) : donnée d'entrée du présent lot, non
-  commitée.
-- Lots 2026.12.10-A/B/C, 2026.12.17-A OBS/PROMO : clos, poussés.
-  Diagnostic FLAC (`ls -l` + `file`) et évolution UI monitoring : en
-  attente exploitant. 21.4-a auto-purge : observation active (runs
-  journaliers conformes). Vigilance clé API worker ~ligne 211 : lot
-  dédié à décider.
+- **Lot 2026.12.25-B (horloge 24 h + thème sombre + garde générateur)** :
+  APPLIQUÉ sur la pige (recette exploitation OK — base du présent lot),
+  NON POUSSÉ — pousse avec le présent lot.
+- Lot 22/12-A + hotfix 22/12-B (onglet Séquences) : POUSSÉS le 25/12.
+- Incident livraison 25-26/12 (dossier multi-fichiers incomplet sur la
+  pige + session git am interrompue) : clos par la norme installateur
+  autocontenu (§5 amendé) — l'installateur 25-B a été validé par
+  l'exploitant puis exécuté avec succès.
+- Lots 2026.12.10-A/B/C, 2026.12.17-A : clos, poussés. Diagnostic FLAC,
+  évolution UI monitoring : en attente exploitant. 21.4-a auto-purge :
+  observation active. Vigilance clé API worker ~ligne 211 : lot dédié.
 
 ## État Phase 21
 
 - 21.1 FAIT · 21.3 FAIT · 21.2 CLOS · **21.4-a OBSERVATION ACTIVE** ;
-  lots 11.30, 12.10, 12.17, 22/12 : clos/poussés ; **lot 2026.12.25-B
-  : LIVRÉ EN PATCHS v2 — application, déploiement, recette et push EN
-  ATTENTE** ; 21.5 mis de côté ; reste 21.6 (~2-3 j) ; 21.7 P3/P4.
-- **Prochaines étapes** : (1) appliquer le lot 2026.12.25-B (checkout
-  main → pull → git am 0001+0002 → redémarrage worker → deploy
-  Windows-39 → recette §4 → push unique) ; (2) diagnostic FLAC → lot D
+  lots 11.30, 12.10, 12.17, 22/12 : clos/poussés ; **lot 25-B appliqué
+  (non poussé) · lot 26-A LIVRÉ (installateur) — application,
+  déploiement, recette puis push unique des 4 commits EN ATTENTE** ;
+  21.5 mis de côté ; reste 21.6 (~2-3 j) ; 21.7 P3/P4.
+- **Prochaines étapes** : (1) `bash installe_lot_20261226A.sh` →
+  déploiement §5 → recette → push unique ; (2) diagnostic FLAC → lot D
   éventuel ; (3) évolution UI monitoring ; (4) promotion nocturne,
   enquête crons/backup AzuraCast #2, orphelin « GINETTE KOLINKA »,
   /tmp 50478 ; (5) runs 21.4-a puis bascule execution ; (6) décision
-- 
2.47.3

FIN_EMBARQUE_0002
cat > "$TMP/test_lot_20261226a.py" <<'FIN_EMBARQUE_TEST'
#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Recette — lot 2026.12.26-A (ergonomie : séparation des lignes,
détourage des cadrans, fenêtre de grille doublée).

À lancer depuis la RACINE de la repo, APRÈS git am des patchs du lot :
    bash installe_lot_20261226A.sh  (la recette y est embarquée)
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

Lot posé PAR-DESSUS le lot 25-B appliqué (non poussé) : H1-H9 et W1-W4
sont la recette 25-B inchangée (aux versions près), E1-E8 vérifient
les trois demandes de l'exploitant du 26/12 (post-recette 25-B OK).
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
# Séquences HORAIRE — v1.9.14 du 25/12/2026 — recette lot 2026.12.26-A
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
verif(getattr(gen, "VERSION_GENERATEUR", "") == "2026.12.26-A",
      "H1a", "VERSION_GENERATEUR == 2026.12.26-A (trouvé : %s)"
      % getattr(gen, "VERSION_GENERATEUR", "?"))
verif(getattr(gen, "JOURS", {}).get(5) == "Vendredi",
      "H1b", "JOURS inchangé (noms complets côté Python)")

# ---- export embarqué + données
tmp = Path(tempfile.mkdtemp(prefix="lot20261226a_"))
liq = tmp / "recette.liq"
liq.write_text(LIQ, encoding="utf-8")
donnees = gen.construire_donnees(str(liq))
html = gen.construire_html(donnees)
meta = donnees["meta"]
station = donnees.get("station") or {}
tot = meta.get("totaux") or {}

verif(meta.get("generateur") == "2026.12.26-A", "H1c",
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
verif(r.returncode == 0 and "Générateur : 2026.12.26-A" in r.stdout, "H7b",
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



# ---- E1-E8 (lot 26-A) : ergonomie — séparation des lignes + détourage ----
verif(".lane:nth-child(even){background:rgba(148,163,184,.14)}" in html
      and "border-top:1px solid var(--ligne2);padding:4px 0" in html, "E1",
      "journée : filet renforcé entre lanes + zébrure une ligne sur deux")
verif("gap:2px;\n  background:var(--ligne2)" in html, "E2",
      "semaine : maille du quadrillage doublée (2 px, filet plus clair)")
verif(".patron-ligne{display:flex;align-items:center;border-top:1px solid var(--ligne2)" in html
      and ".patron-ligne:nth-child(even){background:rgba(148,163,184,.14)}" in html, "E3",
      "heure : filets solides entre lignes du patron + zébrure")
verif(".tabl td{padding:8px 10px;border-bottom:1px solid var(--ligne2)" in html
      and ".tabl tbody tr:nth-child(even) td{background:#101A2E}" in html, "E4",
      "tableau : filet bas renforcé + zébrure une ligne sur deux")
verif(".h-lane{display:flex;align-items:stretch;margin-bottom:6px;padding:6px 0 10px;" in html
      and ".h-lane:nth-child(odd) .h-piste:not(.h-fond-rot){background:#132038}" in html, "E5",
      "horloge mode « lignes » : filet bas par lane + zébrure")
verif('svg.appendChild(sv("circle",{cx:280,cy:280,r:237' in html
      and 'r:120' in html, "E6",
      "horloge mode « cadran » : cercle de détourage extérieur (r 237) "
      "+ cercle du moyeu (r 120)")
verif('svg.appendChild(sv("circle",{cx:280,cy:280,r:242' in html
      and "polar(254,t)" in html and "var r=100+i*13;" in html, "E7",
      "horloge mode « anneaux » : cercle de détourage (r 242), anneaux compactés "
      "(pas 13) et graduations dégagées hors cercle (r 254)")

_idx = None
for _base in (ICI.parent.parent, Path.cwd()):
    _cand = _base / "airvs_dashboard_v2" / "index.html"
    if _cand.is_file():
        _idx = _cand.read_text(encoding="utf-8")
        break
verif(_idx is not None and "height: calc(200vh - 500px)" in _idx
      and "min-height: 960px" in _idx, "E8",
      "dashboard : fenêtre de la grille DOUBLÉE "
      "(calc(200vh - 500px), min-height 960px)")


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
    verif(any("Générateur mis à jour" in m and "2026.12.26-A" in m
              for m in logs0), "W2a",
          "cache ancien → « Générateur mis à jour (… → 2026.12.26-A) — "
          "régénération du cache » (log réel : %s)"
          % next((m for m in logs0 if "Générateur" in m), "aucun")[:60])
    verif(n0 == 2 and len(_inserts) == 1, "W2b",
          "régénération complète : SELECT puis UPSERT (connexions : %d, "
          "UPSERT : %d)" % (n0, len(_inserts)))
    _parametres_upsert = _inserts[-1][1] if _inserts else ()
    verif(len(_parametres_upsert) >= 7
          and '"generateur": "2026.12.26-A"' in _parametres_upsert[6]
          and _parametres_upsert[4], "W2c",
          "l'UPSERT stocke la grille + la méta 'generateur' (%d octets HTML)"
          % len(_parametres_upsert[4] or ""))

    # W3 : cache À JOUR (md5 ET générateur identiques) → skip
    _inserts.clear()
    ns1, logs1, n1 = _run_worker({"source_md5": md5_src,
                                   "meta": json.dumps({"generateur":
                                                       "2026.12.26-A",
                                                       "nb_triggers": 4})})
    verif(any("Inchangé (md5 identique, générateur 2026.12.26-A)" in m
              for m in logs1), "W3a",
          "md5 + version identiques → « Inchangé (md5 identique, générateur "
          "2026.12.26-A) — cache conservé »")
    verif(n1 == 1 and not _inserts, "W3b",
          "aucune écriture : 1 seule connexion (SELECT), aucun UPSERT")

    # W4 : _version_generateur() lit le générateur déployé
    verif(ns0["_version_generateur"]() == "2026.12.26-A", "W4",
          "_version_generateur() importe VERSION_GENERATEUR du générateur "
          "déployé (trouvé : %r)" % ns0["_version_generateur"]())


print()
print("=" * 72)
print("RÉSULTAT : %d/%d" % (_TOTAL[0], _TOTAL[0] - len(_ERREURS)))
if _ERREURS:
    print("ÉCHECS :", ", ".join(_ERREURS))
    sys.exit(1)
print("RECETTE LOT 2026.12.26-A : OK")
FIN_EMBARQUE_TEST
cat > "$TMP/CHECKSUMS" <<'FIN_EMBARQUE_CHK'
16476d8639646d2c93bf3dd2d13b52ec  0001.patch
5f9f4efd5b8a0f91dc11eb3e77895f69  0002.patch
dde6e32ac6b16a98387522a13c245221  test_lot_20261226a.py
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
echo "   recette — 68 tests, lancée depuis la racine de la repo :"
echo
python3 "$TMP/test_lot_20261226a.py" \
    || die "recette échouée — envoyez-moi la sortie complète"

echo
echo "====================================================================="
echo " LOT 2026.12.26-A APPLIQUÉ — RECETTE OK — RIEN N'EST POUSSÉ"
echo "====================================================================="
echo " Suite (protocole §1) :"
echo "  1. Redémarrer le worker sur .17 — le git am a DÉJÀ mis à jour le"
echo "     générateur en repo (dossier de production). AUCUNE copie."
echo "  2. Déployer le dashboard : airvs_dashboard_v2/deploy_dashboard_vers_windows.sh"
echo "     puis relancer Flask (index.html : fenêtre grille DOUBLÉE)."
echo "  3. Recette navigateur : onglet « Séquences » → « Régénérer » →"
echo "     log attendu : [SEQUENCES] Générateur mis à jour (2026.12.25-B →"
echo "     2026.12.26-A) — régénération du cache ; la grille actualisée"
echo "     (filets + zébrures + cercles de détourage) s'affiche dans la"
echo "     fenêtre doublée. Second clic → « Inchangé (md5 identique,"
echo "     générateur 2026.12.26-A) »."
echo "  4. Si recette OK : git push origin main"
echo "     → partent ENSEMBLE les 4 commits locaux : 25-B feat+docs et"
echo "     26-A feat+docs."
echo "     Annulation du présent lot seul : git reset --hard HEAD~2"
echo "====================================================================="
