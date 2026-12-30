# ==============================================================================
# FICHIER DE DEPLOIEMENT - AIRVS Dashboard v2
# Date     : 2026-09-29
# Contexte : Fix grille editoriale - pre-remplissage AzuraCast
# Probleme : Flask (Windows, sans internet) -> urlopen timeout
# Solution : Router via worker Ubuntu (taches_planifiees)
# Changt.  : GRILLE_EDITORIALE_POLL_TIMEOUT = 60
# Dest.    : Windows (Flask) -> airvs_dashboard_v2/config.py
# ==============================================================================

"""config.py — Constantes partagees du dashboard AIRVS.

Extraites de app.py pour eviter les imports circulaires lors de la
migration vers Flask Blueprints (Phase 1.1).

Ce fichier est importe par app.py et par les blueprints.
Il ne contient aucune logique Flask (pas de `app`, pas de `@app.route`).
"""

import os
import sys
import hashlib
import subprocess as sp
from dotenv import load_dotenv

# Charger les variables d'environnement depuis le fichier .env
load_dotenv()


# ═══════════════════════════════════════════════════════════════════════
# Chemins de base
# ═══════════════════════════════════════════════════════════════════════

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
LOG_DIR = os.path.join(BASE_DIR, "logs")
LOG_FILE = os.path.join(BASE_DIR, "logs", "sync_log.txt")
UPLOAD_FOLDER = os.path.join(BASE_DIR, "uploads")
CONFIG_JSON_PATH = os.path.join(BASE_DIR, "config.json")
FLUX_CONFIG_PATH = os.path.join(BASE_DIR, "flux_radio.json")

# Creation des dossiers de travail (idempotent)
os.makedirs(LOG_DIR, exist_ok=True)
os.makedirs(UPLOAD_FOLDER, exist_ok=True)


# ═══════════════════════════════════════════════════════════════════════
# Serveur Flask
# ═══════════════════════════════════════════════════════════════════════

HOST = '0.0.0.0'
PORT = 5000


# ═══════════════════════════════════════════════════════════════════════
# Authentification
# ═══════════════════════════════════════════════════════════════════════

MOT_DE_PASSE_HASH = hashlib.sha256(
    os.getenv('MOT_DE_PASSE_AIRVS', '').encode()
).hexdigest()

API_TOKEN = os.getenv('API_TOKEN', 'changeme_default_token_please_override')


# ═══════════════════════════════════════════════════════════════════════
# Reseau local (machine Debian + bridge)
# ═══════════════════════════════════════════════════════════════════════

DEBIAN_3_IP = '192.168.1.30'
DEBIAN_3_SSH_USER = 'sebastien'


# ═══════════════════════════════════════════════════════════════════════
# Anti-flash fenetre console sous Windows
# ═══════════════════════════════════════════════════════════════════════
# Sur Windows, chaque appel a subprocess.run(["ssh", ...]) ouvre
# brievement une fenetre console noire. CREATE_NO_WINDOW (0x08000000)
# masque ces fenetres. Sur Linux/Mac, on passe 0 (valeur neutre).

_SUBPROCESS_CREATIONFLAGS = (
    getattr(sp, "CREATE_NO_WINDOW", 0) if sys.platform == "win32" else 0
)


# ═══════════════════════════════════════════════════════════════════════
# Flux radio
# ═══════════════════════════════════════════════════════════════════════

FLUX_BRIDGE_PATH = "/home/sebastien/radio_bridge/monitoring/stream12"  # Chemin sur Debian 3 (acces via SSH)

# ═══════════════════════════════════════════════════════════════════════
# Multi-stations monitoring (Pont AzuraCast -> RadioDJ)
# Phase 1 (2026-10-29) : config statique des 2 streams monitorés.
# Phase 2 future : remplacer par un fichier JSON externe modifiable via UI.
# ═══════════════════════════════════════════════════════════════════════
MONITORING_STREAMS = {
    "stream12": {
        "label":    "Station 7",
        "flux_url": "https://icecast-vps-ovh.airvs.fr/stream12",
        "color":    "#1DB954",
        "hosts": {
            "dell": {
                "ssh_host":     "192.168.1.30",
                "ssh_user":     "sebastien",
                "service_name": "airvs-monitor-stream12.service",
                "m3u_dir":      "/home/sebastien/radio_bridge/monitoring/stream12",
            },
            "k53sc": {
                "ssh_host":     "192.168.1.37",
                "ssh_user":     "ubuntu",
                "service_name": "airvs-monitor-stream12.service",
                "m3u_dir":      "/srv/radio_bridge/monitoring/stream12",
            },
        },
    },
    "stream6": {
        "label":    "Station 6",
        "flux_url": "https://icecast-vps-ovh.airvs.fr/stream6",
        "color":    "#3498DB",
        "hosts": {
            "dell": {
                "ssh_host":     "192.168.1.30",
                "ssh_user":     "sebastien",
                "service_name": "airvs-monitor-stream6.service",
                "m3u_dir":      "/home/sebastien/radio_bridge/monitoring/stream6",
            },
            "k53sc": {
                "ssh_host":     "192.168.1.37",
                "ssh_user":     "ubuntu",
                "service_name": "airvs-monitor-stream6.service",
                "m3u_dir":      "/srv/radio_bridge/monitoring/stream6",
            },
        },
    },
}
MONITORING_DEFAULT_STREAM = "stream12"
MONITORING_DEFAULT_HOST = {
    "stream12": "dell",
    "stream6":  "k53sc",
}


# ═══════════════════════════════════════════════════════════════════════
# Grille editoriale
# ═══════════════════════════════════════════════════════════════════════

JOURS_MAP = {
    1: 'lundi', 2: 'mardi', 3: 'mercredi', 4: 'jeudi',
    5: 'vendredi', 6: 'samedi', 7: 'dimanche',
}

JOURS_LABELS = {
    1: 'Lundi', 2: 'Mardi', 3: 'Mercredi', 4: 'Jeudi',
    5: 'Vendredi', 6: 'Samedi', 7: 'Dimanche',
}

JOURS_LABELS_COURTS = {
    1: 'Lun', 2: 'Mar', 3: 'Mer', 4: 'Jeu',
    5: 'Ven', 6: 'Sam', 7: 'Dim',
}

PALETTE_AIRVS = [
    '#1DB954',  # vert Spotify
    '#E22165',  # rose
    '#F39C12',  # orange
    '#3498DB',  # bleu
    '#9B59B6',  # violet
    '#1ABC9C',  # turquoise
    '#E74C3C',  # rouge
    '#34495E',  # gris-bleu fonce
    '#F1C40F',  # jaune
    '#16A085',  # vert fonce
]


def _ge_to_min(t):
    """Convertit 'HH:MM' en minutes depuis minuit."""
    h, m = map(int, t.split(':'))
    return h * 60 + m


def _ge_times_overlap(s1, e1, s2, e2):
    """Detecte si deux intervalles horaires se chevauchent.
    Gere les blocs traversant minuit (fin < debut -> +24h sur la fin).
    """
    s1m, e1m = _ge_to_min(s1), _ge_to_min(e1)
    s2m, e2m = _ge_to_min(s2), _ge_to_min(e2)
    if e1m <= s1m:
        e1m += 24 * 60
    if e2m <= s2m:
        e2m += 24 * 60
    return not (e1m <= s2m or e2m <= s1m)


# ═══════════════════════════════════════════════════════════════════════
# Piges
# ═══════════════════════════════════════════════════════════════════════

PIGES_BASE_PATH = "/var/www/pige"

# Multi-sources piges (depuis 2026-09-17 — station6 migrée vers cron+ffmpeg).
# Map : nom de source (utilisé côté frontend + worker) → chemin absolu sur le VPS OVH 1.
# Le frontend construit les URLs HTTP comme : https://pige.airvs.fr{path_prefix}/{date}/{file}
# où path_prefix est :
#   - '' pour la radio principale (fichiers à la racine de /var/www/pige)
#   - '/azuracast6' pour la station6 (sous-dossier /var/www/pige/azuracast6)
PIGES_BASE_PATHS = {
    'radio': '/var/www/pige',
    'station6': '/var/www/pige/azuracast6',
}

# Préfixe HTTP pour chaque source (servi par le vhost nginx pigeon.airvs.fr
# qui a root=/var/www/pige + autoindex on, donc les sous-dossiers sont publics).
PIGES_HTTP_PREFIXES = {
    'radio': '',
    'station6': '/azuracast6',
}


# ═══════════════════════════════════════════════════════════════════════
# Push AzuraCast
# ═══════════════════════════════════════════════════════════════════════

PUSH_LIMIT_HARDCAP = 500


# ═══════════════════════════════════════════════════════════════════════
# Tiroirs de reception MP3 (Inbox)
# ═══════════════════════════════════════════════════════════════════════

INBOX_FOLDERS = {
    "inbox_1": {
        "path": r"K:\projet_radio\Musique\en_cours",
        "id_subcat": 244,
        "id_genre": 452
    },
    "inbox_2": {
        "path": r"D:\projet_radio\Musique\en_cours",
        "id_subcat": 244,
        "id_genre": 452
    },
    "inbox_local": {
        "path": UPLOAD_FOLDER,
        "id_subcat": 244,
        "id_genre": 452
    }
}


# ═══════════════════════════════════════════════════════════════════════
# AzuraCast API
# ═══════════════════════════════════════════════════════════════════════

AZURA_API_URL = os.getenv('AZURA_API_URL', 'https://azuracast.2026.airvs.fr/api/station/7/files')
AZURA_API_KEY = os.getenv('AZURA_API_KEY', '7be19245f5a0421a:2f674f95a015b917db69cb116c6a1809')
AZURA_MEDIA_BASE = os.getenv('AZURA_MEDIA_BASE', '/home/sebastien/music_azuracast6_7')


# ═══════════════════════════════════════════════════════════════════════
# Piges (artwork)
# ═══════════════════════════════════════════════════════════════════════

PIGES_ARTWORK_WINDOWS_DIR = os.getenv('PIGES_ARTWORK_WINDOWS_DIR', r"U:\airvs_artwork")


# ═══════════════════════════════════════════════════════════════════════
# Worker
# ═══════════════════════════════════════════════════════════════════════

WORKER_VERSION_ATTENDUE = os.getenv('WORKER_VERSION_ATTENDUE', '2026.12.30-D')  # 2026.12.30-D : publication du planning. Precedemment : 2026.12.29-D : retrait de l'ancien outil Programmation avancee. Precedemment : 2026.12.25-B : horloge 24 h + thème sombre + garde générateur (lot 2026.12.25-B). Historique : 2026.12.22-A : onglet Séquences — export Liquidsoap en lecture pure (serveur dédié OVH), grille en cache airvs_sequences_cache, tâche SEQUENCES_REGEN + contrôle auto 1x/jour 8h-20h md5-skip (lot 2026.12.22-A). 2026.12.17-A : promotion multi-heures piges→podcast (Début/Fin en heures réelles, concat fichiers horaires, garde-fou taille — lot 2026.12.17-A). 2026.11.28-A : FIX propagation AzuraCast (lecture obligatoire avant PUT, re-résolution si média 404, custom_fields en chaînes — HTTP 500 TypeError tâche #46969). 2026.11.27-A : HOTFIX genre (colonne songs.genre inexistante — RadioDJ v2 = songs.id_genre → table genre ; modal Métadonnées). 2026.11.26-A : 21.7 P2 tâche METADATA_UPDATE (modal édition média, SQL d'abord puis PUT delta par canal). 2026.11.25-A : Lot 21.2 : opérations retour (R2 move inter-playlists, R4 vidage playlist, R5 renommage fichier) + résolution media_id mutualisée (cache mapping). 2026.11.24-B : 21.4-a : auto-purge RETIRED (cron 1x/j + GF4, observation/execution, garde resync REMOVED). Historique : 2026.11.23-A (D4-a bis : cycle quotidien SYNCHRO_DIFFUSION avec rattrapage au démarrage), 2026.11.22-A (T2 SYNCHRO_DIFFUSION), + Phase 21.3 : rotation éditoriale (mapping + preview/execute) + regen miroir, C : hotfix cleanup orphelines


# ═══════════════════════════════════════════════════════════════════════
# Bulk Schedule (AzuraCast)
# ═══════════════════════════════════════════════════════════════════════

BULK_SCHEDULE_MAX_PLAYLISTS = 50
BULK_SCHEDULE_POLL_TIMEOUT = 180  # secondes max pour attendre le worker

GRILLE_EDITORIALE_POLL_TIMEOUT = 60  # secondes max pour attendre le worker (grille éditoriale)


# ═══════════════════════════════════════════════════════════════════════
# Validation des suspects (E1)
# ═══════════════════════════════════════════════════════════════════════

# Dossier contenant les fichiers suspects (sur Debian, monte U:\)
# Convention : sous-dossier 'suspects' du dossier d'import.
SUSPECTS_DIR = os.getenv('SUSPECTS_DIR', r'U:\Musique\import\suspects')

# Base du dossier FolderSync sur E:\ (disque local Windows)
# Chemin Windows reel (physique sur disque).
# Le worker Ubuntu voit le meme dossier via SSHFS en /mnt/projet_radio3/Musique
# car DOSSIERS_A_IGNORER={"projet_radio"} dans windows_vers_linux() absorbe
# la difference entre K:\projet_radio\Musique et E:\Musique.
# RadioDJ surveille ce dossier pour importer les nouveaux fichiers.
FOLDERSYNC_WINDOWS_BASE = os.getenv('FOLDERSYNC_WINDOWS_BASE', r'K:\projet_radio\Musique')

# Chemin vers mp3gain.exe sur le dashboard Windows.
# Si 'mp3gain' (defaut), il sera cherche dans le PATH systeme.
# Sinon, specifier le chemin complet, ex: r'C:\Outils\mp3gain\mp3gain.exe'
MP3GAIN_PATH = os.getenv('MP3GAIN_PATH', 'mp3gain')
