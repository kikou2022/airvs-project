"""Blueprint player — routes du lecteur AIRVS, archives M3U, flux radio, proxy audience.

Contient :
  - Statut et contrôle du service monitoring (start/stop/restart/journal)
  - Lecture et export des archives M3U et du flux actif
  - Relance du flux via SSH (systemctl restart)
  - Proxy audience temps réel et historique (délégation au worker Ubuntu)
  - Helper générique _worker_task_proxy (insertion tâche + polling)
  - Lot 2026.12.29-A : sonde d'état en arrière-plan (cache) +
    /api/monitoring/etat instantané (zéro SSH côté navigateur)

Phase 1 multi-stations (2026-10-29) :
  - Toutes les routes acceptent un paramètre optionnel <stream_id>
    (défaut = MONITORING_DEFAULT_STREAM = "stream12" pour compat ascendante)
  - Les routes sans <stream_id> continuent de fonctionner comme avant
  - Les routes avec <stream_id> (ex: /api/flux_status/stream6) utilisent
    la config correspondante depuis MONITORING_STREAMS (config.py)
"""

import json
import os
import re
import threading
import time

import pymysql
import subprocess as sp
from datetime import date, datetime
from flask import Blueprint, Response, jsonify, request

from config import (
    FLUX_BRIDGE_PATH,
    DEBIAN_3_IP, DEBIAN_3_SSH_USER,
    MONITORING_STREAMS, MONITORING_DEFAULT_STREAM, MONITORING_DEFAULT_HOST,
    _SUBPROCESS_CREATIONFLAGS,
)
from utils import get_db_connection, _ssh_debian3, _ssh_generic
from blueprints.auth import login_requis
from pathlib import Path as _Path
import json as _json
import logging as _logging2
_logging2 = _logging2.getLogger(__name__)

player_bp = Blueprint('player', __name__)

# Lot 2026.12.27-A — résilience SSH du monitoring player (CR du lot) :
# garde « stopped » sur relancer_flux, timeout paramétrable du journal (30 s),
# message « Stream arrêté » actionnable, option « ⛔ Arrêté » dans le dropdown.
# Lot 2026.12.28-A — visibilité des onglets + bascule robuste (CR du lot) :
# systemctl en 25 s avec garde is-active (anti-faux-échec/anti-rollback),
# volume ALSA en 1 seule commande SSH, route /api/monitoring/overview.
PLAYER_BP_VERSION = "2026.12.28-A"


# ═══════════════════════════════════════════
# Helpers multi-stations
# ═══════════════════════════════════════════

# Phase 2 (2026-10-29) : fichier d'assignment externe (modifiable via UI)
_ASSIGNMENT_FILE = _Path(__file__).resolve().parent.parent / "monitoring_assignment.json"

def _read_assignment():
    """Lit l'assignment courant depuis monitoring_assignment.json."""
    try:
        if _ASSIGNMENT_FILE.exists():
            with open(_ASSIGNMENT_FILE, 'r', encoding='utf-8') as f:
                return _json.load(f)
    except Exception as e:
        _logging2.warning(f"Erreur lecture assignment: {e}")
    return dict(MONITORING_DEFAULT_HOST)

def _write_assignment(assignment):
    """Écrit l'assignment dans monitoring_assignment.json."""
    try:
        with open(_ASSIGNMENT_FILE, 'w', encoding='utf-8') as f:
            _json.dump(assignment, f, indent=2)
    except Exception as e:
        _logging2.error(f"Erreur écriture assignment: {e}")

def _get_stream_config(stream_id=None):
    """Retourne la config du stream donné (host assigné inclus), ou le stream par défaut."""
    sid = stream_id or MONITORING_DEFAULT_STREAM
    stream = MONITORING_STREAMS.get(sid)
    if not stream:
        return None
    # Lire l'assignment courant pour savoir quel host est actif
    assignment = _read_assignment()
    host_key = assignment.get(sid, MONITORING_DEFAULT_HOST.get(sid, "dell"))

    # Option C (2026-10-30) : si le stream est "stopped", retourner une config minimale
    if host_key == "stopped":
        return {
            "label":        stream["label"],
            "flux_url":     stream["flux_url"],
            "color":        stream["color"],
            "ssh_host":     None,
            "ssh_user":     None,
            "service_name": None,
            "m3u_dir":      None,
            "host_key":     "stopped",
        }

    host_config = stream.get("hosts", {}).get(host_key)
    if not host_config:
        return None
    # Retourner un dict plat (compatible avec le code existant)
    return {
        "label":        stream["label"],
        "flux_url":     stream["flux_url"],
        "color":        stream["color"],
        "ssh_host":     host_config["ssh_host"],
        "ssh_user":     host_config["ssh_user"],
        "service_name": host_config["service_name"],
        "m3u_dir":      host_config["m3u_dir"],
        "host_key":     host_key,
    }


def _ssh_stream(s, cmd, timeout=10):
    if not s.get("ssh_host"):
        # Lot 2026.12.27-A : message actionnable (avant : « Stream arrêté » sec,
        # sans dire comment réactiver — l'exploitant a dû éditer le JSON à la main).
        return -1, "", ("Stream arrêté (assignment « stopped ») — réactivez-le "
                        "via le sélecteur d'hôte du panneau monitoring")
    """SSH vers la machine du stream config s (timeout paramétrable)."""
    return _ssh_generic(s['ssh_user'], s['ssh_host'], cmd, timeout=timeout)


def _ssh_cat_file_stream(s, remote_path):
    if not s.get("ssh_host"):
        return ""
    """Lit un fichier sur la machine du stream via SSH."""
    rc, stdout, _ = _ssh_stream(s, f"cat '{remote_path}' 2>/dev/null")
    return stdout if rc == 0 else ""


# ════════════════════════════════════════════════════════════════
# Lot 2026.12.28-A — bascule robuste + volume 1 SSH + overview
# (retours exploitant du 28/12/2026 sur le lot 27-A : timeout SSH au
# démarrage sur dell alors que le monitoring finit par se lancer ;
# bascule lente et opaque ; NetworkError sur le volume ; visibilité
# des onglets de station)
# ════════════════════════════════════════════════════════════════

SSH_TIMEOUT_LECTURE = 10    # lectures rapides (statut, cat, is-active)
SSH_SYSTEMCTL_TIMEOUT = 25  # systemctl start/stop/restart : la machine dell
                            # (.30) chargée peut dépasser 10 s alors que
                            # l'opération finit par réussir (retour 28/12)


def _host_label(host_key):
    """Label lisible d'un host de monitoring (source unique, lot 2026.12.28-A)."""
    if host_key == "dell":
        return "DELL .30"
    if host_key == "k53sc":
        return "K53SC .37"
    if host_key == "stopped":
        return "Arrêté"
    return host_key


def _systemctl_ssh(ssh_user, ssh_host, service_name, action):
    """systemctl <action> par SSH avec timeout étendu et garde anti-faux-échec.

    Retour exploitant 28/12/2026 : « Timeout SSH (10s) » au démarrage sur
    dell ALORS QUE le monitoring finit par se lancer — un timeout n'est
    PAS un échec certain. Le timeout passe à 25 s ; s'il expire quand même,
    on RELIT l'état réel (is-active) : service actif => succès assumé,
    et surtout AUCUN rollback qui redémarrerait l'ancien service en
    double sur la machine cible.

    Lot 2026.12.29-A : l'action est marquée « en cours » pour que la sonde
    d'état NE lance PAS de SSH concurrent sur la même machine (machine
    chargée = la cause profonde des faux « injoignable »), et la sonde est
    réveillée à la fin pour rafraîchir le cache aussitôt.
    """
    cle = f"{ssh_user}@{ssh_host}"
    _actions_en_cours[cle] = _actions_en_cours.get(cle, 0) + 1
    try:
        rc, stdout, stderr = _ssh_generic(ssh_user, ssh_host,
                                          f"sudo systemctl {action} {service_name}",
                                          timeout=SSH_SYSTEMCTL_TIMEOUT)
        if rc != 0 and "Timeout SSH" in (stderr or "") and action in ("start", "restart"):
            rc_v, out_v, _ = _ssh_generic(ssh_user, ssh_host,
                                          f"systemctl is-active {service_name}",
                                          timeout=SSH_TIMEOUT_LECTURE)
            if rc_v == 0 and out_v.strip() == "active":
                return 0, stdout, ""
        return rc, stdout, stderr
    finally:
        _actions_en_cours[cle] = max(0, _actions_en_cours.get(cle, 0) - 1)
        _reveiller_sonde()


# ════════════════════════════════════════════════════════════════
# Lot 2026.12.29-A — SONDE D'ÉTAT EN ARRIÈRE-PLAN (cache instantané)
# ────────────────────────────────────────────────────────────────
# Retour exploitant du 28-29/12 (page « lecteur V3 », capture 28/12
# 23:51) : la page monitoring sortait du dashboard et PARAISAIT morte
# — chaque rechargement déclenchait des SSH synchrones côté navigateur
# (statut, volume, overview) : machines chargées => tout affichait
# « INJOIGNABLE » alors que le monitoring tournait, et les commandes
# étaient désactivées d'office.
#
# Principes de ce lot :
#   1. LE LECTEUR RESTE DANS LE DASHBOARD (onglet « Monitoring antenne ») ;
#   2. ZÉRO SSH DÉCLENCHÉ PAR LE NAVIGATEUR pour l'état : un thread sonde
#      interroge CHAQUE machine (1 SSH combiné : services + volume +
#      charge + titres) toutes les SONDE_INTERVALLE secondes et alimente
#      un cache ; /api/monitoring/etat répond instantanément (< 50 ms) ;
#   3. plus de faux « injoignable » : l'état INJOIGNABLE n'est affiché
#      qu'après SONDE_INJOIGNABLE_APRES échecs consécutifs ; avant cela
#      l'état reste « VÉRIFICATION » avec la dernière donnée connue ;
#   4. une machine lente à répondre reste UTILISABLE : badge « SSH LENT »
#      avec la charge, commandes actives.
# ════════════════════════════════════════════════════════════════

MONITORING_ETAT_VERSION = "2026.12.29-A"
SONDE_INTERVALLE = 10          # s entre 2 sondes d'une même machine
SONDE_SSH_TIMEOUT = 15          # s — généreux : machine chargée ≠ injoignable
SONDE_INJOIGNABLE_APRES = 3     # échecs consécutifs avant d'afficher INJOIGNABLE
SONDE_LATENCE_LENTE = 5.0       # s — au-delà : badge « SSH LENT » (machine chargée)

_etat_machines = {}             # host_key -> snapshot (dict, cf. _snapshot_initial)
_etat_lock = threading.Lock()
_sonde_wake = threading.Event()
_sonde_demarree = False
_sonde_start_lock = threading.Lock()
_actions_en_cours = {}          # "user@host" -> nb d'actions SSH en cours


def _snapshot_initial(host_key, label, ssh_host, ssh_user):
    return {
        "host_key": host_key, "label": label, "ip": ssh_host, "user": ssh_user,
        "etat": "verification",     # verification | ok | lent | injoignable
        "latence_s": None,
        "echecs_consecutifs": 0,
        "derniere_reussite": None,   # ISO
        "dernier_cycle": None,       # ISO
        "sans_reponse_s": None,      # âge de la dernière réussite (calculé à la lecture)
        "charge": "", "uptime": "",
        "volume": None,
        "services": {},               # sid -> état systemctl (active/inactive/failed…)
        "titres": {},                 # sid -> dernier « Titre : » du journal
        "derniere_erreur": "",
    }


def _machines_de_monitoring():
    """Cartographie des machines à sonder : host_key -> config.

    Construite depuis MONITORING_STREAMS : chaque machine porte TOUS les
    services de monitoring qui peuvent y tourner (un par stream).
    """
    machines = {}
    for sid, stream in MONITORING_STREAMS.items():
        for host_key, host_cfg in stream.get("hosts", {}).items():
            m = machines.setdefault(host_key, {
                "label": _host_label(host_key),
                "ssh_host": host_cfg["ssh_host"],
                "ssh_user": host_cfg["ssh_user"],
                "services": {},
            })
            m["services"][sid] = host_cfg["service_name"]
    return machines


def _sonde_commande(machine):
    """LA commande unique envoyée à chaque machine par la sonde.

    Sortie en lignes « K|clé|valeur » (délimiteur |, robuste aux accents
    et aux espaces des titres) :
      K|ok|1                          → la machine répond
      K|charge|0.42                   → charge (loadavg 1 min)
      K|uptime|3 days                 → uptime
      K|svc|stream12|active           → état systemctl de chaque service
      K|vol|Master|45%                → volume ALSA (même logique que
                                         _volume_cmd_get, 0 SSH en plus)
      K|titre|stream12|ARTISTE - T.  → dernier titre joué (service actif)
    """
    lignes = [
        "echo 'K|ok|1'",
        "echo \"K|charge|$(cut -d' ' -f1 /proc/loadavg 2>/dev/null)\"",
        "echo \"K|uptime|$(uptime -p 2>/dev/null | sed 's/^up //')\"",
    ]
    for sid, svc in machine["services"].items():
        lignes.append(f"echo \"K|svc|{sid}|$(systemctl is-active {svc} 2>/dev/null)\"")
    # Volume ALSA en 1 commande — même détection Master/Speaker/PCM que
    # _volume_cmd_get (lot 2026.12.28-A), intégrée ICI pour ne faire qu'UN
    # SSH par machine et par cycle.
    lignes.append(
        "v=$(for c in Master Speaker PCM; do "
        "out=$(amixer -c 0 sget \"$c\" 2>/dev/null) && "
        "echo \"$out\" | grep -q Playback && "
        "{ echo \"$c|$(echo \"$out\" | grep -m1 -o '[0-9]\\{1,3\\}%')\"; break; }; "
        "done); echo \"K|vol|$v\""
    )
    for sid, svc in machine["services"].items():
        lignes.append(
            f"[ \"$(systemctl is-active {svc} 2>/dev/null)\" = active ] && "
            f"echo \"K|titre|{sid}|$(journalctl -u {svc} --no-pager -n 30 --output=cat "
            f"2>/dev/null | grep 'Titre :' | tail -1 | sed 's/.*Titre *: *//')\" || true"
        )
    return " ; ".join(lignes)


def _sonde_traiter(stdout):
    """Analyse les lignes « K|… » d'une sonde. Retourne un dict ou None."""
    data = {"ok": False, "charge": "", "uptime": "", "volume": None,
            "services": {}, "titres": {}}
    for ligne in (stdout or "").splitlines():
        p = ligne.split("|")
        if len(p) < 3 or p[0] != "K":
            continue
        cle = p[1]
        if cle == "ok":
            data["ok"] = True
        elif cle == "charge":
            data["charge"] = p[2]
        elif cle == "uptime":
            data["uptime"] = "|".join(p[2:])
        elif cle == "vol":
            vol = "|".join(p[2:])
            m = re.match(r"^[A-Za-z]+\|(\d{1,3})%$", vol)
            if m:
                data["volume"] = int(m.group(1))
        elif cle == "svc" and len(p) >= 4:
            data["services"][p[2]] = p[3]
        elif cle == "titre" and len(p) >= 4:
            data["titres"][p[2]] = "|".join(p[3:])
    return data if data["ok"] else None


def _sonde_machine(host_key, machine):
    """Sonde UNE machine (1 SSH) et met à jour son snapshot dans le cache."""
    cle = f"{machine['ssh_user']}@{machine['ssh_host']}"
    if _actions_en_cours.get(cle, 0) > 0:
        # Une action SSH (bascule, volume…) tourne sur cette machine :
        # on ne la concurrence pas (machine chargée = faux « injoignable »).
        return

    debut = time.monotonic()
    rc, stdout, stderr = _ssh_generic(machine["ssh_user"], machine["ssh_host"],
                                       _sonde_commande(machine),
                                       timeout=SONDE_SSH_TIMEOUT)
    latence = round(time.monotonic() - debut, 2)
    parse = _sonde_traiter(stdout) if rc == 0 else None

    with _etat_lock:
        snap = _etat_machines.setdefault(
            host_key,
            _snapshot_initial(host_key, machine["label"],
                               machine["ssh_host"], machine["ssh_user"]))
        snap["dernier_cycle"] = datetime.now().isoformat(timespec="seconds")
        snap["latence_s"] = latence
        if parse is not None:
            snap["etat"] = "lent" if latence > SONDE_LATENCE_LENTE else "ok"
            snap["echecs_consecutifs"] = 0
            snap["derniere_reussite"] = datetime.now().isoformat(timespec="seconds")
            snap["derniere_erreur"] = ""
            snap["charge"] = parse["charge"]
            snap["uptime"] = parse["uptime"]
            snap["volume"] = parse["volume"]
            snap["services"] = parse["services"]
            snap["titres"] = parse["titres"]
        else:
            snap["echecs_consecutifs"] += 1
            snap["derniere_erreur"] = stderr or "SSH sans réponse"
            # Un échec isolé (machine chargée, SSH lent) n'est PAS une
            # panne confirmée : « VÉRIFICATION » jusqu'à N échecs de suite.
            snap["etat"] = ("injoignable"
                            if snap["echecs_consecutifs"] >= SONDE_INJOIGNABLE_APRES
                            else "verification")


def _boucle_sondes():
    """Thread démon : sonde TOUTES les machines en parallèle à chaque cycle."""
    machines = _machines_de_monitoring()
    while True:
        threads = []
        for host_key, machine in machines.items():
            t = threading.Thread(target=_sonde_machine,
                                 args=(host_key, machine), daemon=True)
            t.start()
            threads.append(t)
        for t in threads:
            t.join()
        _sonde_wake.wait(timeout=SONDE_INTERVALLE)
        _sonde_wake.clear()


def _demarrer_sondeur():
    """Démarre la sonde UNE fois (garde anti double-start, app.py sans reloader)."""
    global _sonde_demarree
    with _sonde_start_lock:
        if _sonde_demarree:
            return
        _sonde_demarree = True
    # Le premier cycle part immédiatement : les cartes affichent
    # « VÉRIFICATION EN COURS » puis la donnée réelle (≤ ~15 s).
    threading.Thread(target=_boucle_sondes, daemon=True,
                    name="airvs-sonde-monitoring").start()


def _reveiller_sonde():
    """Réveille la sonde (après une action) pour rafraîchir le cache vite."""
    _sonde_wake.set()


def _etat_machines_snapshot():
    """Copie du cache machines avec âges calculés (thread-safe)."""
    maintenant = datetime.now()
    copies = {}
    with _etat_lock:
        for host_key, snap in _etat_machines.items():
            item = dict(snap)
            if snap["derniere_reussite"]:
                try:
                    dr = datetime.fromisoformat(snap["derniere_reussite"])
                    item["sans_reponse_s"] = max(0, int((maintenant - dr).total_seconds()))
                except ValueError:
                    item["sans_reponse_s"] = None
            copies[host_key] = item
    return copies


def _bridge_path_stream(s, filename):
    if not s.get("m3u_dir"):
        return None
    """Construit le chemin M3U pour le stream config s."""
    return f"{s['m3u_dir']}/{filename}"


# ── Helpers legacy (compat ascendante — utilisés par les routes sans <stream_id>) ──

def _ssh_cat_file(remote_path):
    """Lit un fichier sur Debian 3 via SSH. Retourne le contenu ou chaîne vide."""
    rc, stdout, stderr = _ssh_debian3(f"cat '{remote_path}' 2>/dev/null")
    return stdout if rc == 0 else ""


def _ssh_file_exists(remote_path):
    """Vérifie si un fichier existe sur Debian 3 via SSH."""
    rc, stdout, _ = _ssh_debian3(f"test -f '{remote_path}' && echo EXISTS")
    return rc == 0 and "EXISTS" in stdout


def _bridge_path(filename):
    """Construit un chemin absolu pour le radio_bridge sur Debian 3."""
    return f"{FLUX_BRIDGE_PATH}/{filename}"


# ══════════════════════════════════════════
# ROUTES PONT AZURACAST / RADIODJ
# ══════════════════════════════════════════

@player_bp.route('/api/flux_status')
@player_bp.route('/api/flux_status/<stream_id>')
@login_requis
def api_flux_status(stream_id=None):
    s = _get_stream_config(stream_id)
    if not s:
        return jsonify({"statut": "erreur", "message": f"Stream inconnu: {stream_id}"}), 404
    try:
        today_str = date.today().strftime("%Y-%m-%d")
        archive_path = _bridge_path_stream(s, f"archive_{today_str}.m3u")
        active_path = _bridge_path_stream(s, "playlist_live_azuracast.m3u")

        archive_content = ""
        active_content = ""

        content = _ssh_cat_file_stream(s, archive_path)
        if content:
            archive_content = "\n".join(
                [l.strip() for l in content.split('\n') if l.strip() and not l.startswith("#")]
            )

        content = _ssh_cat_file_stream(s, active_path)
        if content:
            active_content = "\n".join(
                [l.strip() for l in content.split('\n') if l.strip() and not l.startswith("#")]
            )

        nb_archive = len(archive_content.split('\n')) if archive_content else 0
        nb_actif = len(active_content.split('\n')) if active_content else 0

        return jsonify({
            "statut": "ok",
            "nb_titres_archive": nb_archive,
            "nb_titres_actif": nb_actif,
            "archive": archive_content,
            "actif": active_content
        })
    except Exception as e:
        return jsonify({"statut": "erreur", "message": str(e)}), 500


@player_bp.route('/relancer_flux', methods=['POST'])
@player_bp.route('/relancer_flux/<stream_id>', methods=['POST'])
@login_requis
def relancer_flux(stream_id=None):
    s = _get_stream_config(stream_id)
    if not s:
        return jsonify({"status": "error", "message": f"Stream inconnu: {stream_id}"}), 404
    if not s.get("ssh_host"):
        # Lot 2026.12.27-A : garde « stopped » — avant, la commande SSH était
        # construite avec None@None (ssh_host vide pour un stream arrêté).
        return jsonify({"status": "error",
                        "message": "Stream arrêté (assignment « stopped ») — "
                                   "réactivez-le via le sélecteur d'hôte du "
                                   "panneau monitoring"}), 400
    try:
        # Lot 2026.12.28-A : _systemctl_ssh (timeout 25 s + garde is-active)
        # au lieu du _ssh_stream direct à 10 s du lot 27-A.
        rc, stdout, stderr = _systemctl_ssh(s['ssh_user'], s['ssh_host'],
                                             s['service_name'], "restart")
        if rc == 0:
            return jsonify({"status": "success", "message": f"Redémarrage envoyé à {s['label']}."})
        msg = stderr or stdout or 'sortie vide'
        if "Timeout SSH" in msg:
            msg += f" (machine {s['ssh_user']}@{s['ssh_host']} chargée ?)"
        return jsonify({"status": "error", "message": f"Erreur SSH : {msg}"}), 500
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


@player_bp.route('/export_archive')
@player_bp.route('/export_archive/<stream_id>')
@login_requis
def export_archive(stream_id=None):
    s = _get_stream_config(stream_id)
    if not s:
        return "Stream inconnu", 404
    today_str = date.today().strftime("%Y-%m-%d")
    archive_path = _bridge_path_stream(s, f"archive_{today_str}.m3u")
    content = _ssh_cat_file_stream(s, archive_path)
    if not content:
        return "Aucune archive disponible", 404
    return Response(
        content,
        mimetype='audio/x-mpegurl',
        headers={'Content-Disposition': f'attachment; filename=archive_{today_str}.m3u'}
    )

@player_bp.route('/export_flux_actif')
@player_bp.route('/export_flux_actif/<stream_id>')
@login_requis
def export_flux_actif(stream_id=None):
    s = _get_stream_config(stream_id)
    if not s:
        return "Stream inconnu", 404
    active_path = _bridge_path_stream(s, "playlist_live_azuracast.m3u")
    content = _ssh_cat_file_stream(s, active_path)
    if not content:
        return "Aucun flux actif disponible", 404
    return Response(
        content,
        mimetype='audio/x-mpegurl',
        headers={'Content-Disposition': 'attachment; filename=flux_actif_azuracast.m3u'}
    )

# ══════════════════════════════════════════
# ROUTES AIRVS PLAYER (Monitoring & Contrôle)
# ══════════════════════════════════════════

@player_bp.route('/api/airvs_player/status')
@player_bp.route('/api/airvs_player/<stream_id>/status')
@login_requis
def api_airvs_player_status(stream_id=None):
    """Retourne le statut du service monitoring + titre en cours + uptime."""
    s = _get_stream_config(stream_id)
    if not s:
        return jsonify({"erreur": f"Stream inconnu: {stream_id}"}), 404
    rc, stdout, stderr = _ssh_stream(s, f"systemctl show {s['service_name']} --no-pager "
                                       "--property=ActiveState,SubState,ActiveEnterTimestamp")
    status_info = {
        "service_actif": False,
        "service_statut": "inconnu",
        "service_depuis": "",
        "titre_en_cours": "",
        "erreur": ""
    }

    if rc != 0:
        status_info["erreur"] = stderr or "SSH inaccessible"
        return jsonify(status_info)

    for line in stdout.split('\n'):
        line = line.strip()
        if line.startswith("ActiveState="):
            val = line.split("=", 1)[1]
            status_info["service_actif"] = (val == "active")
            status_info["service_statut"] = val
        elif line.startswith("SubState="):
            val = line.split("=", 1)[1]
            status_info["service_statut"] = val
        elif line.startswith("ActiveEnterTimestamp="):
            val = line.split("=", 1)[1]
            if val and val != "":
                status_info["service_depuis"] = val

    if status_info["service_actif"]:
        rc2, stdout2, stderr2 = _ssh_stream(s,
            f"journalctl -u {s['service_name']} --no-pager -n 30 --output=cat | "
            "grep 'Titre :' | tail -1"
        )
        if rc2 == 0 and stdout2:
            titre = stdout2.replace("Titre :", "").strip()
            status_info["titre_en_cours"] = titre

    return jsonify(status_info)


@player_bp.route('/api/airvs_player/start', methods=['POST'])
@player_bp.route('/api/airvs_player/<stream_id>/start', methods=['POST'])
@login_requis
def api_airvs_player_start(stream_id=None):
    s = _get_stream_config(stream_id)
    if not s:
        return jsonify({"status": "error", "message": f"Stream inconnu: {stream_id}"}), 404
    rc, stdout, stderr = _systemctl_ssh(s['ssh_user'], s['ssh_host'],
                                         s['service_name'], "start")
    if rc == 0:
        return jsonify({"status": "success", "message": f"Service {s['service_name']} démarré."})
    msg = stderr or "Échec du démarrage"
    if "Timeout SSH" in msg:
        msg += f" (machine {s['ssh_user']}@{s['ssh_host']} chargée ?)"
    return jsonify({"status": "error", "message": msg}), 500


@player_bp.route('/api/airvs_player/stop', methods=['POST'])
@player_bp.route('/api/airvs_player/<stream_id>/stop', methods=['POST'])
@login_requis
def api_airvs_player_stop(stream_id=None):
    s = _get_stream_config(stream_id)
    if not s:
        return jsonify({"status": "error", "message": f"Stream inconnu: {stream_id}"}), 404
    rc, stdout, stderr = _systemctl_ssh(s['ssh_user'], s['ssh_host'],
                                         s['service_name'], "stop")
    if rc == 0:
        return jsonify({"status": "success", "message": f"Service {s['service_name']} arrêté."})
    return jsonify({"status": "error", "message": stderr or "Échec de l'arrêt"}), 500


@player_bp.route('/api/airvs_player/restart', methods=['POST'])
@player_bp.route('/api/airvs_player/<stream_id>/restart', methods=['POST'])
@login_requis
def api_airvs_player_restart(stream_id=None):
    s = _get_stream_config(stream_id)
    if not s:
        return jsonify({"status": "error", "message": f"Stream inconnu: {stream_id}"}), 404
    rc, stdout, stderr = _systemctl_ssh(s['ssh_user'], s['ssh_host'],
                                         s['service_name'], "restart")
    if rc == 0:
        return jsonify({"status": "success", "message": f"Service {s['service_name']} redémarré."})
    return jsonify({"status": "error", "message": stderr or "Échec du redémarrage"}), 500


@player_bp.route('/api/airvs_player/journal')
@player_bp.route('/api/airvs_player/<stream_id>/journal')
@login_requis
def api_airvs_player_journal(stream_id=None):
    s = _get_stream_config(stream_id)
    if not s:
        return jsonify({"status": "error", "journal": f"Stream inconnu: {stream_id}"}), 404
    lignes = request.args.get('lignes', 50, type=int)
    lignes = min(lignes, 200)
    # Lot 2026.12.27-A : 30 s au lieu de 10 — juste après une relance du service,
    # la machine cible est chargée (mpv, ALSA, DB) et la lecture journalctl
    # pouvait dépasser 10 s : la page affichait « ⚠ Timeout SSH (10s) » après
    # une relance pourtant RÉUSSIE.
    rc, stdout, stderr = _ssh_stream(s,
        f"journalctl -u {s['service_name']} --no-pager -n {lignes} --output=cat",
        timeout=30)
    if rc == 0:
        if stdout:
            return jsonify({"status": "ok", "journal": stdout})
        if stderr:
            return jsonify({"status": "ok",
                            "journal": f"[journalctl a retourné ceci sur stderr]\n{stderr}\n"
                                       f"[stdout vide — aucun log disponible]"})
        return jsonify({"status": "ok",
                        "journal": "[Aucun log disponible]\n"
                                   f"Le service {s['service_name']} existe mais n'a encore rien écrit "
                                   "dans le journal."})
    return jsonify({"status": "error",
                    "journal": stderr or "SSH inaccessible"})


@player_bp.route('/api/airvs_archives')
@player_bp.route('/api/airvs_archives/<stream_id>')
@login_requis
def api_airvs_archives(stream_id=None):
    s = _get_stream_config(stream_id)
    if not s:
        return jsonify({"status": "error", "message": f"Stream inconnu: {stream_id}"}), 404
    archives = []
    try:
        rc, stdout, stderr = _ssh_stream(s,
            f"cd '{s['m3u_dir']}' && "
            f"for f in archive_*.m3u; do "
            f"[ -f \"$f\" ] || continue; "
            f"nb=$(grep -cv '^#\\|^$' \"$f\" 2>/dev/null || echo 0); "
            f"sz=$(stat -c %s \"$f\" 2>/dev/null || echo 0); "
            f"printf '%s|%s|%s\\n' \"$f\" \"$nb\" \"$sz\"; "
            f"done"
        )
        if rc != 0 or not stdout:
            return jsonify({"status": "ok", "archives": []})

        for line in stdout.strip().split('\n'):
            if not line.strip():
                continue
            parts = line.strip().split('|')
            if len(parts) != 3:
                continue
            filename, nb_lignes_str, taille_str = parts
            date_str = filename.replace("archive_", "").replace(".m3u", "")
            try:
                nb_titres = int(nb_lignes_str)
                taille_ko = round(int(taille_str) / 1024, 1)
            except ValueError:
                nb_titres = 0
                taille_ko = 0
            archives.append({
                "date": date_str,
                "fichier": filename,
                "nb_titres": nb_titres,
                "taille_ko": taille_ko
            })
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)})

    archives.sort(key=lambda x: x["date"], reverse=True)
    return jsonify({"status": "ok", "archives": archives})


@player_bp.route('/api/airvs_archive/<date_str>')
@player_bp.route('/api/airvs_archive/<stream_id>/<date_str>')
@login_requis
def api_airvs_archive_date(stream_id=None, date_str=None):
    s = _get_stream_config(stream_id)
    if not s:
        return jsonify({"status": "error", "message": f"Stream inconnu: {stream_id}"}), 404
    if not re.match(r'^\d{4}-\d{2}-\d{2}$', date_str):
        return jsonify({"status": "error", "message": "Format de date invalide."}), 400
    archive_path = _bridge_path_stream(s, f"archive_{date_str}.m3u")
    content = _ssh_cat_file_stream(s, archive_path)
    if not content:
        return jsonify({"status": "error", "message": f"Archive du {date_str} introuvable."}), 404
    lignes = [l.strip() for l in content.split('\n') if l.strip() and not l.startswith("#")]
    return jsonify({"status": "ok", "date": date_str, "contenu": "\n".join(lignes), "nb_titres": len(lignes)})


# ══════════════════════════════════════════
# ROUTES MONITORING ASSIGNMENT (Phase 2 — bascule dynamique)
# ══════════════════════════════════════════

@player_bp.route('/api/monitoring/assignment')
@login_requis
def api_monitoring_assignment():
    """Retourne l'assignment courant + les hosts disponibles pour chaque stream."""
    assignment = _read_assignment()
    result = {}
    for sid, stream in MONITORING_STREAMS.items():
        host_key = assignment.get(sid, MONITORING_DEFAULT_HOST.get(sid, "dell"))
        result[sid] = {
            "label":           stream["label"],
            "assigned_to":     host_key,
            "available_hosts": list(stream.get("hosts", {}).keys()),
        }
    return jsonify({"status": "ok", "assignment": result})


@player_bp.route('/api/monitoring/switch/<stream_id>/<host_key>', methods=['POST'])
@login_requis
def api_monitoring_switch(stream_id, host_key):
    """Bascule le monitoring d'un stream vers un autre host (Option C : stop-and-replace).

    Si host_key == "stopped" : stoppe le service courant, ne démarre rien.
    Si host_key est un host réel :
      1. Stoppe le service courant du stream (sur son ancien host)
      2. Stoppe tout autre stream déjà actif sur le host cible (conflit carte son ALSA)
      3. Démarre le nouveau service sur le host cible
      4. Update assignment.json
    """
    stream = MONITORING_STREAMS.get(stream_id)
    if not stream:
        return jsonify({"status": "error", "message": f"Stream inconnu: {stream_id}"}), 404

    assignment = _read_assignment()
    old_host_key = assignment.get(stream_id, MONITORING_DEFAULT_HOST.get(stream_id, "dell"))

    if old_host_key == host_key:
        return jsonify({"status": "ok", "message": f"Déjà assigné à {host_key}", "changed": False})

    stopped_streams = []

    # --- Cas 1 : host_key == "stopped" → juste arrêter ---
    if host_key == "stopped":
        old_host = stream.get("hosts", {}).get(old_host_key)
        if old_host:
            _systemctl_ssh(old_host["ssh_user"], old_host["ssh_host"],
                           old_host["service_name"], "stop")
        assignment[stream_id] = "stopped"
        _write_assignment(assignment)
        return jsonify({
            "status": "success",
            "message": f"Monitoring de {stream_id} arrêté (était sur {_host_label(old_host_key)})",
            "changed": True, "old_host": old_host_key, "new_host": "stopped",
            "stopped_streams": [],
        })

    # --- Cas 2 : host_key est un host réel ---
    new_host = stream.get("hosts", {}).get(host_key)
    if not new_host:
        return jsonify({"status": "error", "message": f"Hôte inconnu: {host_key}"}), 404

    # 1. Stop ancien service du stream
    old_host = stream.get("hosts", {}).get(old_host_key)
    if old_host:
        _systemctl_ssh(old_host["ssh_user"], old_host["ssh_host"],
                       old_host["service_name"], "stop")

    # 2. Option C : stopper tout autre stream déjà actif sur le host cible
    for other_sid, other_host_key in list(assignment.items()):
        if other_sid == stream_id or other_host_key == "stopped":
            continue
        if other_host_key == host_key:
            other_stream = MONITORING_STREAMS.get(other_sid)
            if other_stream:
                other_host_cfg = other_stream.get("hosts", {}).get(host_key)
                if other_host_cfg:
                    _systemctl_ssh(other_host_cfg["ssh_user"], other_host_cfg["ssh_host"],
                                   other_host_cfg["service_name"], "stop")
                    assignment[other_sid] = "stopped"
                    stopped_streams.append(other_sid)

    # 3. Start nouveau service — Lot 2026.12.28-A : timeout 25 s + garde
    #    is-active. Un timeout n'est PAS un échec certain : si le service
    #    ressort « active », la bascule est un succès — et on ne déclenche
    #    PAS le rollback qui redémarrerait l'ancien service en double
    #    sur le host libéré (retour exploitant du 28/12).
    rc, stdout, stderr = _systemctl_ssh(new_host["ssh_user"], new_host["ssh_host"],
                                        new_host["service_name"], "start")
    if rc != 0:
        # Rollback : échec RÉEL (garde is-active négative) — on redémarre
        # l'ancien service pour ne pas laisser le stream sans monitoring.
        if old_host:
            _systemctl_ssh(old_host["ssh_user"], old_host["ssh_host"],
                           old_host["service_name"], "start")
        msg = (f"Échec démarrage sur {_host_label(host_key)} "
               f"({new_host['ssh_user']}@{new_host['ssh_host']}) : {stderr or stdout}")
        if "Timeout SSH" in (stderr or ""):
            msg += " — machine chargée ?"
        return jsonify({"status": "error", "message": msg}), 500

    # 4. Update assignment.json
    assignment[stream_id] = host_key
    _write_assignment(assignment)

    msg = (f"Monitoring de {stream_id} basculé de {_host_label(old_host_key)} "
           f"vers {_host_label(host_key)}")
    if stopped_streams:
        msg += f" — streams arrêtés sur {_host_label(host_key)} : {', '.join(stopped_streams)}"

    return jsonify({
        "status": "success",
        "message": msg,
        "changed": True,
        "old_host": old_host_key,
        "new_host": host_key,
        "stopped_streams": stopped_streams,
    })


# ═══════════════════════════════════════════════════════════════
# Volume ALSA (Option 1 — hardware volume)
# Lot 2026.12.28-A : lecture ET réglage en UNE SEULE commande SSH.
# Avant : détection Master/Speaker/PCM (3 SSH) + lecture (1 SSH) = jusqu'à
# 4 SSH × 10 s = 40 s de réponse → le navigateur coupait la requête
# (« NetworkError when attempting to fetch resource »).
# ═══════════════════════════════════════════════════════════════

def _volume_cmd_get():
    """Commande de lecture du volume ALSA (1 SSH, lot 2026.12.28-A).
    Sortie attendue : 'Master|45%' (premier control de playback trouvé)."""
    return ("for c in Master Speaker PCM; do "
            "out=$(amixer -c 0 sget \"$c\" 2>/dev/null) && "
            "echo \"$out\" | grep -q Playback && "
            "{ echo \"$c|$(echo \"$out\" | grep -m1 -o '[0-9]\\{1,3\\}%')\"; exit 0; }; "
            "done; exit 1")


def _volume_cmd_set(volume):
    """Commande de réglage du volume ALSA (1 SSH, lot 2026.12.28-A).
    volume est un int validé côté Python (0-100) — aucune injection possible.
    Sortie attendue : le nom du control réglé (ex. 'Master')."""
    return ("for c in Master Speaker PCM; do "
            "amixer -c 0 sget \"$c\" 2>/dev/null | grep -q Playback && "
            "{ amixer -c 0 sset \"$c\" " + str(int(volume)) + "% >/dev/null && "
            "echo \"$c\" && exit 0; }; "
            "done; exit 1")


def _get_volume_alsa(s):
    """Lit le volume ALSA sur la machine assignée — en 1 seule commande SSH."""
    if not s.get("ssh_host"):
        return None
    rc, stdout, _ = _ssh_generic(s["ssh_user"], s["ssh_host"],
                                 _volume_cmd_get(), timeout=SSH_TIMEOUT_LECTURE)
    if rc != 0 or "|" not in stdout:
        return None
    try:
        return int(stdout.split("|", 1)[1].replace("%", "").strip())
    except ValueError:
        return None


def _set_volume_alsa(s, volume):
    """Set le volume ALSA sur la machine assignée — en 1 seule commande SSH.

    Lot 2026.12.29-A : action marquée « en cours » (pas de sonde SSH
    concurrente sur la même machine) + réveil de la sonde à la fin.
    """
    if not s.get("ssh_host"):
        return False, "Stream arrêté — pas de machine cible"
    volume = max(0, min(100, int(volume)))
    cle = f"{s['ssh_user']}@{s['ssh_host']}"
    _actions_en_cours[cle] = _actions_en_cours.get(cle, 0) + 1
    try:
        rc, stdout, stderr = _ssh_generic(s["ssh_user"], s["ssh_host"],
                                          _volume_cmd_set(volume),
                                          timeout=SSH_TIMEOUT_LECTURE)
    finally:
        _actions_en_cours[cle] = max(0, _actions_en_cours.get(cle, 0) - 1)
        _reveiller_sonde()
    if rc != 0:
        if "Timeout SSH" in (stderr or ""):
            return False, (f"{s['ssh_user']}@{s['ssh_host']} n'a pas répondu à temps "
                           "(machine chargée ?) — réessayez")
        return False, stderr or "Échec réglage volume"
    return True, f"Volume réglé à {volume}% (control: {stdout or '?'})"


@player_bp.route('/api/monitoring/volume/<stream_id>')
@login_requis
def api_monitoring_volume_get(stream_id):
    """Lit le volume ALSA du stream assigné."""
    s = _get_stream_config(stream_id)
    if not s:
        return jsonify({"status": "error", "message": "Stream inconnu"}), 404
    if s.get("host_key") == "stopped":
        return jsonify({"status": "ok", "volume": None, "message": "Stream arrêté"})
    vol = _get_volume_alsa(s)
    if vol is None:
        return jsonify({"status": "error",
                        "message": (f"Impossible de lire le volume sur {_host_label(s.get('host_key'))} "
                                    f"({s['ssh_user']}@{s['ssh_host']}) — machine injoignable ou chargée ?")}), 500
    return jsonify({"status": "ok", "volume": vol})


@player_bp.route('/api/monitoring/volume/<stream_id>', methods=['POST'])
@login_requis
def api_monitoring_volume_set(stream_id):
    """Set le volume ALSA du stream assigné."""
    s = _get_stream_config(stream_id)
    if not s:
        return jsonify({"status": "error", "message": "Stream inconnu"}), 404
    if s.get("host_key") == "stopped":
        return jsonify({"status": "error", "message": "Stream arrêté — volume indisponible"}), 400
    data = request.json or {}
    volume = data.get('volume')
    if volume is None:
        return jsonify({"status": "error", "message": "Paramètre 'volume' requis (0-100)"}), 400
    ok, msg = _set_volume_alsa(s, volume)
    if ok:
        return jsonify({"status": "ok", "volume": int(volume), "message": msg})
    return jsonify({"status": "error", "message": msg}), 500


# ══════════════════════════════════════════
# ROUTES AUDIENCE (Évolution 3 — non modifiées, pas stream-specific)
# ══════════════════════════════════════════
def _audience_proxy(endpoint, timeout=15):
    """Insère une tâche AUDIENCE_GET_DATA pour le worker Ubuntu, puis attend
    (polling léger) que le worker ait écrit le résultat JSON dans
    taches_planifiees.log_resultat. Retourne directement ce JSON au frontend."""
    try:
        db = get_db_connection()
        cursor = db.cursor()
        cursor.execute(
            "INSERT INTO taches_planifiees (type_action, parametres, statut) VALUES (%s, %s, 'en_attente')",
            ('AUDIENCE_GET_DATA', json.dumps({"endpoint": endpoint}))
        )
        db.commit()
        task_id = cursor.lastrowid
        cursor.close()
        db.close()
    except Exception as e:
        return jsonify({"error": f"Erreur création tâche: {e}"}), 500

    deadline = time.time() + timeout
    while time.time() < deadline:
        time.sleep(0.3)
        try:
            db = get_db_connection()
            cursor = db.cursor(pymysql.cursors.DictCursor)
            cursor.execute(
                "SELECT statut, log_resultat FROM taches_planifiees WHERE id = %s",
                (task_id,)
            )
            tache = cursor.fetchone()
            cursor.close()
            db.close()
        except Exception:
            continue

        if not tache:
            continue

        if tache['statut'] == 'termine' and tache['log_resultat']:
            try:
                return jsonify(json.loads(tache['log_resultat']))
            except json.JSONDecodeError:
                return jsonify({"error": "Réponse agrégateur invalide (non-JSON)"}), 502

        if tache['statut'] == 'erreur':
            return jsonify({"error": "Agrégateur injoignable — voir logs worker Ubuntu"}), 503

    return jsonify({"error": "Timeout — le worker n'a pas répondu à temps"}), 504


@player_bp.route('/api/monitoring/etat')
@login_requis
def api_monitoring_etat():
    """État complet du monitoring antenne — INSTANTANÉ (lu dans le cache).

    Lot 2026.12.29-A : c'est LA route du panneau « Monitoring antenne »
    du dashboard. Elle ne déclenche AUCUN SSH : le navigateur l'appelle
    toutes les ~5 s et reçoit en < 50 ms l'état des DEUX machines (SSH,
    charge, volume) et des DEUX stations (service, assignment, titre en
    cours). La sonde en arrière-plan maintient le cache à jour.

    Détail de la réponse :
      machines.<host>.etat     : verification | ok | lent | injoignable
      machines.<host>.volume   : volume ALSA de la machine (ou null)
      machines.<host>.services : {stream_id: état systemctl}
      streams.<sid>.etat_service  : active | inactive | failed | stopped
      streams.<sid>.titre_en_cours: dernier titre du journal (service actif)
    """
    _demarrer_sondeur()
    machines = _etat_machines_snapshot()
    assignment = _read_assignment()

    streams = {}
    for sid, stream in MONITORING_STREAMS.items():
        host_key = assignment.get(sid, MONITORING_DEFAULT_HOST.get(sid, "dell"))
        machine = machines.get(host_key) if host_key != "stopped" else None
        item = {
            "label":            stream["label"],
            "couleur":          stream.get("color", ""),
            "assigned_to":     host_key,
            "host_label":      _host_label(host_key),
            "available_hosts": list(stream.get("hosts", {}).keys()),
            "etat_machine":    machine["etat"] if machine else "inconnu",
            "etat_service":    "stopped",
            "service_actif":   False,
            "titre_en_cours":  "",
            "volume":          None,
            "latence_s":       machine.get("latence_s") if machine else None,
            "charge":          machine.get("charge", "") if machine else "",
        }
        if host_key != "stopped" and machine:
            svc = machine.get("services", {}).get(sid, "")
            item["etat_service"] = svc
            item["service_actif"] = (svc == "active")
            item["titre_en_cours"] = machine.get("titres", {}).get(sid, "") if svc == "active" else ""
            item["volume"] = machine.get("volume")
        streams[sid] = item

    return jsonify({
        "status": "ok",
        "version": MONITORING_ETAT_VERSION,
        "maintenant": datetime.now().isoformat(timespec="seconds"),
        "sonde": {
            "intervalle_s": SONDE_INTERVALLE,
            "timeout_ssh_s": SONDE_SSH_TIMEOUT,
            "injoignable_apres": SONDE_INJOIGNABLE_APRES,
        },
        "machines": machines,
        "streams": streams,
    })


@player_bp.route('/api/monitoring/sonde', methods=['POST'])
@login_requis
def api_monitoring_sonde():
    """Réveille la sonde (après une action) : cache rafraîchi plus vite.

    Appelée par le frontend après démarrage/arrêt/bascule/volume — la
    carte repasse à l'état réel en ~1 cycle de sonde au lieu d'attendre
    l'intervalle complet.
    """
    _demarrer_sondeur()
    _reveiller_sonde()
    return jsonify({"status": "ok", "version": MONITORING_ETAT_VERSION})


@player_bp.route('/api/monitoring/overview')
@login_requis
def api_monitoring_overview():
    """État des DEUX streams en un appel — servi depuis le CACHE (instantané).

    Lot 2026.12.28-A : cette route faisait 1 SSH is-active par stream à
    CHAQUE appel => page figée quand la machine était chargée (la cause
    profonde du « il ne répond pas » du 29/12).
    Lot 2026.12.29-A : plus AUCUN SSH ici — lecture du cache de la sonde.
    Forme de réponse INCHANGÉE (compatibilité lot 2026.12.28-A) + champs
    enrichis (etat_machine, latence_s, charge).
    """
    _demarrer_sondeur()
    machines = _etat_machines_snapshot()
    assignment = _read_assignment()
    result = {}
    for sid, stream in MONITORING_STREAMS.items():
        host_key = assignment.get(sid, MONITORING_DEFAULT_HOST.get(sid, "dell"))
        item = {
            "label":         stream["label"],
            "assigned_to":   host_key,
            "host_label":    _host_label(host_key),
            "service_actif": False,
            "erreur":        "",
            "etat_machine":  "inconnu",
            "latence_s":     None,
            "charge":        "",
        }
        if host_key == "stopped":
            item["erreur"] = "stopped"
        else:
            machine = machines.get(host_key)
            if machine:
                item["etat_machine"] = machine["etat"]
                item["latence_s"] = machine.get("latence_s")
                item["charge"] = machine.get("charge", "")
                item["service_actif"] = machine.get("services", {}).get(sid) == "active"
                if machine["etat"] == "injoignable":
                    item["erreur"] = "ssh"
            else:
                # machine jamais encore sondée : pas d'erreur rouge, la
                # sonde vient de démarrer
                item["etat_machine"] = "verification"
        result[sid] = item
    return jsonify({"status": "ok", "overview": result})


@player_bp.route('/api/audience/realtime')
@login_requis
def api_audience_realtime():
    return _audience_proxy('realtime')


@player_bp.route('/api/audience/history')
@login_requis
def api_audience_history():
    hours = request.args.get('hours', 24, type=int)
    hours = min(max(hours, 1), 720)
    return _audience_proxy(f'history?hours={hours}')


def _worker_task_proxy(type_action, parametres, timeout=20):
    """Insère une tâche pour le worker Ubuntu et attend son résultat JSON.
    Version générique factorisée depuis _audience_proxy — réutilisable par
    toute nouvelle tâche worker suivant le pattern insertion + polling.

    Returns: (task_id, response_body, http_status)
    """
    try:
        db = get_db_connection()
        cursor = db.cursor()
        cursor.execute(
            "INSERT INTO taches_planifiees (type_action, parametres, statut) VALUES (%s, %s, 'en_attente')",
            (type_action, json.dumps(parametres))
        )
        db.commit()
        task_id = cursor.lastrowid
        cursor.close()
        db.close()
    except Exception as e:
        return None, {"error": f"Erreur création tâche: {e}"}, 500

    deadline = time.time() + timeout
    while time.time() < deadline:
        time.sleep(0.3)
        try:
            db = get_db_connection()
            cursor = db.cursor(pymysql.cursors.DictCursor)
            cursor.execute(
                "SELECT statut, log_resultat FROM taches_planifiees WHERE id = %s",
                (task_id,)
            )
            tache = cursor.fetchone()
            cursor.close()
            db.close()
        except Exception:
            continue

        if not tache:
            continue
        if tache['statut'] == 'termine' and tache['log_resultat']:
            try:
                return task_id, json.loads(tache['log_resultat']), 200
            except json.JSONDecodeError:
                return task_id, {"error": "Réponse worker invalide (non-JSON)"}, 502
        if tache['statut'] == 'erreur':
            return task_id, {"error": "Tâche en erreur — voir logs worker Ubuntu"}, 503

    return task_id, {"error": "Timeout — le worker n'a pas répondu à temps"}, 504
