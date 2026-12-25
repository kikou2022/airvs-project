# -*- coding: utf-8 -*-
"""
sequences.py — Lot 2026.12.22-A : Blueprint Flask de l'onglet Séquences.

Le dashboard Windows .39 est volontairement isolé d'internet : il n'atteint
PAS l'API AzuraCast (serveur dédié OVH) directement. La grille Liquidsoap
est régénérée côté worker Ubuntu .17 via la tâche SEQUENCES_REGEN (export
GET /api/station/{id}/liquidsoap-config/export — LECTURE PURE, gel
créneaux/séquences/jingles — puis generateur_grille_sequences.py) et lue
ici depuis la table cache airvs_sequences_cache (modèle Phase 20.1
nowplaying / Phase 21.3 rotation) :

  GET  /api/sequences/grille      → page HTML autonome de la grille (iframe)
  GET  /api/sequences/meta        → méta du cache (md5, date export, totaux)
  POST /api/sequences/regenerer   → crée une tâche SEQUENCES_REGEN (GF1)
  GET  /api/sequences/task/<tid>  → statut d'une tâche (polling UI)
  GET  /api/sequences/task/last   → dernière tâche (état à l'ouverture)

Option A validée le 22/12 : la grille servie est la page HTML autonome
livrée le 22/12 (aucune dépendance, aucune ressource externe). La colonne
data_json est remplie dès le lot 1 (décision 22/12) pour préparer un
futur rendu natif Bootstrap (option B) sans migration.
"""

import json
import pymysql
from flask import Blueprint, Response, jsonify, request

from utils import get_db_connection
from blueprints.auth import login_requis

sequences_bp = Blueprint('sequences', __name__)

_STATIONS_AUTORISEES = (6, 7)


def _station_valide(sid):
    try:
        return int(sid) in _STATIONS_AUTORISEES
    except (ValueError, TypeError):
        return False


def _creer_tache(type_action, parametres_dict):
    """Insère une tâche dans taches_planifiees (pattern blueprints/rotation.py).

    Returns: (task_id, None) ou (None, message_erreur).
    """
    try:
        db = get_db_connection()
        cursor = db.cursor()
        cursor.execute(
            "INSERT INTO taches_planifiees (type_action, statut, parametres, date_creation) "
            "VALUES (%s, 'en_attente', %s, NOW())",
            (type_action, json.dumps(parametres_dict, ensure_ascii=False))
        )
        db.commit()
        task_id = cursor.lastrowid
        cursor.close()
        db.close()
        return task_id, None
    except Exception as e:
        return None, f"{type(e).__name__}: {e}"


def _statut_tache(task_id, log_tail=1500):
    """Statut + fin de log d'une tâche (polling UI)."""
    db = get_db_connection()
    cursor = db.cursor(pymysql.cursors.DictCursor)
    cursor.execute(
        "SELECT id, type_action, statut, log_resultat, date_creation, date_fin "
        "FROM taches_planifiees WHERE id = %s",
        (task_id,)
    )
    tache = cursor.fetchone()
    cursor.close()
    db.close()
    if not tache:
        return None
    log = tache.get('log_resultat') or ''
    tache['log_tail'] = log[-log_tail:]
    return tache


def _page_message(titre):
    """Petite page HTML de substitution pour l'iframe (message unique)."""
    return (
        "<!doctype html><html><head><meta charset='utf-8'>"
        "<style>body{font-family:sans-serif;padding:2rem;color:#E2E8F0;"
        "background:#0F172A}</style></head><body>"
        f"<p>{titre}</p></body></html>"
    )


# ═══════════════════════════════════════════════════════════════════════
# GRILLE (iframe du pane — page autonome, zéro dépendance externe)
# ═══════════════════════════════════════════════════════════════════════

@sequences_bp.route('/api/sequences/grille')
@login_requis
def api_sequences_grille():
    """Sert la page HTML autonome de la grille depuis le cache worker.
    Query: station_id (défaut 7) ; ?v=<md5-8> = cache-buster navigateur.
    Cache vide → message d'attente (première génération à lancer)."""
    station_id = request.args.get('station_id', 7, type=int)
    try:
        db = get_db_connection()
    except Exception as e:
        return Response(_page_message(f"⚠ Base MySQL injoignable : {e}"),
                        status=503, mimetype='text/html')
    try:
        cursor = db.cursor(pymysql.cursors.DictCursor)
        cursor.execute(
            "SELECT html FROM airvs_sequences_cache WHERE station_id = %s",
            (int(station_id),)
        )
        ligne = cursor.fetchone()
        cursor.close()
        db.close()
    except Exception as e:
        return Response(_page_message(
            f"⚠ Table airvs_sequences_cache injoignable : {e} "
            f"(le worker doit être redémarré une fois pour la créer)"),
            status=503, mimetype='text/html')
    if not ligne or not ligne.get('html'):
        return Response(_page_message(
            "⏳ Cache vide — cliquer « Régénérer » pour la première "
            "génération (export Liquidsoap + grille)."),
            mimetype='text/html')
    return Response(ligne['html'], mimetype='text/html')


# ═══════════════════════════════════════════════════════════════════════
# MÉTA (en-tête du pane)
# ═══════════════════════════════════════════════════════════════════════

@sequences_bp.route('/api/sequences/meta')
@login_requis
def api_sequences_meta():
    """Méta du cache : md5/taille de l'export source, date d'export,
    déclencheurs comptés par le générateur, date de mise à jour du cache."""
    station_id = request.args.get('station_id', 7, type=int)
    reponse = {'station_id': station_id, 'vide': True}
    try:
        db = get_db_connection()
    except Exception as e:
        reponse['erreur'] = f"MySQL injoignable : {e}"
        return jsonify(reponse), 503
    try:
        cursor = db.cursor(pymysql.cursors.DictCursor)
        cursor.execute(
            "SELECT station_id, source_md5, source_taille, date_export, "
            "data_json, meta, maj_le FROM airvs_sequences_cache "
            "WHERE station_id = %s",
            (int(station_id),)
        )
        ligne = cursor.fetchone()
        cursor.close()
        db.close()
    except Exception as e:
        reponse['erreur'] = (f"table airvs_sequences_cache injoignable : {e} "
                             f"(redémarrer le worker une fois pour la créer)")
        return jsonify(reponse), 503
    if not ligne:
        return jsonify(reponse)
    meta = ligne.get('meta')
    if meta and not isinstance(meta, dict):
        try:
            meta = json.loads(meta)
        except (json.JSONDecodeError, TypeError):
            meta = {}
    reponse = {
        'station_id': station_id,
        'vide': False,
        'source_md5': ligne.get('source_md5'),
        'source_taille': ligne.get('source_taille'),
        'date_export': str(ligne.get('date_export') or ''),
        'maj_le': str(ligne.get('maj_le') or ''),
        'a_json': bool(ligne.get('data_json')),
        'meta': meta or {},
    }
    return jsonify(reponse)


# ═══════════════════════════════════════════════════════════════════════
# RÉGÉNÉRATION (tâche worker — jamais d'appel AzuraCast direct)
# ═══════════════════════════════════════════════════════════════════════

@sequences_bp.route('/api/sequences/regenerer', methods=['POST'])
@login_requis
def api_sequences_regenerer():
    """Lance la régénération de la grille (tâche SEQUENCES_REGEN sur .17,
    priorité interactive GF1 — md5-skip si la config n'a pas bougé).

    Body JSON : {station_id?: 7, utilisateur?: str}
    """
    data = request.get_json(silent=True) or {}
    station_id = data.get('station_id', 7)
    if not _station_valide(station_id):
        return jsonify({'erreur': f"station_id invalide ({_STATIONS_AUTORISEES})"}), 400
    task_id, err = _creer_tache('SEQUENCES_REGEN', {
        'station_id': int(station_id),
        'trigger_source': f"dashboard:{data.get('utilisateur', 'ui')}",
    })
    if err:
        return jsonify({'erreur': f"création tâche impossible : {err}"}), 500
    return jsonify({'task_id': task_id})


@sequences_bp.route('/api/sequences/task/<int:task_id>')
@login_requis
def api_sequences_task(task_id):
    """Statut générique d'une tâche Séquences (polling UI)."""
    tache = _statut_tache(task_id)
    if not tache:
        return jsonify({'erreur': 'tâche introuvable'}), 404
    return jsonify({
        'task_id': task_id,
        'type_action': tache['type_action'],
        'statut': tache['statut'],
        'date_creation': str(tache.get('date_creation') or ''),
        'date_fin': str(tache.get('date_fin') or ''),
        'log_tail': tache.get('log_tail', ''),
    })


@sequences_bp.route('/api/sequences/task/last')
@login_requis
def api_sequences_task_last():
    """Dernière tâche SEQUENCES_REGEN (tous statuts) — appelée à
    l'ouverture de l'onglet pour afficher l'état de la dernière
    régénération (modèle rotation.js « task/last »)."""
    try:
        db = get_db_connection()
    except Exception as e:
        return jsonify({'task_id': None, 'erreur': f"MySQL injoignable : {e}"})
    try:
        cursor = db.cursor(pymysql.cursors.DictCursor)
        cursor.execute(
            "SELECT id FROM taches_planifiees "
            "WHERE type_action = 'SEQUENCES_REGEN' "
            "ORDER BY id DESC LIMIT 1"
        )
        row = cursor.fetchone()
        cursor.close()
        db.close()
    except Exception as e:
        return jsonify({'task_id': None, 'erreur': f"{type(e).__name__}: {e}"})
    if not row:
        return jsonify({'task_id': None})
    tache = _statut_tache(row['id'])
    if not tache:
        return jsonify({'task_id': None})
    return jsonify({
        'task_id': row['id'],
        'type_action': tache['type_action'],
        'statut': tache['statut'],
        'date_creation': str(tache.get('date_creation') or ''),
        'date_fin': str(tache.get('date_fin') or ''),
        'log_tail': tache.get('log_tail', ''),
    })
