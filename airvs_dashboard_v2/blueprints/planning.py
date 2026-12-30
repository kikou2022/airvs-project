"""Programmation avancee, stations 6 (production) et 10 (test) : brouillon de la grille (emission, jours feries).

La grille est un JSON versionne (table airvs_planning). Tant qu'aucune version
n'est enregistree, on lit planning_station6.json. La publication passe par une
tache PLANNING_PUBLIER executee par le worker.
"""
import json
import os
import re
from datetime import date
from html.entities import codepoint2name
from urllib.parse import quote

from flask import Blueprint, Response, jsonify, request

from blueprints.auth import login_requis
from utils import get_db_connection

planning_bp = Blueprint('planning', __name__)
# identifiant AzuraCast -> slug ; la 10 est la copie de test de la 6
STATIONS = {6: 'airvs_2025', 10: 'airvs_2025-3'}
GRILLE_INITIALE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'planning_station6.json')
JOURS = ['1w', '2w', '3w', '4w', '5w', '6w', '7w']


def nom_fichier(nom):
    """Nom de playlist AzuraCast -> nom utilise dans playlist_<nom>.m3u."""
    court = re.sub(r'[^\w\s\-~,;\[\]().]', '', nom)
    court = re.sub(r'\.{2,}', '.', court).replace(' ', '_').lower()
    s = ''
    for c in court:
        entite = codepoint2name.get(ord(c), '')
        s += entite[0] if ord(c) > 127 and re.fullmatch('[A-Za-z]{2,}', entite) else c
    return quote(s, safe='').replace('%', '').replace('-', '_').replace('.', '_')


def valider(emission, feries):
    """Valide et renvoie (emission, jours_feries). Ces valeurs finissent dans un .liq."""
    if not isinstance(emission, dict) or not isinstance(feries, list):
        raise ValueError('Format de grille invalide.')
    e = {}
    for cle in ('playlist', 'jingle_fin'):
        v = str(emission.get(cle, ''))
        if not re.fullmatch(r'[a-z0-9_]{1,120}', v):
            raise ValueError(f'{cle} : minuscules, chiffres et _ uniquement.')
        e[cle] = v
    try:
        for cle in ('debut', 'fin'):
            e[cle] = date.fromisoformat(str(emission.get(cle, ''))).isoformat()
        jours_feries = sorted({date.fromisoformat(str(d)).isoformat() for d in feries})
    except ValueError:
        raise ValueError('Date invalide.')
    if e['debut'] > e['fin']:
        raise ValueError('La date de debut est apres la date de fin.')
    heures = ('alimentation', 'debut_diffusion', 'nuit', 'fin_diffusion')
    for cle in heures:
        v = str(emission.get(cle, ''))
        if not re.fullmatch(r'([01]\d|2[0-3]):[0-5]\d', v):
            raise ValueError(f'{cle} : heure attendue au format HH:MM.')
        e[cle] = v
    if not e['alimentation'] < e['debut_diffusion'] < e['nuit'] < e['fin_diffusion']:
        raise ValueError('Ordre attendu : mise en file < debut < nuit < fin.')
    jours = emission.get('jours')
    if not isinstance(jours, list) or not jours or any(j not in JOURS for j in jours):
        raise ValueError('Choisissez au moins un jour de diffusion.')
    e['jours'] = [j for j in JOURS if j in jours]
    return e, jours_feries


def _curseur():
    db = get_db_connection()
    if not db:
        raise RuntimeError('Connexion DB impossible')
    cur = db.cursor()
    cur.execute(
        "CREATE TABLE IF NOT EXISTS airvs_planning ("
        " station_id INT NOT NULL, version INT NOT NULL, contenu LONGTEXT NOT NULL,"
        " cree_le DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,"
        " PRIMARY KEY (station_id, version)) DEFAULT CHARSET=utf8mb4")
    return db, cur


def _premiere_colonne(ligne, nom, rang):
    return ligne[nom] if isinstance(ligne, dict) else ligne[rang]


def _lire(cur, station):
    cur.execute("SELECT version, contenu FROM airvs_planning WHERE station_id = %s "
                "ORDER BY version DESC LIMIT 1", (station,))
    ligne = cur.fetchone()
    if ligne:
        return (_premiere_colonne(ligne, 'version', 0),
                json.loads(_premiere_colonne(ligne, 'contenu', 1)))
    with open(GRILLE_INITIALE, encoding='utf-8') as f:
        return 0, dict(json.load(f), station=STATIONS[station])


def _playlists(cur, station):
    try:
        cur.execute("SELECT name, is_enabled, nb_tracks FROM azuracast_playlists_cache "
                    "WHERE station_id = %s ORDER BY name", (station,))
        lignes = cur.fetchall()
    except Exception:  # cache absent : la saisie reste possible
        return []
    return [{'fichier': nom_fichier(_premiere_colonne(p, 'name', 0)),
             'nom': _premiere_colonne(p, 'name', 0),
             'active': bool(_premiere_colonne(p, 'is_enabled', 1)),
             'titres': _premiere_colonne(p, 'nb_tracks', 2) or 0} for p in lignes]


@planning_bp.route('/api/planning/<int:station>')
@login_requis
def lire_planning(station):
    if station not in STATIONS:
        return jsonify(error='Station non geree.'), 404
    try:
        db, cur = _curseur()
        try:
            version, grille = _lire(cur, station)
            return jsonify(version=version, emission=grille['emission'],
                           jours_feries=grille['jours_feries'], playlists=_playlists(cur, station))
        finally:
            db.close()
    except Exception as exc:
        return jsonify(error=str(exc)), 500


@planning_bp.route('/api/planning/<int:station>', methods=['PUT'])
@login_requis
def enregistrer_planning(station):
    if station not in STATIONS:
        return jsonify(error='Station non geree.'), 404
    # JSON + en-tete personnalise : un formulaire d'un autre site ne peut pas les envoyer
    corps = request.get_json(silent=True)
    if not isinstance(corps, dict) or request.headers.get('X-Requested-With') != 'airvs':
        return jsonify(error='Requete refusee.'), 400
    try:
        emission, feries = valider(corps.get('emission'), corps.get('jours_feries'))
    except ValueError as exc:
        return jsonify(error=str(exc)), 400
    try:
        db, cur = _curseur()
        try:
            version, grille = _lire(cur, station)
            if corps.get('version') != version:
                return jsonify(error='La grille a change entre-temps : rechargez la page.'), 409
            grille.update(emission=emission, jours_feries=feries)
            cur.execute("INSERT INTO airvs_planning (station_id, version, contenu) "
                        "VALUES (%s, %s, %s)",
                        (station, version + 1, json.dumps(grille, ensure_ascii=False)))
            db.commit()
            return jsonify(version=version + 1)
        finally:
            db.close()
    except Exception as exc:
        return jsonify(error=str(exc)), 500


@planning_bp.route('/api/planning/<int:station>/export')
@login_requis
def exporter_planning(station):
    if station not in STATIONS:
        return jsonify(error='Station non geree.'), 404
    try:
        db, cur = _curseur()
        try:
            _, grille = _lire(cur, station)
        finally:
            db.close()
    except Exception as exc:
        return jsonify(error=str(exc)), 500
    return Response(json.dumps(grille, ensure_ascii=False, indent=2), mimetype='application/json',
                    headers={'Content-Disposition': 'attachment; filename=planning_station%d.json' % station})


@planning_bp.route('/api/planning/<int:station>/publication', methods=['POST'])
@login_requis
def publier_planning(station):
    corps = request.get_json(silent=True)
    if station not in STATIONS:
        return jsonify(error='Station non geree.'), 404
    if not isinstance(corps, dict) or request.headers.get('X-Requested-With') != 'airvs':
        return jsonify(error='Requete refusee.'), 400
    action = corps.get('action')
    if action not in ('verifier', 'publier', 'redemarrer'):
        return jsonify(error='Action inconnue.'), 400
    try:
        db, cur = _curseur()
        try:
            version, _ = _lire(cur, station)
            if not version or corps.get('version') != version:
                return jsonify(error='Enregistrez la grille (ou rechargez la page) avant.'), 409
            cur.execute("SELECT id FROM taches_planifiees WHERE type_action = 'PLANNING_PUBLIER' "
                        "AND statut IN ('en_attente', 'en_cours') LIMIT 1")
            if cur.fetchone():
                return jsonify(error='Une publication est deja en cours.'), 409
            cur.execute("INSERT INTO taches_planifiees (type_action, statut, parametres, date_creation) "
                        "VALUES ('PLANNING_PUBLIER', 'en_attente', %s, NOW())",
                        (json.dumps({'station_id': station, 'action': action, 'version': version}),))
            tache = cur.lastrowid
            db.commit()
            return jsonify(tache=tache)
        finally:
            db.close()
    except Exception as exc:
        return jsonify(error=str(exc)), 500


@planning_bp.route('/api/planning/tache/<int:tache>')
@login_requis
def suivre_publication(tache):
    try:
        db, cur = _curseur()
        try:
            cur.execute("SELECT statut, log_resultat FROM taches_planifiees "
                        "WHERE id = %s AND type_action = 'PLANNING_PUBLIER'", (tache,))
            ligne = cur.fetchone()
        finally:
            db.close()
    except Exception as exc:
        return jsonify(error=str(exc)), 500
    if not ligne:
        return jsonify(error='Tache inconnue.'), 404
    return jsonify(statut=_premiere_colonne(ligne, 'statut', 0),
                   journal=(_premiere_colonne(ligne, 'log_resultat', 1) or '')[-4000:])
