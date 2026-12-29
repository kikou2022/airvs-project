#!/usr/bin/env bash
# ══════════════════════════════════════════════════════════════════════════
# diagnostic_monitoring_20261229.sh — DIAGNOSTIC (lecture seule)
# Monitoring antenne V4 + assignment .39 : pourquoi le dashboard .39
# n'affiche-t-il toujours pas la réalité (stream12 → dell .30 ·
# stream6 → k53sc .37) ?
#
# Vérifie EN UN SEUL PASSAGE, sans rien modifier :
#   A. la repo de la pige  : chaîne 2026.12.29-A BIS + C appliquée ?
#   B. les fichiers de .39 (via le montage réseau) : interface V4,
#      backend, ET SURTOUT l'assignment runtime monitoring_assignment.json ;
#   C. ce que Flask sert RÉELLEMENT sur http://192.168.1.39:5000 ;
#   D. le verdict : chaque problème trouvé + sa conduite exacte.
#
# POURQUOI cet outil : le déploiement n'écrase JAMAIS l'assignment .39
# (c'est un état runtime, lot 2026.12.29-C). Si stream6 y est resté sur
# « dell », AUCUN redéploiement ne le corrigera — c'est la cause n°1.
#
# Usage :
#   bash diagnostic_monitoring_20261229.sh              (diagnostic seul)
#   bash diagnostic_monitoring_20261229.sh --corriger   (+ corrige l'assignment
#                              .39 SI divergent, avec sauvegarde ; rien d'autre)
# Environnement (facultatif) : MONTAGE_39=/mnt/win_dashboard_v2
#                              URL_39=http://192.168.1.39:5000
# ══════════════════════════════════════════════════════════════════════════
set -u

MONTAGE_39="${MONTAGE_39:-/mnt/win_dashboard_v2}"
URL_39="${URL_39:-http://192.168.1.39:5000}"
CORRIGER=0
[ "${1:-}" = "--corriger" ] && CORRIGER=1

ok()   { echo "  ✓ $*"; }
ko()   { echo "  ✗ $*"; }
info() { echo "  • $*"; }
titre(){ echo; echo "== $* =="; }

# verdicts
CH_A="non"   # lot 29-A BIS sur la repo
CH_C="non"   # lot 29-C sur la repo
MONTAGE_OK=0
ASS39="inconnu"   # assignment .39
IF39="?"          # interface .39
BACK39="?"        # backend .39

# ── 0. Repo ────────────────────────────────────────────────────────
REPO="$(git rev-parse --show-toplevel 2>/dev/null)" || {
    echo "✗ Pas dans une repo git — lancer depuis la repo de la pige :"
    echo "    cd ~/Documents/Projets_2026/Projet_AIRVS/dashboard"
    exit 1
}
cd "$REPO"
echo "════════════════════════════════════════════════════════════════"
echo " DIAGNOSTIC MONITORING ANTENNE — $(date '+%d/%m/%Y %H:%M')"
echo " repo : $REPO"
echo " .39  : fichiers via $MONTAGE_39 · service $URL_39"
echo "════════════════════════════════════════════════════════════════"

# ── A. Repo de la pige ─────────────────────────────────────────────
titre "A. Chaîne 2026.12.29 sur la repo"
N_COMMITS="$(git rev-list --count origin/main..HEAD 2>/dev/null || echo '?')"
if grep -Fq 'MONITORING_ETAT_VERSION = "2026.12.29-A"' airvs_dashboard_v2/blueprints/player.py 2>/dev/null \
   && grep -Fq 'id="nav-monitoring-tab"' airvs_dashboard_v2/index.html 2>/dev/null; then
    CH_A="oui"
    ok "lot 2026.12.29-A BIS (lecteur V4) appliqué — ${N_COMMITS} commit(s) local/aux"
else
    ko "lot 2026.12.29-A BIS ABSENT de la repo (ni onglet V4 ni sonde)"
fi
if git log --format=%s -n 250 2>/dev/null | grep -Fq "deploiement affiche l'assignment .39"; then
    CH_C="oui"
    ok "lot 2026.12.29-C (assignment réel + deploy) appliqué"
else
    ko "lot 2026.12.29-C ABSENT de la repo"
fi
if grep -Fq 'Version : 2026.12.29-C' airvs_dashboard_v2/deploy_dashboard_vers_windows.sh 2>/dev/null; then
    ok "deploy_dashboard_vers_windows.sh = version C (affiche l'assignment .39)"
else
    ko "deploy script ANTÉRIEUR au C (il n'affiche pas l'assignment .39)"
fi
MD5_REPO_MON="$(md5sum airvs_dashboard_v2/static/js/modules/monitoring-antenne.js 2>/dev/null | cut -d' ' -f1)"
MD5_REPO_PLAYER="$(md5sum airvs_dashboard_v2/blueprints/player.py 2>/dev/null | cut -d' ' -f1)"
ASS_REPO="$(tr -d ' \n' < airvs_dashboard_v2/monitoring_assignment.json 2>/dev/null)"
if [ "$ASS_REPO" = '{"stream12":"dell","stream6":"k53sc"}' ]; then
    ok "assignment repo = réalité (stream12 → dell .30 · stream6 → k53sc .37)"
else
    info "assignment repo : ${ASS_REPO:-<absent>}"
fi

# ── B. Fichiers de .39 via le montage ──────────────────────────────
titre "B. Fichiers déployés sur .39 (montage $MONTAGE_39)"
if [ ! -d "$MONTAGE_39" ]; then
    ko "montage $MONTAGE_39 ABSENT — monter puis relancer ce diagnostic :"
    echo "      sudo mount -t cifs //192.168.1.39/airvs_dashboard_v2 $MONTAGE_39 \\"
    echo "          -o username=USER,password=PASS,uid=sebastien,gid=sebastien"
else
    MONTAGE_OK=1
    ok "montage présent"
    IDX39="$MONTAGE_39/templates/index.html"
    if grep -Fq 'id="nav-monitoring-tab"' "$IDX39" 2>/dev/null; then
        IF39="v4"
        ok "interface V4 DÉPLOYÉE sur .39 (onglet « Monitoring antenne » dans index.html)"
    else
        IF39="ancienne"
        ko "interface .39 = ANCIENNE carte (pas d'onglet V4 dans index.html)"
    fi
    if grep -Fq 'pont-player.js?v=5' "$IDX39" 2>/dev/null; then
        ok "cache-buster ?v=5 présent (navigateur forcé de recharger le nouveau pont)"
    else
        ko "cache-buster ?v=5 ABSENT de l'index .39"
    fi
    MD5_39_MON="$(md5sum "$MONTAGE_39/static/js/modules/monitoring-antenne.js" 2>/dev/null | cut -d' ' -f1)"
    if [ -n "$MD5_REPO_MON" ] && [ "$MD5_39_MON" = "$MD5_REPO_MON" ]; then
        ok "monitoring-antenne.js .39 = version de la repo (md5 identique)"
    else
        ko "monitoring-antenne.js .39 ≠ repo (${MD5_39_MON:-absent} vs $MD5_REPO_MON) — déploiement incomplet"
    fi
    MD5_39_PLAYER="$(md5sum "$MONTAGE_39/blueprints/player.py" 2>/dev/null | cut -d' ' -f1)"
    if [ -n "$MD5_REPO_PLAYER" ] && [ "$MD5_39_PLAYER" = "$MD5_REPO_PLAYER" ]; then
        BACK39="ok"
        ok "player.py .39 = version de la repo (sonde d'état incluse)"
    else
        BACK39="ancien"
        ko "player.py .39 ≠ repo (${MD5_39_PLAYER:-absent} vs $MD5_REPO_PLAYER) — backend non redéployé"
    fi
    for f in player_v3.html player_v3_config.json; do
        if [ -f "$MONTAGE_39/templates/$f" ] || [ -f "$MONTAGE_39/$f" ]; then
            info "vestige V3 encore présent sur .39 : $f (inerte, cosmétique)"
        fi
    done
    ls "$MONTAGE_39"/monitoring_assignment.json.avant-29C-* >/dev/null 2>&1 \
        && info "sauvegarde .avant-29C-* présente (le C est passé par .39)" \
        || info "aucune sauvegarde .avant-29C-* (le lot C n'a probablement pas touché .39)"

    echo "  ── assignment runtime .39 : $MONTAGE_39/monitoring_assignment.json ──"
    ASS39_BRUT="$(cat "$MONTAGE_39/monitoring_assignment.json" 2>/dev/null | tr -d ' \n')"
    if [ "$ASS39_BRUT" = '{"stream12":"dell","stream6":"k53sc"}' ]; then
        ASS39="ok"
        ok "assignment .39 = RÉALITÉ : stream12 → dell (.30) · stream6 → k53sc (.37)"
    elif [ -z "$ASS39_BRUT" ]; then
        ASS39="absent"
        ko "assignment .39 ABSENT (le panneau retombera sur les défauts)"
    else
        ASS39="dérivé"
        ko "assignment .39 DÉRIVÉ : $(tr -d '\n' < "$MONTAGE_39/monitoring_assignment.json")"
        echo "      → les cartes .39 suivent CE fichier runtime, pas la config de la repo."
    fi
fi

# ── C. Ce que Flask sert réellement ─────────────────────────────────
titre "C. Service HTTP .39 ($URL_39) — ce que le navigateur reçoit"
http_code() { # $1=chemin → code HTTP (000 = injoignable)
    if command -v curl >/dev/null 2>&1; then
        curl -s -o /dev/null -w '%{http_code}' --max-time 6 "$URL_39$1" 2>/dev/null || echo 000
    else
        python3 - "$URL_39$1" <<'PYEOF'
import sys, urllib.request
try:
    r = urllib.request.urlopen(urllib.request.Request(sys.argv[1]), timeout=6)
    print(r.status)
except urllib.error.HTTPError as e:
    print(e.code)
except Exception:
    print("000")
PYEOF
    fi
}
CODE_MON="$(http_code /static/js/modules/monitoring-antenne.js)"
case "$CODE_MON" in
    200) ok "/static/js/modules/monitoring-antenne.js servi (200)" ;;
    000) ko "Flask .39 INJOIGNABLE ($URL_39) — python app.py arrêté ?" ;;
    *)   ko "monitoring-antenne.js → HTTP $CODE_MON (404 = interface V4 non servie)" ;;
esac
CODE_ETAT="$(http_code /api/monitoring/etat)"
case "$CODE_ETAT" in
    200|302) ok "/api/monitoring/etat → HTTP $CODE_ETAT (route présente : nouveau player.py en mémoire)" ;;
    404)     ko "/api/monitoring/etat → 404 : ANCIEN player.py en mémoire — Flask pas relancé avec le nouveau code" ;;
    000)     ko "Flask .39 injoignable sur /api/monitoring/etat" ;;
    *)       info "/api/monitoring/etat → HTTP $CODE_ETAT" ;;
esac
CODE_PONT="$(http_code /static/js/modules/pont-player.js)"
if [ "$CODE_PONT" = "200" ]; then
    ok "pont-player.js servi (200)"
else
    info "pont-player.js → HTTP $CODE_PONT"
fi

# ── D. Verdict : chaque problème + sa conduite ───────────────────────
titre "D. VERDICT"
NB_PROBLEMES=0
conduite_cache() {
    echo "    Puis navigateur : http://192.168.1.39:5000  +  Ctrl+Shift+R (ou fenêtre"
    echo "    privée) — l'index .html reste souvent en cache navigateur."
}
if [ "$CH_A" = "non" ] || [ "$CH_C" = "non" ]; then
    NB_PROBLEMES=$((NB_PROBLEMES+1))
    echo "  ✗ PROBLÈME 1 — la chaîne 2026.12.29 n'est pas complète sur la repo"
    echo "    (A BIS : $CH_A · C : $CH_C). Point de départ obligatoire :"
    echo "      1. monter le partage .39 (commande ci-dessus) ;"
    echo "      2. bash installe_chaine_20261229_AC.sh   (elle embarque A BIS + C ;"
    echo "         PAS BESOIN de relancer installe_lot_20261229C.sh seul — et celui"
    echo "         téléchargé ce matin est supplanté : ne plus l'utiliser) ;"
    echo "      3. relancer ce diagnostic."
fi
if [ "$MONTAGE_OK" = "0" ]; then
    NB_PROBLEMES=$((NB_PROBLEMES+1))
    echo "  ✗ PROBLÈME — montage $MONTAGE_39 absent : fichiers .39 non vérifiables."
    echo "    Monter puis relancer ce diagnostic."
elif [ "$ASS39" = "dérivé" ] || [ "$ASS39" = "absent" ]; then
    NB_PROBLEMES=$((NB_PROBLEMES+1))
    echo "  ✗ PROBLÈME — assignment runtime .39 $ASS39 : le dashboard .39 suit CE"
    echo "    fichier, et le DÉPLOIEMENT NE LE CORRIGE JAMAIS (état runtime, lot C)"
    echo "    — c'est pourquoi redéployer n'a rien changé. 3 façons de corriger :"
    echo "      a. sélecteur « Monitoring par » du panneau « 📡 Monitoring antenne »"
    echo "         (stream12 → DELL, stream6 → K53SC — 1 clic par station) : effet"
    echo "         immédiat, SANS relancer Flask (fichier relu à chaque appel) ;"
    echo "      b. bash $0 --corriger   (réécrit le fichier .39, avec sauvegarde) ;"
    echo "      c. relancer la chaîne avec le montage présent : bash installe_chaine_20261229_AC.sh"
    if [ "$CORRIGER" = "1" ]; then
        echo
        echo "  ── Correction demandée (--corriger) ──"
        H="$(date '+%Y%m%d-%H%M%S')"
        if [ -f "$MONTAGE_39/monitoring_assignment.json" ] \
           && cp "$MONTAGE_39/monitoring_assignment.json" "$MONTAGE_39/monitoring_assignment.json.avant-diag29-$H" 2>/dev/null; then
            echo "  ✓ sauvegarde : monitoring_assignment.json.avant-diag29-$H"
        fi
        if printf '{\n  "stream12": "dell",\n  "stream6": "k53sc"\n}\n' > "$MONTAGE_39/monitoring_assignment.json" 2>/dev/null; then
            echo "  ✓ assignment .39 réécrit : stream12 → dell (.30) · stream6 → k53sc (.37)"
            echo "  ✓ pas de relance Flask nécessaire (relu à chaque appel) — faire"
            echo "    juste Ctrl+Shift+R sur http://192.168.1.39:5000"
        else
            echo "  ✗ écriture impossible (montage en lecture seule ?) — corriger via"
            echo "    le sélecteur « Monitoring par » du panneau."
        fi
    fi
fi
if [ "$IF39" = "ancienne" ] || [ "$BACK39" = "ancien" ]; then
    NB_PROBLEMES=$((NB_PROBLEMES+1))
    echo "  ✗ PROBLÈME — interface/backend .39 ancien(s) : le déploiement n'a pas pris."
    echo "    Refaire un déploiement et lire sa sortie ENTIÈRE (elle affiche désormais"
    echo "    l'assignment .39 et les erreurs MD5 éventuelles) :"
    echo "        cd airvs_dashboard_v2 && bash deploy_dashboard_vers_windows.sh"
    echo "    puis relancer Flask sur .39 : python app.py"
    conduite_cache
fi
if [ "$CODE_ETAT" = "404" ]; then
    NB_PROBLEMES=$((NB_PROBLEMES+1))
    echo "  ✗ PROBLÈME — /api/monitoring/etat → 404 : les fichiers .39 sont bons mais"
    echo "    Flask n'a PAS été relancé (l'ancien code tourne encore en mémoire)."
    echo "    Sur .39 : fermer le process python app.py puis  python app.py"
    conduite_cache
fi
if [ "$CODE_ETAT" = "000" ] || [ "$CODE_MON" = "000" ]; then
    NB_PROBLEMES=$((NB_PROBLEMES+1))
    echo "  ✗ PROBLÈME — Flask .39 injoignable : le (re)lancer sur .39 : python app.py"
fi
if [ "$NB_PROBLEMES" = "0" ]; then
    echo "  ✓ TOUT EST EN PLACE : chaîne appliquée, interface V4 déployée, backend"
    echo "    déployé, assignment .39 = réalité, Flask sert le nouveau code."
    echo "    S'il n'y a toujours rien à l'écran, il reste : le CACHE NAVIGATEUR."
    conduite_cache
    echo "    Si les cartes restent fausses après ça : renvoyer la sortie complète"
    echo "    de ce diagnostic + ce qui est affiché exactement (machine, état, volume)."
fi
echo
echo "════════════════════════════════════════════════════════════════"
echo " fin du diagnostic — lecture seule (sauf --corriger explicite)"
echo "════════════════════════════════════════════════════════════════"
