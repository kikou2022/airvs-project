#!/bin/bash
# ════════════════════════════════════════════════════════════════════════════════
# Déploiement du Dashboard AIRVS vers Windows (port 5000)
# Version : 2026.12.29-C — monitoring fidèle .39 (lot 2026.12.29-C) :
#   • l'ASSIGNMENT monitoring (.39) est AFFICHÉ en fin de déploiement
#     (lecture seule — c'est un fichier d'ÉTAT runtime, modifiable par le
#     sélecteur « Monitoring par » du panneau ; le déploiement ne l'écrase
#     JAMAIS : l'incident du 29/12 venait d'une dérive invisible de ce
#     fichier — stream6 affiché sur DELL .30 alors qu'il tourne sur .37) ;
#   • cache-busters vérifiés pour les modules monitoring (monitoring-antenne,
#     pont-player, navigation) ;
#   • nettoyage des fichiers inertes de l'ancienne page « lecteur V3 »
#     (templates/player_v3.html, player_v3_config.json) ;
#   • DEST_DIR surchargeable via DEST_DIR_DEPLOY (tests / autre montage).
# Version : 2026.11.27-A — alignement 21.7 P2 (blueprints/metadonnees.py + metadonnees.js)
# ════════════════════════════════════════════════════════════════════════════════
# Workflow :
#   1. Source : dossier courant (ce script doit être à la racine de l'app)
#   2. Copie via cp vers le montage réseau Windows :
#        /mnt/win_dashboard_v2/  (→ C:\airvs_dashboard_v2\)
#   3. Nettoyage des fichiers obsolètes côté Windows
#   4. Vérification MD5 post-copie (y compris grille éditoriale hotfix)
#   5. Vérification cache-buster JS (empêche le cache navigateur obsolète)
#   6. Backup rotatif (3 max)
#
# Fichiers de config déployés (jamais supprimés par le nettoyage) :
#   - config.json          (config générale du dashboard)
#   - flux_radio.json      (flux Icecast actif + liste disponible)
#
# Hotfix grille éditoriale (sept. 2026) :
#   - index.html           (modale versions : modal-lg, btn_annuler_remplissage, ?v=3)
#   - grille-editoriale.js (renommer/dupliquer/supprimer actif, undo AzuraCast)
#   - grille.py            (endpoints /desactiver, /dupliquer, /renommer)
#
# Phase 0 — Migration flags AZURA_*_S6_S7 (nov. 2026) :
#   - blueprints/{explorateur,shazam,programmation,azuracast}.py (helpers is_in_azuracast)
#   - utils.py            (helper is_in_azuracast/get_azura_state/format_azura_flag ajouté)
#   - static/js/modules/sync-azuracast.js  (AzuraFlags.isInAzuracast)
#   - static/js/modules/azura_flags.js      (NOUVEAU helper JS, copié automatiquement par static/* récursif)
#   - index.html           (include <script src="/static/js/modules/azura_flags.js">)
#
# 21.7 P2 — Onglet « Métadonnées » (lot 2026.11.26-G, nov. 2026) :
#   - blueprints/metadonnees.py         (NOUVEAU — 5 endpoints /api/metadonnees/*)
#   - static/js/modules/metadonnees.js  (NOUVEAU — modal dynamique MEDIA_FIELDS, ?v=1,
#                                         copié automatiquement par static/* récursif)
#   - static/js/modules/navigation.js   (v4 — onglet Bibliothèque, idem)
#   - app.py                            (import + register metadonnees_bp — 14 blueprints)
#   - index.html                        (onglet + pane + modal dynamique)
#
#   ATTENTION : app.py (lot 26-G) importe le blueprint en direct
#   (from blueprints.metadonnees import metadonnees_bp) — si le fichier manque
#   côté Windows, le dashboard NE DÉMARRE PLUS (ImportError). D'où l'ajout à
#   BLUEPRINT_FILES : copie + vérification MD5 + backup automatiques.
#
# Phases futures (à activer quand implémentées) :
#   - blueprints/audit_doublons.py      (21.5 : onglet Audit éditorial)
#   - static/js/modules/audit_doublons.js (21.5 : UI audit)
# ════════════════════════════════════════════════════════════════════════════════

set -u

# ─── Configuration ───────────────────────────────────────────────────────────
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SOURCE_DIR="${SCRIPT_DIR}/"
# Surchargeable pour les tests ou un autre montage (lot 2026.12.29-C)
DEST_DIR="${DEST_DIR_DEPLOY:-/mnt/win_dashboard_v2/}"

# Nombre de backups à conserver (les plus anciens sont supprimés)
MAX_BACKUPS=3

# Fichiers Python racine (ordre : config.py et utils.py AVANT app.py)
CODE_PY_FILES=(
    "config.py"
    "utils.py"
    "app.py"
)

# Blueprints (package marker + modules)
BLUEPRINT_FILES=(
    "blueprints/__init__.py"
    "blueprints/auth.py"
    "blueprints/login.py"
    "blueprints/explorateur.py"
    "blueprints/sync_mp3.py"
    "blueprints/flux.py"
    "blueprints/player.py"
    "blueprints/azuracast.py"
    "blueprints/piges.py"
    "blueprints/grille.py"
    "blueprints/shazam.py"
    "blueprints/programmation.py"
    "blueprints/planning.py"
    "blueprints/planning_station6.json"
    "blueprints/taches.py"
    "blueprints/pipeline_import.py"
    # ─── Rotation éditoriale (implémentée — 21.3) ──────────────────────────
    "blueprints/rotation.py"
    # ─── 21.7 P2 (onglet Métadonnées, lot 2026.11.26-G) — NOUVEAU et OBLIGATOIRE :
    # ─── app.py fait un import direct ; sans ce fichier le dashboard ne démarre pas
    "blueprints/metadonnees.py"
    # ─── Lot 2026.12.22-A (onglet Séquences) — NOUVEAU et OBLIGATOIRE :
    # ─── app.py fait un import direct ; sans ce fichier le dashboard ne démarre pas
    "blueprints/sequences.py"
    # ─── 21.5 (Audit doublons) — à décommenter quand implémentée ──────────
    # "blueprints/audit_doublons.py"
)

# Fichiers frontend (à la racine source → copiés dans templates/ destination)
FRONTEND_FILES=(
    "index.html"
)

# Fichiers déjà dans templates/ (copiés en conservant le chemin)
TEMPLATE_FILES=(
    "templates/login.html"
)

# Dossier STATIC (copié récursivement)
STATIC_DIR="static"

# Fichiers CONFIG (jamais supprimés par le nettoyage)
CONFIG_FILES=(
    "config.json"
    "flux_radio.json"
    "categories_radiodj.json"
)

# ─── Couleurs ANSI ───────────────────────────────────────────────────────────
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
CYAN='\033[0;36m'
BOLD='\033[1m'
NC='\033[0m'

ok()   { printf "  ${GREEN}✅${NC} %-40s (%s octets)\n" "$1" "$2"; }
fail() { printf "  ${RED}❌${NC} %-40s MANQUANT\n" "$1"; }
warn() { printf "  ${YELLOW}⚠${NC}  %-40s %s\n" "$1" "$2"; }
info() { printf "  ${CYAN}ℹ${NC}  %s\n" "$1"; }

echo ""
echo "${BOLD}═══════════════════════════════════════════════════════════════${NC}"
echo "${BOLD}  DÉPLOIEMENT DASHBOARD AIRVS → C:\airvs_dashboard_v2\${NC}"
echo "${BOLD}═══════════════════════════════════════════════════════════════${NC}"
echo ""
echo "── Chemins ──"
echo "   Source       : $SOURCE_DIR"
echo "   Destination  : $DEST_DIR"
echo ""

# ══════════════════════════════════════════════════════════════════════════════
# ÉTAPE 1 : Vérifications préalables
# ══════════════════════════════════════════════════════════════════════════════
if [ ! -d "$SOURCE_DIR" ]; then
    echo "${RED}❌ ERREUR : Le dossier source n'existe pas : $SOURCE_DIR${NC}"
    exit 1
fi

if [ ! -d "$DEST_DIR" ]; then
    echo "${RED}❌ ERREUR : Le dossier de destination n'existe pas : $DEST_DIR${NC}"
    echo "   Vérifie le partage Windows :"
    echo "   sudo mount -t cifs //192.168.1.39/airvs_dashboard_v2 /mnt/win_dashboard_v2 \\"
    echo "       -o username=USER,password=PASS,uid=sebastien,gid=sebastien"
    exit 1
fi
echo "${GREEN}✅ Source et destination accessibles${NC}"
echo ""

# ══════════════════════════════════════════════════════════════════════════════
# ÉTAPE 2 : Vérification des fichiers source
# ══════════════════════════════════════════════════════════════════════════════
echo "── Vérification des fichiers source ──"
MISSING_CRITICAL=()

for f in "${CODE_PY_FILES[@]}"; do
    if [ -f "${SOURCE_DIR}${f}" ]; then
        SIZE=$(stat -c%s "${SOURCE_DIR}${f}")
        ok "$f" "$SIZE"
    else
        fail "$f"
        MISSING_CRITICAL+=("$f")
    fi
done

for f in "${BLUEPRINT_FILES[@]}"; do
    if [ -f "${SOURCE_DIR}${f}" ]; then
        SIZE=$(stat -c%s "${SOURCE_DIR}${f}")
        ok "$f" "$SIZE"
    else
        fail "$f"
        MISSING_CRITICAL+=("$f")
    fi
done

if [ ${#MISSING_CRITICAL[@]} -gt 0 ]; then
    echo ""
    echo "${RED}❌ ARRÊT : ${#MISSING_CRITICAL[@]} fichier(s) critique(s) manquant(s) :${NC}"
    for f in "${MISSING_CRITICAL[@]}"; do echo "   - $f"; done
    exit 1
fi
echo ""

# ══════════════════════════════════════════════════════════════════════════════
# ÉTAPE 3 : Vérification config.json
# ══════════════════════════════════════════════════════════════════════════════
if [ -f "${SOURCE_DIR}config.json" ]; then
    echo "── Vérification config.json ──"
    python3 << PYEOF
import json, sys
try:
    with open("${SOURCE_DIR}config.json", encoding="utf-8") as f:
        cfg = json.load(f)
    stations = cfg.get("azuracast", {}).get("stations", [])
    sheets = cfg.get("sheets", {})
    if not isinstance(stations, list) or not stations:
        print("   ⚠  Pas de section 'azuracast.stations' valide (fallback station 7)")
    else:
        ids = [s.get("id") for s in stations if isinstance(s, dict)]
        print(f"   ✅ {len(stations)} station(s) : {ids}")
    if sheets:
        print(f"   ✅ {len(sheets)} Google Sheet(s) : {list(sheets.keys())}")
except Exception as e:
    print(f"   ⚠  config.json illisible : {e}")
PYEOF
    echo ""
fi

# ══════════════════════════════════════════════════════════════════════════════
# ÉTAPE 4 : Backup rotatif (garde les N derniers)
# ══════════════════════════════════════════════════════════════════════════════
echo "── Backup pré-déploiement ──"
PARENT_DIR=$(dirname "$DEST_DIR")
if [ -f "${DEST_DIR}app.py" ]; then
    TIMESTAMP=$(date +%Y%m%d_%H%M%S)
    BACKUP_DIR="${PARENT_DIR}/_backup_dashboard_${TIMESTAMP}"
    if mkdir -p "$BACKUP_DIR" 2>/dev/null; then
        # Sauvegarder tout le contenu (sauf les backups précédents)
        for f in "${CODE_PY_FILES[@]}" "${BLUEPRINT_FILES[@]}" "${CONFIG_FILES[@]}"; do
            if [ -f "${DEST_DIR}${f}" ]; then
                mkdir -p "$(dirname "$BACKUP_DIR/$f")" 2>/dev/null
                cp "${DEST_DIR}${f}" "$BACKUP_DIR/$f" 2>/dev/null
            fi
        done
        # Lot 2026.12.29-C : l'assignment monitoring est un état runtime —
        # jamais déployé mais TOUJOURS sauvegardé avant manipulation de .39
        if [ -f "${DEST_DIR}monitoring_assignment.json" ]; then
            cp "${DEST_DIR}monitoring_assignment.json" "$BACKUP_DIR/monitoring_assignment.json" 2>/dev/null
        fi
        # Sauvegarder templates et static
        [ -d "${DEST_DIR}templates/" ] && cp -r "${DEST_DIR}templates/" "$BACKUP_DIR/templates/" 2>/dev/null
        [ -d "${DEST_DIR}static/" ]    && cp -r "${DEST_DIR}static/"    "$BACKUP_DIR/static/" 2>/dev/null
        echo "${GREEN}✅ Backup créé : $(basename "$BACKUP_DIR")${NC}"

        # Purge : supprimer les backups les plus anciens au-delà de MAX_BACKUPS
        BACKUP_COUNT=$(ls -1d "${PARENT_DIR}/_backup_dashboard_"* 2>/dev/null | wc -l)
        if [ "$BACKUP_COUNT" -gt "$MAX_BACKUPS" ]; then
            PURGE_N=$((BACKUP_COUNT - MAX_BACKUPS))
            ls -1dt "${PARENT_DIR}/_backup_dashboard_"* 2>/dev/null | tail -n "$PURGE_N" | while read old_backup; do
                rm -rf "$old_backup"
                warn "Purgé" "$(basename "$old_backup")"
            done
        fi
    else
        warn "Backup" "Impossible de créer le répertoire"
    fi
else
    echo "${CYAN}ℹ  Première livraison — aucun backup nécessaire${NC}"
fi
echo ""

# ══════════════════════════════════════════════════════════════════════════════
# ÉTAPE 5 : Copie des fichiers
# ══════════════════════════════════════════════════════════════════════════════
mkdir -p "${DEST_DIR}" 2>/dev/null
COPY_FAILED=()

# 5a. Python racine
echo "── Copie Python ──"
for f in "${CODE_PY_FILES[@]}"; do
    if cp "${SOURCE_DIR}${f}" "${DEST_DIR}${f}" 2>/dev/null; then
        ok "$f" "$(stat -c%s "${DEST_DIR}${f}")"
    else
        fail "$f"
        COPY_FAILED+=("$f")
    fi
done
echo ""

# 5b. Blueprints
echo "── Copie blueprints/ ──"
mkdir -p "${DEST_DIR}blueprints/" 2>/dev/null
for f in "${BLUEPRINT_FILES[@]}"; do
    if cp "${SOURCE_DIR}${f}" "${DEST_DIR}${f}" 2>/dev/null; then
        ok "$f" "$(stat -c%s "${DEST_DIR}${f}")"
    else
        fail "$f"
        COPY_FAILED+=("$f")
    fi
done
echo ""

# 5c. Frontend (racine source → templates/ destination)
echo "── Copie frontend → templates/ ──"
mkdir -p "${DEST_DIR}templates/" 2>/dev/null
for f in "${FRONTEND_FILES[@]}"; do
    if [ -f "${SOURCE_DIR}${f}" ]; then
        if cp "${SOURCE_DIR}${f}" "${DEST_DIR}templates/${f}" 2>/dev/null; then
            ok "templates/$f" "$(stat -c%s "${DEST_DIR}templates/${f}")"
        else
            fail "templates/$f"
            COPY_FAILED+=("$f")
        fi
    fi
done

# 5d. Templates additionnels (chemin conservé)
for f in "${TEMPLATE_FILES[@]}"; do
    if [ -f "${SOURCE_DIR}${f}" ]; then
        mkdir -p "$(dirname "${DEST_DIR}${f}")" 2>/dev/null
        if cp "${SOURCE_DIR}${f}" "${DEST_DIR}${f}" 2>/dev/null; then
            ok "$f" "$(stat -c%s "${DEST_DIR}${f}")"
        else
            fail "$f"
            COPY_FAILED+=("$f")
        fi
    fi
done
echo ""

# 5e. Static (récursif)
echo "── Copie static/ ──"
if [ -d "${SOURCE_DIR}${STATIC_DIR}/" ]; then
    mkdir -p "${DEST_DIR}${STATIC_DIR}/" 2>/dev/null
    cp -r "${SOURCE_DIR}${STATIC_DIR}/"* "${DEST_DIR}${STATIC_DIR}/" 2>/dev/null
    STATIC_COUNT=$(find "${DEST_DIR}${STATIC_DIR}/" -type f 2>/dev/null | wc -l)
    echo "  ${GREEN}✅${NC} static/ copié (${STATIC_COUNT} fichiers)"
else
    echo "  ${YELLOW}⚠${NC}  Dossier ${STATIC_DIR}/ absent de la source"
fi
echo ""

# 5f. Config (traité à part, jamais supprimé par le nettoyage)
echo "── Copie config ──"
for f in "${CONFIG_FILES[@]}"; do
    if [ -f "${SOURCE_DIR}${f}" ]; then
        if cp "${SOURCE_DIR}${f}" "${DEST_DIR}${f}" 2>/dev/null; then
            ok "$f" "$(stat -c%s "${DEST_DIR}${f}")"
        else
            fail "$f"
        fi
    fi
done
echo ""

# Sortie en erreur si des fichiers critiques ont échoué
if [ ${#COPY_FAILED[@]} -gt 0 ]; then
    echo "${RED}❌ ARRÊT : échec de copie pour ${#COPY_FAILED[@]} fichier(s) :${NC}"
    for f in "${COPY_FAILED[@]}"; do echo "   - $f"; done
    exit 1
fi

# ══════════════════════════════════════════════════════════════════════════════
# ÉTAPE 6 : Nettoyage des fichiers obsolètes côté Windows
# ══════════════════════════════════════════════════════════════════════════════
echo "── Nettoyage des fichiers obsolètes ──"
CLEANED=0

# 6a. Blueprints : supprimer les .py qui n'existent plus dans la source
if [ -d "${DEST_DIR}blueprints/" ]; then
    for dst_file in "${DEST_DIR}blueprints/"*.py; do
        [ -f "$dst_file" ] || continue
        fname=$(basename "$dst_file")
        src_file="${SOURCE_DIR}blueprints/${fname}"
        # Ne jamais supprimer __init__.py
        [ "$fname" = "__init__.py" ] && continue
        if [ ! -f "$src_file" ]; then
            rm -f "$dst_file"
            warn "Supprimé" "blueprints/${fname}"
            CLEANED=$((CLEANED + 1))
        fi
    done
fi

# 6b. Modules JS : supprimer les .js qui n'existent plus dans la source
MODULES_DST="${DEST_DIR}static/js/modules/"
MODULES_SRC="${SOURCE_DIR}static/js/modules/"
if [ -d "$MODULES_DST" ]; then
    for dst_file in "${MODULES_DST}"*.js; do
        [ -f "$dst_file" ] || continue
        fname=$(basename "$dst_file")
        if [ ! -f "${MODULES_SRC}${fname}" ]; then
            rm -f "$dst_file"
            warn "Supprimé" "static/js/modules/${fname}"
            CLEANED=$((CLEANED + 1))
        fi
    done
fi

# 6c. Python racine : supprimer les .py qui ne sont pas dans CODE_PY_FILES
for dst_file in "${DEST_DIR}"*.py; do
    [ -f "$dst_file" ] || continue
    fname=$(basename "$dst_file")
    # Vérifier si ce fichier est dans la liste autorisée
    KEEP=false
    for allowed in "${CODE_PY_FILES[@]}"; do
        [ "$allowed" = "$fname" ] && KEEP=true && break
    done
    if [ "$KEEP" = false ]; then
        rm -f "$dst_file"
        warn "Supprimé" "${fname} (racine)"
        CLEANED=$((CLEANED + 1))
    fi
done

if [ "$CLEANED" -eq 0 ]; then
    echo "  ${GREEN}✅${NC} Aucun fichier obsolète"
else
    echo "  ${YELLOW}⚠${NC}  ${CLEANED} fichier(s) obsolète(s) supprimé(s)"
fi
echo ""

# 6d. Lot 2026.12.29-C : fichiers inertes de l'ancienne page « lecteur V3 »
#     (lot 2026.12.29-B non retenu — remplacé par l'onglet « Monitoring
#     antenne » de 1er niveau ; blueprints/player_v3.py est déjà nettoyé
#     par 6a, il reste les deux fichiers hors listes)
for fichier_obsolete in "templates/player_v3.html" "player_v3_config.json"; do
    if [ -f "${DEST_DIR}${fichier_obsolete}" ]; then
        rm -f "${DEST_DIR}${fichier_obsolete}"
        warn "Supprimé" "${fichier_obsolete} (ancien lecteur V3, inerte)"
        CLEANED=$((CLEANED + 1))
    fi
done

# ══════════════════════════════════════════════════════════════════════════════
# ÉTAPE 7 : Vérification MD5 post-copie
# ══════════════════════════════════════════════════════════════════════════════
echo "── Vérification intégrité MD5 ──"
ALL_OK=true
MD5_FAIL=0

# Liste dynamique : fichiers Python + blueprints + templates + modules JS
declare -a MD5_FILES=(
    "${CODE_PY_FILES[@]}"
    "${BLUEPRINT_FILES[@]}"
    "index.html:templates/index.html"
    "templates/login.html"
)

# Ajouter dynamiquement les modules JS présents dans la source
if [ -d "${SOURCE_DIR}static/js/modules/" ]; then
    while IFS= read -r jsfile; do
        MD5_FILES+=("static/js/modules/${jsfile}")
    done < <(cd "${SOURCE_DIR}static/js/modules/" && find . -name '*.js' -type f -printf '%P\n' 2>/dev/null | sort)
fi

# Ajouter style.css
MD5_FILES+=("static/css/style.css")

# Ajouter bootstrap.bundle.min.js (vérification de version Bootstrap)
MD5_FILES+=("static/js/bootstrap.bundle.min.js")

for f in "${MD5_FILES[@]}"; do
    # Support notation src:dst (ex. "index.html:templates/index.html" pour
    # les fichiers dont le chemin source differe du chemin destination).
    # Sans ":", src = dst = f (compatibilite ascendante).
    SRC_REL="${f%%:*}"
    DST_REL="${f#*:}"
    [ "$SRC_REL" = "$f" ] && DST_REL="$f"
    SRC_FILE="${SOURCE_DIR}${SRC_REL}"
    DST_FILE="${DEST_DIR}${DST_REL}"
    if [ ! -f "$DST_FILE" ]; then
        fail "$f (absent côté Windows)"
        ALL_OK=false
        MD5_FAIL=$((MD5_FAIL + 1))
        continue
    fi
    MD5_SRC=$(md5sum "$SRC_FILE" 2>/dev/null | awk '{print $1}')
    MD5_DST=$(md5sum "$DST_FILE" 2>/dev/null | awk '{print $1}')
    SIZE=$(stat -c%s "$DST_FILE")
    if [ "$MD5_SRC" = "$MD5_DST" ]; then
        ok "$f" "$SIZE"
    else
        printf "  ${RED}❌${NC} %-40s %s octets\n" "$f" "$SIZE"
        echo "     ${RED}Src: $MD5_SRC → Dst: $MD5_DST${NC}"
        ALL_OK=false
        MD5_FAIL=$((MD5_FAIL + 1))
    fi
done
echo ""

# ══════════════════════════════════════════════════════════════════════════════
# ÉTAPE 8 : Vérification cache-buster JS (grille-editoriale.js, metadonnees.js, piges-podcasts.js)
# ══════════════════════════════════════════════════════════════════════════════
echo "── Vérification cache-buster JS ──"
DEPLOYED_HTML="${DEST_DIR}templates/index.html"
if [ -f "$DEPLOYED_HTML" ]; then
    # Contrôle générique : extraire le ?v= d'un module JS chargé par index.html
    check_cache_buster() {
        local JS_NAME="$1"
        local MIN_V="$2"
        local CACHE_V
        CACHE_V=$(grep -oP "${JS_NAME//./\\.}\\?v=\K[0-9]+" "$DEPLOYED_HTML" 2>/dev/null || echo '')
        if [ -n "$CACHE_V" ]; then
            echo "  ${GREEN}✅${NC} Cache-buster ${JS_NAME} : ?v=${CACHE_V}"
            if [ "$CACHE_V" -lt "$MIN_V" ]; then
                echo "  ${YELLOW}⚠${NC}  ${JS_NAME} : cache-buster ?v=${CACHE_V} (< ${MIN_V})."
                echo "  ${YELLOW}⚠${NC}  Les navigateurs peuvent servir une version obsolète du JS !"
                echo "  ${YELLOW}⚠${NC}  → Incrémenter ?v= dans index.html avant déploiement."
            fi
        else
            echo "  ${YELLOW}⚠${NC}  Aucun cache-buster ?v= détecté pour ${JS_NAME}"
        fi
    }
    check_cache_buster "grille-editoriale.js" 3
    check_cache_buster "metadonnees.js" 1
    check_cache_buster "piges-podcasts.js" 2
    check_cache_buster "sequences.js" 1
    # Lot 2026.12.29-C : modules du panneau Monitoring antenne
    check_cache_buster "monitoring-antenne.js" 1
    check_cache_buster "pont-player.js" 5
    check_cache_buster "navigation.js" 6
else
    warn "templates/index.html" "non trouvé côté Windows"
fi

# Vérifier la version Bootstrap
BOOTSTRAP_FILE="${DEST_DIR}static/js/bootstrap.bundle.min.js"
if [ -f "$BOOTSTRAP_FILE" ]; then
    BS_VERSION=$(grep -oP 'Bootstrap v\K[\d.]+' "$BOOTSTRAP_FILE" 2>/dev/null | head -1 || echo '')
    if [ -n "$BS_VERSION" ]; then
        echo "  ${GREEN}✅${NC} Bootstrap version : ${BS_VERSION}"
        # getOrCreateInstance est disponible depuis Bootstrap 5.2.0
        BS_MAJOR=$(echo "$BS_VERSION" | cut -d. -f1)
        BS_MINOR=$(echo "$BS_VERSION" | cut -d. -f2)
        if [ "$BS_MAJOR" -lt 5 ] || { [ "$BS_MAJOR" -eq 5 ] && [ "$BS_MINOR" -lt 2 ]; }; then
            echo "  ${RED}❌${NC} Bootstrap ${BS_VERSION} < 5.2 — getOrCreateInstance() NON disponible !"
            echo "  ${RED}❌${NC} Mettre à jour bootstrap.bundle.min.js vers 5.2+ "
        fi
    else
        echo "  ${YELLOW}⚠${NC}  Version Bootstrap non détectée dans bootstrap.bundle.min.js"
    fi
fi
echo ""

# ══════════════════════════════════════════════════════════════════════════════
# ÉTAPE 9 : Vérification config.json côté Windows
# ══════════════════════════════════════════════════════════════════════════════
CONFIG_DEST="${DEST_DIR}config.json"
if [ -f "$CONFIG_DEST" ]; then
    echo "── Vérification config.json (côté Windows) ──"
    python3 << PYEOF
import json
try:
    with open("$CONFIG_DEST", encoding="utf-8") as f:
        cfg = json.load(f)
    stations = cfg.get("azuracast", {}).get("stations", [])
    if isinstance(stations, list) and stations:
        ids = [s.get("id") for s in stations if isinstance(s, dict)]
        print(f"   ✅ {len(stations)} station(s) : {ids}")
    else:
        print("   ⚠  Pas de stations AzuraCast (fallback station 7)")
except Exception as e:
    print(f"   ❌ config.json illisible : {e}")
PYEOF
    echo ""
fi

# ══════════════════════════════════════════════════════════════════════════════
# ÉTAPE 10 (lot 2026.12.29-C) : assignment monitoring — LECTURE SEULE
# Ce fichier est un ÉTAT runtime de .39 (modifiable par le sélecteur
# « Monitoring par ») : le déploiement ne l'écrase JAMAIS — il l'AFFICHE
# pour qu'une dérive (ex. stream6 resté sur dell alors qu'il tourne sur
# k53sc) ne passe plus inaperçue.
# ══════════════════════════════════════════════════════════════════════════════
ASSIGN_DST="${DEST_DIR}monitoring_assignment.json"
ASSIGN_SRC="${SOURCE_DIR}monitoring_assignment.json"
if [ -f "$ASSIGN_DST" ] || [ -f "$ASSIGN_SRC" ]; then
    echo "── Assignment monitoring (LECTURE SEULE — jamais écrasé) ──"
    python3 << PYEOF
import json

def lit(p, etiquette):
    try:
        with open(p, encoding="utf-8") as f:
            contenu = json.load(f)
        print(f"   {etiquette} : " + " · ".join(f"{k} → {v}" for k, v in sorted(contenu.items())))
        return contenu
    except Exception as e:
        print(f"   ⚠  {etiquette} : illisible ({e})")
        return None

dst = lit("$ASSIGN_DST", ".39 (prod)   ")
src = lit("$ASSIGN_SRC", "repo (source)")
if dst is not None and src is not None and dst != src:
    print("   ⚠  DIVERGENCE .39 / repo — l'assignment est un état runtime :")
    print("      le déploiement ne l'écrase pas. Pour réaligner .39 sur la")
    print("      réalité : sélecteur « Monitoring par » du panneau Monitoring")
    print("      antenne (1 clic par station), ou relancer installe_lot_")
    print("      20261229C.sh qui corrige le fichier .39 (avec sauvegarde).")
elif dst is not None:
    print("   ✅ .39 et la repo sont alignés")
PYEOF
    echo ""
fi

# RÉSUMÉ
# ══════════════════════════════════════════════════════════════════════════════
echo "${BOLD}═══════════════════════════════════════════════════════════════${NC}"
if [ "$ALL_OK" = true ] && [ "$CLEANED" -ge 0 ]; then
    echo "${GREEN}${BOLD}✅ DÉPLOIEMENT TERMINÉ AVEC SUCCÈS${NC}"
    [ "$CLEANED" -gt 0 ] && echo "   ${YELLOW}${CLEANED} fichier(s) obsolète(s) nettoyé(s)${NC}"
else
    echo "${RED}${BOLD}❌ DÉPLOIEMENT TERMINÉ AVEC ERREURS${NC}"
    echo "   ${RED}${MD5_FAIL} fichier(s) avec MD5 incorrect${NC}"
fi
echo "${BOLD}═══════════════════════════════════════════════════════════════${NC}"

if [ "$ALL_OK" = false ]; then
    exit 1
fi

echo ""
echo "${BOLD}📋 Actions suivantes sur Windows (192.168.1.39) :${NC}"
echo "   ${CYAN}1.${NC} Vérifier que C:\airvs_dashboard_v2\.env existe"
echo "   ${CYAN}2.${NC} Relancer : python app.py"
echo "   ${CYAN}3.${NC} Vérifier : http://192.168.1.39:5000 — onglet « 📡 Monitoring"
echo "      antenne » dans la section ANTENNE de la sidebar (2 cartes station ×"
echo "      machine) ; l'ancienne carte « Monitoring & Player » de Maintenance"
echo "      n'existe plus (remplacée par cet onglet)."
echo "   ${CYAN}4.${NC} ${BOLD}Recharger avec Ctrl+Shift+R${NC} (cache navigateur)"
echo ""
echo "${BOLD}📦 Fichiers grille éditoriale (hotfix sept. 2026) :${NC}"
echo "   ${CYAN}•${NC} templates/index.html          (modale versions, undo, ?v=3)"
echo "   ${CYAN}•${NC} static/js/modules/grille-editoriale.js (renommer/dupliquer/supprimer, undo)"
echo "   ${CYAN}•${NC} blueprints/grille.py           (endpoints /desactiver, /dupliquer, /renommer)"
echo ""
echo "${BOLD}📦 Fichiers onglet Métadonnées (21.7 P2 — lot 2026.11.26-G) :${NC}"
echo "   ${CYAN}•${NC} blueprints/metadonnees.py          (5 endpoints /api/metadonnees/*)"
echo "   ${CYAN}•${NC} static/js/modules/metadonnees.js   (modal dynamique MEDIA_FIELDS, ?v=1)"
echo "   ${CYAN}•${NC} static/js/modules/navigation.js    (v4 — onglet Bibliothèque)"
