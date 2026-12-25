# ==============================================================================
# FICHIER DE DEPLOIEMENT - AIRVS Worker Ubuntu
# Date     : 2026-09-29
# Contexte : Fix grille editoriale - pre-remplissage AzuraCast
# Ajout    : Nouveau type tache GRILLE_EDITORIALE_AZURA
#            - executer_grille_editoriale_azura() : appelle _bulk_list_playlists()
#              via API AzuraCast (internet dispo sur Ubuntu), structure tranches
#              horaires, renvoie resultat via __BULK_RESULT__ marker
#            - Ajout dans type_action IN (...) et dispatch elif
# Dest.    : Ubuntu studio (192.168.1.17) -> airvs_worker/worker_ubuntu.py
# ATTENTION: Redemarrer le worker apres deploiement pour prise en compte
# ==============================================================================

#!/usr/bin/env python3
# ╔════════════════════════════════════════════════════════════════════╗
# ║  FICHIER DE DÉPLOIEMENT — AIRVS Worker Ubuntu                      ║
# ║  Date : 2026-09-29                                                ║
# ║  Contexte : Fix grille éditoriale pré-remplissage AzuraCast        ║
# ║  Problème résolu : Flask (Windows, sans internet) ne peut pas      ║
# ║    appeler l'API AzuraCast directement (urlopen timeout).          ║
# ║  Solution : Nouvelle tâche GRILLE_EDITORIALE_AZURA prise en charge ║
# ║    par le worker (a internet). executer_grille_editoriale_azura()  ║
# ║    appelle _bulk_list_playlists(), structure par tranches horaires, ║
# ║    renvoie résultat via __BULK_RESULT__ marker.                     ║
# ║  Changements :                                                     ║
# ║    - Ajout 'GRILLE_EDITORIALE_AZURA' dans type_action IN (...)     ║
# ║    - Ajout dispatch elif + fonction executer_grille_editoriale_azura║
# ║    + helpers _grille_hhmm_to_minutes, _grille_jours_noms           ║
# ║  Destination déploiement : Ubuntu studio (192.168.1.17)             ║
# ║  ⚠️ Déployer AVANT ou EN MÊME TEMPS que le côté Flask             ║
# ╚════════════════════════════════════════════════════════════════════╝
# PATCH 31/08/2026 ~17h00 — Fix sync différentielle dossiers AzuraCast (plus de vidage)
# ═══════════════════════════════════════════════════════════════════
# WORKER_VERSION : à incrémenter à chaque modification significative.
# Le worker loggue cette version en base au démarrage, ce qui permet
# au dashboard de vérifier que la bonne version est déployée sur Ubuntu.
# Historique :
#   2026.06.23-A — ajout IMPORT_SHEETS_COULEUR (Phase 3.3 Google Sheets)
#                 + fix SFTP (paramètre 'destination' manquant)
#   2026.06.24-B — Mode Pool de titres validés (VALIDATION_POOL_SHEETS) :
#                 • Tables airvs_pool_titres + airvs_pool_meta + airvs_pool_auto_validation
#                 • Auto-détection multi-format (vince / laurent / mary)
#                 • Accès Google Drive natif via gspread (pas de fichiers locaux)
#                 • Réutilisation du moteur de matching flou de executer_prefill_sheets
#                 • Dépendance : validation_pool_multiformat.py (même dossier)
# ═══════════════════════════════════════════════════════════════════
WORKER_VERSION = "2026.12.25-B"  # FEAT 2026.12.25-B : horloge 24 h + thème sombre + garde générateur (md5-skip : cache régénéré si la version du générateur a changé). Précédemment : FEAT 2026.12.22-A : onglet « Séquences » — le worker télécharge l'export Liquidsoap de la station sur le serveur dédié OVH (GET /api/station/{id}/liquidsoap-config/export — lecture pure, aucun paramètre modifié, gel créneaux/séquences/jingles), régénère la grille via airvs_worker/generateur_grille_sequences.py (livré le 22/12, stdlib seule, importé tel quel) et UPSERT html + data_json + meta dans airvs_sequences_cache (nouvelle table, modèle Phase 20.1) ; tâche SEQUENCES_REGEN interactive GF1 + contrôle auto 1x/jour plage 8h-20h avec md5-skip (le bouton dashboard reste le canal principal — décision exploitant du 22/12) ; data_json stocké dès le lot 1 (prépare le rendu natif Bootstrap — option B — sans migration). Historique : FEAT 2026.12.17-A : promotion multi-heures piges→podcast — le modal saisit Début/Fin en heures RÉELLES (ex 20:07→21:03, passage de minuit géré), le dashboard calcule la fenêtre (fichiers horaires couverts + taille estimée @192k) et le worker CONCATÈNE les fichiers horaires (demuxer ffmpeg) avant la découpe ; pré-vérification d'existence des sources (stat SSH, fail fast), timeout ffmpeg dynamique (180 s fixes → 90+durée/8), garde-fou taille AVANT scp/upload (config.json azuracast2.upload_taille_max_mo, défaut 250 Mo — cohérent avec NGINX_CLIENT_MAX_BODY_SIZE/PHP_MAX_FILE_SIZE à relever dans azuracast.env, procédure CR), interprétation NON destructive du champ Début (l'ancien handler blur réécrivait l'heure horloge en offset), polling modal 35→60 min. Rétro-compatible : source_files absent = comportement d'avant-lot. FIX 2026.11.30-A (lot 30-A) : déplacement BATCH des titres cochés (AZURA_MOVE_MEDIA_BATCH — panneau Programmation, décision exploitant 30/11) + REALIGNEMENT liste blanche polling : AZURA_MOVE_MEDIA/AZURA_EMPTY_PLAYLIST/AZURA_RENAME_MEDIA étaient dans le fichier déployé 25/11 mais jamais commités (tâches restées « en attente » si redéploiement depuis le dépôt) + GF1 pour les 4 opérations retour interactives + fix s.path du flux METADATA_UPDATE (l'indice path du résolveur était toujours vide — passe basename muette pour les éditions du modal, constat étape d du 29/11). Historique : 2026.11.28-A : édition de titre — la résolution AzuraCast s'effectue AVANT l'écriture SQL, sur les valeurs d'AVANT enregistrement (rechercher le NOUVEAU titre = échec systématique : AzuraCast porte encore l'ancien, constat tâche #47141 du 28/11 song 68799 « test ») + auto-réparation du cache mapping après une résolution par recherche (upsert identique au module rotation 21.3 → éditions suivantes instantanées, plus de list_media_all ~35 s) + METADATA_UPDATE en priorité haute GF1. — FIX 28/11 : propagation AzuraCast durcie — 1) lecture OBLIGATOIRE avant écriture : plus aucun PUT « sans fusion » (il aurait écrasé les custom_fields non édités) ni PUT sur média introuvable → nouveau statut echec_get (libellé déjà prévu au blueprint dashboard) ; 2) GET 404 → re-résolution par recherche (le cache mapping peut pointer un média supprimé/déplacé — sonde 28/11 : média 5937 en 404 sur stations 6/7 alors qu'il répondait aux runs du 27/11) ; 3) custom_fields : delta réel (seuls les champs réellement différents partent dans le PUT) + valeurs FORCÉES en chaînes (_cf_pour_put — l'API exige ?string : HTTP 500 TypeError StationMediaCustomField::$value::set() avec un int, tâche #46969 du 28/11). Historique : 2026.11.27-A : hotfix genre (songs.genre inexistant, MySQL 1054 → RadioDJ v2 = songs.id_genre → table genre : lecture LEFT JOIN, écriture nom→id_genre, aucun INSERT, MEDIA_FIELDS genre normalisées fallback+surcharge) ; 2026.11.26-A : 21.7 P2 : tâche METADATA_UPDATE — modal édition média (UPDATE songs SQL d'abord puis PUT AzuraCast delta par station, statuts par canal, marqueur __METADATA_RESULT__) ; + Lot 21.2 : opérations retour (R2 move inter-playlists, R4 vidage playlist, R5 renommage fichier) + résolution media_id mutualisée (cache mapping 21.3 d'abord, fallback list_media) ; 2026.11.25-B : plus aucune clé API dans le dépôt (config.json sanitizés + fallbacks azuracast_api alignés env/config). 2026.11.24-B : 21.4-a : auto-purge RETIRED > seuil — cron 1x/jour 8h-20h + rattrapage GF4, modes observation/execution débrayables (config.json relu par run), plafond + titres_proteges_ids + dossiers_proteges, journal auto_purge (« à supprimer manuellement »), garde resync : REMOVED non dégradé tant que le fichier est présent, journalisation playlist_remove du retrait sticky-bar. Historique : 2026.11.23-A : + D4-a bis : cycle quotidien SYNCHRO_DIFFUSION avec rattrapage au démarrage (machines studio éteintes la nuit) + fix garde journalier (manuelles exclues via trigger_source). Historique antérieur : + T2 SYNCHRO_DIFFUSION : compteurs RadioDJ depuis historique AzuraCast (D1/D2 écrasement+delta, D3 résolveur P3→P4→P5→P6→N1→N2 + ambiguïté +1 tous, D4-a cron quotidien, snapshot bak_songs_counters avant 1er run, journal synchro_diffusion). Plus ancien : Phase 21.3 résolveur mapping/moteur rotation. B : hotfix whitelist SQL. C : hotfix cleanup orphelines (date_debut_execution)

import time
import datetime
from azura_flags import is_in_azuracast
import json
import shutil
import os
import subprocess
import pymysql
import gspread
import requests
import shlex
import unicodedata
import re
import logging
import ftplib
import traceback
from io import BytesIO
try:
    import paramiko  # Push SFTP des grilles (cible 'chantier' sur VPS OVH)
    PARAMIKO_DISPONIBLE = True
except ImportError:
    PARAMIKO_DISPONIBLE = False
from google.oauth2.service_account import Credentials
from pathlib import Path, PureWindowsPath
from datetime import datetime, timedelta

# Module import de masse (pipeline dédoublonnage intégré au worker)
# Doit être déployé dans le même dossier que ce worker.
try:
    from import_masse import executer_import_masse
    IMPORT_MASSE_MODULE_DISPONIBLE = True
except ImportError as _e_import:
    IMPORT_MASSE_MODULE_DISPONIBLE = False
    print(f"[WARN] Module import_masse.py introuvable ({_e_import}). Tâche IMPORT_MASSE désactivée.")

try:
    from azuracast_api import (
        AzuraCastAPI, AzuraCastAPIError,
        get_default_api, get_api_for_station, lister_stations_config,
        generer_m3u_pour_azuracast, get_api_for_azuracast2
    )
    AZURA_API_MODULE_DISPONIBLE = True
except ImportError:
    AZURA_API_MODULE_DISPONIBLE = False
    print("[WARN] Module azuracast_api.py introuvable. Tâches playlist désactivées.")

# Phase 21.3 — moteur Rotation éditoriale (résolveur mapping_radiodj_azura +
# preview/execute + régénération miroir après opération). Doit être déployé
# dans le même dossier que ce worker.
try:
    from rotation_azura import (
        MoteurRotation, ResolveurMapping, decomposer_flag,
        lire_config_rotation, journaliser_operation as _journaliser_rotation,
        demander_regen_miroir, demarrer_thread_miroir,
    )
    ROTATION_MODULE_DISPONIBLE = True
except ImportError as _e_rotation:
    ROTATION_MODULE_DISPONIBLE = False
    print(f"[WARN] Module rotation_azura.py introuvable ({_e_rotation}). "
          f"Tâches ROTATION_*/MAPPING_BOOTSTRAP désactivées.")

# T2 Synchro diffusion A — compteurs RadioDJ depuis l'historique AzuraCast
# (spec RESULTAT_SONDES_T1 §6, arbitrages D1/D3/D4-a validés le 22/11).
try:
    from synchro_diffusion import (
        SYNCHRO_VERSION,
        executer_synchro_diffusion as _synchro_executer_cycle,
        assurer_schema_synchro as _synchro_assurer_schema,
    )
    SYNCHRO_MODULE_DISPONIBLE = True
except ImportError as _e_synchro:
    SYNCHRO_MODULE_DISPONIBLE = False
    print(f"[WARN] Module synchro_diffusion.py introuvable ({_e_synchro}). "
          f"Tâche SYNCHRO_DIFFUSION désactivée.")

# Module multi-format pour le mode Pool de titres validés.
# Doit être déployé dans le même dossier que ce worker.
# Si absent, le mode Pool est désactivé mais le reste du worker continue de fonctionner.
try:
    from validation_pool_multiformat import (
        detecter_format as pool_detecter_format,
        extraire_titres_depuis_valeurs as pool_extraire_titres,
        extraire_titres_classeur_gspread as pool_extraire_classeur,
        PROFIL_VINCE, PROFIL_LAURENT, PROFIL_MARY,
    )
    POOL_MODULE_DISPONIBLE = True
except ImportError as _e_pool:
    POOL_MODULE_DISPONIBLE = False
    print(f"[WARN] Module validation_pool_multiformat.py introuvable ({_e_pool}). "
          f"Mode Pool désactivé. Déployez ce fichier dans le même dossier que worker_ubuntu.py.")

DB_CONFIG = {
    "host": "192.168.1.30",
    "port": 3306,
    "user": "airvs_user",
    "password": "idylle@SL2026!",
    "database": "airvs_dashboard",
    "charset": "utf8mb4"
}

# ── Cibles de publication de la grille éditoriale (SYNC_GRILLE_WEB) ─────
# La tâche ne transporte PLUS les identifiants FTP (ils étaient stockés en
# clair dans taches_planifiees) : elle ne porte que la clé 'target', résolue
# ici. Deux transports :
#   'sftp' → cible 'chantier' : VPS OVH 1 — RÉUTILISE le canal SSH déjà en
#            place depuis le worker (ubuntu@54.37.38.117, cf.
#            VPS_OVH1_SSH_HOST / flux piges) : aucun user, sshd_config,
#            authorized_keys ni chroot modifié côté VPS.
#   'ftps' → cible 'prod' : airvs.fr sur hébergement OVH mutualisé,
#            FTP-TLS explicite (port 21 + STARTTLS).
CIBLES_GRILLE_WEB = {
    "chantier": {
        "transport": "sftp",
        "host": "54.37.38.117",               # identique à VPS_OVH1_SSH_HOST (piges) :
                                              # hôte déjà connu du known_hosts du user worker
        "port": 22,
        "user": "ubuntu",                     # même utilisateur SSH que le canal piges existant
        "password": "",                       # auth par clé uniquement
        "key_file": "",                       # vide → paramiko essaie les clés par défaut du
                                              # user worker (~/.ssh/id_*), exactement comme les
                                              # appels ssh piges existants (aucune clé à créer)
        "remote_dir": "/var/www/testprod.comlelievre.com/airvs-test-grille",
                                              # chemin ABSOLU (pas de chroot) ; l'utilisateur SSH
                                              # doit avoir l'écriture (chown ubuntu:www-data côté VPS)
        "file_name": "grille.json",
    },
    # "prod": {                             # à décommenter pour airvs.fr
    #     "transport": "ftps",
    #     "host": "<hote_ftp_ovh>",
    #     "port": 21,
    #     "user": "<user_ftp>",
    #     "password": "<mdp_ftp>",
    #     "remote_dir": "/www",
    #     "file_name": "grille.json",
    # },
}

MOUNT_MAP = {
    "D:\\": "/mnt/projet_radio2",
    "E:\\": "/mnt/projet_radio3",
    "K:\\": "/mnt/projet_radio3",  # K53SC
    "M:\\": "/mnt/musique_172_go",
    "L:\\": "/mnt/musique_47_go",
    "N:\\": "/media/sebastien/musique_debian",
    "U:\\": "/mnt/stockage_160go/",
    "Y:\\": "/mnt/stockage_80go",
    "Z:\\": "/mnt/externe",
}
DOSSIERS_A_IGNORER = {"projet_radio"}

CONFIG_JSON = "config.json"
AZURA_SSHFS_ROOT = "/home/sebastien/music_azuracast6_7"
AZURA_SSH_HOST = "sebastien@azuracast.2026.airvs.fr"
AZURA_SSH_PORT = "2022"
CREDENTIALS_JSON = "credentials.json"
SHEETS_SCOPES = [
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/drive"
]
# Constantes historiques (station 7). Conservées comme fallback si config.json absent.
# NE PLUS UTILISER DIRECTEMENT — passer par _url_key_for_station(station_id).
AZURA_API_URL = "https://azuracast.2026.airvs.fr/api/station/7/files"
AZURA_API_KEY = "7be19245f5a0421a:2f674f95a015b917db69cb116c6a1809"
_DEFAULT_STATION_ID = 7

PURGE_RETENTION_JOURS = 14  # Valeur par défaut (surchargée par airvs_maintenance_config)


def _resoudre_station_id_tache(tache_id, parametres, contexte):
    """Hotfix 2026.11.21-C — résolution explicite et VERBEUSE de la station d'une tâche.

    La station doit être fournie par le dashboard (choix utilisateur volontaire).
    Si elle est absente/invalide, on retombe sur _DEFAULT_STATION_ID mais de façon
    TRACÉE : le fallback silencieux qui masquait les non-propagations de station
    (incident média 13650 du 20/11) est supprimé.
    """
    raw = parametres.get('station_id')
    if raw is None or raw == '':
        logger(tache_id, f"[ATTENTION] station_id absent des paramètres — fallback station {_DEFAULT_STATION_ID} utilisé ({contexte})")
        return _DEFAULT_STATION_ID
    try:
        return int(raw)
    except (ValueError, TypeError):
        logger(tache_id, f"[ATTENTION] station_id invalide ({raw!r}) — fallback station {_DEFAULT_STATION_ID} utilisé ({contexte})")
        return _DEFAULT_STATION_ID
INTERVALLE_PURGE_TERMINEES = 6 * 3600  # Purge auto des tâches terminées toutes les 6h

# ── Colonnes optionnelles de la table songs (RadioDJ) ──
# Les noms de colonnes varient selon la version de RadioDJ.
# Le worker les détecte au démarrage via INFORMATION_SCHEMA (comme le backend Flask)
# et les ajoute dynamiquement au SELECT du mode Sheets et Pool.
_COLONNES_OPTIONNELLES_CANDIDATS = {
    'sm_weight':  ['sm_weight', 'weight', 'song_weight', 'rotation_weight'],
    'sm_rating':  ['sm_rating', 'rating', 'song_rating'],
    'play_count': ['play_count', 'count_played', 'played_count'],
    'date_played':['date_played', 'last_played', 'date_last_played'],
    'date_added': ['date_added'],
}
_colonnes_optionnelles_cache = None  # peuplé au 1er appel


def _detecter_colonnes_optionnelles_worker():
    """Détecte les colonnes optionnelles de la table songs via INFORMATION_SCHEMA.
    Même logique que _detecter_colonnes_optionnelles() dans blueprints/azuracast.py,
    adaptée à pymysql.

    Retourne un dict {cle_logique: nom_sql_trouve_ou_None}.
    Résultat mis en cache pour toute la durée de vie du worker.
    """
    global _colonnes_optionnelles_cache
    if _colonnes_optionnelles_cache is not None:
        return _colonnes_optionnelles_cache

    resultat = {k: None for k in _COLONNES_OPTIONNELLES_CANDIDATS}
    try:
        db = pymysql.connect(**DB_CONFIG)
        cursor = db.cursor(pymysql.cursors.DictCursor)
        cursor.execute(
            "SELECT COLUMN_NAME FROM INFORMATION_SCHEMA.COLUMNS "
            "WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'songs'"
        )
        colonnes_reelles = {row['COLUMN_NAME'] for row in cursor.fetchall()}
        cursor.close()
        db.close()

        for cle_logique, candidats in _COLONNES_OPTIONNELLES_CANDIDATS.items():
            for c in candidats:
                if c in colonnes_reelles:
                    resultat[cle_logique] = c
                    break
    except Exception as e:
        print(f"[WARN] Détection colonnes optionnelles songs échouée : {e}")

    _colonnes_optionnelles_cache = resultat
    detectees = {k: v for k, v in resultat.items() if v}
    print(f"[COLONNES] Optionnelles détectées : {detectees}")
    return resultat


def _construire_select_optionnel_worker():
    """Construit les fragments SQL pour les colonnes optionnelles détectées.
    Retourne (select_parts: list[str], disponibles: dict).
    """
    cols = _detecter_colonnes_optionnelles_worker()
    select_parts = []
    for cle_logique, nom_sql in cols.items():
        if nom_sql:
            select_parts.append(f"s.{nom_sql} AS {cle_logique}")
    return select_parts, {k: v for k, v in cols.items() if v}

# ── Évolution 3 : Stats agrégées (audience) — VPS OVH 1 ──
# Le worker interroge en SSH le dashboard agrégateur (airvs-stats-aggregator)
# qui écoute en local sur 127.0.0.1:8050 sur le VPS OVH 1.
VPS_OVH1_SSH_HOST = "ubuntu@54.37.38.117"
VPS_OVH1_SSH_PORT = "22"

# ── Évolution 1 : Piges → Podcasts — VPS OVH 1 ──
# Dossier où pige.airvs.fr dépose les enregistrements horaires (MP3).
PIGES_BASE_PATH = "/var/www/pige"

# Cache des instances AzuraCastAPI par station_id (une instance par station)
_azura_api_instances = {}


def _charger_azura_config_worker():
    """Lit la section 'azuracast' de config.json (côté worker).
    Retourne {} si absent/corrompu."""
    try:
        if not os.path.exists(CONFIG_JSON):
            return {}
        with open(CONFIG_JSON, 'r', encoding='utf-8') as f:
            config = json.load(f)
        azura = config.get("azuracast") if isinstance(config, dict) else None
        return azura if isinstance(azura, dict) else {}
    except (json.JSONDecodeError, OSError) as e:
        print(f"[CONFIG] Erreur lecture {CONFIG_JSON} : {e}")
        return {}


def _url_key_for_station(station_id):
    """Construit l'URL de l'endpoint /files et récupère la clé API pour la station donnée.
    Lit config.json pour base_url et api_key (communs à toutes les stations d'une installation).
    Fallback sur les constantes AZURA_API_URL / AZURA_API_KEY si config absent.

    Returns:
        (api_url, api_key) — api_url format: 'https://azuracast.../api/station/{id}/files'
    """
    azura = _charger_azura_config_worker()
    base_url = azura.get("base_url", "https://azuracast.2026.airvs.fr")
    api_key = azura.get("api_key", AZURA_API_KEY)
    # base_url dans config.json ne contient PAS /api (on l'ajoute)
    if not base_url.endswith("/api"):
        base_url = base_url.rstrip("/") + "/api"
    api_url = f"{base_url}/station/{int(station_id)}/files"
    return api_url, api_key


def get_azura_api(station_id=None):
    """Retourne une instance AzuraCastAPI pour la station demandée.

    Args:
        station_id: ID de la station (ex: 6 ou 7). Si None, utilise la station par défaut
                    (première de config.json, ou 7 en fallback).

    Returns:
        AzuraCastAPI instance, ou None si le module azuracast_api n'est pas disponible.
    """
    if not AZURA_API_MODULE_DISPONIBLE:
        return None
    if station_id is None:
        station_id = _DEFAULT_STATION_ID
    else:
        station_id = int(station_id)
    # Cache par station_id
    if station_id not in _azura_api_instances:
        _azura_api_instances[station_id] = get_api_for_station(station_id)
    return _azura_api_instances[station_id]

def purger_anciennes_taches():
    """Supprime les tâches terminées/erronées/annulées de plus de N jours.
    
    Lit la rétention depuis airvs_maintenance_config (table créée au démarrage).
    Si la purge auto est désactivée (purge_auto_active=0), ne fait rien.
    Si la table n'existe pas, fallback sur PURGE_RETENTION_JOURS.
    """
    try:
        db = pymysql.connect(**DB_CONFIG)
        cursor = db.cursor()
        
        # Lire la config (rétention + activation)
        retention_jours = PURGE_RETENTION_JOURS
        purge_active = True
        try:
            cursor.execute(
                "SELECT purge_retention_jours, purge_auto_active "
                "FROM airvs_maintenance_config WHERE id = 1"
            )
            row = cursor.fetchone()
            if row:
                retention_jours = int(row[0]) if row[0] else PURGE_RETENTION_JOURS
                purge_active = bool(row[1])
        except Exception:
            # Table inexistante ou erreur → fallback config codée en dur
            pass
        
        if not purge_active:
            cursor.close()
            db.close()
            return  # Purge auto désactivée depuis le dashboard
        
        seuil = datetime.now() - timedelta(days=retention_jours)
        # Purger les 3 statuts "finis" : termine / erreur / annule
        # 2026.09.30 — gère aussi les tâches "zombies" avec date_fin = NULL
        # (worker bloqué puis tâche reset manuellement) en fallback sur date_creation
        cursor.execute(
            "DELETE FROM taches_planifiees "
            "WHERE statut IN ('termine', 'erreur', 'annule') "
            "AND ("
            "    date_fin < %s "
            "    OR (date_fin IS NULL AND date_creation < %s)"
            ")",
            (seuil, seuil)
        )
        nb_supprimees = cursor.rowcount
        if nb_supprimees > 0:
            db.commit()
            print(f"[PURGE AUTO] {nb_supprimees} tâche(s) supprimée(s) "
                  f"(rétention={retention_jours} jours).")
        cursor.close()
        db.close()
    except Exception as e:
        print(f"[PURGE AUTO] Erreur : {e}")


def windows_vers_linux(chemin_windows: str) -> Path:
    p = PureWindowsPath(chemin_windows)
    lecteur = p.drive + "\\"
    if lecteur not in MOUNT_MAP:
        raise ValueError(f"Lecteur inconnu '{lecteur}'")
    mount = MOUNT_MAP[lecteur]
    parties_sans_lecteur = p.parts[1:]
    if parties_sans_lecteur and parties_sans_lecteur[0] in DOSSIERS_A_IGNORER:
        parties_sans_lecteur = parties_sans_lecteur[1:]
    return Path(mount).joinpath(*parties_sans_lecteur)


def resoudre_chemin_insensible(src_path: Path) -> Path:
    """
    Résout un chemin en ignorant la casse sur Linux.
    Si le chemin exact n'existe pas, tente une résolution composant par composant
    en ignorant la casse (utile pour les extensions .MP3 vs .mp3, etc.).
    Retourne le chemin résolu ou le chemin original si aucune correspondance n'est trouvée.
    """
    if src_path.exists():
        return src_path

    # Résolution composant par composant en ignorant la casse
    current = src_path.anchor  # ex: '/'
    for part in src_path.relative_to(src_path.anchor).parts:
        candidate = Path(current) / part
        if candidate.exists():
            current = str(candidate)
            continue
        # Chercher une correspondance insensible à la casse dans le répertoire parent
        parent = Path(current)
        if not parent.is_dir():
            return src_path  # On ne peut pas aller plus loin
        part_lower = part.lower()
        found = False
        try:
            for entry in os.scandir(parent):
                if entry.name.lower() == part_lower:
                    current = str(Path(current) / entry.name)
                    found = True
                    break
        except OSError:
            return src_path
        if not found:
            return src_path  # Aucune correspondance

    resolved = Path(current)
    if resolved.exists():
        return resolved
    return src_path


def logger(tache_id, message, raw_append=False):
    """Ajoute une ligne au log_resultat de la tâche.

    Par défaut (raw_append=False) :
      - Tronque le message à MAX_LOG_APPEND (50 Ko) par appel
      - Plafonne le total log_resultat à MAX_LOG_TOTAL (100 Ko) en gardant
        la fin (messages les plus récents) via RIGHT(). Cela évite qu'une
        tâche bavarde (ex: SYNC_PLAYLISTS_CACHE qui logge 18 Ko/exécution)
        ne fasse grossir taches_planifiees indéfiniment.

    Si raw_append=True :
      - Écrit le message tel quel (sans troncature ni plafond RIGHT)
      - Utilisé pour les payloads JSON concaténés et parsés par le frontend
        (ne PAS appliquer RIGHT() sinon le JSON devient invalide).
    """
    try:
        if not raw_append:
            # Tronquer le message pour éviter Data too long (colonne TEXT ~65 Ko,
            # on se garde une marge de 50 Ko pour le CONCAT accumulé)
            MAX_LOG_APPEND = 50000  # 50 Ko par appel
            if len(message) > MAX_LOG_APPEND:
                message = message[:MAX_LOG_APPEND] + '\n... [TRONQUÉ]'

        db = pymysql.connect(**DB_CONFIG)
        cursor = db.cursor()

        if raw_append:
            # Mode JSON : pas de plafond (préserve l'intégrité du JSON parsé)
            query = ("UPDATE taches_planifiees "
                     "SET log_resultat = CONCAT(IFNULL(log_resultat, ''), %s) "
                     "WHERE id = %s")
        else:
            # Mode logs classiques : plafond RIGHT(..., 100000) garde la fin
            MAX_LOG_TOTAL = 100000  # 100 Ko max par tâche (vs ~5 MB théorique avant)
            query = (f"UPDATE taches_planifiees "
                     f"SET log_resultat = RIGHT("
                     f"CONCAT(IFNULL(log_resultat, ''), %s), {MAX_LOG_TOTAL}"
                     f") WHERE id = %s")

        cursor.execute(query, (message + "\n", tache_id))
        db.commit()
        cursor.close()
        db.close()
    except pymysql.Error.OperationalError as e:
        # Lock wait timeout ou connexion perdue → ne pas retry pour éviter la cascade
        print(f"Erreur logger (SQL {e[0]}): {e}")
    except Exception as e:
        print(f"Erreur logger: {e}")


def creer_arborescence_sftp(chemin_relatif):
    """Crée chaque niveau de dossier via SFTP (un appel par niveau, ignore les existants)."""
    parties = [p for p in chemin_relatif.split('/') if p]
    courant = ""
    for partie in parties:
        courant = courant + "/" + partie if courant else partie
        cmd = [
            "sftp", "-b", "-", "-P", AZURA_SSH_PORT,
            "-o", "BatchMode=yes", AZURA_SSH_HOST
        ]
        subprocess.run(
            cmd, input=f"mkdir {shlex.quote(courant)}\n",
            capture_output=True, text=True, timeout=15
        )
        # Le mkdir peut échouer si le dossier existe déjà — on ignore


def copier_vers_azuracast_sftp(fichier_source, chemin_distant_complet):
    """Envoie un fichier vers AzuraCast via SFTP (chemin relatif depuis la racine SFTPGo)."""
    try:
        chemin_distant_complet = chemin_distant_complet.replace('\\', '/')

        if not chemin_distant_complet.startswith(AZURA_SSHFS_ROOT):
            return False, "Le chemin ne pointe pas vers AzuraCast."

        # SFTPGo : la racine virtuelle SFTP = AZURA_SSHFS_ROOT
        # On supprime ce préfixe pour obtenir un chemin relatif
        chemin_relatif = chemin_distant_complet[len(AZURA_SSHFS_ROOT):].lstrip('/')

        commandes_sftp = (
            f"put {shlex.quote(str(fichier_source))} "
            f"{shlex.quote(chemin_relatif)}\n"
        )

        cmd_sftp = [
            "sftp", "-b", "-", "-P", AZURA_SSH_PORT,
            "-o", "BatchMode=yes", AZURA_SSH_HOST
        ]

        resultat = subprocess.run(
            cmd_sftp, input=commandes_sftp,
            capture_output=True, text=True, timeout=120
        )

        if resultat.returncode != 0:
            erreur = resultat.stderr.strip() if resultat.stderr else "Erreur inconnue SFTP"
            return False, erreur

        return True, "SFTP OK"

    except Exception as e:
        return False, str(e)


def resoudre_sheets_id(alias_ou_id: str) -> str:
    try:
        if os.path.exists(CONFIG_JSON):
            with open(CONFIG_JSON, "r", encoding="utf-8") as f:
                config = json.load(f)
            if alias_ou_id in config.get("sheets", {}):
                return config["sheets"][alias_ou_id]
    except Exception as e:
        print(f"Attention : Erreur de lecture du config.json -> {e}")
    return alias_ou_id


def obtenir_titres_deja_azuracast(station_id=None):
    """Interroge l'API AzuraCast pour avoir un Set de tous les 'artiste - titre' présents
    sur la station donnée.

    Args:
        station_id: ID de la station (ex: 6 ou 7). Si None, utilise la station par défaut (7).
    """
    if station_id is None:
        station_id = _DEFAULT_STATION_ID
    try:
        api_url, api_key = _url_key_for_station(station_id)
        headers = {"Authorization": f"Bearer {api_key}"}
        params = {"limit": 10000}
        reponse = requests.get(api_url, headers=headers, params=params, timeout=60)

        if reponse.status_code != 200:
            return set()

        data = reponse.json()
        rows = data if isinstance(data, list) else data.get("rows", [])

        titres_existants = set()
        for morceau in rows:
            artist = str(morceau.get("artist", "") or "").strip()
            title = str(morceau.get("title", "") or "").strip()
            if artist and title:
                chaine_complete = f"{artist} - {title}"
                titres_existants.add(normaliser_pour_recherche(chaine_complete))
        return titres_existants
    except Exception:
        return set()


def normaliser_pour_recherche(texte):
    """
    Normalise un texte pour comparaison floue :
    - minuscules, sans accents
    - remplace & et + par des espaces
    - remplace les mots de liaison 'et', 'and', 'x' par des espaces
      (harmonise 'Angus & Julia Stone' ≈ 'Angus et Julia Stone' ≈ 'Angus + Julia Stone')
    - supprime ponctuation et caractères spéciaux
    - collapse les espaces multiples
    """
    if not texte:
        return ""
    texte = str(texte).strip().lower()
    # Suppression des accents (NFD + strip combining marks)
    texte = ''.join(
        c for c in unicodedata.normalize('NFD', texte)
        if unicodedata.category(c) != 'Mn'
    )
    # Remplacement des caractères spéciaux par des espaces
    for caractere in "()[]&'+-":
        texte = texte.replace(caractere, " ")
    # Harmonisation des mots de liaison (et/and/x → espace)
    # On utilise des limites de mots pour ne pas modifier l'intérieur d'un mot
    texte = re.sub(r'\b(?:et|and|x)\b', ' ', texte, flags=re.IGNORECASE)
    # Collapse espaces
    return re.sub(r'\s+', ' ', texte).strip()


def _normaliser_manquant(texte):
    """Normalisation legere pour dedup airvs_manquants.
    Strip, collapse espaces, NFC unicode. Conserve la casse et les
    accents pour l'affichage, mais assure la coherence pour l'unique index.
    """
    if not texte:
        return ''
    texte = str(texte).strip()
    texte = unicodedata.normalize('NFC', texte)
    texte = re.sub(r'\s+', ' ', texte)
    return texte


def extraire_principal(texte):
    """
    Extrait la partie principale d'un nom d'artiste ou de titre :
    - "Towa Bird feat. Kathleen Hanna" → "Towa Bird"
    - "All Gone (feat. Kathleen Hanna)" → "All Gone"
    - "Abba" → "Abba"
    Conserve les parenthèses non-feat (cover, remix, radio edit...)
    """
    if not texte:
        return texte
    # Retirer le contenu entre parenthèses s'il contient feat/ft
    texte = re.sub(r'\s*\([^)]*(?:feat\.?|ft\.?|featuring)[^)]*\)\s*', ' ', texte, flags=re.IGNORECASE).strip()
    # Couper avant feat./ft./featuring en fin de chaîne
    texte = re.split(r'\s+(?:feat\.?|ft\.?|featuring)\s+', texte, flags=re.IGNORECASE)[0].strip()
    return texte


def extraire_nu(texte):
    """
    Extrait le noyau nu d'un artiste ou titre : supprime TOUT contenu
    entre parenthèses ET les feat./ft./featuring.
    Plus agressif qu'extraire_principal, utilisé quand la correspondance
    échoue avec les parenthèses conservées.

    Exemples :
    - "Trio SR9 feat. Camille"             → "Trio SR9"
    - "Happy (cover Pharrell Williams)"    → "Happy"
    - "Happy (ft Camille)"                 → "Happy"
    - "All Gone (feat. Kathleen Hanna)"    → "All Gone"
    - "Song Title (Radio Edit)"            → "Song Title"
    - "Towa Bird feat. Kathleen Hanna"     → "Towa Bird"
    """
    if not texte:
        return texte
    # Retirer TOUT le contenu entre parenthèses
    texte = re.sub(r'\s*\([^)]*\)\s*', ' ', texte).strip()
    # Couper avant feat./ft./featuring
    texte = re.split(r'\s+(?:feat\.?|ft\.?|featuring)\s+', texte, flags=re.IGNORECASE)[0].strip()
    return texte


# ── PRÉ-REMPLISSAGE STRUCTURAL ──
def executer_prefill_sheets(tache_id, parametres):
    sheets_alias_ou_id = parametres.get('sheets_id', '')
    onglet = parametres.get('onglet', '')
    semaine = parametres.get('semaine', '')
    cat_id = parametres.get('category_id')
    subcat_id = parametres.get('subcategory_id')

    logger(tache_id, f"☁ DÉBUT PRÉ-REMPLISSAGE (Onglet: {onglet}, Cat: {cat_id}, Sous-Cat: {subcat_id})")

    # ── Auto-migration : s'assurer que log_resultat est MEDIUMTEXT (16 Mo)
    #    Le type TEXT (65 Ko) est insuffisant pour les Sheets volumineux :
    #    le JSON payload + les logs intermédiaires dépassent la limite,
    #    ce qui fait échouer silencieusement l'écriture des marqueurs JSON.
    try:
        _mig_db = pymysql.connect(**DB_CONFIG)
        _mig_cur = _mig_db.cursor()
        _mig_cur.execute(
            "SELECT DATA_TYPE FROM INFORMATION_SCHEMA.COLUMNS "
            "WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'taches_planifiees' "
            "AND COLUMN_NAME = 'log_resultat'")
        _row = _mig_cur.fetchone()
        if _row and _row[0].upper() != 'MEDIUMTEXT':
            _mig_cur.execute("ALTER TABLE taches_planifiees MODIFY COLUMN log_resultat MEDIUMTEXT")
            logger(tache_id, "📊 log_resultat migré TEXT → MEDIUMTEXT")
        elif not _row:
            logger(tache_id, "⚠ Colonne log_resultat introuvable")
        _mig_db.commit()
        _mig_cur.close()
        _mig_db.close()
        logger(tache_id, "📊 Colonne log_resultat vérifiée (MEDIUMTEXT)")
    except Exception as _mig_e:
        logger(tache_id, f"⚠ Migration colonne échouée (non bloquant) : {_mig_e}")

    try:
        sheets_id = resoudre_sheets_id(sheets_alias_ou_id)
        creds = Credentials.from_service_account_file(CREDENTIALS_JSON, scopes=SHEETS_SCOPES)
        client = gspread.authorize(creds)
        feuille = client.open_by_key(sheets_id).worksheet(onglet)
        lignes = feuille.get_all_records()
    except Exception as e:
        logger(tache_id, f"ERREUR FATALE Connexion Google Sheets : {e}")
        return

    # Diagnostic : afficher les en-têtes détectés
    try:
        _diagnostic_and_search(tache_id, parametres, lignes, onglet, semaine,
                                    cat_id, subcat_id)
    except Exception as _main_exc:
        # ── Filet de sécurité ultime ──
        # Logger l'exception complète, avec fallback si logger() est cassé.
        _tb = traceback.format_exc()
        _err_msg = f"!!! EXCEPTION dans prefill:\n{_tb}"
        print(f"[Tâche {tache_id}] {_err_msg}")
        try:
            logger(tache_id, _err_msg)
        except Exception:
            # logger() elle-même échoue → écriture directe dans la BDD
            try:
                _fb_db = pymysql.connect(**DB_CONFIG)
                _fb_cur = _fb_db.cursor()
                _fb_cur.execute(
                    "UPDATE taches_planifiees SET log_resultat = CONCAT(IFNULL(log_resultat,''), %s) WHERE id = %s",
                    ("\n" + _err_msg + "\n", tache_id))
                _fb_db.commit()
                _fb_cur.close()
                _fb_db.close()
            except Exception as _fb_e:
                print(f"[Tâche {tache_id}] Impossible d'écrire l'erreur dans le log: {_fb_e}")
        raise  # Propager pour que le caller marque la tâche 'erreur'


def _diagnostic_and_search(tache_id, parametres, lignes, onglet, semaine,
                             cat_id, subcat_id):
    """Partie diagnostic + recherche de executer_prefill_sheets.
    Extraite pour pouvoir envelopper dans un try/except avec traceback complet."""
    if lignes:
        colonnes = list(lignes[0].keys())
        logger(tache_id, f"📋 Colonnes détectées dans le Sheet ({len(colonnes)} colonnes) : {colonnes}")
        # Aperçu concis de la 1ère ligne (sans le dict complet pour limiter le log)
        _premier = lignes[0]
        _art_preview = str(_premier.get('ARTISTE', '') or _premier.get('ARTISTE ', '') or '')[:50]
        _tit_preview = str(_premier.get('TITRE 1', '') or _premier.get('TITRE 1 ', '') or '')[:50]
        logger(tache_id, f"📋 Aperçu ligne 1 : ARTISTE='{_art_preview}', TITRE='{_tit_preview}'")
        # Vérifier la présence des colonnes attendues
        colonnes_attendues = ["SEMAINE", "ARTISTE", "TITRE 1", "TITRE 2"]
        manquantes = [c for c in colonnes_attendues if c not in colonnes and c + " " not in colonnes]
        if manquantes:
            logger(tache_id, f"⚠ Colonnes attendues mais non trouvées : {manquantes}")
            # Suggestions : chercher des colonnes proches
            for col_attendue in manquantes:
                suggestions = [c for c in colonnes if col_attendue.replace(" ", "").upper() in c.replace(" ", "").upper() or c.replace(" ", "").upper() in col_attendue.replace(" ", "").upper()]
                if suggestions:
                    logger(tache_id, f"  → Colonnes proches trouvées pour '{col_attendue}' : {suggestions}")
        logger(tache_id, f"📋 {len(lignes)} ligne(s) de données dans l'onglet '{onglet}'")
    else:
        logger(tache_id, "⚠ Aucune ligne de données trouvée dans l'onglet (Sheet vide ou sans en-têtes)")
        return

    recherches = []
    lignes_filtrees_semaine = 0
    lignes_sans_artiste = 0
    lignes_sans_titre = 0
    for ligne in lignes:
        semaine_brute = str(
            ligne.get("SEMAINE") or ligne.get("SEMAINE ") or ""
        ).strip().replace(".0", "")
        if semaine and semaine_brute != semaine.strip():
            lignes_filtrees_semaine += 1
            continue
        artist = str(ligne.get("ARTISTE", "")).strip()
        titre1 = str(ligne.get("TITRE 1", "")).strip()
        titre2 = str(ligne.get("TITRE 2", "")).strip()
        if not artist:
            lignes_sans_artiste += 1
            continue
        if not titre1 and not titre2:
            lignes_sans_titre += 1
            continue
        # ── Évolution 1a : extraire ANNÉE et ALBUM (informationnels uniquement,
        #    non utilisés dans la comparaison SQL). Tolérant sur les variations
        #    de casse/espaces des en-têtes ("ANNÉE" / "ANNEE" / "Année").
        annee_raw = ""
        for k in ligne.keys():
            if k and k.strip().upper() in ("ANNÉE", "ANNEE", "YEAR"):
                annee_raw = str(ligne.get(k, "") or "").strip()
                break
        # Convertir ".0" en entier si numérique (Google Sheets remonte parfois 1985.0)
        try:
            if annee_raw:
                annee_int = int(float(annee_raw))
                annee_raw = str(annee_int)
        except (ValueError, TypeError):
            pass  # Garder la valeur brute si non numérique

        album_raw = ""
        for k in ligne.keys():
            if k and k.strip().upper() in ("ALBUM", "ALBUMS"):
                album_raw = str(ligne.get(k, "") or "").strip()
                break

        if artist and titre1:
            recherches.append((artist, titre1, annee_raw, album_raw))
        if artist and titre2:
            recherches.append((artist, titre2, annee_raw, album_raw))

    # Résumé du diagnostic
    logger(tache_id, f"📋 Diagnostic parsing : {len(recherches)} titre(s) extrait(s) sur {len(lignes)} ligne(s)")
    if lignes_filtrees_semaine > 0:
        logger(tache_id, f"   → {lignes_filtrees_semaine} ligne(s) ignorée(s) par filtre SEMAINE='{semaine}'")
    if lignes_sans_artiste > 0:
        logger(tache_id, f"   → {lignes_sans_artiste} ligne(s) sans ARTISTE")
    if lignes_sans_titre > 0:
        logger(tache_id, f"   → {lignes_sans_titre} ligne(s) sans TITRE 1 ni TITRE 2")

    logger(tache_id, f"{len(recherches)} titre(s) trouvés dans le Sheet. Requête structurelle SQL en cours...")

    db = pymysql.connect(**DB_CONFIG)
    cursor = db.cursor(pymysql.cursors.DictCursor)

    # ── Colonnes optionnelles DB (détection dynamique) ──
    opt_select_parts = []
    opt_disponibles = {}
    opt_select_str = ""
    try:
        opt_select_parts, opt_disponibles = _construire_select_optionnel_worker()
        opt_select_str = (", " + ", ".join(opt_select_parts)) if opt_select_parts else ""
        if opt_disponibles:
            logger(tache_id, f"📊 Colonnes optionnelles DB détectées : {opt_disponibles}")
    except Exception as e:
        logger(tache_id, f"⚠ Détection colonnes optionnelles échouée (non bloquant) : {e}")

    resultats_trouves = []
    non_trouves = []
    inversions_detectees = []  # Suivi des inversions artiste/titre pour le récapitulatif
    _total_recherches = len(recherches)
    _progress_step = max(1, _total_recherches // 10)  # Progression tous les 10%

    for _idx, (artist, title, sheet_annee, sheet_album) in enumerate(recherches):
        # Indicateur de progression tous les 10%
        if _progress_step > 0 and (_idx + 1) % _progress_step == 0:
            logger(tache_id, f"  ⏳ Progression : {_idx + 1}/{_total_recherches} ({100 * (_idx + 1) // _total_recherches}%)")
        sql_conditions = ["s.song_type = 0"]
        sql_params = []

        if subcat_id:
            sql_conditions.append("s.id_subcat = %s")
            sql_params.append(subcat_id)
        elif cat_id:
            sql_conditions.append("s.id_subcat IN (SELECT ID FROM subcategory WHERE parentid = %s)")
            sql_params.append(cat_id)

        base_query = f"""
            SELECT s.ID, s.path, s.artist, s.title, s.year, s.duration, s.comments{opt_select_str}
            FROM songs s
            WHERE {' AND '.join(sql_conditions)}
        """

        resultat = None
        methode = ""

        # ── Passe 1 : Recherche stricte (LIKE exact sur artiste et titre complets) ──
        query1 = base_query + " AND s.artist LIKE %s AND s.title LIKE %s LIMIT 1"
        params1 = sql_params + [f"%{artist}%", f"%{title}%"]
        cursor.execute(query1, tuple(params1))
        resultat = cursor.fetchone()
        if resultat:
            methode = "strict"

        # ── Passe 2 : Recherche avec artiste/titre principal (sans feat.) ──
        if not resultat:
            artist_principal = extraire_principal(artist)
            title_principal = extraire_principal(title)
            if artist_principal != artist or title_principal != title:
                query2 = base_query + " AND s.artist LIKE %s AND s.title LIKE %s LIMIT 1"
                params2 = sql_params + [f"%{artist_principal}%", f"%{title_principal}%"]
                cursor.execute(query2, tuple(params2))
                resultat = cursor.fetchone()
                if resultat:
                    methode = f"principal (artiste='{artist_principal}', titre='{title_principal}')"

        # ── Passe 2b : Recherche « nu » (sans feat. ni aucune parenthèse) ──
        # Gère les cas où le contenu entre parenthèses diffère totalement
        # entre le Sheet et RadioDJ : ex (cover X) vs (ft Y)
        if not resultat:
            artist_nu = extraire_nu(artist)
            title_nu = extraire_nu(title)
            if (artist_nu != extraire_principal(artist) or title_nu != extraire_principal(title)):
                if artist_nu and title_nu:
                    query2b = base_query + " AND s.artist LIKE %s AND s.title LIKE %s LIMIT 1"
                    params2b = sql_params + [f"%{artist_nu}%", f"%{title_nu}%"]
                    cursor.execute(query2b, tuple(params2b))
                    resultat = cursor.fetchone()
                    if resultat:
                        methode = f"nu (artiste='{artist_nu}', titre='{title_nu}')"

        # ── Passe 3 : Recherche normalisée (sans accents, minuscules, et/and/&, caractères spéciaux) ──
        if not resultat:
            artist_norm = normaliser_pour_recherche(artist)
            title_norm = normaliser_pour_recherche(title)
            artist_principal_norm = normaliser_pour_recherche(extraire_principal(artist))
            title_principal_norm = normaliser_pour_recherche(extraire_principal(title))
            artist_nu_norm = normaliser_pour_recherche(extraire_nu(artist))
            title_nu_norm = normaliser_pour_recherche(extraire_nu(title))
            query3 = base_query + " AND LOWER(s.artist) LIKE %s AND LOWER(s.title) LIKE %s LIMIT 1"
            # Essayer par ordre de spécificité décroissante : nu normalisé → principal normalisé → complet normalisé
            for a_search, t_search in [(artist_nu_norm, title_nu_norm), (artist_principal_norm, title_principal_norm), (artist_norm, title_norm)]:
                if a_search and t_search:
                    params3 = sql_params + [f"%{a_search}%", f"%{t_search}%"]
                    cursor.execute(query3, tuple(params3))
                    resultat = cursor.fetchone()
                    if resultat:
                        methode = f"normalisé (artiste='{a_search}', titre='{t_search}')"
                        break

        # ── Passe 4 : Recherche par mots-clés extraits (mots significatifs de l'artiste + titre) ──
        # Gère les cas résiduels où la normalisation ne suffit pas,
        # ex: différences d'ordre des mots, variantes orthographiques multiples
        if not resultat:
            artist_mots = set(m for m in normaliser_pour_recherche(extraire_nu(artist)).split() if len(m) >= 3)
            title_mots = set(m for m in normaliser_pour_recherche(extraire_nu(title)).split() if len(m) >= 3)
            # Il faut au moins 2 mots significatifs au total pour éviter les faux positifs
            if len(artist_mots) + len(title_mots) >= 2:
                # On cherche avec le mot le plus discriminant (le plus long) de l'artiste et du titre
                artist_best = max(artist_mots, key=len) if artist_mots else ""
                title_best = max(title_mots, key=len) if title_mots else ""
                if artist_best and title_best:
                    query4 = base_query + " AND LOWER(s.artist) LIKE %s AND LOWER(s.title) LIKE %s LIMIT 5"
                    params4 = sql_params + [f"%{artist_best}%", f"%{title_best}%"]
                    cursor.execute(query4, tuple(params4))
                    candidats = cursor.fetchall()
                    # Parmi les candidats, chercher celui qui a le plus de mots en commun
                    if candidats:
                        meilleur_score = 0
                        meilleur_resultat = None
                        for cand in candidats:
                            cand_artiste_mots = set(m for m in normaliser_pour_recherche(extraire_nu(cand['artist'])).split() if len(m) >= 3)
                            cand_titre_mots = set(m for m in normaliser_pour_recherche(extraire_nu(cand['title'])).split() if len(m) >= 3)
                            score = len(artist_mots & cand_artiste_mots) + len(title_mots & cand_titre_mots)
                            if score > meilleur_score and score >= 2:
                                meilleur_score = score
                                meilleur_resultat = cand
                        if meilleur_resultat:
                            resultat = meilleur_resultat
                            methode = f"mots-cles (artiste='{artist_best}', titre='{title_best}', score={meilleur_score})"

        # ── Passe 5 : Inversion artiste/titre ──
        # Gère les cas où les colonnes ARTISTE et TITRE sont interverties dans le Sheet.
        # Exemple : Sheet = ARTISTE:"Une Femme avec une Femme", TITRE:"Mecano"
        #           RadioDJ = artist:"Mecano", title:"Une Femme avec une Femme"
        if not resultat:
            artist_inv = title    # Le "titre" du Sheet devient l'artiste cherché
            title_inv = artist    # L'"artiste" du Sheet devient le titre cherché
            # On rejoue les passes 1 à 3 avec les valeurs inversées
            # Passe 5a : Stricte inversée
            query5a = base_query + " AND s.artist LIKE %s AND s.title LIKE %s LIMIT 1"
            params5a = sql_params + [f"%{artist_inv}%", f"%{title_inv}%"]
            cursor.execute(query5a, tuple(params5a))
            resultat = cursor.fetchone()
            if resultat:
                methode = f"inversé-strict (artiste='{artist_inv}', titre='{title_inv}')"
            else:
                # Passe 5b : Principal inversé
                artist_inv_principal = extraire_principal(artist_inv)
                title_inv_principal = extraire_principal(title_inv)
                if artist_inv_principal != artist_inv or title_inv_principal != title_inv:
                    query5b = base_query + " AND s.artist LIKE %s AND s.title LIKE %s LIMIT 1"
                    params5b = sql_params + [f"%{artist_inv_principal}%", f"%{title_inv_principal}%"]
                    cursor.execute(query5b, tuple(params5b))
                    resultat = cursor.fetchone()
                    if resultat:
                        methode = f"inversé-principal (artiste='{artist_inv_principal}', titre='{title_inv_principal}')"
            if not resultat:
                # Passe 5c : Normalisé inversé
                artist_inv_norm = normaliser_pour_recherche(artist_inv)
                title_inv_norm = normaliser_pour_recherche(title_inv)
                artist_inv_nu_norm = normaliser_pour_recherche(extraire_nu(artist_inv))
                title_inv_nu_norm = normaliser_pour_recherche(extraire_nu(title_inv))
                query5c = base_query + " AND LOWER(s.artist) LIKE %s AND LOWER(s.title) LIKE %s LIMIT 1"
                for a_search, t_search in [(artist_inv_nu_norm, title_inv_nu_norm), (artist_inv_norm, title_inv_norm)]:
                    if a_search and t_search:
                        params5c = sql_params + [f"%{a_search}%", f"%{t_search}%"]
                        cursor.execute(query5c, tuple(params5c))
                        resultat = cursor.fetchone()
                        if resultat:
                            methode = f"inversé-normalisé (artiste='{a_search}', titre='{t_search}')"
                            break
            if resultat:
                inversions_detectees.append({
                    'sheet_artiste': artist,
                    'sheet_titre': title,
                    'db_artiste': resultat['artist'],
                    'db_titre': resultat['title']
                })
                logger(tache_id, f"  ⚠ INVERSION artiste/titre détectée : Sheet='{artist} - {title}' → DB='{resultat['artist']} - {resultat['title']}'")

        if resultat:
            # ── Évolution 1a : attacher les métadonnées Sheet (ANNÉE, ALBUM)
            #    au résultat DB, pour affichage informatif côté frontend.
            #    Ces valeurs ne sont PAS utilisées pour la comparaison SQL.
            resultat['_sheet_annee'] = sheet_annee
            resultat['_sheet_album'] = sheet_album
            resultats_trouves.append(resultat)
            if methode != "strict":
                # Log concis : méthode tronquée + artiste/titre (max 80 car. total)
                _meth_court = methode.split('(')[0][:30]
                logger(tache_id, f"  🔍 {_meth_court} : {resultat['artist'][:35]} - {resultat['title'][:35]}")
        else:
            # ── Évolution 1c : formater les manquants en dicts (et non plus
            #    en chaînes "artiste - titre") pour pouvoir afficher ANNÉE/ALBUM
            #    et copier au format "artiste titre" (sans séparateur).
            non_trouves.append({
                'artist': artist,
                'title': title,
                'annee': sheet_annee,
                'album': sheet_album,
                'display': f"{artist} {title}".strip()
            })

    cursor.close()
    db.close()

    logger(tache_id, f"Analyse terminée : {len(resultats_trouves)} trouvés, {len(non_trouves)} manquants.")

    # ── Récapitulatif des inversions artiste/titre détectées ──
    if inversions_detectees:
        logger(tache_id, f"━━━ RÉCAPITULATIF INVERSIONS ARTISTE/TITRE ({len(inversions_detectees)} détectée(s)) ━━━")
        logger(tache_id, "  Ces lignes du Sheet ont les colonnes ARTISTE et TITRE 1 interverties.")
        logger(tache_id, "  Pensez à les corriger dans le Google Sheet :")
        for inv in inversions_detectees:
            logger(tache_id, f"  • Sheet : ARTISTE='{inv['sheet_artiste']}' / TITRE='{inv['sheet_titre']}'")
            logger(tache_id, f"    → DB  : artist='{inv['db_artiste']}' / title='{inv['db_titre']}'")
        logger(tache_id, "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━")

    json_payload = json.dumps({"found": resultats_trouves, "not_found": non_trouves}, ensure_ascii=False, default=str)
    # Marqueurs sur des lignes séparées.
    # Le JSON est écrit sans troncature (raw_append=True) car parsé par le frontend.
    # Filet de sécurité : vérifier que les marqueurs ont bien été écrits.
    logger(tache_id, "===PREFILL_JSON_START===")
    logger(tache_id, json_payload, raw_append=True)
    logger(tache_id, "===PREFILL_JSON_END===")

    # ── Vérification post-écriture des marqueurs JSON ──
    try:
        _verif_db = pymysql.connect(**DB_CONFIG)
        _verif_cur = _verif_db.cursor()
        _verif_cur.execute(
            "SELECT log_resultat FROM taches_planifiees WHERE id = %s", (tache_id,))
        _verif_row = _verif_cur.fetchone()
        _verif_cur.close()
        _verif_db.close()
        _log_content = _verif_row[0] if _verif_row and _verif_row[0] else ""
        if "===PREFILL_JSON_END===" not in _log_content:
            # Les marqueurs n'ont pas été écrits (colonne trop petite ou erreur).
            # Tenter une écriture directe (sans CONCAT) dans une nouvelle connexion.
            logger(tache_id, "⚠ Marqueurs JSON non détectés après écriture. Tentative d'écriture directe...")
            _direct_db = pymysql.connect(**DB_CONFIG)
            _direct_cur = _direct_db.cursor()
            _direct_cur.execute(
                "UPDATE taches_planifiees SET log_resultat = %s WHERE id = %s",
                ("\n===PREFILL_JSON_START===\n" + json_payload + "\n===PREFILL_JSON_END===\n", tache_id))
            _direct_db.commit()
            _direct_cur.close()
            _direct_db.close()
            logger(tache_id, "✅ Marqueurs JSON écrits via écriture directe (contenu remplacé)")
    except Exception as _verif_e:
        print(f"Erreur vérification marqueurs JSON: {_verif_e}")

    # Log des manquants sur disque
    if non_trouves:
        log_dir = "logs_prefill"
        os.makedirs(log_dir, exist_ok=True)

        alias_propre = re.sub(r'[^\w\-_.]', '_', str(parametres.get('sheets_id', 'inconnu')))
        onglet_propre = re.sub(r'[^\w\-_.]', '_', str(parametres.get('onglet', 'inconnu')))
        semaine_str = str(parametres.get('semaine', '')).strip()
        timestamp_str = datetime.now().strftime("%Y%m%d_%H%M%S")

        if semaine_str:
            nom_fichier_log = f"prefill_{alias_propre}_{onglet_propre}_S{semaine_str}_{timestamp_str}.log"
        else:
            nom_fichier_log = f"prefill_{alias_propre}_{onglet_propre}_{timestamp_str}.log"

        chemin_log = os.path.join(log_dir, nom_fichier_log)

        try:
            with open(chemin_log, "w", encoding="utf-8") as f:
                f.write(f"Rapport de pré-remplissage AIRVS - {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
                f.write(f"Sheet Alias : {parametres.get('sheets_id')}\n")
                f.write(f"Onglet      : {parametres.get('onglet')}\n")
                if semaine_str:
                    f.write(f"Semaine     : {semaine_str}\n")
                f.write(f"Total lues  : {len(recherches)}\n")
                f.write(f"Manquants   : {len(non_trouves)}\n")
                f.write("=" * 50 + "\n")
                # ── Évolution 1c : format "artiste titre" sur une ligne
                #    (sans séparateur " - ") + ANNÉE et ALBUM entre crochets si présents
                for item in non_trouves:
                    ligne_log = item['display']
                    extras = []
                    if item.get('annee'):
                        extras.append(item['annee'])
                    if item.get('album'):
                        extras.append(item['album'])
                    if extras:
                        ligne_log += "  [" + " | ".join(extras) + "]"
                    f.write(ligne_log + "\n")

            logger(tache_id, f"Log des manquants sauvegardé : {nom_fichier_log}")
        except Exception as e:
            logger(tache_id, f"Erreur lors de la création du log : {e}")

    # ── Persister les manquants dans airvs_manquants (étape A) ──
    if non_trouves:
        try:
            _manq_db = pymysql.connect(**DB_CONFIG)
            _manq_cur = _manq_db.cursor()
            _manq_alias = str(parametres.get('sheets_id', '')).strip() or None
            _manq_onglet = str(parametres.get('onglet', '')).strip() or None
            _manq_semaine = str(parametres.get('semaine', '')).strip() or None
            nb_manq_ins = 0
            for item in non_trouves:
                try:
                    _manq_cur.execute(
                        "INSERT IGNORE INTO airvs_manquants "
                        "(artiste, titre, annee, album, source, sheet_alias, onglet, semaine) "
                        "VALUES (%s, %s, %s, %s, 'prefill_sheets', %s, %s, %s)",
                        (
                            _normaliser_manquant((item.get('artist') or ''))[:500],
                            _normaliser_manquant((item.get('title') or ''))[:500],
                            (item.get('annee') or None),
                            (item.get('album') or None),
                            _manq_alias,
                            _manq_onglet,
                            _manq_semaine,
                        )
                    )
                    if _manq_cur.rowcount > 0:
                        nb_manq_ins += 1
                except Exception:
                    pass  # ne pas casser le flux pour un manquant
            _manq_db.commit()
            _manq_cur.close()
            _manq_db.close()
            logger(tache_id, f"Manquants persistés : {nb_manq_ins} nouveau(x) dans airvs_manquants")
        except Exception as _manq_e:
            logger(tache_id, f"⚠ Persistance manquants échouée (non bloquant) : {_manq_e}")
    else:
        logger(tache_id, "Aucun titre manquant, log non généré.")

    logger(tache_id, "=== TERMINÉ PREFILL ===")


# ────────────────────────────────────────────────────────────────────────────
# Mode Pool de titres validés (2026.06.24-B)
# ────────────────────────────────────────────────────────────────────────────

def _match_titre_songs(cursor, artist, title, sheet_annee=None, sheet_album=None,
                        cat_id=None, subcat_id=None):
    """
    Moteur de matching flou partagé entre le mode Push (executer_prefill_sheets)
    et le mode Pool (executer_validation_pool_sheets).

    Réutilise intégralement les 5 passes du mode Push :
      1. Strict (LIKE %artiste% AND LIKE %titre%)
      2. Principal (sans feat.)
      2b. Nu (sans feat. ni parenthèses)
      3. Normalisé (sans accents, minuscules)
      4. Mots-clés (score >= 2)
      5. Inversion artiste/titre (passes 5a/5b/5c)

    Retourne (resultat_dict_ou_None, methode_str).
    Le dict resultat contient les colonnes songs + _sheet_annee + _sheet_album.
    """
    sql_conditions = ["s.song_type = 0"]
    sql_params = []

    if subcat_id:
        sql_conditions.append("s.id_subcat = %s")
        sql_params.append(subcat_id)
    elif cat_id:
        sql_conditions.append("s.id_subcat IN (SELECT ID FROM subcategory WHERE parentid = %s)")
        sql_params.append(cat_id)

    # ── Colonnes optionnelles DB (détection dynamique, cache global) ──
    opt_select_parts = []
    opt_select_str = ""
    try:
        opt_select_parts, _ = _construire_select_optionnel_worker()
        opt_select_str = (", " + ", ".join(opt_select_parts)) if opt_select_parts else ""
    except Exception:
        pass  # non bloquant : le SELECT de base fonctionne sans ces colonnes

    base_query = (
        "SELECT s.ID, s.path, s.artist, s.title, s.year, s.duration, s.comments"
        + opt_select_str + " "
        "FROM songs s WHERE " + " AND ".join(sql_conditions)
    )

    resultat = None
    methode = ""

    # ── Passe 1 : stricte ──
    # ORDER BY CHAR_LENGTH préfère les titres courts/exacts
    query1 = base_query + " AND s.artist LIKE %s AND s.title LIKE %s ORDER BY CHAR_LENGTH(s.title) ASC LIMIT 1"
    params1 = sql_params + [f"%{artist}%", f"%{title}%"]
    cursor.execute(query1, tuple(params1))
    resultat = cursor.fetchone()
    if resultat:
        methode = "strict"

    # ── Passe 2 : principal (sans feat.) ──
    if not resultat:
        artist_principal = extraire_principal(artist)
        title_principal = extraire_principal(title)
        if artist_principal != artist or title_principal != title:
            query2 = base_query + " AND s.artist LIKE %s AND s.title LIKE %s ORDER BY CHAR_LENGTH(s.title) ASC LIMIT 1"
            params2 = sql_params + [f"%{artist_principal}%", f"%{title_principal}%"]
            cursor.execute(query2, tuple(params2))
            resultat = cursor.fetchone()
            if resultat:
                methode = f"principal (artiste='{artist_principal}', titre='{title_principal}')"

    # ── Passe 2b : nu (sans feat. ni parenthèses) ──
    if not resultat:
        artist_nu = extraire_nu(artist)
        title_nu = extraire_nu(title)
        if (artist_nu != extraire_principal(artist) or title_nu != extraire_principal(title)):
            if artist_nu and title_nu:
                query2b = base_query + " AND s.artist LIKE %s AND s.title LIKE %s ORDER BY CHAR_LENGTH(s.title) ASC LIMIT 1"
                params2b = sql_params + [f"%{artist_nu}%", f"%{title_nu}%"]
                cursor.execute(query2b, tuple(params2b))
                resultat = cursor.fetchone()
                if resultat:
                    methode = f"nu (artiste='{artist_nu}', titre='{title_nu}')"

    # ── Passe 3 : normalisé ──
    if not resultat:
        artist_norm = normaliser_pour_recherche(artist)
        title_norm = normaliser_pour_recherche(title)
        artist_principal_norm = normaliser_pour_recherche(extraire_principal(artist))
        title_principal_norm = normaliser_pour_recherche(extraire_principal(title))
        artist_nu_norm = normaliser_pour_recherche(extraire_nu(artist))
        title_nu_norm = normaliser_pour_recherche(extraire_nu(title))
        query3 = base_query + " AND LOWER(s.artist) LIKE %s AND LOWER(s.title) LIKE %s ORDER BY CHAR_LENGTH(s.title) ASC LIMIT 1"
        for a_search, t_search in [
            (artist_nu_norm, title_nu_norm),
            (artist_principal_norm, title_principal_norm),
            (artist_norm, title_norm),
        ]:
            if a_search and t_search:
                params3 = sql_params + [f"%{a_search}%", f"%{t_search}%"]
                cursor.execute(query3, tuple(params3))
                resultat = cursor.fetchone()
                if resultat:
                    methode = f"normalisé (artiste='{a_search}', titre='{t_search}')"
                    break

    # ── Passe 4 : mots-clés ──
    if not resultat:
        artist_mots = set(m for m in normaliser_pour_recherche(extraire_nu(artist)).split() if len(m) >= 3)
        title_mots = set(m for m in normaliser_pour_recherche(extraire_nu(title)).split() if len(m) >= 3)
        if len(artist_mots) + len(title_mots) >= 2:
            artist_best = max(artist_mots, key=len) if artist_mots else ""
            title_best = max(title_mots, key=len) if title_mots else ""
            if artist_best and title_best:
                query4 = base_query + " AND LOWER(s.artist) LIKE %s AND LOWER(s.title) LIKE %s LIMIT 5"
                params4 = sql_params + [f"%{artist_best}%", f"%{title_best}%"]
                cursor.execute(query4, tuple(params4))
                candidats = cursor.fetchall()
                if candidats:
                    meilleur_score = 0
                    meilleur_resultat = None
                    for cand in candidats:
                        cand_artiste_mots = set(m for m in normaliser_pour_recherche(extraire_nu(cand['artist'])).split() if len(m) >= 3)
                        cand_titre_mots = set(m for m in normaliser_pour_recherche(extraire_nu(cand['title'])).split() if len(m) >= 3)
                        score = len(artist_mots & cand_artiste_mots) + len(title_mots & cand_titre_mots)
                        if score > meilleur_score and score >= 2:
                            meilleur_score = score
                            meilleur_resultat = cand
                    if meilleur_resultat:
                        resultat = meilleur_resultat
                        methode = f"mots-cles (artiste='{artist_best}', titre='{title_best}', score={meilleur_score})"

    # ── Passe 5 : inversion artiste/titre ──
    if not resultat:
        artist_inv = title
        title_inv = artist
        query5a = base_query + " AND s.artist LIKE %s AND s.title LIKE %s ORDER BY CHAR_LENGTH(s.title) ASC LIMIT 1"
        params5a = sql_params + [f"%{artist_inv}%", f"%{title_inv}%"]
        cursor.execute(query5a, tuple(params5a))
        resultat = cursor.fetchone()
        if resultat:
            methode = f"inversé-strict (artiste='{artist_inv}', titre='{title_inv}')"
        else:
            artist_inv_principal = extraire_principal(artist_inv)
            title_inv_principal = extraire_principal(title_inv)
            if artist_inv_principal != artist_inv or title_inv_principal != title_inv:
                query5b = base_query + " AND s.artist LIKE %s AND s.title LIKE %s ORDER BY CHAR_LENGTH(s.title) ASC LIMIT 1"
                params5b = sql_params + [f"%{artist_inv_principal}%", f"%{title_inv_principal}%"]
                cursor.execute(query5b, tuple(params5b))
                resultat = cursor.fetchone()
                if resultat:
                    methode = f"inversé-principal (artiste='{artist_inv_principal}', titre='{title_inv_principal}')"
        if not resultat:
            artist_inv_norm = normaliser_pour_recherche(artist_inv)
            title_inv_norm = normaliser_pour_recherche(title_inv)
            artist_inv_nu_norm = normaliser_pour_recherche(extraire_nu(artist_inv))
            title_inv_nu_norm = normaliser_pour_recherche(extraire_nu(title_inv))
            query5c = base_query + " AND LOWER(s.artist) LIKE %s AND LOWER(s.title) LIKE %s ORDER BY CHAR_LENGTH(s.title) ASC LIMIT 1"
            for a_search, t_search in [(artist_inv_nu_norm, title_inv_nu_norm), (artist_inv_norm, title_inv_norm)]:
                if a_search and t_search:
                    params5c = sql_params + [f"%{a_search}%", f"%{t_search}%"]
                    cursor.execute(query5c, tuple(params5c))
                    resultat = cursor.fetchone()
                    if resultat:
                        methode = f"inversé-normalisé (artiste='{a_search}', titre='{t_search}')"
                        break

    if resultat:
        resultat['_sheet_annee'] = sheet_annee or ""
        resultat['_sheet_album'] = sheet_album or ""
    return resultat, methode


def executer_validation_pool_sheets(tache_id, parametres):
    """
    Tâche worker : valide les titres d'une Google Sheet tierce contre songs
    et persiste les résultats dans airvs_pool_titres.

    Paramètres attendus dans tache['parametres'] :
      - sheets_id (alias ou ID brut, résolu via resoudre_sheets_id)
      - onglet (nom de feuille, ou 'TOUS' pour parcourir toutes les feuilles)
      - semaine_filter (optionnel, ex "23")
      - dry_run (optionnel, booléen)

    Utilise :
      - gspread (credentials.json) pour Google Drive
      - validation_pool_multiformat pour l'auto-détection + extraction multi-format
      - _match_titre_songs (moteur de matching flou partagé avec le mode Push)
    """
    if not POOL_MODULE_DISPONIBLE:
        logger(tache_id, "ERREUR FATALE : Module validation_pool_multiformat.py manquant. "
                          "Déployez ce fichier dans le même dossier que worker_ubuntu.py.")
        logger(tache_id, "=== TERMINÉ VALIDATION POOL (ERREUR MODULE) ===")
        return

    sheets_alias_ou_id = parametres.get('sheets_id', '')
    onglet = parametres.get('onglet', 'TOUS')
    semaine_filter = parametres.get('semaine_filter') or parametres.get('semaine', '')
    dry_run = bool(parametres.get('dry_run', False))

    logger(tache_id, "════════════════════════════════════════════")
    logger(tache_id, f"🔄 VALIDATION POOL — Sheet: {sheets_alias_ou_id}")
    logger(tache_id, f"  Onglet         : {onglet}")
    logger(tache_id, f"  Semaine filter : {semaine_filter or '(toutes)'}")
    logger(tache_id, f"  Mode           : {'DRY-RUN (parse seulement)' if dry_run else 'ÉCRITURE'}")
    logger(tache_id, "════════════════════════════════════════════")

    if not sheets_alias_ou_id:
        logger(tache_id, "ERREUR: sheets_id (alias ou ID brut) requis")
        logger(tache_id, "=== TERMINÉ VALIDATION POOL (ERREUR PARAM) ===")
        return

    # 1. Connexion Google Drive via gspread
    sheets_id = resoudre_sheets_id(sheets_alias_ou_id)
    logger(tache_id, f"  Sheet ID résolu : {sheets_id}")

    try:
        creds = Credentials.from_service_account_file(CREDENTIALS_JSON, scopes=SHEETS_SCOPES)
        client = gspread.authorize(creds)
    except Exception as e:
        logger(tache_id, f"ERREUR FATALE Credentials/Google Drive : {e}")
        logger(tache_id, "=== TERMINÉ VALIDATION POOL (ERREUR CREDENTIALS) ===")
        return

    # 2. Extraction multi-format via le module dédié
    feuilles_a_parcourir = None
    if onglet and onglet.upper() != 'TOUS':
        feuilles_a_parcourir = [onglet]

    def _log_extraction(msg):
        logger(tache_id, msg)

    titres_tous = pool_extraire_classeur(
        gc_client=client,
        sheet_id=sheets_id,
        feuilles_a_parcourir=feuilles_a_parcourir,
        semaine_filtrer=semaine_filter or None,
        log_callback=_log_extraction,
    )

    if not titres_tous:
        logger(tache_id, "⚠ Aucun titre extrait — Sheet vide ou format non reconnu")
        logger(tache_id, "=== TERMINÉ VALIDATION POOL (VIDE) ===")
        return

    # Construire l'id_pool
    id_pool = f"{sheets_alias_ou_id}/{onglet}/{semaine_filter or 'ALL'}"
    logger(tache_id, f"✅ {len(titres_tous)} titre(s) extrait(s) — id_pool={id_pool}")

    # Déduction du profil majoritaire à partir de l'alias
    alias_lower = sheets_alias_ou_id.lower()
    if 'vince' in alias_lower:
        source_majoritaire = PROFIL_VINCE
    elif 'laurent' in alias_lower:
        source_majoritaire = PROFIL_LAURENT
    elif 'mary' in alias_lower:
        source_majoritaire = PROFIL_MARY
    else:
        source_majoritaire = 'inconnu'
    logger(tache_id, f"  Profil détecté  : {source_majoritaire}")

    # 3. Validation contre songs (moteur de matching flou)
    db = pymysql.connect(**DB_CONFIG)
    cursor = db.cursor(pymysql.cursors.DictCursor)

    resultats_trouves = []
    non_trouves = []
    inversions_detectees = []

    total_a_traiter = len(titres_tous)
    t0_matching = time.time()
    logger(tache_id, f"🔍 Démarrage matching contre songs ({total_a_traiter} titre(s) à valider)")

    for idx, t in enumerate(titres_tous, 1):
        resultat, methode = _match_titre_songs(
            cursor, t.artiste, t.titre,
            sheet_annee=str(t.annee) if t.annee else None,
            sheet_album=t.album,
        )
        if resultat:
            resultat['_source'] = source_majoritaire
            resultat['_feuille'] = t.feuille
            resultat['_ligne'] = t.ligne
            resultat['_semaine'] = t.semaine
            resultat['_jour'] = t.jour
            # 2026-06-25-C : conserver aussi l'artiste/titre saisis dans la
            # sheet (t.artiste/t.titre) pour alimenter correctement les
            # colonnes artiste_saisi/titre_saisi lors de l'INSERT. Avant ce
            # fix, on utilisait par erreur r['artist'] (DB match) à la place.
            resultat['_sheet_artiste'] = t.artiste
            resultat['_sheet_titre'] = t.titre
            resultats_trouves.append(resultat)
            if 'inversé' in methode:
                inversions_detectees.append({
                    'sheet_artiste': t.artiste,
                    'sheet_titre': t.titre,
                    'db_artiste': resultat['artist'],
                    'db_titre': resultat['title']
                })
                logger(tache_id, f"  ⚠ INVERSION : Sheet='{t.artiste} - {t.titre}' → DB='{resultat['artist']} - {resultat['title']}'")
            elif methode != "strict":
                logger(tache_id, f"  🔍 Trouvé via {methode} : {resultat['artist']} - {resultat['title']}")
        else:
            non_trouves.append({
                'artist': t.artiste,
                'title': t.titre,
                'annee': str(t.annee) if t.annee else '',
                'album': t.album or '',
                'feuille': t.feuille,
                'ligne': t.ligne,
                'display': f"{t.artiste} {t.titre}".strip()
            })

        # Progression tous les 20 titres (ou le dernier)
        if idx % 20 == 0 or idx == total_a_traiter:
            elapsed_match = time.time() - t0_matching
            avg_per_titre = elapsed_match / idx if idx > 0 else 0
            pct = (idx / total_a_traiter) * 100 if total_a_traiter > 0 else 100
            reste = (total_a_traiter - idx) * avg_per_titre
            logger(tache_id, f"  📈 Progression : {idx}/{total_a_traiter} ({pct:.0f}%) — "
                              f"{len(resultats_trouves)} OK / {len(non_trouves)} KO — "
                              f"moy {avg_per_titre:.2f}s/titre — reste ~{reste:.0f}s")

    elapsed_match_total = time.time() - t0_matching
    logger(tache_id, f"✅ Matching terminé en {elapsed_match_total:.1f}s "
                      f"(moy {elapsed_match_total/total_a_traiter:.2f}s/titre)")
    logger(tache_id, f"📊 Validation : {len(resultats_trouves)} validé(s), {len(non_trouves)} rejeté(s)")

    # 4. Persistance dans airvs_pool_titres (sauf en dry-run)
    inserts = 0
    if not dry_run:
        # Purge préalable du pool existant pour cet id_pool
        cursor.execute("DELETE FROM airvs_pool_titres WHERE id_pool = %s", (id_pool,))
        logger(tache_id, f"🗑 Pool existant purgé : {cursor.rowcount} ancienne(s) entrée(s)")

        for r in resultats_trouves:
            # 2026-06-25-C :
            #   - artiste_saisi/titre_saisi ← sheet (t.artiste/t.titre)
            #     stockés dans r['_sheet_artiste']/_sheet_titre
            #   - artist/title/year/album ← DB match (r['artist']/r['title']/r['year']/r['comments'])
            #     pour compat dashboard qui fait JOIN songs ou lit directement ces colonnes
            sheet_artiste = r.get('_sheet_artiste') or r.get('artist') or ''
            sheet_titre = r.get('_sheet_titre') or r.get('title') or ''
            song_id_val = r.get('ID')
            if song_id_val is None:
                # Defensive — _match_titre_songs devrait toujours renvoyer ID
                # non-NULL pour un match valide, mais par sécurité on logge
                logger(tache_id, f"  ⚠ Match sans ID (artist='{r.get('artist')}', title='{r.get('title')}') — song_id forcé à 0")
                song_id_val = 0
            cursor.execute("""
                INSERT INTO airvs_pool_titres
                  (id_pool, sheet_alias, source, feuille, ligne, semaine, jour,
                   song_id, artist, title, year, album,
                   artiste_saisi, titre_saisi, annee_saisie, album_saisi,
                   statut, score_match, date_validation)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,'valide',100,NOW())
            """, (
                id_pool, sheets_alias_ou_id, source_majoritaire,
                r.get('_feuille'), r.get('_ligne'), r.get('_semaine'), r.get('_jour'),
                song_id_val,
                r.get('artist'), r.get('title'),
                str(r.get('year') or '') or None,
                r.get('comments') or None,
                sheet_artiste, sheet_titre,
                r.get('_sheet_annee') or None, r.get('_sheet_album') or None,
            ))
            inserts += cursor.rowcount

        for nf in non_trouves:
            # 2026-06-25-C : song_id=0 (au lieu de None) pour cohérence avec
            # le legacy worker et éviter tout souci même si la colonne retourne
            # à NOT NULL à l'avenir. Le schéma actuel accepte NULL/0.
            cursor.execute("""
                INSERT INTO airvs_pool_titres
                  (id_pool, sheet_alias, source, feuille, ligne, semaine, jour,
                   song_id, artiste_saisi, titre_saisi, annee_saisie, album_saisi,
                   statut, score_match, motif_rejet, date_validation)
                VALUES (%s,%s,%s,%s,%s,%s,%s,0,%s,%s,%s,%s,'rejete',0,'Aucun match dans songs',NOW())
            """, (
                id_pool, sheets_alias_ou_id, source_majoritaire,
                nf.get('feuille'), nf.get('ligne'), None, None,
                nf['artist'], nf['title'],
                nf.get('annee') or None, nf.get('album') or None,
            ))
            inserts += cursor.rowcount

        # ── B1.3 : Persister les manquants du pool dans airvs_manquants (flux 2) ──
        nb_manq_pool = 0
        for nf in non_trouves:
            try:
                cursor.execute(
                    "INSERT IGNORE INTO airvs_manquants "
                    "(artiste, titre, annee, album, source, sheet_alias, onglet, semaine, origine) "
                    "VALUES (%s, %s, %s, %s, 'prefill_sheets', %s, %s, %s, 'pool_validation')",
                    (
                        _normaliser_manquant((nf.get('artist') or ''))[:500],
                        _normaliser_manquant((nf.get('title') or ''))[:500],
                        nf.get('annee') or None,
                        nf.get('album') or None,
                        sheets_alias_ou_id,
                        nf.get('feuille') or onglet,
                        semaine_filter or None,
                    )
                )
                if cursor.rowcount > 0:
                    nb_manq_pool += 1
            except Exception:
                pass  # non bloquant
        if nb_manq_pool > 0:
            logger(tache_id, f"Manquants pool persistés : {nb_manq_pool} nouveau(x) dans airvs_manquants")

        db.commit()
        logger(tache_id, f"💾 {inserts} entrée(s) insérée(s) dans airvs_pool_titres")
    else:
        logger(tache_id, "🔍 DRY-RUN : aucune insertion en base")

    cursor.close()
    db.close()

    # 5. Récapitulatif des inversions (pour correction humaine)
    if inversions_detectees:
        logger(tache_id, f"━━━ RÉCAPITULATIF INVERSIONS ({len(inversions_detectees)} détectée(s)) ━━━")
        for inv in inversions_detectees:
            logger(tache_id, f"  • Sheet : ARTISTE='{inv['sheet_artiste']}' / TITRE='{inv['sheet_titre']}'")
            logger(tache_id, f"    → DB  : artist='{inv['db_artiste']}' / title='{inv['db_titre']}'")
        logger(tache_id, "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━")

    # 6. Rapport manquants sur disque (réutilisation du format Push)
    if non_trouves:
        log_dir = "logs_prefill"
        os.makedirs(log_dir, exist_ok=True)
        alias_propre = re.sub(r'[^\w\-_.]', '_', str(sheets_alias_ou_id))
        onglet_propre = re.sub(r'[^\w\-_.]', '_', str(onglet))
        timestamp_str = datetime.now().strftime("%Y%m%d_%H%M%S")
        nom_fichier_log = f"pool_{alias_propre}_{onglet_propre}_{timestamp_str}.log"
        chemin_log = os.path.join(log_dir, nom_fichier_log)
        try:
            with open(chemin_log, "w", encoding="utf-8") as f:
                f.write(f"Rapport Validation Pool AIRVS - {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
                f.write(f"Sheet Alias : {sheets_alias_ou_id}\n")
                f.write(f"Onglet      : {onglet}\n")
                f.write(f"Profil      : {source_majoritaire}\n")
                f.write(f"Total extraits : {len(titres_tous)}\n")
                f.write(f"Validés     : {len(resultats_trouves)}\n")
                f.write(f"Manquants   : {len(non_trouves)}\n")
                f.write("=" * 50 + "\n")
                for item in non_trouves:
                    ligne_log = item['display']
                    extras = []
                    if item.get('annee'):
                        extras.append(item['annee'])
                    if item.get('album'):
                        extras.append(item['album'])
                    if extras:
                        ligne_log += "  [" + " | ".join(extras) + "]"
                    if item.get('feuille'):
                        ligne_log += f"  (feuille={item['feuille']}, ligne={item.get('ligne', '?')})"
                    f.write(ligne_log + "\n")
            logger(tache_id, f"Log des manquants sauvegardé : {nom_fichier_log}")
        except Exception as e:
            logger(tache_id, f"Erreur lors de la création du log : {e}")
    else:
        logger(tache_id, "Aucun titre manquant, log non généré.")

    # 7. Payload JSON pour le dashboard (structure similaire au Push)
    json_payload = json.dumps({
        "found": [{"ID": r['ID'], "artist": r['artist'], "title": r['title'],
                    "year": r.get('year'), "_sheet_annee": r.get('_sheet_annee'),
                    "_sheet_album": r.get('_sheet_album')} for r in resultats_trouves],
        "not_found": non_trouves,
        "id_pool": id_pool,
        "source": source_majoritaire,
    }, ensure_ascii=False, default=str)
    logger(tache_id, "===POOL_JSON_START===")
    logger(tache_id, json_payload, raw_append=True)
    logger(tache_id, "===POOL_JSON_END===")

    logger(tache_id, "=== TERMINÉ VALIDATION POOL ===")


def executer_copie_sheets(tache_id, parametres):
    logger(tache_id, "L'outil structural via le Dashboard est désormais recommandé.")
    logger(tache_id, "=== TERMINÉ GOOGLE SHEETS ===")


def executer_import_sheets_couleur(tache_id, parametres):
    """Phase 3.3 — Importe des créneaux de programmation avancée depuis un Google Sheet.

    Lit un onglet Sheets contenant une ligne par créneau, parse les colonnes, et
    insère/maj dans airvs_grille_couleur (UPSERT sur heure+jour+station+type+valeur).

    Format attendu (voir docstring côté app.py / endpoint /import_sheets) :
      HEURE | JOUR | STATION | TYPE | VALEUR | NB | MODE | PLAYLIST_IDS |
      NOM_TEMPLATE | DOSSIER | ANTI_REP | PLAGE_DEBUT | PLAGE_FIN | DRY_RUN | ACTIF | COMMENTAIRE

    Si dry_run_import=True : parse et logge seulement, n'écrit pas en base.
    """
    sheets_alias_ou_id = parametres.get('sheets_id', '')
    onglet = parametres.get('onglet', '')
    dry_run_import = bool(parametres.get('dry_run_import', False))
    demande_par = parametres.get('demande_par', 'inconnu')

    logger(tache_id, "════════════════════════════════════════════")
    logger(tache_id, f"📥 IMPORT SHEETS → Programmation avancée (demandé par {demande_par})")
    logger(tache_id, f"  Sheet : {sheets_alias_ou_id}")
    logger(tache_id, f"  Onglet: {onglet}")
    logger(tache_id, f"  Mode  : {'DRY-RUN (parse seulement)' if dry_run_import else 'ÉCRITURE'}")
    logger(tache_id, "════════════════════════════════════════════")

    if not sheets_alias_ou_id or not onglet:
        logger(tache_id, "ERREUR: sheets_id et onglet requis")
        logger(tache_id, "=== TERMINÉ IMPORT SHEETS (ERREUR) ===")
        return

    # ── 1. Connexion Google Sheets ──
    try:
        sheets_id = resoudre_sheets_id(sheets_alias_ou_id)
        creds = Credentials.from_service_account_file(CREDENTIALS_JSON, scopes=SHEETS_SCOPES)
        client = gspread.authorize(creds)
        feuille = client.open_by_key(sheets_id).worksheet(onglet)
        lignes = feuille.get_all_records()
    except Exception as e:
        logger(tache_id, f"ERREUR FATALE Connexion Google Sheets : {e}")
        logger(tache_id, "=== TERMINÉ IMPORT SHEETS (ERREUR) ===")
        return

    if not lignes:
        logger(tache_id, "⚠ Aucune ligne dans l'onglet (Sheet vide ou sans en-têtes)")
        logger(tache_id, "=== TERMINÉ IMPORT SHEETS (VIDE) ===")
        return

    # ── 2. Diagnostic colonnes ──
    colonnes = list(lignes[0].keys())
    logger(tache_id, f"📋 {len(lignes)} ligne(s) — {len(colonnes)} colonne(s) : {colonnes}")

    # Helper : récupérer une valeur de colonne en tolérant casse/espaces
    def get_col(row, *candidates):
        for k in row.keys():
            if k and k.strip().upper() in [c.upper() for c in candidates]:
                return row.get(k, '')
        return ''

    # ── 3. Parse + UPSERT ──
    nb_crees, nb_maj, nb_erreurs, nb_skip = 0, 0, 0, 0
    db = pymysql.connect(**DB_CONFIG)
    cursor = db.cursor(pymysql.cursors.DictCursor)

    for idx, ligne in enumerate(lignes, start=2):  # start=2 car ligne 1 = en-têtes
        try:
            heure_raw = str(get_col(ligne, 'HEURE')).strip()
            if not heure_raw:
                nb_skip += 1
                continue
            # Normaliser HH:MM → HH:MM:SS
            if ':' in heure_raw and heure_raw.count(':') == 1:
                heure = heure_raw + ':00'
            else:
                heure = heure_raw

            jour_raw = str(get_col(ligne, 'JOUR')).strip() or '0'
            try:
                jour = int(float(jour_raw))
            except (ValueError, TypeError):
                jour = 0
            if not (0 <= jour <= 7):
                jour = 0

            station_raw = str(get_col(ligne, 'STATION')).strip() or '7'
            try:
                station_id = int(float(station_raw))
            except (ValueError, TypeError):
                station_id = 7

            type_couleur = str(get_col(ligne, 'TYPE')).strip().lower()
            if type_couleur not in ('artist', 'genre', 'subcategory', 'category', 'keyword', 'titre'):
                logger(tache_id, f"  L{idx}: TYPE invalide '{type_couleur}' — skip")
                nb_erreurs += 1
                continue

            valeur_couleur = str(get_col(ligne, 'VALEUR')).strip()
            if type_couleur != 'titre' and not valeur_couleur:
                logger(tache_id, f"  L{idx}: VALEUR vide pour type={type_couleur} — skip")
                nb_erreurs += 1
                continue

            nb_raw = str(get_col(ligne, 'NB')).strip() or '20'
            try:
                nb_titres = int(float(nb_raw))
            except (ValueError, TypeError):
                nb_titres = 20

            mode = str(get_col(ligne, 'MODE')).strip().lower() or 'ajouter_existantes'
            if mode not in ('ajouter_existantes', 'creer_nouvelle', 'remplacer'):
                mode = 'ajouter_existantes'

            # Playlist IDs : accepter "[12,15]" ou "12,15" ou "12;15" ou "12"
            pl_ids_raw = str(get_col(ligne, 'PLAYLIST_IDS')).strip()
            playlist_ids_json = None
            if pl_ids_raw:
                pl_clean = pl_ids_raw.strip('[]').replace(';', ',').replace(' ', '')
                try:
                    pl_list = [int(float(x)) for x in pl_clean.split(',') if x]
                    playlist_ids_json = json.dumps(pl_list) if pl_list else None
                except ValueError:
                    logger(tache_id, f"  L{idx}: PLAYLIST_IDS invalide '{pl_ids_raw}' — ignoré")
            if mode in ('ajouter_existantes', 'remplacer') and not playlist_ids_json:
                logger(tache_id, f"  L{idx}: ⚠ MODE={mode} sans PLAYLIST_IDS — sera sans effet")

            nom_template = str(get_col(ligne, 'NOM_TEMPLATE')).strip() or None
            if mode == 'creer_nouvelle' and not nom_template:
                logger(tache_id, f"  L{idx}: ⚠ MODE=creer_nouvelle sans NOM_TEMPLATE — utilisera défaut")
                nom_template = None

            dossier_cible = str(get_col(ligne, 'DOSSIER')).strip() or 'imports_push'

            anti_raw = str(get_col(ligne, 'ANTI_REP')).strip() or '7'
            try:
                anti_rep = int(float(anti_raw))
            except (ValueError, TypeError):
                anti_rep = 7

            plage_deb_raw = str(get_col(ligne, 'PLAGE_DEBUT')).strip() or '06:00'
            plage_fin_raw = str(get_col(ligne, 'PLAGE_FIN')).strip() or '23:00'
            plage_h_debut = plage_deb_raw + ':00' if plage_deb_raw.count(':') == 1 else plage_deb_raw
            plage_h_fin = plage_fin_raw + ':00' if plage_fin_raw.count(':') == 1 else plage_fin_raw

            dry_raw = str(get_col(ligne, 'DRY_RUN')).strip() or '1'
            try:
                dry_run = int(float(dry_raw))
            except (ValueError, TypeError):
                dry_run = 1
            dry_run = 1 if dry_run != 0 else 0

            actif_raw = str(get_col(ligne, 'ACTIF')).strip() or '1'
            try:
                actif = int(float(actif_raw))
            except (ValueError, TypeError):
                actif = 1
            actif = 1 if actif != 0 else 0

            commentaire = str(get_col(ligne, 'COMMENTAIRE')).strip() or None

            if dry_run_import:
                # Dry-run : juste log
                logger(tache_id, f"  L{idx}: {heure[:5]} J{jour} S{station_id} {type_couleur}='{valeur_couleur[:30]}' "
                                 f"nb={nb_titres} mode={mode} → SERAIT CRÉÉ/MÀJ")
                nb_crees += 1  # en dry-run on compte tout comme "serait créé"
                continue

            # UPSERT : chercher par (heure, jour, station, type, valeur)
            cursor.execute(
                "SELECT id FROM airvs_grille_couleur "
                "WHERE heure = %s AND jour_semaine = %s AND station_id = %s "
                "AND type_couleur = %s AND valeur_couleur = %s",
                (heure, jour, station_id, type_couleur, valeur_couleur)
            )
            existing = cursor.fetchone()
            if existing:
                # Mise à jour
                existing_id = existing['id']
                cursor.execute(
                    "UPDATE airvs_grille_couleur SET "
                    "nb_titres=%s, mode_playlist=%s, playlist_ids=%s, "
                    "nom_nouvelle_playlist=%s, dossier_cible=%s, "
                    "anti_repetition_jours=%s, plage_h_debut=%s, plage_h_fin=%s, "
                    "dry_run=%s, actif=%s, commentaire=%s "
                    "WHERE id=%s",
                    (nb_titres, mode, playlist_ids_json, nom_template, dossier_cible,
                     anti_rep, plage_h_debut, plage_h_fin, dry_run, actif, commentaire,
                     existing_id)
                )
                logger(tache_id, f"  L{idx}: ✓ MÀJ créneau #{existing_id} ({heure[:5]} {type_couleur}='{valeur_couleur[:30]}')")
                nb_maj += 1
            else:
                # Création
                cursor.execute(
                    "INSERT INTO airvs_grille_couleur "
                    "(jour_semaine, heure, station_id, type_couleur, valeur_couleur, "
                    " nb_titres, mode_playlist, playlist_ids, nom_nouvelle_playlist, "
                    " dossier_cible, anti_repetition_jours, plage_h_debut, plage_h_fin, "
                    " dry_run, actif, commentaire) "
                    "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
                    (jour, heure, station_id, type_couleur, valeur_couleur,
                     nb_titres, mode, playlist_ids_json, nom_template,
                     dossier_cible, anti_rep, plage_h_debut, plage_h_fin,
                     dry_run, actif, commentaire)
                )
                new_id = cursor.lastrowid
                logger(tache_id, f"  L{idx}: ✓ CRÉÉ créneau #{new_id} ({heure[:5]} {type_couleur}='{valeur_couleur[:30]}')")
                nb_crees += 1

        except Exception as e:
            logger(tache_id, f"  L{idx}: ✗ Erreur parse/écriture : {e}")
            nb_erreurs += 1

    if not dry_run_import:
        db.commit()
    cursor.close()
    db.close()

    logger(tache_id, f"── Bilan import ──")
    logger(tache_id, f"  Créés/MÀJ : {nb_crees + nb_maj} ({nb_crees} nouveaux, {nb_maj} maj)")
    logger(tache_id, f"  Erreurs   : {nb_erreurs}")
    logger(tache_id, f"  Skippés   : {nb_skip} (lignes vides)")
    logger(tache_id, "=== TERMINÉ IMPORT SHEETS ===")


# ═══════════════════════════════════════════════════════════════════════
# VALIDATION DES SUSPECTS (E1) : Rejet — suppression fichier
# ═══════════════════════════════════════════════════════════════════════

# IP et user SSH du serveur Debian (stockage physique des fichiers suspects)
DEBIAN_SSH_HOST = "192.168.1.30"
DEBIAN_SSH_USER = "sebastien"


# ═══════════════════════════════════════════════════════════════════════
# PHASE 1 — Module Rotation éditoriale
# Retrait d'un titre d'une playlist AzuraCast
# ═══════════════════════════════════════════════════════════════════════

# ═══════════════════════════════════════════════════════════════════════
# LOT 21.2 — Résolution song RadioDJ → média AzuraCast, MUTUALISÉE
# (ex-bloc dupliqué dans les exécuteurs azura + ex-TODO « Phase 6 »)
# ═══════════════════════════════════════════════════════════════════════

def _maj_cache_mapping(song_id_radiodj, station_id, media_azura, methode,
                       song, tache_id=None):
    """FIX 2026.11.28-D — auto-réparation du cache mapping_radiodj_azura.

    Écrit (upsert) la correspondance trouvée par une résolution par
    recherche — mêmes colonnes et même INSERT ... ON DUPLICATE KEY UPDATE
    que le module rotation 21.3 (ResolveurMapping). Une fois la ligne
    écrite (confiance ≥ 0.75 pour path_exact / artist_title_normalized),
    les résolutions suivantes du couple song/station sortent du cache :
    plus de list_media_all (~35 s par station) à chaque enregistrement.

    song = valeurs utilisées pour le matching (hints compris) :
    {'artist', 'title', 'album', 'path'}.
    Best-effort : toute anomalie est journalisée (si tache_id fourni) et
    JAMAIS remontée à l'appelant — le cache se reconstruira de toute façon
    au prochain MAPPING_BOOTSTRAP."""
    if not media_azura or not station_id:
        return False
    _confiance = {'path_exact': 1.0, 'path_normalized': 0.95,
                  'artist_title_exact': 0.85,
                  'artist_title_normalized': 0.75}.get(methode, 0.5)
    if _confiance < 0.75:
        return False
    media_id_azura = media_azura.get('id')
    if not media_id_azura:
        return False
    artist = (song.get('artist') or '')
    title = (song.get('title') or '')
    song_path = (song.get('path') or '')
    album = (song.get('album') or '')
    basename_radiodj = (song_path.rsplit('\\', 1)[-1] if '\\' in song_path
                        else song_path.rsplit('/', 1)[-1])
    try:
        db = pymysql.connect(**DB_CONFIG)
        cursor = db.cursor()
        cursor.execute(
            "INSERT INTO mapping_radiodj_azura "
            "(date_creation, date_derniere_verif, "
            " song_id_radiodj, artist_radiodj, title_radiodj, album_radiodj, "
            " path_radiodj, basename_radiodj, "
            " media_id_azura, station_id, path_azura, unique_id_azura, "
            " methode_matching, confiance, actif) "
            "VALUES (NOW(), NOW(), %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, "
            "        %s, %s, TRUE) "
            "ON DUPLICATE KEY UPDATE "
            " date_derniere_verif = NOW(), "
            " media_id_azura = VALUES(media_id_azura), "
            " path_azura = VALUES(path_azura), "
            " unique_id_azura = VALUES(unique_id_azura), "
            " methode_matching = VALUES(methode_matching), "
            " confiance = VALUES(confiance), "
            " actif = TRUE, raison_inactivation = NULL",
            (int(song_id_radiodj), artist[:255], title[:255], album[:255],
             song_path[:500], (basename_radiodj or '')[:255],
             int(media_id_azura), int(station_id),
             (media_azura.get('path') or '')[:500],
             (media_azura.get('unique_id') or '')[:64],
             methode, _confiance)
        )
        db.commit()
        cursor.close()
        db.close()
        if tache_id:
            logger(tache_id, f"[OK] cache mapping auto-réparé: song "
                             f"{song_id_radiodj} / station {station_id} → "
                             f"média {media_id_azura} ({methode}, confiance "
                             f"{_confiance}) — les prochaines résolutions "
                             f"sortiront du cache.")
        return True
    except Exception as _e_map:
        if tache_id:
            logger(tache_id, f"[INFO] écriture cache mapping impossible "
                             f"(non bloquant — le cache se corrigera au "
                             f"prochain sync mapping): "
                             f"{type(_e_map).__name__}: {_e_map}")
        return False


def _resoudre_media_id_azura(tache_id, api, song_id_radiodj, station_id=None,
                             utiliser_cache=True, artist_hint=None,
                             title_hint=None, path_hint=None):
    """
    Lot 21.2 — Résolution song_id_radiodj → media_id AzuraCast.

    Ordre de résolution :
      1. Cache mapping_radiodj_azura (lot 21.3) : ligne active avec confiance
         ≥ 0.75 → media_id immédiat, SANS list_media_all() (~35 s évitées ;
         concrétise l'ex-TODO « Phase 6 » du bloc de Phase 1)
      2. Fallback list_media_all() : passe 1 = basename du path exact
         (path_exact), passe 2 = artist+title normalisé

    FIX 2026.11.28-D — hints artist/title/path : valeurs du song AVANT
    l'enregistrement du modal (21.7 P2). Pour une édition de titre/artiste,
    la recherche doit porter sur les valeurs que porte ENCORE AzuraCast :
    après l'UPDATE SQL, chercher le NOUVEAU titre échoue à coup sûr
    (AzuraCast n'est pas encore mis à jour — constat tâche #47141 du
    28/11, song 68799). Le cache mapping (clé song_id + station) n'est pas
    affecté par ces hints. Une résolution par recherche est ensuite
    ÉCRITE dans le cache (_maj_cache_mapping) : l'enregistrement suivant
    est immédiat.

    Args:
        tache_id: ID de la tâche (pour le journal)
        api: instance AzuraCastAPI
        song_id_radiodj: ID du song RadioDJ (obligatoire pour la résolution)
        station_id: ID de la station (filtre du cache mapping)
        utiliser_cache: False pour forcer le passage par l'API (diagnostic)

    Returns:
        media_id (int) si résolu, sinon None — les logs d'erreur sont déjà
        posés dans le journal de la tâche, l'appelant n'a qu'à marquer la fin.
    """
    if not song_id_radiodj:
        logger(tache_id, "ERREUR: Impossible de résoudre media_id "
                         "(song_id_radiodj manquant).")
        return None

    # 1. Lire le song RadioDJ (contexte de logs + données de matching)
    try:
        db = pymysql.connect(**DB_CONFIG)
        cursor = db.cursor(pymysql.cursors.DictCursor)
        cursor.execute(
            "SELECT ID, artist, title, album, `path` FROM radiodb.songs "
            "WHERE ID = %s",
            (song_id_radiodj,)
        )
        song = cursor.fetchone()
        cursor.close()
        db.close()
    except Exception as e:
        logger(tache_id, f"ERREUR: Impossible de lire song RadioDJ {song_id_radiodj}: {e}")
        return None

    if not song:
        logger(tache_id, f"ERREUR: Song RadioDJ {song_id_radiodj} introuvable.")
        return None

    artist = song.get('artist', '') or ''
    title = song.get('title', '') or ''
    song_path = song.get('path', '') or ''
    # FIX 2026.11.28-D — les hints (valeurs d'avant enregistrement)
    # remplacent les valeurs relues en base pour le MATCHING uniquement :
    # après un UPDATE SQL de titre/artiste, la base porte déjà les nouvelles
    # valeurs alors qu'AzuraCast porte encore les anciennes.
    if artist_hint is not None:
        artist = str(artist_hint)
    if title_hint is not None:
        title = str(title_hint)
    if path_hint is not None:
        song_path = str(path_hint)
    if (artist_hint is not None or title_hint is not None
            or path_hint is not None):
        logger(tache_id, "[INFO] Résolution sur les valeurs d'AVANT "
                         "enregistrement (le titre vient d'être modifié dans "
                         "RadioDJ — AzuraCast porte encore les anciennes).")
    logger(tache_id, f"Song RadioDJ: {artist} - {title} (path={song_path})")

    # 2. Cache mapping_radiodj_azura (lot 21.3) — tenté en premier, jamais
    #    bloquant : toute anomalie → fallback list_media_all ci-dessous.
    if utiliser_cache:
        try:
            db = pymysql.connect(**DB_CONFIG)
            cursor = db.cursor(pymysql.cursors.DictCursor)
            cursor.execute(
                "SELECT media_id_azura, methode_matching, confiance "
                "FROM mapping_radiodj_azura "
                "WHERE song_id_radiodj = %s AND station_id = %s AND actif = 1",
                (song_id_radiodj, station_id)
            )
            row = cursor.fetchone()
            cursor.close()
            db.close()
        except Exception as e:
            row = None
            logger(tache_id, f"[INFO] Cache mapping illisible "
                             f"(fallback list_media) : {e}")
        if row and (row.get('confiance') or 0) >= 0.75:
            logger(tache_id, f"[OK] media_id résolu via cache mapping: "
                             f"{row['media_id_azura']} "
                             f"(méthode: {row.get('methode_matching')}, "
                             f"confiance: {row.get('confiance')})")
            try:
                return int(row['media_id_azura'])
            except (TypeError, ValueError):
                pass  # valeur de cache incohérente → fallback
        elif row:
            logger(tache_id, f"[INFO] Cache mapping présent mais confiance "
                             f"insuffisante ({row.get('confiance')}) — "
                             f"fallback list_media")

    # 3. Fallback list_media_all() — passes basename exact puis artist+title
    try:
        all_media = api.list_media_all()
        rows = all_media if isinstance(all_media, list) else all_media.get('rows', [])
        logger(tache_id, f"Recherche dans {len(rows)} médias AzuraCast...")

        # Extraire basename du path RadioDJ (format Windows)
        basename_radiodj = song_path.rsplit('\\', 1)[-1] if '\\' in song_path else song_path.rsplit('/', 1)[-1]
        basename_radiodj_lower = basename_radiodj.lower().strip()

        media_id_trouve = None
        methode_match = None
        media_trouve = None   # FIX 2026.11.28-D — média complet pour le cache

        # Passe 1 : matching par basename exact
        for m in rows:
            azura_path = m.get('path', '') or ''
            basename_azura = azura_path.rsplit('/', 1)[-1] if '/' in azura_path else azura_path
            if basename_azura.lower().strip() == basename_radiodj_lower:
                media_id_trouve = m.get('id')
                methode_match = 'path_exact'
                media_trouve = m
                break

        # Passe 2 : matching par artist+title normalisé
        if not media_id_trouve and artist and title:
            cle_radiodj = normaliser_pour_recherche(f"{artist} - {title}")
            for m in rows:
                azura_artist = m.get('artist', '') or ''
                azura_title = m.get('title', '') or ''
                if azura_artist and azura_title:
                    cle_azura = normaliser_pour_recherche(f"{azura_artist} - {azura_title}")
                    if cle_radiodj == cle_azura:
                        media_id_trouve = m.get('id')
                        methode_match = 'artist_title_normalized'
                        media_trouve = m
                        break

        if not media_id_trouve:
            logger(tache_id, f"ERREUR: Aucun média AzuraCast trouvé pour "
                             f"'{artist} - {title}' (song_id={song_id_radiodj})")
            return None

        logger(tache_id, f"[OK] media_id résolu: {media_id_trouve} (méthode: {methode_match})")
        # FIX 2026.11.28-D — auto-réparation du cache : la correspondance
        # trouvée par recherche est écrite (upsert rotation 21.3) pour que
        # l'enregistrement suivant passe par le cache (immédiat). Best
        # effort : un échec d'écriture ne remet pas en cause la résolution.
        _maj_cache_mapping(song_id_radiodj, station_id, media_trouve,
                           methode_match,
                           {'artist': artist, 'title': title,
                            'album': song.get('album') or '',
                            'path': song_path},
                           tache_id=tache_id)
        return int(media_id_trouve)

    except Exception as e:
        logger(tache_id, f"ERREUR lors de la résolution media_id: {e}")
        return None


def executer_azura_remove_from_playlist(tache_id, parametres):
    """
    Phase 1 — Retire un média d'une playlist AzuraCast sans supprimer le fichier.

    Parametres attendus :
      - media_id: ID du média dans AzuraCast (obligatoire)
      - playlist_id: ID de la playlist à retirer (obligatoire)
      - station_id: ID de la station AzuraCast (défaut: 7)
      - song_id_radiodj: ID du song dans RadioDJ (optionnel, pour maj flag)

    Workflow :
      1. Appelle api.remove_media_from_playlist(media_id, playlist_id)
      2. Met à jour le flag AZURA_*_S{station_id} dans radiodb.songs.comments
         → Si le média n'est plus dans AUCUNE playlist : AZURA_RETIRED_S*
         → Sinon : conserve le flag AZURA_ACTIVE_S* (toujours en playlist)
      3. Journalise l'opération (table journal_operations_azura si disponible)
    """
    media_id = parametres.get('media_id')
    playlist_id = parametres.get('playlist_id')
    station_id = _resoudre_station_id_tache(tache_id, parametres, 'executer_azura_remove_from_playlist')  # Hotfix 2026.11.21-C
    song_id_radiodj = parametres.get('song_id_radiodj')

    if not playlist_id:
        logger(tache_id, "ERREUR: playlist_id obligatoire.")
        logger(tache_id, "=== TERMINÉ === (paramètres manquants)")
        return

    try:
        station_id = int(station_id)
    except (ValueError, TypeError):
        station_id = _DEFAULT_STATION_ID

    logger(tache_id, f"=== DÉBUT RETRAIT PLAYLIST ===")
    logger(tache_id, f"Playlist ID: {playlist_id}")
    logger(tache_id, f"Station: {station_id}")

    api = get_azura_api(station_id)
    if not api:
        logger(tache_id, "ERREUR FATALE: Module azuracast_api non disponible.")
        logger(tache_id, "=== TERMINÉ === (module API indisponible)")
        return

    # ── Résoudre media_id si manquant (mapping song_id_radiodj → media_id_azura) ──
    # Le dashboard ne connaît que le song_id RadioDJ, pas le media_id AzuraCast.
    # On doit donc retrouver le media_id en cherchant dans la liste des médias AzuraCast.
    if not media_id or media_id == 0:
        # Lot 21.2 — résolution mutualisée (_resoudre_media_id_azura) :
        # cache mapping 21.3 d'abord (confiance ≥ 0.75), fallback
        # list_media_all (basename exact puis artist+title) — remplace
        # l'ex-bloc en ligne et l'ex-TODO « Phase 6 » (anciennement L2000).
        media_id = _resoudre_media_id_azura(tache_id, api, song_id_radiodj,
                                            station_id=station_id)
        if not media_id:
            logger(tache_id, "=== TERMINÉ === (media_id non résolu)")
            return

    logger(tache_id, f"Média AzuraCast ID: {media_id}")

    # ── Hotfix 2026.11.21-A : valider que la playlist appartient à la station ──
    # L'API AzuraCast est permissive en lecture cross-station (GET /station/{s}/file/{id}
    # renvoie un média même hors station) : un PUT cross-station est sans effet, et une
    # playlist homonyme peut exister sur l'autre station. On refuse l'opération si la
    # playlist ciblée n'appartient pas à la station demandée.
    try:
        _pl_station = api.list_playlists() or []
        _ids_station = set()
        for _pl in _pl_station:
            try:
                _ids_station.add(int(_pl.get('id')))
            except (TypeError, ValueError):
                continue
        if _ids_station and int(playlist_id) not in _ids_station:
            logger(tache_id, f"ERREUR: La playlist {playlist_id} n'appartient pas à la station {station_id}.")
            logger(tache_id, f"Playlists connues de la station {station_id} : {sorted(_ids_station)}")
            logger(tache_id, "Cause probable: média/playlist résolus sur une autre station (mismatch station sélectionnée).")
            logger(tache_id, "=== TERMINÉ === (playlist hors station)")
            return
    except Exception as _e:
        logger(tache_id, f"[ATTENTION] Validation station de la playlist impossible: {_e} — poursuite sans ce garde-fou.")

    try:
        # 0. Vérifier si la playlist à retirer est folder-based
        #    (AzuraCast ignore le PUT /file/{id} pour ce type de playlist)
        media_avant = api.get_media(media_id)
        playlist_a_retirer_info = None
        for p in media_avant.get('playlists', []):
            if isinstance(p, dict) and p.get('id') == playlist_id:
                playlist_a_retirer_info = p
                break

        if playlist_a_retirer_info and playlist_a_retirer_info.get('folder'):
            # Playlist folder-based → le PUT sera ignoré par AzuraCast
            logger(tache_id, f"[ATTENTION] La playlist {playlist_id} est 'folder-based' (dossier='{playlist_a_retirer_info.get('folder')}')")
            logger(tache_id, f"[ATTENTION] AzuraCast ne supprimera PAS l'association par dossier.")
            logger(tache_id, f"[ATTENTION] Pour retirer ce titre de cette playlist, il faut déplacer le fichier hors du dossier (Phase 5).")

        # 1. Appel API : retirer le média de la playlist
        result = api.remove_media_from_playlist(media_id, playlist_id)

        if result.get('status') == 'no_change':
            logger(tache_id, f"[INFO] {result.get('message')}")
            logger(tache_id, "=== TERMINÉ === (aucun changement nécessaire)")
            return

        logger(tache_id, f"[OK] Média {media_id} retiré de la playlist {playlist_id}")

        # 2. RE-FETCH du média pour obtenir la VRAIE liste des playlists restantes
        #    (AzuraCast peut ignorer le PUT pour les playlists folder-based,
        #     donc notre calcul new_playlists peut être faux)
        media_apres = api.get_media(media_id)
        real_playlists = []
        for p in media_apres.get('playlists', []):
            if isinstance(p, dict):
                pid = p.get('id')
                if pid is not None:
                    real_playlists.append(int(pid))
            elif isinstance(p, int):
                real_playlists.append(p)

        playlists_restantes = real_playlists
        logger(tache_id, f"Playlists restantes (re-fetch API): {playlists_restantes if playlists_restantes else 'Aucune'}")

        # 3. Mettre à jour le flag AZURA_*_S{station_id} dans RadioDJ
        # Si on a song_id_radiodj, on l'utilise directement
        # Sinon, on tente de le retrouver par matching (path ou artist+title)
        if not song_id_radiodj:
            # Récupérer les détails du média pour matching
            artist = media_apres.get('artist', '')
            title = media_apres.get('title', '')
            logger(tache_id, f"Recherche song RadioDJ pour : {artist} - {title}")

            # Matching par artist+title (fallback)
            try:
                db = pymysql.connect(**DB_CONFIG)
                cursor = db.cursor(pymysql.cursors.DictCursor)
                cursor.execute(
                    "SELECT ID FROM radiodb.songs "
                    "WHERE artist = %s AND title = %s LIMIT 1",
                    (artist, title)
                )
                row = cursor.fetchone()
                cursor.close()
                db.close()
                if row:
                    song_id_radiodj = row['ID']
                    logger(tache_id, f"Song RadioDJ trouvé : ID {song_id_radiodj}")
                else:
                    logger(tache_id, f"[WARN] Song RadioDJ non trouvé pour '{artist} - {title}'")
            except Exception as e:
                logger(tache_id, f"[WARN] Erreur recherche song RadioDJ : {e}")

        # 4. Mise à jour du flag dans RadioDJ (basé sur la vraie liste re-fetchée)
        if song_id_radiodj:
            try:
                db = pymysql.connect(**DB_CONFIG)
                cursor = db.cursor(pymysql.cursors.DictCursor)

                # Si playlists_restantes est vide → AZURA_RETIRED
                # Sinon → AZURA_ACTIVE (toujours dans au moins une playlist)
                if playlists_restantes:
                    nouveau_flag = f'AZURA_ACTIVE_S{station_id}'
                    logger(tache_id, f"Média toujours dans {len(playlists_restantes)} playlist(s) → flag: {nouveau_flag}")
                else:
                    nouveau_flag = f'AZURA_RETIRED_S{station_id}'
                    logger(tache_id, f"Média plus dans aucune playlist → flag: {nouveau_flag}")

                cursor.execute(
                    "UPDATE radiodb.songs SET comments = %s WHERE ID = %s",
                    (nouveau_flag, song_id_radiodj)
                )
                db.commit()
                cursor.close()
                db.close()
                logger(tache_id, f"[OK] Flag RadioDJ mis à jour : {nouveau_flag} (song ID {song_id_radiodj})")
                # Phase 21.3 — le flag a changé → miroir à régénérer
                if ROTATION_MODULE_DISPONIBLE:
                    try:
                        demander_regen_miroir(DB_CONFIG,
                                              f'retrait_playlist_s{station_id}')
                    except Exception:
                        pass
                # Lot 21.4-a — journalisation par titre : le docstring de cette
                # fonction la promettait (« Journalise l'opération ») ; c'est la
                # source d'âge RETIRED de l'auto-purge (avec rotation_soft).
                if ROTATION_MODULE_DISPONIBLE:
                    try:
                        _journaliser_rotation(DB_CONFIG, 'playlist_remove',
                                              station_id=station_id,
                                              media_id_azura=media_id,
                                              song_id_radiodj=song_id_radiodj,
                                              triggered_by='manual',
                                              task_id=tache_id,
                                              details={'playlist_id': playlist_id,
                                                       'flag_apres': nouveau_flag})
                    except Exception:
                        pass  # journal non bloquant (table absente, etc.)
            except Exception as e:
                logger(tache_id, f"[ERREUR] Impossible de mettre à jour le flag RadioDJ : {e}")

        logger(tache_id, "=== TERMINÉ === (succès)")

    except AzuraCastAPIError as e:
        logger(tache_id, f"[ERREUR API] {e}")
        logger(tache_id, "=== TERMINÉ === (erreur API)")
    except Exception as e:
        logger(tache_id, f"[ERREUR INATTENDUE] {type(e).__name__}: {e}")
        logger(tache_id, "=== TERMINÉ === (erreur)")


# ═══════════════════════════════════════════════════════════════════════
# PHASE 3 — Suppression définitive d'un média AzuraCast
# ═══════════════════════════════════════════════════════════════════════

def executer_azura_delete_media(tache_id, parametres):
    """
    Phase 3 — Supprime un média d'AzuraCast (fichier + DB + associations).

    Workflow :
    1. Résoudre song_id_radiodj → media_id AzuraCast (path_exact puis artist_title)
    2. Appeler api.delete_media(media_id) → DELETE /station/{id}/file/{media_id}
    3. Mettre à jour le flag RadioDJ → AZURA_REMOVED_S{station_id}
    """
    song_id_radiodj = parametres.get('song_id_radiodj')
    station_id = _resoudre_station_id_tache(tache_id, parametres, 'executer_azura_delete_media')  # Hotfix 2026.11.21-C

    if not song_id_radiodj:
        logger(tache_id, "ERREUR: song_id_radiodj obligatoire.")
        logger(tache_id, "=== TERMINÉ === (paramètres manquants)")
        return

    try:
        station_id = int(station_id)
    except (ValueError, TypeError):
        station_id = _DEFAULT_STATION_ID

    logger(tache_id, f"=== DÉBUT SUPPRESSION MÉDIA ===")
    logger(tache_id, f"Song RadioDJ ID: {song_id_radiodj}")
    logger(tache_id, f"Station: {station_id}")

    api = get_azura_api(station_id)
    if not api:
        logger(tache_id, "ERREUR FATALE: Module azuracast_api non disponible.")
        logger(tache_id, "=== TERMINÉ === (module API indisponible)")
        return

    try:
        # 1. Lire le song RadioDJ pour résoudre media_id
        db = pymysql.connect(**DB_CONFIG)
        cursor = db.cursor(pymysql.cursors.DictCursor)
        cursor.execute(
            "SELECT ID, artist, title, `path` FROM radiodb.songs WHERE ID = %s",
            (song_id_radiodj,)
        )
        song = cursor.fetchone()
        cursor.close()
        db.close()

        if not song:
            logger(tache_id, f"ERREUR: Song RadioDJ {song_id_radiodj} introuvable.")
            logger(tache_id, "=== TERMINÉ === (song introuvable)")
            return

        artist = song.get('artist', '') or ''
        title = song.get('title', '') or ''
        song_path = song.get('path', '') or ''
        logger(tache_id, f"Song RadioDJ: {artist} - {title}")

        # 2. Résoudre media_id via list_media (1 appel)
        all_media = api.list_media_all()
        rows = all_media if isinstance(all_media, list) else all_media.get('rows', [])
        logger(tache_id, f"Recherche dans {len(rows)} médias AzuraCast...")

        basename_radiodj = song_path.rsplit('\\', 1)[-1] if '\\' in song_path else song_path.rsplit('/', 1)[-1]
        basename_lower = basename_radiodj.lower().strip()

        media_id = None

        # Passe 1 : path_exact
        for m in rows:
            azura_path = m.get('path', '') or ''
            basename_azura = azura_path.rsplit('/', 1)[-1] if '/' in azura_path else azura_path
            if basename_azura.lower().strip() == basename_lower:
                media_id = m.get('id')
                logger(tache_id, f"[OK] media_id trouvé (path_exact): {media_id}")
                break

        # Passe 2 : artist_title_normalized
        if not media_id and artist and title:
            cle_radiodj = normaliser_pour_recherche(f"{artist} - {title}")
            for m in rows:
                azura_artist = m.get('artist', '') or ''
                azura_title = m.get('title', '') or ''
                if azura_artist and azura_title:
                    cle_azura = normaliser_pour_recherche(f"{azura_artist} - {azura_title}")
                    if cle_radiodj == cle_azura:
                        media_id = m.get('id')
                        logger(tache_id, f"[OK] media_id trouvé (artist_title): {media_id}")
                        break

        if not media_id:
            logger(tache_id, f"ERREUR: Aucun média AzuraCast trouvé pour '{artist} - {title}'")
            logger(tache_id, "=== TERMINÉ === (media_id non résolu)")
            return

        # 3. Supprimer le média via API AzuraCast
        logger(tache_id, f"Suppression du média {media_id} sur station {station_id}...")
        api.delete_media(media_id)
        logger(tache_id, f"[OK] Média {media_id} supprimé d'AzuraCast")

        # 4. Mettre à jour le flag RadioDJ → AZURA_REMOVED_S{station_id}
        db = pymysql.connect(**DB_CONFIG)
        cursor = db.cursor()
        nouveau_flag = f'AZURA_REMOVED_S{station_id}'
        cursor.execute(
            "UPDATE radiodb.songs SET comments = %s WHERE ID = %s",
            (nouveau_flag, song_id_radiodj)
        )
        db.commit()
        cursor.close()
        db.close()
        logger(tache_id, f"[OK] Flag RadioDJ mis à jour : {nouveau_flag} (song ID {song_id_radiodj})")

        # Phase 21.3 — mapping invalidé (média supprimé) + miroir à régénérer
        if ROTATION_MODULE_DISPONIBLE:
            try:
                ResolveurMapping(DB_CONFIG).invalider_correspondance(
                    song_id=song_id_radiodj, station_id=station_id,
                    raison='azura_deleted')
            except Exception:
                pass
            try:
                demander_regen_miroir(DB_CONFIG, f'delete_media_s{station_id}')
            except Exception:
                pass

        logger(tache_id, "=== TERMINÉ === (succès)")

    except AzuraCastAPIError as e:
        logger(tache_id, f"[ERREUR API] {e}")
        logger(tache_id, "=== TERMINÉ === (erreur API)")
    except Exception as e:
        logger(tache_id, f"[ERREUR INATTENDUE] {type(e).__name__}: {e}")
        logger(tache_id, "=== TERMINÉ === (erreur)")


def executer_azura_delete_media_batch(tache_id, parametres):
    """
    Phase 17 — Suppression définitive BATCH de plusieurs médias AzuraCast.

    Même logique que executer_azura_delete_media (Phase 3), appliquée à une
    liste de song_ids, avec deux optimisations batch :
      • UNE seule requête SQL pour lire tous les songs RadioDJ ;
      • UN seul appel api.list_media_all() pour résoudre tous les media_ids
        (passe 1 : path_exact ; passe 2 : artist_title normalisé).

    Parametres attendus :
      - song_ids: liste d'IDs RadioDJ (obligatoire, non vide)
      - station_id: ID de la station AzuraCast (défaut: 7)

    Un échec sur un titre n'interrompt pas la suite : chaque média supprimé
    avec succès voit son flag RadioDJ mis à jour → AZURA_REMOVED_S{station_id}
    (mise à jour groupée en fin de traitement), et un résumé OK/erreurs est
    écrit dans le journal de la tâche.

    RadioDJ n'est PAS affecté — les fichiers sources restent intacts.
    """
    song_ids = parametres.get('song_ids')
    station_id = _resoudre_station_id_tache(tache_id, parametres, 'executer_azura_delete_media_batch')  # Hotfix 2026.11.21-C

    if not isinstance(song_ids, list) or not song_ids:
        logger(tache_id, "ERREUR: song_ids (liste non vide) obligatoire.")
        logger(tache_id, "=== TERMINÉ === (paramètres manquants)")
        return

    try:
        station_id = int(station_id)
    except (ValueError, TypeError):
        station_id = _DEFAULT_STATION_ID

    logger(tache_id, "=== DÉBUT SUPPRESSION BATCH MÉDIAS AZURACAST (PHASE 17) ===")
    logger(tache_id, f"Titres à supprimer : {len(song_ids)}")
    logger(tache_id, f"Station : {station_id}")

    api = get_azura_api(station_id)
    if not api:
        logger(tache_id, "ERREUR FATALE: Module azuracast_api non disponible.")
        logger(tache_id, "=== TERMINÉ === (module API indisponible)")
        return

    nb_ok = 0
    nb_erreurs = 0
    ids_flags_ok = []  # song_ids supprimés avec succès → flag AZURA_REMOVED_S*

    try:
        # ── 1. Lire tous les songs RadioDJ en une seule requête ──
        song_ids_int = []
        for sid in song_ids:
            try:
                sid_int = int(sid)
            except (ValueError, TypeError):
                logger(tache_id, f"[IGNORÉ] song_id invalide : {sid}")
                nb_erreurs += 1
                continue
            if sid_int > 0 and sid_int not in song_ids_int:
                song_ids_int.append(sid_int)

        if not song_ids_int:
            logger(tache_id, "ERREUR: aucun song_id valide dans la liste.")
            logger(tache_id, "=== TERMINÉ === (paramètres invalides)")
            return

        placeholders = ', '.join(['%s'] * len(song_ids_int))
        db = pymysql.connect(**DB_CONFIG)
        cursor = db.cursor(pymysql.cursors.DictCursor)
        cursor.execute(
            f"SELECT ID, artist, title, `path` FROM radiodb.songs WHERE ID IN ({placeholders})",
            tuple(song_ids_int)
        )
        songs = {row['ID']: row for row in cursor.fetchall()}
        cursor.close()
        db.close()

        # ── 2. Charger la liste des médias AzuraCast UNE seule fois ──
        all_media = api.list_media_all()
        rows = all_media if isinstance(all_media, list) else all_media.get('rows', [])
        logger(tache_id, f"Recherche dans {len(rows)} médias AzuraCast...")

        # Index basename (minuscule) → media_id pour la passe 1 (path_exact)
        index_basename = {}
        for m in rows:
            azura_path = m.get('path', '') or ''
            basename_azura = azura_path.rsplit('/', 1)[-1] if '/' in azura_path else azura_path
            index_basename.setdefault(basename_azura.lower().strip(), m.get('id'))

        # ── 3. Traiter chaque titre — un échec n'interrompt pas la suite ──
        for song_id in song_ids_int:
            song = songs.get(song_id)
            if not song:
                logger(tache_id, f"[ERREUR] Song RadioDJ {song_id} introuvable en base.")
                nb_erreurs += 1
                continue

            artist = song.get('artist', '') or ''
            title = song.get('title', '') or ''
            song_path = song.get('path', '') or ''

            # Résolution media_id : passe 1 path_exact, passe 2 artist_title
            basename_radiodj = song_path.rsplit('\\', 1)[-1] if '\\' in song_path else song_path.rsplit('/', 1)[-1]
            media_id = index_basename.get(basename_radiodj.lower().strip())
            methode_match = 'path_exact'

            if not media_id and artist and title:
                cle_radiodj = normaliser_pour_recherche(f"{artist} - {title}")
                for m in rows:
                    azura_artist = m.get('artist', '') or ''
                    azura_title = m.get('title', '') or ''
                    if azura_artist and azura_title:
                        cle_azura = normaliser_pour_recherche(f"{azura_artist} - {azura_title}")
                        if cle_radiodj == cle_azura:
                            media_id = m.get('id')
                            methode_match = 'artist_title_normalized'
                            break

            if not media_id:
                logger(tache_id, f"[ERREUR] Aucun média AzuraCast trouvé pour '{artist} - {title}' (song_id={song_id})")
                nb_erreurs += 1
                continue

            # Suppression (cascade fichier + DB + associations playlists)
            try:
                api.delete_media(media_id)
                logger(tache_id, f"[OK] {artist} - {title} → média {media_id} supprimé ({methode_match})")
            except AzuraCastAPIError as e:
                logger(tache_id, f"[ERREUR API] {artist} - {title} (média {media_id}) : {e}")
                nb_erreurs += 1
                continue
            except Exception as e:
                logger(tache_id, f"[ERREUR INATTENDUE] {artist} - {title} (média {media_id}) : {type(e).__name__}: {e}")
                nb_erreurs += 1
                continue

            nb_ok += 1
            ids_flags_ok.append(song_id)

        # ── 4. Mise à jour groupée des flags RadioDJ → AZURA_REMOVED_S* ──
        if ids_flags_ok:
            try:
                nouveau_flag = f'AZURA_REMOVED_S{station_id}'
                ph_flags = ', '.join(['%s'] * len(ids_flags_ok))
                db = pymysql.connect(**DB_CONFIG)
                cursor = db.cursor()
                cursor.execute(
                    f"UPDATE radiodb.songs SET comments = %s WHERE ID IN ({ph_flags})",
                    (nouveau_flag, *ids_flags_ok)
                )
                db.commit()
                cursor.close()
                db.close()
                logger(tache_id, f"[OK] Flags RadioDJ mis à jour : {nouveau_flag} ({len(ids_flags_ok)} titre(s))")
                # Phase 21.3 — mapping invalidé + miroir à régénérer
                if ROTATION_MODULE_DISPONIBLE:
                    try:
                        _res_batch = ResolveurMapping(DB_CONFIG)
                        for _sid_b in ids_flags_ok:
                            _res_batch.invalider_correspondance(
                                song_id=_sid_b, station_id=station_id,
                                raison='azura_deleted')
                    except Exception:
                        pass
                    try:
                        demander_regen_miroir(DB_CONFIG,
                                              f'delete_media_batch_s{station_id}')
                    except Exception:
                        pass
            except Exception as e:
                logger(tache_id, f"[WARN] Médias supprimés mais mise à jour des flags RadioDJ échouée : {e}")

        # ── 5. Résumé ──
        logger(tache_id, f"=== RÉSUMÉ : {nb_ok} supprimé(s), {nb_erreurs} en erreur sur {len(song_ids_int)} ===")
        logger(tache_id, "=== TERMINÉ === (suppression batch)")

    except Exception as e:
        logger(tache_id, f"[ERREUR INATTENDUE] {type(e).__name__}: {e}")
        logger(tache_id, "=== TERMINÉ === (erreur)")


# ═══════════════════════════════════════════════════════════════════════
# PHASE 1 (améliorée) — Lister les playlists d'un média pour le dropdown
# ═══════════════════════════════════════════════════════════════════════

def executer_get_media_playlists(tache_id, parametres):
    """
    Phase 1 (améliorée) — Récupère la liste des playlists AzuraCast
    auxquelles appartient un titre (identifié par song_id_radiodj).

    Stocke le résultat dans taches_planifiees.log_resultat pour que le
    dashboard puisse le récupérer via /lire_log_push?task_id=X.

    Parametres attendus :
      - song_id_radiodj: ID du song dans RadioDJ (obligatoire)
      - station_id: ID de la station AzuraCast (défaut: 7)

    Le résultat (JSON) est stocké dans log_resultat avec un marqueur
    __RESULT__ pour être parsé par le dashboard.
    """
    song_id_radiodj = parametres.get('song_id_radiodj')
    station_id = _resoudre_station_id_tache(tache_id, parametres, 'executer_get_media_playlists')  # Hotfix 2026.11.21-C

    if not song_id_radiodj:
        logger(tache_id, "ERREUR: song_id_radiodj obligatoire.")
        logger(tache_id, "=== TERMINÉ === (paramètres manquants)")
        return

    try:
        station_id = int(station_id)
    except (ValueError, TypeError):
        station_id = _DEFAULT_STATION_ID

    logger(tache_id, f"=== DÉBUT GET MEDIA PLAYLISTS ===")
    logger(tache_id, f"Song RadioDJ ID: {song_id_radiodj}")
    logger(tache_id, f"Station: {station_id}")

    api = get_azura_api(station_id)
    if not api:
        logger(tache_id, "ERREUR FATALE: Module azuracast_api non disponible.")
        logger(tache_id, "=== TERMINÉ === (module API indisponible)")
        return

    try:
        # 1. Lire le song RadioDJ pour récupérer artist + title + path
        db = pymysql.connect(**DB_CONFIG)
        cursor = db.cursor(pymysql.cursors.DictCursor)
        cursor.execute(
            "SELECT ID, artist, title, `path` FROM radiodb.songs WHERE ID = %s",
            (song_id_radiodj,)
        )
        song = cursor.fetchone()
        cursor.close()
        db.close()

        if not song:
            logger(tache_id, f"ERREUR: Song RadioDJ {song_id_radiodj} introuvable.")
            logger(tache_id, "=== TERMINÉ === (song introuvable)")
            return

        artist = song.get('artist', '') or ''
        title = song.get('title', '') or ''
        song_path = song.get('path', '') or ''
        logger(tache_id, f"Song RadioDJ: {artist} - {title}")

        # 2. Lister tous les médias AzuraCast et chercher un match
        all_media = api.list_media_all()
        rows = all_media if isinstance(all_media, list) else all_media.get('rows', [])
        logger(tache_id, f"Recherche dans {len(rows)} médias AzuraCast...")

        # Extraire basename du path RadioDJ (format Windows)
        basename_radiodj = song_path.rsplit('\\', 1)[-1] if '\\' in song_path else song_path.rsplit('/', 1)[-1]
        basename_radiodj_lower = basename_radiodj.lower().strip()

        media_id_trouve = None

        # Passe 1 : matching par basename exact
        for m in rows:
            azura_path = m.get('path', '') or ''
            basename_azura = azura_path.rsplit('/', 1)[-1] if '/' in azura_path else azura_path
            if basename_azura.lower().strip() == basename_radiodj_lower:
                media_id_trouve = m.get('id')
                break

        # Passe 2 : matching par artist+title normalisé
        if not media_id_trouve and artist and title:
            cle_radiodj = normaliser_pour_recherche(f"{artist} - {title}")
            for m in rows:
                azura_artist = m.get('artist', '') or ''
                azura_title = m.get('title', '') or ''
                if azura_artist and azura_title:
                    cle_azura = normaliser_pour_recherche(f"{azura_artist} - {azura_title}")
                    if cle_radiodj == cle_azura:
                        media_id_trouve = m.get('id')
                        break

        if not media_id_trouve:
            logger(tache_id, f"ERREUR: Aucun média AzuraCast trouvé pour '{artist} - {title}' (song_id={song_id_radiodj})")
            # Stocker un résultat vide pour que le dashboard sache
            result_json = json.dumps({'playlists': [], 'media_id': None, 'error': 'not_found'})
            _store_task_result(tache_id, result_json)
            logger(tache_id, "=== TERMINÉ === (media_id non résolu)")
            return

        logger(tache_id, f"[OK] media_id trouvé: {media_id_trouve}")

        # 3. Récupérer les playlists du média
        media_details = api.get_media(media_id_trouve)
        playlists = []
        for p in media_details.get('playlists', []):
            if isinstance(p, dict):
                playlist_info = {
                    'id': p.get('id'),
                    'name': p.get('name', f"Playlist {p.get('id')}"),
                    'folder': p.get('folder'),  # null si playlist directe
                    'is_folder_based': bool(p.get('folder')),
                    'count': p.get('count', 0)
                }
                playlists.append(playlist_info)

        # ── Hotfix 2026.11.21-A : filtrer les playlists par la station demandée ──
        # GET /station/{s}/file/{id} renvoie toutes les playlists du média, y compris
        # celles d'une autre station (API permissive en lecture cross-station). Le
        # dropdown du dashboard ne doit proposer que les playlists de la station
        # sélectionnée, sinon le retrait part sur la mauvaise station.
        try:
            _pl_station = api.list_playlists() or []
            _ids_station = set()
            for _pl in _pl_station:
                try:
                    _ids_station.add(int(_pl.get('id')))
                except (TypeError, ValueError):
                    continue
            if _ids_station:
                _hors_station = [p for p in playlists if p['id'] not in _ids_station]
                if _hors_station:
                    playlists = [p for p in playlists if p['id'] in _ids_station]
                    logger(tache_id, f"[INFO] {len(_hors_station)} playlist(s) hors station {station_id} filtrée(s) "
                                     f"du dropdown: {[p['id'] for p in _hors_station]}")
                    if not playlists:
                        logger(tache_id, f"[INFO] Le titre n'a AUCUNE playlist dans la station {station_id} "
                                         f"(toutes ses playlists sont sur une autre station) — retrait impossible ici.")
                    else:
                        logger(tache_id, f"[INFO] Le média {media_id_trouve} a des playlists sur plusieurs stations — "
                                         f"seules celles de la station {station_id} sont proposées.")
        except Exception as _e:
            logger(tache_id, f"[ATTENTION] Filtrage playlists par station impossible: {_e}")

        logger(tache_id, f"[OK] {len(playlists)} playlist(s) trouvée(s) pour le média {media_id_trouve}")
        for p in playlists:
            type_str = "folder-based" if p['is_folder_based'] else "directe"
            logger(tache_id, f"  - ID {p['id']}: {p['name']} ({type_str})")

        # 4. Stocker le résultat pour le dashboard
        result_json = json.dumps({
            'playlists': playlists,
            'media_id': media_id_trouve,
            'song_id_radiodj': song_id_radiodj,
            'station_id': station_id
        })
        _store_task_result(tache_id, result_json)

        logger(tache_id, "=== TERMINÉ === (succès)")

    except AzuraCastAPIError as e:
        logger(tache_id, f"[ERREUR API] {e}")
        logger(tache_id, "=== TERMINÉ === (erreur API)")
    except Exception as e:
        logger(tache_id, f"[ERREUR INATTENDUE] {type(e).__name__}: {e}")
        logger(tache_id, "=== TERMINÉ === (erreur)")


def _store_task_result(tache_id, result_json):
    """Stocke un résultat JSON dans taches_planifiees.log_resultat."""
    try:
        db = pymysql.connect(**DB_CONFIG)
        cursor = db.cursor()
        # Utiliser le marqueur __RESULT__ pour que le dashboard le reconnaisse
        cursor.execute(
            "UPDATE taches_planifiees SET log_resultat = %s WHERE id = %s",
            (f"__RESULT__{result_json}", tache_id)
        )
        db.commit()
        cursor.close()
        db.close()
    except Exception as e:
        print(f"[Tâche {tache_id}] Erreur stockage résultat: {e}")


# ═══════════════════════════════════════════════════════════════════════
# PHASE 1.5 — Affichage des playlists dans le push preview
# ═══════════════════════════════════════════════════════════════════════

def executer_get_batch_media_playlists(tache_id, parametres):
    """
    Phase 1.5 — Récupère les playlists AzuraCast pour MULTIPLE titres en une seule fois.
    Optimisation : 1 seul appel api.list_media_all() pour tous les titres.
    """
    song_ids = parametres.get('song_ids', [])
    station_id = _resoudre_station_id_tache(tache_id, parametres, 'executer_get_batch_media_playlists')  # Hotfix 2026.11.21-C

    if not song_ids:
        logger(tache_id, "ERREUR: song_ids obligatoire.")
        logger(tache_id, "=== TERMINÉ === (paramètres manquants)")
        return

    try:
        station_id = int(station_id)
    except (ValueError, TypeError):
        station_id = _DEFAULT_STATION_ID

    logger(tache_id, f"=== DÉBUT GET BATCH MEDIA PLAYLISTS ===")
    logger(tache_id, f"Titres à traiter: {len(song_ids)}")
    logger(tache_id, f"Station: {station_id}")

    api = get_azura_api(station_id)
    if not api:
        logger(tache_id, "ERREUR FATALE: Module azuracast_api non disponible.")
        logger(tache_id, "=== TERMINÉ === (module API indisponible)")
        return

    try:
        # 1. Lire tous les songs RadioDJ en une seule requête
        song_ids_int = [int(sid) for sid in song_ids if sid]
        placeholders = ','.join(['%s'] * len(song_ids_int))

        db = pymysql.connect(**DB_CONFIG)
        cursor = db.cursor(pymysql.cursors.DictCursor)
        cursor.execute(
            f"SELECT ID, artist, title, `path` FROM radiodb.songs WHERE ID IN ({placeholders})",
            song_ids_int
        )
        songs = cursor.fetchall()
        cursor.close()
        db.close()

        logger(tache_id, f"Songs RadioDJ trouvés: {len(songs)}/{len(song_ids_int)}")

        if not songs:
            logger(tache_id, "ERREUR: Aucun song RadioDJ trouvé.")
            result_json = json.dumps({'results': [], 'error': 'no_songs_found'})
            _store_task_result(tache_id, result_json)
            logger(tache_id, "=== TERMINÉ === (aucun song trouvé)")
            return

        # 2. Appeler api.list_media_all() UNE SEULE FOIS
        all_media = api.list_media_all()
        rows = all_media if isinstance(all_media, list) else all_media.get('rows', [])
        logger(tache_id, f"Médias AzuraCast récupérés: {len(rows)}")

        # 3. Construire 2 index pour lookup rapide O(1)
        index_by_basename = {}
        index_by_artist_title = {}

        for m in rows:
            azura_path = m.get('path', '') or ''
            basename_azura = azura_path.rsplit('/', 1)[-1] if '/' in azura_path else azura_path
            basename_lower = basename_azura.lower().strip()
            if basename_lower:
                index_by_basename[basename_lower] = m

            azura_artist = m.get('artist', '') or ''
            azura_title = m.get('title', '') or ''
            if azura_artist and azura_title:
                cle = normaliser_pour_recherche(f"{azura_artist} - {azura_title}")
                if cle:
                    index_by_artist_title[cle] = m

        logger(tache_id, f"Index construits: {len(index_by_basename)} basenames, {len(index_by_artist_title)} artist+title")

        # 4. Pour chaque song, résoudre media_id et récupérer playlists
        results = []
        nb_trouves = 0
        nb_non_trouves = 0

        for song in songs:
            song_id = song.get('ID')
            artist = song.get('artist', '') or ''
            title = song.get('title', '') or ''
            song_path = song.get('path', '') or ''

            # Passe 1 : path_exact
            basename_radiodj = song_path.rsplit('\\', 1)[-1] if '\\' in song_path else song_path.rsplit('/', 1)[-1]
            basename_lower = basename_radiodj.lower().strip()

            media = index_by_basename.get(basename_lower)

            # Passe 2 : artist_title_normalized
            if not media and artist and title:
                cle = normaliser_pour_recherche(f"{artist} - {title}")
                media = index_by_artist_title.get(cle)

            if media:
                media_id = media.get('id')
                playlists_raw = media.get('playlists', [])
                playlists = []
                for p in playlists_raw:
                    if isinstance(p, dict):
                        playlists.append({
                            'id': p.get('id'),
                            'name': p.get('name', f"Playlist {p.get('id')}"),
                            'folder': p.get('folder'),
                            'is_folder_based': bool(p.get('folder')),
                            'count': p.get('count', 0)
                        })
                results.append({
                    'song_id': song_id,
                    'media_id': media_id,
                    'playlists': playlists
                })
                nb_trouves += 1
            else:
                results.append({
                    'song_id': song_id,
                    'media_id': None,
                    'playlists': []
                })
                nb_non_trouves += 1

        logger(tache_id, f"[OK] {nb_trouves} titre(s) trouvés, {nb_non_trouves} non trouvé(s)")

        # 5. Stocker le résultat
        result_json = json.dumps({'results': results})
        _store_task_result(tache_id, result_json)

        logger(tache_id, "=== TERMINÉ === (succès)")

    except AzuraCastAPIError as e:
        logger(tache_id, f"[ERREUR API] {e}")
        logger(tache_id, "=== TERMINÉ === (erreur API)")
    except Exception as e:
        logger(tache_id, f"[ERREUR INATTENDUE] {type(e).__name__}: {e}")
        logger(tache_id, "=== TERMINÉ === (erreur)")


# ═══════════════════════════════════════════════════════════════════════
# PHASE 2 — Retrait BATCH de plusieurs titres d'une playlist AzuraCast
# ═══════════════════════════════════════════════════════════════════════

def executer_azura_remove_from_playlist_batch(tache_id, parametres):
    """
    Phase 2 — Retire plusieurs médias d'une playlist AzuraCast en une seule tâche.

    Optimisation vs Phase 1 (1 tâche par retrait) :
      - 1 seule lecture DB pour tous les songs RadioDJ (WHERE ID IN (...))
      - 1 seul appel api.list_media_all() partagé pour la résolution media_id

    Parametres attendus :
      - song_ids: liste d'IDs RadioDJ (obligatoire, non vide)
      - playlist_id: ID de la playlist AzuraCast à retirer (obligatoire)
      - station_id: ID de la station AzuraCast (défaut: 7)

    Workflow :
      1. Lecture groupée des songs RadioDJ (WHERE ID IN (...))
      2. Appel unique à api.list_media_all() puis construction d'un index
         {basename_lower: media} pour lookup O(1)
      3. Pour chaque song_id :
         a. Résoudre media_id (path_exact puis artist_title_normalized)
         b. Appeler api.remove_media_from_playlist(media_id, playlist_id)
         c. Re-fetch du média pour vérifier les playlists restantes
         d. Programmer la mise à jour du flag RadioDJ
      4. Mise à jour batch des flags RadioDJ (AZURA_ACTIVE_S* si encore dans
         au moins une playlist, AZURA_RETIRED_S* sinon)
      5. Logger le progress (X/N traités)
    """
    song_ids = parametres.get('song_ids') or []
    playlist_id = parametres.get('playlist_id')
    station_id = _resoudre_station_id_tache(tache_id, parametres, 'executer_azura_remove_from_playlist_batch')  # Hotfix 2026.11.21-C

    # ── Validation des paramètres ──
    if not playlist_id:
        logger(tache_id, "ERREUR: playlist_id obligatoire.")
        logger(tache_id, "=== TERMINÉ === (paramètres manquants)")
        return

    try:
        station_id = int(station_id)
    except (ValueError, TypeError):
        station_id = _DEFAULT_STATION_ID

    # Normaliser song_ids en liste d'entiers (dédoublonner + filtrer les nuls)
    if not isinstance(song_ids, (list, tuple)):
        logger(tache_id, f"ERREUR: song_ids doit être une liste (reçu: {type(song_ids).__name__}).")
        logger(tache_id, "=== TERMINÉ === (paramètres invalides)")
        return

    song_ids_int = []
    seen = set()
    for sid in song_ids:
        try:
            sid_int = int(sid)
        except (ValueError, TypeError):
            continue
        if sid_int <= 0 or sid_int in seen:
            continue
        seen.add(sid_int)
        song_ids_int.append(sid_int)

    if not song_ids_int:
        logger(tache_id, "ERREUR: song_ids vide ou invalide.")
        logger(tache_id, "=== TERMINÉ === (paramètres insuffisants)")
        return

    total = len(song_ids_int)
    logger(tache_id, "=== DÉBUT RETRAIT BATCH PLAYLIST ===")
    logger(tache_id, f"Playlist ID: {playlist_id}")
    logger(tache_id, f"Station: {station_id}")
    logger(tache_id, f"Titres à traiter: {total}")

    api = get_azura_api(station_id)
    if not api:
        logger(tache_id, "ERREUR FATALE: Module azuracast_api non disponible.")
        logger(tache_id, "=== TERMINÉ === (module API indisponible)")
        return

    # ── Hotfix 2026.11.21-A : valider que la playlist appartient à la station ──
    # Même garde-fou que le retrait unitaire : l'API AzuraCast est permissive en
    # lecture cross-station et un PUT cross-station est sans effet silencieux.
    try:
        _pl_station = api.list_playlists() or []
        _ids_station = set()
        for _pl in _pl_station:
            try:
                _ids_station.add(int(_pl.get('id')))
            except (TypeError, ValueError):
                continue
        if _ids_station and int(playlist_id) not in _ids_station:
            logger(tache_id, f"ERREUR: La playlist {playlist_id} n'appartient pas à la station {station_id}.")
            logger(tache_id, f"Playlists connues de la station {station_id} : {sorted(_ids_station)}")
            logger(tache_id, "Cause probable: playlist résolue sur une autre station (mismatch station sélectionnée).")
            logger(tache_id, "=== TERMINÉ === (playlist hors station)")
            return
    except Exception as _e:
        logger(tache_id, f"[ATTENTION] Validation station de la playlist impossible: {_e} — poursuite sans ce garde-fou.")

    # ── 1. Lecture groupée des songs RadioDJ ──
    songs_map = {}  # {song_id: {'artist':..., 'title':..., 'path':...}}
    try:
        db = pymysql.connect(**DB_CONFIG)
        cursor = db.cursor(pymysql.cursors.DictCursor)
        placeholders = ','.join(['%s'] * len(song_ids_int))
        cursor.execute(
            f"SELECT ID, artist, title, `path` FROM radiodb.songs WHERE ID IN ({placeholders})",
            tuple(song_ids_int)
        )
        for row in cursor.fetchall():
            songs_map[int(row['ID'])] = {
                'artist': row.get('artist', '') or '',
                'title': row.get('title', '') or '',
                'path': row.get('path', '') or '',
            }
        cursor.close()
        db.close()
    except Exception as e:
        logger(tache_id, f"ERREUR: Impossible de lire les songs RadioDJ: {e}")
        logger(tache_id, "=== TERMINÉ === (erreur DB)")
        return

    logger(tache_id, f"Songs RadioDJ lus en base: {len(songs_map)}/{total}")
    songs_manquants = [sid for sid in song_ids_int if sid not in songs_map]
    if songs_manquants:
        logger(tache_id, f"[WARN] {len(songs_manquants)} song(s) introuvable(s) en base: {songs_manquants}")

    # ── 2. Appel UNIQUE à list_media() + construction de l'index ──
    try:
        all_media = api.list_media_all()
        rows_media = all_media if isinstance(all_media, list) else all_media.get('rows', [])
        logger(tache_id, f"list_media() — {len(rows_media)} média(s) AzuraCast récupérés")
    except AzuraCastAPIError as e:
        logger(tache_id, f"[ERREUR API] list_media(): {e}")
        logger(tache_id, "=== TERMINÉ === (erreur API)")
        return
    except Exception as e:
        logger(tache_id, f"[ERREUR INATTENDUE] list_media(): {type(e).__name__}: {e}")
        logger(tache_id, "=== TERMINÉ === (erreur)")
        return

    # Index {basename_lower: media} pour lookup rapide par path
    index_by_basename = {}
    # Index normalisé {artist+title normalisé: media} pour fallback
    index_by_artist_title = {}
    for m in rows_media:
        azura_path = m.get('path', '') or ''
        basename_azura = azura_path.rsplit('/', 1)[-1] if '/' in azura_path else azura_path
        key_basename = basename_azura.lower().strip()
        if key_basename and key_basename not in index_by_basename:
            index_by_basename[key_basename] = m
        azura_artist = m.get('artist', '') or ''
        azura_title = m.get('title', '') or ''
        if azura_artist and azura_title:
            key_at = normaliser_pour_recherche(f"{azura_artist} - {azura_title}")
            if key_at and key_at not in index_by_artist_title:
                index_by_artist_title[key_at] = m

    logger(tache_id, f"Index construit: {len(index_by_basename)} par basename, "
                     f"{len(index_by_artist_title)} par artist+title")

    # ── 3. Boucle de traitement : résolution + retrait + re-fetch ──
    #        On accumule les mises à jour de flag pour les faire en batch à la fin.
    updates_flag = []  # liste de tuples (song_id, nouveau_flag)
    nb_ok = 0          # retraits effectifs
    nb_no_change = 0   # déjà absent de la playlist
    nb_non_resolus = 0 # media_id introuvable
    nb_erreurs = 0     # erreurs API/autre pendant le retrait

    for i, song_id in enumerate(song_ids_int, start=1):
        song = songs_map.get(song_id)
        if not song:
            logger(tache_id, f"[{i}/{total}] song_id={song_id} — introuvable en base, ignoré")
            nb_non_resolus += 1
            continue

        artist = song['artist']
        title = song['title']
        song_path = song['path']

        # Résolution media_id
        media_trouve = None
        methode_match = None

        # Passe 1 : basename exact
        basename_radiodj = song_path.rsplit('\\', 1)[-1] if '\\' in song_path else song_path.rsplit('/', 1)[-1]
        key_b = basename_radiodj.lower().strip()
        if key_b:
            m = index_by_basename.get(key_b)
            if m is not None:
                media_trouve = m
                methode_match = 'path_exact'

        # Passe 2 : artist+title normalisé
        if media_trouve is None and artist and title:
            key_at = normaliser_pour_recherche(f"{artist} - {title}")
            if key_at:
                m = index_by_artist_title.get(key_at)
                if m is not None:
                    media_trouve = m
                    methode_match = 'artist_title_normalized'

        if media_trouve is None:
            logger(tache_id, f"[{i}/{total}] song_id={song_id} — NON résolu "
                             f"({artist} - {title})")
            nb_non_resolus += 1
            continue

        media_id = media_trouve.get('id')
        if not media_id:
            logger(tache_id, f"[{i}/{total}] song_id={song_id} — media_id vide, ignoré")
            nb_non_resolus += 1
            continue

        # Appel API : retirer le média de la playlist
        try:
            result = api.remove_media_from_playlist(media_id, playlist_id)
            if isinstance(result, dict) and result.get('status') == 'no_change':
                logger(tache_id, f"[{i}/{total}] song_id={song_id} (media {media_id}) — "
                                 f"aucun changement ({result.get('message', '')})")
                nb_no_change += 1
            else:
                logger(tache_id, f"[{i}/{total}] song_id={song_id} (media {media_id}) — "
                                 f"retiré de la playlist {playlist_id} "
                                 f"[match: {methode_match}]")
                nb_ok += 1
        except AzuraCastAPIError as e:
            logger(tache_id, f"[{i}/{total}] song_id={song_id} (media {media_id}) — "
                             f"ERREUR API retrait: {e}")
            nb_erreurs += 1
            continue
        except Exception as e:
            logger(tache_id, f"[{i}/{total}] song_id={song_id} (media {media_id}) — "
                             f"ERREUR inattendue retrait: {type(e).__name__}: {e}")
            nb_erreurs += 1
            continue

        # Re-fetch du média pour vérifier les playlists restantes (vraie liste API)
        try:
            media_apres = api.get_media(media_id)
            real_playlists = []
            for p in media_apres.get('playlists', []):
                if isinstance(p, dict):
                    pid = p.get('id')
                    if pid is not None:
                        real_playlists.append(int(pid))
                elif isinstance(p, int):
                    real_playlists.append(p)
            if real_playlists:
                nouveau_flag = f'AZURA_ACTIVE_S{station_id}'
                logger(tache_id, f"         → encore dans {len(real_playlists)} playlist(s): {real_playlists}")
            else:
                nouveau_flag = f'AZURA_RETIRED_S{station_id}'
                logger(tache_id, f"         → plus dans aucune playlist")
            updates_flag.append((song_id, nouveau_flag))
        except AzuraCastAPIError as e:
            logger(tache_id, f"         → [WARN] re-fetch impossible: {e} (flag non mis à jour)")
        except Exception as e:
            logger(tache_id, f"         → [WARN] re-fetch inattendu: {type(e).__name__}: {e}")

    logger(tache_id, f"Boucle terminée — OK: {nb_ok}, no_change: {nb_no_change}, "
                     f"non résolus: {nb_non_resolus}, erreurs: {nb_erreurs}")

    # ── 4. Mise à jour BATCH des flags RadioDJ ──
    if updates_flag:
        try:
            db = pymysql.connect(**DB_CONFIG)
            cursor = db.cursor()
            for song_id, flag in updates_flag:
                try:
                    cursor.execute(
                        "UPDATE radiodb.songs SET comments = %s WHERE ID = %s",
                        (flag, song_id)
                    )
                except Exception as e:
                    logger(tache_id, f"[WARN] maj flag song {song_id} → {flag} échoué: {e}")
            db.commit()
            cursor.close()
            db.close()
            logger(tache_id, f"[OK] {len(updates_flag)} flag(s) RadioDJ mis à jour (batch)")
            # Phase 21.3 — flags changés → miroir à régénérer
            if ROTATION_MODULE_DISPONIBLE:
                try:
                    demander_regen_miroir(DB_CONFIG,
                                          f'retrait_playlist_batch_s{station_id}')
                except Exception:
                    pass
        except Exception as e:
            logger(tache_id, f"[ERREUR] maj batch flags RadioDJ: {e}")
    else:
        logger(tache_id, "Aucun flag RadioDJ à mettre à jour.")

    # ── 5. Récapitulatif final ──
    logger(tache_id, "=== RÉCAPITULATIF ===")
    logger(tache_id, f"Titres traités: {total}")
    logger(tache_id, f"Retraits effectifs: {nb_ok}")
    logger(tache_id, f"Aucun changement: {nb_no_change}")
    logger(tache_id, f"Médias non résolus: {nb_non_resolus}")
    logger(tache_id, f"Erreurs: {nb_erreurs}")
    logger(tache_id, f"Flags mis à jour: {len(updates_flag)}")
    logger(tache_id, "=== TERMINÉ === (succès)")


# ═══════════════════════════════════════════════════════════════════════
# LOT 21.2 — Opérations "retour" complémentaires (R2 move / R4 empty / R5 rename)
# Implémentation conforme à ETUDE_API_AZURACAST_RETOUR.md (§2.2/§2.4/§2.5).
# RadioDJ = référence ultime : aucune de ces opérations ne modifie RadioDJ.
# ═══════════════════════════════════════════════════════════════════════

def executer_azura_move_media(tache_id, parametres):
    """
    Lot 21.2 (R2) — Déplace un média d'une playlist AzuraCast à une autre.

    Parametres attendus :
      - from_playlist_id: ID de la playlist source (obligatoire)
      - to_playlist_id:   ID de la playlist cible (obligatoire, ≠ source)
      - media_id:         ID du média AzuraCast (optionnel)
      - song_id_radiodj:  ID RadioDJ (optionnel — résolution media_id sinon)
      - station_id:       ID de la station (résolu via _resoudre_station_id_tache)

    Workflow :
      1. Résoudre media_id (cache mapping 21.3 → list_media_all)
      2. Valider que source et cible appartiennent à la station (garde 2026.11.21-A)
      3. Appeler api.move_media_between_playlists(media_id, from, to)
         (re-lecture de vérification intégrée, garde folder-based)
      4. Journal 'move' + regen miroir
    Le flag RadioDJ ne change pas : le média reste dans au moins une playlist.
    """
    from_playlist_id = parametres.get('from_playlist_id')
    to_playlist_id = parametres.get('to_playlist_id')
    media_id = parametres.get('media_id')
    song_id_radiodj = parametres.get('song_id_radiodj')
    station_id = _resoudre_station_id_tache(tache_id, parametres, 'executer_azura_move_media')

    if not from_playlist_id or not to_playlist_id:
        logger(tache_id, "ERREUR: from_playlist_id et to_playlist_id obligatoires.")
        logger(tache_id, "=== TERMINÉ === (paramètres manquants)")
        return

    try:
        station_id = int(station_id)
    except (ValueError, TypeError):
        station_id = _DEFAULT_STATION_ID

    logger(tache_id, "=== DÉBUT DÉPLACEMENT PLAYLIST → PLAYLIST ===")
    logger(tache_id, f"De: playlist {from_playlist_id} → Vers: playlist {to_playlist_id}")
    logger(tache_id, f"Station: {station_id}")

    api = get_azura_api(station_id)
    if not api:
        logger(tache_id, "ERREUR FATALE: Module azuracast_api non disponible.")
        logger(tache_id, "=== TERMINÉ === (module API indisponible)")
        return

    try:
        if not media_id or int(media_id) == 0:
            media_id = _resoudre_media_id_azura(tache_id, api, song_id_radiodj,
                                                station_id=station_id)
            if not media_id:
                logger(tache_id, "=== TERMINÉ === (media_id non résolu)")
                return
        media_id = int(media_id)
        logger(tache_id, f"Média AzuraCast ID: {media_id}")

        # Garde station (cf. Hotfix 2026.11.21-A) : source ET cible doivent
        # appartenir à la station demandée (playlists homonymes cross-station).
        try:
            _pl_station = api.list_playlists() or []
            _ids_station = set()
            for _pl in _pl_station:
                try:
                    _ids_station.add(int(_pl.get('id')))
                except (TypeError, ValueError):
                    continue
            _hors = []
            if _ids_station:
                for _pid in (int(from_playlist_id), int(to_playlist_id)):
                    if _pid not in _ids_station:
                        _hors.append(_pid)
            if _hors:
                logger(tache_id, f"ERREUR: playlist(s) {_hors} absente(s) de la station {station_id}.")
                logger(tache_id, f"Playlists connues de la station {station_id} : {sorted(_ids_station)}")
                logger(tache_id, "=== TERMINÉ === (playlist hors station)")
                return
        except Exception as _e:
            logger(tache_id, f"[ATTENTION] Validation station impossible: {_e} — poursuite sans ce garde-fou.")

        result = api.move_media_between_playlists(media_id, from_playlist_id,
                                                  to_playlist_id)

        if result.get('status') == 'no_change':
            logger(tache_id, f"[INFO] {result.get('message')}")
            logger(tache_id, "=== TERMINÉ === (aucun changement nécessaire)")
            return

        logger(tache_id, f"[OK] Média {media_id} déplacé : "
                         f"playlist {from_playlist_id} → playlist {to_playlist_id}")
        logger(tache_id, f"Playlists restantes (re-fetch API): "
                         f"{result.get('playlists_restantes')}")

        # Journal (type_op 'move' déjà dans l'ENUM) + regen miroir
        if ROTATION_MODULE_DISPONIBLE:
            try:
                _journaliser_rotation(DB_CONFIG, 'move',
                                      station_id=station_id,
                                      media_id_azura=media_id,
                                      song_id_radiodj=song_id_radiodj,
                                      triggered_by='manual',
                                      task_id=tache_id,
                                      details={'from_playlist_id': int(from_playlist_id),
                                               'to_playlist_id': int(to_playlist_id)})
            except Exception:
                pass  # journal non bloquant
            try:
                demander_regen_miroir(DB_CONFIG, f'move_media_s{station_id}')
            except Exception:
                pass

        logger(tache_id, "=== TERMINÉ === (succès)")

    except AzuraCastAPIError as e:
        logger(tache_id, f"[ERREUR API] {e}")
        logger(tache_id, "=== TERMINÉ === (erreur API)")
    except Exception as e:
        logger(tache_id, f"[ERREUR INATTENDUE] {type(e).__name__}: {e}")
        logger(tache_id, "=== TERMINÉ === (erreur)")


def executer_azura_move_media_batch(tache_id, parametres):
    """
    Lot 2026.11.30-A — Déplace plusieurs médias d'une playlist AzuraCast à
    une autre en une seule tâche (panneau Programmation — décision exploitant
    30/11). Miroir du retrait batch (Phase 2) pour l'opération R2 du lot 21.2.

    Parametres attendus :
      - song_ids:         liste d'IDs RadioDJ (obligatoire, non vide)
      - from_playlist_id: ID de la playlist source (obligatoire)
      - to_playlist_id:   ID de la playlist cible (obligatoire, ≠ source)
      - station_id:       ID de la station (résolu via _resoudre_station_id_tache)

    Workflow :
      1. Garde source ≠ cible + playlists source ET cible appartenant à la
         station (garde 2026.11.21-A)
      2. Lecture groupée des songs RadioDJ (WHERE ID IN (...))
      3. 1 seul appel api.list_media_all() partagé + index basename /
         artist+title (vs N déplacements unitaires : N × list_media_all évités)
      4. Pour chaque song_id : résolution media_id puis
         api.move_media_between_playlists (re-lecture de vérification intégrée) ;
         « déjà absent de la source » = no_change → ignoré [INFO]
      5. Journal 'move' par média déplacé + regen miroir UNIQUE si ≥ 1 déplacement
      6. Récapitulatif X/N — aucun flag RadioDJ modifié (le média reste dans
         au moins une playlist, même contrat que le déplacement unitaire)
    """
    song_ids = parametres.get('song_ids') or []
    from_playlist_id = parametres.get('from_playlist_id')
    to_playlist_id = parametres.get('to_playlist_id')
    station_id = _resoudre_station_id_tache(tache_id, parametres, 'executer_azura_move_media_batch')

    # ── Validation des paramètres ──
    if not from_playlist_id or not to_playlist_id:
        logger(tache_id, "ERREUR: from_playlist_id et to_playlist_id obligatoires.")
        logger(tache_id, "=== TERMINÉ === (paramètres manquants)")
        return
    try:
        from_playlist_id = int(from_playlist_id)
        to_playlist_id = int(to_playlist_id)
    except (ValueError, TypeError):
        logger(tache_id, "ERREUR: identifiants de playlists invalides.")
        logger(tache_id, "=== TERMINÉ === (paramètres invalides)")
        return
    if from_playlist_id == to_playlist_id:
        logger(tache_id, f"ERREUR: playlist source et cible identiques ({from_playlist_id}).")
        logger(tache_id, "=== TERMINÉ === (paramètres invalides)")
        return

    try:
        station_id = int(station_id)
    except (ValueError, TypeError):
        station_id = _DEFAULT_STATION_ID

    # Normaliser song_ids en liste d'entiers (dédoublonner + filtrer les nuls)
    if not isinstance(song_ids, (list, tuple)):
        logger(tache_id, f"ERREUR: song_ids doit être une liste (reçu: {type(song_ids).__name__}).")
        logger(tache_id, "=== TERMINÉ === (paramètres invalides)")
        return

    song_ids_int = []
    seen = set()
    for sid in song_ids:
        try:
            sid_int = int(sid)
        except (ValueError, TypeError):
            continue
        if sid_int <= 0 or sid_int in seen:
            continue
        seen.add(sid_int)
        song_ids_int.append(sid_int)

    if not song_ids_int:
        logger(tache_id, "ERREUR: song_ids vide ou invalide.")
        logger(tache_id, "=== TERMINÉ === (paramètres insuffisants)")
        return

    total = len(song_ids_int)
    logger(tache_id, "=== DÉBUT DÉPLACEMENT BATCH PLAYLIST → PLAYLIST ===")
    logger(tache_id, f"De: playlist {from_playlist_id} → Vers: playlist {to_playlist_id}")
    logger(tache_id, f"Station: {station_id}")
    logger(tache_id, f"Titres à traiter: {total}")

    api = get_azura_api(station_id)
    if not api:
        logger(tache_id, "ERREUR FATALE: Module azuracast_api non disponible.")
        logger(tache_id, "=== TERMINÉ === (module API indisponible)")
        return

    # ── Garde station (cf. Hotfix 2026.11.21-A) : source ET cible doivent
    #    appartenir à la station demandée (playlists homonymes cross-station). ──
    try:
        _pl_station = api.list_playlists() or []
        _ids_station = set()
        for _pl in _pl_station:
            try:
                _ids_station.add(int(_pl.get('id')))
            except (TypeError, ValueError):
                continue
        _hors = []
        if _ids_station:
            for _pid in (from_playlist_id, to_playlist_id):
                if _pid not in _ids_station:
                    _hors.append(_pid)
        if _hors:
            logger(tache_id, f"ERREUR: playlist(s) {_hors} absente(s) de la station {station_id}.")
            logger(tache_id, f"Playlists connues de la station {station_id} : {sorted(_ids_station)}")
            logger(tache_id, "=== TERMINÉ === (playlist hors station)")
            return
    except Exception as _e:
        logger(tache_id, f"[ATTENTION] Validation station impossible: {_e} — poursuite sans ce garde-fou.")

    # ── 1. Lecture groupée des songs RadioDJ ──
    songs_map = {}  # {song_id: {'artist':..., 'title':..., 'path':...}}
    try:
        db = pymysql.connect(**DB_CONFIG)
        cursor = db.cursor(pymysql.cursors.DictCursor)
        placeholders = ','.join(['%s'] * len(song_ids_int))
        cursor.execute(
            f"SELECT ID, artist, title, `path` FROM radiodb.songs WHERE ID IN ({placeholders})",
            tuple(song_ids_int)
        )
        for row in cursor.fetchall():
            songs_map[int(row['ID'])] = {
                'artist': row.get('artist', '') or '',
                'title': row.get('title', '') or '',
                'path': row.get('path', '') or '',
            }
        cursor.close()
        db.close()
    except Exception as e:
        logger(tache_id, f"ERREUR: Impossible de lire les songs RadioDJ: {e}")
        logger(tache_id, "=== TERMINÉ === (erreur DB)")
        return

    logger(tache_id, f"Songs RadioDJ lus en base: {len(songs_map)}/{total}")
    songs_manquants = [sid for sid in song_ids_int if sid not in songs_map]
    if songs_manquants:
        logger(tache_id, f"[WARN] {len(songs_manquants)} song(s) introuvable(s) en base: {songs_manquants}")

    # ── 2. Appel UNIQUE à list_media() + construction de l'index ──
    try:
        all_media = api.list_media_all()
        rows_media = all_media if isinstance(all_media, list) else all_media.get('rows', [])
        logger(tache_id, f"list_media() — {len(rows_media)} média(s) AzuraCast récupérés")
    except AzuraCastAPIError as e:
        logger(tache_id, f"[ERREUR API] list_media(): {e}")
        logger(tache_id, "=== TERMINÉ === (erreur API)")
        return
    except Exception as e:
        logger(tache_id, f"[ERREUR INATTENDUE] list_media(): {type(e).__name__}: {e}")
        logger(tache_id, "=== TERMINÉ === (erreur)")
        return

    # Index {basename_lower: media} pour lookup rapide par path
    index_by_basename = {}
    # Index normalisé {artist+title normalisé: media} pour fallback
    index_by_artist_title = {}
    for m in rows_media:
        azura_path = m.get('path', '') or ''
        basename_azura = azura_path.rsplit('/', 1)[-1] if '/' in azura_path else azura_path
        key_basename = basename_azura.lower().strip()
        if key_basename and key_basename not in index_by_basename:
            index_by_basename[key_basename] = m
        azura_artist = m.get('artist', '') or ''
        azura_title = m.get('title', '') or ''
        if azura_artist and azura_title:
            key_at = normaliser_pour_recherche(f"{azura_artist} - {azura_title}")
            if key_at and key_at not in index_by_artist_title:
                index_by_artist_title[key_at] = m

    logger(tache_id, f"Index construit: {len(index_by_basename)} par basename, "
                     f"{len(index_by_artist_title)} par artist+title")

    # ── 3. Boucle de traitement : résolution + déplacement ──
    nb_ok = 0          # déplacements effectifs
    nb_no_change = 0   # déjà absent de la playlist source (ou déjà dans la cible)
    nb_non_resolus = 0 # media_id introuvable
    nb_erreurs = 0     # erreurs API/autre pendant le déplacement

    for i, song_id in enumerate(song_ids_int, start=1):
        song = songs_map.get(song_id)
        if not song:
            logger(tache_id, f"[{i}/{total}] song_id={song_id} — introuvable en base, ignoré")
            nb_non_resolus += 1
            continue

        artist = song['artist']
        title = song['title']
        song_path = song['path']

        # Résolution media_id (même passes que le retrait batch)
        media_trouve = None
        methode_match = None

        # Passe 1 : basename exact
        basename_radiodj = song_path.rsplit('\\', 1)[-1] if '\\' in song_path else song_path.rsplit('/', 1)[-1]
        key_b = basename_radiodj.lower().strip()
        if key_b:
            m = index_by_basename.get(key_b)
            if m is not None:
                media_trouve = m
                methode_match = 'path_exact'

        # Passe 2 : artist+title normalisé
        if media_trouve is None and artist and title:
            key_at = normaliser_pour_recherche(f"{artist} - {title}")
            if key_at:
                m = index_by_artist_title.get(key_at)
                if m is not None:
                    media_trouve = m
                    methode_match = 'artist_title_normalized'

        if media_trouve is None:
            logger(tache_id, f"[{i}/{total}] song_id={song_id} — NON résolu "
                             f"({artist} - {title})")
            nb_non_resolus += 1
            continue

        media_id = media_trouve.get('id')
        if not media_id:
            logger(tache_id, f"[{i}/{total}] song_id={song_id} — media_id vide, ignoré")
            nb_non_resolus += 1
            continue

        # Appel API : déplacer le média (re-lecture de vérification intégrée)
        try:
            result = api.move_media_between_playlists(media_id, from_playlist_id,
                                                      to_playlist_id)
            if isinstance(result, dict) and result.get('status') == 'no_change':
                logger(tache_id, f"[{i}/{total}] song_id={song_id} (media {media_id}) — "
                                 f"aucun changement ({result.get('message', '')})")
                nb_no_change += 1
            else:
                logger(tache_id, f"[{i}/{total}] song_id={song_id} (media {media_id}) — "
                                 f"déplacé : playlist {from_playlist_id} → playlist {to_playlist_id} "
                                 f"[match: {methode_match}]")
                nb_ok += 1
                # Journal 'move' par média déplacé (non bloquant)
                if ROTATION_MODULE_DISPONIBLE:
                    try:
                        _journaliser_rotation(DB_CONFIG, 'move',
                                              station_id=station_id,
                                              media_id_azura=media_id,
                                              song_id_radiodj=song_id,
                                              triggered_by='manual',
                                              task_id=tache_id,
                                              details={'from_playlist_id': from_playlist_id,
                                                       'to_playlist_id': to_playlist_id,
                                                       'batch': True})
                    except Exception:
                        pass
        except AzuraCastAPIError as e:
            logger(tache_id, f"[{i}/{total}] song_id={song_id} (media {media_id}) — "
                             f"ERREUR API déplacement: {e}")
            nb_erreurs += 1
            continue
        except Exception as e:
            logger(tache_id, f"[{i}/{total}] song_id={song_id} (media {media_id}) — "
                             f"ERREUR inattendue déplacement: {type(e).__name__}: {e}")
            nb_erreurs += 1
            continue

    logger(tache_id, f"Boucle terminée — OK: {nb_ok}, no_change: {nb_no_change}, "
                     f"non résolus: {nb_non_resolus}, erreurs: {nb_erreurs}")

    # ── 4. Regen miroir UNIQUE si au moins un déplacement effectif ──
    #    (aucun flag RadioDJ modifié : le média reste dans au moins une playlist)
    if nb_ok and ROTATION_MODULE_DISPONIBLE:
        try:
            demander_regen_miroir(DB_CONFIG, f'move_media_batch_s{station_id}')
        except Exception:
            pass

    # ── 5. Récapitulatif final ──
    logger(tache_id, "=== RÉCAPITULATIF ===")
    logger(tache_id, f"Titres traités: {total}")
    logger(tache_id, f"Déplacements effectifs: {nb_ok}")
    logger(tache_id, f"Aucun changement: {nb_no_change}")
    logger(tache_id, f"Médias non résolus: {nb_non_resolus}")
    logger(tache_id, f"Erreurs: {nb_erreurs}")
    logger(tache_id, "=== TERMINÉ === (succès)")


def executer_azura_empty_playlist(tache_id, parametres):
    """
    Lot 21.2 (R4) — Vide le contenu d'une playlist AzuraCast (sans la supprimer).

    Parametres attendus :
      - playlist_id: ID de la playlist à vider (obligatoire)
      - station_id:  ID de la station (résolu via _resoudre_station_id_tache)

    Workflow :
      1. Valider que la playlist appartient à la station (garde 2026.11.21-A)
      2. Appeler api.empty_playlist(playlist_id) — DELETE /playlist/{id}/empty
      3. Enchaîner un resync des flags AZURA_* : les titres de la playlist
         viennent de perdre leur association → leurs flags AZURA_ACTIVE_S*
         sont périmés (resync en file si aucune déjà en cours)
      4. Journal 'empty_playlist' + regen miroir
    """
    playlist_id = parametres.get('playlist_id')
    station_id = _resoudre_station_id_tache(tache_id, parametres, 'executer_azura_empty_playlist')

    if not playlist_id:
        logger(tache_id, "ERREUR: playlist_id obligatoire.")
        logger(tache_id, "=== TERMINÉ === (paramètres manquants)")
        return

    try:
        station_id = int(station_id)
    except (ValueError, TypeError):
        station_id = _DEFAULT_STATION_ID

    logger(tache_id, "=== DÉBUT VIDAGE PLAYLIST ===")
    logger(tache_id, f"Playlist ID: {playlist_id}")
    logger(tache_id, f"Station: {station_id}")

    api = get_azura_api(station_id)
    if not api:
        logger(tache_id, "ERREUR FATALE: Module azuracast_api non disponible.")
        logger(tache_id, "=== TERMINÉ === (module API indisponible)")
        return

    try:
        # Garde station (cf. Hotfix 2026.11.21-A) : la playlist doit appartenir
        # à la station demandée (homonymes cross-station possibles).
        try:
            _pl_station = api.list_playlists() or []
            _ids_station = set()
            for _pl in _pl_station:
                try:
                    _ids_station.add(int(_pl.get('id')))
                except (TypeError, ValueError):
                    continue
            if _ids_station and int(playlist_id) not in _ids_station:
                logger(tache_id, f"ERREUR: La playlist {playlist_id} n'appartient pas à la station {station_id}.")
                logger(tache_id, f"Playlists connues de la station {station_id} : {sorted(_ids_station)}")
                logger(tache_id, "=== TERMINÉ === (playlist hors station)")
                return
        except Exception as _e:
            logger(tache_id, f"[ATTENTION] Validation station impossible: {_e} — poursuite sans ce garde-fou.")

        result = api.empty_playlist(playlist_id)
        logger(tache_id, f"[OK] Playlist {playlist_id} vidée "
                         f"(les fichiers restent dans AzuraCast)")
        if isinstance(result, dict) and result:
            logger(tache_id, f"Réponse API: {result}")

        # ── Rattrapage des flags : les titres de la playlist viennent de
        #    perdre leur association → resync AZURA_STATUS en file si aucune
        #    n'est déjà en attente/en cours (pas de doublon).
        try:
            db = pymysql.connect(**DB_CONFIG)
            cursor = db.cursor()
            cursor.execute(
                "SELECT id FROM taches_planifiees "
                "WHERE type_action = 'SYNC_AZURA_STATUS' "
                "AND statut IN ('en_attente', 'en_cours') LIMIT 1"
            )
            deja = cursor.fetchone()
            if not deja:
                cursor.execute(
                    "INSERT INTO taches_planifiees "
                    "(type_action, statut, parametres, date_creation) "
                    "VALUES ('SYNC_AZURA_STATUS', 'en_attente', %s, NOW())",
                    (json.dumps({'station_ids': [station_id],
                                 'raison': f'empty_playlist_{playlist_id}'}),)
                )
                logger(tache_id, "[OK] Resync des flags AZURA enchaîné "
                                 "(SYNC_AZURA_STATUS en file)")
            else:
                logger(tache_id, "[INFO] Resync des flags déjà en file — pas de doublon.")
            db.commit()
            cursor.close()
            db.close()
        except Exception as e:
            logger(tache_id, f"[ATTENTION] Enchaînement resync impossible : {e} "
                             f"— relancer un SYNC_AZURA_STATUS manuellement")

        # Journal (type_op 'empty_playlist' déjà dans l'ENUM) + regen miroir
        if ROTATION_MODULE_DISPONIBLE:
            try:
                _journaliser_rotation(DB_CONFIG, 'empty_playlist',
                                      station_id=station_id,
                                      song_id_radiodj=None,
                                      triggered_by='manual',
                                      task_id=tache_id,
                                      details={'playlist_id': int(playlist_id)})
            except Exception:
                pass  # journal non bloquant
            try:
                demander_regen_miroir(DB_CONFIG, f'empty_playlist_s{station_id}')
            except Exception:
                pass

        logger(tache_id, "=== TERMINÉ === (succès)")

    except AzuraCastAPIError as e:
        logger(tache_id, f"[ERREUR API] {e}")
        logger(tache_id, "=== TERMINÉ === (erreur API)")
    except Exception as e:
        logger(tache_id, f"[ERREUR INATTENDUE] {type(e).__name__}: {e}")
        logger(tache_id, "=== TERMINÉ === (erreur)")


def executer_azura_rename_media(tache_id, parametres):
    """
    Lot 21.2 (R5) — Renomme/déplace un fichier média dans l'arborescence AzuraCast.

    Parametres attendus :
      - to_path:   chemin cible, relatif à la racine média de la station
                   (ex: "CHRONIQUES/MERCREDI/titre.mp3") — obligatoire
      - from_path: chemin actuel (optionnel — lu depuis AzuraCast sinon)
      - media_id / song_id_radiodj / station_id (cf. executer_azura_move_media)

    Workflow :
      1. Résoudre media_id ; from_path = paramètre ou path courant du média
      2. Appeler api.rename_media_file(from_path, to_path) — PUT /files/rename
      3. Mettre à jour le chemin du cache mapping (best effort, non bloquant)
      4. Journal 'rename' + regen miroir
    Le flag RadioDJ ne change pas (le fichier reste dans AzuraCast).
    """
    to_path = (parametres.get('to_path') or '').strip()
    from_path = (parametres.get('from_path') or '').strip()
    media_id = parametres.get('media_id')
    song_id_radiodj = parametres.get('song_id_radiodj')
    station_id = _resoudre_station_id_tache(tache_id, parametres, 'executer_azura_rename_media')

    if not to_path:
        logger(tache_id, "ERREUR: to_path obligatoire "
                         "(chemin cible complet, ex: CHRONIQUES/titre.mp3).")
        logger(tache_id, "=== TERMINÉ === (paramètres manquants)")
        return

    try:
        station_id = int(station_id)
    except (ValueError, TypeError):
        station_id = _DEFAULT_STATION_ID

    logger(tache_id, "=== DÉBUT RENOMMAGE / DÉPLACEMENT FICHIER ===")
    logger(tache_id, f"Chemin cible: {to_path}")
    logger(tache_id, f"Station: {station_id}")

    api = get_azura_api(station_id)
    if not api:
        logger(tache_id, "ERREUR FATALE: Module azuracast_api non disponible.")
        logger(tache_id, "=== TERMINÉ === (module API indisponible)")
        return

    try:
        if not media_id or int(media_id) == 0:
            media_id = _resoudre_media_id_azura(tache_id, api, song_id_radiodj,
                                                station_id=station_id)
            if not media_id:
                logger(tache_id, "=== TERMINÉ === (media_id non résolu)")
                return
        media_id = int(media_id)
        logger(tache_id, f"Média AzuraCast ID: {media_id}")

        # from_path : paramètre explicite, sinon lecture réelle du média
        if not from_path:
            media = api.get_media(media_id)
            from_path = (media.get('path') or '').strip()
            logger(tache_id, f"Chemin actuel (re-fetch AzuraCast): {from_path}")
        if not from_path:
            logger(tache_id, "ERREUR: from_path indéterminable (média sans path ?).")
            logger(tache_id, "=== TERMINÉ === (paramètres insuffisants)")
            return

        result = api.rename_media_file(from_path, to_path)
        logger(tache_id, f"[OK] Fichier renommé/déplacé : {from_path} → {to_path}")

        # Cache mapping : le chemin AzuraCast est périmé après rename
        # (best effort, non bloquant — le resync/bootstrap le recalculera)
        if ROTATION_MODULE_DISPONIBLE:
            try:
                db = pymysql.connect(**DB_CONFIG)
                cursor = db.cursor()
                cursor.execute(
                    "UPDATE mapping_radiodj_azura SET path_azura = %s, "
                    "date_derniere_verif = NOW() "
                    "WHERE media_id_azura = %s AND station_id = %s",
                    (to_path, media_id, station_id)
                )
                db.commit()
                if cursor.rowcount:
                    logger(tache_id, f"[OK] Cache mapping mis à jour "
                                     f"({cursor.rowcount} ligne(s))")
                cursor.close()
                db.close()
            except Exception as e:
                logger(tache_id, f"[INFO] Cache mapping non mis à jour "
                                 f"(non bloquant) : {e}")

        # Journal (type_op 'rename' déjà dans l'ENUM) + regen miroir
        if ROTATION_MODULE_DISPONIBLE:
            try:
                _journaliser_rotation(DB_CONFIG, 'rename',
                                      station_id=station_id,
                                      media_id_azura=media_id,
                                      song_id_radiodj=song_id_radiodj,
                                      triggered_by='manual',
                                      task_id=tache_id,
                                      details={'from_path': from_path,
                                               'to_path': to_path})
            except Exception:
                pass  # journal non bloquant
            try:
                demander_regen_miroir(DB_CONFIG, f'rename_media_s{station_id}')
            except Exception:
                pass

        logger(tache_id, "=== TERMINÉ === (succès)")

    except AzuraCastAPIError as e:
        logger(tache_id, f"[ERREUR API] {e}")
        logger(tache_id, "=== TERMINÉ === (erreur API)")
    except Exception as e:
        logger(tache_id, f"[ERREUR INATTENDUE] {type(e).__name__}: {e}")
        logger(tache_id, "=== TERMINÉ === (erreur)")


# ═════════════════════════════════════════════════════════════════════════
# 21.7 P2 — Modal d'édition média : tâche METADATA_UPDATE
#
# Le dashboard (Windows, sans internet — cadrage 21.7 §5.2) insère la tâche ;
# ce worker exécute dans l'ordre :
#   1. UPDATE songs sur RadioDJ (.30, base radiodb) — écriture SOURCE d'abord ;
#      si le SQL échoue → RIEN n'est poussé vers AzuraCast (critère n°7).
#   2. Pour chaque station demandée (6/7) : résolution media_id via le cache
#      mapping_radiodj_azura (_resoudre_media_id_azura), GET des valeurs
#      actuelles, PUT delta strict — seuls les champs réellement modifiés
#      changent ; le bloc custom_fields est toujours reconstruit COMPLET
#      depuis le GET (valeurs actuelles des slugs non modifiés) pour ne
#      JAMAIS effacer un champ personnalisé non concerné.
#   3. Statuts par canal dans le journal + marqueur __METADATA_RESULT__{json}
#      (raw_append) relu par le blueprint dashboard pour l'affichage modal.
#
# Gardes :
#   - songs.comments n'est JAMAIS écrite (réservée au flag AZURA_* du
#     pipeline/badge — critère d'acceptation n°10) : aucune entrée
#     MEDIA_FIELDS ne la déclare, et toute entrée de surcharge qui la
#     déclarerait en source radiodj est ignorée.
#   - champs pilotés par MEDIA_FIELDS (racine du config.json worker,
#     re-relu à chaque tâche ; fallback liste par défaut identique au
#     cadrage 21.7 §4) — ajouter un champ futur = une entrée de config
#     (worker ET dashboard), sans code.
# ═════════════════════════════════════════════════════════════════════════

_MEDIA_FIELDS_DEFAUT = [
    {"key": "titre", "label": "Titre", "type": "text", "editable": True,
     "source": "radiodj", "column": "title", "azuracast": "title"},
    {"key": "artiste", "label": "Artiste", "type": "text", "editable": True,
     "source": "radiodj", "column": "artist", "azuracast": "artist"},
    {"key": "album", "label": "Album", "type": "text", "editable": True,
     "source": "radiodj", "column": "album", "azuracast": "album"},
    {"key": "genre", "label": "Genre", "type": "text", "editable": True,
     "source": "radiodj", "column": "id_genre", "ref": "genre.name",
     "azuracast": "genre"},
    {"key": "isrc", "label": "ISRC", "type": "text", "editable": True,
     "source": "radiodj", "column": "isrc", "azuracast": "isrc",
     "format": "isrc"},
    {"key": "annee", "label": "Année", "type": "number", "editable": True,
     "source": "radiodj", "column": "year", "azuracast_custom": "annee"},
    {"key": "bpm", "label": "BPM", "type": "number", "editable": True,
     "source": "radiodj", "column": "bpm", "azuracast_custom": "bpm"},
    {"key": "commentaires", "label": "Commentaires", "type": "text",
     "editable": True, "source": "azuracast",
     "azuracast_custom": "commentaires"},
]


def _lire_media_fields_worker():
    """MEDIA_FIELDS depuis la racine du config.json worker (re-relu à chaque
    tâche), fallback liste par défaut (identique au cadrage 21.7 §4).
    Garde critère n°10 : une entrée source=radiodj sur la colonne comments
    est ignorée (colonne réservée au flag AZURA_*).
    HOTFIX 27/11 : une entrée genre déclarée en colonne `genre` (source
    radiodj, sans ref) est normalisée en id_genre + ref genre.name."""
    try:
        if os.path.exists(CONFIG_JSON):
            with open(CONFIG_JSON, 'r', encoding='utf-8') as f:
                cfg = json.load(f)
            liste = cfg.get('MEDIA_FIELDS') if isinstance(cfg, dict) else None
            if isinstance(liste, list) and liste:
                champs = [e for e in liste
                          if isinstance(e, dict) and e.get('key')
                          and e.get('label')]
                champs = [e for e in champs
                          if ((e.get('source') == 'radiodj'
                               and e.get('column'))
                              or e.get('azuracast')
                              or e.get('azuracast_custom'))]
                champs = [e for e in champs
                          if not (e.get('source') == 'radiodj'
                                  and str(e.get('column') or '').strip().lower()
                                  == 'comments')]
                # HOTFIX 27/11 — entrée genre en colonne `genre` (surcharge
                # config.json) normalisée : songs.genre n'existe pas (MySQL
                # 1054) → id_genre + ref genre.name (RadioDJ v2).
                champs = [dict(e, column='id_genre', ref='genre.name')
                          if (e.get('key') == 'genre'
                              and e.get('source') == 'radiodj'
                              and not e.get('ref'))
                          else e for e in champs]
                if champs:
                    return champs
    except (json.JSONDecodeError, OSError) as e:
        print(f"[MEDIA_FIELDS] Lecture config impossible ({e}) — fallback défaut.")
    return [dict(e) for e in _MEDIA_FIELDS_DEFAUT]


def _media_url_et_cle(station_id, media_id=None):
    """(url, api_key) pour GET/PUT /api/station/{sid}/file[/{mid}] —
    config worker (base_url + api_key), fallback constantes historiques.
    (URL dérivée du pattern _url_key_for_station, en version /file/{id}.)"""
    azura = _charger_azura_config_worker()
    base_url = azura.get("base_url", "https://azuracast.2026.airvs.fr")
    if not base_url.endswith("/api"):
        base_url = base_url.rstrip("/") + "/api"
    url = f"{base_url}/station/{int(station_id)}/file"
    if media_id:
        url += f"/{int(media_id)}"
    return url, azura.get("api_key", AZURA_API_KEY)


def _normaliser_valeur_modal(champ, valeur):
    """Normalise une valeur du modal selon le type du champ (côté worker).
    Returns: (valeur, None) ou (None, message d'erreur)."""
    cle = champ.get('key')
    if champ.get('type') == 'number':
        try:
            n = float(valeur)
        except (TypeError, ValueError):
            return None, f"{cle} : numérique attendu ({valeur!r})"
        if cle == 'annee':
            annee = int(round(n))
            if not 1000 <= annee <= 9999:
                return None, f"annee hors bornes ({annee})"
            return annee, None
        return (int(n) if n == int(n) else n), None
    texte = str(valeur if valeur is not None else '').strip()
    if texte == '':
        return None, f"{cle} : valeur vide"
    return texte, None


def _valeurs_egales(a, b):
    """Comparaison tolérante — AzuraCast renvoie souvent des chaînes."""
    if a is None and (b is None or str(b).strip() == ''):
        return True
    if b is None and (a is None or str(a).strip() == ''):
        return True
    try:
        return float(str(a).strip()) == float(str(b).strip())
    except (TypeError, ValueError):
        pass
    return str(a).strip() == str(b).strip()


def _cf_pour_put(valeur):
    """FIX 2026.11.28-A — valeur d'un champ personnalisé (custom_fields)
    telle qu'à envoyer à l'API AzuraCast : l'entité StationMediaCustomField
    attend ?string et un int déclenche HTTP 500 TypeError
    StationMediaCustomField::$value::set() (constaté en production le
    28/11, tâche #46969 — bloc custom_fields portant un entier, BPM/année
    normalisés en int ou valeur renvoyée en int par le GET)."""
    if valeur is None:
        return ""
    if isinstance(valeur, str):
        return valeur
    if isinstance(valeur, bool):
        return "1" if valeur else "0"
    if isinstance(valeur, float) and valeur.is_integer():
        return str(int(valeur))
    if isinstance(valeur, (int, float)):
        return str(valeur)
    return json.dumps(valeur, ensure_ascii=False)


def executer_metadonnees_update(tache_id, parametres):
    """21.7 P2 — Édition des métadonnées d'un titre (modal dashboard).

    Parametres attendus (insérés par blueprints/metadonnees.py) :
      - song_id_radiodj : ID du song RadioDJ (obligatoire)
      - station_ids     : liste [6, 7] (défaut [6, 7])
      - champs          : {key MEDIA_FIELDS: nouvelle valeur} — SEULEMENT les
                          champs modifiés par l'utilisateur (delta strict)

    HOTFIX 2026.11.27-A : la table songs n'a PAS de colonne `genre` (MySQL
    1054 constaté en production à la première recherche du modal). Le genre
    RadioDJ = songs.id_genre → table genre (nom) — pattern 21.3 existant.
    Champ genre : résolution nom → id_genre ; nom absent de la table genre
    → genre RadioDJ non modifié (journal) et propagation AzuraCast assurée.
    """
    song_id = parametres.get('song_id_radiodj')
    bruts_station_ids = parametres.get('station_ids') or [6, 7]
    champs_recus = parametres.get('champs') or {}

    logger(tache_id, "=== DÉBUT ÉDITION MÉTADONNÉES (21.7 P2) ===")

    try:
        song_id = int(song_id)
    except (TypeError, ValueError):
        logger(tache_id, "ERREUR: song_id_radiodj manquant ou invalide.")
        logger(tache_id, "=== TERMINÉ === (paramètres manquants)")
        raise ValueError("song_id_radiodj invalide")

    station_ids = []
    for sid in bruts_station_ids:
        try:
            sid_int = int(sid)
        except (TypeError, ValueError):
            continue
        if sid_int in (6, 7) and sid_int not in station_ids:
            station_ids.append(sid_int)
    if not station_ids:
        station_ids = [6, 7]

    if not isinstance(champs_recus, dict) or not champs_recus:
        logger(tache_id, "ERREUR: aucun champ à modifier (champs vide).")
        logger(tache_id, "=== TERMINÉ === (aucune modification)")
        raise ValueError("aucun champ à modifier")

    # 1. Résolution des champs demandés contre MEDIA_FIELDS effectives
    media_fields = {c['key']: c for c in _lire_media_fields_worker()}
    champs_valides = {}      # {key: (champ, valeur_normalisée)}
    rejects = []
    for cle, valeur in champs_recus.items():
        champ = media_fields.get(cle)
        if not champ or not champ.get('editable', False):
            rejects.append(f"{cle}: champ inconnu/non éditable")
            continue
        val, err = _normaliser_valeur_modal(champ, valeur)
        if err:
            rejects.append(f"{cle}: {err}")
            continue
        champs_valides[cle] = (champ, val)
    if rejects:
        logger(tache_id, "[GARDE] champs rejetés : " + " ; ".join(rejects))
    if not champs_valides:
        logger(tache_id, "ERREUR: aucune modification valide après filtrage.")
        logger(tache_id, "=== TERMINÉ === (aucun champ valide)")
        raise ValueError("aucun champ valide")

    _cles = ", ".join(sorted(champs_valides.keys()))
    logger(tache_id, f"Champs à enregistrer : {_cles} · stations : {station_ids}")

    # 2. Lecture de l'état actuel du song (source RadioDJ)
    try:
        db = pymysql.connect(**DB_CONFIG)
        cursor = db.cursor(pymysql.cursors.DictCursor)
        cursor.execute(
            "SELECT s.ID, s.title, s.artist, s.album, g.name AS genre, "
            "s.isrc, s.year, s.bpm, s.path "
            "FROM radiodb.songs s "
            "LEFT JOIN radiodb.genre g ON s.id_genre = g.ID "
            "WHERE s.ID = %s",
            (song_id,)
        )
        song = cursor.fetchone()
        cursor.close()
        db.close()
    except Exception as e:
        logger(tache_id, f"ERREUR: lecture songs impossible : {e}")
        raise
    if not song:
        logger(tache_id, f"ERREUR: song RadioDJ {song_id} introuvable.")
        raise ValueError(f"song {song_id} introuvable")
    logger(tache_id, f"Titre: {song.get('artist')} - {song.get('title')} "
                     f"(ID {song_id})")

    # FIX 2026.11.28-D — capture des valeurs AVANT l'UPDATE SQL : la
    # résolution AzuraCast (étape 4) doit chercher les valeurs que porte
    # ENCORE AzuraCast. Après l'écriture SQL, une recherche sur le NOUVEAU
    # titre échoue systématiquement (AzuraCast pas encore mis à jour) —
    # constat recette 28/11 : titre « test » sur song 68799 (tâche #47141),
    # non_resolu sur les 2 stations alors que le média existe.
    # FIX 2026.11.30-A — s.path ajouté au SELECT ci-dessus : song_avant['path']
    # était TOUJOURS vide (colonne absente du SELECT) → l'indice path du
    # résolveur était muet et la passe basename ne pouvait jamais matche pour
    # les éditions du modal (constat étape d du 29/11 — média remplacé ayant
    # gardé le même nom de fichier : le déplacement l'aurait résolu).
    song_avant = {
        'artist': song.get('artist') or '',
        'title': song.get('title') or '',
        'path': song.get('path') or '',
    }

    # 3. UPDATE SQL RadioDJ — écriture source D'ABORD (critère n°7)
    #    HOTFIX 27/11 : le champ « genre » ne passe PAS par la colonne
    #    générique (songs.genre n'existe pas, MySQL 1054) — résolution
    #    nom → id_genre via la table genre (pattern 21.3 :
    #    songs.id_genre → genre.ID / genre.name).
    #      - nom trouvé dans genre   → UPDATE songs SET id_genre = ID ;
    #      - nom absent de la table  → genre RadioDJ NON modifié ([INFO]),
    #        propagation AzuraCast du genre assurée (champ natif) ;
    #        aucun INSERT dans genre (schéma complet non relevé — cf. CR) ;
    #      - échec technique du SELECT genre → sql_ok = False + raise
    #        (critère n°7 strict : rien ne part vers AzuraCast).
    updates_sql = []         # [(colonne, valeur)]
    genre_souhaite = None    # nouveau nom de genre (champ genre modifié)
    for cle, (champ, val) in champs_valides.items():
        if cle == 'genre' and champ.get('source') == 'radiodj':
            genre_souhaite = val
            continue         # traité juste après (résolution nom → id_genre)
        colonne = champ.get('column')
        if champ.get('source') != 'radiodj' or not colonne:
            continue         # ex: commentaires = source azuracast seule
        actuel = song.get(colonne)
        if _valeurs_egales(actuel, val):
            continue         # déjà identique → pas d'UPDATE (idempotent)
        updates_sql.append((colonne, val))

    sql_ok = True
    if genre_souhaite is not None:
        if _valeurs_egales(song.get('genre'), genre_souhaite):
            logger(tache_id, f"[OK] genre : déjà à jour ({genre_souhaite})")
        else:
            try:
                db = pymysql.connect(**DB_CONFIG)
                cursor = db.cursor()
                cursor.execute(
                    "SELECT ID FROM radiodb.genre WHERE name = %s "
                    "ORDER BY ID LIMIT 1",
                    (genre_souhaite,)
                )
                ligne_genre = cursor.fetchone()
                cursor.close()
                db.close()
                if ligne_genre and ligne_genre[0]:
                    updates_sql.append(("id_genre", int(ligne_genre[0])))
                    logger(tache_id, f"[OK] genre '{genre_souhaite}' résolu "
                                     f"vers genre.ID {int(ligne_genre[0])}")
                else:
                    logger(tache_id, f"[INFO] genre '{genre_souhaite}' absent "
                                     f"de la table radiodb.genre — genre "
                                     f"RadioDJ NON modifié (la propagation "
                                     f"AzuraCast du genre reste assurée ; "
                                     f"créer le genre dans RadioDJ si besoin).")
            except Exception as e:
                sql_ok = False
                logger(tache_id, f"[ÉCHEC] résolution genre (radiodb.genre) : {e}")
                logger(tache_id, "RIEN ne sera poussé vers AzuraCast "
                                 "(critère n°7).")
                raise

    champs_sql_faits = []
    if updates_sql:
        set_sql = ", ".join(f"`{col}` = %s" for col, _ in updates_sql)
        params_sql = [val for _, val in updates_sql] + [song_id]
        try:
            db = pymysql.connect(**DB_CONFIG)
            cursor = db.cursor()
            cursor.execute(
                f"UPDATE radiodb.songs SET {set_sql} WHERE ID = %s",
                tuple(params_sql)
            )
            db.commit()
            cursor.close()
            db.close()
            champs_sql_faits = [("genre" if col == "id_genre" else col)
                                for col, _ in updates_sql]
            logger(tache_id, f"[OK] SQL RadioDJ : enregistré "
                             f"({', '.join(champs_sql_faits)})")
        except Exception as e:
            sql_ok = False
            logger(tache_id, f"[ÉCHEC] SQL RadioDJ : {e}")
            logger(tache_id, "RIEN ne sera poussé vers AzuraCast "
                             "(critère n°7).")
            raise
    else:
        logger(tache_id, "[OK] SQL RadioDJ : rien à écrire (valeurs déjà à "
                         "jour ou champ(s) AzuraCast seul)")

    # 4. Propagation AzuraCast — PUT delta par station (best effort par
    #    canal ; un échec sur une station n'empêche pas les autres et ne
    #    remet pas en cause l'écriture SQL).
    resultats_stations = []
    for sid in station_ids:
        res = {"station_id": sid, "statut": None, "media_id": None,
               "detail": ""}
        try:
            api = get_azura_api(sid)
            if not api:
                res["statut"] = "erreur_config"
                res["detail"] = "module azuracast_api indisponible"
                resultats_stations.append(res)
                logger(tache_id, f"[ÉCHEC] Station {sid}: {res['detail']}")
                continue

            media_id = _resoudre_media_id_azura(
                tache_id, api, song_id, station_id=sid,
                artist_hint=song_avant['artist'],
                title_hint=song_avant['title'],
                path_hint=song_avant['path'])
            if not media_id:
                res["statut"] = "non_resolu"
                resultats_stations.append(res)
                logger(tache_id, f"[INFO] Station {sid}: média non résolu "
                                 f"(cache mapping + recherche) — relancer "
                                 f"l'enregistrement plus tard.")
                continue
            res["media_id"] = media_id

            # FIX 2026.11.28-A — lecture OBLIGATOIRE avant écriture :
            # l'ancienne logique « GET non 200 → PUT sans fusion (best
            # effort) » est supprimée. Sans GET 200, ni la garde « déjà à
            # jour » ni la fusion du bloc custom_fields ne sont possibles :
            # le PUT aurait pu écraser des champs personnalisés non édités
            # ou viser un média supprimé. GET 404 → re-résolution par
            # recherche (le cache mapping peut pointer un média supprimé ou
            # déplacé — sonde 28/11 : média 5937 en 404 sur stations 6/7
            # alors qu'il répondait aux runs du 27/11).
            def _get_actuel(mid):
                u, k = _media_url_et_cle(sid, mid)
                return requests.get(u, headers={"Authorization": f"Bearer {k}"},
                                    timeout=30)

            rget = None
            try:
                rget = _get_actuel(media_id)
            except requests.RequestException as _re1:
                logger(tache_id, f"[ATTN] Station {sid}: GET média "
                                 f"{media_id} indisponible "
                                 f"({_re1.__class__.__name__})")
            if rget is not None and rget.status_code == 404:
                logger(tache_id, f"[ATTN] Station {sid}: média {media_id} "
                                 f"introuvable (GET 404) — cache mapping "
                                 f"obsolète ? Re-résolution par recherche.")
                media_id2 = _resoudre_media_id_azura(
                    tache_id, api, song_id, station_id=sid,
                    utiliser_cache=False,
                    artist_hint=song_avant['artist'],
                    title_hint=song_avant['title'],
                    path_hint=song_avant['path'])
                if media_id2 and int(media_id2) != int(media_id):
                    logger(tache_id, f"[OK] Station {sid}: média re-résolu "
                                     f"{media_id2} par recherche — l'ancien "
                                     f"{media_id} n'existe plus (le cache "
                                     f"mapping se corrigera au prochain "
                                     f"sync mapping).")
                    media_id = int(media_id2)
                    res["media_id"] = media_id
                    try:
                        rget = _get_actuel(media_id)
                    except requests.RequestException as _re2:
                        rget = None
                        logger(tache_id, f"[ATTN] Station {sid}: GET média "
                                         f"{media_id} indisponible après "
                                         f"re-résolution "
                                         f"({_re2.__class__.__name__})")
                else:
                    if media_id2:
                        logger(tache_id, f"[ATTN] Station {sid}: "
                                         f"re-résolution = même média "
                                         f"{media_id} mais GET en échec — "
                                         f"aucun PUT émis.")
                        rget = None
                    else:
                        logger(tache_id, f"[ERREUR] Station {sid}: média "
                                         f"{media_id} introuvable et "
                                         f"re-résolution par recherche "
                                         f"négative — le fichier n'existe "
                                         f"plus côté AzuraCast "
                                         f"(supprimé/déplacé ?).")
                        res["statut"] = "non_resolu"
                        res["detail"] = (f"média {media_id} introuvable "
                                         f"(GET 404) et re-résolution par "
                                         f"recherche négative — fichier "
                                         f"absent d'AzuraCast ?")
                        resultats_stations.append(res)
                        continue
            if rget is None or rget.status_code != 200:
                res["statut"] = "echec_get"
                if rget is not None:
                    res["detail"] = (f"GET média {media_id}: HTTP "
                                     f"{rget.status_code}")
                else:
                    res["detail"] = f"GET média {media_id} indisponible"
                logger(tache_id, f"[ÉCHEC] Station {sid}: {res['detail']} — "
                                 f"aucune modification émise vers AzuraCast "
                                 f"(lecture obligatoire avant écriture : "
                                 f"garde « déjà à jour » + fusion "
                                 f"custom_fields impossibles) — relancer "
                                 f"l'enregistrement.")
                resultats_stations.append(res)
                continue
            try:
                actuel_azura = rget.json() or {}
            except ValueError:
                res["statut"] = "echec_get"
                res["detail"] = f"GET média {media_id}: réponse non JSON"
                logger(tache_id, f"[ÉCHEC] Station {sid}: {res['detail']} — "
                                 f"aucun PUT émis — relancer.")
                resultats_stations.append(res)
                continue

            payload = {}
            customs_modifies = {}
            tout_deja_a_jour = True
            customs_actuels = actuel_azura.get('custom_fields') or {}
            for cle, (champ, val) in champs_valides.items():
                az_natif = champ.get('azuracast')
                az_custom = champ.get('azuracast_custom')
                if az_natif:
                    if not _valeurs_egales(actuel_azura.get(az_natif), val):
                        payload[az_natif] = _cf_pour_put(val)
                        tout_deja_a_jour = False
                elif az_custom:
                    # FIX 2026.11.28-A : delta réel — seuls les champs
                    # personnalisés réellement différents du GET partent
                    # dans le PUT (avant : tous les champs du modal, même
                    # égaux → PUT plus large, conversions int dangereuses).
                    if not _valeurs_egales(customs_actuels.get(az_custom),
                                           val):
                        customs_modifies[az_custom] = val
                        tout_deja_a_jour = False

            if tout_deja_a_jour:
                res["statut"] = "deja_a_jour"
                resultats_stations.append(res)
                logger(tache_id, f"[OK] Station {sid} (média {media_id}): "
                                 f"valeurs déjà à jour — aucun PUT émis.")
                continue

            if customs_modifies:
                # FIX 2026.11.28-A : bloc reconstruit complet depuis le GET,
                # TOUTES les valeurs converties en chaînes — l'API AzuraCast
                # exige ?string (HTTP 500 TypeError
                # StationMediaCustomField::$value::set() avec un int,
                # tâche #46969 du 28/11).
                bloc = {k: _cf_pour_put(v)
                        for k, v in customs_actuels.items()
                        if k not in customs_modifies}
                bloc.update({k: _cf_pour_put(v)
                             for k, v in customs_modifies.items()})
                payload['custom_fields'] = bloc

            # FIX 2026.11.28-A : l'URL du PUT est recalculée (le media_id a
            # pu changer via la re-résolution 404 ci-dessus).
            url_put, key_put = _media_url_et_cle(sid, media_id)
            rput = requests.put(url_put,
                                headers={"Authorization": f"Bearer {key_put}"},
                                json=payload, timeout=30)
            if 200 <= rput.status_code < 300:
                res["statut"] = "ok"
                logger(tache_id, f"[OK] Station {sid} (média {media_id}): "
                                 f"propagé (PUT {rput.status_code})")
            else:
                res["statut"] = "echec_put"
                res["detail"] = f"HTTP {rput.status_code}: {rput.text[:180]}"
                logger(tache_id, f"[ÉCHEC] Station {sid} "
                                 f"(média {media_id}): PUT "
                                 f"{rput.status_code} — {rput.text[:180]} — "
                                 f"relancer l'enregistrement.")
        except requests.RequestException as _re2:
            res["statut"] = "echec_reseau"
            res["detail"] = _re2.__class__.__name__
            logger(tache_id, f"[ÉCHEC] Station {sid}: réseau "
                             f"({_re2.__class__.__name__}) — relancer.")
        except Exception as e:
            res["statut"] = "echec_put"
            res["detail"] = f"{type(e).__name__}: {e}"
            logger(tache_id, f"[ÉCHEC] Station {sid}: {type(e).__name__}: {e}")
        resultats_stations.append(res)

    # 5. Marqueur final (relu par le dashboard pour l'affichage par canal)
    nb_ok = sum(1 for r in resultats_stations if r["statut"] == "ok")
    nb_daj = sum(1 for r in resultats_stations
                 if r["statut"] == "deja_a_jour")
    nb_ko = len(resultats_stations) - nb_ok - nb_daj
    resume = (f"SQL RadioDJ OK"
              + (f" ({', '.join(champs_sql_faits)})" if champs_sql_faits
                 else "")
              + f" ; propagation : {nb_ok} propagée(s), {nb_daj} déjà à jour"
              + (f", {nb_ko} en échec/non résolue(s)" if nb_ko else ""))
    logger(tache_id, f"[RÉCAP] {resume}")
    try:
        logger(tache_id, "__METADATA_RESULT__" + json.dumps({
            "sql_ok": sql_ok,
            "champs_sql": champs_sql_faits,
            "stations": resultats_stations,
            "resume": resume,
        }, ensure_ascii=False, default=str), raw_append=True)
    except Exception as _e_marker:
        print(f"[Tâche {tache_id}] Marqueur résultat non écrit: {_e_marker}")

    logger(tache_id, "=== TERMINÉ ===")


def executer_suspect_reject(tache_id, parametres):
    """Supprime un fichier suspect sur le stockage Debian.

    Le chemin (filepath) est fourni en format Linux SSHFS
    (ex: /mnt/stockage_160go/Musique/import/suspects/titre.mp3).

    Stratégie :
      1. Suppression directe via le mount SSHFS (rapide, pas de latence SSH)
      2. Si le mount est inaccessible, fallback SSH vers Debian
    """
    filepath = parametres.get('filepath', '')
    original_filename = parametres.get('original_filename', '')

    if not filepath:
        logger(tache_id, "ERREUR : parametre 'filepath' manquant.")
        raise RuntimeError("Parametre 'filepath' manquant")

    logger(tache_id, f"Suppression suspect : {original_filename or filepath}")

    # ── 1. Tentative directe via SSHFS ──
    try:
        if os.path.exists(filepath):
            os.remove(filepath)
            logger(tache_id, f"Fichier supprime directement (SSHFS) : {filepath}")
            logger(tache_id, "=== TERMINÉ SUSPECT_REJECT ===")
            return
        else:
            logger(tache_id, f"Fichier absent du mount SSHFS : {filepath}")
            logger(tache_id, "Tentative via SSH vers Debian...")
    except PermissionError as e:
        logger(tache_id, f"Permission refusee sur SSHFS : {e}")
        logger(tache_id, "Tentative via SSH vers Debian...")
    except OSError as e:
        logger(tache_id, f"Erreur OS sur SSHFS : {e}")
        logger(tache_id, "Tentative via SSH vers Debian...")

    # ── 2. Fallback SSH vers Debian ──
    # Le filepath est deja en format Linux, on l'utilise tel quel.
    safe_path = shlex.quote(filepath)
    ssh_cmd = [
        "ssh", "-o", "BatchMode=yes", "-o", "StrictHostKeyChecking=no",
        f"{DEBIAN_SSH_USER}@{DEBIAN_SSH_HOST}",
        f"rm -f {safe_path}"
    ]
    try:
        result = subprocess.run(
            ssh_cmd, capture_output=True, text=True, timeout=15
        )
        if result.returncode == 0:
            logger(tache_id, f"Fichier supprime via SSH : {filepath}")
            logger(tache_id, "=== TERMINÉ SUSPECT_REJECT ===")
        else:
            stderr = (result.stderr or "").strip()
            logger(tache_id, f"ERREUR SSH (code {result.returncode}) : {stderr}")
            raise RuntimeError(f"SSH rm a echoue (code {result.returncode}): {stderr}")
    except subprocess.TimeoutExpired:
        logger(tache_id, "ERREUR : SSH timeout (15s)")
        raise RuntimeError("SSH vers Debian timeout")
    except Exception as e:
        logger(tache_id, f"ERREUR SSH : {e}")
        raise


def _marquer_in_azuracast_radiodb(tache_id, chemins):
    """v2.7 — Marque comments = 'AZURA_PUSHED_S6_S7' dans radiodb.songs (RadioDJ)
    pour chaque chemin réellement copié vers AzuraCast.

    But : garantir le tag même si le dashboard ne poll pas /lire_log_push
    (onglet fermé, flux sans surveillance). Chemins au format Windows tel
    que stocké dans songs (variantes / et \\ testées). Non bloquant :
    échec loggé, la copie reste valide."""
    chemins = [c for c in (chemins or []) if c]
    if not chemins:
        return
    try:
        db_m = pymysql.connect(**DB_CONFIG)
        cur_m = db_m.cursor()
        n = 0
        for c in chemins:
            cur_m.execute(
                "UPDATE radiodb.songs SET comments = 'AZURA_PUSHED_S6_S7' "
                "WHERE `path` IN (%s, %s) AND (comments IS NULL OR comments = '' OR comments = 'IN_AZURACAST')",
                (c, c.replace('/', '\\'))
            )
            n += cur_m.rowcount
        db_m.commit()
        cur_m.close()
        db_m.close()
        if n:
            logger(tache_id, f"[TAG] {n} titre(s) marqué(s) IN_AZURACAST dans RadioDJ (radiodb.songs)")
    except Exception as e:
        try:
            logger(tache_id, f"[TAG] marquage IN_AZURACAST ignoré : {e}")
        except Exception:
            pass


def executer_copie(tache_id, parametres):
    destination = parametres.get('destination')
    fichiers = parametres.get('fichiers', [])
    dossier_nom = parametres.get('dossier_nom', '')
    ajouter_sous_dossier_date = parametres.get('ajouter_sous_dossier_date', True)
    # station_id (multi-station). Hotfix 2026.11.21-C : fallback VERBEUX
    # (voir _resoudre_station_id_tache) au lieu du défaut silencieux.
    station_id = _resoudre_station_id_tache(tache_id, parametres, 'executer_copie')
    try:
        station_id = int(station_id)
    except (ValueError, TypeError):
        station_id = _DEFAULT_STATION_ID

    # Garde-fou : si 'destination' est absent/None, on n'essaie surtout pas
    # de faire os.path.join(None, dossier_nom) qui lèverait un TypeError obscur
    # ("expected str, bytes or os.PathLike object, not NoneType").
    if not destination:
        logger(tache_id, "ERREUR: paramètre 'destination' manquant dans la tâche COPIE. "
                         "Abandon (aucun fichier copié).")
        logger(tache_id, f"=== TERMINÉ === 0 copié(s), 0 exclu(s), 0 erreur(s). ===")
        return

    if not dossier_nom and ajouter_sous_dossier_date:
        dossier_nom = datetime.now().strftime("%Y-%m-%d_Copie")
    if dossier_nom:
        destination_finale = os.path.join(destination, dossier_nom)
    else:
        destination_finale = destination

    logger(tache_id, f"Dossier cible final : {destination_finale} (station {station_id})")

    if not destination_finale or not fichiers:
        logger(tache_id, "ERREUR: Paramètres manquants.")
        return

    copies, erreurs, exclus = 0, 0, 0
    paths_copies = []  # v2.7 : chemins (params tâche) réellement copiés vers AzuraCast

    if destination.startswith(AZURA_SSHFS_ROOT):
        logger(tache_id, f"Interrogation API AzuraCast (station {station_id}) pour vérifier les doublons globaux...")
        titres_deja_azura = obtenir_titres_deja_azuracast(station_id)
        logger(tache_id, f"{len(titres_deja_azura)} titres référencés dans AzuraCast (station {station_id}).")

        # Création de l'arborescence via SFTP (un niveau à la fois)
        chemin_relatif = destination_finale[len(AZURA_SSHFS_ROOT):].lstrip('/')
        if chemin_relatif:
            creer_arborescence_sftp(chemin_relatif)
        logger(tache_id, f"Dossier distant préparé : {chemin_relatif}")

        for fich in fichiers:
            # ── Vérification d'annulation push ──
            if check_push_cancel(tache_id):
                logger(tache_id, f"=== ANNULÉ === {copies} copié(s), {exclus} exclu(s), {erreurs} erreur(s) ===")
                _marquer_in_azuracast_radiodb(tache_id, paths_copies)
                return
            chemin_windows = fich.get('path', '').replace("/", "\\")
            artiste, titre = fich.get('artist', '?'), fich.get('title', '?')
            details = f"{artiste} - {titre}"
            try:
                src_path = windows_vers_linux(chemin_windows)
            except ValueError as e:
                logger(tache_id, f"[ERREUR TRADUCTION] {details} -> {e}"); erreurs += 1; continue
            if not src_path.exists():
                # Tentative de résolution insensible à la casse (ex: .MP3 vs .mp3)
                src_path_resolved = resoudre_chemin_insensible(src_path)
                if not src_path_resolved.exists():
                    logger(tache_id, f"[ABSENT SUR DISQUE] {details} -> {src_path}"); erreurs += 1; continue
                else:
                    logger(tache_id, f"[CHEMIN RÉSOLU] {details} -> {src_path_resolved}")
                    src_path = src_path_resolved
            clean_name = normaliser_pour_recherche(f"{artiste.lower()} - {titre.lower()}")
            if clean_name in titres_deja_azura:
                logger(tache_id, f"[DÉJÀ DANS AZURACAST] {details} -> Copie annulée."); exclus += 1; continue
            dst_path_str = destination_finale + "/" + src_path.name
            succes, message = copier_vers_azuracast_sftp(src_path, dst_path_str)
            if succes:
                logger(tache_id, f"[OK SFTP] {details} -> {src_path.name}"); copies += 1
                paths_copies.append(fich.get('path', ''))
            else:
                logger(tache_id, f"[ÉCHEC SFTP] {details} -> {message}"); erreurs += 1
        # v2.7 — marquage IN_AZURACAST dans RadioDJ pour tout ce qui a été copié
        _marquer_in_azuracast_radiodb(tache_id, paths_copies)
    else:
        try:
            os.makedirs(destination_finale, exist_ok=True)
        except Exception as e:
            logger(tache_id, f"ERREUR FATALE: Impossible de créer le dossier {destination_finale} ({e})")
            return

        for fich in fichiers:
            # ── Vérification d'annulation push ──
            if check_push_cancel(tache_id):
                logger(tache_id, f"=== ANNULÉ === {copies} copié(s), {exclus} exclu(s), {erreurs} erreur(s) ===")
                return
            chemin_windows = fich.get('path', '').replace("/", "\\")
            details = f"{fich.get('artist', '?')} - {fich.get('title', '?')}"

            try:
                src_path = windows_vers_linux(chemin_windows)
            except ValueError as e:
                logger(tache_id, f"[ERREUR TRADUCTION] {details} -> {e}")
                erreurs += 1
                continue

            if not src_path.exists():
                # Tentative de résolution insensible à la casse (ex: .MP3 vs .mp3)
                src_path_resolved = resoudre_chemin_insensible(src_path)
                if not src_path_resolved.exists():
                    logger(tache_id, f"[ABSENT SUR DISQUE] {details} -> {src_path}")
                    erreurs += 1
                    continue
                else:
                    logger(tache_id, f"[CHEMIN RÉSOLU] {details} -> {src_path_resolved}")
                    src_path = src_path_resolved

            try:
                dst_path = Path(destination_finale) / src_path.name
                if dst_path.exists():
                    stem, suffix = dst_path.stem, dst_path.suffix
                    compteur = 1
                    while True:
                        nouveau_nom = dst_path.with_name(f"{stem}_{compteur}{suffix}")
                        if not nouveau_nom.exists():
                            dst_path = nouveau_nom
                            break
                        compteur += 1

                shutil.copy2(src_path, dst_path)
                logger(tache_id, f"[OK] {details} -> {dst_path.name}")
                copies += 1
            except Exception as e:
                logger(tache_id, f"[ÉCHEC COPIE] {details} -> {e}")
                erreurs += 1

    logger(tache_id, f"=== TERMINÉ === {copies} copié(s), {exclus} exclu(s) doublon AzuraCast, {erreurs} erreur(s). ===")


# ── Annulation de push en cours ──
def check_push_cancel(tache_id):
    """Vérifie si un flag PUSH_CANCEL existe pour cette tâche de push.
    Si oui, le consomme (passe à 'annule') et retourne True.
    Ouvre sa propre connexion DB (le worker n'a pas de connexion globale permanente)."""
    try:
        _db = pymysql.connect(**DB_CONFIG)
        chk = _db.cursor(pymysql.cursors.DictCursor)
        chk.execute(
            "SELECT id FROM taches_planifiees "
            "WHERE type_action = 'PUSH_CANCEL' "
            "AND statut = 'en_attente' "
            "AND JSON_EXTRACT(parametres, '$.push_task_id') = %s "
            "ORDER BY id DESC LIMIT 1",
            (tache_id,)
        )
        row = chk.fetchone()
        chk.close()
        if row:
            clr = _db.cursor()
            clr.execute(
                "UPDATE taches_planifiees SET statut = 'annule' WHERE id = %s",
                (row['id'],)
            )
            _db.commit()
            clr.close()
            _db.close()
            return True
        _db.close()
    except Exception:
        pass  # Ne pas interrompre le push pour une vérification échouée
    return False


# ══════════════════════════════════════════════════════
# TÂCHES AZURACAST API : PLAYLISTS
# ══════════════════════════════════════════════════════

def _extraire_donnees_playlists(raw_playlists):
    """
    Transforme les données brutes de l'API AzuraCast en données de cache.
    Utilise les champs réels de l'API : 'num_songs' et 'total_length'.
    L'API AzuraCast (GET /playlists) retourne notamment :
      - id, name, type, source, order, is_enabled
      - num_songs (nombre de titres)
      - total_length (durée totale en secondes)
    """
    resultats = []
    for p in raw_playlists:
        nb_tracks = int(p.get('num_songs', 0) or 0)
        total_duration = float(p.get('total_length', 0) or 0)
        resultats.append({
            'azura_id': p.get('id'),
            'name': p.get('name', ''),
            'type': p.get('type', 'default'),
            'source': p.get('source', 'songs'),
            'order': p.get('order', 'shuffle'),
            'is_enabled': 1 if p.get('is_enabled', False) else 0,
            'nb_tracks': nb_tracks,
            'total_duration': total_duration,
        })
    return resultats


def _assurer_cache_playlists_schema(default_station_id=None):
    """S'assure que la table azuracast_playlists_cache existe AVEC la colonne station_id
    (multi-station) et une UNIQUE KEY sur (azura_id, station_id).
    
    Sans cette colonne, l'API /api/azuracast/playlists ne filtre pas par station,
    toutes les playlists reviennent à chaque appel, et le badge "Station" du
    frontend affiche "?".
    
    Args:
        default_station_id: ID de station par défaut à utiliser pour les lignes
                            existantes lors de la migration (NULL → _DEFAULT_STATION_ID).
    """
    if default_station_id is None:
        print(f"[ATTENTION] _assurer_cache_playlists_schema : default_station_id absent — fallback station {_DEFAULT_STATION_ID} utilisé (migration)")  # Hotfix 2026.11.21-C
        default_station_id = _DEFAULT_STATION_ID
    try:
        db = pymysql.connect(**DB_CONFIG)
        cursor = db.cursor()
        
        # 1. Créer la table si elle n'existe pas du tout (avec colonne station_id)
        cursor.execute(
            """CREATE TABLE IF NOT EXISTS azuracast_playlists_cache (
                id INT AUTO_INCREMENT PRIMARY KEY,
                azura_id INT NOT NULL,
                name VARCHAR(255) NOT NULL,
                type VARCHAR(50),
                source VARCHAR(50),
                `order` VARCHAR(20),
                is_enabled TINYINT(1) DEFAULT 0,
                nb_tracks INT DEFAULT 0,
                total_duration INT DEFAULT 0,
                date_sync DATETIME DEFAULT CURRENT_TIMESTAMP,
                station_id TINYINT NOT NULL DEFAULT %s,
                UNIQUE KEY uq_azura_station (azura_id, station_id)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",
            (default_station_id,)
        )
        
        # 2. Détecter si la table préexistait SANS la colonne station_id (migration)
        cursor.execute(
            "SELECT COUNT(*) FROM information_schema.columns "
            "WHERE table_schema = DATABASE() AND table_name = 'azuracast_playlists_cache' "
            "AND column_name = 'station_id'"
        )
        col_existe = cursor.fetchone()
        has_station_col = (
            (isinstance(col_existe, dict) and col_existe.get('COUNT(*)', 0) > 0) or
            (isinstance(col_existe, (list, tuple)) and col_existe[0] > 0)
        )
        
        if not has_station_col:
            # Migration douce : ajouter la colonne station_id
            try:
                cursor.execute(
                    f"ALTER TABLE azuracast_playlists_cache "
                    f"ADD COLUMN station_id TINYINT NOT NULL DEFAULT {int(default_station_id)}"
                )
                print(f"[MIGRATION] Colonne 'station_id' ajoutée à azuracast_playlists_cache "
                      f"(default={default_station_id}). Les anciennes lignes sont associées "
                      f"à la station {default_station_id}.")
            except Exception as e:
                print(f"[MIGRATION] Impossible d'ajouter 'station_id' à azuracast_playlists_cache : {e}")
        
        # 3. Ajouter l'UNIQUE KEY si elle n'existe pas (permet l'UPSERT via INSERT ... ON DUPLICATE KEY)
        try:
            cursor.execute(
                "SELECT COUNT(*) FROM information_schema.statistics "
                "WHERE table_schema = DATABASE() AND table_name = 'azuracast_playlists_cache' "
                "AND index_name = 'uq_azura_station'"
            )
            idx_existe = cursor.fetchone()
            has_idx = (
                (isinstance(idx_existe, dict) and idx_existe.get('COUNT(*)', 0) > 0) or
                (isinstance(idx_existe, (list, tuple)) and idx_existe[0] > 0)
            )
            if not has_idx:
                cursor.execute(
                    "ALTER TABLE azuracast_playlists_cache "
                    "ADD UNIQUE KEY uq_azura_station (azura_id, station_id)"
                )
                print("[MIGRATION] UNIQUE KEY uq_azura_station ajoutée à azuracast_playlists_cache.")
        except Exception as e:
            # Pas bloquant : si l'index ne peut pas être ajouté (doublons existants ?), on continue
            print(f"[MIGRATION] Impossible d'ajouter l'UNIQUE KEY uq_azura_station : {e}")
        
        db.commit()
        cursor.close()
        db.close()
    except Exception as e:
        print(f"[MIGRATION] Erreur _assurer_cache_playlists_schema : {e}")


def _inserer_cache_playlists_sql(cache_data, station_id=None):
    """Insère les données de cache dans la table SQL azuracast_playlists_cache.
    Si station_id est fourni, ne supprime que les lignes de cette station (multi-station).
    Sinon, fallback : vide toute la table (compatibilité descendante)."""
    if station_id is None:
        station_id = _DEFAULT_STATION_ID
    db = pymysql.connect(**DB_CONFIG)
    cursor = db.cursor()
    # Détecter si la colonne station_id existe (migration multi-station)
    try:
        cursor.execute(
            "SELECT COUNT(*) FROM information_schema.columns "
            "WHERE table_schema = DATABASE() AND table_name = 'azuracast_playlists_cache' "
            "AND column_name = 'station_id'"
        )
        col_existe = cursor.fetchone()
        has_station_col = (
            (isinstance(col_existe, dict) and col_existe.get('COUNT(*)', 0) > 0) or
            (isinstance(col_existe, (list, tuple)) and col_existe[0] > 0)
        )
    except Exception:
        has_station_col = False

    if has_station_col:
        cursor.execute(
            "DELETE FROM azuracast_playlists_cache WHERE station_id = %s",
            (station_id,)
        )
        for pl in cache_data:
            cursor.execute(
                """INSERT INTO azuracast_playlists_cache
                   (azura_id, name, type, source, `order`, is_enabled, nb_tracks, total_duration, date_sync, station_id)
                   VALUES (%s, %s, %s, %s, %s, %s, %s, %s, NOW(), %s)""",
                (pl['azura_id'], pl['name'], pl['type'], pl['source'], pl['order'],
                 pl['is_enabled'], pl['nb_tracks'], pl['total_duration'], station_id)
            )
    else:
        # Compatibilité descendante : ancienne table sans colonne station_id
        cursor.execute("DELETE FROM azuracast_playlists_cache")
        for pl in cache_data:
            cursor.execute(
                """INSERT INTO azuracast_playlists_cache
                   (azura_id, name, type, source, `order`, is_enabled, nb_tracks, total_duration, date_sync)
                   VALUES (%s, %s, %s, %s, %s, %s, %s, %s, NOW())""",
                (pl['azura_id'], pl['name'], pl['type'], pl['source'], pl['order'],
                 pl['is_enabled'], pl['nb_tracks'], pl['total_duration'])
            )
    db.commit()
    cursor.close()
    db.close()


def _construire_dictionnaire_chemins_azuracast(station_id=None):
    """Interroge l'API AzuraCast pour construire un dictionnaire :
    normalisé('artiste - titre') → chemin_réel_dans_azuracast.
    Permet de résoudre le chemin des fichiers déjà présents pour les ajouter à une playlist.

    Args:
        station_id: ID de la station (ex: 6 ou 7). Si None, utilise la station par défaut (7).
    """
    if station_id is None:
        station_id = _DEFAULT_STATION_ID
    try:
        api_url, api_key = _url_key_for_station(station_id)
        headers = {"Authorization": f"Bearer {api_key}"}
        params = {"limit": 10000}
        resp = requests.get(api_url, headers=headers, params=params, timeout=60)
        if resp.status_code != 200:
            return {}

        data = resp.json()
        rows = data if isinstance(data, list) else data.get("rows", [])

        dictionnaire = {}
        for morceau in rows:
            if not isinstance(morceau, dict):
                continue
            artist = str(morceau.get("artist", "") or "").strip()
            title = str(morceau.get("title", "") or "").strip()
            path = str(morceau.get("path", "") or "").strip()
            if artist and title and path:
                cle = normaliser_pour_recherche(f"{artist} - {title}")
                dictionnaire[cle] = path
        return dictionnaire
    except Exception:
        return {}



# ═══════════════════════════════════════════════════════════════
# SYNC GRILLE WEB — Pousse grille.json vers l'hébergement airvs.fr
# ═══════════════════════════════════════════════════════════════
def executer_sync_grille_web(tache_id, parametres):
    """Publie la grille éditoriale vers la cible web ('chantier' ou 'prod').

    Deux modes pour obtenir le JSON :
      - Mode HTTP    : tire grille.json depuis le dashboard (token)
      - Mode Fichier : lit un fichier grille.json local (fallback/dépannage)

    Puis pousse vers la cible via le transport défini dans CIBLES_GRILLE_WEB
    (sftp → chantier sur VPS OVH, ftps → prod sur OVH mutualisé).
    Les identifiants ne transitent PLUS par les paramètres de la tâche :
    celle-ci ne porte que la clé 'target', résolue côté worker.

    Parametres attendus dans tache['parametres'] :
      - dashboard_url : URL LAN du dashboard (ex: http://192.168.1.39:5000)
      - api_token     : Token API du dashboard
      - target        : clé de CIBLES_GRILLE_WEB ('chantier' par défaut)
      - local_file    : (optionnel) Chemin local du grille.json en fallback
    """
    dashboard_url = parametres.get('dashboard_url', '').rstrip('/')
    api_token = parametres.get('api_token', '')
    local_file = parametres.get('local_file', '')

    # Résolution de la cible — aucun secret dans la DB, tout est ici
    target_id = parametres.get('target', 'chantier')
    cible = CIBLES_GRILLE_WEB.get(target_id)
    if not cible:
        logger(tache_id, f"ECHEC : cible grille inconnue '{target_id}' "
                         f"(cibles configurées : {', '.join(CIBLES_GRILLE_WEB)})")
        raise RuntimeError(f"Cible grille inconnue : {target_id}")

    logger(tache_id, "=== SYNC GRILLE WEB ===")

    # ── Etape 1 : obtenir le JSON de la grille ──
    grille_content = None
    source_desc = ""

    # Garde-fou : le worker ne doit jamais tirer la grille sur lui-même.
    # dashboard_url = 127.0.0.1/localhost ⇒ DASHBOARD_LAN_URL absente du
    # .env du dashboard Windows (ancien défaut de grille.py avant patch).
    if dashboard_url and ('127.0.0.1' in dashboard_url or 'localhost' in dashboard_url):
        logger(tache_id, "ECHEC : dashboard_url pointe vers 127.0.0.1/localhost")
        logger(tache_id, "→ renseignez DASHBOARD_LAN_URL dans le .env du dashboard "
                         "(URL LAN réelle de la machine Windows)")
        raise RuntimeError("dashboard_url invalide (127.0.0.1) : "
                           "DASHBOARD_LAN_URL absente du .env du dashboard")

    # Mode 1 : HTTP depuis le dashboard dev
    if dashboard_url and api_token:
        url = f"{dashboard_url}/api/grille_editoriale/grille.json?token={api_token}"
        logger(tache_id, f"Tirage HTTP depuis : {dashboard_url}/api/grille_editoriale/grille.json")
        try:
            resp = requests.get(url, timeout=15)
            if resp.status_code == 200:
                grille_content = resp.text
                source_desc = f"HTTP ({dashboard_url})"
                logger(tache_id, f"  OK - {len(grille_content)} octets recus")
            else:
                logger(tache_id, f"  Echec HTTP : status {resp.status_code}")
        except requests.RequestException as e:
            logger(tache_id, f"  Echec HTTP : {e}")

    # Mode 2 : fichier local (fallback ou mode fichier direct)
    if not grille_content and local_file:
        logger(tache_id, f"Tentative lecture fichier local : {local_file}")
        try:
            local_resolved = windows_vers_linux(local_file)
            with open(local_resolved, 'r', encoding='utf-8') as f:
                grille_content = f.read()
            source_desc = f"fichier ({local_file})"
            logger(tache_id, f"  OK - {len(grille_content)} octets lus")
        except Exception as e:
            logger(tache_id, f"  Echec lecture fichier : {e}")

    if not grille_content:
        logger(tache_id, "ECHEC : impossible d'obtenir la grille (ni HTTP, ni fichier)")
        raise RuntimeError("Impossible d'obtenir la grille - verifiez dashboard_url/api_token ou local_file")

    # Verifier que c'est du JSON valide
    try:
        data = json.loads(grille_content)
        # Format 1 (route /api/grille_editoriale/data du dashboard) :
        #   {"data": {"schedule": {"lundi": {"blocks": [...]}, ...}, "meta": {"label": "..."}}}
        # Format 2 (route /api/grille_editoriale/grille.json pour le worker,
        #           fonction _ge_generer_grille_dict) :
        #   {"version": "...", "jours": {"1": [...blocs...], ...}, "meta": {"nb_blocs": N}}
        # On supporte les deux formats pour la validation.
        if 'data' in data and 'schedule' in data.get('data', {}):
            # Format 1 (dashboard /data)
            nb_blocs = sum(len(d.get('blocks', [])) for d in data['data']['schedule'].values())
            meta_label = data['data'].get('meta', {}).get('label', '?')
        elif 'schedule' in data:
            # Format 1 variante sans enrobage data
            nb_blocs = sum(len(d.get('blocks', [])) for d in data['schedule'].values())
            meta_label = data.get('meta', {}).get('label', '?')
        elif 'jours' in data:
            # Format 2 (worker /grille.json)
            nb_blocs = sum(len(blocs) for blocs in data['jours'].values())
            meta_label = data.get('version', '?')
        else:
            nb_blocs = 0
            meta_label = '?'
        logger(tache_id, f"Grille valide - version '{meta_label}', {nb_blocs} bloc(s)")
    except json.JSONDecodeError as e:
        logger(tache_id, f"ECHEC : JSON invalide - {e}")
        raise RuntimeError(f"grille.json invalide : {e}")

    # ── Etape 2 : envoi vers la cible (transport selon le profil) ──
    if cible.get('transport') == 'sftp':
        _grille_push_sftp(tache_id, cible, grille_content)
    else:
        _grille_push_ftps(tache_id, cible, grille_content)

    logger(tache_id, f"grille.json publié sur {cible['host']} "
                     f"(cible : {target_id}, source : {source_desc})")
    logger(tache_id, "=== SYNC GRILLE WEB TERMINE ===")


def _grille_push_sftp(tache_id, cible, grille_content):
    """Pousse grille.json en SFTP (clé SSH) — cible 'chantier' sur VPS OVH.

    Upload atomique : écriture dans <fichier>.tmp puis rename côté serveur,
    pour que programme.html ne lise jamais un JSON partiellement écrit.
    Nécessite paramiko sur le worker : pip install paramiko

    Profil attendu (CIBLES_GRILLE_WEB) :
      host / port / user / password ou key_file / remote_dir / file_name
    """
    if not PARAMIKO_DISPONIBLE:
        raise RuntimeError("transport 'sftp' : module paramiko absent "
                           "(pip install paramiko sur le worker)")

    remote_dir = cible.get('remote_dir', '').strip('/')
    file_name = cible.get('file_name', 'grille.json')
    remote = f"/{remote_dir}/{file_name}" if remote_dir else f"/{file_name}"
    tmp = remote + '.tmp'

    logger(tache_id, f"Connexion SFTP : {cible['user']}@{cible['host']}:{cible.get('port', 22)}")
    client = paramiko.SSHClient()
    # known_hosts : rempli par une première connexion manuelle depuis le
    # worker (ssh -i <clé> <user>@<host>). On refuse les hôtes inconnus.
    client.load_system_host_keys()
    client.set_missing_host_key_policy(paramiko.RejectPolicy())
    try:
        client.connect(
            cible['host'],
            port=int(cible.get('port', 22)),
            username=cible['user'],
            password=cible.get('password') or None,
            key_filename=cible.get('key_file') or None,
            timeout=30,
        )
        sftp = client.open_sftp()
        try:
            sftp.putfo(BytesIO(grille_content.encode('utf-8')), tmp)
            sftp.posix_rename(tmp, remote)
            logger(tache_id, f"grille.json publié (SFTP, atomique) → {cible['host']}:{remote}")
        finally:
            sftp.close()
    except Exception as e:
        logger(tache_id, f"ECHEC SFTP : {e}")
        raise
    finally:
        client.close()


def _grille_push_ftps(tache_id, cible, grille_content):
    """Pousse grille.json en FTP-TLS explicite — cible 'prod' (OVH mutualisé).

    Ancienne étape 2 d'executer_sync_grille_web, extraite et profilée :
      - identifiants issus de CIBLES_GRILLE_WEB (plus de creds dans la DB)
      - fallback FTP plain SUPPRIMÉ (silencieux, envoyait la grille en clair)
      - upload atomique : STOR <fichier>.tmp puis rename (RNFR/RNTO,
        supporté par OVH) pour qu'un visiteur ne lise jamais un JSON partiel.

    Profil attendu (CIBLES_GRILLE_WEB) :
      host / port (21) / user / password / remote_dir / file_name
    """
    ftp_host = cible['host']
    ftp_user = cible['user']
    ftp_pass = cible.get('password', '')
    file_name = cible.get('file_name', 'grille.json')
    remote_dir = cible.get('remote_dir', '/')

    logger(tache_id, f"Connexion FTP-TLS : {ftp_user}@{ftp_host}")
    ftp = None
    try:
        ftp = ftplib.FTP_TLS(timeout=30)
        ftp.connect(ftp_host, int(cible.get('port', 21)))
        ftp.login(ftp_user, ftp_pass)
        ftp.prot_p()  # canal de données chiffré (obligatoire après login FTP-TLS)
        logger(tache_id, "  Connexion FTP-TLS établie (mode sécurisé)")

        # Naviguer vers le dossier distant (creer si necessaire)
        remote_dir = remote_dir.strip('/')
        if remote_dir:
            for part in remote_dir.split('/'):
                try:
                    ftp.cwd(part)
                except ftplib.error_perm:
                    ftp.mkd(part)
                    ftp.cwd(part)

        chemin_distant = f"/{remote_dir}/{file_name}" if remote_dir else f"/{file_name}"

        # Upload atomique : .tmp puis rename
        tmp_name = file_name + '.tmp'
        ftp.storbinary(f'STOR {tmp_name}', BytesIO(grille_content.encode('utf-8')))
        try:
            ftp.rename(tmp_name, file_name)
        except ftplib.all_errors:
            # Certains serveurs refusent RNTO sur un fichier existant
            try:
                ftp.delete(file_name)
            except ftplib.error_perm:
                pass
            ftp.rename(tmp_name, file_name)
        ftp.quit()
        logger(tache_id, f"grille.json publié (FTP-TLS, atomique) → {ftp_host}:{chemin_distant}")
    except ftplib.all_errors as e:
        logger(tache_id, f"ECHEC FTP : {e}")
        raise RuntimeError(f"Erreur FTP : {e}")


# ═══════════════════════════════════════════════════════════════════════
# ═══ BULK SCHEDULE AZURACAST ══════════════════════════════════════════
# Modifie en masse la planification de plusieurs playlists AzuraCast.
# 3 modes : insert_event, shift, json_override.
# 3 sous-modes : list (récupérer playlists), preview (dry-run), apply.
# ═══════════════════════════════════════════════════════════════════════

# Configuration AzuraCast API (déduite depuis les variables d'environnement)
def _bulk_get_azura_config():
    """Retourne (base_url, api_key) pour l'API AzuraCast.
    Réutilise la configuration existante du worker (config.json + constantes)."""
    try:
        base_url, api_key = _url_key_for_station(1)  # station 1 pour récupérer base_url
        # _url_key_for_station retourne /api/station/X/files — on veut /api
        import re as _re
        m = _re.match(r'^(https?://[^/]+)/api/', base_url)
        if m:
            return m.group(1) + '/api', api_key
        if '/api' in base_url:
            return base_url.split('/api')[0] + '/api', api_key
        return base_url.rstrip('/'), api_key
    except Exception:
        # Fallback sur les constantes
        base_url = AZURA_API_URL
        m = __import__('re').match(r'^(https?://[^/]+)/api/', base_url)
        if m:
            return m.group(1) + '/api', AZURA_API_KEY
        return base_url, AZURA_API_KEY


def _bulk_azura_request(method, path, json_payload=None, timeout=30):
    """Appel HTTP vers l'API AzuraCast via la bibliothèque requests (comme le reste du worker).
    Utilise X-API-Key (format attendu par AzuraCast v4 pour les endpoints /playlists)."""
    base_url, api_key = _bulk_get_azura_config()
    url = base_url + path

    headers = {
        'X-API-Key': api_key,
        'Authorization': f'Bearer {api_key}',  # fallback pour certains endpoints
        'Accept': 'application/json',
    }
    kwargs = {'headers': headers, 'timeout': timeout}
    if json_payload is not None:
        kwargs['json'] = json_payload

    try:
        resp = requests.request(method, url, **kwargs)
        try:
            return resp.status_code, resp.json()
        except ValueError:
            return resp.status_code, resp.text
    except requests.RequestException as e:
        return 0, str(e)


def _bulk_list_playlists(station_id):
    status, data = _bulk_azura_request('GET', f'/station/{station_id}/playlists')
    if status != 200:
        raise RuntimeError(f"GET playlists station {station_id} -> HTTP {status}: {data}")
    return data if isinstance(data, list) else []


def _bulk_get_playlist(station_id, playlist_id):
    status, data = _bulk_azura_request('GET', f'/station/{station_id}/playlists/{playlist_id}')
    if status != 200:
        raise RuntimeError(f"GET playlist {playlist_id} -> HTTP {status}: {data}")
    return data if isinstance(data, dict) else {}


def _bulk_update_playlist(station_id, playlist_id, payload):
    """Met à jour une playlist via PUT.
    URL: /station/{id}/playlist/{pid} (playlist SINGULIER, d'après azuracast_api.py)."""
    status, data = _bulk_azura_request(
        'PUT', f'/station/{station_id}/playlist/{playlist_id}', json_payload=payload
    )
    if status not in (200, 201, 204):
        raise RuntimeError(f"PUT playlist {playlist_id} -> HTTP {status}: {data}")


def _bulk_parse_time_to_minutes(t):
    """Convertit un temps en minutes depuis minuit.
    Gère 3 formats :
    - Entier AzuraCast : 600 → 06:00 → 360 min, 1100 → 11:00 → 660 min
    - String 'HH:MM' : '06:00' → 360 min
    - String 'HH:MM:SS' : '06:00:00' → 360 min
    """
    if isinstance(t, (int, float)):
        # Format AzuraCast : entier HHMM (ex: 600 = 06:00, 1100 = 11:00, 1330 = 13:30)
        t_int = int(t)
        hours = t_int // 100
        minutes = t_int % 100
        return hours * 60 + minutes
    # Format string
    parts = str(t).split(':')
    if len(parts) >= 2:
        return int(parts[0]) * 60 + int(parts[1])
    return 0


def _bulk_minutes_to_azura_int(minutes):
    """Convertit des minutes depuis minuit vers le format entier AzuraCast (HHMM).
    Ex: 360 → 600, 660 → 1100, 840 → 1400
    """
    hours = minutes // 60
    mins = minutes % 60
    return hours * 100 + mins


def _bulk_build_payload(current, schedule_cfg=None):
    """Construit le payload PUT en mode WHITELIST — n'envoie que les champs
    autorisés en écriture par AzuraCast. Évite les HTTP 500 causés par les
    champs read-only (station_id, podcasts, etc.)."""

    WRITABLE = {
        'name', 'is_enabled', 'playback_mode', 'weight',
        'include_in_requests', 'include_in_automation',
        'avoid_duplicates', 'duplicate_prevention_time',
        'schedule_items',
    }

    payload = {k: v for k, v in current.items() if k in WRITABLE}

    if schedule_cfg:
        clean = {k: v for k, v in schedule_cfg.items() if not str(k).startswith('_')}
        if 'schedule_items' in clean:
            payload['schedule_items'] = [
                {k: v for k, v in item.items() if not str(k).startswith('_')}
                for item in clean['schedule_items']
            ]
        for k, v in clean.items():
            if k != 'schedule_items' and k in WRITABLE:
                payload[k] = v
    return payload


def _bulk_summarize_change(before, after_payload):
    diffs = []
    interesting = {
        'name', 'is_enabled', 'playback_mode', 'weight',
        'include_in_requests', 'include_in_automation',
        'avoid_duplicates', 'duplicate_prevention_time', 'schedule_items',
    }
    all_keys = set(before.keys()) | set(after_payload.keys())
    for key in sorted(all_keys & interesting):
        old = before.get(key, '<absent>')
        new = after_payload.get(key, '<absent>')
        if old != new:
            diffs.append({'field': key, 'before': old, 'after': new})
    return diffs


def _bulk_is_item_active_today(item, target_date=None):
    """Vérifie si un schedule_item est actif à la date donnée (ou aujourd'hui).
    AzuraCast utilise start_date et end_date (format YYYY-MM-DD) pour limiter
    la période d'activité d'un schedule_item. Si les deux sont None, l'item
    est actif en permanence.
    """
    if target_date is None:
        target_date = datetime.now().strftime('%Y-%m-%d')

    start_date = item.get('start_date')
    end_date = item.get('end_date')

    # Pas de restriction de période → actif
    if not start_date and not end_date:
        return True

    # Vérifier start_date
    if start_date and target_date < start_date:
        return False

    # Vérifier end_date
    if end_date and target_date > end_date:
        return False

    return True


def _bulk_compute_insert_event(playlists, insert_start, insert_duration_min, insert_playlist_id, insert_day=None):
    """Calcule les modifications pour insérer un événement.

    Quand insert_day est spécifié, les schedule_items multi-jours sont scindés :
    - L'item original garde tous ses jours SAUF insert_day (horaires inchangés)
    - Un ou deux nouveaux items sont créés pour insert_day uniquement,
      avec les horaires découpés autour de l'événement

    Exemple : événement jeudi 19:00-20:00, item days=[1,2,4,5] 18:00-22:00
      → Item 1 : days=[1,2,5] 18:00-22:00 (inchangé pour lun/mar/ven)
      → Item 2 : days=[4] 18:00-19:00 (jeudi avant événement)
      → Item 3 : days=[4] 20:00-22:00 (jeudi après événement)
    """
    insert_end = insert_start + insert_duration_min
    results = []
    for pl in playlists:
        if pl.get('id') == insert_playlist_id:
            continue
        current_items = pl.get('schedule_items', []) or []
        new_items = []
        changed = False
        for item in current_items:
            # Filtrer par période (start_date / end_date)
            if not _bulk_is_item_active_today(item):
                new_items.append(dict(item))
                continue

            item_start = _bulk_parse_time_to_minutes(item.get('start_time', 0))
            item_end = _bulk_parse_time_to_minutes(item.get('end_time', 0))
            if item_end <= item_start:
                item_end += 24 * 60

            # Vérifier le chevauchement horaire
            if item_start >= insert_end or item_end <= insert_start:
                # Pas de chevauchement → item inchangé
                new_items.append(dict(item))
                continue

            # Il y a chevauchement horaire
            item_days = item.get('days', [])

            if insert_day is not None and item_days and insert_day in item_days and len(item_days) > 1:
                # CAS SPÉCIAL : item multi-jours incluant insert_day
                # → scinder en deux : autres jours (inchangé) + insert_day (découpé)
                changed = True

                # 1. Item pour les autres jours (horaires inchacts)
                other_days = [d for d in item_days if d != insert_day]
                if other_days:
                    item_other = dict(item)
                    item_other['days'] = other_days
                    if 'id' in item_other:
                        del item_other['id']
                    new_items.append(item_other)

                # 2. Items pour insert_day uniquement (découpés)
                # Partie avant l'événement
                if item_start < insert_start:
                    part1 = dict(item)
                    part1['days'] = [insert_day]
                    part1['start_time'] = _bulk_minutes_to_azura_int(item_start % (24 * 60))
                    part1['end_time'] = _bulk_minutes_to_azura_int(insert_start % (24 * 60))
                    if 'id' in part1:
                        del part1['id']
                    new_items.append(part1)

                # Partie après l'événement
                if item_end > insert_end:
                    part2 = dict(item)
                    part2['days'] = [insert_day]
                    part2['start_time'] = _bulk_minutes_to_azura_int(insert_end % (24 * 60))
                    part2['end_time'] = _bulk_minutes_to_azura_int(item_end % (24 * 60))
                    if 'id' in part2:
                        del part2['id']
                    new_items.append(part2)

            elif insert_day is not None and item_days and insert_day not in item_days:
                # L'item ne joue pas le jour de l'insertion → inchangé
                new_items.append(dict(item))

            elif insert_day is not None and not item_days:
                # L'item joue tous les jours (days vide) mais insert_day est spécifié
                # → scinder : tous les jours sauf insert_day (inchangé) + insert_day (découpé)
                changed = True

                # 1. Item pour tous les jours sauf insert_day
                # (AzuraCast ne supporte pas "tous les jours sauf X" avec days vide,
                # donc on liste explicitement les 6 autres jours)
                all_days = [1, 2, 3, 4, 5, 6, 7]
                other_days = [d for d in all_days if d != insert_day]
                item_other = dict(item)
                item_other['days'] = other_days
                if 'id' in item_other:
                    del item_other['id']
                new_items.append(item_other)

                # 2. Items pour insert_day uniquement (découpés)
                if item_start < insert_start:
                    part1 = dict(item)
                    part1['days'] = [insert_day]
                    part1['start_time'] = _bulk_minutes_to_azura_int(item_start % (24 * 60))
                    part1['end_time'] = _bulk_minutes_to_azura_int(insert_start % (24 * 60))
                    if 'id' in part1:
                        del part1['id']
                    new_items.append(part1)

                if item_end > insert_end:
                    part2 = dict(item)
                    part2['days'] = [insert_day]
                    part2['start_time'] = _bulk_minutes_to_azura_int(insert_end % (24 * 60))
                    part2['end_time'] = _bulk_minutes_to_azura_int(item_end % (24 * 60))
                    if 'id' in part2:
                        del part2['id']
                    new_items.append(part2)

            else:
                # insert_day non spécifié, ou item mono-jour correspondant à insert_day
                # → découpage simple (comportement précédent)
                changed = True

                if item_start < insert_start:
                    part1 = dict(item)
                    part1['start_time'] = _bulk_minutes_to_azura_int(item_start % (24 * 60))
                    part1['end_time'] = _bulk_minutes_to_azura_int(insert_start % (24 * 60))
                    if 'id' in part1:
                        del part1['id']
                    new_items.append(part1)

                if item_end > insert_end:
                    part2 = dict(item)
                    part2['start_time'] = _bulk_minutes_to_azura_int(insert_end % (24 * 60))
                    part2['end_time'] = _bulk_minutes_to_azura_int(item_end % (24 * 60))
                    if 'id' in part2:
                        del part2['id']
                    new_items.append(part2)

        if changed:
            diffs = _bulk_summarize_change(pl, {'schedule_items': new_items})
            results.append((pl, new_items, diffs))
    return results


def _bulk_compute_shift(playlists, delta_minutes):
    """Décale toutes les schedule_items de delta_minutes.
    Les schedule_items d'AzuraCast utilisent start_time/end_time au format entier HHMM.
    """
    results = []
    for pl in playlists:
        current_items = pl.get('schedule_items', []) or []
        new_items = []
        changed = False
        for item in current_items:
            item_start = _bulk_parse_time_to_minutes(item.get('start_time', 0))
            item_end = _bulk_parse_time_to_minutes(item.get('end_time', 0))
            if item_end <= item_start:
                item_end += 24 * 60
            new_start = (item_start + delta_minutes) % (24 * 60)
            new_end = (item_end + delta_minutes) % (24 * 60)
            new_item = dict(item)
            new_item['start_time'] = _bulk_minutes_to_azura_int(new_start)
            new_item['end_time'] = _bulk_minutes_to_azura_int(new_end)
            new_items.append(new_item)
            if new_item['start_time'] != item.get('start_time') or new_item['end_time'] != item.get('end_time'):
                changed = True
        if changed:
            diffs = _bulk_summarize_change(pl, {'schedule_items': new_items})
            results.append((pl, new_items, diffs))
    return results


def _bulk_backup_state(station_id, playlists):
    """Sauvegarde l'état des playlists dans un fichier JSON horodaté."""
    backup_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'backups', 'bulk_schedule')
    os.makedirs(backup_dir, exist_ok=True)
    ts = datetime.now().strftime('%Y%m%d_%H%M%S')
    path = os.path.join(backup_dir, f'backup_station{station_id}_{ts}.json')
    with open(path, 'w', encoding='utf-8') as f:
        json.dump({
            'station_id': station_id,
            'backed_up_at': ts,
            'playlists': playlists,
        }, f, ensure_ascii=False, indent=2, default=str)
    return path


def _bulk_store_result(tache_id, result_dict):
    """Stocke le résultat JSON dans la colonne 'log_resultat' de taches_planifiees.
    Utilise un UPDATE direct (pas CONCAT) pour remplacer le contenu par le JSON seul,
    précédé d'un marqueur pour que le dashboard puisse le retrouver."""
    try:
        db = pymysql.connect(**DB_CONFIG)
        cursor = db.cursor()
        result_json = json.dumps(result_dict, ensure_ascii=False, default=str)
        # Marqueur + JSON — le dashboard cherche ce marqueur
        marker = "__BULK_RESULT__:"
        cursor.execute(
            "UPDATE taches_planifiees SET log_resultat = CONCAT(log_resultat, %s) WHERE id = %s",
            (marker + result_json + "\n", tache_id)
        )
        db.commit()
        cursor.close()
        db.close()
    except Exception as e:
        print(f"[Bulk schedule] Erreur stockage résultat: {e}")


def _grille_hhmm_to_minutes(hhmm):
    """Convertit un entier HHMM (ex: 900 → 540, 2200 → 1320) en minutes depuis minuit."""
    if hhmm is None:
        return None
    hhmm = int(hhmm)
    heures = hhmm // 100
    minutes = hhmm % 100
    return heures * 60 + minutes


def _grille_jours_noms(days_list):
    """Convertit une liste de jours ISO-8601 (1=Lundi…7=Dimanche) en noms français abrégés."""
    noms = {1: 'Lun', 2: 'Mar', 3: 'Mer', 4: 'Jeu', 5: 'Ven', 6: 'Sam', 7: 'Dim'}
    return [noms.get(d, str(d)) for d in (days_list or [])]


def executer_grille_editoriale_azura(tache_id, parametres):
    """Exécute une tâche GRILLE_EDITORIALE_AZURA.

    Récupère les playlists programmées d'une station via l'API AzuraCast,
    les structure par tranches horaires pour pré-remplir la grille éditoriale.
    Le résultat est renvoyé via __BULK_RESULT__ dans log_resultat.
    """
    station_id = parametres.get('station_id')
    if not station_id:
        raise RuntimeError("station_id requis dans parametres")

    logger(tache_id, f"=== GRILLE EDITORIALE AZURA (station {station_id}) ===")

    # Récupérer toutes les playlists de la station via l'API AzuraCast
    try:
        playlists = _bulk_list_playlists(station_id)
    except Exception as e:
        logger(tache_id, f"Erreur API playlists station {station_id} : {e}")
        raise RuntimeError(f"Erreur API playlists : {e}")

    logger(tache_id, f"  {len(playlists)} playlist(s) récupérée(s) pour station {station_id}")

    if not playlists or not isinstance(playlists, list):
        result = {
            'station_id': station_id,
            'blocs': [],
            'total_blocs': 0,
            'auto_count': 0,
            'multi_count': 0,
            'message': 'Aucune playlist retournée par AzuraCast'
        }
        logger(tache_id, "__BULK_RESULT__:" + json.dumps(result, ensure_ascii=False))
        return

    # Filtrer : uniquement les playlists activées avec des schedule_items
    playlists_schedulees = []
    for pl in playlists:
        if not isinstance(pl, dict):
            continue
        if not pl.get('is_enabled', False):
            continue
        items = pl.get('schedule_items') or []
        if not items:
            continue
        playlists_schedulees.append(pl)

    if not playlists_schedulees:
        result = {
            'station_id': station_id,
            'blocs': [],
            'total_blocs': 0,
            'auto_count': 0,
            'multi_count': 0,
            'message': 'Aucune playlist programmée (schedule_items) trouvée'
        }
        logger(tache_id, "__BULK_RESULT__:" + json.dumps(result, ensure_ascii=False))
        return

    # Construire les tranches horaires à partir des schedule_items
    tranches_brutes = []
    for pl in playlists_schedulees:
        pl_info = {
            'id': pl.get('id'),
            'name': pl.get('name', ''),
            'weight': pl.get('weight', 1),
            'source': pl.get('source', ''),
            'order': pl.get('order', ''),
            'is_enabled': pl.get('is_enabled', True),
            'num_songs': pl.get('num_songs', 0),
        }
        for si in pl.get('schedule_items', []):
            start_min = _grille_hhmm_to_minutes(si.get('start_time'))
            end_min = _grille_hhmm_to_minutes(si.get('end_time'))
            days = si.get('days') or []
            if start_min is not None and end_min is not None:
                tranches_brutes.append({
                    'start_min': start_min,
                    'end_min': end_min,
                    'days': days,
                    'playlist': pl_info,
                })

    # Regrouper par tranche horaire identique (start, end, days)
    from collections import defaultdict
    groupes = defaultdict(list)
    for t in tranches_brutes:
        cle = (t['start_min'], t['end_min'], frozenset(t['days']))
        groupes[cle].append(t)

    # Construire les blocs de la grille
    blocs = []
    for (start_min, end_min, days_set), items in sorted(groupes.items()):
        days_list = sorted(days_set)
        start_h = start_min // 60
        start_m = start_min % 60
        end_h = end_min // 60
        end_m = end_min % 60
        tranche_label = f"{start_h:02d}h{start_m:02d}-{end_h:02d}h{end_m:02d}"

        playlists_du_bloc = []
        poids_list = []
        for item in items:
            pl = item['playlist']
            playlists_du_bloc.append({
                'id': pl['id'],
                'name': pl['name'],
                'weight': pl['weight'],
                'source': pl['source'],
                'order': pl['order'],
                'is_enabled': pl['is_enabled'],
                'num_songs': pl['num_songs'],
                'schedule_days': _grille_jours_noms(item['days']),
            })
            poids_list.append(pl['weight'])

        nb = len(playlists_du_bloc)
        if nb == 1:
            mode = 'auto'
            badge = None
        else:
            mode = 'multi'
            poids_str = '/'.join(str(p) for p in sorted(poids_list, reverse=True))
            badge = f"{nb} playlists (poids {poids_str}) — saisie manuelle"

        blocs.append({
            'tranche': tranche_label,
            'start_time': start_h * 100 + start_m,
            'end_time': end_h * 100 + end_m,
            'days': _grille_jours_noms(days_list),
            'mode': mode,
            'playlists': playlists_du_bloc,
            'badge': badge,
        })

    result = {
        'station_id': station_id,
        'blocs': blocs,
        'total_blocs': len(blocs),
        'auto_count': sum(1 for b in blocs if b['mode'] == 'auto'),
        'multi_count': sum(1 for b in blocs if b['mode'] == 'multi'),
    }

    logger(tache_id, f"  {len(blocs)} bloc(s) construit(s) ({result['auto_count']} auto, {result['multi_count']} multi)")
    logger(tache_id, "__BULK_RESULT__:" + json.dumps(result, ensure_ascii=False))


def executer_bulk_schedule(tache_id, parametres):
    """Exécute une tâche BULK_SCHEDULE.

    Sous-modes :
    - list : récupère les playlists d'une station
    - preview : calcule les modifications (dry-run)
    - apply : applique les modifications (avec backup)
    """
    sub_mode = parametres.get('sub_mode', '')
    station_id = parametres.get('station_id')

    if not sub_mode or not station_id:
        raise RuntimeError("sub_mode et station_id requis")

    logger(tache_id, f"=== BULK SCHEDULE (sub_mode={sub_mode}, station={station_id}) ===")

    # ── Sous-mode LIST : récupérer les playlists ──
    if sub_mode == 'list':
        all_playlists = _bulk_list_playlists(station_id)
        detailed = []
        for pl in all_playlists:
            try:
                d = _bulk_get_playlist(station_id, pl['id'])
                detailed.append({
                    'id': d.get('id'),
                    'name': d.get('name', '?'),
                    'is_enabled': d.get('is_enabled', False),
                    'schedule_items': d.get('schedule_items', []) or [],
                    'playback_mode': d.get('playback_mode', ''),
                    'weight': d.get('weight', 0),
                })
            except Exception as e:
                logger(tache_id, f"  Erreur détail playlist {pl.get('id')}: {e}")

        result = {'status': 'ok', 'playlists': detailed}
        logger(tache_id, f"  {len(detailed)} playlist(s) récupérée(s)")
        logger(tache_id, "__BULK_RESULT__:" + json.dumps(result, ensure_ascii=False, default=str))
        return

    # ── Sous-mode PREVIEW : calculer les modifications ──
    if sub_mode == 'preview':
        mode = parametres.get('mode', '')
        all_playlists_raw = _bulk_list_playlists(station_id)
        logger(tache_id, f"  _bulk_list_playlists returned {len(all_playlists_raw)} playlist(s)")

        # La liste GET /playlists retourne déjà les schedule_items complets.
        # On filtre les playlists désactivées (is_enabled=false) car elles ne
        # jouent pas à l'antenne et ne doivent pas être décalées.
        detailed = []
        for pl in all_playlists_raw:
            if not pl.get('is_enabled', False):
                continue  # Playlist désactivée — on l'ignore
            if pl.get('schedule_items') is not None:
                detailed.append(pl)
            else:
                try:
                    d = _bulk_get_playlist(station_id, pl['id'])
                    detailed.append(d)
                except Exception:
                    pass
        logger(tache_id, f"  detailed: {len(detailed)} playlist(s) avec schedule_items")

        planned = []

        if mode == 'insert_event':
            insert_cfg = parametres.get('insert', {})
            insert_playlist_id = insert_cfg.get('playlist_id')
            start_time = insert_cfg.get('start_time', '')
            duration_min = int(insert_cfg.get('duration_minutes', 0))
            insert_start = _bulk_parse_time_to_minutes(start_time)

            # Debug: log what we received
            logger(tache_id, f"  insert_playlist_id={insert_playlist_id} start={start_time} dur={duration_min}")

            results = _bulk_compute_insert_event(detailed, insert_start, duration_min, insert_playlist_id, insert_cfg.get('day'))
            for pl, new_items, diffs in results:
                # Résumé compact : ne pas renvoyer tout le schedule_items
                # (trop volumineux pour log_resultat). L'apply recalculera.
                planned.append({
                    'playlist_id': pl['id'],
                    'name': pl.get('name', '?'),
                    'changes': len(diffs),
                    'old_items': len(pl.get('schedule_items', []) or []),
                    'new_items_count': len(new_items),
                })

            insert_pl = next((p for p in detailed if p.get('id') == insert_playlist_id), None)
            insert_info = None
            if insert_pl:
                end_time_min = (insert_start + duration_min) % (24 * 60)
                insert_info = {
                    'playlist_id': insert_playlist_id,
                    'name': insert_pl.get('name', '?'),
                    'start_time': _bulk_minutes_to_azura_int(insert_start),
                    'end_time': _bulk_minutes_to_azura_int(end_time_min),
                }

            result = {
                'status': 'ok', 'mode': mode,
                'planned_updates': planned,
                'insert_playlist': insert_info,
                'total_affected': len(planned),
            }

        elif mode == 'shift':
            shift_cfg = parametres.get('shift', {})
            playlist_ids = shift_cfg.get('playlist_ids', [])
            delta_min = int(shift_cfg.get('delta_minutes', 0))

            shift_playlists = [p for p in detailed if p.get('id') in playlist_ids]
            results = _bulk_compute_shift(shift_playlists, delta_min)
            for pl, new_items, diffs in results:
                planned.append({
                    'playlist_id': pl['id'],
                    'name': pl.get('name', '?'),
                    'changes': len(diffs),
                    'old_items': len(pl.get('schedule_items', []) or []),
                    'new_items_count': len(new_items),
                })

            result = {
                'status': 'ok', 'mode': mode,
                'planned_updates': planned,
                'total_affected': len(planned),
            }

        elif mode == 'json_override':
            jo_cfg = parametres.get('json_override', {})
            playlist_ids = jo_cfg.get('playlist_ids', [])
            schedule_config = jo_cfg.get('schedule_config', {})

            for pid in playlist_ids:
                current = next((p for p in detailed if p.get('id') == pid), None)
                if not current:
                    try:
                        current = _bulk_get_playlist(station_id, pid)
                    except Exception:
                        continue
                payload = _bulk_build_payload(current, schedule_config)
                diffs = _bulk_summarize_change(current, payload)
                if diffs:
                    planned.append({
                        'playlist_id': pid,
                        'name': current.get('name', '?'),
                        'changes': len(diffs),
                    })

            result = {
                'status': 'ok', 'mode': mode,
                'planned_updates': planned,
                'total_affected': len(planned),
            }
        else:
            raise RuntimeError(f"Mode inconnu: {mode}")

        logger(tache_id, f"  {len(planned)} playlist(s) affectée(s)")
        # Stocker le résultat JSON dans log_resultat
        logger(tache_id, "__BULK_RESULT__:" + json.dumps(result, ensure_ascii=False, default=str))
        return

    # ── Sous-mode APPLY : appliquer les modifications ──
    if sub_mode == 'apply':
        mode = parametres.get('mode', '')

        # Recalculer les modifications localement (le preview ne renvoie qu'un résumé)
        all_playlists_raw = _bulk_list_playlists(station_id)
        detailed = []
        for pl in all_playlists_raw:
            if not pl.get('is_enabled', False):
                continue
            if pl.get('schedule_items') is not None:
                detailed.append(pl)
            else:
                try:
                    detailed.append(_bulk_get_playlist(station_id, pl['id']))
                except Exception:
                    pass

        updates = []
        insert_playlist = None
        selected_ids = parametres.get('selected_playlist_ids', None)

        if mode == 'insert_event':
            insert_cfg = parametres.get('insert', {})
            insert_playlist_id = insert_cfg.get('playlist_id')
            start_time = insert_cfg.get('start_time', '')
            duration_min = int(insert_cfg.get('duration_minutes', 0))
            insert_start = _bulk_parse_time_to_minutes(start_time)

            results = _bulk_compute_insert_event(detailed, insert_start, duration_min, insert_playlist_id, insert_cfg.get('day'))
            for pl, new_items, diffs in results:
                # Filtrer par les IDs sélectionnés par l'utilisateur
                if selected_ids is not None and pl['id'] not in selected_ids:
                    continue
                updates.append({
                    'playlist_id': pl['id'],
                    'new_schedule_items': new_items,
                })

            insert_pl = next((p for p in detailed if p.get('id') == insert_playlist_id), None)
            if insert_pl:
                end_time_min = (insert_start + duration_min) % (24 * 60)
                insert_playlist = {
                    'playlist_id': insert_playlist_id,
                    'new_schedule_items': [{
                        'start_time': _bulk_minutes_to_azura_int(insert_start),
                        'end_time': _bulk_minutes_to_azura_int(end_time_min),
                    }],
                }

        elif mode == 'shift':
            shift_cfg = parametres.get('shift', {})
            playlist_ids = shift_cfg.get('playlist_ids', [])
            delta_min = int(shift_cfg.get('delta_minutes', 0))

            shift_playlists = [p for p in detailed if p.get('id') in playlist_ids]
            results = _bulk_compute_shift(shift_playlists, delta_min)
            for pl, new_items, diffs in results:
                if selected_ids is not None and pl['id'] not in selected_ids:
                    continue
                updates.append({
                    'playlist_id': pl['id'],
                    'new_schedule_items': new_items,
                })

        elif mode == 'json_override':
            jo_cfg = parametres.get('json_override', {})
            playlist_ids = jo_cfg.get('playlist_ids', [])
            schedule_config = jo_cfg.get('schedule_config', {})

            for pid in playlist_ids:
                current = next((p for p in detailed if p.get('id') == pid), None)
                if not current:
                    try:
                        current = _bulk_get_playlist(station_id, pid)
                    except Exception:
                        continue
                payload = _bulk_build_payload(current, schedule_config)
                updates.append({
                    'playlist_id': pid,
                    'new_payload': payload,
                })

        # 1. Backup (utiliser les données de la liste, pas de GET individuel)
        backup_playlists = []
        for u in updates:
            pl_data = next((p for p in detailed if p.get('id') == u['playlist_id']), None)
            if pl_data:
                backup_playlists.append(pl_data)
        if insert_playlist:
            pl_data = next((p for p in detailed if p.get('id') == insert_playlist['playlist_id']), None)
            if pl_data:
                backup_playlists.append(pl_data)
        backup_path = _bulk_backup_state(station_id, backup_playlists)
        logger(tache_id, f"  Backup: {backup_path}")

        # 2. Appliquer les modifications (utiliser les données de la liste, pas de GET individuel)
        success = 0
        failures = []
        for u in updates:
            pid = u['playlist_id']
            try:
                # Utiliser les données de la liste (detailed) au lieu de _bulk_get_playlist
                current = next((p for p in detailed if p.get('id') == pid), None)
                if not current:
                    raise RuntimeError(f"Playlist {pid} non trouvée dans la liste")
                if 'new_schedule_items' in u:
                    payload = _bulk_build_payload(current, {'schedule_items': u['new_schedule_items']})
                elif 'new_payload' in u:
                    payload = u['new_payload']
                else:
                    continue
                _bulk_update_playlist(station_id, pid, payload)
                success += 1
                time.sleep(0.1)
            except Exception as e:
                failures.append({'playlist_id': pid, 'error': str(e)})

        # 3. Playlist à insérer (mode insert_event)
        if insert_playlist and mode == 'insert_event':
            try:
                pid = insert_playlist['playlist_id']
                current = next((p for p in detailed if p.get('id') == pid), None)
                if not current:
                    raise RuntimeError(f"Playlist {pid} non trouvée dans la liste")
                payload = _bulk_build_payload(current, {'schedule_items': insert_playlist['new_schedule_items']})
                _bulk_update_playlist(station_id, pid, payload)
                success += 1
            except Exception as e:
                failures.append({'playlist_id': pid, 'error': str(e)})

        result = {
            'status': 'ok' if not failures else 'partial',
            'message': f'{success} OK / {len(failures)} échec(s)',
            'success': success,
            'failures': failures,
            'backup_path': backup_path,
        }
        logger(tache_id, f"  {success} OK / {len(failures)} échec(s)")
        logger(tache_id, "__BULK_RESULT__:" + json.dumps(result, ensure_ascii=False, default=str))
        return

    raise RuntimeError(f"Sub-mode inconnu: {sub_mode}")


def executer_creer_playlist_azura(tache_id, parametres):
    """
    Crée une playlist dans AzuraCast et y importe les fichiers via M3U.
    Si une playlist du même nom existe déjà, les fichiers y sont ajoutés (fusion).
    Les fichiers marqués in_azura=True sont résolus via l'API pour trouver leur chemin réel.

    Parametres (depuis taches_planifiees.parametres, JSON) :
      - station_id: ID de la station cible (ex: 6 ou 7). Fallback 7 si absent.
    """
    # station_id (multi-station). Hotfix 2026.11.21-C : fallback VERBEUX
    # (voir _resoudre_station_id_tache) au lieu du défaut silencieux.
    station_id = _resoudre_station_id_tache(tache_id, parametres, 'executer_creer_playlist_azura')
    try:
        station_id = int(station_id)
    except (ValueError, TypeError):
        station_id = _DEFAULT_STATION_ID

    api = get_azura_api(station_id)
    if not api:
        logger(tache_id, "ERREUR FATALE: Module azuracast_api non disponible.")
        logger(tache_id, "Vérifiez que azuracast_api.py est dans le même répertoire que worker_ubuntu.py")
        logger(tache_id, "=== TERMINÉ PLAYLIST AZURACAST (ERREUR) ===")
        return

    nom_playlist = parametres.get('nom_playlist', f'Playlist_{datetime.now().strftime("%Y%m%d_%H%M")}')
    fichiers = parametres.get('fichiers', [])
    dossier_cible = parametres.get('dossier_cible', 'imports_push')
    pl_type = parametres.get('type', 'default')
    pl_order = parametres.get('order', 'shuffle')
    mode_fusion = parametres.get('mode_fusion', 'ajouter')  # 'ajouter' ou 'creer_nouveau'
    # is_enabled : par défaut True (comportement historique). Si False, la playlist
    # est créée désactivée (utile pour Programmation avancée en mode creer_nouvelle
    # afin d'éviter qu'une playlist sans schedule ne joue 24/7).
    is_enabled = bool(parametres.get('is_enabled', True))

    # Forcer le type 'default' si la valeur n'est pas valide dans AzuraCast
    TYPES_VALIDES = ('default', 'once_per_x_songs', 'once_per_x_minutes', 'once_per_hour', 'custom')
    if pl_type not in TYPES_VALIDES:
        logger(tache_id, f"ATTENTION: Type '{pl_type}' non supporté. Utilisation de 'default'.")
        pl_type = 'default'

    # ── Vérification d'annulation push avant de commencer les appels API playlist ──
    # On utilise le push_task_id s'il est dans les paramètres, sinon le tache_id lui-même
    _push_task_id = parametres.get('push_task_id') or tache_id
    if check_push_cancel(_push_task_id):
        logger(tache_id, "=== ANNULÉ === Avant création/ajout playlist ===")
        return

    logger(tache_id, f"DÉBUT CRÉATION PLAYLIST AZURACAST (station {station_id})")
    logger(tache_id, f"   Nom    : {nom_playlist}")
    logger(tache_id, f"   Type   : {pl_type}")
    logger(tache_id, f"   Ordre  : {pl_order}")
    logger(tache_id, f"   État   : {'ACTIVÉE' if is_enabled else 'DÉSACTIVÉE (anti-24/7)'}")
    logger(tache_id, f"   Dossier: {dossier_cible}")
    logger(tache_id, f"   Fichiers: {len(fichiers)} titre(s)")

    # Vérification de la connexion API avant de commencer
    try:
        logger(tache_id, "Test de connexion à l'API AzuraCast...")
        test_playlists = api.list_playlists()
        logger(tache_id, f"API joignable — {len(test_playlists)} playlist(s) existante(s)")
    except AzuraCastAPIError as e:
        logger(tache_id, f"ERREUR CONNEXION API : {e}")
        logger(tache_id, f"   Code HTTP : {e.status_code}")
        logger(tache_id, "=== TERMINÉ PLAYLIST AZURACAST (ERREUR) ===")
        return
    except Exception as e:
        logger(tache_id, f"ERREUR RÉSEAU : Impossible de joindre AzuraCast")
        logger(tache_id, f"   Détail : {type(e).__name__} — {e}")
        logger(tache_id, "=== TERMINÉ PLAYLIST AZURACAST (ERREUR) ===")
        return

    try:
        playlist_id = None
        mode_utilise = "creation"

        # ── Vérifier si une playlist du même nom existe déjà ──
        playlist_existante = api.find_playlist_by_name(nom_playlist)

        if playlist_existante:
            playlist_id = playlist_existante.get('id')
            nb_existants = len(playlist_existante.get('items', []))

            if mode_fusion == 'creer_nouveau':
                # Mode : créer une nouvelle playlist avec un nom incrémenté
                compteur = 2
                while api.find_playlist_by_name(f"{nom_playlist}_{compteur}"):
                    compteur += 1
                nom_final = f"{nom_playlist}_{compteur}"
                logger(tache_id, f"Playlist '{nom_playlist}' déjà existante (ID={playlist_id}). Création avec nom alternatif...")
                logger(tache_id, f"Étape 1/2 : Création de la playlist '{nom_final}' via API...")
                playlist = api.create_playlist(
                    name=nom_final,
                    type=pl_type,
                    order=pl_order,
                    is_enabled=is_enabled
                )
                playlist_id = playlist.get('id')
                nom_playlist = nom_final
                mode_utilise = "nouveau_nom"
            else:
                # Mode par défaut : ajouter les fichiers à la playlist existante
                logger(tache_id, f"Playlist '{nom_playlist}' déjà existante (ID={playlist_id}, {nb_existants} titre(s)).")
                logger(tache_id, f"Mode fusion : les {len(fichiers)} fichier(s) seront ajoutés à la playlist existante.")
                mode_utilise = "fusion"
        else:
            # Aucune playlist existante → création normale
            logger(tache_id, "Étape 1/2 : Création de la playlist via API...")
            playlist = api.create_playlist(
                name=nom_playlist,
                type=pl_type,
                order=pl_order,
                is_enabled=is_enabled
            )
            playlist_id = playlist.get('id')
            if not playlist_id:
                logger(tache_id, "ERREUR: La playlist créée n'a pas d'ID valide.")
                logger(tache_id, f"Réponse API brute : {json.dumps(playlist, ensure_ascii=False)[:500]}")
                logger(tache_id, "=== TERMINÉ PLAYLIST AZURACAST (ERREUR) ===")
                return

        logger(tache_id, f"Playlist : ID={playlist_id}, Nom='{nom_playlist}'")

        # ── Import M3U ──
        if fichiers:
            # Séparer les fichiers nouveaux de ceux déjà dans AzuraCast
            fichiers_nouveaux = [f for f in fichiers if not f.get('in_azura', False)]
            fichiers_existants = [f for f in fichiers if f.get('in_azura', False)]

            # Résolution des chemins réels pour TOUS les fichiers via l'API AzuraCast
            # C'est nécessaire car le nom de fichier sur le disque Linux peut différer
            # du path Windows stocké dans RadioDJ (ex: tag ID3 vs nom de fichier)
            logger(tache_id, f"Résolution des chemins réels via l'API AzuraCast pour {len(fichiers)} fichier(s)...")

            # Si des fichiers nouveaux ont été copiés, attendre qu'AzuraCast les indexe
            if fichiers_nouveaux:
                logger(tache_id, f"Attente de l'indexation AzuraCast pour {len(fichiers_nouveaux)} nouveau(x) fichier(s)...")
                time.sleep(5)  # Laisser AzuraCast scanner les nouveaux fichiers

            # Essayer de résoudre les chemins (avec retry pour les fichiers nouvellement copiés)
            MAX_RETRIES = 3
            DELAI_RETRY = 5
            dict_chemins = {}
            fichiers_non_resolus_nouveaux = fichiers_nouveaux[:]

            for tentative in range(1, MAX_RETRIES + 1):
                dict_chemins = _construire_dictionnaire_chemins_azuracast(station_id)
                logger(tache_id, f"  Tentative {tentative}/{MAX_RETRIES} : {len(dict_chemins)} entrée(s) dans l'API.")

                if fichiers_non_resolus_nouveaux:
                    encore_non_resolus = []
                    for f in fichiers_non_resolus_nouveaux:
                        artist = str(f.get('artist', '')).strip()
                        title = str(f.get('title', '')).strip()
                        cle = normaliser_pour_recherche(f"{artist} - {title}")
                        if cle in dict_chemins:
                            f['chemin_reel_azuracast'] = dict_chemins[cle]
                        else:
                            encore_non_resolus.append(f)
                    fichiers_non_resolus_nouveaux = encore_non_resolus
                    if not fichiers_non_resolus_nouveaux:
                        logger(tache_id, f"  Tous les nouveaux fichiers résolus à la tentative {tentative}.")
                        break
                    if tentative < MAX_RETRIES:
                        logger(tache_id, f"  {len(fichiers_non_resolus_nouveaux)} nouveau(x) non encore indexé(s), nouvel essai dans {DELAI_RETRY}s...")
                        time.sleep(DELAI_RETRY)

            # Résoudre les fichiers existants (déjà dans AzuraCast)
            fichiers_resolus = 0
            fichiers_non_resolus = 0
            for f in fichiers_existants:
                artist = str(f.get('artist', '')).strip()
                title = str(f.get('title', '')).strip()
                cle = normaliser_pour_recherche(f"{artist} - {title}")
                chemin_reel = dict_chemins.get(cle)
                if chemin_reel:
                    f['chemin_reel_azuracast'] = chemin_reel
                    fichiers_resolus += 1
                else:
                    logger(tache_id, f"  ⚠ Chemin non trouvé pour : {artist} - {title}")
                    fichiers_non_resolus += 1

            # Compter les résolutions pour les nouveaux aussi
            for f in fichiers_nouveaux:
                if f.get('chemin_reel_azuracast'):
                    fichiers_resolus += 1
                else:
                    fichiers_non_resolus += 1

            logger(tache_id, f"{fichiers_resolus} chemin(s) résolu(s), {fichiers_non_resolus} non résolu(s).")

            # Générer le M3U en utilisant les chemins réels de l'API
            label_etape = "Ajout" if mode_utilise == "fusion" else "Import"
            nb_nouveaux = len(fichiers_nouveaux)
            nb_existants = len(fichiers_existants)
            logger(tache_id, f"Étape 2/2 : {label_etape} de {len(fichiers)} fichier(s) via M3U ({nb_nouveaux} nouveau(x), {nb_existants} existant(s))...")

            m3u_content = ""
            for f in fichiers:
                chemin_reel = f.get('chemin_reel_azuracast')
                if chemin_reel:
                    # Chemin résolu via l'API → utiliser tel quel
                    m3u_content += f"{chemin_reel}\n"
                else:
                    # Fallback : construire à partir du dossier cible et du nom de fichier
                    # On utilise le nom du fichier Linux (celui réellement copié)
                    path_win = str(f.get('path', '')).strip()
                    try:
                        src_path = windows_vers_linux(path_win)
                        filename = src_path.name
                    except (ValueError, Exception):
                        filename = os.path.basename(path_win.replace('/', os.sep))
                    dossier = f.get('dossier_reel', dossier_cible)
                    if dossier:
                        m3u_content += f"{dossier}/{filename}\n"
                    else:
                        m3u_content += f"{filename}\n"

            # Log du M3U généré (debug)
            nb_lignes = len(m3u_content.split('\n'))
            logger(tache_id, f"   M3U généré : {nb_lignes} lignes")

            # Log des 3 premières entrées du M3U pour vérification
            lignes_m3u = m3u_content.split('\n')[:6]
            for ligne in lignes_m3u:
                logger(tache_id, f"   M3U> {ligne}")

            import_result = api.import_m3u(playlist_id, m3u_content)
            msg = import_result.get('message', import_result.get('formatted_message', ''))

            # Analyser le résultat pour détecter les échecs partiels
            nb_fichiers_compare = 0
            nb_fichiers_ok = 0
            if msg:
                import re as _re
                match = _re.search(r'(\d+)\s+fichier[s]?\s+sur\s+(\d+)', msg)
                if match:
                    nb_fichiers_ok = int(match.group(1))
                    nb_fichiers_compare = int(match.group(2))

            if nb_fichiers_compare > 0 and nb_fichiers_ok == 0:
                logger(tache_id, f"⚠ IMPORT M3U ÉCHOUÉ : 0 fichier sur {nb_fichiers_compare} n'a pu être intégré à la playlist.")
                logger(tache_id, f"   Cause probable : les fichiers n'ont pas été trouvés dans le catalogue AzuraCast.")
                if msg:
                    logger(tache_id, f"   Détail AzuraCast : {msg}")
            elif nb_fichiers_compare > 0 and nb_fichiers_ok < nb_fichiers_compare:
                logger(tache_id, f"⚠ IMPORT M3U PARTIEL : {nb_fichiers_ok}/{nb_fichiers_compare} fichier(s) intégré(s) à la playlist.")
                if msg:
                    logger(tache_id, f"   Détail AzuraCast : {msg}")
            else:
                logger(tache_id, f"Import M3U réussi")
                if msg:
                    logger(tache_id, f"   {msg}")
                else:
                    logger(tache_id, f"   Réponse : {json.dumps(import_result, ensure_ascii=False)[:300]}")

            # Mettre à jour le cache local
            logger(tache_id, f"Mise à jour du cache des playlists (station {station_id})...")
            _synchroniser_cache_playlists(station_id)
        else:
            logger(tache_id, "Étape 2/2 : Aucun fichier à importer (playlist vide créée).")

        # Résumé final
        logger(tache_id, f"RÉSUMÉ : Playlist '{nom_playlist}' (ID={playlist_id})")
        if mode_utilise == "fusion":
            logger(tache_id, f"   Mode : FUSION — fichiers ajoutés à la playlist existante")
        elif mode_utilise == "nouveau_nom":
            logger(tache_id, f"   Mode : NOUVEAU NOM — nom modifié car la playlist d'origine existait")
        else:
            logger(tache_id, f"   Mode : CRÉATION — nouvelle playlist créée")
        logger(tache_id, f"   {len(fichiers)} fichier(s) importé(s) ({len(fichiers_nouveaux) if fichiers else 0} nouveau(x), {len(fichiers_existants) if fichiers else 0} existant(s))")
        logger(tache_id, f"   Dossier AzuraCast : {dossier_cible}")
        logger(tache_id, "=== TERMINÉ PLAYLIST AZURACAST ===")

    except AzuraCastAPIError as e:
        logger(tache_id, f"ERREUR API AZURACAST : {e}")
        if e.status_code:
            logger(tache_id, f"   Code HTTP : {e.status_code}")
        if e.response_body:
            logger(tache_id, f"   Réponse : {str(e.response_body)[:500]}")
        logger(tache_id, "=== TERMINÉ PLAYLIST AZURACAST (ERREUR) ===")
    except requests.exceptions.ConnectionError:
        logger(tache_id, f"ERREUR CONNEXION : Impossible de joindre AzuraCast")
        logger(tache_id, f"   Vérifiez la connexion Internet et l'URL de l'API")
        logger(tache_id, "=== TERMINÉ PLAYLIST AZURACAST (ERREUR) ===")
    except requests.exceptions.SSLError as e:
        logger(tache_id, f"ERREUR SSL : Certificat invalide ou auto-signé")
        logger(tache_id, f"   Détail : {e}")
        logger(tache_id, "=== TERMINÉ PLAYLIST AZURACAST (ERREUR) ===")
    except Exception as e:
        logger(tache_id, f"ERREUR INATTENDUE : {type(e).__name__} — {e}")
        import traceback
        logger(tache_id, f"   Traceback : {traceback.format_exc()[:500]}")
        logger(tache_id, "=== TERMINÉ PLAYLIST AZURACAST (ERREUR) ===")


def executer_import_m3u_playlist(tache_id, parametres):
    """
    Importe un contenu M3U dans une playlist AzuraCast existante.
    Gère les fichiers marqués in_azura=True en résolvant leur chemin réel.

    Parametres :
      - station_id: ID de la station cible (ex: 6 ou 7). Fallback 7 si absent.
    """
    # station_id (multi-station). Hotfix 2026.11.21-C : fallback VERBEUX
    # (voir _resoudre_station_id_tache) au lieu du défaut silencieux.
    station_id = _resoudre_station_id_tache(tache_id, parametres, 'executer_import_m3u_playlist')
    try:
        station_id = int(station_id)
    except (ValueError, TypeError):
        station_id = _DEFAULT_STATION_ID

    api = get_azura_api(station_id)
    if not api:
        logger(tache_id, "ERREUR FATALE: Module azuracast_api non disponible.")
        logger(tache_id, "=== TERMINÉ ===")
        return

    # ── Vérification d'annulation push avant import M3U ──
    _push_task_id = parametres.get('push_task_id') or tache_id
    if check_push_cancel(_push_task_id):
        logger(tache_id, "=== ANNULÉ === Avant import M3U playlist ===")
        return

    playlist_id = parametres.get('playlist_id')
    if not playlist_id:
        logger(tache_id, "ERREUR: playlist_id manquant.")
        logger(tache_id, "=== TERMINÉ ===")
        return

    # Récupérer le nom de la playlist pour un log plus lisible
    playlist_name = f"ID {playlist_id}"
    try:
        playlists_api = api.list_playlists()
        for pl in playlists_api:
            if str(pl.get('id')) == str(playlist_id):
                playlist_name = f'"{pl.get('name', '')}" (ID {playlist_id})'
                break
    except Exception:
        pass

    logger(tache_id, f"DÉBUT IMPORT M3U DANS PLAYLIST {playlist_name}")

    try:
        # Soit on a du M3U brut, soit on le génère à partir des fichiers
        m3u_content = parametres.get('m3u_content')
        m3u_content_param_brut = bool(m3u_content)  # Phase 19.1 — A1
        fichiers = parametres.get('fichiers', [])    # Phase 19.1 — A1 : portée élargie pour bloc retry

        if not m3u_content:
            fichiers = parametres.get('fichiers', [])
            dossier_cible = parametres.get('dossier_cible', 'imports_push')
            if not fichiers:
                logger(tache_id, "ERREUR: Ni m3u_content ni fichiers fournis.")
                logger(tache_id, "=== TERMINÉ ===")
                return

            # Séparer les fichiers nouveaux de ceux déjà dans AzuraCast
            fichiers_nouveaux = [f for f in fichiers if not f.get('in_azura', False)]
            fichiers_existants = [f for f in fichiers if f.get('in_azura', False)]

            # Résolution des chemins réels pour TOUS les fichiers via l'API AzuraCast
            logger(tache_id, f"Résolution des chemins réels via l'API AzuraCast pour {len(fichiers)} fichier(s)...")

            # Si des fichiers nouveaux ont été copiés, attendre qu'AzuraCast les indexe
            if fichiers_nouveaux:
                logger(tache_id, f"Attente de l'indexation AzuraCast pour {len(fichiers_nouveaux)} nouveau(x) fichier(s)...")
                time.sleep(5)

            # Essayer de résoudre les chemins (avec retry pour les fichiers nouvellement copiés)
            MAX_RETRIES = 3
            DELAI_RETRY = 5
            dict_chemins = {}
            fichiers_non_resolus_nouveaux = fichiers_nouveaux[:]

            for tentative in range(1, MAX_RETRIES + 1):
                dict_chemins = _construire_dictionnaire_chemins_azuracast(station_id)
                logger(tache_id, f"  Tentative {tentative}/{MAX_RETRIES} : {len(dict_chemins)} entrée(s) dans l'API.")

                if fichiers_non_resolus_nouveaux:
                    encore_non_resolus = []
                    for f in fichiers_non_resolus_nouveaux:
                        artist = str(f.get('artist', '')).strip()
                        title = str(f.get('title', '')).strip()
                        cle = normaliser_pour_recherche(f"{artist} - {title}")
                        if cle in dict_chemins:
                            f['chemin_reel_azuracast'] = dict_chemins[cle]
                        else:
                            encore_non_resolus.append(f)
                    fichiers_non_resolus_nouveaux = encore_non_resolus
                    if not fichiers_non_resolus_nouveaux:
                        logger(tache_id, f"  Tous les nouveaux fichiers résolus à la tentative {tentative}.")
                        break
                    if tentative < MAX_RETRIES:
                        logger(tache_id, f"  {len(fichiers_non_resolus_nouveaux)} nouveau(x) non encore indexé(s), nouvel essai dans {DELAI_RETRY}s...")
                        time.sleep(DELAI_RETRY)

            # Résoudre les fichiers existants
            fichiers_resolus = 0
            fichiers_non_resolus = 0
            for f in fichiers_existants:
                artist = str(f.get('artist', '')).strip()
                title = str(f.get('title', '')).strip()
                cle = normaliser_pour_recherche(f"{artist} - {title}")
                chemin_reel = dict_chemins.get(cle)
                if chemin_reel:
                    f['chemin_reel_azuracast'] = chemin_reel
                    fichiers_resolus += 1
                else:
                    logger(tache_id, f"  ⚠ Chemin non trouvé pour : {artist} - {title}")
                    fichiers_non_resolus += 1

            for f in fichiers_nouveaux:
                if f.get('chemin_reel_azuracast'):
                    fichiers_resolus += 1
                else:
                    fichiers_non_resolus += 1

            logger(tache_id, f"{fichiers_resolus} chemin(s) résolu(s), {fichiers_non_resolus} non résolu(s).")

            # Générer le M3U en utilisant les chemins réels de l'API
            m3u_content = ""
            for f in fichiers:
                chemin_reel = f.get('chemin_reel_azuracast')
                if chemin_reel:
                    m3u_content += f"{chemin_reel}\n"
                else:
                    path_win = str(f.get('path', '')).strip()
                    try:
                        src_path = windows_vers_linux(path_win)
                        filename = src_path.name
                    except (ValueError, Exception):
                        filename = os.path.basename(path_win.replace('/', os.sep))
                    dossier = f.get('dossier_reel', dossier_cible)
                    if dossier:
                        m3u_content += f"{dossier}/{filename}\n"
                    else:
                        m3u_content += f"{filename}\n"

            logger(tache_id, f"M3U généré à partir de {len(fichiers)} fichier(s) ({len(fichiers_nouveaux)} nouveau(x), {len(fichiers_existants)} existant(s))")

        nb_lignes = len(m3u_content.split('\n'))
        logger(tache_id, f"Import de {nb_lignes} lignes M3U...")

        import_result = api.import_m3u(playlist_id, m3u_content)
        msg = import_result.get('message', import_result.get('formatted_message', ''))

        # Analyser le résultat pour détecter les échecs partiels
        nb_fichiers_compare = 0
        nb_fichiers_ok = 0
        if msg:
            # Le message d'AzuraCast est du type : "Playlist importée avec succès; X fichiers sur Y ont été comparés avec succès."
            import re as _re
            match = _re.search(r'(\d+)\s+fichier[s]?\s+sur\s+(\d+)', msg)
            if match:
                nb_fichiers_ok = int(match.group(1))
                nb_fichiers_compare = int(match.group(2))

        if nb_fichiers_compare > 0 and nb_fichiers_ok == 0:
            logger(tache_id, f"⚠ IMPORT M3U ÉCHOUÉ : 0 fichier sur {nb_fichiers_compare} n'a pu être intégré à la playlist.")
            logger(tache_id, f"   Cause probable : les fichiers n'ont pas été trouvés dans le catalogue AzuraCast.")
            if msg:
                logger(tache_id, f"   Détail AzuraCast : {msg}")
        elif nb_fichiers_compare > 0 and nb_fichiers_ok < nb_fichiers_compare:
            logger(tache_id, f"⚠ IMPORT M3U PARTIEL : {nb_fichiers_ok}/{nb_fichiers_compare} fichier(s) intégré(s) à la playlist.")
            if msg:
                logger(tache_id, f"   Détail AzuraCast : {msg}")
        else:
            logger(tache_id, f"Import M3U réussi dans la playlist {playlist_name}")
            if msg:
                logger(tache_id, f"   {msg}")

        # Mettre à jour le cache
        _synchroniser_cache_playlists(station_id)

        # ── Phase 19.1 — A1 : retry différé si fichiers non résolus ──
        # Si l'indexation AzuraCast a été lente et que des fichiers n'ont pas
        # pu être résolus (chemin_reel_azuracast manquant), créer une tâche
        # IMPORT_M3U_RETRY programmée 60s plus tard pour refaire un import M3U
        # avec ces fichiers seulement (l'indexation aura eu le temps de finir).
        fichiers_non_resolus = []
        if not m3u_content_param_brut:  # seulement si on a généré le M3U nous-mêmes
            for f in fichiers:
                if not f.get('chemin_reel_azuracast'):
                    fichiers_non_resolus.append({
                        'path': f.get('path', ''),
                        'artist': f.get('artist', ''),
                        'title': f.get('title', ''),
                        'in_azura': f.get('in_azura', False),
                    })
        if fichiers_non_resolus:
            try:
                retry_params = {
                    'playlist_id': playlist_id,
                    'playlist_name': playlist_name,
                    'station_id': station_id,
                    'dossier_cible': parametres.get('dossier_cible', 'imports_push'),
                    'fichiers': fichiers_non_resolus,
                    'push_task_id': _push_task_id,
                    'retry_origin_task_id': tache_id,
                    'auto_scheduled': True,
                }
                db_retry = pymysql.connect(**DB_CONFIG)
                cur_retry = db_retry.cursor()
                cur_retry.execute(
                    "INSERT INTO taches_planifiees "
                    "(type_action, statut, parametres, date_creation, date_planifiee) "
                    "VALUES ('IMPORT_M3U_RETRY', 'en_attente', %s, NOW(), DATE_ADD(NOW(), INTERVAL 60 SECOND))",
                    (json.dumps(retry_params),)
                )
                retry_task_id = cur_retry.lastrowid
                db_retry.commit()
                cur_retry.close()
                db_retry.close()
                logger(tache_id, f"📋 Tâche IMPORT_M3U_RETRY #{retry_task_id} créée (programmée dans 60s) "
                                 f"pour {len(fichiers_non_resolus)} fichier(s) non résolu(s).")
            except Exception as e_retry:
                logger(tache_id, f"⚠ Impossible de créer la tâche IMPORT_M3U_RETRY : {e_retry}")

        if nb_fichiers_compare > 0 and nb_fichiers_ok == 0:
            logger(tache_id, "=== TERMINÉ IMPORT M3U (ÉCHEC) ===")
        else:
            logger(tache_id, "=== TERMINÉ IMPORT M3U ===")

    except AzuraCastAPIError as e:
        logger(tache_id, f"ERREUR API : {e}")
        logger(tache_id, "=== TERMINÉ IMPORT M3U (ERREUR) ===")
    except Exception as e:
        logger(tache_id, f"ERREUR INATTENDUE : {e}")
        logger(tache_id, "=== TERMINÉ IMPORT M3U (ERREUR) ===")


def executer_import_m3u_retry(tache_id, parametres):
    """Phase 19.1 — A1 : retry différé d'import M3U pour les fichiers non résolus
    lors d'un import M3U précédent (indexation AzuraCast trop lente).

    Cette tâche est créée automatiquement par executer_import_m3u_playlist
    quand des fichiers n'ont pas pu être résolus (chemin_reel_azuracast manquant).
    Elle est programmée 60s plus tard pour laisser le temps à AzuraCast de finir
    son indexation.

    Le handler refait une résolution des chemins pour les fichiers restants,
    puis un import M3U dans la même playlist cible. Si certains fichiers sont
    encore non résolus après ce retry, on logge en warning sans créer de
    retry supplémentaire (limite à 1 retry pour éviter une cascade).
    """
    station_id = _resoudre_station_id_tache(tache_id, parametres, 'executer_import_m3u_retry')  # Hotfix 2026.11.21-C
    try:
        station_id = int(station_id)
    except (ValueError, TypeError):
        station_id = _DEFAULT_STATION_ID

    api = get_azura_api(station_id)
    if not api:
        logger(tache_id, "ERREUR FATALE: Module azuracast_api non disponible.")
        logger(tache_id, "=== TERMINÉ IMPORT M3U RETRY ===")
        return

    playlist_id = parametres.get('playlist_id')
    playlist_name = parametres.get('playlist_name', f"ID {playlist_id}")
    fichiers = parametres.get('fichiers', [])
    origin_task_id = parametres.get('retry_origin_task_id')

    if not playlist_id or not fichiers:
        logger(tache_id, "ERREUR: playlist_id ou fichiers manquants dans IMPORT_M3U_RETRY.")
        logger(tache_id, "=== TERMINÉ IMPORT M3U RETRY (ERREUR) ===")
        return

    logger(tache_id, f"DÉBUT IMPORT M3U RETRY — playlist {playlist_name} — {len(fichiers)} fichier(s) à re-résoudre")
    if origin_task_id:
        logger(tache_id, f"  (origine : tâche #{origin_task_id})")

    try:
        # Résolution des chemins (1 seule tentative, l'indexation a eu 60s pour finir)
        dict_chemins = _construire_dictionnaire_chemins_azuracast(station_id)
        logger(tache_id, f"  {len(dict_chemins)} entrée(s) dans l'API AzuraCast.")

        fichiers_resolus = 0
        fichiers_encore_non_resolus = []
        for f in fichiers:
            artist = str(f.get('artist', '')).strip()
            title = str(f.get('title', '')).strip()
            cle = normaliser_pour_recherche(f"{artist} - {title}")
            chemin_reel = dict_chemins.get(cle)
            if chemin_reel:
                f['chemin_reel_azuracast'] = chemin_reel
                fichiers_resolus += 1
            else:
                fichiers_encore_non_resolus.append(f)

        logger(tache_id, f"  {fichiers_resolus} fichier(s) résolu(s), {len(fichiers_encore_non_resolus)} encore non résolu(s).")

        if fichiers_resolus == 0:
            logger(tache_id, "⚠ Aucun fichier résolu après retry — abandon (pas de retry supplémentaire).")
            logger(tache_id, "=== TERMINÉ IMPORT M3U RETRY (RIEN À IMPORTER) ===")
            return

        # Générer le M3U pour les fichiers résolus
        m3u_content = ""
        for f in fichiers:
            chemin_reel = f.get('chemin_reel_azuracast')
            if chemin_reel:
                m3u_content += f"{chemin_reel}\n"

        if not m3u_content.strip():
            logger(tache_id, "⚠ M3U vide après retry — abandon.")
            logger(tache_id, "=== TERMINÉ IMPORT M3U RETRY (M3U VIDE) ===")
            return

        nb_lignes = len(m3u_content.split('\n'))
        logger(tache_id, f"Import M3U retry : {nb_lignes} ligne(s)...")

        import_result = api.import_m3u(playlist_id, m3u_content)
        msg = import_result.get('message', import_result.get('formatted_message', ''))
        nb_fichiers_ok = 0
        nb_fichiers_compare = 0
        if msg:
            import re as _re
            match = _re.search(r'(\d+)\s+fichier[s]?\s+sur\s+(\d+)', msg)
            if match:
                nb_fichiers_ok = int(match.group(1))
                nb_fichiers_compare = int(match.group(2))

        if nb_fichiers_compare > 0 and nb_fichiers_ok < nb_fichiers_compare:
            logger(tache_id, f"⚠ IMPORT M3U RETRY PARTIEL : {nb_fichiers_ok}/{nb_fichiers_compare} fichier(s) intégré(s).")
            if msg:
                logger(tache_id, f"   Détail AzuraCast : {msg}")
        else:
            logger(tache_id, f"✅ Import M3U retry réussi dans la playlist {playlist_name}.")
            if msg:
                logger(tache_id, f"   {msg}")

        if fichiers_encore_non_resolus:
            n = len(fichiers_encore_non_resolus)
            logger(tache_id, f"⚠ {n} fichier(s) encore non résolu(s) après retry (pas de retry supplémentaire) :")
            for f in fichiers_encore_non_resolus[:5]:
                logger(tache_id, f"   • {f.get('artist', '?')} - {f.get('title', '?')}")

        # Mettre à jour le cache
        _synchroniser_cache_playlists(station_id)
        logger(tache_id, "=== TERMINÉ IMPORT M3U RETRY ===")

    except AzuraCastAPIError as e:
        logger(tache_id, f"ERREUR API : {e}")
        logger(tache_id, "=== TERMINÉ IMPORT M3U RETRY (ERREUR) ===")
    except Exception as e:
        logger(tache_id, f"ERREUR INATTENDUE : {e}")
        logger(tache_id, "=== TERMINÉ IMPORT M3U RETRY (ERREUR) ===")


def executer_sync_playlists_cache(tache_id, parametres):
    """
    Synchronise le cache local des playlists AzuraCast dans la table SQL.
    Utilise directement les champs API : num_songs et total_length.

    Parametres :
      - station_ids: liste d'IDs de stations à synchroniser (ex: [6, 7])
                     Si absent → toutes les stations de config.json
    """
    # Résoudre la liste des stations à synchroniser
    station_ids = parametres.get('station_ids')
    if not station_ids or not isinstance(station_ids, list):
        # Par défaut : toutes les stations configurées
        station_ids = [s['id'] for s in lister_stations_config()]
    else:
        station_ids = [int(s) for s in station_ids]

    if not station_ids:
        # Fallback ultime
        station_ids = [_DEFAULT_STATION_ID]
        logger(tache_id, f"[ATTENTION] aucune station dans la configuration — fallback station {_DEFAULT_STATION_ID} utilisé (sync cache)")  # Hotfix 2026.11.21-C

    logger(tache_id, f"DÉBUT SYNCHRONISATION CACHE PLAYLISTS pour station(s) {station_ids}")
    print(f"[Tâche {tache_id}] SYNC_PLAYLISTS_CACHE : stations={station_ids}")

    # ── Migration douce : s'assurer que la table azuracast_playlists_cache
    #    existe AVEC la colonne station_id (multi-station). Sans cette colonne,
    #    l'API /api/azuracast/playlists ne peut pas filtrer par station et le
    #    badge "Station" affiche "?" dans le frontend.
    try:
        avant = _assurer_cache_playlists_schema(station_ids[0] if station_ids else _DEFAULT_STATION_ID)
        logger(tache_id, "Schéma cache playlists vérifié/migré (colonne station_id).")
    except Exception as e:
        logger(tache_id, f"⚠ Erreur migration schéma cache playlists : {e}")

    for sid in station_ids:
        api = get_azura_api(sid)
        if not api:
            logger(tache_id, f"[station {sid}] ERREUR FATALE: Module azuracast_api non disponible.")
            continue

        logger(tache_id, f"[station {sid}] Appel API...")
        try:
            # Récupérer les données brutes depuis l'API
            raw_playlists = api.list_playlists()

            if raw_playlists and len(raw_playlists) > 0:
                first_pl = raw_playlists[0]
                available_keys = list(first_pl.keys())
                logger(tache_id, f"[station {sid}] Clés API playlist : {available_keys}")

            cache_data = _extraire_donnees_playlists(raw_playlists)
            logger(tache_id, f"[station {sid}] {len(cache_data)} playlist(s) récupérée(s) depuis l'API.")

            # Stocker dans la table de cache SQL (avec station_id)
            _inserer_cache_playlists_sql(cache_data, sid)

            for pl in cache_data:
                logger(tache_id, f"  [station {sid}][{pl['azura_id']}] {pl['name']} ({pl['nb_tracks']} titres, {pl['type']}, {'ON' if pl['is_enabled'] else 'OFF'})")

            logger(tache_id, f"[station {sid}] Cache mis à jour avec {len(cache_data)} playlist(s).")

        except AzuraCastAPIError as e:
            logger(tache_id, f"[station {sid}] ERREUR API : {e}")
        except Exception as e:
            logger(tache_id, f"[station {sid}] ERREUR INATTENDUE : {e}")

    logger(tache_id, "=== TERMINÉ SYNC CACHE ===")


def _synchroniser_cache_playlists(station_id=None):
    """Synchronisation silencieuse du cache pour UNE station (sans logger dans une tâche)."""
    if station_id is None:
        station_id = _DEFAULT_STATION_ID
    try:
        api = get_azura_api(station_id)
        if not api:
            return
        raw_playlists = api.list_playlists()
        cache_data = _extraire_donnees_playlists(raw_playlists)
        _inserer_cache_playlists_sql(cache_data, station_id)
    except Exception as e:
        print(f"[CACHE] Erreur sync silencieuse (station {station_id}) : {e}")


def _tache_store_json_result(tache_id, result_text):
    """Stocke un résultat JSON brut dans log_resultat de taches_planifiees.
    UPDATE direct (pas CONCAT) : le champ doit contenir exactement le JSON,
    sans rien d'autre, pour que app.py puisse faire json.loads() directement.
    Utilisé par plusieurs types de tâches (AUDIENCE_GET_DATA, PIGE_LIST, ...).

    2026.09.30 — plafond 100 Ko : si le payload dépasse, on stocke un JSON
    d'erreur valide au lieu du payload complet (préserve le contrat json.loads()
    du frontend). Cause : AUDIENCE_GET_DATA produit ~200 Ko de JSON."""
    MAX_JSON_PAYLOAD = 100000  # 100 Ko max
    if len(result_text) > MAX_JSON_PAYLOAD:
        # Stocker un JSON valide indiquant la troncature pour ne pas casser
        # le json.loads() côté frontend
        truncation_notice = json.dumps({
            "truncated": True,
            "original_size": len(result_text),
            "max_size": MAX_JSON_PAYLOAD,
            "preview": result_text[:500],  # extrait pour debug
            "message": "Payload trop volumineux, non stocké pour éviter le gonflement de la table."
        }, ensure_ascii=False)
        result_text = truncation_notice
    db = pymysql.connect(**DB_CONFIG)
    cursor = db.cursor()
    cursor.execute(
        "UPDATE taches_planifiees SET log_resultat = %s WHERE id = %s",
        (result_text, tache_id)
    )
    db.commit()
    cursor.close()
    db.close()


def executer_pige_list(tache_id, parametres):
    """Évolution 1, Phase 1A — Liste les fichiers de piges d'une date donnée,
    stockés sur le VPS OVH 1 (pige.airvs.fr). Récupère taille + durée
    (via ffprobe, déjà présent sur le VPS pour l'Évolution 1 / PIGE_EXTRACT)
    en un seul aller-retour SSH.

    Paramètres JSON :
      - date : "YYYY-MM-DD" (obligatoire)
      - source : "radio" (défaut) | "station6" — sélection de la source
      - base_path : "/var/www/pige" (défaut) | "/var/www/pige/azuracast6" —
        chemin absolu sur le VPS OVH 1. Si non fourni, déduit de `source`.
    """
    date_str = (parametres.get("date") or "").strip()
    if not re.match(r'^\d{4}-\d{2}-\d{2}$', date_str):
        raise ValueError(f"Paramètre 'date' invalide ou absent : {date_str!r}")

    # Multi-sources : on accepte soit `base_path` explicite (rétro-compatible),
    # soit `source` qu'on mappe vers le chemin correspondant.
    source = (parametres.get("source") or "radio").strip().lower()
    base_path = (parametres.get("base_path") or "").strip()
    if not base_path:
        # Mapping source → base_path (doit rester synchro avec config.py
        # côté dashboard : PIGES_BASE_PATHS)
        _SOURCES = {
            "radio": "/var/www/pige",
            "station6": "/var/www/pige/azuracast6",
        }
        base_path = _SOURCES.get(source, PIGES_BASE_PATH)

    remote_dir = f"{base_path}/{date_str}"

    # Une seule commande SSH : liste les .mp3, taille (stat) + durée (ffprobe).
    # Sortie : une ligne par fichier au format  nom|taille_octets|duree_sec
    shell_cmd = (
        f"cd {shlex.quote(remote_dir)} 2>/dev/null && "
        "for f in *.mp3; do "
        "  [ -e \"$f\" ] || continue; "
        "  s=$(stat -c%s \"$f\" 2>/dev/null); "
        "  d=$(ffprobe -v error -show_entries format=duration "
        "      -of default=noprint_wrappers=1:nokey=1 \"$f\" 2>/dev/null); "
        "  echo \"$f|$s|$d\"; "
        "done"
    )

    cmd = [
        "ssh", "-p", VPS_OVH1_SSH_PORT,
        "-o", "BatchMode=yes", "-o", "ConnectTimeout=10",
        VPS_OVH1_SSH_HOST, shell_cmd
    ]

    resultat = subprocess.run(cmd, capture_output=True, text=True, timeout=60)

    if resultat.returncode != 0 and not (resultat.stdout or "").strip():
        erreur = (resultat.stderr or "").strip() or "Erreur SSH inconnue"
        logger(tache_id, f"PIGE_LIST erreur SSH: {erreur}")
        raise RuntimeError(f"SSH vers VPS OVH 1 a échoué: {erreur}")

    files = []
    total_size = 0
    for line in (resultat.stdout or "").splitlines():
        line = line.strip()
        if not line or '|' not in line:
            continue
        parts = line.split('|')
        if len(parts) != 3:
            continue
        name, size_str, dur_str = parts
        try:
            size_bytes = int(size_str)
        except (ValueError, TypeError):
            size_bytes = 0
        try:
            duration_sec = round(float(dur_str))
        except (ValueError, TypeError):
            duration_sec = None
        total_size += size_bytes
        files.append({
            "name": name,
            "size_bytes": size_bytes,
            "size_human": _humaniser_taille(size_bytes),
            "duration_sec": duration_sec,
        })

    files.sort(key=lambda f: f["name"])

    resultat_json = json.dumps({
        "date": date_str,
        "files": files,
        "total_size_bytes": total_size,
        "total_size_human": _humaniser_taille(total_size),
        "total_files": len(files),
    }, ensure_ascii=False)

    _tache_store_json_result(tache_id, resultat_json)  # même helper d'écriture directe


def _humaniser_taille(taille_octets):
    """Formate une taille en octets en chaîne lisible (55M, 1.3G, ...)."""
    taille = float(taille_octets)
    for unite in ('o', 'K', 'M', 'G'):
        if taille < 1024 or unite == 'G':
            return f"{taille:.0f}{unite}" if unite == 'o' else f"{taille:.1f}{unite}"
        taille /= 1024
    return f"{taille:.1f}G"


def _pige_ssh(remote_cmd, timeout=30):
    """Exécute une commande shell sur le VPS OVH 1 via SSH et retourne le
    CompletedProcess. Lève RuntimeError avec le message stderr en cas d'échec."""
    cmd = [
        "ssh", "-p", VPS_OVH1_SSH_PORT,
        "-o", "BatchMode=yes", "-o", "ConnectTimeout=10",
        VPS_OVH1_SSH_HOST, remote_cmd
    ]
    resultat = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    if resultat.returncode != 0:
        erreur = (resultat.stderr or "").strip() or "Erreur SSH inconnue"
        raise RuntimeError(f"SSH vers VPS OVH 1 a échoué: {erreur}")
    return resultat


def _hms_vers_secondes(valeur):
    """Lot 2026.12.17-A — Convertit "HH:MM:SS" en secondes (None si invalide)."""
    m = re.match(r'^(\d{1,2}):(\d{2}):(\d{2})$', str(valeur or '').strip())
    if not m:
        return None
    return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + int(m.group(3))


def _lire_seuil_taille_podcast():
    """Lot 2026.12.17-A — Seuil d'upload podcast en Mo, lu dans config.json
    (section azuracast2, clé upload_taille_max_mo ; défaut 250).

    Ce seuil doit rester COHÉRENT avec la limite réelle d'AzuraCast #2
    (NGINX_CLIENT_MAX_BODY_SIZE / PHP_MAX_FILE_SIZE dans azuracast.env —
    procédure de relève dans le CR du lot 2026.12.17-A). Un épisode
    1h@192k ≈ 84 Mo, 2h@192k ≈ 168 Mo : la limite par défaut d'AzuraCast
    (50 Mo) DOIT être relevée côté serveur pour les promotions longues.
    """
    try:
        if os.path.exists(CONFIG_JSON):
            with open(CONFIG_JSON, 'r', encoding='utf-8') as f:
                cfg = json.load(f)
            v = (cfg.get('azuracast2') or {}).get('upload_taille_max_mo')
            if isinstance(v, (int, float)) and v > 0:
                return float(v)
    except (json.JSONDecodeError, OSError) as e:
        print(f"[CONFIG] Erreur lecture seuil taille podcast : {e}")
    return 250.0


def _pige_extraire_ou_copier(remote_sources, remote_output, extract, tache_id=None):
    """Prépare le MP3 sur le VPS OVH 1 : découpe ffmpeg si extract.enabled,
    sinon ré-encodage complet (normalise les frames, évite les fichiers
    bruts Icecast/Liquidsoap mal formés). Utilisé par PIGE_EXTRACT et
    PIGE_PROMOTE_PODCAST.

    Lot 2026.12.17-A — promotion multi-heures : `remote_sources` accepte
    désormais une source unique (str, comportement historique inchangé) ou
    une LISTE de fichiers horaires consécutifs. Avec plusieurs sources :
    concaténation (demuxer ffmpeg, fichier liste /tmp) PUIS découpe — un
    épisode 20:07→21:03 couvre les fichiers 20h00 + 21h00 sans coupure à
    l'heure pleine. La concaténation exige un extrait activé (start/durée) :
    promouvoir plusieurs fichiers sans découpe n'a pas de sens (le worker
    refuse explicitement).

    Args:
        remote_sources: chemin complet (str) ou liste de chemins sur le VPS OVH 1
        remote_output: chemin complet du fichier de sortie sur le VPS OVH 1
        extract: dict {enabled, start_time, duration} ou None/{}
        tache_id: pour nommer le fichier liste de concat (nettoyage /tmp)

    Returns: dict {size_bytes, duration_sec} du fichier produit.
    """
    # ── Normalisation en liste + validation des chemins ──
    if isinstance(remote_sources, (str, bytes)):
        remote_sources = [remote_sources]
    remote_sources = [str(s) for s in remote_sources if s]
    if not remote_sources:
        raise ValueError("Aucun fichier source fourni")
    for s in remote_sources:
        if not s.startswith(PIGES_BASE_PATH):
            raise ValueError(f"source_file doit être sous {PIGES_BASE_PATH} : {s}")

    extract = extract or {}

    # ── Pré-vérification d'existence (fail fast) ──
    # Lot 2026.12.17-A : un fichier horaire absent (fenêtre déborde sur une
    # heure non enregistrée, nettoyage 7 jours, etc.) produisait avant une
    # erreur ffmpeg opaque. stat renvoie un message explicite par fichier.
    stat_cmd = "stat -c%s " + " ".join(shlex.quote(s) for s in remote_sources)
    try:
        _pige_ssh(stat_cmd, timeout=30)
    except RuntimeError as e:
        raise RuntimeError(
            f"Fichier(s) source introuvable(s) sur le VPS OVH 1 — vérifier la "
            f"fenêtre Début→Fin (fichiers requis : {', '.join(remote_sources)}) : {e}"
        )

    # ── Découpe éventuelle : validations de format ──
    dur_sec = None
    if extract.get("enabled"):
        start_time = extract.get("start_time", "00:00:00")
        duration = extract.get("duration", "00:10:00")
        if not re.match(r'^\d{1,2}:\d{2}:\d{2}$', start_time) or not re.match(r'^\d{1,2}:\d{2}:\d{2}$', duration):
            raise ValueError("Format start_time/duration invalide (attendu HH:MM:SS)")
        dur_sec = _hms_vers_secondes(duration)
        if dur_sec is None or dur_sec <= 0:
            raise ValueError("duration doit être supérieure à 00:00:00")
    elif len(remote_sources) > 1:
        raise ValueError(
            "Plusieurs fichiers horaires fournis sans extrait activé — "
            "la promotion multi-heures exige start_time + duration"
        )

    if extract.get("enabled"):
        start_time = extract.get("start_time", "00:00:00")
        duration = extract.get("duration", "00:10:00")
        # La durée ffprobe n'est qu'informative : elle ne doit jamais faire
        # échouer toute la chaîne (ffmpeg/cp + upload) si le MP3 a une
        # structure de frame inhabituelle. "|| echo 0" garantit que la
        # commande complète réussit toujours et que duration_sec retombe à 0.
        probe_cmd = (
            f"stat -c%s {shlex.quote(remote_output)} "
            f"&& (ffprobe -v error -show_entries format=duration -of csv=p=0 {shlex.quote(remote_output)} || echo 0)"
        )
        if len(remote_sources) == 1:
            # Comportement historique (avant lot 2026.12.17-A), inchangé.
            remote_cmd = (
                f"ffmpeg -y -i {shlex.quote(remote_sources[0])} "
                f"-ss {shlex.quote(start_time)} -t {shlex.quote(duration)} "
                f"-c:a libmp3lame -b:a 192k {shlex.quote(remote_output)} "
                f"2>&1 && {probe_cmd}"
            )
        else:
            # ── Concaténation multi-heures (lot 2026.12.17-A) ──
            # Fichier liste du demuxer concat : une ligne "file '<chemin>'"
            # par fichier horaire, dans l'ordre chronologique fourni par le
            # dashboard. Les noms de piges ne contiennent ni espace ni quote
            # (validés côté dashboard), shlex.quote protège au premier niveau.
            concat_list = f"/tmp/pige-concat-{tache_id or 'x'}.txt"
            lignes = " ".join(shlex.quote(f"file '{s}'") for s in remote_sources)
            remote_cmd = (
                f"printf '%s\\n' {lignes} > {shlex.quote(concat_list)} && "
                f"ffmpeg -y -f concat -safe 0 -i {shlex.quote(concat_list)} "
                f"-ss {shlex.quote(start_time)} -t {shlex.quote(duration)} "
                f"-c:a libmp3lame -b:a 192k {shlex.quote(remote_output)} "
                f"2>&1 && {probe_cmd} && rm -f {shlex.quote(concat_list)}"
            )
    else:
        # Copie directe (instantané, 0% CPU) avec fallback ré-encodage.
        # Les MP3 bruts issus d'Icecast/Liquidsoap ont parfois une structure
        # de frame abîmée. On tente d'abord -c copy (copie de flux, quasi
        # instantané) avec err_detect=ignore_err. Si la copie échoue ou
        # produit un fichier vide, on retombe sur un ré-encodage complet
        # qui reconstruit des frames MP3 propres (libmp3lame 192k).
        # L'opérateur shell || enchaîne le fallback automatiquement.
        probe_cmd = f"stat -c%s {shlex.quote(remote_output)} && (ffprobe -v error -show_entries format=duration -of csv=p=0 {shlex.quote(remote_output)} || echo 0)"
        remote_cmd = (
            # Tentative 1 : copie de flux (instantané, 0% CPU)
            f"ffmpeg -y -err_detect ignore_err -i {shlex.quote(remote_sources[0])} "
            f"-c copy -fflags +genpts {shlex.quote(remote_output)} "
            f"2>&1 && {probe_cmd} "
            # Fallback : si la copie échoue ou produit un fichier vide,
            # ré-encodage complet (reconstruit des frames propres)
            f"|| (ffmpeg -y -i {shlex.quote(remote_sources[0])} "
            f"-c:a libmp3lame -b:a 192k {shlex.quote(remote_output)} "
            f"2>&1 && {probe_cmd})"
        )

    # Timeout dynamique (lot 2026.12.17-A) : les 180 s fixes convenaient à un
    # fichier horaire, mais un ré-encodage 192k de 2h de son concaténé
    # nécessite davantage. Vitesse d'encodage présumée ≥ 8× temps réel.
    ffmpeg_timeout = 180 if dur_sec is None else max(180, 90 + dur_sec // 8)
    resultat = _pige_ssh(remote_cmd, timeout=ffmpeg_timeout)
    lignes = [l for l in (resultat.stdout or "").strip().splitlines() if l.strip()]
    # Les 2 dernières lignes utiles sont : taille, puis durée (ffmpeg peut logger avant)
    size_bytes = int(lignes[-2]) if len(lignes) >= 2 else 0
    try:
        duration_sec = round(float(lignes[-1])) if lignes else 0
    except ValueError:
        duration_sec = 0
    return {"size_bytes": size_bytes, "duration_sec": duration_sec}


def executer_pige_extract(tache_id, parametres):
    """Évolution 1, Phase 1C — Extrait un segment d'une pige via ffmpeg
    (exécuté à distance sur le VPS OVH 1), sans upload vers Azuracast.
    Utile pour prévisualiser une découpe avant promotion.

    Paramètres JSON :
      - source_file : chemin complet sur le VPS OVH 1 (ex: /var/www/pige/2026-07-15/14-00.mp3)
      - start_time : "HH:MM:SS"
      - duration : "HH:MM:SS"
      - output_name : nom du fichier de sortie (optionnel, généré sinon)
    """
    source_file = parametres.get("source_file", "")
    if not source_file.startswith(PIGES_BASE_PATH):
        raise ValueError(f"source_file doit être sous {PIGES_BASE_PATH}")

    output_name = parametres.get("output_name") or f"extrait-{tache_id}.mp3"
    remote_output = f"/tmp/{output_name}"

    infos = _pige_extraire_ou_copier(
        remote_source=source_file,
        remote_output=remote_output,
        extract={
            "enabled": True,
            "start_time": parametres.get("start_time", "00:00:00"),
            "duration": parametres.get("duration", "00:10:00"),
        }
    )

    resultat_json = json.dumps({
        "output_path": remote_output,
        "output_name": output_name,
        "size_bytes": infos["size_bytes"],
        "size_human": _humaniser_taille(infos["size_bytes"]),
        "duration_sec": infos["duration_sec"],
    }, ensure_ascii=False)
    _tache_store_json_result(tache_id, resultat_json)


def _piges_promotions_update(promo_id, **champs):
    """Met à jour une ligne de airvs_piges_promotions (statut, episode_id, erreur, ...)."""
    if not promo_id or not champs:
        return
    db = pymysql.connect(**DB_CONFIG)
    cursor = db.cursor()
    set_clause = ", ".join(f"{k} = %s" for k in champs)
    cursor.execute(
        f"UPDATE airvs_piges_promotions SET {set_clause} WHERE id = %s",
        (*champs.values(), promo_id)
    )
    db.commit()
    cursor.close()
    db.close()


def executer_pige_promote_podcast(tache_id, parametres):
    """Évolution 1, Phase 1D — Chaîne complète de promotion d'une pige en
    épisode de podcast sur Azuracast #2.

    Paramètres JSON (cf. app.py /api/piges/promote) :
      - promo_id : ID de la ligne airvs_piges_promotions associée
      - source_file : chemin complet sur le VPS OVH 1 (premier fichier couvert)
      - source_files : LISTE des chemins complets (lot 2026.12.17-A, promotion
        multi-heures — concaténée par le worker si > 1 élément ; rétro-compatible)
      - extract : {enabled, start_time, duration, source_files?} ou absent
      - podcast_metadata : {podcast_id, title, description, episode_number,
                             season_number, publish_date, explicit}
      - artwork_windows_path : chemin Windows de l'artwork uploadé (optionnel)
    """
    if not AZURA_API_MODULE_DISPONIBLE:
        raise RuntimeError("Module azuracast_api.py indisponible — impossible de promouvoir le podcast")

    promo_id = parametres.get("promo_id")
    source_file = parametres.get("source_file", "")
    # Lot 2026.12.17-A : liste des fichiers horaires couverts par la fenêtre
    # Début→Fin (rétro-compatible : source_files absent → [source_file]).
    source_files = parametres.get("source_files") or ([source_file] if source_file else [])
    if isinstance(source_files, str):
        source_files = [source_files]
    if not source_files:
        raise ValueError("source_file/source_files manquant")
    # (validation « sous PIGES_BASE_PATH » déléguée à _pige_extraire_ou_copier,
    #  qui vérifie chaque entrée de la liste)

    meta = parametres.get("podcast_metadata", {})
    podcast_id = meta.get("podcast_id")
    title = meta.get("title", "").strip()
    if not podcast_id or not title:
        raise ValueError("podcast_metadata.podcast_id et .title sont obligatoires")

    local_mp3 = None
    remote_tmp = None
    succes = False
    try:
        if promo_id:
            _piges_promotions_update(promo_id, status='en_cours')

        # 1) Préparation du MP3 sur le VPS OVH 1 (découpe ou copie)
        #    Lot 2026.12.17-A : la préparation peut CONCATÉNER plusieurs
        #    fichiers horaires (épisode multi-heures, ex 20:07→21:03 =
        #    fichiers 20h00 + 21h00) avant la découpe.
        remote_tmp = f"/tmp/podcast-promote-{tache_id}.mp3"
        if len(source_files) > 1:
            logger(tache_id, f"Promotion multi-heures : {len(source_files)} fichiers horaires concaténés :")
            for s in source_files:
                logger(tache_id, f"  source : {s}")
        else:
            logger(tache_id, "Préparation du MP3 sur le VPS OVH 1...")
        infos_mp3 = _pige_extraire_ou_copier(
            source_files, remote_tmp, parametres.get("extract"), tache_id=tache_id
        )

        # ⚠️ Vérification que le MP3 produit n'est pas vide (ffmpeg peut produire
        # un fichier 0 octets si start_time > durée source, duration=00:00:00, etc.)
        if not infos_mp3.get("size_bytes") or infos_mp3["size_bytes"] < 1024:
            raise RuntimeError(
                f"ffmpeg a produit un fichier vide ou quasi vide "
                f"({infos_mp3.get('size_bytes')} octets, {infos_mp3.get('duration_sec')} s) — "
                f"verifier start_time/duration vs duree source"
            )
        logger(tache_id, f"MP3 pret : {infos_mp3['size_bytes']} octets, {infos_mp3.get('duration_sec', '?')} s")

        # 1 bis) Garde-fou taille (lot 2026.12.17-A) : un épisode multi-heures
        # à 192k pèse ~84 Mo/h (2h ≈ 168 Mo). Le seuil (config.json
        # azuracast2.upload_taille_max_mo, défaut 250 Mo) doit rester cohérent
        # avec la limite réelle d'AzuraCast #2 (NGINX_CLIENT_MAX_BODY_SIZE /
        # PHP_MAX_FILE_SIZE dans azuracast.env — procédure CR lot 2026.12.17-A).
        # On refuse AVANT le scp/upload pour ne pas gaspiller un long transfert
        # qui se solderait par un HTTP 413 côté serveur.
        seuil_mo = _lire_seuil_taille_podcast()
        taille_mo = infos_mp3["size_bytes"] / (1024 * 1024)
        if taille_mo > seuil_mo:
            raise RuntimeError(
                f"MP3 produit ({taille_mo:.0f} Mo) au-dessus du seuil autorisé "
                f"({seuil_mo:.0f} Mo — config.json azuracast2.upload_taille_max_mo). "
                f"Réduire la durée de l'extrait, ou relever le seuil ET la limite "
                f"d'upload AzuraCast #2 (NGINX_CLIENT_MAX_BODY_SIZE / "
                f"PHP_MAX_FILE_SIZE dans azuracast.env — procédure CR lot "
                f"2026.12.17-A). MP3 conservé pour inspection : {remote_tmp}"
            )
        logger(tache_id, f"Taille MP3 : {taille_mo:.1f} Mo (seuil {seuil_mo:.0f} Mo)")

        # 2) Rapatriement du MP3 vers Ubuntu Studio (scp) — le worker a besoin
        #    du fichier en local pour l'uploader vers Azuracast #2 (upload API,
        #    pas de SFTP direct VPS-a-VPS dans cette implémentation).
        #    FIX lot 2026.12.10-A (bug constaté sur la tâche 50478) : le timeout
        #    fixe de 180 s tuait en plein vol des transferts légitimes — une
        #    pige horaire ré-encodée à 192k fait ~84 Mo, soit ~336 s à 256 ko/s.
        #    Trois corrections :
        #      a) timeout DYNAMIQUE, calculé depuis la taille réelle du MP3
        #         (débit plancher prudent 256 ko/s + 90 s de marge KEX/auth/
        #         clôture), avec un plancher de 300 s ;
        #      b) ConnectTimeout=15 sur le scp (absent avant : un blocage
        #         d'établissement patientait jusqu'au timeout global alors
        #         que _pige_ssh le pose déjà pour l'étape 1) ;
        #      c) interception de TimeoutExpired : l'exploitant ne voyait que
        #         « Command [...] timed out after 180 seconds », inexploitable —
        #         le message indique désormais les octets reçus / attendus
        #         (transfert LENT vs BLOQUÉ) et les fichiers conservés pour
        #         inspection.
        logger(tache_id, "Récupération du MP3 depuis le VPS OVH 1 (scp)...")
        local_mp3 = f"/tmp/airvs_podcast_{tache_id}.mp3"
        taille_mp3 = infos_mp3.get("size_bytes") or 0
        scp_timeout = max(300, int(taille_mp3 / (256 * 1024)) + 90)
        scp_cmd = [
            "scp", "-P", VPS_OVH1_SSH_PORT,
            "-o", "BatchMode=yes", "-o", "ConnectTimeout=15",
            f"{VPS_OVH1_SSH_HOST}:{remote_tmp}", local_mp3
        ]
        logger(tache_id, f"scp : {taille_mp3} octets à rapatrier, timeout {scp_timeout} s")
        try:
            scp_res = subprocess.run(
                scp_cmd, capture_output=True, text=True, timeout=scp_timeout
            )
        except subprocess.TimeoutExpired:
            recus = os.path.getsize(local_mp3) if os.path.exists(local_mp3) else 0
            pct = (100.0 * recus / taille_mp3) if taille_mp3 else 0.0
            raise RuntimeError(
                f"scp interrompu après {scp_timeout} s : {recus}/{taille_mp3} octets "
                f"reçus ({pct:.0f} %) — transfert trop lent ou bloqué entre le VPS "
                f"OVH 1 et Ubuntu Studio. Partiel local conservé pour inspection : "
                f"{local_mp3} ; MP3 distant conservé : {remote_tmp}"
            )
        if scp_res.returncode != 0:
            raise RuntimeError(f"scp du MP3 a échoué: {(scp_res.stderr or '').strip()}")

        # ⚠️ Vérification post-SCP : le fichier local ne doit pas être vide
        local_size = os.path.getsize(local_mp3) if os.path.exists(local_mp3) else 0
        if local_size < 1024:
            raise RuntimeError(
                f"MP3 local vide ou quasi vide après scp ({local_size} octets) — "
                f"fichier distant: {infos_mp3['size_bytes']} octets"
            )

        # 3) Connexion à Azuracast #2 + création de l'épisode (métadonnées seules)
        logger(tache_id, "Création de l'épisode sur Azuracast #2...")
        azuracast2 = get_api_for_azuracast2()
        episode = azuracast2.create_podcast_episode(
            podcast_id=podcast_id,
            title=title,
            description=meta.get("description", ""),
            episode_number=meta.get("episode_number"),
            season_number=meta.get("season_number"),
            publish_at=meta.get("publish_date"),
            explicit=meta.get("explicit", False),
        )
        episode_id = episode.get("id")
        if not episode_id:
            raise RuntimeError(f"Azuracast #2 n'a pas renvoyé d'ID d'épisode : {episode}")

        # 4) Upload du média audio — upload_podcast_episode_media() vérifie
        #    désormais elle-même (GET de contrôle) que le fichier a bien été
        #    ingéré par AzuraCast, et lève une erreur explicite sinon (au
        #    lieu du faux {"success": true} générique de l'API). Le dict
        #    renvoyé est donc directement l'objet 'media' réel de l'épisode.
        logger(tache_id, f"Upload du MP3 vers l'épisode {episode_id}...")
        # FIX lot 2026.12.10-A : timeout dynamique (taille réelle du MP3).
        # FIX lot 2026.12.10-B : l'upload est désormais retenté (3 essais)
        # quand AzuraCast #2 cesse de lire le corps (constat du 10/12 00h24) ;
        # progress_cb trace chaque tentative dans le journal de la tâche.
        media_response = azuracast2.upload_podcast_episode_media(
            podcast_id, episode_id, local_mp3, timeout=scp_timeout,
            progress_cb=lambda msg: logger(tache_id, msg)
        )

        # 5) Upload de l'artwork si fourni (chemin Windows -> traduction Linux)
        artwork_windows_path = parametres.get("artwork_windows_path")
        if artwork_windows_path:
            try:
                logger(tache_id, "Upload de l'artwork...")
                artwork_local = resoudre_chemin_insensible(windows_vers_linux(artwork_windows_path))
                azuracast2.upload_podcast_episode_art(podcast_id, episode_id, str(artwork_local))
            except Exception as e:
                # L'artwork n'est pas bloquant pour le reste de la promotion.
                logger(tache_id, f"AVERTISSEMENT artwork non uploadé: {e}")

        # 6) Publication si la date de publication est passée/immédiate
        publish_date = meta.get("publish_date")
        try:
            doit_publier = True
            if publish_date:
                pub_dt = datetime.strptime(publish_date.replace('Z', ''), '%Y-%m-%dT%H:%M:%S')
                doit_publier = pub_dt <= datetime.utcnow()
            if doit_publier:
                azuracast2.publish_podcast_episode(podcast_id, episode_id)
        except Exception as e:
            logger(tache_id, f"AVERTISSEMENT publication non confirmée: {e}")

        # Priorité au lien renvoyé par l'API elle-même si présent (structure
        # "links" observée sur les podcasts, probablement aussi sur les
        # épisodes) ; sinon, on reconstruit le lien de la page podcast
        # publique (format confirmé : /public/{station_id}/podcast/{podcast_id}
        # — il n'existe pas de lien public par épisode individuel constaté).
        episode_url = (
            (episode.get('links') or {}).get('public')
            or f"https://web.podcast.2026.airvs.fr/public/{azuracast2.station_id}/podcast/{podcast_id}"
        )

        # 7) Mise à jour de la ligne de suivi + du résultat de tâche
        if promo_id:
            _piges_promotions_update(
                promo_id, status='termine',
                episode_id=episode_id, episode_url=episode_url
            )

        _duree_brute = media_response.get("length") or media_response.get("duration")
        resultat_json = json.dumps({
            "episode_id": episode_id,
            "episode_url": episode_url,
            "media_id": media_response.get("id") or media_response.get("media_id"),
            "duration_sec": round(_duree_brute) if _duree_brute is not None else None,
        }, ensure_ascii=False)
        _tache_store_json_result(tache_id, resultat_json)
        succes = True

    except Exception as e:
        if promo_id:
            try:
                _piges_promotions_update(promo_id, status='erreur', error_message=str(e)[:2000])
            except Exception:
                pass
        raise

    finally:
        # Nettoyage best-effort (ne doit jamais faire échouer la tâche).
        # En cas d'ÉCHEC, on conserve volontairement local_mp3/remote_tmp
        # pour permettre l'inspection post-mortem exacte du fichier qui a
        # fait échouer l'ingestion côté AzuraCast (cf. débogage has_media
        # False persistant) — nettoyage normal uniquement si tout a réussi.
        if succes:
            if local_mp3:
                try:
                    os.remove(local_mp3)
                except OSError:
                    pass
            if remote_tmp:
                try:
                    _pige_ssh(f"rm -f {shlex.quote(remote_tmp)}", timeout=15)
                except Exception:
                    pass
        else:
            if local_mp3:
                logger(tache_id, f"Échec — MP3 local conservé pour inspection : {local_mp3}")
            if remote_tmp:
                logger(tache_id, f"Échec — MP3 distant (VPS OVH 1) conservé pour inspection : {remote_tmp}")


def executer_podcasts_list(tache_id, parametres):
    """Liste les podcasts définis sur Azuracast #2 (support de /api/podcasts/list)."""
    if not AZURA_API_MODULE_DISPONIBLE:
        raise RuntimeError("Module azuracast_api.py indisponible")
    azuracast2 = get_api_for_azuracast2()
    podcasts = azuracast2.list_podcasts()
    _tache_store_json_result(tache_id, json.dumps({"podcasts": podcasts}, ensure_ascii=False))


def executer_podcasts_episodes(tache_id, parametres):
    """Liste les épisodes d'un podcast Azuracast #2 (support de /api/podcasts/episodes/<id>)."""
    if not AZURA_API_MODULE_DISPONIBLE:
        raise RuntimeError("Module azuracast_api.py indisponible")
    podcast_id = parametres.get("podcast_id")
    if not podcast_id:
        raise ValueError("Paramètre 'podcast_id' obligatoire")
    azuracast2 = get_api_for_azuracast2()
    episodes = azuracast2.list_podcast_episodes(podcast_id)
    _tache_store_json_result(tache_id, json.dumps({"episodes": episodes}, ensure_ascii=False))


def executer_audience_get_data(tache_id, parametres):
    """Évolution 3 — Récupère les données d'audience agrégées (Icecast +
    Azuracast #1 + #2) depuis le dashboard airvs-stats-aggregator hébergé
    sur le VPS OVH 1 (127.0.0.1:8050, accessible uniquement en local sur
    le VPS -> on passe par SSH + curl).

    Paramètres JSON :
      - endpoint : "realtime" (défaut) ou "history?hours=24"
    """
    endpoint = parametres.get("endpoint", "realtime")

    cmd = [
        "ssh", "-p", VPS_OVH1_SSH_PORT,
        "-o", "BatchMode=yes", "-o", "ConnectTimeout=10",
        VPS_OVH1_SSH_HOST,
        f"curl -s --max-time 8 http://127.0.0.1:8050/api/{endpoint}"
    ]

    resultat = subprocess.run(cmd, capture_output=True, text=True, timeout=15)

    if resultat.returncode != 0:
        erreur = (resultat.stderr or "").strip() or "Erreur SSH inconnue"
        logger(tache_id, f"AUDIENCE_GET_DATA erreur SSH: {erreur}")
        raise RuntimeError(f"SSH vers VPS OVH 1 a échoué: {erreur}")

    sortie = (resultat.stdout or "").strip()
    if not sortie:
        raise RuntimeError("Réponse vide depuis l'agrégateur (service airvs-stats-dashboard down ?)")

    # Valider que c'est bien du JSON avant de le stocker, pour ne jamais
    # propager du HTML d'erreur ou un message texte vers app.py.
    try:
        json.loads(sortie)
    except json.JSONDecodeError as e:
        logger(tache_id, f"AUDIENCE_GET_DATA erreur: réponse non-JSON ({e}) : {sortie[:200]}")
        raise RuntimeError("Réponse de l'agrégateur non-JSON")

    _tache_store_json_result(tache_id, sortie)


def _composer_flag_azura_multi_station(etat, station_ids):
    """Phase 19.2 — Compose un flag AZURA_<ETAT>_S{id1}_S{id2}... à partir
    d'un état et d'une liste de station_ids triées et uniques.

    Args:
        etat: 'ACTIVE' | 'RETIRED' | 'PUSHED' | 'REMOVED'
        station_ids: liste de station_ids (ex: [6, 7])

    Returns: 'AZURA_ACTIVE_S6_S7' (par exemple)
    """
    # Trier et dédoublonner
    sorted_stations = sorted(set(station_ids))
    parts = ['AZURA', etat] + [f'S{sid}' for sid in sorted_stations]
    return '_'.join(parts)


def _get_station_state_from_flag(flag, sid):
    """Phase 19.2 — Extrait l'état (ACTIVE/RETIRED/PUSHED/REMOVED) d'une station
    donnée à partir d'un flag AZURA_*_S*.

    Args:
        flag: 'AZURA_ACTIVE_S6_S7' (ou 'IN_AZURACAST', NULL, etc.)
        sid: station_id (ex: 6 ou 7)

    Returns: 'ACTIVE' | 'RETIRED' | 'PUSHED' | 'REMOVED' | None
        None si la station n'est pas dans le flag ou si le flag n'est pas au
        format AZURA_*_S*.
    """
    if not flag or not isinstance(flag, str):
        return None
    flag = flag.strip()
    if not flag.startswith('AZURA_'):
        return None
    parts = flag.split('_')
    # Format : ['AZURA', 'STATE', 'S6', 'S7', ...]
    if len(parts) < 3:
        return None
    state = parts[1]
    station_token = f'S{sid}'
    if station_token in parts[2:]:
        return state
    return None


def executer_sync_azura_status(tache_id, parametres):
    """Compare les fichiers AzuraCast avec RadioDJ, met à jour comments avec le flag
    AZURA_*_S{station_id} correspondant à l'état réel observé via l'API.

    Phase 19.2 — fix bug historique (depuis Phase 15) :
      AVANT : tous les fichiers présents dans AzuraCast recevaient 'AZURA_PUSHED_S6_S7'
              sans tenir compte de leur appartenance à une playlist.
      APRÈS : pour chaque station, on regarde le champ 'playlists' du média :
              - playlists non vide → AZURA_ACTIVE_S{station_id}
              - playlists vide + fichier présent → AZURA_RETIRED_S{station_id}
                 (si le titre n'a jamais été actif, on garde AZURA_PUSHED — non détectable
                  sans historique ; on l'utilise par défaut pour les nouveaux poussés)
              - fichier absent d'AzuraCast → AZURA_REMOVED_S{station_id}
              Le flag final est composé en fusionnant l'état par station :
              - actif en S6+S7 → AZURA_ACTIVE_S6_S7
              - actif en S7, retiré en S6 → AZURA_ACTIVE_S7 (état le plus élevé l'emporte)
              - retiré des deux → AZURA_RETIRED_S6_S7
              - absent des deux → AZURA_REMOVED_S6_S7

    Parametres :
      - station_ids: liste d'IDs de stations à interroger (ex: [6, 7]).
                     Si absent → toutes les stations de config.json.
      - badge_global: True (défaut) → badge si présent dans au moins une station.

    Sécurité dossiers (v2026.08.31) :
      - Utilise /files/directories pour découvrir les dossiers vides
      - Sync différentielle : INSERT nouveaux, DELETE absents (avec seuil de sécurité)
      - Ne JAMAIS vider le cache si l'API retourne trop peu de résultats
    """
    # Résoudre la liste des stations à interroger
    station_ids = parametres.get('station_ids')
    if not station_ids or not isinstance(station_ids, list):
        station_ids = [s['id'] for s in lister_stations_config()]
    else:
        station_ids = [int(s) for s in station_ids]

    if not station_ids:
        station_ids = [_DEFAULT_STATION_ID]
        logger(tache_id, f"[ATTENTION] aucune station dans la configuration — fallback station {_DEFAULT_STATION_ID} utilisé (sync IN_AZURACAST)")  # Hotfix 2026.11.21-C

    logger(tache_id, f"Synchronisation IN_AZURACAST démarrée pour station(s) {station_ids} (badge global, Phase 19.2 — ACTIVE/RETIRED/PUSHED/REMOVED)")

    # 1. Récupérer tous les fichiers d'AzuraCast via l'API (POUR TOUTES LES STATIONS)
    # Phase 19.2 : structure enrichie — pour chaque clé (basename OU artist-title),
    # on conserve un dict {station_id: 'ACTIVE' | 'RETIRED' | 'PRESENT'} pour pouvoir
    # composer le flag final précis.
    # 'PRESENT' = fichier dans AzuraCast mais playlists vide → on détermine ACTIVE vs PUSHED
    # plus tard (PUSHED si le flag RadioDJ n'a jamais été ACTIVE/RETIRED, sinon RETIRED).
    all_azura_states = {}  # clé → {station_id: 'ACTIVE' | 'RETIRED' | 'PRESENT'}
    # Phase 21.3 — parallèle à all_azura_states : conserve le média COMPLET
    # par station pour alimenter le cache mapping_radiodj_azura.
    all_azura_media = {}  # clé → {station_id: media_dict}
    all_folders = set()  # Dossiers agrégés (les 2 stations partagent sshfs_root)
    total_rows = 0
    api_ok_count = 0  # Nombre de stations dont l'API a répondu avec succès
    stations_with_api = set()  # stations ayant répondu (pour marquer REMOVED sur les autres)

    for sid in station_ids:
        try:
            api_url, api_key = _url_key_for_station(sid)
            headers = {"Authorization": f"Bearer {api_key}"}
            logger(tache_id, f"[station {sid}] Interrogation API {api_url}...")
            resp = requests.get(api_url, headers=headers, params={"limit": 10000}, timeout=60)
            if resp.status_code != 200:
                logger(tache_id, f"[station {sid}] ERREUR: API inaccessible (code {resp.status_code})")
                continue

            data = resp.json()
            rows = data if isinstance(data, list) else data.get("rows", [])
            logger(tache_id, f"[station {sid}] {len(rows)} fichier(s) récupéré(s)")
            total_rows += len(rows)
            api_ok_count += 1
            stations_with_api.add(sid)

            for morceau in rows:
                if not isinstance(morceau, dict):
                    continue
                fname = morceau.get("path", "")
                # Déterminer l'état : ACTIVE si playlists non vide, sinon RETIRED
                # (le fichier est présent mais pas en playlist).
                playlists = morceau.get("playlists", [])
                has_playlists = bool(playlists) and len(playlists) > 0
                etat = 'ACTIVE' if has_playlists else 'RETIRED'
                # Note : RETIRED ici signifie "présent mais pas en playlist".
                # Si le titre n'a jamais été actif (cas d'un push récent sans ajout
                # playlist), le flag devrait être PUSHED — mais on ne peut pas le
                # savoir sans lire l'état actuel de comments RadioDJ. La logique
                # de résolution PUSHED vs RETIRED est faite plus tard (section 3).

                if fname:
                    basename = fname.rsplit('/', 1)[-1] if '/' in fname else fname
                    cle_basename = basename.lower().strip()
                    all_azura_states.setdefault(cle_basename, {})[sid] = etat
                    all_azura_media.setdefault(cle_basename, {})[sid] = morceau  # Phase 21.3
                    if '/' in fname:
                        parts = fname.split('/')
                        for i in range(1, len(parts)):
                            all_folders.add('/'.join(parts[:i]))
                artist = str(morceau.get("artist", "") or "").strip()
                title = str(morceau.get("title", "") or "").strip()
                if artist and title:
                    chaine = normaliser_pour_recherche(f"{artist} - {title}")
                    all_azura_states.setdefault(chaine, {})[sid] = etat
                    all_azura_media.setdefault(chaine, {})[sid] = morceau  # Phase 21.3
        except Exception as e:
            logger(tache_id, f"[station {sid}] ERREUR API: {e}")
            continue

    # 1b. Découvrir les dossiers via /files/directories (dossiers ayant contenu des médias)
    dirs_ok_count = 0
    for sid in station_ids:
        try:
            api_url, api_key = _url_key_for_station(sid)
            # Remplacer /files par /files/directories
            dirs_url = api_url.replace('/files', '/files/directories', 1)
            if dirs_url == api_url:
                # Fallback si le remplacement n'a pas fonctionné
                base = api_url.rsplit('/files', 1)[0]
                dirs_url = base + '/files/directories'
            headers = {"Authorization": f"Bearer {api_key}"}
            resp = requests.get(dirs_url, headers=headers, timeout=30)
            if resp.status_code == 200:
                dirs_data = resp.json()
                dirs_list = dirs_data if isinstance(dirs_data, list) else dirs_data.get('rows', dirs_data.get('directories', []))
                for d in dirs_list:
                    if isinstance(d, dict):
                        path = d.get('path', d.get('name', ''))
                    elif isinstance(d, str):
                        path = d
                    else:
                        continue
                    if path and path.strip():
                        all_folders.add(path.strip().strip('/'))
                dirs_ok_count += 1
                logger(tache_id, f"[station {sid}] {len(dirs_list)} répertoire(s) via /directories")
            else:
                logger(tache_id, f"[station {sid}] /directories indisponible (code {resp.status_code}), folders extraits des fichiers uniquement")
        except Exception as e:
            logger(tache_id, f"[station {sid}] /directories erreur: {e}")

    # 1c. Scanner le filesystem SSHFS (dossiers vides JAMAIS scannés par AzuraCast)
    #     Attrape les dossiers créés via interface AzuraCast, SSHFS, SFTP, etc.
    fs_folders_count = 0
    try:
        if os.path.isdir(AZURA_SSHFS_ROOT):
            for entry in os.scandir(AZURA_SSHFS_ROOT):
                if entry.is_dir(follow_symlinks=False) and not entry.name.startswith('.'):
                    all_folders.add(entry.name)
                    fs_folders_count += 1
                    # Scanner aussi les sous-dossiers (ex: NOUVELLES_ENTREES/SEMAINE_36)
                    try:
                        for sub in os.scandir(entry.path):
                            if sub.is_dir(follow_symlinks=False) and not sub.name.startswith('.'):
                                all_folders.add(entry.name + '/' + sub.name)
                                fs_folders_count += 1
                    except PermissionError:
                        pass
            logger(tache_id, f"[filesystem] {fs_folders_count} répertoire(s) trouvés via SSHFS ({AZURA_SSHFS_ROOT})")
        else:
            logger(tache_id, f"[filesystem] SSHFS non monté ({AZURA_SSHFS_ROOT}), scan ignoré")
    except Exception as e:
        logger(tache_id, f"[filesystem] erreur scan SSHFS: {e}")

    all_folders.add('imports_push')  # Dossier par défaut
    logger(tache_id, f"Total agrégé: {total_rows} fichier(s) sur {api_ok_count}/{len(station_ids)} station(s) OK, {len(all_folders)} dossier(s) uniques")

    # 2. Mettre à jour le cache des dossiers (SYNC DIFFÉRENTIELLE avec sécurité)
    #    ── Ne plus utiliser DELETE + INSERT (trop risqué) ──
    #    Nouvelle stratégie :
    #      a) Lire les dossiers existants en cache
    #      b) INSÉRER les nouveaux dossiers
    #      c) SUPPRIMER les dossiers qui n'existent plus dans AzuraCast
    #         (seulement si au moins 1 station API a répondu ET le ratio est acceptable)
    try:
        db = pymysql.connect(**DB_CONFIG)
        cursor = db.cursor(pymysql.cursors.DictCursor)
        # Créer la table AVEC colonne station_id (multi-station)
        cursor.execute(
            "CREATE TABLE IF NOT EXISTS azuracast_folders_cache ("
            "  id INT AUTO_INCREMENT PRIMARY KEY,"
            "  folder_path VARCHAR(500) NOT NULL,"
            "  station_id TINYINT NOT NULL DEFAULT 7,"
            "  date_sync DATETIME DEFAULT CURRENT_TIMESTAMP,"
            "  UNIQUE KEY uq_folder_station (folder_path, station_id)"
            ") ENGINE=InnoDB DEFAULT CHARSET=utf8mb4"
        )
        # Détecter si l'ancienne table existe sans colonne station_id (migration douce)
        try:
            cursor.execute(
                "SELECT COUNT(*) FROM information_schema.columns "
                "WHERE table_schema = DATABASE() AND table_name = 'azuracast_folders_cache' "
                "AND column_name = 'station_id'"
            )
            col_existe = cursor.fetchone()
            has_station_col = (
                (isinstance(col_existe, dict) and col_existe.get('COUNT(*)', 0) > 0) or
                (isinstance(col_existe, (list, tuple)) and col_existe[0] > 0)
            )
        except Exception:
            has_station_col = False

        # Migration douce : ajouter la colonne station_id si elle manque
        if not has_station_col:
            try:
                cursor.execute(
                    "ALTER TABLE azuracast_folders_cache ADD COLUMN station_id TINYINT NOT NULL DEFAULT 7"
                )
                logger(tache_id, "Migration: colonne station_id ajoutée à azuracast_folders_cache")
                has_station_col = True
            except Exception as e:
                logger(tache_id, f"Migration folders impossible: {e}")

        # ── SYNC DIFFÉRENTIELLE ──
        for sid in station_ids:
            # 2a. Lire les dossiers actuels en cache pour cette station
            cursor.execute(
                "SELECT folder_path FROM azuracast_folders_cache WHERE station_id = %s",
                (sid,)
            )
            existing_rows = cursor.fetchall()
            existing_folders = set()
            for row in existing_rows:
                if isinstance(row, dict):
                    existing_folders.add(row.get('folder_path', ''))
                elif isinstance(row, (list, tuple)):
                    existing_folders.add(row[0])

            # 2b. Insérer les NOUVEAUX dossiers (ceux qui ne sont pas encore en cache)
            new_folders = all_folders - existing_folders
            inserted = 0
            for folder in sorted(new_folders):
                try:
                    cursor.execute(
                        "INSERT IGNORE INTO azuracast_folders_cache (folder_path, station_id) VALUES (%s, %s)",
                        (folder, sid)
                    )
                    if cursor.rowcount > 0:
                        inserted += 1
                except Exception:
                    pass

            # 2c. Supprimer les dossiers obsolètes (présents en cache mais plus dans AzuraCast)
            #     Sécurité : ne supprimer QUE si :
            #       - Au moins 1 station a répondu à l'API fichiers
            #       - Le nouveau set n'est pas trop petit vs l'ancien (seuil 50%)
            deleted = 0
            if api_ok_count > 0 and len(all_folders) > 0:
                # Seuil de sécurité : si le nouveau set a moins de 50% des anciens dossiers,
                # c'est probablement une erreur API → on ne supprime rien
                ratio = len(all_folders) / max(len(existing_folders), 1)
                if ratio >= 0.5:
                    obsolete = existing_folders - all_folders
                    for folder in sorted(obsolete):
                        try:
                            cursor.execute(
                                "DELETE FROM azuracast_folders_cache WHERE folder_path = %s AND station_id = %s",
                                (folder, sid)
                            )
                            deleted += cursor.rowcount
                        except Exception:
                            pass
                else:
                    logger(tache_id, f"[SECURITE] Ratio dossiers {ratio:.0%} < 50% pour station {sid} — suppression obsolètes ANNULÉE (API probablement incomplète)")
            else:
                logger(tache_id, f"[SECURITE] Aucune station API OK — suppression obsolètes ANNULÉE pour station {sid}")

            logger(tache_id, f"[station {sid}] Cache dossiers: +{inserted} nouveaux, -{deleted} obsolètes, {len(all_folders)} total")

        db.commit()
        cursor.close()
        db.close()
        logger(tache_id, f"Cache dossiers mis à jour: {len(all_folders)} dossier(s) × {len(station_ids)} station(s) (sync différentielle)")
    except Exception as e:
        logger(tache_id, f"ERREUR cache dossiers: {e}")

    # 3. Comparer avec la base RadioDJ et mettre à jour comments avec le flag
    #    AZURA_*_S* précis (Phase 19.2 — ACTIVE/RETIRED/PUSHED/REMOVED).
    try:
        db = pymysql.connect(**DB_CONFIG)
        cursor = db.cursor(pymysql.cursors.DictCursor)
        # Phase 19.2 : on lit aussi le comments actuel pour résoudre
        # PUSHED vs RETIRED quand playlists est vide côté AzuraCast.
        # Si comments actuel contient déjà ACTIVE/RETIRED/PUSHED et que le fichier
        # est présent sans playlist → on garde l'historique (PUSHED si nouveau).
        # Si comments actuel est NULL/vide/IN_AZURACAST → on initialise à PUSHED.
        cursor.execute("SELECT ID, `path`, artist, title, comments FROM radiodb.songs WHERE song_type = 0")
        all_songs = cursor.fetchall()

        # Phase 19.2 : pour chaque song, on détermine son nouvel état par station.
        # On construit un dict {song_id: nouveau_flag} — un seul UPDATE par song.
        updates_par_flag = {}  # {nouveau_flag: [song_id1, song_id2, ...]}
        nb_match = 0
        nb_no_match = 0

        for song in all_songs:
            song_path = song.get('path', '')
            song_id = song.get('ID')
            current_comments = song.get('comments') or ''
            if not song_path:
                continue

            # Comparaison par nom de fichier
            basename = song_path.rsplit('\\', 1)[-1] if '\\' in song_path else song_path.rsplit('/', 1)[-1]
            cle_basename = basename.lower().strip()

            # Comparaison par artist - titre (fallback)
            song_artist = str(song.get('artist', '') or '').strip()
            song_title = str(song.get('title', '') or '').strip()
            chaine_at = normaliser_pour_recherche(f"{song_artist} - {song_title}") if song_artist and song_title else None

            # Chercher l'état par station dans all_azura_states
            # (priorité au match basename, fallback artist-title)
            states_par_station = all_azura_states.get(cle_basename)
            if not states_par_station and chaine_at:
                states_par_station = all_azura_states.get(chaine_at)

            if not states_par_station:
                # Fichier absent d'AzuraCast → REMOVED pour toutes les stations
                # ayant répondu à l'API. On ne touche pas aux stations sans API
                # (on ne sait pas si le fichier est présent ou non).
                # Si le comments actuel n'a pas déjà un flag AZURA_*_S*, on ne
                # touche à rien (titre jamais poussé → on garde NULL/vide).
                if current_comments and current_comments.startswith('AZURA_') and not current_comments.startswith('AZURA_REMOVED'):
                    # Titre était présent (PUSHED/ACTIVE/RETIRED) → désormais REMOVED
                    # sur toutes les stations ayant répondu à l'API.
                    stations_for_removed = sorted(stations_with_api)
                    if stations_for_removed:
                        nouveau_flag = _composer_flag_azura_multi_station('REMOVED', stations_for_removed)
                        updates_par_flag.setdefault(nouveau_flag, []).append(song_id)
                nb_no_match += 1
                continue

            nb_match += 1

            # Pour chaque station, déterminer le nouvel état en tenant compte
            # de l'historique RadioDJ (current_comments).
            # Règle :
            # - Si AzuraCast dit ACTIVE → nouvel état = ACTIVE
            # - Si AzuraCast dit RETIRED (playlists vide) :
            #     - Si current_comments avait ACTIVE ou RETIRED → on garde RETIRED
            #     - Si current_comments était PUSHED ou NULL/IN_AZURACAST → on garde PUSHED
            #       (le titre a été poussé mais jamais mis en playlist — pas un retrait)
            # - Si station non répondue (pas dans states_par_station) → on garde l'état
            #   précédent du comments si AZURA_*_S{station_id} était présent, sinon rien.
            nouvel_etat_par_station = {}  # {station_id: 'ACTIVE' | 'RETIRED' | 'PUSHED' | 'REMOVED'}

            for sid in station_ids:
                if sid in states_par_station:
                    etat_azura = states_par_station[sid]
                    if etat_azura == 'ACTIVE':
                        nouvel_etat_par_station[sid] = 'ACTIVE'
                    else:  # RETIRED (playlists vide)
                        # Vérifier si le titre avait déjà été actif/retiré sur cette station
                        # Phase 19.2 : on parse le flag actuel pour extraire l'état
                        # de cette station précise (au lieu de startwith qui ne gère pas
                        # le multi-stations correctement).
                        etat_precedent = _get_station_state_from_flag(current_comments, sid)
                        if etat_precedent in ('ACTIVE', 'RETIRED'):
                            nouvel_etat_par_station[sid] = 'RETIRED'
                        elif etat_precedent == 'REMOVED':
                            # Lot 21.4-a — REMOVED posé par l'auto-purge (fichier
                            # encore présent, hors playlists) → PAS de dégradation
                            # vers RETIRED/PUSHED : le titre reste identifié
                            # « à supprimer manuellement » jusqu'à action humaine
                            # (ré-ajout en playlist → ACTIVE reprendra la main ;
                            # suppression physique réelle → branche fichier absent).
                            nouvel_etat_par_station[sid] = 'REMOVED'
                        else:
                            # Jamais été actif → on garde PUSHED (pas un retrait)
                            nouvel_etat_par_station[sid] = 'PUSHED'
                elif sid in stations_with_api:
                    # Station a répondu mais fichier absent → REMOVED
                    nouvel_etat_par_station[sid] = 'REMOVED'
                # else: station n'a pas répondu → on ne touche pas (incertitude)

            if not nouvel_etat_par_station:
                continue  # rien à faire (aucune station répondue)

            # Composer le flag final en fusionnant les états par station.
            # Priorité des états : ACTIVE > RETIRED > PUSHED > REMOVED
            # Si un titre est ACTIVE sur S7 et REMOVED sur S6, on garde ACTIVE_S7
            # (le titre existe bien sur au moins une station, et y est actif).
            stations_actives = sorted([sid for sid, e in nouvel_etat_par_station.items() if e == 'ACTIVE'])
            stations_retired = sorted([sid for sid, e in nouvel_etat_par_station.items() if e == 'RETIRED'])
            stations_pushed = sorted([sid for sid, e in nouvel_etat_par_station.items() if e == 'PUSHED'])
            stations_removed = sorted([sid for sid, e in nouvel_etat_par_station.items() if e == 'REMOVED'])

            if stations_actives:
                nouveau_flag = _composer_flag_azura_multi_station('ACTIVE', stations_actives)
            elif stations_retired:
                nouveau_flag = _composer_flag_azura_multi_station('RETIRED', stations_retired)
            elif stations_pushed:
                nouveau_flag = _composer_flag_azura_multi_station('PUSHED', stations_pushed)
            elif stations_removed:
                nouveau_flag = _composer_flag_azura_multi_station('REMOVED', stations_removed)
            else:
                continue  # ne devrait pas arriver

            # Ne faire l'UPDATE que si le flag change réellement (évite UPDATE inutiles)
            if current_comments != nouveau_flag:
                updates_par_flag.setdefault(nouveau_flag, []).append(song_id)

        logger(tache_id, f"{len(all_songs)} titre(s) dans RadioDJ, {nb_match} correspondance(s) AzuraCast trouvée(s), {nb_no_match} sans match")

        # Mettre à jour les flags RadioDJ — un batch UPDATE par valeur de flag
        # (pour utiliser IN (?, ?, ...) avec un seul flag par requête).
        updated = 0
        for nouveau_flag, song_ids in updates_par_flag.items():
            for i in range(0, len(song_ids), 100):
                batch = song_ids[i:i+100]
                placeholders = ','.join(['%s'] * len(batch))
                cursor.execute(
                    f"UPDATE radiodb.songs SET comments = %s WHERE ID IN ({placeholders})",
                    [nouveau_flag] + batch
                )
                updated += cursor.rowcount
        if updated:
            db.commit()

        # Log de répartition par état (utile pour diagnostic)
        repartition = {}
        for flag in updates_par_flag.keys():
            etat = flag.split('_')[1] if '_' in flag else '?'
            repartition[etat] = repartition.get(etat, 0) + len(updates_par_flag[flag])
        if repartition:
            parts = [f"{etat}: {n}" for etat, n in sorted(repartition.items())]
            logger(tache_id, f"Répartition des updates : {', '.join(parts)}")

        cursor.close()
        db.close()

        logger(tache_id, f"{updated} titre(s) mis à jour (flag AZURA_*_S*)")

        # ── Phase 21.3 : alimenter le cache mapping + demander regen miroir ──
        # (uniquement sur les flags réellement changés — coût nul en régime
        #  stationnaire, bootstrap incrémental gratuit pour la rotation)
        if updated and ROTATION_MODULE_DISPONIBLE:
            try:
                _songs_par_id = {s['ID']: s for s in all_songs}
                _resolveur_resync = ResolveurMapping(DB_CONFIG)
                _paires, _invalid = 0, 0
                for _flag, _ids in updates_par_flag.items():
                    for _sid_song in _ids:
                        _song = _songs_par_id.get(_sid_song)
                        if not _song:
                            continue
                        _etats = decomposer_flag(_flag)
                        if _etats and all(e == 'REMOVED' for e in _etats.values()):
                            # Titre disparu de toutes les stations → mapping inactif
                            for _st in _etats:
                                _resolveur_resync.invalider_correspondance(
                                    song_id=_sid_song, station_id=_st,
                                    raison='azura_not_found_in_resync')
                            _invalid += 1
                            continue
                        _p = _song.get('path') or ''
                        _bn = (_p.rsplit('\\', 1)[-1] if '\\' in _p
                               else _p.rsplit('/', 1)[-1]).lower().strip()
                        _at = normaliser_pour_recherche(
                            f"{_song.get('artist') or ''} - {_song.get('title') or ''}")
                        _medias = all_azura_media.get(_bn) or all_azura_media.get(_at) or {}
                        _meth = ('path_exact' if _bn in all_azura_media
                                 else 'artist_title_normalized')
                        for _st, _media in _medias.items():
                            _resolveur_resync.inserer_cache(_song, _media, _st, _meth)
                            _paires += 1
                if _paires or _invalid:
                    logger(tache_id, f"[MAPPING] cache alimenté: +{_paires}, "
                                     f"invalidé: {_invalid}")
            except Exception as _e_map:
                logger(tache_id, f"[MAPPING] alimentation cache ignorée: {_e_map}")
            try:
                if updated:
                    demander_regen_miroir(DB_CONFIG, 'resync_flags')
            except Exception:
                pass

        # Phase 21.1 — socle rotation (GF8/21.3) : journaliser le resync réussi
        # dans journal_operations_azura (table créée en idempotent au démarrage).
        try:
            db_j = pymysql.connect(**DB_CONFIG)
            cur_j = db_j.cursor()
            cur_j.execute(
                "INSERT INTO journal_operations_azura "
                "(type_op, station_id, triggered_by, trigger_source, details) "
                "VALUES ('flag_resync', NULL, 'cron', 'cron:auto_scheduled', %s)",
                (json.dumps({
                    'songs': len(all_songs),
                    'matches': nb_match,
                    'no_match': nb_no_match,
                    'updated': updated,
                }),)
            )
            db_j.commit()
            cur_j.close()
            db_j.close()
        except Exception:
            pass  # Table absente (déploiement partiel) → non bloquant

        logger(tache_id, "=== TERMINÉ SYNC AZURA STATUS ===")

    except Exception as e:
        logger(tache_id, f"ERREUR DB: {e}")
        logger(tache_id, "=== TERMINÉ SYNC AZURA STATUS (ERREUR) ===")


# ════════════════════════════════════════════════════════════════════════
# PROGRAMMATION AVANCÉE (Phase 1)
# ════════════════════════════════════════════════════════════════════════

# Plage de tolérance (en secondes) pour le déclenchement d'un créneau.
# Si NOW() est à moins de PLAGE_TOLERANCE_SEC de l'heure du créneau, on déclenche.
PLAGE_TOLERANCE_SEC = 300  # 5 minutes

# Intervalle (en secondes) entre deux vérifications de la grille par main().
INTERVALLE_VERIFICATION_COULEUR = 60
INTERVALLE_AUTO_CHECK = 300  # Vérifie auto-check config toutes les 5 min
INTERVALLE_AUTO_VALIDATION = 300  # Vérifie auto-validation pool toutes les 5 min
INTERVALLE_SYNC_AZURA_AUTO = 3600  # Vérifie sync auto AzuraCast toutes les heures
SYNC_AZURA_AUTO_HEURE_DEBUT = 8   # Plage horaire : 8h  (fallback si config.json absent — GF7)
SYNC_AZURA_AUTO_HEURE_FIN = 20    # Plage horaire : 20h (fallback si config.json absent — GF7)

# ── Phase 21.1 — GF1 : priorité des tâches dans le SELECT du worker ──
# Les tâches interactives (l'utilisateur attend devant le dashboard) sont
# prises AVANT les crons lourds lancés automatiquement (garde-fou GF1 du mémo).
TYPES_PRIORITE_HAUTE = (
    'COPIE_FICHIERS', 'COPIE_SHEETS', 'PREFILL_SHEETS', 'CREER_PLAYLIST_AZURA',
    'IMPORT_M3U_PLAYLIST', 'IMPORT_M3U_RETRY', 'AZURA_REMOVE_FROM_PLAYLIST',
    'AZURA_REMOVE_FROM_PLAYLIST_BATCH', 'GET_MEDIA_PLAYLISTS',
    'GET_BATCH_MEDIA_PLAYLISTS', 'AZURA_DELETE_MEDIA', 'AZURA_DELETE_MEDIA_BATCH',
    'PROGRAMMATION_COULEUR', 'IMPORT_SHEETS_COULEUR', 'VALIDATION_POOL_SHEETS',
    'BULK_SCHEDULE', 'GRILLE_EDITORIALE_AZURA', 'IMPORT_MASSE', 'SUSPECT_REJECT',
    'SYNC_GRILLE_WEB', 'SHAZAM_SYNC_SHEET', 'SYNC_VPS_SOUMISSIONS',
    'SYNC_VPS_SHAZAM_EXT', 'PIGE_PROMOTE_PODCAST',
    # Phase 21.3 — tâches interactives de l'onglet Rotation éditoriale :
    # l'utilisateur attend devant le dashboard → priorité 1 (GF1).
    'ROTATION_PREVIEW', 'ROTATION_EXECUTE', 'MAPPING_BOOTSTRAP',
    # 21.7 P2 (28/11, lot 28-D) — l'utilisateur attend devant le modal
    # d'édition : METADATA_UPDATE passe dès la libération du worker au
    # lieu d'attendre derrière les tâches auto (recette : 49 s en file,
    # tâche #47141).
    'METADATA_UPDATE',
    # Lot 2026.12.22-A — onglet Séquences : régénération de la grille
    # .liq (l'utilisateur attend devant le dashboard → GF1 ; tâche courte
    # de toute façon : md5-skip si la config n'a pas bougé).
    'SEQUENCES_REGEN',
    # Lot 2026.11.30-A — opérations retour interactives (l'utilisateur attend
    # devant le dashboard, même critère que METADATA_UPDATE) : réalignement
    # GF1 des 3 types du lot 21.2 + le nouveau déplacement batch.
    'AZURA_MOVE_MEDIA', 'AZURA_MOVE_MEDIA_BATCH',
    'AZURA_EMPTY_PLAYLIST', 'AZURA_RENAME_MEDIA',
)
# Crons lourds / analytics déclenchés automatiquement → traités en dernier.
# Surchargable via config.json "automation"."priorite_fond" (liste de types).
# T2 2026.11.22-A : SYNCHRO_DIFFUSION en fond — job lourd (history complet,
# lots de 300) ; le 1er run manuel accepte d'attendre derrière les interactifs
# (GF1 : ne pas retarder un utilisateur pour un job de plusieurs minutes).
TYPES_PRIORITE_FOND = (
    'SYNC_AZURA_STATUS', 'SYNC_PLAYLISTS_CACHE', 'AUTO_CHECK_SHEETS',
    'AUDIENCE_GET_DATA', 'PIGE_LIST', 'PIGE_EXTRACT',
    'PODCASTS_LIST', 'PODCASTS_EPISODES', 'SYNCHRO_DIFFUSION',
    'AUTO_PURGE_RETIRED',  # Lot 21.4-a — cron 1x/jour, jamais prioritaire (GF1)
)


def _ordre_priorite_sql(priorite_fond=None):
    """Phase 21.1 — GF1 : construit le ORDER BY priorisé du SELECT principal.
    1 = interactif (utilisateur qui attend), 2 = autre, 3 = crons de fond.
    À priorité égale, la plus ancienne d'abord (id ASC — comportement historique)."""
    if priorite_fond is None:
        priorite_fond = list(TYPES_PRIORITE_FOND)
    priorite_fond = [str(t) for t in priorite_fond]
    haute = "','".join(t for t in TYPES_PRIORITE_HAUTE if t not in priorite_fond)
    basse = "','".join(priorite_fond)
    return (
        "ORDER BY CASE "
        f"WHEN type_action IN ('{haute}') THEN 1 "
        f"WHEN type_action IN ('{basse}') THEN 3 "
        "ELSE 2 END ASC, id ASC LIMIT 1"
    )


# ── Phase 21.1 — GF7 : configuration 'automation' dans config.json ──
SYNC_AZURA_AUTO_INTERVALLE_MIN = 60  # Intervalle entre 2 syncs auto, en minutes (fallback)

_auto_config_cache = {'ts': 0.0, 'data': None}


def _lire_config_automation(force=False):
    """Phase 21.1 — GF7 : lit la section 'automation' de config.json (côté worker).

    Clés reconnues :
      - sync_azura_heure_debut    : début de la plage auto-sync (défaut 8)
      - sync_azura_heure_fin      : fin de la plage auto-sync (défaut 20)
      - sync_azura_intervalle_min : intervalle entre 2 syncs auto en minutes (défaut 60)
      - priorite_fond             : liste de type_action en priorité basse (GF1)

    Cache 5 min pour éviter une lecture disque à chaque boucle du worker.
    Retourne un dict avec les valeurs effectives (fallback constantes si absent)."""
    import time as _time
    now_ts = _time.time()
    if (not force and _auto_config_cache['data'] is not None
            and now_ts - _auto_config_cache['ts'] < 300):
        return _auto_config_cache['data']
    eff = {
        'sync_azura_heure_debut': SYNC_AZURA_AUTO_HEURE_DEBUT,
        'sync_azura_heure_fin': SYNC_AZURA_AUTO_HEURE_FIN,
        'sync_azura_intervalle_min': SYNC_AZURA_AUTO_INTERVALLE_MIN,
        # T2 2026.11.22-A — cron quotidien SYNCHRO_DIFFUSION (D4-a) :
        #   actif = False par défaut → activé APRÈS validation du 1er run manuel
        'synchro_diffusion_actif': False,
        'synchro_diffusion_heure': 4,
        'priorite_fond': list(TYPES_PRIORITE_FOND),
    }
    try:
        if os.path.exists(CONFIG_JSON):
            with open(CONFIG_JSON, 'r', encoding='utf-8') as f:
                cfg = json.load(f)
            auto = cfg.get('automation') if isinstance(cfg, dict) else None
            if isinstance(auto, dict):
                for cle in ('sync_azura_heure_debut', 'sync_azura_heure_fin',
                            'sync_azura_intervalle_min', 'synchro_diffusion_heure'):
                    v = auto.get(cle)
                    if isinstance(v, (int, float)) and v >= 0:
                        eff[cle] = int(v)
                sd_actif = auto.get('synchro_diffusion_actif')
                if isinstance(sd_actif, (bool, int)):
                    eff['synchro_diffusion_actif'] = bool(sd_actif)
                pf = auto.get('priorite_fond')
                if isinstance(pf, list) and pf:
                    eff['priorite_fond'] = [str(x) for x in pf]
    except (json.JSONDecodeError, OSError) as e:
        print(f"[CONFIG GF7] Erreur lecture section automation de {CONFIG_JSON} : {e}")
    _auto_config_cache['ts'] = now_ts
    _auto_config_cache['data'] = eff
    return eff

# ── Sync VPS OVH 1 (programmes.airvs.fr) ──
VPS_SYNC_URL = "https://programmes.airvs.fr"
VPS_SYNC_TOKEN = os.getenv("VPS_SYNC_TOKEN", "")  # Token API du VPS
INTERVALLE_SYNC_VPS = 300  # Vérifie sync VPS toutes les 5 min
INTERVALLE_CLEANUP_ORPHELINES = 3600  # Nettoyage tâches orphelines toutes les heures

# ── Phase 20.1 : Cache nowplaying AzuraCast (topbar dashboard) ──
# Le worker (Ubuntu .17, internet OK) fetche /api/nowplaying/{station_id} toutes
# les 10s pour chaque station configurée et UPSERT le JSON dans la table
# airvs_nowplaying_cache. Le dashboard Flask (Windows .39, SANS internet) lit
# cette table via /api/nowplaying/<station_id> (rapide, <10ms, pas d'internet).
# Stations ciblées : lues dynamiquement depuis config.json (azuracast.stations),
# fallback [6, 7].
INTERVALLE_NOWPLAYING_CACHE = 10  # Rafraîchissement cache nowplaying toutes les 10s

# Types d'action qui ne sont jamais traités par le worker mais peuvent être
# insérés par le dashboard (annulations, etc.)
TYPES_ORPHELINS_EN_ATTENTE = ('PUSH_CANCEL', 'SHAZAM_PREFILL_CANCEL')


def _assurer_schema_airvs_couleur_worker():
    """Vérifie/crée les tables airvs_grille_couleur et airvs_historique_couleur.
    Appelée par main() au démarrage du worker."""
    try:
        db = pymysql.connect(**DB_CONFIG)
        cursor = db.cursor()
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS airvs_grille_couleur (
              id INT AUTO_INCREMENT PRIMARY KEY,
              jour_semaine TINYINT DEFAULT 0,
              heure TIME NOT NULL,
              date_debut DATE DEFAULT NULL,
              date_fin DATE DEFAULT NULL,
              station_id TINYINT NOT NULL DEFAULT 7,
              type_couleur ENUM('artist','genre','subcategory','category','titre','keyword') NOT NULL,
              valeur_couleur VARCHAR(255) NOT NULL,
              titres_ids JSON DEFAULT NULL,
              nb_titres INT NOT NULL DEFAULT 20,
              mode_playlist ENUM('ajouter_existantes','creer_nouvelle','remplacer')
                  NOT NULL DEFAULT 'ajouter_existantes',
              playlist_ids JSON DEFAULT NULL,
              nom_nouvelle_playlist VARCHAR(255) DEFAULT NULL,
              anti_repetition_jours INT NOT NULL DEFAULT 7,
              dossier_cible VARCHAR(255) NOT NULL DEFAULT 'imports_push',
              actif TINYINT NOT NULL DEFAULT 1,
              dry_run TINYINT NOT NULL DEFAULT 1,
              plage_h_debut TIME DEFAULT '06:00:00',
              plage_h_fin TIME DEFAULT '23:00:00',
              dernier_lancement DATETIME DEFAULT NULL,
              commentaire TEXT,
              date_creation DATETIME DEFAULT CURRENT_TIMESTAMP,
              INDEX idx_grille_planif (actif, jour_semaine, heure),
              INDEX idx_grille_event (actif, date_debut, date_fin)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
        """)
        # Migration douce : modifier l'ENUM et ajouter titres_ids si manquants
        try:
            cursor.execute(
                "ALTER TABLE airvs_grille_couleur "
                "MODIFY COLUMN type_couleur "
                "ENUM('artist','genre','subcategory','category','titre','keyword') NOT NULL"
            )
        except Exception:
            pass
        try:
            cursor.execute(
                "ALTER TABLE airvs_grille_couleur "
                "ADD COLUMN IF NOT EXISTS titres_ids JSON DEFAULT NULL"
            )
        except Exception:
            cursor.execute(
                "SELECT COUNT(*) FROM information_schema.columns "
                "WHERE table_schema = DATABASE() AND table_name = 'airvs_grille_couleur' "
                "AND column_name = 'titres_ids'"
            )
            if cursor.fetchone()[0] == 0:
                cursor.execute(
                    "ALTER TABLE airvs_grille_couleur "
                    "ADD COLUMN titres_ids JSON DEFAULT NULL"
                )
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS airvs_historique_couleur (
              id INT AUTO_INCREMENT PRIMARY KEY,
              grille_id INT NOT NULL,
              song_id INT NOT NULL,
              station_id TINYINT NOT NULL,
              date_lancement DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
              tache_id INT DEFAULT NULL,
              mode_playlist VARCHAR(20) DEFAULT NULL,
              playlist_cible VARCHAR(255) DEFAULT NULL,
              INDEX idx_song_date (song_id, date_lancement),
              INDEX idx_grille_date (grille_id, date_lancement),
              INDEX idx_station_date (station_id, date_lancement)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
        """)

        # ── 2026.06.24-B : Tables pour le mode Pool de titres validés ──
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS airvs_pool_titres (
              id              INT AUTO_INCREMENT PRIMARY KEY,
              id_pool         VARCHAR(80)  NOT NULL,
              sheet_alias     VARCHAR(40)  NOT NULL,
              source          VARCHAR(50)  NOT NULL,
              feuille         VARCHAR(50)  NULL,
              ligne           INT          NULL,
              semaine         VARCHAR(10)  NULL,
              jour            VARCHAR(10)  NULL,
              song_id         INT          NULL,
              artiste_saisi   VARCHAR(255) NOT NULL,
              titre_saisi     VARCHAR(255) NOT NULL,
              annee_saisie    INT          NULL,
              album_saisi     VARCHAR(255) NULL,
              infos_saisi     TEXT         NULL,
              statut          ENUM('valide','rejete','doublon') NOT NULL DEFAULT 'valide',
              score_match     INT          NULL,
              motif_rejet     VARCHAR(255) NULL,
              date_creation   DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
              date_validation DATETIME     NULL,
              valide_par      VARCHAR(100) NULL,
              INDEX idx_pool_statut (id_pool, statut),
              INDEX idx_song (song_id),
              INDEX idx_source (source),
              INDEX idx_date_val (date_validation)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
        """)

        # 2026-06-25-C : migrations idempotentes pour réconcilier le schéma
        # legacy (depuis dashboard.sql, qui avait song_id NOT NULL, onglet NOT
        # NULL sans DEFAULT, et statut ENUM('valide','manquant')) avec le
        # schéma attendu par ce worker multiformat.
        # Sans ces ALTER, sur une base existante, les INSERT crashent avec :
        #   - IntegrityError 1048 "Column 'song_id' cannot be null"
        #     (worker insère None pour les rejetés, schéma legacy NOT NULL)
        #   - "Field 'onglet' doesn't have a default value"
        #     (worker n'insère pas onglet, schéma legacy sans DEFAULT)
        #   - "Data truncated for column 'statut'" (worker insère 'rejete',
        #     schéma legacy ENUM sans 'rejete')
        try:
            # song_id : NOT NULL → NULL DEFAULT 0
            cursor.execute(
                "SELECT IS_NULLABLE FROM information_schema.columns "
                "WHERE table_schema = DATABASE() AND table_name = 'airvs_pool_titres' "
                "AND column_name = 'song_id'"
            )
            row = cursor.fetchone()
            if row and row[0] == 'NO':
                cursor.execute(
                    "ALTER TABLE airvs_pool_titres "
                    "MODIFY COLUMN song_id INT NULL DEFAULT 0"
                )
                print("[Worker Schema] airvs_pool_titres.song_id : NOT NULL → NULL DEFAULT 0 (migration)")
        except Exception as e:
            print(f"[Worker Schema] ALTER song_id NULL DEFAULT 0 ignoré : {e}")

        try:
            # onglet : NOT NULL → NOT NULL DEFAULT '' (le worker n'insère pas onglet)
            cursor.execute(
                "SELECT COLUMN_DEFAULT FROM information_schema.columns "
                "WHERE table_schema = DATABASE() AND table_name = 'airvs_pool_titres' "
                "AND column_name = 'onglet'"
            )
            row = cursor.fetchone()
            if row and row[0] is None:
                cursor.execute(
                    "ALTER TABLE airvs_pool_titres "
                    "MODIFY COLUMN onglet VARCHAR(60) NOT NULL DEFAULT ''"
                )
                print("[Worker Schema] airvs_pool_titres.onglet : DEFAULT '' ajouté (migration)")
        except Exception as e:
            print(f"[Worker Schema] ALTER onglet DEFAULT '' ignoré : {e}")

        try:
            # statut : ENUM('valide','manquant') → ENUM('valide','manquant','rejete','doublon')
            cursor.execute(
                "SELECT COLUMN_TYPE FROM information_schema.columns "
                "WHERE table_schema = DATABASE() AND table_name = 'airvs_pool_titres' "
                "AND column_name = 'statut'"
            )
            row = cursor.fetchone()
            if row:
                col_type = (row[0] or '').lower()
                valeurs_manquantes = [v for v in ("'rejete'", "'doublon'", "'manquant'") if v not in col_type]
                if valeurs_manquantes:
                    cursor.execute(
                        "ALTER TABLE airvs_pool_titres "
                        "MODIFY COLUMN statut ENUM('valide','manquant','rejete','doublon') "
                        "NOT NULL DEFAULT 'valide'"
                    )
                    print(f"[Worker Schema] airvs_pool_titres.statut : ENUM étendu avec {valeurs_manquantes}")
        except Exception as e:
            print(f"[Worker Schema] ALTER statut ENUM ignoré : {e}")
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS airvs_pool_meta (
              id             INT AUTO_INCREMENT PRIMARY KEY,
              nom            VARCHAR(100) NOT NULL UNIQUE,
              source         VARCHAR(50)  NOT NULL,
              sheet_alias    VARCHAR(40)  NULL,
              jour_defaut    VARCHAR(10)  NULL,
              actif          TINYINT(1)   NOT NULL DEFAULT 1,
              date_creation  DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
        """)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS airvs_pool_auto_validation (
              id                  INT AUTO_INCREMENT PRIMARY KEY,
              sheet_alias         VARCHAR(40)  NOT NULL,
              onglet              VARCHAR(60)  NOT NULL,
              frequence           ENUM('quotidienne','hebdo') NOT NULL DEFAULT 'quotidienne',
              heure               TIME         NOT NULL DEFAULT '03:00:00',
              jour_semaine        TINYINT      NULL,
              actif               TINYINT      NOT NULL DEFAULT 1,
              derniere_execution  DATETIME     NULL,
              date_creation       DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
              INDEX idx_actif (actif)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
        """)
        # Insertion des 3 pools par défaut (Vince, Laurent, Mary)
        cursor.executemany(
            "INSERT IGNORE INTO airvs_pool_meta (nom, source, sheet_alias, jour_defaut, actif) "
            "VALUES (%s, %s, %s, %s, 1)",
            [
                ('Vince',   'vince',   'titres_vince',   None),
                ('Laurent', 'laurent', 'titres_laurent', None),
                ('Mary',    'mary',    'titres_mary',    'Me'),
            ]
        )
        # Étendre l'ENUM type_couleur pour ajouter 'pool' si pas déjà fait
        try:
            cursor.execute(
                "ALTER TABLE airvs_grille_couleur "
                "MODIFY COLUMN type_couleur "
                "ENUM('artist','genre','subcategory','category','titre','keyword','pool') NOT NULL"
            )
        except Exception:
            pass  # Déjà étendu ou version MySQL qui ne supporte pas IF NOT EXISTS sur MODIFY

        db.commit()
        cursor.close()
        db.close()
        return True
    except Exception as e:
        print(f"[ProgrammationAvancée] Schéma impossible: {e}")
        return False


def _rendrer_template_playlist(template, creneau, nb_titres):
    """Remplace les placeholders d'un template de nom de playlist.
    Placeholders supportés :
      {JOUR}      → LUNDI/MARDI/.../DIMANCHE (jour courant, pas jour_semaine du créneau)
      {HEURE}     → HHh (ex: 14H, basé sur creneau.heure)
      {TYPE}      → ARTIST/GENRE/SUBCATEGORY/CATEGORY/KEYWORD/TITRE
      {VALEUR}    → Valeur du critère, sanitizée (espaces/slashes → _)
      {DATE}      → YYYY-MM-DD (date du jour)
      {MOIS}      → MM (01-12)
      {ANNEE}     → YYYY
      {SEMAINE}   → numéro de semaine ISO (01-53)
      {STATION}   → ID station (6 ou 7)
      {NB_TITRES} → Nombre de titres sélectionnés
    """
    if not template:
        return f"PROG_{datetime.now().strftime('%Y%m%d_%H%M')}"
    jours_fr = ['LUNDI', 'MARDI', 'MERCREDI', 'JEUDI', 'VENDREDI', 'SAMEDI', 'DIMANCHE']
    mysql_dow = datetime.now().isoweekday()  # 1=Mon..7=Sun (standard ISO)
    nom_jour = jours_fr[mysql_dow - 1] if 1 <= mysql_dow <= 7 else 'JOUR'
    heure_str = str(creneau.get('heure', '00:00:00'))
    try:
        hh = heure_str.split(':')[0]
    except Exception:
        hh = '00'
    type_map = {
        'artist': 'ARTIST', 'genre': 'GENRE',
        'subcategory': 'SUBCATEGORY', 'category': 'CATEGORY',
        'keyword': 'KEYWORD', 'titre': 'TITRE'
    }
    type_label = type_map.get(creneau.get('type_couleur', ''), 'INCONNU')
    valeur_sanitized = str(creneau.get('valeur_couleur', '')).upper().replace(' ', '_').replace('/', '_')[:50]
    station_id = str(creneau.get('station_id', '') or '')

    now = datetime.now()
    result = template
    result = result.replace('{JOUR}', nom_jour)
    result = result.replace('{HEURE}', f"{hh}H")
    result = result.replace('{TYPE}', type_label)
    result = result.replace('{VALEUR}', valeur_sanitized)
    result = result.replace('{DATE}', now.strftime('%Y-%m-%d'))
    result = result.replace('{MOIS}', now.strftime('%m'))
    result = result.replace('{ANNEE}', now.strftime('%Y'))
    result = result.replace('{SEMAINE}', now.strftime('%V'))  # ISO week (01-53)
    result = result.replace('{STATION}', f"S{station_id}" if station_id else '')
    result = result.replace('{NB_TITRES}', str(nb_titres))
    return result


def _verifier_creneaux_programmation_couleur():
    """Scanne airvs_grille_couleur pour trouver les créneaux à déclencher MAINTENANT.
    (Le nom de la fonction garde 'couleur' pour compat historique du wiring interne.)
    Pour chaque match, insère une tâche PROGRAMMATION_COULEUR dans taches_planifiees
    et marque dernier_lancement = NOW() pour éviter un double déclenchement."""
    try:
        db = pymysql.connect(**DB_CONFIG)
        cursor = db.cursor(pymysql.cursors.DictCursor)

        # Conversion MySQL DAYOFWEEK (1=Sun..7=Sat) vers notre convention (1=Mon..7=Sun)
        cursor.execute("SELECT DAYOFWEEK(NOW()) AS mysql_dow")
        row = cursor.fetchone()
        mysql_dow = row['mysql_dow'] if row else 1
        our_dow = ((mysql_dow + 5) % 7) + 1  # mysql=1(Sun)→our=7, mysql=2(Mon)→our=1, ...

        # Requête de sélection des créneaux à déclencher :
        # - actif=1
        # - dry_run=0  (les créneaux en dry_run ne se déclenchent jamais automatiquement)
        # - Pas déjà lancé aujourd'hui
        # - Dans la plage horaire autorisée
        # - Heure du créneau à moins de PLAGE_TOLERANCE_SEC de NOW()
        # - Soit jour_semaine=0 ou = our_dow (récurrence), soit événementiel dans la plage de dates
        cursor.execute("""
            SELECT id, heure, jour_semaine, type_couleur, valeur_couleur
            FROM airvs_grille_couleur
            WHERE actif = 1
              AND dry_run = 0
              AND (dernier_lancement IS NULL OR DATE(dernier_lancement) < CURDATE())
              AND TIME(NOW()) BETWEEN plage_h_debut AND plage_h_fin
              AND ABS(TIME_TO_SEC(TIMEDIFF(heure, CURTIME()))) < %s
              AND (
                (jour_semaine IS NULL)
                OR (jour_semaine = 0)
                OR (jour_semaine = %s)
                OR (
                  date_debut IS NOT NULL
                  AND date_debut <= CURDATE()
                  AND (date_fin IS NULL OR date_fin >= CURDATE())
                )
              )
        """, (PLAGE_TOLERANCE_SEC, our_dow))
        creneaux = cursor.fetchall()

        if creneaux:
            print(f"[ProgrammationAvancée] {len(creneaux)} créneau(x) à déclencher")

        for c in creneaux:
            params = {
                "grille_id": c['id'],
                "force_dry_run": False,
                "force": False
            }
            cursor.execute(
                "INSERT INTO taches_planifiees (type_action, statut, parametres, date_creation) "
                "VALUES ('PROGRAMMATION_COULEUR', 'en_attente', %s, NOW())",
                (json.dumps(params),)
            )
            # Marquer dernier_lancement immédiatement pour éviter un double déclenchement
            # au prochain cycle (la tâche elle-même peut prendre du temps à se traiter).
            cursor.execute(
                "UPDATE airvs_grille_couleur SET dernier_lancement = NOW() WHERE id = %s",
                (c['id'],)
            )
            print(f"[ProgrammationAvancée] Créneau #{c['id']} "
                  f"({c['type_couleur']}={c['valeur_couleur']} @{c['heure']}) "
                  f"→ tâche insérée")

        db.commit()
        cursor.close()
        db.close()
    except Exception as e:
        print(f"[ProgrammationAvancée] Erreur vérification: {e}")


def _construire_requete_couleur(type_couleur, valeur_couleur, titres_ids):
    """Construit la requête SQL pour sélectionner les titres selon le type de sélection.

    RadioDJ schema réel :
      songs.id_genre    → genre.ID         (genre.name = texte)
      songs.id_subcat   → subcategory.ID   (subcategory.name = texte)
      subcategory.parentid → category.ID   (category.name = texte)
      songs.artist      : colonne directe (texte)

    Retourne (sql_select, sql_count, params_select, params_count, is_titre_mode).
    """
    cols = ("SELECT s.ID, s.artist, s.title, s.album, s.year, s.`path`, s.comments "
            "FROM songs s ")

    if type_couleur == 'titre':
        if not titres_ids:
            raise ValueError("type_couleur=titre mais titres_ids vide")
        placeholders = ','.join(['%s'] * len(titres_ids))
        sql_sel = cols + f"WHERE s.song_type = 0 AND s.ID IN ({placeholders})"
        sql_cnt = (f"SELECT COUNT(*) AS total FROM songs s "
                   f"WHERE s.song_type = 0 AND s.ID IN ({placeholders})")
        return sql_sel, sql_cnt, list(titres_ids), list(titres_ids), True

    # ── 2026.06.24-B : Mode Pool — sélection depuis airvs_pool_titres ──
    if type_couleur == 'pool':
        sql_sel = (cols
                   + "JOIN airvs_pool_titres p ON s.ID = p.song_id "
                   + "WHERE s.song_type = 0 AND p.id_pool = %s AND p.statut = 'valide'")
        sql_cnt = ("SELECT COUNT(*) AS total FROM songs s "
                   "JOIN airvs_pool_titres p ON s.ID = p.song_id "
                   "WHERE s.song_type = 0 AND p.id_pool = %s AND p.statut = 'valide'")
        return sql_sel, sql_cnt, [valeur_couleur], [valeur_couleur], False

    if type_couleur == 'keyword':
        like = f"%{valeur_couleur}%"
        sql_sel = (cols + "WHERE s.song_type = 0 "
                   "AND (s.artist LIKE %s OR s.title LIKE %s OR s.album LIKE %s)")
        sql_cnt = ("SELECT COUNT(*) AS total FROM songs s WHERE s.song_type = 0 "
                   "AND (s.artist LIKE %s OR s.title LIKE %s OR s.album LIKE %s)")
        return sql_sel, sql_cnt, [like, like, like], [like, like, like], False

    if type_couleur == 'artist':
        sql_sel = cols + "WHERE s.song_type = 0 AND s.artist = %s"
        sql_cnt = "SELECT COUNT(*) AS total FROM songs s WHERE s.song_type = 0 AND s.artist = %s"
        return sql_sel, sql_cnt, [valeur_couleur], [valeur_couleur], False

    if type_couleur == 'genre':
        sql_sel = (cols + "JOIN genre g ON s.id_genre = g.ID "
                   "WHERE s.song_type = 0 AND g.name = %s")
        sql_cnt = ("SELECT COUNT(*) AS total FROM songs s "
                   "JOIN genre g ON s.id_genre = g.ID "
                   "WHERE s.song_type = 0 AND g.name = %s")
        return sql_sel, sql_cnt, [valeur_couleur], [valeur_couleur], False

    if type_couleur == 'subcategory':
        sql_sel = (cols + "JOIN subcategory sc ON s.id_subcat = sc.ID "
                   "WHERE s.song_type = 0 AND sc.name = %s")
        sql_cnt = ("SELECT COUNT(*) AS total FROM songs s "
                   "JOIN subcategory sc ON s.id_subcat = sc.ID "
                   "WHERE s.song_type = 0 AND sc.name = %s")
        return sql_sel, sql_cnt, [valeur_couleur], [valeur_couleur], False

    if type_couleur == 'category':
        sql_sel = (cols
                   + "JOIN subcategory sc ON s.id_subcat = sc.ID "
                   + "JOIN category c ON sc.parentid = c.ID "
                   + "WHERE s.song_type = 0 AND c.name = %s")
        sql_cnt = ("SELECT COUNT(*) AS total FROM songs s "
                   "JOIN subcategory sc ON s.id_subcat = sc.ID "
                   "JOIN category c ON sc.parentid = c.ID "
                   "WHERE s.song_type = 0 AND c.name = %s")
        return sql_sel, sql_cnt, [valeur_couleur], [valeur_couleur], False

    raise ValueError(f"type_couleur invalide: {type_couleur!r}")


def executer_programmation_couleur(tache_id, parametres):
    """
    Exécute un créneau de programmation avancée :
    1. Charge le créneau depuis airvs_grille_couleur
    2. Sélectionne nb_titres titres aléatoirement (avec anti-répétition)
    3. Si dry_run → log seulement, pas de push, pas d'historique
    4. Sinon :
       a. Copie SFTP des titres non-IN_AZURACAST (via executer_copie)
       b. Applique le mode_playlist :
          - ajouter_existantes → import_m3u dans chaque playlist existante
          - creer_nouvelle → create_playlist + import_m3u
          - remplacer → delete_playlist + create_playlist + import_m3u (par playlist)
       c. Historise dans airvs_historique_couleur
       d. Met à jour airvs_grille_couleur.dernier_lancement = NOW()

    Parametres :
      - grille_id (int) : ID du créneau dans airvs_grille_couleur
      - force_dry_run (bool) : si True, force le mode simulation même si dry_run=0
      - force (bool) : si True, ignore la vérification de dernier_lancement
    """
    grille_id = parametres.get('grille_id')
    force_dry_run = bool(parametres.get('force_dry_run', False))
    force = bool(parametres.get('force', False))

    if not grille_id:
        logger(tache_id, "ERREUR: paramètre grille_id manquant")
        logger(tache_id, "=== TERMINÉ PROGRAMMATION AVANCÉE (ERREUR) ===")
        return

    # ── 1. Charger le créneau ──
    try:
        db = pymysql.connect(**DB_CONFIG)
        cursor = db.cursor(pymysql.cursors.DictCursor)
        cursor.execute("SELECT * FROM airvs_grille_couleur WHERE id = %s", (grille_id,))
        creneau = cursor.fetchone()
        cursor.close()
        db.close()
    except Exception as e:
        logger(tache_id, f"ERREUR DB (chargement créneau): {e}")
        logger(tache_id, "=== TERMINÉ PROGRAMMATION AVANCÉE (ERREUR) ===")
        return

    if not creneau:
        logger(tache_id, f"ERREUR: Créneau #{grille_id} introuvable")
        logger(tache_id, "=== TERMINÉ PROGRAMMATION AVANCÉE (ERREUR) ===")
        return

    # Extraire les champs
    type_couleur = creneau['type_couleur']
    valeur_couleur = creneau['valeur_couleur']
    nb_titres_voulu = int(creneau['nb_titres'])
    anti_rep_jours = int(creneau['anti_repetition_jours'])
    mode_playlist = creneau['mode_playlist']
    station_id = int(creneau['station_id']) if creneau['station_id'] else 7
    dossier_cible = creneau['dossier_cible'] or 'imports_push'
    is_dry_run = bool(creneau['dry_run']) or force_dry_run

    # playlist_ids (JSON)
    playlist_ids = creneau.get('playlist_ids')
    if isinstance(playlist_ids, str):
        try:
            playlist_ids = json.loads(playlist_ids)
        except (json.JSONDecodeError, TypeError):
            playlist_ids = []
    if not isinstance(playlist_ids, list):
        playlist_ids = []
    # Convertir en int
    playlist_ids = [int(p) for p in playlist_ids if p]

    # titres_ids (JSON) — pour type_couleur=titre
    titres_ids = creneau.get('titres_ids')
    if isinstance(titres_ids, str):
        try:
            titres_ids = json.loads(titres_ids)
        except (json.JSONDecodeError, TypeError):
            titres_ids = []
    if not isinstance(titres_ids, list):
        titres_ids = []
    titres_ids = [int(t) for t in titres_ids if t]

    nom_template = creneau.get('nom_nouvelle_playlist') or ''

    logger(tache_id, "════════════════════════════════════════════")
    logger(tache_id, f"🎨 PROGRAMMATION AVANCÉE #{grille_id}")
    logger(tache_id, "════════════════════════════════════════════")
    logger(tache_id, f"  Heure            : {creneau['heure']}")
    logger(tache_id, f"  Station cible    : {station_id}")
    logger(tache_id, f"  Type             : {type_couleur}")
    logger(tache_id, f"  Valeur           : {valeur_couleur}")
    if type_couleur == 'titre':
        logger(tache_id, f"  Titres IDs       : {len(titres_ids)} titre(s) explicite(s)")
    logger(tache_id, f"  Titres voulus    : {nb_titres_voulu}")
    logger(tache_id, f"  Mode playlist    : {mode_playlist}")
    if mode_playlist == 'ajouter_existantes':
        logger(tache_id, f"  Playlists cibles : {playlist_ids}")
    elif mode_playlist == 'creer_nouvelle':
        logger(tache_id, f"  Template nom     : {nom_template}")
    elif mode_playlist == 'remplacer':
        logger(tache_id, f"  Playlists à remplacer : {playlist_ids}")
    logger(tache_id, f"  Anti-répétition  : {anti_rep_jours} jours")
    logger(tache_id, f"  Dossier cible    : {dossier_cible}")
    logger(tache_id, f"  DRY-RUN          : {'OUI (simulation)' if is_dry_run else 'NON (push réel)'}")

    # ── 2. Sélection SQL des titres ──
    try:
        db = pymysql.connect(**DB_CONFIG)
        cursor = db.cursor(pymysql.cursors.DictCursor)

        # Construction de la requête via le helper partagé (gère les JOIN sur
        # genre / subcategory / category — sinon "Unknown column 'subcategory'" etc.)
        try:
            sql_sel, sql_cnt, params_sel, params_cnt, is_titre_mode = _construire_requete_couleur(
                type_couleur, valeur_couleur, titres_ids
            )
        except ValueError as ve:
            logger(tache_id, f"ERREUR: {ve} — abandon")
            logger(tache_id, "=== TERMINÉ PROGRAMMATION AVANCÉE (ERREUR) ===")
            cursor.close()
            db.close()
            return

        sql = sql_sel
        params = list(params_sel)

        if is_titre_mode:
            pool_total = len(titres_ids)
            logger(tache_id, f"  Pool total       : {pool_total} titre(s) explicite(s)")
        else:
            cursor.execute(sql_cnt, tuple(params_cnt))
            pool_total = cursor.fetchone()['total']
            if type_couleur == 'keyword':
                logger(tache_id, f"  Pool total       : {pool_total} titre(s) correspondent au mot-clé")
            else:
                logger(tache_id, f"  Pool total       : {pool_total} titre(s) correspondant au critère "
                                 f"({type_couleur}='{valeur_couleur}')")

        if not is_dry_run:
            # Anti-répétition active uniquement en mode push réel
            cursor.execute(
                "SELECT DISTINCT song_id FROM airvs_historique_couleur "
                "WHERE date_lancement > NOW() - INTERVAL %s DAY",
                (anti_rep_jours,)
            )
            exclus = [r['song_id'] for r in cursor.fetchall()]
            if exclus:
                placeholders = ','.join(['%s'] * len(exclus))
                sql += f" AND s.ID NOT IN ({placeholders})"
                params.extend(exclus)
                logger(tache_id, f"  Titres exclus (anti-répétition) : {len(exclus)}")

        # Si type=titre, on garde l'ordre (pas de RAND(), pas de LIMIT)
        if is_titre_mode:
            sql += " ORDER BY s.artist, s.title"
        else:
            sql += " ORDER BY RAND() LIMIT %s"
            params.append(nb_titres_voulu)
        cursor.execute(sql, tuple(params))
        titres = cursor.fetchall()
        cursor.close()
        db.close()

        logger(tache_id, f"  Titres sélectionnés : {len(titres)}"
                         + (f" / {nb_titres_voulu}" if not is_titre_mode else ""))

        if not is_titre_mode and len(titres) < nb_titres_voulu:
            logger(tache_id, f"  ⚠ Pool insuffisant — seulement {len(titres)} titre(s) disponible(s) "
                             f"(demandé: {nb_titres_voulu}). "
                             f"Considérez réduire anti_repetition_jours ou élargir le critère.")

        if not titres:
            logger(tache_id, "  Aucun titre trouvé — abandon")
            logger(tache_id, "=== TERMINÉ PROGRAMMATION AVANCÉE (VIDE) ===")
            return

        # Marquer IN_AZURACAST pour chaque titre
        for t in titres:
            t['in_azura'] = (is_in_azuracast(t.get('comments', '')))

        # Afficher la sélection dans le log
        logger(tache_id, "  ── Sélection ──")
        for i, t in enumerate(titres, 1):
            badge = "✓" if t['in_azura'] else "📡"
            annee = f" [{t.get('year') or '?'}]" if t.get('year') else ""
            logger(tache_id, f"  {i:2d}. {badge} {t['artist']} — {t['title']}{annee}")

    except Exception as e:
        logger(tache_id, f"ERREUR DB (sélection titres): {e}")
        logger(tache_id, "=== TERMINÉ PROGRAMMATION AVANCÉE (ERREUR) ===")
        return

    # ── 3. Si dry_run, on s'arrête là ──
    if is_dry_run:
        logger(tache_id, "  ✋ MODE DRY-RUN — Aucun push effectué")
        logger(tache_id, "  Pour activer le push réel : éditez le créneau et désactivez dry_run")
        logger(tache_id, "=== TERMINÉ PROGRAMMATION AVANCÉE (DRY-RUN) ===")
        return

    # ── 4. Push réel ──
    # Séparer les fichiers à copier des fichiers déjà dans AzuraCast
    fichiers_a_copier = []
    fichiers_deja_azura = []
    for t in titres:
        entry = {
            'path': t['path'],
            'artist': t['artist'],
            'title': t['title']
        }
        if t['in_azura']:
            fichiers_deja_azura.append(entry)
        else:
            fichiers_a_copier.append(entry)

    logger(tache_id, f"  ── Bilan pré-push ──")
    logger(tache_id, f"  → {len(fichiers_a_copier)} fichier(s) à copier par SFTP (non-IN_AZURACAST)")
    logger(tache_id, f"  → {len(fichiers_deja_azura)} fichier(s) déjà dans AzuraCast (skip copie)")
    if fichiers_a_copier:
        # Lister les 5 premiers fichiers à copier pour visibilité
        for i, f in enumerate(fichiers_a_copier[:5], 1):
            logger(tache_id, f"    {i}. {f['artist']} — {f['title']}")
        if len(fichiers_a_copier) > 5:
            logger(tache_id, f"    ... et {len(fichiers_a_copier) - 5} autre(s)")

    # Étape A : Copie SFTP (uniquement si au moins 1 fichier à copier)
    if fichiers_a_copier:
        # IMPORTANT : executer_copie() requiert 'destination' (le root SSHFS AzuraCast).
        # Sans cette clé, os.path.join(None, dossier_nom) lève un TypeError obscur
        # ("expected str, bytes or os.PathLike object, not NoneType").
        # On utilise AZURA_SSHFS_ROOT comme racine, et dossier_cible comme sous-dossier.
        params_copie = {
            'destination': AZURA_SSHFS_ROOT,
            'fichiers': fichiers_a_copier,
            'dossier_nom': dossier_cible,
            'ajouter_sous_dossier_date': False,
            'station_id': station_id
        }
        logger(tache_id, f"  ── Étape 1/2 : Copie SFTP de {len(fichiers_a_copier)} fichier(s) → '{dossier_cible}' ──")
        try:
            # Appel direct de executer_copie avec le MÊME tache_id pour un log unifié
            executer_copie(tache_id, params_copie)
            logger(tache_id, f"  ✓ Étape 1/2 terminée — copie SFTP OK")
        except Exception as e:
            logger(tache_id, f"  ⚠ Erreur lors de la copie SFTP : {e}")
            logger(tache_id, "  → On continue quand même avec les fichiers déjà dans AzuraCast")
    else:
        logger(tache_id, "  ── Étape 1/2 : Aucune copie SFTP nécessaire (tous déjà IN_AZURACAST) ──")

    # Étape B : Opération(s) sur les playlists
    # Préparer la liste de TOUS les fichiers (copiés + déjà AzuraCast) pour l'étape playlist
    tous_fichiers = []
    for f in fichiers_a_copier:
        f_copy = dict(f)
        f_copy['in_azura'] = False
        tous_fichiers.append(f_copy)
    for f in fichiers_deja_azura:
        f_copy = dict(f)
        f_copy['in_azura'] = True
        tous_fichiers.append(f_copy)

    if not tous_fichiers:
        logger(tache_id, "  ⚠ Aucun fichier à traiter — étape playlist ignorée")
    else:
        logger(tache_id, f"  ── Étape 2/2 : Opération playlist (mode={mode_playlist}, {len(tous_fichiers)} fichier(s)) ──")

        if mode_playlist == 'ajouter_existantes':
            if not playlist_ids:
                logger(tache_id, "  ⚠ Aucune playlist cible définie — étape playlist ignorée")
            else:
                for pl_id in playlist_ids:
                    params_pl = {
                        'playlist_id': pl_id,
                        'fichiers': tous_fichiers,
                        'dossier_cible': dossier_cible,
                        'station_id': station_id
                    }
                    logger(tache_id, f"  → Ajout à playlist {pl_id}…")
                    try:
                        executer_import_m3u_playlist(tache_id, params_pl)
                        logger(tache_id, f"    ✓ Playlist {pl_id} enrichie")
                    except Exception as e:
                        logger(tache_id, f"    ⚠ Erreur ajout playlist {pl_id}: {e}")

        elif mode_playlist == 'creer_nouvelle':
            nom_final = _rendrer_template_playlist(nom_template, creneau, len(titres))
            logger(tache_id, f"  → Création nouvelle playlist : '{nom_final}'")
            # ⚠ IMPORTANT : Une nouvelle playlist AzuraCast sans schedule jouera 24/7
            # par défaut. Pour éviter qu'elle ne se diffuse immédiatement en concurrence
            # avec les autres, on la crée DÉSACTIVÉE. L'utilisateur devra l'activer
            # manuellement dans AzuraCast APRÈS avoir configuré son schedule.
            params_pl = {
                'nom_playlist': nom_final,
                'fichiers': tous_fichiers,
                'dossier_cible': dossier_cible,
                'type': 'default',
                'order': 'shuffle',
                'station_id': station_id,
                'mode_fusion': 'creer_nouveau',
                'is_enabled': False  # ← Désactivée par défaut (sécurité anti-24/7)
            }
            try:
                executer_creer_playlist_azura(tache_id, params_pl)
                logger(tache_id, f"    ✓ Playlist '{nom_final}' créée (DÉSACTIVÉE — à activer manuellement dans AzuraCast)")
                logger(tache_id, f"    ℹ Dans AzuraCast : configurez le schedule puis activez la playlist")
            except Exception as e:
                logger(tache_id, f"    ⚠ Erreur création playlist: {e}")

        elif mode_playlist == 'remplacer':
            if not playlist_ids:
                logger(tache_id, "  ⚠ Aucune playlist à remplacer — étape playlist ignorée")
            else:
                api = get_azura_api(station_id)
                if not api:
                    logger(tache_id, "  ⚠ API AzuraCast indisponible — impossible de remplacer les playlists")
                else:
                    for pl_id in playlist_ids:
                        try:
                            # Récupérer la playlist AVANT suppression pour préserver
                            # schedule, is_enabled, type, order, weight, etc.
                            # (sinon on perd la config et la nouvelle playlist joue 24/7)
                            pl = api.get_playlist(pl_id)
                            nom_pl = pl.get('name', f'Playlist_{pl_id}')
                            # Snapshot des attributs à préserver
                            old_schedule = pl.get('schedule_items', []) or []
                            old_is_enabled = pl.get('is_enabled', True)
                            old_type = pl.get('type', 'default')
                            old_order = pl.get('order', 'shuffle')
                            old_weight = pl.get('weight', 1)
                            old_include_in_requests = pl.get('include_in_requests', True)
                            old_avoid_duplicates = pl.get('avoid_duplicates', True)
                            logger(tache_id, f"  → Remplacement playlist {pl_id} ('{nom_pl}')")
                            logger(tache_id, f"    Préservation : type={old_type}, "
                                             f"order={old_order}, "
                                             f"is_enabled={old_is_enabled}, "
                                             f"weight={old_weight}, "
                                             f"schedule_items={len(old_schedule)} entrée(s)")
                            # Supprimer
                            api.delete_playlist(pl_id)
                            logger(tache_id, f"    Playlist {pl_id} supprimée")
                            # Recréer avec attributs préservés (y compris le schedule !)
                            create_kwargs = dict(
                                name=nom_pl,
                                type=old_type,
                                order=old_order,
                                is_enabled=old_is_enabled,
                                include_in_requests=old_include_in_requests,
                                avoid_duplicates=old_avoid_duplicates
                            )
                            if old_schedule:
                                # L'API AzuraCast accepte schedule_items à la création
                                create_kwargs['schedule_items'] = old_schedule
                            new_pl = api.create_playlist(**create_kwargs)
                            new_pl_id = new_pl.get('id')
                            logger(tache_id, f"    Playlist recréée sous ID {new_pl_id} "
                                             f"(is_enabled={old_is_enabled}, "
                                             f"schedule restauré: {len(old_schedule)} entrée(s))")
                            # Restaurer le weight séparément (pas toujours accepté à la création)
                            if old_weight and old_weight != 1:
                                try:
                                    api.update_playlist(new_pl_id, weight=old_weight)
                                except Exception:
                                    pass  # Non critique
                            # Importer les nouveaux titres
                            m3u_lines = ['#EXTM3U']
                            for t in titres:
                                # AzuraCast M3U: juste le basename du fichier côté AzuraCast
                                # Si déjà in_azura, on a juste le path Windows — on prend le basename
                                basename = t['path'].rsplit('\\', 1)[-1].rsplit('/', 1)[-1]
                                m3u_lines.append(basename)
                            m3u_content = '\n'.join(m3u_lines)
                            api.import_m3u(new_pl_id, m3u_content)
                            logger(tache_id, f"    {len(titres)} titre(s) importé(s) dans {new_pl_id}")
                        except Exception as e:
                            logger(tache_id, f"    ⚠ Erreur remplacement playlist {pl_id}: {e}")

    # ── 5. Historisation ──
    try:
        db = pymysql.connect(**DB_CONFIG)
        cursor = db.cursor()
        for t in titres:
            cursor.execute(
                "INSERT INTO airvs_historique_couleur "
                "(grille_id, song_id, station_id, tache_id, mode_playlist, playlist_cible) "
                "VALUES (%s, %s, %s, %s, %s, %s)",
                (grille_id, t['ID'], station_id, tache_id,
                 mode_playlist,
                 ','.join(str(p) for p in playlist_ids) if playlist_ids else None)
            )
        # Marquer dernier_lancement (si pas déjà fait par le vérificateur cron)
        cursor.execute(
            "UPDATE airvs_grille_couleur SET dernier_lancement = NOW() WHERE id = %s",
            (grille_id,)
        )
        db.commit()
        cursor.close()
        db.close()
        logger(tache_id, f"  ✓ {len(titres)} titre(s) historisé(s)")
    except Exception as e:
        logger(tache_id, f"  ⚠ Erreur historisation: {e}")

    logger(tache_id, "=== TERMINÉ PROGRAMMATION AVANCÉE ===")


def executer_auto_check_sheets(tache_id, parametres):
    """Vérifie les Google Sheets configurés pour détecter de nouvelles entrées.
    Compare le nombre de lignes actuel vs dernier snapshot.
    Si des nouvelles lignes sont détectées → insère une notification.
    NE POUSSE RIEN vers AzuraCast — notification uniquement."""
    sheets_a_checker = parametres.get('sheets_a_checker', [])
    declenche_par = parametres.get('declenche_par', 'automatique')

    logger(tache_id, f"=== AUTO-CHECK GOOGLE SHEETS ({declenche_par}) ===")
    logger(tache_id, f"Sheets à vérifier : {', '.join(sheets_a_checker) if sheets_a_checker else 'aucun'}")

    if not sheets_a_checker:
        logger(tache_id, "⚠ Aucun sheet à vérifier. Fin.")
        return

    # Connexion Google Sheets
    try:
        from google.oauth2.service_account import Credentials
        creds = Credentials.from_service_account_file(CREDENTIALS_JSON, scopes=SHEETS_SCOPES)
        client = gspread.authorize(creds)
    except Exception as e:
        logger(tache_id, f"❌ Impossible de se connecter à Google Sheets : {e}")
        return

    db = pymysql.connect(**DB_CONFIG)
    cursor = db.cursor(pymysql.cursors.DictCursor)

    total_nouvelles = 0

    for alias in sheets_a_checker:
        try:
            # Résoudre l'alias
            sheets_id = resoudre_sheets_id(alias)
            logger(tache_id, f"\n── Sheet '{alias}' (ID: {sheets_id[:12]}…) ──")

            # Ouvrir le spreadsheet
            try:
                spreadsheet = client.open_by_key(sheets_id)
            except Exception as e:
                logger(tache_id, f"  ❌ Erreur ouverture sheet '{alias}' : {e}")
                continue

            # Lister les onglets (feuilles)
            worksheets = spreadsheet.worksheets()
            logger(tache_id, f"  {len(worksheets)} onglet(s) trouvé(s)")

            for ws in worksheets:
                try:
                    # Compter les lignes de données (exclure l'en-tête)
                    all_values = ws.get_all_values()
                    nb_lignes = max(0, len(all_values) - 1)  # -1 pour l'en-tête

                    # Dernier snapshot pour cet onglet
                    cursor.execute(
                        "SELECT nb_lignes FROM airvs_auto_check_snapshots "
                        "WHERE sheet_alias = %s AND onglet = %s",
                        (alias, ws.title)
                    )
                    snapshot = cursor.fetchone()
                    ancien_nb = snapshot['nb_lignes'] if snapshot else 0

                    if nb_lignes > ancien_nb:
                        diff = nb_lignes - ancien_nb
                        total_nouvelles += diff
                        logger(tache_id, f"  📊 '{ws.title}' : {nb_lignes} lignes ({diff} nouvelles)")

                        # Insérer une notification
                        message = f"{diff} nouvelle(s) ligne(s) sur l'onglet '{ws.title}' (total: {nb_lignes})"
                        cursor.execute(
                            "INSERT INTO airvs_notifications "
                            "(type_notification, sheet_alias, message, lu, date_creation) "
                            "VALUES ('nouvelles_lignes', %s, %s, 0, NOW())",
                            (alias, message)
                        )
                        db.commit()

                        # Mettre à jour le snapshot
                        if snapshot:
                            cursor.execute(
                                "UPDATE airvs_auto_check_snapshots SET nb_lignes = %s, derniere_verification = NOW() "
                                "WHERE sheet_alias = %s AND onglet = %s",
                                (nb_lignes, alias, ws.title)
                            )
                        else:
                            cursor.execute(
                                "INSERT INTO airvs_auto_check_snapshots "
                                "(sheet_alias, onglet, nb_lignes, derniere_verification) "
                                "VALUES (%s, %s, %s, NOW())",
                                (alias, ws.title, nb_lignes)
                            )
                        db.commit()
                    else:
                        logger(tache_id, f"  ✅ '{ws.title}' : {nb_lignes} lignes (inchangé)")

                except Exception as e:
                    logger(tache_id, f"  ⚠ Erreur onglet '{ws.title}' : {e}")
                    continue

        except Exception as e:
            logger(tache_id, f"❌ Erreur sheet '{alias}' : {e}")
            continue

    # Mettre à jour derniere_execution dans la config
    try:
        cursor.execute(
            "UPDATE airvs_auto_check_config SET derniere_execution = NOW(), "
            "prochaine_execution = NULL WHERE id = 1"
        )
        db.commit()
    except Exception:
        pass

    cursor.close()
    db.close()

    if total_nouvelles > 0:
        logger(tache_id, f"\n🔔 TOTAL : {total_nouvelles} nouvelle(s) entrée(s) détectée(s) sur tous les sheets")
    else:
        logger(tache_id, f"\n✅ Aucune nouvelle entrée détectée")


def _verifier_auto_check_sheets():
    """Vérifie périodiquement si un auto-check doit être déclenché.
    Lit airvs_auto_check_config, compare les horaires avec l'heure actuelle,
    et crée une tâche AUTO_CHECK_SHEETS si c'est l'heure."""
    try:
        db = pymysql.connect(**DB_CONFIG)
        cursor = db.cursor(pymysql.cursors.DictCursor)

        # Vérifier que la table existe
        cursor.execute(
            "SELECT table_name FROM information_schema.tables "
            "WHERE table_schema = DATABASE() AND table_name = 'airvs_auto_check_config'"
        )
        if not cursor.fetchone():
            cursor.close()
            db.close()
            return

        # Lire la config
        cursor.execute("SELECT * FROM airvs_auto_check_config LIMIT 1")
        cfg = cursor.fetchone()
        cursor.close()
        db.close()

        if not cfg or not cfg.get('actif'):
            return

        # Parser les horaires
        horaires = cfg.get('horaires', [])
        if isinstance(horaires, str):
            horaires = json.loads(horaires)

        if not horaires:
            return

        # Vérifier si on est dans un créneau de déclenchement (±2 min)
        now = datetime.now()
        heure_actuelle = now.strftime('%H:%M')

        doit_declencher = False
        for h in horaires:
            # Tolérance de 2 minutes
            try:
                h_minutes = int(h.split(':')[0]) * 60 + int(h.split(':')[1])
                now_minutes = now.hour * 60 + now.minute
                if abs(now_minutes - h_minutes) <= 2:
                    doit_declencher = True
                    break
            except (ValueError, IndexError):
                continue

        if not doit_declencher:
            return

        # Vérifier qu'on n'a pas déjà déclenché récemment (dans les 10 dernières minutes)
        derniere = cfg.get('derniere_execution')
        if derniere:
            if isinstance(derniere, str):
                derniere = datetime.strptime(derniere, '%Y-%m-%d %H:%M:%S')
            delta = (now - derniere).total_seconds()
            if delta < 600:  # 10 minutes
                return

        # Vérifier qu'il n'y a pas déjà une tâche AUTO_CHECK en attente
        db = pymysql.connect(**DB_CONFIG)
        cursor = db.cursor()
        cursor.execute(
            "SELECT COUNT(*) AS cnt FROM taches_planifiees "
            "WHERE type_action = 'AUTO_CHECK_SHEETS' AND statut IN ('en_attente', 'en_cours')"
        )
        row = cursor.fetchone()
        if row[0] > 0:
            cursor.close()
            db.close()
            return

        # Créer la tâche
        sheets_surveilles = cfg.get('sheets_surveilles', [])
        if isinstance(sheets_surveilles, str):
            sheets_surveilles = json.loads(sheets_surveilles)

        parametres = json.dumps({
            'sheets_a_checker': sheets_surveilles,
            'declenche_par': 'automatique',
        })
        cursor.execute(
            "INSERT INTO taches_planifiees (type_action, statut, parametres, date_creation) "
            "VALUES ('AUTO_CHECK_SHEETS', 'en_attente', %s, NOW())",
            (parametres,)
        )
        db.commit()
        cursor.close()
        db.close()
        print(f"[Auto-check] Tâche AUTO_CHECK_SHEETS créée automatiquement ({len(sheets_surveilles)} sheet(s))")

    except Exception as e:
        print(f"[Auto-check] Erreur vérification périodique : {e}")


def _verifier_auto_validations():
    """Vérifie périodiquement si une auto-validation Pool doit être déclenchée.
    Lit airvs_pool_auto_validation, compare les fréquences/horaires avec l'heure
    actuelle, et crée une tâche VALIDATION_POOL_SHEETS si c'est l'heure."""
    try:
        db = pymysql.connect(**DB_CONFIG)
        cursor = db.cursor(pymysql.cursors.DictCursor)

        # Vérifier que la table existe
        cursor.execute(
            "SELECT table_name FROM information_schema.tables "
            "WHERE table_schema = DATABASE() AND table_name = 'airvs_pool_auto_validation'"
        )
        if not cursor.fetchone():
            cursor.close()
            db.close()
            return

        # Lire toutes les auto-validations actives
        cursor.execute(
            "SELECT id, sheet_alias, onglet, frequence, heure, jour_semaine, "
            "       actif, derniere_execution "
            "FROM airvs_pool_auto_validation "
            "WHERE actif = 1"
        )
        rows = cursor.fetchall()
        cursor.close()
        db.close()

        if not rows:
            return

        now = datetime.now()
        heure_actuelle_str = now.strftime('%H:%M')  # ex: "22:00"
        jour_semaine_actuel = now.isoweekday()  # 1=Lun ... 7=Dim

        for av in rows:
            av_id = av['id']
            frequence = av['frequence']  # 'quotidienne' ou 'hebdo'
            heure_brute = av['heure']
            # pymysql retourne les colonnes TIME comme datetime.timedelta
            # Convertir en string "HH:MM"
            if isinstance(heure_brute, timedelta):
                total_sec = int(heure_brute.total_seconds())
                h = total_sec // 3600
                m = (total_sec % 3600) // 60
                heure_av = f"{h:02d}:{m:02d}"
            else:
                heure_av = str(heure_brute or '')[:5]  # "22:00" (enlever les secondes)
            jour_av = av['jour_semaine']  # 1-7 si hebdo, NULL si quotidienne
            derniere = av['derniere_execution']

            # Vérifier si on est dans le créneau de déclenchement (±2 min)
            doit_declencher = False

            if frequence == 'hebdo':
                if jour_av is not None and int(jour_av) != jour_semaine_actuel:
                    continue  # Pas le bon jour

            # Comparer l'heure (tolérance 2 min, comme _verifier_auto_check_sheets)
            try:
                av_minutes = int(heure_av.split(':')[0]) * 60 + int(heure_av.split(':')[1])
                now_minutes = now.hour * 60 + now.minute
                if abs(now_minutes - av_minutes) <= 2:
                    doit_declencher = True
            except (ValueError, IndexError):
                continue

            if not doit_declencher:
                continue

            # Vérifier qu'on n'a pas déjà déclenché récemment (dans les 10 dernières minutes)
            if derniere:
                if isinstance(derniere, str):
                    derniere = datetime.strptime(derniere, '%Y-%m-%d %H:%M:%S')
                delta = (now - derniere).total_seconds()
                if delta < 600:  # 10 minutes
                    continue

            # Vérifier qu'il n'y a pas déjà une tâche VALIDATION_POOL en attente
            # pour ce même sheet_alias + onglet
            db2 = pymysql.connect(**DB_CONFIG)
            cur2 = db2.cursor()
            cur2.execute(
                "SELECT COUNT(*) AS cnt FROM taches_planifiees "
                "WHERE type_action = 'VALIDATION_POOL_SHEETS' "
                "AND statut IN ('en_attente', 'en_cours') "
                "AND parametres LIKE %s",
                (f'%"sheet_alias": "{av["sheet_alias"]}"%',)
            )
            row = cur2.fetchone()
            if row[0] > 0:
                cur2.close()
                db2.close()
                continue  # Tâche déjà en attente pour ce sheet

            # Créer la tâche VALIDATION_POOL_SHEETS
            parametres = json.dumps({
                'sheets_id': av['sheet_alias'],
                'onglet': av['onglet'],
                'semaine_filter': '',
                'dry_run': False,
                'declenche_par': 'auto_validation',
                'auto_validation_id': av_id,
            })
            cur2.execute(
                "INSERT INTO taches_planifiees "
                "(type_action, statut, parametres, date_creation) "
                "VALUES ('VALIDATION_POOL_SHEETS', 'en_attente', %s, NOW())",
                (parametres,)
            )

            # Mettre à jour derniere_execution
            cur2.execute(
                "UPDATE airvs_pool_auto_validation "
                "SET derniere_execution = NOW() WHERE id = %s",
                (av_id,)
            )
            db2.commit()
            cur2.close()
            db2.close()
            print(f"[Auto-validation] Tâche VALIDATION_POOL_SHEETS créée pour "
                  f"sheet={av['sheet_alias']} onglet={av['onglet']} "
                  f"(auto_validation #{av_id})")

    except Exception as e:
        print(f"[Auto-validation] Erreur vérification périodique : {e}")


def executer_shazam_sync_sheet(tache_id, parametres):
    """Sync les reconnaissances Shazam vers l'onglet SHAZAM du Google Sheet.
    Le worker (Ubuntu) a internet, contrairement au dashboard Flask (Windows isolé)."""
    sheets_alias_ou_id = parametres.get('sheets_id', '')
    onglet = parametres.get('onglet', 'SHAZAM')

    logger(tache_id, f"☁ DÉBUT SYNC SHAZAM → Google Sheet (onglet: {onglet})")

    try:
        # 1) Lire les entrées Shazam depuis MariaDB
        db = pymysql.connect(**DB_CONFIG)
        cursor = db.cursor(pymysql.cursors.DictCursor)
        cursor.execute(
            "SELECT id, artiste, titre, date_reconnaissance "
            "FROM airvs_shazam ORDER BY date_reconnaissance DESC"
        )
        shazam_rows = cursor.fetchall()
        cursor.close()
        db.close()
        logger(tache_id, f"  → {len(shazam_rows)} entrée(s) Shazam lue(s) en base")

        if not shazam_rows:
            logger(tache_id, "⚠ Aucune entrée Shazam à synchroniser.")
            return

        # 2) Se connecter au Google Sheet
        sheets_id = resoudre_sheets_id(sheets_alias_ou_id)
        creds = Credentials.from_service_account_file(CREDENTIALS_JSON, scopes=SHEETS_SCOPES)
        client = gspread.authorize(creds)

        # 3) Écrire dans l'onglet SHAZAM
        try:
            feuille = client.open_by_key(sheets_id).worksheet(onglet)
        except gspread.exceptions.WorksheetNotFound:
            # Créer l'onglet s'il n'existe pas
            logger(tache_id, f"  → Onglet '{onglet}' introuvable, création...")
            spreadsheet = client.open_by_key(sheets_id)
            feuille = spreadsheet.add_worksheet(title=onglet, rows=len(shazam_rows) + 1, cols=4)

        # Préparer les données
        header = ["Artiste", "Titre", "Date Reconnaissance", "Statut"]
        rows_data = [header]
        for sr in shazam_rows:
            date_str = ''
            if sr.get('date_reconnaissance'):
                if hasattr(sr['date_reconnaissance'], 'strftime'):
                    date_str = sr['date_reconnaissance'].strftime('%d/%m/%Y %H:%M')
                else:
                    date_str = str(sr['date_reconnaissance'])
            rows_data.append([
                sr.get('artiste', ''),
                sr.get('titre', ''),
                date_str,
                'à vérifier'
            ])

        feuille.update(values=rows_data, range_name='A1')
        logger(tache_id, f"✅ {len(shazam_rows)} ligne(s) écrites dans onglet '{onglet}'")

    except Exception as e:
        logger(tache_id, f"❌ Erreur sync Shazam Sheet : {e}")
        raise


def _sync_azura_automatique():
    """Insère les tâches SYNC_AZURA_STATUS + SYNC_PLAYLISTS_CACHE si :
      - on est dans la plage horaire configurée (GF7 : config.json 'automation',
        fallback 8h-20h — timezone Europe/Paris)
      - aucune tâche du même type n'est déjà en attente/en_cours
      - la dernière exécution auto remonte à plus de l'intervalle configuré
        (GF7 : sync_azura_intervalle_min, fallback 60 min)."""
    try:
        from datetime import datetime as dt
        # Heure actuelle en Europe/Paris
        try:
            import tzlocal
            tz = tzlocal.get_localzone()
            now_local = dt.now(tz)
        except ImportError:
            now_local = dt.now()  # Fallback sans timezone

        cfg_auto = _lire_config_automation()
        heure = now_local.hour
        if heure < cfg_auto['sync_azura_heure_debut'] or heure >= cfg_auto['sync_azura_heure_fin']:
            return  # Hors plage horaire (GF7)

        db = pymysql.connect(**DB_CONFIG)
        cursor = db.cursor(pymysql.cursors.DictCursor)

        # Vérifier qu'aucune sync n'est déjà en attente/en_cours
        cursor.execute(
            "SELECT id, type_action FROM taches_planifiees "
            "WHERE type_action IN ('SYNC_AZURA_STATUS', 'SYNC_PLAYLISTS_CACHE') "
            "AND statut IN ('en_attente', 'en_cours') "
            "LIMIT 1"
        )
        en_cours = cursor.fetchone()
        if en_cours:
            cursor.close()
            db.close()
            return  # Tâche déjà en file

        # Vérifier la dernière exécution auto (via un marqueur dans les paramètres)
        cursor.execute(
            "SELECT date_creation FROM taches_planifiees "
            "WHERE type_action = 'SYNC_AZURA_STATUS' "
            "AND parametres LIKE '%auto_scheduled%' "
            "ORDER BY id DESC LIMIT 1"
        )
        derniere = cursor.fetchone()
        if derniere and derniere['date_creation']:
            # Si la dernière date est plus récente que l'intervalle configuré
            # (GF7 : sync_azura_intervalle_min), ne pas relancer
            from datetime import timedelta
            intervalle_sec = max(1, int(cfg_auto['sync_azura_intervalle_min'])) * 60
            if dt.now() - derniere['date_creation'] < timedelta(seconds=intervalle_sec):
                cursor.close()
                db.close()
                return

        # Résoudre les stations
        try:
            station_ids = [s['id'] for s in lister_stations_config()]
        except Exception:
            station_ids = []

        if not station_ids:
            cursor.close()
            db.close()
            return

        # Insérer SYNC_AZURA_STATUS
        params_status = json.dumps({
            'station_ids': station_ids,
            'badge_global': True,
            'auto_scheduled': True
        })
        cursor.execute(
            "INSERT INTO taches_planifiees (type_action, statut, parametres, date_creation) "
            "VALUES ('SYNC_AZURA_STATUS', 'en_attente', %s, NOW())",
            (params_status,)
        )
        task_status_id = cursor.lastrowid

        # Insérer SYNC_PLAYLISTS_CACHE
        params_cache = json.dumps({
            'station_ids': station_ids,
            'auto_scheduled': True
        })
        cursor.execute(
            "INSERT INTO taches_planifiees (type_action, statut, parametres, date_creation) "
            "VALUES ('SYNC_PLAYLISTS_CACHE', 'en_attente', %s, NOW())",
            (params_cache,)
        )
        task_cache_id = cursor.lastrowid

        db.commit()
        cursor.close()
        db.close()
        print(f"[SYNC AUTO] Tâches planifiées : SYNC_AZURA_STATUS #{task_status_id} + "
              f"SYNC_PLAYLISTS_CACHE #{task_cache_id} (stations {station_ids})")

    except Exception as e:
        print(f"[SYNC AUTO] Erreur : {e}")


# ── Lot 21.4-a — cron auto-purge RETIRED (cadrage validé 24/11) ──
INTERVALLE_VERIF_AUTO_PURGE = 3600  # vérification horaire (même plage 8h-20h)


def _auto_purge_automatique():
    """Lot 21.4-a : insère une tâche AUTO_PURGE_RETIRED (1x/jour) si :
      - rotation.auto_purge_actif = true dans config.json (défaut False —
        débrayé tant que non activé par l'exploitant) ;
      - on est dans la plage horaire sync_azura (8h-20h, GF7, Europe/Paris) ;
      - aucune AUTO_PURGE_RETIRED en attente/en_cours (garde de file) ;
      - aucune AUTO_PURGE_RETIRED déjà terminée aujourd'hui (1x/jour).
    Le mode observation/execution est relu par le MOTEUR à l'exécution
    (config.json lu par run) : modifier le config.json débraye au run
    suivant, sans redémarrage du worker."""
    try:
        cfg_rot = lire_config_rotation()['rotation']
        if not bool(cfg_rot.get('auto_purge_actif')):
            return  # débrayé (défaut — cadrage : activation progressive)
        from datetime import datetime as dt
        try:
            import tzlocal
            tz = tzlocal.get_localzone()
            now_local = dt.now(tz)
        except ImportError:
            now_local = dt.now()  # Fallback sans timezone
        cfg_auto = _lire_config_automation()
        heure = now_local.hour
        if heure < cfg_auto['sync_azura_heure_debut'] or heure >= cfg_auto['sync_azura_heure_fin']:
            return  # Hors plage horaire (GF7)

        db = pymysql.connect(**DB_CONFIG)
        cursor = db.cursor(pymysql.cursors.DictCursor)
        # Garde de file anti-doublon
        cursor.execute(
            "SELECT id FROM taches_planifiees "
            "WHERE type_action = 'AUTO_PURGE_RETIRED' "
            "AND statut IN ('en_attente', 'en_cours') LIMIT 1"
        )
        if cursor.fetchone():
            cursor.close()
            db.close()
            return  # Tâche déjà en file
        # Garde journalière : 1 seule exécution par jour
        cursor.execute(
            "SELECT id FROM taches_planifiees "
            "WHERE type_action = 'AUTO_PURGE_RETIRED' AND statut = 'termine' "
            "AND DATE(date_fin) = CURDATE() LIMIT 1"
        )
        if cursor.fetchone():
            cursor.close()
            db.close()
            return  # Déjà passée aujourd'hui
        cursor.execute(
            "INSERT INTO taches_planifiees "
            "(type_action, statut, parametres, date_creation) "
            "VALUES ('AUTO_PURGE_RETIRED', 'en_attente', %s, NOW())",
            (json.dumps({'auto_scheduled': True, 'trigger_source': 'cron:quotidien'}),)
        )
        task_purge_id = cursor.lastrowid
        db.commit()
        cursor.close()
        db.close()
        print(f"[AUTO PURGE] Tâche AUTO_PURGE_RETIRED #{task_purge_id} planifiée "
              f"(mode relu à l'exécution : observation/execution)")
    except Exception as e:
        print(f"[AUTO PURGE] Erreur : {e}")


# ── T2 2026.11.22-A — cron quotidien SYNCHRO_DIFFUSION (D4-a) ──
INTERVALLE_VERIF_SYNCHRO_DIFFUSION = 300  # vérification toutes les 5 min


def _verifier_synchro_diffusion():
    """T2 — D4-a bis : insère une tâche SYNCHRO_DIFFUSION une fois par jour,
    au premier passage à partir de l'heure configurée (config.json automation :
      synchro_diffusion_actif  : False par défaut — activé APRÈS validation
                                 du 1er run manuel par l'exploitant ;
      synchro_diffusion_heure  : heure locale à partir de laquelle le cycle
                                 peut s'exécuter, défaut 4).
    Machines studio éteintes la nuit, allumage à heure variable : si le
    worker démarre après l'heure configurée, le cycle part au premier
    passage suivant (rattrapage au démarrage, sous 5 minutes) — plus de
    fenêtre horaire stricte à rater. Une seule tâche auto par jour ; les
    manuelles ne comptent pas (filtre sur trigger_source cron:quotidien)."""
    try:
        from datetime import datetime as _dt2
        cfg_auto = _lire_config_automation()
        if not cfg_auto.get('synchro_diffusion_actif'):
            return
        try:
            import tzlocal
            now_local = _dt2.now(tzlocal.get_localzone())
        except ImportError:
            now_local = _dt2.now()
        # D4-a bis : « >= » et non « == » — si le worker démarre après
        # l'heure planifiée, le cycle part au premier passage (rattrapage).
        if now_local.hour < int(cfg_auto.get('synchro_diffusion_heure', 4)):
            return

        db = pymysql.connect(**DB_CONFIG)
        cursor = db.cursor(pymysql.cursors.DictCursor)

        # Une seule tâche en file à la fois
        cursor.execute(
            "SELECT id FROM taches_planifiees "
            "WHERE type_action = 'SYNCHRO_DIFFUSION' "
            "AND statut IN ('en_attente', 'en_cours') LIMIT 1")
        if cursor.fetchone():
            cursor.close()
            db.close()
            return

        # Une seule exécution AUTO par jour (les manuelles ne comptent pas)
        cursor.execute(
            "SELECT date_creation FROM taches_planifiees "
            "WHERE type_action = 'SYNCHRO_DIFFUSION' "
            "AND parametres LIKE '%cron:quotidien%' "
            "AND date_creation >= CURDATE() "
            "ORDER BY id DESC LIMIT 1")
        if cursor.fetchone():
            cursor.close()
            db.close()
            return

        params = json.dumps({
            'auto_scheduled': True,
            'trigger_source': 'cron:quotidien',
        })
        cursor.execute(
            "INSERT INTO taches_planifiees (type_action, statut, parametres, date_creation) "
            "VALUES ('SYNCHRO_DIFFUSION', 'en_attente', %s, NOW())",
            (params,))
        task_id = cursor.lastrowid
        db.commit()
        cursor.close()
        db.close()
        print(f"[SYNCHRO AUTO] Tâche SYNCHRO_DIFFUSION #{task_id} planifiée "
              f"(cycle quotidien, à partir de {cfg_auto.get('synchro_diffusion_heure')}h)")
    except Exception as e:
        print(f"[SYNCHRO AUTO] Erreur : {e}")


# ============================================================
# Sync VPS OVH 1 — Soumissions programmeurs + Shazam externe
# ============================================================

def _passe_from_methode(methode):
    """Extrait le numéro de passe (1-8) depuis la chaîne methode du matching."""
    if not methode:
        return None
    m = methode.lower()
    if m.startswith('strict'):
        return 1
    if m.startswith('principal'):
        return 2
    if m.startswith('nu'):
        return 3
    if m.startswith('normalis'):
        return 4
    if m.startswith('mots-cles'):
        return 5
    if 'invers' in m:
        if 'strict' in m:
            return 6
        if 'principal' in m:
            return 7
        return 8
    return None


def _vps_get(path, timeout=15):
    """Requête GET authentifiée vers l'API VPS."""
    if not VPS_SYNC_TOKEN:
        return None
    try:
        r = requests.get(
            f"{VPS_SYNC_URL}{path}",
            headers={"X-API-Token": VPS_SYNC_TOKEN},
            timeout=timeout
        )
        if r.status_code == 200:
            return r.json()
        print(f"[VPS SYNC] GET {path} → {r.status_code}: {r.text[:200]}")
        return None
    except Exception as e:
        print(f"[VPS SYNC] Erreur GET {path}: {e}")
        return None


def _vps_post(path, payload, timeout=15):
    """Requête POST authentifiée vers l'API VPS."""
    if not VPS_SYNC_TOKEN:
        return None
    try:
        r = requests.post(
            f"{VPS_SYNC_URL}{path}",
            json=payload,
            headers={"X-API-Token": VPS_SYNC_TOKEN},
            timeout=timeout
        )
        if r.status_code == 200:
            return r.json()
        print(f"[VPS SYNC] POST {path} → {r.status_code}: {r.text[:200]}")
        return None
    except Exception as e:
        print(f"[VPS SYNC] Erreur POST {path}: {e}")
        return None


def executer_sync_vps_soumissions(tache_id, parametres):
    """Tâche planifiable : pull les soumissions du VPS, match, insert dans airvs_animateurs."""
    logger(tache_id, "[VPS SYNC] Début sync soumissions animateurs")

    if not VPS_SYNC_TOKEN:
        logger(tache_id, "[VPS SYNC] ERREUR : VPS_SYNC_TOKEN non configuré")
        return

    # 1) Pull
    data = _vps_get("/api/sync/pull")
    if data is None:
        logger(tache_id, "[VPS SYNC] Erreur lors du pull des soumissions")
        return

    soumissions = data.get("soumissions", [])
    if not soumissions:
        logger(tache_id, "[VPS SYNC] Aucune soumission en attente")
        return

    logger(tache_id, f"[VPS SYNC] {len(soumissions)} soumission(s) récupérée(s)")

    # 2) Traitement : match + insert dans airvs_animateurs
    db = pymysql.connect(**DB_CONFIG)
    cursor = db.cursor(pymysql.cursors.DictCursor)

    # S'assurer que la table airvs_animateurs existe
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS airvs_animateurs (
            id              INT AUTO_INCREMENT PRIMARY KEY,
            vps_id          INT          DEFAULT NULL,
            artiste         VARCHAR(255) NOT NULL,
            titre           VARCHAR(255) NOT NULL,
            genre           VARCHAR(50)  DEFAULT NULL,
            source          VARCHAR(50)  NOT NULL,
            commentaire     TEXT         DEFAULT NULL,
            video_url       VARCHAR(500) DEFAULT NULL,
            animateur       VARCHAR(100) DEFAULT NULL,
            match_song_id   INT          DEFAULT NULL,
            match_passe     TINYINT      DEFAULT NULL,
            statut_vps      ENUM('pending','synced') DEFAULT 'synced',
            date_soumission DATETIME     DEFAULT NULL,
            date_sync       DATETIME     DEFAULT CURRENT_TIMESTAMP,
            UNIQUE INDEX uq_vps_id (vps_id),
            INDEX idx_animateur (animateur),
            INDEX idx_source (source),
            INDEX idx_date (date_soumission)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
    """)
    db.commit()

    ids_synced = []
    nb_match = 0
    nb_no_match = 0

    for s in soumissions:
        artiste = s["artiste"].strip()
        titre = s["titre"].strip()
        vps_id = s["id"]
        animateur = (s.get("animateur") or "").strip() or None
        source_vps = (s.get("source") or "").strip() or "Autre"
        genre_vps = (s.get("genre") or "").strip() or None
        commentaire_vps = (s.get("commentaire") or "").strip() or None
        video_url_vps = (s.get("video_url") or "").strip() or None
        date_soumission_vps = s.get("date_soumission") or None
        statut_vps = (s.get("statut") or "synced").strip()

        if not artiste or not titre:
            ids_synced.append(vps_id)
            continue

        # Dédup dans airvs_animateurs : si vps_id existe → UPDATE champs mutables (commentaire, genre, etc.)
        cursor.execute(
            "SELECT id, commentaire, genre, video_url, animateur, source "
            "FROM airvs_animateurs WHERE vps_id = %s LIMIT 1",
            (vps_id,)
        )
        existing_row = cursor.fetchone()
        if existing_row:
            # L'enregistrement existe déjà : on met à jour les champs mutables si au moins un a changé
            _changed = False
            _updates = []
            _params = []
            if commentaire_vps and commentaire_vps != (existing_row['commentaire'] or ''):
                _updates.append("commentaire = %s"); _params.append(commentaire_vps); _changed = True
            if genre_vps and genre_vps != (existing_row['genre'] or ''):
                _updates.append("genre = %s"); _params.append(genre_vps); _changed = True
            if video_url_vps and video_url_vps != (existing_row['video_url'] or ''):
                _updates.append("video_url = %s"); _params.append(video_url_vps); _changed = True
            if animateur and animateur != (existing_row['animateur'] or ''):
                _updates.append("animateur = %s"); _params.append(animateur); _changed = True
            if source_vps and source_vps != (existing_row['source'] or ''):
                _updates.append("source = %s"); _params.append(source_vps); _changed = True
            if date_soumission_vps:
                _updates.append("date_soumission = %s"); _params.append(date_soumission_vps); _changed = True
            if _changed and _updates:
                _params.append(vps_id)
                cursor.execute(
                    "UPDATE airvs_animateurs SET " + ", ".join(_updates) + " WHERE vps_id = %s",
                    tuple(_params)
                )
                db.commit()
                logger(tache_id, f"  ↻ {artiste} - {titre} (vps_id #{vps_id} mis à jour : {', '.join(_updates)})")
            else:
                logger(tache_id, f"  ~ {artiste} - {titre} (vps_id #{vps_id} déjà dans airvs_animateurs, inchangé)")
            ids_synced.append(vps_id)
            continue
        cursor.execute(
            "SELECT id FROM airvs_animateurs "
            "WHERE LOWER(artiste) = LOWER(%s) AND LOWER(titre) = LOWER(%s) "
            "AND date_sync > NOW() - INTERVAL 24 HOUR LIMIT 1",
            (artiste, titre)
        )
        if cursor.fetchone():
            logger(tache_id, f"  ~ {artiste} - {titre} (doublon 24h dans airvs_animateurs)")
            ids_synced.append(vps_id)
            continue

        # Match 5 passes contre radiodb.songs
        match_result, match_methode = _match_titre_songs(cursor, artiste, titre)

        if match_result:
            nb_match += 1
            methode = match_methode or "?"
            song_id = match_result["ID"]
            logger(tache_id, f"  ✓ {artiste} - {titre} → song #{song_id} ({methode})")
        else:
            nb_no_match += 1
            logger(tache_id, f"  ✗ {artiste} - {titre} (aucun match)")
            try:
                cursor.execute(
                    "INSERT IGNORE INTO airvs_manquants "
                    "(artiste, titre, source, animateur, origine) "
                    "VALUES (%s, %s, 'animateurs', %s, %s)",
                    (_normaliser_manquant(artiste), _normaliser_manquant(titre), animateur, source_vps)
                )
                if cursor.rowcount > 0:
                    logger(tache_id, f"    → manquant ajouté (animateurs)")
            except Exception as _manq_e:
                logger(tache_id, f"    → persistance manquant échouée : {_manq_e}")

        # Insert dans airvs_animateurs (match ou pas — le dashboard l'affiche)
        cursor.execute(
            "INSERT INTO airvs_animateurs "
            "(vps_id, artiste, titre, genre, source, commentaire, video_url, animateur, "
            " match_song_id, match_passe, statut_vps, date_soumission) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
            (vps_id, artiste, titre, genre_vps, source_vps, commentaire_vps, video_url_vps,
             animateur,
             match_result["ID"] if match_result else None,
             _passe_from_methode(match_methode) if match_result else None,
             statut_vps, date_soumission_vps)
        )
        db.commit()
        ids_synced.append(vps_id)

    cursor.close()
    db.close()

    # 3) ACK
    if ids_synced:
        ack_data = _vps_post("/api/sync/ack", {"ids": ids_synced})
        nb_acked = ack_data["acknowledged"] if ack_data else 0
        logger(tache_id, f"[VPS SYNC] {nb_acked} soumission(s) ackée(s) sur le VPS")

    logger(tache_id,
        f"[VPS SYNC] Terminé : {len(soumissions)} pullées, "
        f"{nb_match} match, {nb_no_match} sans match")


def executer_sync_vps_shazam_externe(tache_id, parametres):
    """Tâche planifiable : pull les shazam_external du VPS, insert dans airvs_shazam."""
    logger(tache_id, "[VPS SYNC] Début sync shazam externe")

    if not VPS_SYNC_TOKEN:
        logger(tache_id, "[VPS SYNC] ERREUR : VPS_SYNC_TOKEN non configuré")
        return

    # 1) Pull
    data = _vps_get("/api/shazam/external/pull")
    if data is None:
        logger(tache_id, "[VPS SYNC] Erreur lors du pull shazam_external")
        return

    entries = data.get("entries", [])
    if not entries:
        logger(tache_id, "[VPS SYNC] Aucun shazam_external en attente")
        return

    logger(tache_id, f"[VPS SYNC] {len(entries)} shazam_external récupérée(s)")

    # 2) Insert dans airvs_shazam
    db = pymysql.connect(**DB_CONFIG)
    cursor = db.cursor(pymysql.cursors.DictCursor)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS airvs_shazam (
            id INT AUTO_INCREMENT PRIMARY KEY,
            artiste VARCHAR(255) NOT NULL,
            titre VARCHAR(255) NOT NULL,
            date_reconnaissance DATETIME DEFAULT CURRENT_TIMESTAMP,
            date_import DATETIME DEFAULT CURRENT_TIMESTAMP,
            source VARCHAR(50) DEFAULT 'macrodroid',
            animateur VARCHAR(100) DEFAULT NULL,
            INDEX idx_artiste_titre (artiste, titre),
            INDEX idx_date (date_reconnaissance),
            INDEX idx_animateur (animateur)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
    """)
    # Migration : ajouter la colonne animateur si absente
    try:
        cursor.execute("SHOW COLUMNS FROM airvs_shazam LIKE 'animateur'")
        if not cursor.fetchone():
            cursor.execute("ALTER TABLE airvs_shazam ADD COLUMN animateur VARCHAR(100) DEFAULT NULL AFTER source")
            cursor.execute("CREATE INDEX idx_animateur ON airvs_shazam (animateur)")
            db.commit()
            logger.info("[Shazam ext] Migration : colonne animateur ajoutée")
    except Exception as e:
        logger.debug(f"[Shazam ext] Migration animateur (ignorée si déjà faite) : {e}")
    db.commit()

    ids_synced = []
    nb_inserted = 0
    nb_dup = 0

    for e in entries:
        artiste = e["artiste"].strip()
        titre = e["titre"].strip()
        vps_id = e["id"]
        animateur = (e.get("animateur") or "").strip() or None

        if not artiste or not titre:
            ids_synced.append(vps_id)
            continue

        # Dédup 24h
        cursor.execute(
            "SELECT id FROM airvs_shazam "
            "WHERE LOWER(artiste) = LOWER(%s) AND LOWER(titre) = LOWER(%s) "
            "AND date_import > NOW() - INTERVAL 24 HOUR LIMIT 1",
            (artiste, titre)
        )
        existant = cursor.fetchone()
        if existant:
            nb_dup += 1
            ids_synced.append(vps_id)
            continue



        # Match 5 passes contre radiodb.songs (B1.2)
        try:
            _shz_match, _shz_methode = _match_titre_songs(cursor, artiste, titre)
            if _shz_match:
                logger(tache_id, f"  ✓ {artiste} - {titre} → song #{_shz_match['ID']} ({_shz_methode})")
            else:
                logger(tache_id, f"  ✗ {artiste} - {titre} (aucun match)")
                try:
                    cursor.execute(
                        "INSERT IGNORE INTO airvs_manquants "
                        "(artiste, titre, source, animateur, origine) "
                        "VALUES (%s, %s, 'shazam', %s, 'shazam_externe')",
                        (_normaliser_manquant(artiste), _normaliser_manquant(titre), animateur)
                    )
                    if cursor.rowcount > 0:
                        logger(tache_id, f"    → manquant ajouté (shazam)")
                except Exception as _manq_shz_e:
                    logger(tache_id, f"    → persistance manquant échouée : {_manq_shz_e}")
        except Exception as _shz_match_e:
            logger(tache_id, f"  ⚠ match échoué pour {artiste} - {titre} : {_shz_match_e}")

        cursor.execute(
            "INSERT INTO airvs_shazam (artiste, titre, source, animateur) VALUES (%s, %s, %s, %s)",
            (artiste, titre, "shazam_externe", animateur)
        )
        db.commit()
        nb_inserted += 1
        ids_synced.append(vps_id)
        logger(tache_id, f"  + {artiste} - {titre}")

    cursor.close()
    db.close()

    # 3) ACK
    if ids_synced:
        ack_data = _vps_post("/api/shazam/external/ack", {"ids": ids_synced})
        nb_acked = ack_data["acknowledged"] if ack_data else 0
        logger(tache_id, f"[VPS SYNC] {nb_acked} shazam_external acké(s) sur le VPS")

    logger(tache_id,
        f"[VPS SYNC] Terminé : {len(entries)} pullées, "
        f"{nb_inserted} insérées, {nb_dup} doublons")


def _sync_vps_automatique():
    """Insère les tâches SYNC_VPS_SOUMISSIONS + SYNC_VPS_SHAZAM_EXT si :
      - aucune tâche du même type n'est déjà en attente/en_cours.
    """
    try:
        if not VPS_SYNC_TOKEN:
            return  # Token non configuré

        db = pymysql.connect(**DB_CONFIG)
        cursor = db.cursor(pymysql.cursors.DictCursor)

        for action in ("SYNC_VPS_SOUMISSIONS", "SYNC_VPS_SHAZAM_EXT"):
            cursor.execute(
                "SELECT id FROM taches_planifiees "
                "WHERE type_action = %s AND statut IN ('en_attente', 'en_cours') "
                "LIMIT 1",
                (action,)
            )
            if cursor.fetchone():
                continue  # Déjà en file

            cursor.execute(
                "INSERT INTO taches_planifiees (type_action, statut, parametres, date_creation) "
                "VALUES (%s, 'en_attente', %s, NOW())",
                (action, json.dumps({"auto_scheduled": True}))
            )
            task_id = cursor.lastrowid
            db.commit()
            print(f"[VPS SYNC AUTO] Tâche {action} #{task_id} planifiée")

        cursor.close()
        db.close()
    except Exception as e:
        print(f"[VPS SYNC AUTO] Erreur : {e}")


# ═══════════════════════════════════════════════════════════════════════
# ═══ Phase 20.1 : Cache nowplaying AzuraCast (topbar dashboard) ═══════
# Le worker fetch /api/nowplaying/{station_id} toutes les 10s et UPSERT le
# JSON dans airvs_nowplaying_cache. Le dashboard Flask (sans internet) lit
# cette table via /api/nowplaying/<station_id> (<10ms, pas d'appel réseau).
# ═══════════════════════════════════════════════════════════════════════

def _lister_stations_pour_nowplaying():
    """Retourne la liste des IDs de stations AzuraCast à surveiller pour le
    cache nowplaying. Lit config.json (azuracast.stations), fallback [6, 7].
    """
    try:
        azura = _charger_azura_config_worker()
        stations = azura.get("stations") if isinstance(azura, dict) else None
        if isinstance(stations, list) and stations:
            ids = []
            for s in stations:
                if isinstance(s, dict) and "id" in s:
                    try:
                        ids.append(int(s["id"]))
                    except (TypeError, ValueError):
                        continue
            if ids:
                return ids
    except Exception as e:
        print(f"[NOWPLAYING] Erreur lecture stations config : {e}")
    return [6, 7]  # Fallback historique


def _assurer_schema_nowplaying_cache():
    """Crée la table airvs_nowplaying_cache si elle n'existe pas (idempotent).

    Schema :
      station_id  INT PRIMARY KEY
      data        JSON NOT NULL  (payload complet /api/nowplaying)
      fetched_at  DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
    """
    try:
        db = pymysql.connect(**DB_CONFIG)
        cursor = db.cursor()
        cursor.execute(
            "CREATE TABLE IF NOT EXISTS airvs_nowplaying_cache ("
            "  station_id INT PRIMARY KEY,"
            "  data JSON NOT NULL,"
            "  fetched_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP "
            "    ON UPDATE CURRENT_TIMESTAMP"
            ") ENGINE=InnoDB DEFAULT CHARSET=utf8mb4"
        )
        db.commit()
        cursor.close()
        db.close()
        print("  ✓ Table airvs_nowplaying_cache créée/vérifiée")
    except Exception as e:
        print(f"  ⚠ Impossible de créer la table airvs_nowplaying_cache : {e}")


def _fetch_nowplaying_cache(station_ids):
    """Fetch /api/nowplaying/{station_id} pour chaque station et UPSERT dans
    airvs_nowplaying_cache.

    Args:
        station_ids: liste d'IDs de stations AzuraCast (ex: [6, 7])

    Notes:
        - URL: {base_url}/api/nowplaying/{station_id}
          (base_url depuis config.json, SANS /api ; on l'ajoute)
        - Header Authorization: Bearer {api_key}
        - Réutilise _bulk_get_azura_config() pour résoudre (base_url_api, api_key)
        - Une station en erreur n'interrompt pas les autres
        - Logge en console le nb de stations mises à jour
    """
    if not station_ids:
        return
    try:
        base_url, api_key = _bulk_get_azura_config()
    except Exception as e:
        print(f"[NOWPLAYING] Erreur config AzuraCast : {e}")
        return
    if not base_url or not api_key:
        print("[NOWPLAYING] base_url/api_key vides — cache ignoré")
        return

    headers = {
        'Authorization': f'Bearer {api_key}',
        'X-API-Key': api_key,  # fallback pour certains endpoints
        'Accept': 'application/json',
    }

    nb_ok = 0
    nb_err = 0
    for sid in station_ids:
        url = f"{base_url}/nowplaying/{int(sid)}"
        try:
            resp = requests.get(url, headers=headers, timeout=8)
            if resp.status_code != 200:
                nb_err += 1
                if resp.status_code != 404:  # 404 = station inexistante, silencieux
                    print(f"[NOWPLAYING] station {sid} -> HTTP {resp.status_code}")
                continue
            payload = resp.json()
            if not isinstance(payload, dict):
                nb_err += 1
                continue
            # UPSERT dans la table cache
            try:
                db = pymysql.connect(**DB_CONFIG)
                cursor = db.cursor()
                cursor.execute(
                    "INSERT INTO airvs_nowplaying_cache (station_id, data, fetched_at) "
                    "VALUES (%s, %s, NOW()) "
                    "ON DUPLICATE KEY UPDATE data = VALUES(data), fetched_at = NOW()",
                    (int(sid), json.dumps(payload))
                )
                db.commit()
                cursor.close()
                db.close()
                nb_ok += 1
            except Exception as dbe:
                nb_err += 1
                print(f"[NOWPLAYING] station {sid} DB error : {dbe}")
        except requests.RequestException as re:
            nb_err += 1
            # Erreurs réseau courantes (timeout, DNS) : silencieuses pour éviter
            # de spammer la console si AzuraCast est temporairement injoignable.
            print(f"[NOWPLAYING] station {sid} réseau : {re}")
        except Exception as e:
            nb_err += 1
            print(f"[NOWPLAYING] station {sid} erreur : {e}")

    if nb_ok or nb_err:
        print(f"[NOWPLAYING] {nb_ok} station(s) mises à jour, {nb_err} erreur(s)")


# ═══════════════════════════════════════════════════════════════════════
# ═══ Lot 2026.12.22-A : Onglet Séquences — grille Liquidsoap en cache ═══
# Le worker télécharge l'export Liquidsoap de la station sur le serveur
# dédié OVH (GET /api/station/{id}/liquidsoap-config/export — export
# %include aplatis, mots de passe masqués ; LECTURE PURE, aucun paramètre
# AzuraCast modifié, gel créneaux/séquences/jingles respecté par
# construction), exécute airvs_worker/generateur_grille_sequences.py
# (livré le 22/12, stdlib seule, importé tel quel) et UPSERT le HTML +
# JSON + meta dans airvs_sequences_cache. Le dashboard .39 (isolé
# d'internet) sert la grille depuis cette table via
# /api/sequences/grille (même philosophie que le cache nowplaying).
# ═══════════════════════════════════════════════════════════════════════

INTERVALLE_VERIF_SEQUENCES = 3600  # contrôle horaire (garde 1x/jour dans la fonction)

SEQUENCES_GENERATEUR = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), 'generateur_grille_sequences.py')

_sequences_config_cache = {'ts': 0.0, 'data': None}


def lire_config_sequences(force=False):
    """Lot 2026.12.22-A — lit la section 'sequences' de config.json (worker) :
      - station_id       : station dont on exporte la config Liquidsoap (défaut 7)
      - auto_regen_actif : contrôle auto 1x/jour (défaut True — décision
                           exploitant du 22/12 ; le bouton reste le canal principal)
    Cache 5 min (modèle _lire_config_automation)."""
    now_ts = time.time()
    if (not force and _sequences_config_cache['data'] is not None
            and now_ts - _sequences_config_cache['ts'] < 300):
        return _sequences_config_cache['data']
    eff = {'station_id': 7, 'auto_regen_actif': True}
    try:
        if os.path.exists(CONFIG_JSON):
            with open(CONFIG_JSON, 'r', encoding='utf-8') as f:
                cfg = json.load(f)
            seq = cfg.get('sequences') if isinstance(cfg, dict) else None
            if isinstance(seq, dict):
                sid = seq.get('station_id')
                if isinstance(sid, int) and sid > 0:
                    eff['station_id'] = sid
                ara = seq.get('auto_regen_actif')
                if isinstance(ara, (bool, int)):
                    eff['auto_regen_actif'] = bool(ara)
    except (json.JSONDecodeError, OSError) as e:
        print(f"[SEQUENCES] Erreur lecture config : {e}")
    _sequences_config_cache['data'] = eff
    _sequences_config_cache['ts'] = now_ts
    return eff


def _assurer_schema_sequences_cache():
    """Crée la table airvs_sequences_cache si elle n'existe pas (idempotent).

    Schéma (1 ligne par station) :
      station_id     SMALLINT PRIMARY KEY
      source_md5     CHAR(32)  NOT NULL  (md5 de l'export .liq source)
      source_taille  INT       NOT NULL
      date_export    DATETIME  NULL      (en-tête « # Exported » du .liq,
                                           normalisé UTC « YYYY-MM-DD HH:MM:SS »
                                           — cf. _iso_vers_datetime_mysql)
      html           MEDIUMTEXT NOT NULL  (grille autonome — ~200 Ko)
      data_json      MEDIUMTEXT NULL      (données brutes --json : prépare
                                           l'option B de rendu natif sans
                                           migration future — décision 22/12)
      meta           JSON      NOT NULL   (nb_triggers, totaux, version gérée…)
      maj_le         DATETIME  NOT NULL
    """
    try:
        db = pymysql.connect(**DB_CONFIG)
        cursor = db.cursor()
        cursor.execute(
            "CREATE TABLE IF NOT EXISTS airvs_sequences_cache ("
            "  station_id     SMALLINT PRIMARY KEY,"
            "  source_md5     CHAR(32)  NOT NULL,"
            "  source_taille  INT       NOT NULL,"
            "  date_export    DATETIME  NULL,"
            "  html           MEDIUMTEXT NOT NULL,"
            "  data_json      MEDIUMTEXT NULL,"
            "  meta           JSON      NOT NULL,"
            "  maj_le         DATETIME  NOT NULL"
            ") ENGINE=InnoDB DEFAULT CHARSET=utf8mb4"
        )
        db.commit()
        cursor.close()
        db.close()
        print("  ✓ Table airvs_sequences_cache créée/vérifiée")
    except Exception as e:
        print(f"  ⚠ Impossible de créer la table airvs_sequences_cache : {e}")


def _fetch_liquidsoap_export(station_id):
    """GET /api/station/{id}/liquidsoap-config/export sur le serveur dédié
    OVH (Bearer + X-API-Key — modèle _fetch_nowplaying_cache). Retourne le
    texte de l'export (%include aplatis, mots de passe masqués). Lecture
    pure — aucun POST/PUT, gel respecté par construction."""
    base_url, api_key = _bulk_get_azura_config()
    if not base_url or not api_key:
        raise RuntimeError("base_url/api_key AzuraCast vides (config.json §azuracast)")
    url = f"{base_url}/station/{int(station_id)}/liquidsoap-config/export"
    headers = {
        'Authorization': f'Bearer {api_key}',
        'X-API-Key': api_key,  # fallback pour certains endpoints
        'Accept': 'text/plain',
    }
    resp = requests.get(url, headers=headers, timeout=30)
    if resp.status_code != 200:
        raise RuntimeError(
            f"GET liquidsoap-config/export station {station_id} -> "
            f"HTTP {resp.status_code}")
    texte = resp.text
    if len(texte) < 1000:
        raise RuntimeError(f"Export suspect ({len(texte)} octets) — refusé")
    return texte


def _iso_vers_datetime_mysql(valeur_iso):
    """Lot 2026.12.22-B — convertit la date ISO 8601 de l'en-tête
    « # Exported » de l'export (ex. « 2026-12-22T15:11:26+00:00 ») au
    format DATETIME de MySQL/MariaDB (« 2026-12-22 15:11:26 », UTC).

    Constat du 1er passage réel (22/12, tâche #54715) : le suffixe
    fuseau « +00:00 » (et l'ISO étendu) est refusé par MySQL pour une
    colonne DATETIME — erreur 1292 « Incorrect datetime value ».
    Retourne None si absent/invalide (colonne NULL : l'ISO d'origine
    reste dans data_json, et l'affichage dashboard tolère les deux
    formats via .replace('T',' '))."""
    from datetime import datetime, timezone
    if not valeur_iso:
        return None
    try:
        texte = str(valeur_iso).strip()
        if texte.endswith(('Z', 'z')):
            texte = texte[:-1] + '+00:00'
        dt = datetime.fromisoformat(texte)
        if dt.tzinfo is not None:
            dt = dt.astimezone(timezone.utc)
        return dt.strftime('%Y-%m-%d %H:%M:%S')
    except (ValueError, TypeError):
        return None


def _md5_export_stable(texte):
    """Lot 2026.12.22-B — md5 du CONTENU de l'export (l'en-tête volatile
    « # Exported <horodatage> » est retiré avant hachage).

    Constat du 22/12 : AzuraCast régénère l'export à CHAQUE GET avec
    un horodatage neuf (fixture « 2026-12-22T11:58:31+00:00 » capturée
    à 11:58, export live « 2026-12-22T15:11:26+00:00 » récupéré à
    15:11) — le md5 du texte brut changerait donc à chaque requête
    et le md5-skip (décision exploitant du 22/12) ne se déclencherait
    jamais. Hacher le corps seul rend l'empreinte stable à config
    identique. En cas d'écart : régénération de trop, jamais de
    cache périmé."""
    import hashlib
    import re
    corps = re.sub(r'(?m)^# Exported \S+.*\r?\n?', '', texte or '')
    return hashlib.md5(corps.encode('utf-8')).hexdigest()


def _version_generateur():
    """Lot 2026.12.25-B — version (VERSION_GENERATEUR) du générateur déployé
    à côté du worker. Sert au md5-skip (garde générateur) : la version du
    cache (meta 'generateur') est comparée à celle du générateur installé.
    Import sans effet de bord : le générateur n'agit qu'en __main__.
    Retourne '' si le fichier est illisible (comparaison conservatrice :
    différent de la version du cache → régénération)."""
    import importlib.util
    try:
        spec = importlib.util.spec_from_file_location(
            "generateur_sequences", SEQUENCES_GENERATEUR)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return getattr(module, "VERSION_GENERATEUR", "")
    except Exception:
        return ""



def executer_sequences_regen(tache_id, parametres):
    """Lot 2026.12.22-A — SEQUENCES_REGEN : régénère la grille Séquences.
    ① GET export .liq (lecture pure) ② md5 vs cache → si identique :
    log + arrêt, aucune écriture (coût quasi nul) ③ générateur
    (--verifier puis -o + --json) ④ UPSERT airvs_sequences_cache.
    station_id : parametres de la tâche, sinon config.json §sequences."""
    import sys as _sys
    import tempfile
    from pathlib import Path as _Path

    logger(tache_id, "=== DÉBUT SEQUENCES REGEN ===")
    cfg = lire_config_sequences()
    try:
        station_id = int(parametres.get('station_id') or cfg['station_id'])
    except (TypeError, ValueError):
        station_id = cfg['station_id']
    logger(tache_id, f"[SEQUENCES] Station {station_id} — export Liquidsoap "
                     f"(lecture pure, gel créneaux/séquences/jingles)")

    texte = _fetch_liquidsoap_export(station_id)
    # md5 de CONTENU (l'en-tête « # Exported » horodaté est retiré) :
    # l'export est régénéré à chaque GET avec un horodatage neuf — le
    # md5 brut changerait à chaque requête (md5-skip inopérant).
    source_md5 = _md5_export_stable(texte)
    logger(tache_id, f"[SEQUENCES] Export récupéré : {len(texte)} octets, "
                     f"md5 contenu {source_md5}")

    # md5-skip : si l'export n'a pas bougé, on ne refait aucun travail
    db = pymysql.connect(**DB_CONFIG)
    cursor = db.cursor(pymysql.cursors.DictCursor)
    try:
        cursor.execute(
            "SELECT source_md5, meta FROM airvs_sequences_cache "
            "WHERE station_id = %s",
            (station_id,)
        )
        ligne = cursor.fetchone()
    finally:
        cursor.close()
        db.close()
    if ligne and ligne.get('source_md5') == source_md5:
        # Lot 2026.12.25-B — garde générateur : un cache écrit par une
        # ANCIENNE version du générateur est régénéré même si le .liq
        # n'a pas changé (sinon la nouvelle grille n'apparaîtrait jamais
        # tant que la config station est stable). Version lue dans la
        # colonne meta (clé 'generateur', stockée à l'UPSERT).
        meta_cache = json.loads(ligne.get('meta') or '{}')
        gen_v = _version_generateur()
        if meta_cache.get('generateur') == gen_v:
            logger(tache_id, f"[SEQUENCES] Inchangé (md5 identique, générateur "
                             f"{gen_v}) — cache conservé, aucune écriture.")
            logger(tache_id, "=== TERMINÉ SEQUENCES REGEN (inchangé) ===")
            return
        logger(tache_id, f"[SEQUENCES] Générateur mis à jour "
                         f"({meta_cache.get('generateur') or 'inconnu'} → {gen_v}) "
                         f"— régénération du cache.")

    if not os.path.exists(SEQUENCES_GENERATEUR):
        raise RuntimeError(f"Générateur introuvable : {SEQUENCES_GENERATEUR}")

    # Fichiers de travail dans /tmp (dossier dédié, nettoyé dans le finally)
    dossier_tmp = tempfile.mkdtemp(prefix=f"sequences-regen-{tache_id}-")
    liq_tmp = _Path(dossier_tmp) / 'export.liq'
    liq_tmp.write_text(texte, encoding='utf-8')
    html_tmp = liq_tmp.with_suffix('.html')
    json_tmp = liq_tmp.with_suffix('.json')
    try:
        # ① contrôle du parsage (--verifier : exit 0 attendu)
        cmd_verif = [_sys.executable, SEQUENCES_GENERATEUR, str(liq_tmp),
                     '--verifier']
        verif = subprocess.run(cmd_verif, capture_output=True, text=True,
                               timeout=180)
        if verif.returncode != 0:
            sortie = (verif.stdout or '') + (verif.stderr or '')
            raise RuntimeError(f"Générateur --verifier exit "
                               f"{verif.returncode} : {sortie[-400:]}")
        logger(tache_id, "[SEQUENCES] Vérification du parsage : OK")

        # ② génération HTML + JSON
        cmd_gen = [_sys.executable, SEQUENCES_GENERATEUR, str(liq_tmp),
                   '-o', str(html_tmp), '--json', str(json_tmp)]
        gen = subprocess.run(cmd_gen, capture_output=True, text=True,
                             timeout=180)
        if gen.returncode != 0:
            sortie = (gen.stdout or '') + (gen.stderr or '')
            raise RuntimeError(f"Générateur exit {gen.returncode} : "
                               f"{sortie[-400:]}")
        html = html_tmp.read_text(encoding='utf-8')
        donnees = json.loads(json_tmp.read_text(encoding='utf-8'))
        meta = donnees.get('meta') or {}
        export_le = (donnees.get('station') or {}).get('export_le')
        # Lot 2026.12.22-B — MySQL refuse l'ISO 8601 (« +00:00 ») en
        # DATETIME (erreur 1292 au 1er passage réel) : normalisation UTC.
        date_export = _iso_vers_datetime_mysql(export_le)

        # ③ UPSERT du cache (html + data_json + meta — le JSON est stocké
        #    dès le lot 1 : décision exploitant du 22/12, prépare l'option B)
        db = pymysql.connect(**DB_CONFIG)
        cursor = db.cursor()
        try:
            cursor.execute(
                "INSERT INTO airvs_sequences_cache "
                "(station_id, source_md5, source_taille, date_export, html, "
                " data_json, meta, maj_le) "
                "VALUES (%s, %s, %s, %s, %s, %s, %s, NOW()) "
                "ON DUPLICATE KEY UPDATE source_md5 = VALUES(source_md5), "
                " source_taille = VALUES(source_taille), "
                " date_export = VALUES(date_export), html = VALUES(html), "
                " data_json = VALUES(data_json), meta = VALUES(meta), "
                " maj_le = NOW()",
                (station_id, source_md5, len(texte.encode('utf-8')), date_export, html,
                 json.dumps(donnees, ensure_ascii=False),
                 json.dumps({
                     'nb_triggers': meta.get('nb_triggers'),
                     'generateur': meta.get('generateur'),
                     'totaux': meta.get('totaux'),
                     'version': meta.get('version'),
                     'fichier': meta.get('fichier'),
                     'mode_export': meta.get('mode_export'),
                     'non_analyses': meta.get('non_analyses') or [],
                 }, ensure_ascii=False))
            )
            db.commit()
        finally:
            cursor.close()
            db.close()
        logger(tache_id, f"[SEQUENCES] Cache mis à jour : "
                         f"{meta.get('nb_triggers')} déclencheurs, "
                         f"exporté le {date_export or 'date inconnue'}, "
                         f"HTML {len(html)} octets, "
                         f"JSON {json_tmp.stat().st_size} octets")
        logger(tache_id, "=== TERMINÉ SEQUENCES REGEN ===")
    finally:
        shutil.rmtree(dossier_tmp, ignore_errors=True)


def _sequences_regen_automatique():
    """Lot 2026.12.22-A — contrôle auto 1x/jour (décision exploitant du
    22/12) : insère une tâche SEQUENCES_REGEN si :
      - sequences.auto_regen_actif = true dans config.json (défaut True) ;
      - on est dans la plage horaire sync_azura (8h-20h, GF7) ;
      - aucune SEQUENCES_REGEN en attente/en_cours (garde de file) ;
      - aucune SEQUENCES_REGEN déjà terminée aujourd'hui (1x/jour).
    Le md5-skip côté moteur rend le passage quotidien quasi gratuit (le
    .liq ne change qu'à nos déploiements) ; le bouton « Régénérer » du
    dashboard reste le canal principal."""
    cfg_seq = lire_config_sequences()
    if not bool(cfg_seq['auto_regen_actif']):
        return  # débrayé (sequences.auto_regen_actif=false)
    try:
        from datetime import datetime as dt
        try:
            import tzlocal
            tz = tzlocal.get_localzone()
            now_local = dt.now(tz)
        except ImportError:
            now_local = dt.now()  # Fallback sans timezone
        cfg_auto = _lire_config_automation()
        heure = now_local.hour
        if heure < cfg_auto['sync_azura_heure_debut'] or \
                heure >= cfg_auto['sync_azura_heure_fin']:
            return  # Hors plage horaire (GF7)

        db = pymysql.connect(**DB_CONFIG)
        cursor = db.cursor(pymysql.cursors.DictCursor)
        # Garde de file anti-doublon
        cursor.execute(
            "SELECT id FROM taches_planifiees "
            "WHERE type_action = 'SEQUENCES_REGEN' "
            "AND statut IN ('en_attente', 'en_cours') LIMIT 1"
        )
        if cursor.fetchone():
            cursor.close()
            db.close()
            return  # Tâche déjà en file
        # Garde journalière : 1 seule exécution par jour
        cursor.execute(
            "SELECT id FROM taches_planifiees "
            "WHERE type_action = 'SEQUENCES_REGEN' AND statut = 'termine' "
            "AND DATE(date_fin) = CURDATE() LIMIT 1"
        )
        if cursor.fetchone():
            cursor.close()
            db.close()
            return  # Déjà passée aujourd'hui
        cursor.execute(
            "INSERT INTO taches_planifiees "
            "(type_action, statut, parametres, date_creation) "
            "VALUES ('SEQUENCES_REGEN', 'en_attente', %s, NOW())",
            (json.dumps({'auto_scheduled': True,
                         'trigger_source': 'cron:quotidien'}),)
        )
        task_seq_id = cursor.lastrowid
        db.commit()
        cursor.close()
        db.close()
        print(f"[SEQUENCES AUTO] Tâche SEQUENCES_REGEN #{task_seq_id} planifiée "
              f"(md5-skip si la config n'a pas bougé)")
    except Exception as e:
        print(f"[SEQUENCES AUTO] Erreur : {e}")


def _assurer_schema_rotation_socle():
    """Phase 21.1 + 21.3 — socle rotation : crée en idempotent les tables
    journal_operations_azura (003), audit_doublons_radiodj (002),
    mapping_radiodj_azura + rotation_previews + mirror_regen_state (005).
    journal_operations_azura est alimentée par le resync (flag_resync) et les
    opérations rotation ; audit_doublons_radiodj sera remplie par le lot 21.5."""
    try:
        db = pymysql.connect(**DB_CONFIG)
        cur = db.cursor()
        cur.execute("""
            CREATE TABLE IF NOT EXISTS journal_operations_azura (
              id INT AUTO_INCREMENT PRIMARY KEY,
              date_op DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
              type_op ENUM(
                'push', 'playlist_add', 'playlist_remove', 'move', 'delete',
                'rename', 'empty_playlist', 'rotation_soft', 'rotation_hard',
                'auto_purge', 'flag_force', 'flag_resync', 'm3u_push'
              ) NOT NULL,
              station_id INT COMMENT '6 ou 7, NULL si global',
              media_id_azura INT COMMENT 'ID média côté AzuraCast',
              song_id_radiodj INT COMMENT 'ID song côté RadioDJ (radiodb.songs.ID)',
              triggered_by ENUM(
                'manual', 'cron', 'auto_purge', 'preview_accept', 'event_hook'
              ) NOT NULL,
              task_id INT COMMENT 'Lien vers taches_planifiees.id',
              trigger_source VARCHAR(255) COMMENT 'dashboard:sebastien, cron:monthly, etc.',
              details JSON COMMENT 'Contexte spécifique (rotation_id, playlist_id, raisons, etc.)',
              reversible BOOLEAN DEFAULT TRUE,
              reversed_by INT COMMENT 'ID de l''opération inverse',
              reversed_at DATETIME,
              INDEX idx_date (date_op),
              INDEX idx_type (type_op),
              INDEX idx_station (station_id),
              INDEX idx_song (song_id_radiodj),
              INDEX idx_task (task_id)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
        """)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS audit_doublons_radiodj (
              id INT AUTO_INCREMENT PRIMARY KEY,
              date_audit DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
              cle_groupe VARCHAR(255) NOT NULL COMMENT 'Normalisation "artist - title"',
              artist VARCHAR(255) NOT NULL,
              title VARCHAR(255) NOT NULL,
              album VARCHAR(255),
              song_id_radiodj INT NOT NULL COMMENT 'ID dans radiodb.songs',
              path VARCHAR(500),
              file_size INT,
              duration FLOAT,
              id3_complete BOOLEAN DEFAULT FALSE,
              flag_azura VARCHAR(50) COMMENT 'AZURA_*_S6_S7 ou NULL',
              type_doublon ENUM('strict', 'large') NOT NULL COMMENT 'strict = artist+title+album, large = artist+title',
              action_recommandee ENUM('conserver', 'nettoyer', 'auditer', 'marque_pour_nettoyage') DEFAULT 'auditer',
              INDEX idx_groupe (cle_groupe),
              INDEX idx_type (type_doublon),
              INDEX idx_action (action_recommandee),
              INDEX idx_song (song_id_radiodj)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
        """)
        # ── Phase 21.3 — script 005 : résolveur mapping + previews + miroir ──
        cur.execute("""
            CREATE TABLE IF NOT EXISTS mapping_radiodj_azura (
              id INT AUTO_INCREMENT PRIMARY KEY,
              date_creation DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
              date_derniere_verif DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
              song_id_radiodj INT NOT NULL,
              artist_radiodj VARCHAR(255) NOT NULL,
              title_radiodj VARCHAR(255) NOT NULL,
              album_radiodj VARCHAR(255),
              path_radiodj VARCHAR(500) NOT NULL,
              basename_radiodj VARCHAR(255) NOT NULL,
              media_id_azura INT NOT NULL,
              station_id INT NOT NULL,
              song_id_azura VARCHAR(32),
              path_azura VARCHAR(500),
              unique_id_azura VARCHAR(64),
              methode_matching ENUM(
                'path_exact', 'path_normalized', 'artist_title_exact',
                'artist_title_normalized', 'song_id_azura', 'manual'
              ) NOT NULL,
              confiance FLOAT DEFAULT 1.0,
              actif BOOLEAN DEFAULT TRUE,
              raison_inactivation VARCHAR(255),
              INDEX idx_song_radiodj (song_id_radiodj),
              INDEX idx_media_azura (media_id_azura, station_id),
              INDEX idx_station (station_id),
              INDEX idx_actif (actif),
              INDEX idx_basename (basename_radiodj),
              UNIQUE KEY uniq_song_station (song_id_radiodj, station_id)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
        """)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS rotation_previews (
              id INT AUTO_INCREMENT PRIMARY KEY,
              date_creation DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
              task_id INT,
              station_id INT NOT NULL,
              parametres JSON,
              config_effective JSON,
              resultats LONGTEXT COMMENT 'JSON des groupes de candidats',
              nb_candidats INT DEFAULT 0,
              nb_groupes INT DEFAULT 0,
              statut ENUM('en_cours', 'pret', 'erreur') DEFAULT 'en_cours',
              INDEX idx_task (task_id),
              INDEX idx_station (station_id),
              INDEX idx_date (date_creation)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
        """)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS mirror_regen_state (
              id INT PRIMARY KEY DEFAULT 1,
              pending TINYINT NOT NULL DEFAULT 0,
              date_demande DATETIME,
              last_raison VARCHAR(255),
              last_regen DATETIME,
              last_tentative DATETIME,
              last_statut ENUM('ok', 'erreur_ssh', 'erreur_script', 'non_configure', 'en_cours') DEFAULT NULL,
              last_message VARCHAR(500),
              nb_regen_ok INT NOT NULL DEFAULT 0
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
        """)
        cur.execute("INSERT IGNORE INTO mirror_regen_state (id, pending) VALUES (1, 0)")
        # Lot 21.2 — colonne last_tentative (backoff miroir opérationnel même
        # sans succès préalable) : le CREATE TABLE ne la rajoute pas aux
        # tables déjà existantes → ALTER idempotent (MariaDB 10.2+), non bloquant.
        try:
            cur.execute("ALTER TABLE mirror_regen_state "
                        "ADD COLUMN IF NOT EXISTS last_tentative DATETIME")
        except Exception:
            pass  # déjà ajoutée, ou version DB sans IF NOT EXISTS
        # ENUM journal élargi (Phase 21.3 : mapping_bootstrap, mirror_regen,
        # rotation_preview) — MODIFY idempotent, non bloquant si déjà élargi.
        try:
            cur.execute("""
                ALTER TABLE journal_operations_azura MODIFY type_op ENUM(
                  'push', 'playlist_add', 'playlist_remove', 'move', 'delete',
                  'rename', 'empty_playlist', 'rotation_soft', 'rotation_hard',
                  'auto_purge', 'flag_force', 'flag_resync', 'm3u_push',
                  'mapping_bootstrap', 'mirror_regen', 'rotation_preview'
                ) NOT NULL
            """)
        except Exception:
            pass
        db.commit()
        cur.close()
        db.close()
        print("  ✓ Socle rotation vérifié (journal + audit + mapping_radiodj_azura + rotation_previews + mirror_regen_state — Phase 21.1/21.3)")
    except Exception as e:
        print(f"  ⚠ Socle rotation non créé (non bloquant) : {e}")


def _rattrapage_crons_au_demarrage():
    """Phase 21.1 — GF4 : rattrapage au démarrage du worker.

    Si la dernière SYNC_AZURA_STATUS TERMINÉE date de plus que l'intervalle
    configuré (worker arrêté, ou créneau nocturne sans sync), on réinsère
    immédiatement une tâche de resync — même hors plage horaire — afin que
    les suppressions/ajouts effectués hors plage ne restent pas invisibles
    jusqu'à la prochaine fenêtre (GF4 du mémo : « les suppressions manuelles
    nocturnes ne sont détectées qu'au prochain cycle 8h-20h »)."""
    try:
        cfg_auto = _lire_config_automation(force=True)
        intervalle_min = max(1, int(cfg_auto.get('sync_azura_intervalle_min', 60)))
        db = pymysql.connect(**DB_CONFIG)
        cursor = db.cursor(pymysql.cursors.DictCursor)
        # Garde-fou : pas de rattrapage si une sync est déjà en file
        cursor.execute(
            "SELECT id FROM taches_planifiees "
            "WHERE type_action IN ('SYNC_AZURA_STATUS', 'SYNC_PLAYLISTS_CACHE') "
            "AND statut IN ('en_attente', 'en_cours') LIMIT 1"
        )
        if cursor.fetchone():
            cursor.close()
            db.close()
            return
        cursor.execute(
            "SELECT date_fin FROM taches_planifiees "
            "WHERE type_action = 'SYNC_AZURA_STATUS' AND statut = 'termine' "
            "ORDER BY date_fin DESC LIMIT 1"
        )
        derniere = cursor.fetchone()
        en_retard = False
        if not derniere or not derniere['date_fin']:
            en_retard = True  # jamais exécutée
        else:
            from datetime import datetime as dt
            from datetime import timedelta
            if dt.now() - derniere['date_fin'] > timedelta(minutes=intervalle_min):
                en_retard = True
        if en_retard:
            try:
                station_ids = [s['id'] for s in lister_stations_config()]
            except Exception:
                station_ids = []
            if station_ids:
                cursor.execute(
                    "INSERT INTO taches_planifiees (type_action, parametres, statut) "
                    "VALUES ('SYNC_AZURA_STATUS', %s, 'en_attente')",
                    (json.dumps({
                        'station_ids': station_ids,
                        'badge_global': True,
                        'auto_scheduled': True,
                        'source': 'rattrapage_demarrage',
                    }),)
                )
                db.commit()
                print("  ✓ GF4 : rattrapage SYNC_AZURA_STATUS réinséré au démarrage "
                      "(dernière exécution trop ancienne)")

        # ── Lot 21.4-a — rattrapage auto-purge (même logique GF4) ──
        # Si auto_purge_actif et aucune AUTO_PURGE_RETIRED terminée depuis
        # plus de 24 h (worker éteint pendant la plage 8h-20h) → réinsérer.
        try:
            _cfg_rot_purge = lire_config_rotation()['rotation']
            if bool(_cfg_rot_purge.get('auto_purge_actif')):
                cursor.execute(
                    "SELECT id FROM taches_planifiees "
                    "WHERE type_action = 'AUTO_PURGE_RETIRED' "
                    "AND statut IN ('en_attente', 'en_cours') LIMIT 1")
                if not cursor.fetchone():
                    cursor.execute(
                        "SELECT date_fin FROM taches_planifiees "
                        "WHERE type_action = 'AUTO_PURGE_RETIRED' "
                        "AND statut = 'termine' ORDER BY date_fin DESC LIMIT 1")
                    _derniere_purge = cursor.fetchone()
                    from datetime import datetime as _dt_purge
                    from datetime import timedelta as _td_purge
                    if (not _derniere_purge or not _derniere_purge['date_fin']
                            or _dt_purge.now() - _derniere_purge['date_fin']
                            > _td_purge(hours=24)):
                        cursor.execute(
                            "INSERT INTO taches_planifiees "
                            "(type_action, parametres, statut) "
                            "VALUES ('AUTO_PURGE_RETIRED', %s, 'en_attente')",
                            (json.dumps({'auto_scheduled': True,
                                         'trigger_source': 'cron:quotidien',
                                         'source': 'rattrapage_demarrage'}),))
                        db.commit()
                        print("  ✓ GF4 : rattrapage AUTO_PURGE_RETIRED réinséré "
                              "au démarrage (dernière > 24 h)")
        except Exception as _e_purge:
            print(f"  ⚠ GF4 rattrapage auto-purge ignoré (non bloquant) : {_e_purge}")
        cursor.close()
        db.close()
    except Exception as e:
        print(f"  ⚠ GF4 rattrapage démarrage ignoré (non bloquant) : {e}")


# ═════════════════════════════════════════════════════════════════════
# Phase 21.3 — Handlers Rotation éditoriale (ROTATION_PREVIEW /
# ROTATION_EXECUTE / MAPPING_BOOTSTRAP). Nécessitent rotation_azura.py
# dans le même dossier (ROTATION_MODULE_DISPONIBLE).
# ═════════════════════════════════════════════════════════════════════

def executer_rotation_preview(tache_id, parametres):
    """Phase 21.3 — calcule les candidats au retrait (SANS exécuter) et
    stocke le résultat JSON dans rotation_previews (relu par le dashboard)."""
    logger(tache_id, "=== DÉBUT ROTATION PREVIEW ===")
    if not ROTATION_MODULE_DISPONIBLE:
        logger(tache_id, "ERREUR: module rotation_azura.py indisponible.")
        logger(tache_id, "=== TERMINÉ === (module indisponible)")
        return
    station_id = _resoudre_station_id_tache(tache_id, parametres, 'executer_rotation_preview')  # Hotfix 2026.11.21-C
    params = parametres.get('params') or {}
    try:
        moteur = MoteurRotation(DB_CONFIG)
        result = moteur.calculer_candidats_rotation(
            station_id, params=params, log_fn=lambda m: logger(tache_id, m))
        stats = result.get('stats', {})
        db = pymysql.connect(**DB_CONFIG)
        cur = db.cursor()
        cur.execute(
            "INSERT INTO rotation_previews "
            "(task_id, station_id, parametres, config_effective, resultats, "
            " nb_candidats, nb_groupes, statut, date_creation) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s, 'pret', NOW())",
            (tache_id, station_id,
             json.dumps(result.get('parametres'), ensure_ascii=False, default=str),
             json.dumps(result.get('config_effective'), ensure_ascii=False, default=str),
             json.dumps(result.get('groupes'), ensure_ascii=False, default=str),
             stats.get('candidats_affiches', 0), stats.get('nb_groupes', 0))
        )
        db.commit()
        preview_id = cur.lastrowid
        cur.close()
        db.close()
        logger(tache_id, f"[OK] preview #{preview_id} enregistrée — "
                         f"{stats.get('candidats_affiches')} candidat(s), "
                         f"{stats.get('nb_groupes')} groupe(s)")
        logger(tache_id, f"[STATS] {json.dumps(stats, ensure_ascii=False, default=str)}")
        _journaliser_rotation(DB_CONFIG, 'rotation_preview',
                              station_id=station_id, triggered_by='manual',
                              task_id=tache_id,
                              details={'preview_id': preview_id,
                                       'stats': stats})
    except Exception as e:
        logger(tache_id, f"ERREUR preview: {type(e).__name__}: {e}")
        try:
            db = pymysql.connect(**DB_CONFIG)
            cur = db.cursor()
            cur.execute(
                "INSERT INTO rotation_previews "
                "(task_id, station_id, parametres, resultats, statut, date_creation) "
                "VALUES (%s, %s, '{}', %s, 'erreur', NOW())",
                (tache_id, station_id, json.dumps({'erreur': str(e)})))
            db.commit()
            cur.close()
            db.close()
        except Exception:
            pass
    logger(tache_id, "=== TERMINÉ ROTATION PREVIEW ===")


def executer_rotation_execute(tache_id, parametres):
    """Phase 21.3 — exécute la rotation validée par l'utilisateur.
    Soft par défaut ; hard refusé → fallback soft tant que le cadrage
    question 6 (exécution hard) n'est pas levé (config worker
    automation.rotation_hard_autorise). Demande la régénération du miroir
    si au moins 1 succès (mémo §5.1)."""
    logger(tache_id, "=== DÉBUT ROTATION EXECUTE ===")
    if not ROTATION_MODULE_DISPONIBLE:
        logger(tache_id, "ERREUR: module rotation_azura.py indisponible.")
        logger(tache_id, "=== TERMINÉ === (module indisponible)")
        return
    station_id = _resoudre_station_id_tache(tache_id, parametres, 'executer_rotation_execute')  # Hotfix 2026.11.21-C
    song_ids = parametres.get('song_ids') or []
    mode = str(parametres.get('mode', 'soft'))
    trigger_source = parametres.get('trigger_source') or 'dashboard'
    if not song_ids:
        logger(tache_id, "ERREUR: song_ids vide.")
        logger(tache_id, "=== TERMINÉ === (paramètres manquants)")
        return
    logger(tache_id, f"Station {station_id} — {len(song_ids)} titre(s) — "
                     f"mode demandé: {mode}")
    try:
        moteur = MoteurRotation(DB_CONFIG)
        res = moteur.executer_rotation(
            station_id, song_ids, mode=mode, task_id=tache_id,
            log_fn=lambda m: logger(tache_id, m), trigger_source=trigger_source)
        resume = {k: v for k, v in res.items() if k != 'details'}
        logger(tache_id, f"[RÉSULTAT] {json.dumps(resume, ensure_ascii=False, default=str)}")
        if res.get('success'):
            try:
                demander_regen_miroir(
                    DB_CONFIG,
                    f'rotation_{res.get("mode_effectif", "soft")}_s{station_id}')
            except Exception:
                pass
        logger(tache_id, "=== TERMINÉ ROTATION EXECUTE ===")
    except Exception as e:
        logger(tache_id, f"ERREUR execute: {type(e).__name__}: {e}")
        logger(tache_id, "=== TERMINÉ ROTATION EXECUTE (ERREUR) ===")


def executer_synchro_diffusion(tache_id, parametres):
    """T2 Synchro diffusion A (2026.11.22-A) — cycle complet : history
    AzuraCast S6+S7 → résolveur mapping (P3→P4→P5→P6→N1→N2) → écriture
    radiodb.songs.count_played/date_played (D1 : vérité AzuraCast + delta
    RadioDJ ; D3 : uniquement lignes réellement modifiées, lots 300) ;
    snapshot bak_songs_counters automatique avant la 1re écriture du 1er run.
    Paramètres : {'dry_run': bool, 'auto_scheduled': bool, 'station_ids': [...]}"""
    logger(tache_id, "=== DÉBUT SYNCHRO DIFFUSION ===")
    if not SYNCHRO_MODULE_DISPONIBLE:
        logger(tache_id, "ERREUR: module synchro_diffusion.py indisponible.")
        logger(tache_id, "=== TERMINÉ === (module indisponible)")
        return
    try:
        stats = _synchro_executer_cycle(
            tache_id=tache_id, parametres=parametres, db_config=DB_CONFIG,
            log_fn=lambda m: logger(tache_id, m), chemin_config=CONFIG_JSON)
        if stats.get("status") == "abandon_snapshot":
            # le cycle n'a rien écrit → erreur visible dans le dashboard
            raise RuntimeError("snapshot bak_songs_counters impossible — "
                               "aucune écriture effectuée (voir log)")
    except Exception as e:
        logger(tache_id, f"ERREUR synchro diffusion: {type(e).__name__}: {e}")
        raise
    logger(tache_id, "=== TERMINÉ SYNCHRO DIFFUSION ===")


def executer_mapping_bootstrap(tache_id, parametres):
    """Phase 21.3 — bootstrap du cache mapping_radiodj_azura (spec A.11).
    Remplit les correspondances RadioDJ ↔ AzuraCast pour les stations
    demandées (défaut : toutes celles de la config)."""
    logger(tache_id, "=== DÉBUT MAPPING BOOTSTRAP ===")
    if not ROTATION_MODULE_DISPONIBLE:
        logger(tache_id, "ERREUR: module rotation_azura.py indisponible.")
        logger(tache_id, "=== TERMINÉ === (module indisponible)")
        return
    station_ids = parametres.get('station_ids')
    if not station_ids:
        try:
            station_ids = [s['id'] for s in lister_stations_config()]
        except Exception:
            station_ids = [6, 7]
    resolveur = ResolveurMapping(DB_CONFIG)
    resume = {}
    for sid in station_ids:
        try:
            stats = resolveur.bootstrap_station(
                int(sid), log_fn=lambda m: logger(tache_id, m))
            resume[str(sid)] = stats
        except Exception as e:
            logger(tache_id, f"[station {sid}] ERREUR bootstrap: {e}")
            resume[str(sid)] = {'erreur': str(e)}
    _journaliser_rotation(DB_CONFIG, 'mapping_bootstrap', triggered_by='manual',
                          task_id=tache_id, details={'stations': resume})
    logger(tache_id, f"[RÉSUMÉ] {json.dumps(resume, ensure_ascii=False, default=str)}")
    logger(tache_id, "=== TERMINÉ MAPPING BOOTSTRAP ===")


def executer_auto_purge_retired(tache_id, parametres):
    """Lot 21.4-a — AUTO_PURGE_RETIRED : purge SOFT des titres RETIRED dont
    l'âge de retrait dépasse rotation.seuil_purge_jours (défaut 90 j).
    Le mode est relu à l'exécution (config.json lu par run → débrayable au
    run suivant, sans redémarrage) :
      - observation : journalise les candidats, N'ÉCRIT rien ;
      - execution  : flag RETIRED → REMOVED (fichier conservé), journalise
        chaque titre « à supprimer manuellement » (type_op auto_purge).
    Aucune suppression physique : le hard reste hors périmètre tant que la
    question 6 du cadrage n'est pas levée (rotation_hard_autorise=False).
    Après une exécution avec purges effectives : régénération du miroir
    demandée (les comments ont changé)."""
    logger(tache_id, "=== DÉBUT AUTO PURGE RETIRED ===")
    if not ROTATION_MODULE_DISPONIBLE:
        logger(tache_id, "ERREUR: module rotation_azura.py indisponible.")
        logger(tache_id, "=== TERMINÉ === (module indisponible)")
        return
    trigger_source = parametres.get('trigger_source') or 'cron:quotidien'
    if parametres.get('source'):
        trigger_source = f"cron:{parametres.get('source')}"
    try:
        moteur = MoteurRotation(DB_CONFIG)
        res = moteur.executer_auto_purge(
            task_id=tache_id, log_fn=lambda m: logger(tache_id, m),
            trigger_source=trigger_source)
        resume = {k: v for k, v in res.items() if k != 'details'}
        logger(tache_id, f"[RÉSULTAT] {json.dumps(resume, ensure_ascii=False, default=str)}")
        if res.get('mode') == 'execution' and res.get('purges'):
            try:
                demander_regen_miroir(DB_CONFIG, 'auto_purge_retired')
            except Exception:
                pass
        logger(tache_id, "=== TERMINÉ AUTO PURGE RETIRED ===")
    except Exception as e:
        logger(tache_id, f"ERREUR auto-purge: {type(e).__name__}: {e}")
        logger(tache_id, "=== TERMINÉ AUTO PURGE RETIRED (ERREUR) ===")


def main():
    print(f"Worker Ubuntu démarré (version {WORKER_VERSION}). En attente de tâches SQL...")
    # Créer les tables airvs_* si manquantes (idempotent)
    _assurer_schema_airvs_couleur_worker()
    # ── Phase 20.1 : table cache nowplaying (topbar dashboard) ──
    _assurer_schema_nowplaying_cache()
    # ── Lot 2026.12.22-A : table cache Séquences (onglet dashboard) ──
    _assurer_schema_sequences_cache()

    # ── Phase 19.1 — A1 : Migration colonne date_planifiee sur taches_planifiees ──
    # Permet de programmer une tâche IMPORT_M3U_RETRY 60s plus tard (retry différé
    # pour les fichiers non résolus à cause d'une indexation AzuraCast lente).
    # Idempotent : ne fait rien si la colonne existe déjà.
    try:
        db_mig = pymysql.connect(**DB_CONFIG)
        cur_mig = db_mig.cursor()
        cur_mig.execute("SHOW COLUMNS FROM taches_planifiees LIKE 'date_planifiee'")
        if not cur_mig.fetchone():
            cur_mig.execute(
                "ALTER TABLE taches_planifiees "
                "ADD COLUMN date_planifiee DATETIME NULL DEFAULT NULL "
                "COMMENT 'Phase 19.1 — A1 : délai avant exécution (IMPORT_M3U_RETRY)'"
            )
            cur_mig.execute(
                "CREATE INDEX idx_taches_planifiees_date ON taches_planifiees (date_planifiee)"
            )
            db_mig.commit()
            print("  ✓ Migration : colonne date_planifiee ajoutée à taches_planifiees (Phase 19.1 — A1)")
        cur_mig.close()
        db_mig.close()
    except Exception as e:
        print(f"  ⚠ Migration date_planifiee ignorée (déjà faite ou erreur non bloquante) : {e}")

    # ── Hotfix 2026.11.13-C : colonne date_debut_execution sur taches_planifiees ──
    # Le cleanup orphelines (démarrage + périodique) marquait erreur toute tâche
    # en_cours dont date_creation datait de plus d'1h. Or une tâche qui a attendu
    # longtemps en en_attente (ex. worker arrêté, whitelist hotfix B) est dans ce
    # cas DES SA PRISE EN CHARGE : le premier redémarrage du worker pendant son
    # exécution la tuait (cas réel tâche 41096 du 13/11). Le critère devient le
    # début RÉEL d'exécution. Idempotent : ne fait rien si la colonne existe déjà.
    try:
        db_mig = pymysql.connect(**DB_CONFIG)
        cur_mig = db_mig.cursor()
        cur_mig.execute("SHOW COLUMNS FROM taches_planifiees LIKE 'date_debut_execution'")
        if not cur_mig.fetchone():
            cur_mig.execute(
                "ALTER TABLE taches_planifiees "
                "ADD COLUMN date_debut_execution DATETIME NULL DEFAULT NULL "
                "COMMENT 'debut reel d execution (hotfix 2026.11.13-C)'"
            )
            db_mig.commit()
            print("  ✓ Migration : colonne date_debut_execution ajoutée à taches_planifiees (hotfix 2026.11.13-C)")
        cur_mig.close()
        db_mig.close()
    except Exception as e:
        print(f"  ⚠ Migration date_debut_execution ignorée (déjà faite ou erreur non bloquante) : {e}")

    # ── Phase 21.1 : socle rotation (journal_operations_azura + audit_doublons) ──
    _assurer_schema_rotation_socle()

    # ── T2 2026.11.22-A : tables d'état synchro diffusion (cursors + compteurs
    #    + ENUM journal 'synchro_diffusion') — idempotent, non bloquant ──
    if SYNCHRO_MODULE_DISPONIBLE:
        try:
            _synchro_assurer_schema(DB_CONFIG)
        except Exception as _e_sds:
            print(f"  ⚠ Schéma synchro_diffusion ignoré : {_e_sds}")

    # ── Phase 21.1 — GF4 : rattrapage des crons en retard au démarrage ──
    _rattrapage_crons_au_demarrage()

    # ── Phase 21.3 : thread de fond — régénération miroir après opérations ──
    # Draine mirror_regen_state toutes les 60 s ; JAMAIS dans la boucle
    # principale (SSH + export ≈ 1-2 min ne doivent pas retarder les tâches).
    if ROTATION_MODULE_DISPONIBLE:
        try:
            demarrer_thread_miroir(DB_CONFIG)
            print("  ✓ Thread régénération miroir démarré (Phase 21.3)")
        except Exception as _e_mir:
            print(f"  ⚠ Thread miroir non démarré (non bloquant) : {_e_mir}")

    # ── Enregistrer la version du worker en base pour vérification dashboard ──
    # On crée une table dédiée si elle n'existe pas, puis on UPSERT la version.
    try:
        db_v = pymysql.connect(**DB_CONFIG)
        cur_v = db_v.cursor()
        cur_v.execute("""
            CREATE TABLE IF NOT EXISTS airvs_worker_info (
                id INT PRIMARY KEY DEFAULT 1,
                version VARCHAR(64) NOT NULL,
                demarrage_le DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
                hostname VARCHAR(128) DEFAULT NULL
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
        """)
        cur_v.execute("DELETE FROM airvs_worker_info WHERE id = 1")
        cur_v.execute(
            "INSERT INTO airvs_worker_info (id, version, demarrage_le, hostname) "
            "VALUES (1, %s, NOW(), %s)",
            (WORKER_VERSION, os.uname().nodename if hasattr(os, 'uname') else 'unknown')
        )
        db_v.commit()
        cur_v.close()
        db_v.close()
        print(f"  ✓ Version {WORKER_VERSION} enregistrée dans airvs_worker_info")
    except Exception as e:
        print(f"  ⚠ Impossible d'enregistrer la version en base: {e}")

    # ── Nettoyer les tâches orphelines du run précédent ──
    try:
        db_orph = pymysql.connect(**DB_CONFIG)
        cur_orph = db_orph.cursor()
        # Tâches en_cours dont l'exécution réelle dure plus d'1h = le worker
        # précédent a crashé. Hotfix 2026.11.13-C : critère date_debut_execution
        # (début réel d'exécution) et non date_creation — une tâche créée
        # longtemps avant sa prise en charge ne doit PAS être tuée. Fallback
        # date_creation pour les en_cours antérieures à la migration (colonne NULL).
        cur_orph.execute(
            "UPDATE taches_planifiees SET statut = 'erreur', date_fin = NOW(), "
            "log_resultat = CONCAT(COALESCE(log_resultat, ''), CHAR(10), "
            "'--- [CLEANUP] marquée erreur : en_cours depuis plus de 1h "
            "(worker redémarré pendant l''exécution) ---') "
            "WHERE statut = 'en_cours' AND ("
            "(date_debut_execution IS NOT NULL AND "
            " date_debut_execution < NOW() - INTERVAL 1 HOUR) OR "
            "(date_debut_execution IS NULL AND "
            " date_creation < NOW() - INTERVAL 1 HOUR))"
        )
        nb_orph_cours = cur_orph.rowcount
        # Tâches d'annulation orphelines (types jamais traités)
        placeholders = ','.join(['%s'] * len(TYPES_ORPHELINS_EN_ATTENTE))
        cur_orph.execute(
            f"DELETE FROM taches_planifiees "
            f"WHERE type_action IN ({placeholders}) AND statut = 'en_attente'",
            TYPES_ORPHELINS_EN_ATTENTE
        )
        nb_orph_att = cur_orph.rowcount
        db_orph.commit()
        cur_orph.close()
        db_orph.close()
        if nb_orph_cours or nb_orph_att:
            print(f"  ✓ Nettoyage orphelines : {nb_orph_cours} en_cours->erreur, "
                  f"{nb_orph_att} annulation(s) supprimée(s)")
        else:
            print(f"  ✓ Aucune tâche orpheline")
    except Exception as e:
        print(f"  ⚠ Nettoyage orphelines échoué : {e}")

    # ── Détecter les colonnes optionnelles de songs au démarrage (cache) ──
    try:
        opt_cols = _detecter_colonnes_optionnelles_worker()
        detectees = {k: v for k, v in opt_cols.items() if v}
        if detectees:
            print(f"  ✓ Colonnes optionnelles songs détectées : {detectees}")
        else:
            print(f"  ⚠ Aucune colonne optionnelle songs détectée (sm_weight/rating/play_count/date_played)")
    except Exception as e:
        print(f"  ⚠ Détection colonnes optionnelles échouée au démarrage : {e}")

    # ── 2026.06.30-A : Tables pour l'auto-check Google Sheets ──
    try:
        db_ac = pymysql.connect(**DB_CONFIG)
        cur_ac = db_ac.cursor()
        cur_ac.execute("""
            CREATE TABLE IF NOT EXISTS airvs_auto_check_config (
                id                  INT AUTO_INCREMENT PRIMARY KEY,
                actif               TINYINT      NOT NULL DEFAULT 0,
                frequence           VARCHAR(20)  NOT NULL DEFAULT '2x_jour',
                horaires            JSON         NOT NULL,
                sheets_surveilles   JSON         NOT NULL,
                derniere_execution  DATETIME     NULL,
                prochaine_execution DATETIME     NULL,
                date_creation       DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
        """)
        cur_ac.execute("""
            CREATE TABLE IF NOT EXISTS airvs_notifications (
                id                  INT AUTO_INCREMENT PRIMARY KEY,
                type_notification   VARCHAR(30)  NOT NULL DEFAULT 'nouvelles_lignes',
                sheet_alias         VARCHAR(40)  NOT NULL,
                message             TEXT         NOT NULL,
                lu                  TINYINT      NOT NULL DEFAULT 0,
                date_creation       DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
                INDEX idx_lu (lu),
                INDEX idx_date (date_creation)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
        """)
        cur_ac.execute("""
            CREATE TABLE IF NOT EXISTS airvs_auto_check_snapshots (
                id                      INT AUTO_INCREMENT PRIMARY KEY,
                sheet_alias             VARCHAR(40)  NOT NULL,
                onglet                  VARCHAR(60)  NOT NULL,
                nb_lignes               INT          NOT NULL DEFAULT 0,
                derniere_verification   DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
                UNIQUE INDEX idx_alias_onglet (sheet_alias, onglet)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
        """)
        db_ac.commit()
        cur_ac.close()
        db_ac.close()
        print("  ✓ Tables auto-check créées/vérifiées")
    except Exception as e:
        print(f"  ⚠ Impossible de créer les tables auto-check : {e}")

    # ── Évolution 1 (Piges → Podcasts) : table de suivi des promotions ──
    try:
        db_pp = pymysql.connect(**DB_CONFIG)
        cur_pp = db_pp.cursor()
        cur_pp.execute("""
            CREATE TABLE IF NOT EXISTS airvs_piges_promotions (
                id INT AUTO_INCREMENT PRIMARY KEY,
                task_id INT NULL COMMENT 'Référence vers taches_planifiees.id (NULL tant que la tâche worker n''est pas encore créée)',

                source_date DATE NOT NULL,
                source_file VARCHAR(255) NOT NULL COMMENT 'ex: 14-00.mp3',
                extract_enabled TINYINT DEFAULT 0,
                extract_start TIME NULL,
                extract_duration TIME NULL,

                podcast_id VARCHAR(40) NOT NULL COMMENT 'ID podcast Azuracast #2 (UUID)',
                episode_id VARCHAR(40) NULL COMMENT 'ID épisode créé côté Azuracast (UUID)',
                episode_url VARCHAR(500) NULL,

                title VARCHAR(255) NOT NULL,
                description TEXT,
                episode_number INT NULL,
                season_number INT NULL,
                publish_date DATETIME NOT NULL,
                category VARCHAR(100),
                explicit TINYINT DEFAULT 0,
                artwork_path VARCHAR(255) NULL,

                status ENUM('en_attente', 'en_cours', 'termine', 'erreur') DEFAULT 'en_attente',
                error_message TEXT NULL,

                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                created_by VARCHAR(50),

                INDEX idx_pp_status (status),
                INDEX idx_pp_source_date (source_date)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
        """)
        db_pp.commit()
        cur_pp.close()
        db_pp.close()
        print("  ✓ Table airvs_piges_promotions créée/vérifiée")
    except Exception as e:
        print(f"  ⚠ Impossible de créer la table airvs_piges_promotions : {e}")

    # -- 2026.08.28-B : Table airvs_manquants (pivot 4 flux editoriaux) --
    try:
        db_mq = pymysql.connect(**DB_CONFIG)
        cur_mq = db_mq.cursor()
        cur_mq.execute("""
            CREATE TABLE IF NOT EXISTS airvs_manquants (
              id              INT AUTO_INCREMENT PRIMARY KEY,
              artiste         VARCHAR(500) NOT NULL,
              titre           VARCHAR(500) NOT NULL,
              annee           VARCHAR(10)  DEFAULT NULL,
              album           VARCHAR(500) DEFAULT NULL,
              source          ENUM('prefill_sheets','shazam','animateurs') NOT NULL,
              sheet_alias     VARCHAR(40)  DEFAULT NULL,
              onglet          VARCHAR(60)  DEFAULT NULL,
              semaine         VARCHAR(10)  DEFAULT NULL,
              animateur       VARCHAR(100) DEFAULT NULL,
              origine         VARCHAR(255) DEFAULT NULL,
              statut          ENUM('en_attente','importe','resolu') DEFAULT 'en_attente',
              id_import       INT          DEFAULT NULL,
              resolu_le       DATETIME     DEFAULT NULL,
              date_creation   DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
              UNIQUE INDEX uq_art_titre_src (artiste(255), titre(255), source),
              INDEX idx_statut (statut),
              INDEX idx_source (source)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
        """)
        db_mq.commit()
        cur_mq.close()
        db_mq.close()
        print("  ✓ Table airvs_manquants creee/verifiee")
    except Exception as e:
        print(f"  ⚠ Impossible de creer la table airvs_manquants : {e}")

    # -- 2026.09.28 : Table airvs_maintenance_config (paramétrage purge auto) --
    try:
        db_mc = pymysql.connect(**DB_CONFIG)
        cur_mc = db_mc.cursor()
        cur_mc.execute("""
            CREATE TABLE IF NOT EXISTS airvs_maintenance_config (
                id                      INT PRIMARY KEY DEFAULT 1,
                purge_retention_jours   INT NOT NULL DEFAULT 14,
                purge_auto_active       TINYINT NOT NULL DEFAULT 1,
                purge_interval_secondes INT NOT NULL DEFAULT 21600,
                derniere_purge_le       DATETIME DEFAULT NULL,
                maj_le                  DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
                    ON UPDATE CURRENT_TIMESTAMP,
                CONSTRAINT chk_single_row CHECK (id = 1)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
        """)
        # Insérer la ligne par défaut si elle n'existe pas
        cur_mc.execute(
            "INSERT IGNORE INTO airvs_maintenance_config "
            "(id, purge_retention_jours, purge_auto_active, purge_interval_secondes) "
            "VALUES (1, 14, 1, 21600)"
        )
        db_mc.commit()
        cur_mc.close()
        db_mc.close()
        print("  ✓ Table airvs_maintenance_config creee/verifiee (rétention=14j, auto=ON)")
    except Exception as e:
        print(f"  ⚠ Impossible de creer la table airvs_maintenance_config : {e}")


    # Compteur pour la vérification périodique des créneaux
    dernier_check_couleur = 0
    dernier_check_auto = 0
    dernier_check_auto_validation = 0
    dernier_check_sync_azura_auto = 0
    dernier_check_sync_vps = 0
    dernier_check_synchro_diffusion = 0  # T2 2026.11.22-A : cron quotidien D4-a
    dernier_check_auto_purge = 0  # Lot 21.4-a : auto-purge RETIRED (1x/jour)
    dernier_check_orphelines = 0
    dernier_check_purge_terminees = 0  # 2026.09.28 : purge auto tâches terminées
    dernier_check_nowplaying = 0  # Phase 20.1 : cache nowplaying topbar (10s)
    dernier_check_sequences_regen = 0  # Lot 2026.12.22-A : contrôle auto grille (1x/jour)
    # Cache des IDs de stations à surveiller (config.json, résolu une fois au démarrage)
    _np_station_ids = _lister_stations_pour_nowplaying()
    print(f"[NOWPLAYING] Stations surveillées : {_np_station_ids}")
    while True:
        try:
            # ── Vérification périodique des créneaux PROGRAMMATION_COULEUR ──
            now_ts = time.time()
            if now_ts - dernier_check_couleur >= INTERVALLE_VERIFICATION_COULEUR:
                _verifier_creneaux_programmation_couleur()
                dernier_check_couleur = now_ts

            # ── Phase 20.1 : Cache nowplaying AzuraCast (topbar dashboard) ──
            # Toutes les 10s : fetch /api/nowplaying/{sid} pour chaque station et
            # UPSERT dans airvs_nowplaying_cache. Non bloquant (catch-all).
            if now_ts - dernier_check_nowplaying >= INTERVALLE_NOWPLAYING_CACHE:
                try:
                    _fetch_nowplaying_cache(_np_station_ids)
                except Exception as _npe:
                    print(f"[NOWPLAYING] Erreur boucle : {_npe}")
                dernier_check_nowplaying = now_ts

            # ── Vérification périodique de l'auto-check Google Sheets ──
            if now_ts - dernier_check_auto >= INTERVALLE_AUTO_CHECK:
                _verifier_auto_check_sheets()
                dernier_check_auto = now_ts

            # ── Vérification périodique des auto-validations Pool ──
            if now_ts - dernier_check_auto_validation >= INTERVALLE_AUTO_VALIDATION:
                _verifier_auto_validations()
                dernier_check_auto_validation = now_ts

            # ── Synchronisation automatique AzuraCast (8h-20h, 1x/h) ──
            if now_ts - dernier_check_sync_azura_auto >= INTERVALLE_SYNC_AZURA_AUTO:
                _sync_azura_automatique()
                dernier_check_sync_azura_auto = now_ts

            # ── Lot 21.4-a — auto-purge RETIRED (1x/jour, même plage 8h-20h) ──
            if now_ts - dernier_check_auto_purge >= INTERVALLE_VERIF_AUTO_PURGE:
                _auto_purge_automatique()
                dernier_check_auto_purge = now_ts

            # ── Lot 2026.12.22-A — contrôle auto Séquences (1x/jour, plage
            #    8h-20h, md5-skip : coût quasi nul en régime établi ; le
            #    bouton reste le canal principal — décision exploitant 22/12) ──
            if now_ts - dernier_check_sequences_regen >= INTERVALLE_VERIF_SEQUENCES:
                try:
                    _sequences_regen_automatique()
                except Exception as _sre:
                    print(f"[SEQUENCES AUTO] Erreur boucle : {_sre}")
                dernier_check_sequences_regen = now_ts

            # ── Synchronisation automatique VPS (toutes les 5 min) ──
            if now_ts - dernier_check_sync_vps >= INTERVALLE_SYNC_VPS:
                _sync_vps_automatique()
                dernier_check_sync_vps = now_ts

            # ── T2 — cron quotidien SYNCHRO_DIFFUSION (D4-a, actif en config) ──
            if now_ts - dernier_check_synchro_diffusion >= INTERVALLE_VERIF_SYNCHRO_DIFFUSION:
                _verifier_synchro_diffusion()
                dernier_check_synchro_diffusion = now_ts

            # ── Nettoyage périodique des tâches orphelines (toutes les heures) ──
            if now_ts - dernier_check_orphelines >= INTERVALLE_CLEANUP_ORPHELINES:
                try:
                    _oc = pymysql.connect(**DB_CONFIG)
                    _occ = _oc.cursor()
                    # Hotfix 2026.11.13-C : même critère que le cleanup de
                    # démarrage (date_debut_execution, fallback date_creation).
                    _occ.execute(
                        "UPDATE taches_planifiees SET statut = 'erreur', date_fin = NOW(), "
                        "log_resultat = CONCAT(COALESCE(log_resultat, ''), CHAR(10), "
                        "'--- [CLEANUP] marquée erreur : en_cours depuis plus de 1h "
                        "(worker redémarré pendant l''exécution) ---') "
                        "WHERE statut = 'en_cours' AND ("
                        "(date_debut_execution IS NOT NULL AND "
                        " date_debut_execution < NOW() - INTERVAL 1 HOUR) OR "
                        "(date_debut_execution IS NULL AND "
                        " date_creation < NOW() - INTERVAL 1 HOUR))"
                    )
                    nb_ec = _occ.rowcount
                    _ph = ','.join(['%s'] * len(TYPES_ORPHELINS_EN_ATTENTE))
                    _occ.execute(
                        f"DELETE FROM taches_planifiees "
                        f"WHERE type_action IN ({_ph}) AND statut = 'en_attente'",
                        TYPES_ORPHELINS_EN_ATTENTE
                    )
                    nb_ea = _occ.rowcount
                    _oc.commit()
                    _occ.close()
                    _oc.close()
                    if nb_ec or nb_ea:
                        print(f"[CLEANUP] {nb_ec} en_cours->erreur, {nb_ea} orpheline(s) supprimée(s)")
                except Exception:
                    pass
                dernier_check_orphelines = now_ts

            # ── Purge auto des tâches terminées/erronées (toutes les 6h par défaut) ──
            # 2026.09.28 : corrige le bug "table taches_planifiees grossit indéfiniment"
            # La fonction lit elle-même la rétention depuis airvs_maintenance_config.
            if now_ts - dernier_check_purge_terminees >= INTERVALLE_PURGE_TERMINEES:
                try:
                    purger_anciennes_taches()
                    # Mettre à jour le timestamp de dernière exécution
                    _pc = pymysql.connect(**DB_CONFIG)
                    _pcc = _pc.cursor()
                    _pcc.execute(
                        "UPDATE airvs_maintenance_config "
                        "SET derniere_purge_le = NOW() WHERE id = 1"
                    )
                    _pc.commit()
                    _pcc.close()
                    _pc.close()
                except Exception as _pe:
                    print(f"[PURGE AUTO] Exception boucle : {_pe}")
                dernier_check_purge_terminees = now_ts

            db = pymysql.connect(**DB_CONFIG)
            cursor = db.cursor(pymysql.cursors.DictCursor)
            query = (
                "SELECT * FROM taches_planifiees "
                "WHERE statut = 'en_attente' "
                "AND type_action IN ('COPIE_FICHIERS', 'COPIE_SHEETS', 'PREFILL_SHEETS', "
                "    'CREER_PLAYLIST_AZURA', 'IMPORT_M3U_PLAYLIST', 'SYNC_PLAYLISTS_CACHE', "
                "    'SYNC_AZURA_STATUS', 'PROGRAMMATION_COULEUR', "
                "    'IMPORT_SHEETS_COULEUR', 'VALIDATION_POOL_SHEETS', "
                "    'AUTO_CHECK_SHEETS', 'SYNC_GRILLE_WEB', 'BULK_SCHEDULE', "
                "    'GRILLE_EDITORIALE_AZURA', "
                "    'AUDIENCE_GET_DATA', 'PIGE_LIST', 'PIGE_EXTRACT', "
                "    'PIGE_PROMOTE_PODCAST', 'PODCASTS_LIST', 'PODCASTS_EPISODES', "
                "    'SHAZAM_SYNC_SHEET', 'SYNC_VPS_SOUMISSIONS', 'SYNC_VPS_SHAZAM_EXT', "
                "    'IMPORT_MASSE', 'SUSPECT_REJECT', "
                "    'AZURA_REMOVE_FROM_PLAYLIST', "  # Phase 1 — module Rotation éditoriale
                "    'AZURA_REMOVE_FROM_PLAYLIST_BATCH', "  # Phase 2 — retrait batch
                "    'GET_MEDIA_PLAYLISTS', "  # Phase 1 améliorée — dropdown playlists
                "    'GET_BATCH_MEDIA_PLAYLISTS', "  # Phase 1.5 — affichage playlists push preview
                "    'AZURA_DELETE_MEDIA', "  # Phase 3 — suppression définitive d'un média
                "    'AZURA_DELETE_MEDIA_BATCH', "  # Phase 17 — suppression définitive batch
                "    'AZURA_MOVE_MEDIA', "  # Lot 21.2 R2 — REALIGNEMENT 30/11 : hotfix 25/11 appliqué en production mais jamais commité
                "    'AZURA_EMPTY_PLAYLIST', "  # Lot 21.2 R4 — REALIGNEMENT 30/11 idem
                "    'AZURA_RENAME_MEDIA', "  # Lot 21.2 R5 — REALIGNEMENT 30/11 idem
                "    'AZURA_MOVE_MEDIA_BATCH', "  # Lot 2026.11.30-A — déplacement batch (panneau Programmation)
                "    'IMPORT_M3U_RETRY', "  # Phase 19.1 — A1 : retry différé import M3U
                "    'ROTATION_PREVIEW', "  # Phase 21.3 — candidats au retrait (sans exécuter)
                "    'ROTATION_EXECUTE', "  # Phase 21.3 — rotation validée (soft par défaut)
                "    'MAPPING_BOOTSTRAP', "  # Phase 21.3 — remplissage cache mapping_radiodj_azura
                "    'SYNCHRO_DIFFUSION', "  # T2 2026.11.22-A — compteurs RadioDJ depuis history AzuraCast
                "    'AUTO_PURGE_RETIRED', "  # Lot 21.4-a — auto-purge soft RETIRED > seuil
                "    'METADATA_UPDATE', "  # 21.7 P2 — modal édition média (SQL puis PUT delta)
                "    'SEQUENCES_REGEN') "  # Lot 2026.12.22-A — onglet Séquences (grille .liq en cache)
                # Phase 19.1 — A1 : respecter date_planifiee pour les tâches différées
                # (IMPORT_M3U_RETRY programmé 60s plus tard). Les tâches sans date_planifiee
                # sont immédiatement éligibles (comportement historique préservé).
                "AND (date_planifiee IS NULL OR date_planifiee <= NOW()) "
                # Phase 21.1 — GF1 : priorité interactifs > autres > crons de fond
                + _ordre_priorite_sql(_lire_config_automation().get('priorite_fond'))
            )
            cursor.execute(query)
            tache = cursor.fetchone()

            if tache:
                tache_id = tache['id']
                parametres = json.loads(tache['parametres']) if tache['parametres'] else {}

                cursor.execute(
                    "UPDATE taches_planifiees SET statut = 'en_cours', "
                    "date_debut_execution = NOW() WHERE id = %s",
                    (tache_id,)
                )
                db.commit()
                cursor.close()
                db.close()

                type_action = tache['type_action']
                print(f"Tâche {tache_id} ({type_action}) interceptée.")

                task_exception = None
                try:
                    if type_action == 'PREFILL_SHEETS':
                        executer_prefill_sheets(tache_id, parametres)
                    elif type_action == 'COPIE_SHEETS':
                        executer_copie_sheets(tache_id, parametres)
                    elif type_action == 'CREER_PLAYLIST_AZURA':
                        executer_creer_playlist_azura(tache_id, parametres)
                    elif type_action == 'IMPORT_M3U_PLAYLIST':
                        executer_import_m3u_playlist(tache_id, parametres)
                    elif type_action == 'IMPORT_M3U_RETRY':
                        # Phase 19.1 — A1 : retry différé pour fichiers non résolus
                        executer_import_m3u_retry(tache_id, parametres)
                    elif type_action == 'SYNC_PLAYLISTS_CACHE':
                        executer_sync_playlists_cache(tache_id, parametres)
                    elif type_action == 'SYNC_AZURA_STATUS':
                        executer_sync_azura_status(tache_id, parametres)
                    elif type_action == 'PROGRAMMATION_COULEUR':
                        executer_programmation_couleur(tache_id, parametres)
                    elif type_action == 'IMPORT_SHEETS_COULEUR':
                        executer_import_sheets_couleur(tache_id, parametres)
                    elif type_action == 'VALIDATION_POOL_SHEETS':
                        executer_validation_pool_sheets(tache_id, parametres)
                    elif type_action == 'AUTO_CHECK_SHEETS':
                        executer_auto_check_sheets(tache_id, parametres)
                    elif type_action == 'SYNC_GRILLE_WEB':
                        executer_sync_grille_web(tache_id, parametres)
                    elif type_action == 'BULK_SCHEDULE':
                        executer_bulk_schedule(tache_id, parametres)
                    elif type_action == 'GRILLE_EDITORIALE_AZURA':
                        executer_grille_editoriale_azura(tache_id, parametres)
                    elif type_action == 'AUDIENCE_GET_DATA':
                        executer_audience_get_data(tache_id, parametres)
                    elif type_action == 'PIGE_LIST':
                        executer_pige_list(tache_id, parametres)
                    elif type_action == 'PIGE_EXTRACT':
                        executer_pige_extract(tache_id, parametres)
                    elif type_action == 'PIGE_PROMOTE_PODCAST':
                        executer_pige_promote_podcast(tache_id, parametres)
                    elif type_action == 'PODCASTS_LIST':
                        executer_podcasts_list(tache_id, parametres)
                    elif type_action == 'PODCASTS_EPISODES':
                        executer_podcasts_episodes(tache_id, parametres)
                    elif type_action == 'SHAZAM_SYNC_SHEET':
                        executer_shazam_sync_sheet(tache_id, parametres)
                    elif type_action == 'SYNC_VPS_SOUMISSIONS':
                        executer_sync_vps_soumissions(tache_id, parametres)
                    elif type_action == 'SYNC_VPS_SHAZAM_EXT':
                        executer_sync_vps_shazam_externe(tache_id, parametres)
                    elif type_action == 'IMPORT_MASSE':
                        if IMPORT_MASSE_MODULE_DISPONIBLE:
                            executer_import_masse(
                                tache_id, parametres,
                                _worker_ctx={
                                    'logger': logger,
                                    'windows_vers_linux': windows_vers_linux,
                                }
                            )
                        else:
                            logger(tache_id, "ERREUR : module import_masse.py non disponible.")
                            raise RuntimeError("Module import_masse.py non disponible")
                    elif type_action == 'AZURA_REMOVE_FROM_PLAYLIST':
                        executer_azura_remove_from_playlist(tache_id, parametres)
                    elif type_action == 'AZURA_REMOVE_FROM_PLAYLIST_BATCH':
                        executer_azura_remove_from_playlist_batch(tache_id, parametres)
                    elif type_action == 'AZURA_DELETE_MEDIA':
                        executer_azura_delete_media(tache_id, parametres)
                    elif type_action == 'AZURA_DELETE_MEDIA_BATCH':
                        executer_azura_delete_media_batch(tache_id, parametres)
                    elif type_action == 'AZURA_MOVE_MEDIA':
                        # Lot 21.2 (R2) — déplacement entre playlists
                        executer_azura_move_media(tache_id, parametres)
                    elif type_action == 'AZURA_EMPTY_PLAYLIST':
                        # Lot 21.2 (R4) — vidage de playlist
                        executer_azura_empty_playlist(tache_id, parametres)
                    elif type_action == 'AZURA_RENAME_MEDIA':
                        # Lot 21.2 (R5) — renommage/déplacement fichier
                        executer_azura_rename_media(tache_id, parametres)
                    elif type_action == 'AZURA_MOVE_MEDIA_BATCH':
                        # Lot 2026.11.30-A — déplacement batch (panneau Programmation)
                        executer_azura_move_media_batch(tache_id, parametres)
                    elif type_action == 'GET_MEDIA_PLAYLISTS':
                        executer_get_media_playlists(tache_id, parametres)
                    elif type_action == 'GET_BATCH_MEDIA_PLAYLISTS':
                        executer_get_batch_media_playlists(tache_id, parametres)
                    elif type_action == 'SUSPECT_REJECT':
                        executer_suspect_reject(tache_id, parametres)
                    elif type_action == 'ROTATION_PREVIEW':
                        # Phase 21.3 — candidats au retrait (sans exécuter)
                        executer_rotation_preview(tache_id, parametres)
                    elif type_action == 'ROTATION_EXECUTE':
                        # Phase 21.3 — rotation validée (soft par défaut)
                        executer_rotation_execute(tache_id, parametres)
                    elif type_action == 'MAPPING_BOOTSTRAP':
                        # Phase 21.3 — remplissage cache mapping_radiodj_azura
                        executer_mapping_bootstrap(tache_id, parametres)
                    elif type_action == 'AUTO_PURGE_RETIRED':
                        # Lot 21.4-a — auto-purge soft RETIRED > seuil
                        # (observation/execution relu à l'exécution)
                        executer_auto_purge_retired(tache_id, parametres)
                    elif type_action == 'SYNCHRO_DIFFUSION':
                        # T2 2026.11.22-A — compteurs RadioDJ depuis history AzuraCast
                        executer_synchro_diffusion(tache_id, parametres)
                    elif type_action == 'METADATA_UPDATE':
                        # 21.7 P2 — modal édition média (SQL songs puis
                        # PUT AzuraCast delta, statuts par canal)
                        executer_metadonnees_update(tache_id, parametres)
                    elif type_action == 'SEQUENCES_REGEN':
                        # Lot 2026.12.22-A — export .liq → grille en cache
                        # (lecture pure, gel créneaux/séquences/jingles)
                        executer_sequences_regen(tache_id, parametres)
                    else:
                        executer_copie(tache_id, parametres)
                except Exception as exc:
                    # Ne pas laisser la tâche en 'en_cours' à jamais : on logge et on marque 'erreur'
                    task_exception = exc
                    try:
                        logger(tache_id, f"!!! EXCEPTION FATALE pendant l'exécution: "
                                         f"{type(exc).__name__}: {exc}")
                    except Exception:
                        print(f"[Tâche {tache_id}] Exception fatale: {type(exc).__name__}: {exc}")
                    print(f"Tâche {tache_id} a levé une exception: {exc}")

                db = pymysql.connect(**DB_CONFIG)
                cursor = db.cursor()
                if task_exception is None:
                    # Vérifier si la tâche s'est terminée par une annulation push
                    # (le log contient "=== ANNULÉ ===" dans ce cas)
                    cursor.execute(
                        "SELECT log_resultat FROM taches_planifiees WHERE id = %s",
                        (tache_id,)
                    )
                    row = cursor.fetchone()
                    _log_text = row[0] if row and row[0] else ''
                    if '=== ANNULÉ ===' in _log_text:
                        cursor.execute(
                            "UPDATE taches_planifiees SET statut = 'annule', date_fin = NOW() WHERE id = %s",
                            (tache_id,)
                        )
                        print(f"Tâche {tache_id} annulée.")
                    else:
                        cursor.execute(
                            "UPDATE taches_planifiees SET statut = 'termine', date_fin = NOW() WHERE id = %s",
                            (tache_id,)
                        )
                        print(f"Tâche {tache_id} terminée.")
                else:
                    # 1. Logger le message d'erreur proprement (logger() utilise une
                    #    requête paramétrée → pas de problème d'apostrophes)
                    try:
                        logger(tache_id, f"\n!!! TÂCHE MARQUÉE EN ERREUR: "
                                         f"{type(task_exception).__name__}: {task_exception}")
                    except Exception:
                        pass
                    # 2. UPDATE simple sans embed le message (déjà loggé ci-dessus)
                    cursor.execute(
                        "UPDATE taches_planifiees "
                        "SET statut = 'erreur', date_fin = NOW() "
                        "WHERE id = %s",
                        (tache_id,)
                    )
                db.commit()
                cursor.close()
                db.close()
                print(f"Tâche {tache_id} {'terminée' if task_exception is None else 'marquée en erreur'}.")
            else:
                cursor.close()
                db.close()
                time.sleep(2)

        except pymysql.Error as e:
            print(f"Erreur SQL: {e}. Nouvelle tentative dans 5s...")
            time.sleep(5)
        except Exception as e:
            print(f"Erreur inattendue: {e}. Nouvelle tentative dans 5s...")
            time.sleep(5)


if __name__ == "__main__":
    main()
