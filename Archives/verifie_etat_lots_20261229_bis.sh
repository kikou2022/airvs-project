#!/usr/bin/env bash
# ============================================================================
#  VÉRIFICATEUR D'ÉTAT DES LOTS — repo dashboard AIRVS (lecture seule)
# ----------------------------------------------------------------------------
#  Version BIS du 29/12/2026 — livrée avec installe_lot_20261229A_bis.sh.
#  CORRECTIFS BIS par rapport à verifie_etat_lots_20261229.sh :
#   1. marqueur du lot 28-A CORRIGÉ : on cherche « pont-player.js?v=3 »
#      (ce que le 28-A ÉCRIT) — l'ancien outil cherchait « ?v=2 » (l'état
#      AVANT le 28-A) et concluait donc à tort « 28-A PAS appliqué » ;
#   2. le diagnostic [6/6] se fie aux COMMITS en priorité (un marqueur de
#      fichier peut être écrasé ou diverger), et recommande
#      l'installateur BIS (md5 e8bfcfa…) ;
#   3. la section finale distingue désormais TROIS installateurs portant
#      le nom 29-A (ancien, V4 d'origine, BIS).
#
#  CE SCRIPT NE MODIFIE RIEN : aucun git am, aucun reset, aucun rm, aucun
#  push. Il LIT l'état réel de la repo et affiche :
#   1. une éventuelle session « git am » interrompue (.git/rebase-apply) ;
#   2. la propreté de l'arbre (mêmes tolérances que l'installateur BIS) ;
#   3. les commits locaux au-dessus d'origin/main (ceux créés par git am) ;
#   4. la table des lots 26-A → 29-A V4 : APPLIQUÉ / ABSENT / PARTIEL,
#      lue DEUX FOIS (marqueurs dans les fichiers + sujets des commits) ;
#   5. le DIAGNOSTIC : exactement quoi faire avant de lancer
#      installe_lot_20261229A_bis.sh, avec les commandes prêtes à copier.
#
#  Usage  : bash verifie_etat_lots_20261229_bis.sh [chemin-de-la-repo]
#  Défaut : ~/Documents/Projets_2026/Projet_AIRVS/dashboard
#
#  Sortie : code 0 dans tous les cas sauf repo introuvable/incorrect (1).
#  Ré-exécutable autant de fois que voulu (aucune écriture).
# ============================================================================
set -u

REPO="${1:-$HOME/Documents/Projets_2026/Projet_AIRVS/dashboard}"

die() {
    echo
    echo "*** ÉCHEC : $*"
    exit 1
}

ligne() { printf '%s\n' "--------------------------------------------------------------------"; }

echo "════════════════════════════════════════════════════════════════════"
echo " VÉRIFICATION DE L'ÉTAT DES LOTS — repo dashboard AIRVS (outil BIS)"
echo " (outil LECTURE SEULE : rien n'est modifié, rien n'est poussé)"
echo "════════════════════════════════════════════════════════════════════"

# ── [1/6] Repo ────────────────────────────────────────────────────────────
cd "$REPO" 2>/dev/null || die "repo introuvable : $REPO — relancez : bash $0 <chemin-de-la-repo>"
{ [ -d airvs_worker ] && [ -d airvs_dashboard_v2 ]; } \
    || die "$REPO n'est pas la repo dashboard (airvs_worker/ ou airvs_dashboard_v2/ introuvable)"
git rev-parse -q --verify HEAD >/dev/null 2>&1 || die "pas une repo git : $REPO"
# la racine git trouvée DOIT être $REPO lui-même (sinon on lirait une autre
# repo en remontant l'arborescence — même exigence que les installateurs)
TOPLEVEL="$(git rev-parse --show-toplevel 2>/dev/null || true)"
[ -n "$TOPLEVEL" ] && [ "$(cd "$TOPLEVEL" 2>/dev/null && pwd)" != "$(pwd)" ] \
    && die "la racine git trouvée est $TOPLEVEL, pas $REPO — donner la racine de la repo dashboard (celle qui contient airvs_worker/ et airvs_dashboard_v2/)"
echo "   repo    : $REPO"
BRANCHE="$(git rev-parse --abbrev-ref HEAD 2>/dev/null || echo '?')"
echo "   branche : $BRANCHE — HEAD : $(git log --oneline -1 2>/dev/null | head -1)"
[ "$BRANCHE" = "main" ] || echo "   ⚠ vous n'êtes pas sur main (le protocole §2 s'applique sur main)"

# ── [2/6] Session « git am » interrompue ──────────────────────────────────
SESSION=0
[ -d .git/rebase-apply ] && SESSION=1
[ -d .git/rebase-merge ] && SESSION=1
echo
echo "== [2/6] session « git am » interrompue =="
if [ "$SESSION" = "1" ]; then
    echo "   ⚠ PRÉSENTE (.git/rebase-apply ou .git/rebase-merge) — un git am a"
    echo "     été interrompu en plein milieu (cf. incident du 26/12)."
    echo "     À nettoyer AVANT toute autre opération :"
    echo "       git am --abort"
    echo "     (l'installateur 29-A BIS le fait aussi tout seul au démarrage)"
else
    echo "   aucune — rien à nettoyer"
fi

# ── [3/6] Propreté de l'arbre (mêmes tolérances que l'installateur BIS) ──
echo
echo "== [3/6] arbre de travail =="
# STATUS : même lecture que l'installateur BIS (répertoires non suivis
# repliés) ; STATUS_ALL : -uall liste chaque fichier non suivi individuellement
# (sinon un monitoring-antenne.js dans un dossier replié échapperait à l'alerte)
STATUS="$(git -c core.fileMode=false status --porcelain 2>/dev/null || true)"
STATUS_ALL="$(git -c core.fileMode=false status --porcelain -uall 2>/dev/null || true)"
MODIFS="$(printf '%s\n' "$STATUS" | grep -v '^??' || true)"
MODIFS="$(printf '%s\n' "$MODIFS" | \
    grep -vE '^ M (categories_radiodj\.json|airvs_dashboard_v2/monitoring_assignment\.json)$' || true)"
NON_SUIVIS="$(printf '%s\n' "$STATUS_ALL" | grep '^??' || true)"
ARBRE_PROPRE=0
[ -z "$MODIFS" ] && ARBRE_PROPRE=1
if [ "$ARBRE_PROPRE" = "1" ]; then
    echo "   propre — fichiers modifiés tolérés :"
    [ -n "$(printf '%s\n' "$STATUS" | grep -E '^ M (categories_radiodj\.json|airvs_dashboard_v2/monitoring_assignment\.json)$' || true)" ] \
        && echo "     (categories_radiodj.json / monitoring_assignment.json : tolérés)" \
        || echo "     (aucun)"
else
    echo "   ⚠ NON PROPRE — l'installateur 29-A BIS REFUSERA tant que ce"
    echo "     n'est pas commité ou annulé :"
    printf '%s\n' "$MODIFS" | sed 's/^/       /'
    echo "     (tolérés par le BIS : categories_radiodj.json, monitoring_assignment.json)"
fi
if printf '%s\n' "$NON_SUIVIS" | grep -Fq 'airvs_dashboard_v2/static/js/modules/monitoring-antenne.js'; then
    echo "   ⚠ monitoring-antenne.js existe déjà (non suivi) — l'installateur"
    echo "     29-A BIS refusera. À supprimer d'abord :"
    echo "       rm airvs_dashboard_v2/static/js/modules/monitoring-antenne.js"
elif [ -n "$NON_SUIVIS" ]; then
    echo "   fichiers non suivis présents (ignorés par l'installateur) :"
    printf '%s\n' "$NON_SUIVIS" | sed 's/^/       /'
fi

# ── [4/6] Commits locaux au-dessus d'origin/main ───────────────────────────
echo
echo "== [4/6] commits locaux au-dessus d'origin/main (créés par git am) =="
if git rev-parse -q --verify origin/main >/dev/null 2>&1; then
    echo "   origin/main : $(git log --oneline -1 origin/main | head -1)"
    git log --oneline origin/main..HEAD 2>/dev/null | sed 's/^/   /'
    N_AHEAD="$(git rev-list --count origin/main..HEAD 2>/dev/null || echo '?')"
    echo "   → $N_AHEAD commit(s) local(aux) non poussé(s)"
else
    echo "   (origin/main introuvable — affichage des 20 derniers commits)"
    git log --oneline -20 | sed 's/^/   /'
fi

# ── [5/6] Détection par lot : marqueurs × commits ─────────────────────────
PLY="airvs_dashboard_v2/blueprints/player.py"
PLYV3="airvs_dashboard_v2/blueprints/player_v3.py"
IDX="airvs_dashboard_v2/index.html"
GEN="airvs_worker/generateur_grille_sequences.py"
MANT="airvs_dashboard_v2/static/js/modules/monitoring-antenne.js"

LOG250="$(git log --format='%H %s' -n 250 2>/dev/null || true)"

a_marqueur()  { grep -Fq -- "$1" "$2" 2>/dev/null; }   # $1=texte $2=fichier
a_commit()    { printf '%s\n' "$LOG250" | grep -Fq -- "$1"; }

M26=0;   a_marqueur 'VERSION_GENERATEUR = "2026.12.26-A"' "$GEN" && M26=1
M27=0;   a_marqueur 'PLAYER_BP_VERSION = "2026.12.27-A"' "$PLY" && M27=1
# BIS : marqueurs de l'état 28-A RÉEL — le lot 28-A écrit « ?v=3 » dans
# index.html (l'ancien outil cherchait « ?v=2 » = état AVANT le 28-A).
M28=0;   { a_marqueur 'PLAYER_BP_VERSION = "2026.12.28-A"' "$PLY" \
        && a_marqueur 'SSH_SYSTEMCTL_TIMEOUT = 25' "$PLY" \
        && a_marqueur 'pont-player.js?v=3' "$IDX"; } && M28=1
M29OLD=0; a_marqueur 'PLAYER_BP_VERSION = "2026.12.29-A"' "$PLY" && M29OLD=1
M29B=0;   { [ -f "$PLYV3" ] && a_marqueur 'PLAYER_V3_VERSION = "2026.12.29-B"' "$PLYV3"; } && M29B=1
M29V4=0;  { a_marqueur 'MONITORING_ETAT_VERSION = "2026.12.29-A"' "$PLY" \
        || [ -f "$MANT" ] \
        || a_marqueur 'pont-player.js?v=5' "$IDX"; } && M29V4=1

C27=0;    a_commit 'resilience SSH'                      && C27=1
C28=0;    a_commit 'onglets temps reel'                  && C28=1
C29OLD=0; a_commit 'une carte par station'               && C29OLD=1
C29B=0;   a_commit 'panneau antenne v3'                 && C29B=1
C29V4=0;  a_commit 'lecteur integre au dashboard'       && C29V4=1

# SHA réel (sur VOTRE repo) des commits clés — jamais de SHA nu d'une autre
# machine : git am recrée les commits avec une date/identité de committer
# locale, donc les SHA diffèrent d'une machine à l'autre.
sha_de()  { printf '%s\n' "$LOG250" | grep -F -- "$1" | head -1 | cut -d' ' -f1; }
SHA28A="$(sha_de 'lot 2026.12.28-A monitoring')"
SHA29OLD="$(sha_de 'une carte par station')"
SHA29B="$(sha_de 'panneau antenne v3')"

# Un lot est-il allé au-delà de 28-A côté GitHub ? (bloque le reset simple)
PUSSE_APRES_28A=0
if git rev-parse -q --verify origin/main >/dev/null 2>&1; then
    for S in "$SHA29OLD" "$SHA29B"; do
        [ -n "$S" ] || continue
        if git merge-base --is-ancestor "$S" origin/main 2>/dev/null; then
            PUSSE_APRES_28A=1
        fi
    done
fi

# Affichage de la table
echo
echo "== [5/6] état par lot =="
echo "   (chaque lot est lu 2 fois : marqueurs dans les fichiers + sujets"
echo "    des commits git. Un marqueur est ÉCRASÉ par le lot suivant :"
echo "    « marqueur non » sur 27-A/28-A est normal dès qu'un lot plus"
echo "    récent est appliqué ; le diagnostic [6/6] suit les COMMITS.)"
echo
echo "   26-A  générateur (base, poussée) ........ $([ "$M26" = 1 ] && echo 'présent' || echo '⚠ ABSENT — base inattendue')"
echo "   27-A  résilience SSH .................... $( [ "$C27" = 1 ] && echo -n 'commits oui' || echo -n 'commits NON'; [ "$M27" = 1 ] && echo ' · marqueur oui' || echo ' · marqueur non')"
echo "   28-A  onglets temps réel + timeout 25 s . $( [ "$C28" = 1 ] && echo -n 'commits oui' || echo -n 'commits NON'; [ "$M28" = 1 ] && echo ' · marqueur oui' || echo ' · marqueur non')"
echo "   29-A  ANCIEN « une carte par station » .. $( [ "$C29OLD" = 1 ] && echo -n 'commits oui' || echo -n 'commits NON'; [ "$M29OLD" = 1 ] && echo ' · marqueur oui' || echo ' · marqueur non')"
echo "   29-B  « panneau /player/v3 » ............ $( [ "$C29B" = 1 ] && echo -n 'commits oui' || echo -n 'commits NON'; [ "$M29B" = 1 ] && echo ' · marqueur oui' || echo ' · marqueur non')"
echo "   29-A  V4 « lecteur intégré » (BIS) ...... $( [ "$C29V4" = 1 ] && echo -n 'commits oui' || echo -n 'commits NON'; [ "$M29V4" = 1 ] && echo ' · marqueur oui' || echo ' · marqueur non')"
echo
if [ "$M29V4" = "1" ] && { [ "$M29OLD" = "1" ] || [ "$M29B" = "1" ]; }; then
    echo "   ⚠ état INCOHÉRENT : marqueurs V4 ET ancien 29-A/29-B présents"
    echo "     ensemble (mélange manuel ?) — m'envoyer la présente sortie."
fi
# ── [6/6] Diagnostic + conduite à tenir ───────────────────────────────────
echo "== [6/6] diagnostic — conduite à tenir avant de lancer le 29-A BIS =="
echo

if [ "$M29V4" = "1" ] && [ "$M29OLD" != "1" ] && [ "$M29B" != "1" ]; then
    cat <<'EOF'
   ✔ LOT 2026.12.29-A V4 « lecteur intégré » DÉJÀ APPLIQUÉ

   Rien à installer. Relancer bash installe_lot_20261229A_bis.sh ne fait
   que rejouer la recette (2ᵉ passage sans risque). Enchaîner ensuite :
     1. déployer le dashboard : airvs_dashboard_v2/deploy_dashboard_vers_
        windows.sh puis relancer Flask sur .39 (worker .17 non touché) ;
     2. recette navigateur (Ctrl+Shift+R) : onglet « Monitoring antenne »
        dans la section ANTENNE de la sidebar — le lecteur reste DANS le
        dashboard, la page répond instantanément (/api/monitoring/etat),
        INJOIGNABLE confirmé seulement après ~30 s (3 échecs) ;
     3. recette OK → push unique : git push origin main.
EOF

elif [ "$M29OLD" = "1" ] || [ "$M29B" = "1" ] || [ "$C29OLD" = "1" ] || [ "$C29B" = "1" ]; then
    if [ "$PUSSE_APRES_28A" = "1" ]; then
        cat <<'EOF'
   ⚠ ANCIEN 29-A « une carte par station » et/ou 29-B « /player/v3 »
     appliqués ET DÉJÀ POUSSÉS sur origin/main.

   Un « git reset --hard » réécrirait l'historique GitHub : À NE PAS FAIRE.
   Procédure adaptée (revert des commits 29-B + ancien 29-A, puis git am
   du lot V4 par-dessus) : me renvoyer la présente sortie complète pour
   que je la livre au format installateur autocontenu.
EOF
    else
        if [ -z "$SHA28A" ]; then
            echo "   ⚠ commit « docs 28-A » introuvable dans l'historique :"
            echo "     chercher le SHA à la main (git log --oneline | grep 2026.12.28-A)"
            echo "     puis remplacer <SHA-28-A> ci-dessous par cette valeur."
            SHA28A="<SHA-28-A>"
        fi
        cat <<EOF
   ⚠ ANCIEN 29-A « une carte par station » et/ou 29-B « panneau /player/v3 »
     appliqué(s) sur la repo. Le lot 2026.12.29-A V4 BIS « lecteur intégré »
     les REMPLACE TOUS LES DEUX et se pose sur l'état 28-A : il faut
     d'abord y revenir (aucun de ces commits n'est poussé → retour sans
     perte ; le 29-B n'est PAS réinstallé ensuite, le V4 le remplace).

   CONDUITE À TENIR, dans l'ordre :
     1. git am --abort 2>/dev/null || true      # si session interrompue
     2. git reset --hard $SHA28A
        (commit « docs(cr): CR remplace - lot 2026.12.28-A monitoring
        antenne » — découvert sur VOTRE repo, cf. [5/6])
     3. bash verifie_etat_lots_20261229_bis.sh  # doit maintenant dire PRÊT
     4. bash installe_lot_20261229A_bis.sh      # le BIS (md5 e8bfcfa…)

   NOTE .39 : si la page /player/v3 avait été déployée sur Windows-39, trois
     fichiers inertes y resteront après le prochain déploiement (blueprints/
     player_v3.py, templates/player_v3.html, player_v3_config.json) — plus
     importés par app.py donc inoffensifs ; à supprimer à la main sur .39
     si vous voulez une copie propre.
EOF
        # états partiels : marqueur sans commit (ou l'inverse)
        if { [ "$M29OLD" = "1" ] && [ "$C29OLD" = "0" ]; } \
            || { [ "$M29B" = "1" ] && [ "$C29B" = "0" ]; } \
            || { [ "$C29OLD" = "1" ] && [ "$M29OLD" = "0" ] && [ "$M29V4" != "1" ]; } \
            || { [ "$C29B" = "1" ] && [ "$M29B" = "0" ] && [ "$M29V4" != "1" ]; }; then
            echo
            echo "   ⚠ ÉTAT PARTIEL détecté (marqueur sans commit, ou commit sans"
            echo "     marqueur) : un git am a probablement été interrompu en plein"
            echo "     milieu, ou un fichier a été modifié à la main. Le retour à"
            echo "     l'état 28-A ci-dessus remet tout d'aplomb en une commande."
        fi
    fi

# BIS : le PRÊT se juge sur les COMMITS (M28 seul = trop fragile : un
# marqueur peut avoir été écrasé/édité), l'ordre des elif garantit qu'aucun
# lot 29 n'est présent au-dessus à ce stade.
elif [ "$C28" = "1" ] || [ "$M28" = "1" ]; then
    if [ "$ARBRE_PROPRE" = "1" ] && ! printf '%s\n' "$NON_SUIVIS" | grep -Fq 'monitoring-antenne.js' && [ "$SESSION" = "0" ]; then
        cat <<'EOF'
   ✔ PRÊT — base correcte : lots 27-A + 28-A appliqués (4 commits locaux),
     rien au-dessus.

   Vous pouvez lancer directement l'installateur BIS du lot 2026.12.29-A :
     bash installe_lot_20261229A_bis.sh
   puis (protocole §1/§2) : deploy vers Windows-39 + relance Flask,
   recette navigateur, et push unique seulement après recette OK.
EOF
    else
        cat <<'EOF'
   ✔ BASE CORRECTE (27-A + 28-A appliqués, rien au-dessus) MAIS À ASSAINIR
     AVANT DE LANCER L'INSTALLATEUR — traitez d'abord les ⚠ des étapes
     [2/6] et [3/6] ci-dessus (session git am interrompue / arbre non
     propre / monitoring-antenne.js non suivi), puis :
     bash verifie_etat_lots_20261229_bis.sh  # doit maintenant dire PRÊT
     bash installe_lot_20261229A_bis.sh      # le BIS (md5 e8bfcfa…)
EOF
    fi

elif [ "$M27" = "1" ] || [ "$C27" = "1" ]; then
    cat <<'EOF'
   Le lot 2026.12.28-A n'est PAS appliqué. Ordre de lancement :
     1. bash installe_lot_20261228A.sh
     2. bash installe_lot_20261229A_bis.sh   # le BIS (md5 e8bfcfa…)
EOF

elif [ "$M26" = "1" ]; then
    cat <<'EOF'
   Seule la base 26-A (poussée) est présente. Ordre de lancement :
     1. bash installe_lot_20261227A.sh
     2. bash installe_lot_20261228A.sh
     3. bash installe_lot_20261229A_bis.sh   # le BIS (md5 e8bfcfa…)
EOF

else
    cat <<'EOF'
   ⚠ État non reconnu (base 26-A absente). M'envoyer la présente sortie
     complète avant toute manipulation.
EOF
fi

# ── Comment distinguer les installateurs « 29-A » ─────────────────────────
echo
ligne
echo " DISTINGUER LES INSTALLATEURS DU LOT 2026.12.29-A"
ligne
cat <<'EOF'
   TROIS fichiers peuvent exister (mêmes noms ou presque) :

     md5sum installe_lot_20261229A*.sh

   Empreintes de référence :
     e8bfcfa7059b66e072db5da828f77404 = installe_lot_20261229A_bis.sh
                                        « lecteur intégré » CORRIGÉ —
                                        LE BON (à lancer)
     8854eaf43b27f05fa78c2583ffbd3113 = installe_lot_20261229A.sh (V4
                                        d'origine) — À NE PLUS LANCER :
                                        contrôle de base erroné (?v=2)
                                        et patchs calibrés sur un banc
                                        divergent (git am impossible)
     b0d7e01da30ffd068caa5bcafebbb304 = installe_lot_20261229A.sh
                                        (ANCIEN « une carte par station »,
                                        base du 29-B /player/v3) — NE PAS
                                        lancer non plus

   Après le BIS, ranger les deux anciens dans Archives/ :
     mkdir -p Archives
     mv -f installe_lot_20261229A.sh Archives/ 2>/dev/null || true
EOF
echo
echo "Fin de la vérification — rien n'a été modifié."
exit 0
