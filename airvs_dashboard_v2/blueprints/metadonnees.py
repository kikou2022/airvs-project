# -*- coding: utf-8 -*-
"""
metadonnees.py — Chantier 21.7 P2 : Blueprint Flask de l'onglet « Métadonnées ».

Onglet d'édition des métadonnées d'un titre du parc (modal d'édition média,
cadrage 21.7 v3). La machine dashboard Windows est SANS internet (fait
d'architecture confirmé en P1 — cadrage §5.2) : ce blueprint n'appelle JAMAIS
l'API AzuraCast. Il insère une tâche METADATA_UPDATE dans taches_planifiees ;
le worker (pige, avec internet et la clé API) exécute :
  1. UPDATE songs (RadioDJ .30) — écriture source d'abord ;
  2. si le SQL a réussi : PUT AzuraCast delta par station (6/7), avec
     statuts par canal consignés dans le journal de la tâche + marqueur
     __METADATA_RESULT__ (JSON brut) que ce blueprint relit pour l'affichage.

Endpoints (tous sous login_requis) :
  GET  /api/metadonnees/champs                       → liste MEDIA_FIELDS effective
  GET  /api/metadonnees/recherche?q=...              → recherche titres RadioDJ
  GET  /api/metadonnees/titre/<song_id>              → détail + mapping stations
  POST /api/metadonnees/titre/<song_id>/enregistrer  → crée la tâche METADATA_UPDATE
  GET  /api/metadonnees/tache/<task_id>              → statut + statuts par canal

Gardes implémentés :
  - la colonne songs.comments n'est JAMAIS éditable ici (réservée au flag
    AZURA_* du pipeline/badge — critère d'acceptation n°10 du cadrage) :
    elle n'existe dans aucune entrée MEDIA_FIELDS déclarée, et toute entrée
    de surcharge qui la déclarerait en source radiodj est ignorée ;
  - année = entier 4 chiffres, BPM = numérique (refus 400 sinon) ;
  - ISRC : contrôle de format TOLÉRANT (avertissement non bloquant) ;
  - station_ids filtrées sur (6, 7) — valeurs du parc.

HOTFIX 2026.11.27-A — genre RadioDJ :
  la table songs n'a PAS de colonne `genre` (erreur MySQL 1054 constatée
  à la première recherche du modal). RadioDJ v2 stocke le genre dans
  songs.id_genre → table genre (nom) — pattern lecture existant 21.3
  (worker : JOIN genre g ON s.id_genre = g.ID). D'où :
  - recherche + détail : LEFT JOIN genre, alias g.name AS genre ;
  - MEDIA_FIELDS genre normalisées (fallback OU surcharge config) :
    column id_genre + ref genre.name — jamais une colonne songs.genre ;
  - écriture (worker) : nom → ID ; nom absent de la table genre → genre
    RadioDJ non modifié (journal) et propagation AzuraCast du genre
    assurée (champ natif). Aucun INSERT dans genre (schéma complet non
    relevé — cf. CR).

AFFINAGE 2026.11.28-C — champ « commentaires » retiré du modal :
  jamais utilisé en exploitation (recette du 28/11) et son libellé
  hérité de la P1 (« comments ») prêtait à confusion. L'entrée est
  filtrée de la liste effective (défaut OU surcharge config.json) via
  CHAMPS_RETIRES — aucune édition du config.json nécessaire. Le champ
  personnalisé AzuraCast « commentaires » n'est PAS supprimé côté
  AzuraCast (la sonde média continue de l'afficher). Rétablir dans le
  modal = retirer 'commentaires' de CHAMPS_RETIRES.

FIX 2026.11.28-D — recherche dédoublée par ID :
  recette 28/11 (captures d'écran) : chaque résultat de la recherche du
  modal s'affichait EN DOUBLE avec le MÊME ID (« Wrecking Ball » 6 lignes
  = 3 IDs ×2 ; « le dimanche au soleil » 4 = 2 IDs ×2), alors que la
  recherche de la page d'accueil — même WHERE, SANS le JOIN genre — ne
  dédouble pas. Le fan-out vient donc de la jointure genre (ID de genre
  présents en double côté support — table miroir ou jointure fédérée :
  sonde_genre_recherche_217.py du lot pour trancher la racine données).
  Double garde dans la recherche : 1) le JOIN consomme un genre
  DÉDOUBLONNÉ par ID (sous-requête GROUP BY ID) ; 2) dédoublonnage
  applicatif par ID (première ligne conservée) — quel que soit le
  support, une ligne par titre. Le détail applique la même sous-requête
  (fetchone était déjà immunisé, cohérence des valeurs affichées).
"""

import json
import re
import pymysql
from flask import Blueprint, jsonify, request

from utils import get_db_connection, _charger_config_json
from blueprints.auth import login_requis

metadonnees_bp = Blueprint('metadonnees', __name__)

_STATIONS_AUTORISEES = (6, 7)

# Marqueur écrit par le worker en fin de tâche (logger raw_append) :
# une seule ligne "__METADATA_RESULT__{json...}" parsée ici pour l'affichage
# des statuts par canal dans le modal.
MARQUEUR_RESULTAT = "__METADATA_RESULT__"

# ── MEDIA_FIELDS par défaut (cadrage 21.7 v3 §4 — slugs réels relevés P1) ──
# Surcharge possible : section "MEDIA_FIELDS" du config.json du dashboard.
# Le worker possède le même mécanisme côté config worker (pige) — ajouter un
# champ futur = une entrée dans les DEUX configs (aucun code).
MEDIA_FIELDS_DEFAUT = [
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

# AFFINAGE 28-C — champs retirés du modal (liste effective, surcharge
# config.json comprise). Motif : « commentaires » jamais utilisé en
# exploitation (recette du 28/11) ; libellé brut P1 « comments » ambigu.
# Le champ personnalisé AzuraCast n'est pas supprimé côté AzuraCast.
CHAMPS_RETIRES = {"commentaires"}


def _champs_defaut_actifs():
    """Liste par défaut sans les champs retirés (28-C)."""
    return [c for c in MEDIA_FIELDS_DEFAUT
            if c.get('key') not in CHAMPS_RETIRES]


def _media_fields_effectives():
    """MEDIA_FIELDS effectives : config.json du dashboard si la section est
    présente et bien formée, sinon la liste par défaut (ci-dessus).

    Garde critère n°10 : toute entrée qui déclarerait la colonne songs.comments
    en source 'radiodj' est retirée (colonne réservée au flag AZURA_*).
    HOTFIX 27/11 : toute entrée genre déclarée en colonne `genre` (source
    radiodj, sans ref) est normalisée en id_genre + ref genre.name.
    AFFINAGE 28-C : les champs de CHAMPS_RETIRES sont filtrés (défaut
    comme surcharge)."""
    try:
        cfg = _charger_config_json()
        liste = cfg.get('MEDIA_FIELDS')
    except Exception:
        liste = None
    if not isinstance(liste, list) or not liste:
        return _champs_defaut_actifs()
    champs = []
    for entry in liste:
        if not isinstance(entry, dict):
            continue
        if not entry.get('key') or not entry.get('label'):
            continue
        # Entrée sans aucune cible (colonne SQL ni champ AzuraCast) : inerte,
        # retirée pour éviter un champ muet dans le modal.
        if not ((entry.get('source') == 'radiodj' and entry.get('column'))
                or entry.get('azuracast') or entry.get('azuracast_custom')):
            continue
        # Garde n°10 — songs.comments jamais éditable depuis le modal.
        if entry.get('source') == 'radiodj' and \
                str(entry.get('column') or '').strip().lower() == 'comments':
            continue
        # HOTFIX 27/11 — entrée genre en colonne `genre` (surcharge config)
        # normalisée : songs.genre n'existe pas (1054) → id_genre + ref.
        if entry.get('key') == 'genre' and entry.get('source') == 'radiodj' \
                and not entry.get('ref'):
            entry = dict(entry)
            entry['column'] = 'id_genre'
            entry['ref'] = 'genre.name'
        champs.append(entry)
    champs = [c for c in champs if c.get('key') not in CHAMPS_RETIRES]
    return champs if champs else _champs_defaut_actifs()


def _creer_tache(type_action, parametres_dict):
    """Insère une tâche dans taches_planifiees (pattern blueprints/rotation.py).

    Returns: (task_id, None) ou (None, message_erreur).
    """
    try:
        db = get_db_connection()
        cursor = db.cursor()
        cursor.execute(
            "INSERT INTO taches_planifiees (type_action, statut, parametres, "
            "date_creation) VALUES (%s, 'en_attente', %s, NOW())",
            (type_action, json.dumps(parametres_dict, ensure_ascii=False))
        )
        db.commit()
        task_id = cursor.lastrowid
        cursor.close()
        db.close()
        return task_id, None
    except Exception as e:
        return None, f"{type(e).__name__}: {e}"


def _valider_saisie_champ(champ, valeur):
    """Valide/normalise une valeur saisie pour un champ MEDIA_FIELDS.

    Returns: (valeur_normalisee, None) ou (None, message_erreur).
    """
    cle = champ.get('key')
    if champ.get('type') == 'number':
        if isinstance(valeur, bool) or valeur is None or valeur == '':
            return None, f"{cle} : valeur numérique attendue"
        try:
            n = float(valeur)
        except (TypeError, ValueError):
            return None, f"{cle} : valeur numérique attendue (reçu {valeur!r})"
        if cle == 'annee':
            annee = int(round(n))
            if annee < 1000 or annee > 9999:
                return None, "annee : l'année doit être un nombre à 4 chiffres"
            return annee, None
        # bpm (et futurs numériques) : entier si la valeur est entière
        if n == int(n):
            return int(n), None
        return n, None
    # type text (et défaut)
    if valeur is None:
        return None, f"{cle} : valeur texte attendue"
    texte = str(valeur).strip()
    if texte == '':
        return None, f"{cle} : valeur vide"
    return texte, None


def _isrc_conforme(valeur):
    """Format ISRC tolérant : 12 caractères alphanumériques une fois les
    hyphens/espaces retirés (cadrage §7.2 — avertissement non bloquant)."""
    compact = re.sub(r'[\s\-]', '', str(valeur or ''))
    return bool(re.fullmatch(r'[A-Za-z]{2}[A-Za-z0-9]{3}[0-9]{7}', compact))


# ═══════════════════════════════════════════════════════════════════════
# Endpoints
# ═══════════════════════════════════════════════════════════════════════

@metadonnees_bp.route('/api/metadonnees/champs')
@login_requis
def api_metadonnees_champs():
    """Liste MEDIA_FIELDS effective — le modal construit son formulaire
    dynamiquement depuis cette liste (ordre de déclaration = ordre d'affichage)."""
    return jsonify({
        "champs": _media_fields_effectives(),
        "stations": list(_STATIONS_AUTORISEES),
    })


@metadonnees_bp.route('/api/metadonnees/recherche')
@login_requis
def api_metadonnees_recherche():
    """Recherche de titres RadioDJ (song_type=0) par artiste ou titre.
    Pattern SQL identique à la recherche de la page d'accueil (app.py)."""
    q = (request.args.get('q') or '').strip()
    if len(q) < 2:
        return jsonify({"erreur": "Saisissez au moins 2 caractères."}), 400
    limite = min(int(request.args.get('limite', 50) or 50), 100)
    try:
        db = get_db_connection()
        cursor = db.cursor(pymysql.cursors.DictCursor)
        critere = f"%{q}%"
        cursor.execute(
            "SELECT s.ID, s.artist, s.title, s.album, g.name AS genre, "
            "s.isrc, s.year, s.bpm, s.duration, s.`path` "
            "FROM songs s "
            "LEFT JOIN (SELECT ID, MAX(name) AS name FROM genre "
            "           GROUP BY ID) g ON s.id_genre = g.ID "
            "WHERE s.song_type = 0 "
            "AND (s.artist LIKE %s OR s.title LIKE %s) "
            "ORDER BY s.artist ASC, s.title ASC LIMIT %s",
            (critere, critere, limite)
        )
        lignes = cursor.fetchall()
        cursor.close()
        db.close()
    except Exception as e:
        return jsonify({"erreur": f"{type(e).__name__}: {e}"}), 500
    # FIX 2026.11.28-D — dédoublonnage par ID (cf. en-tête du module) :
    # le JOIN genre doublait chaque ligne (ID de genre en double côté
    # support) ; la recherche accueil, sans ce JOIN, ne dédouble pas.
    # Garde universel : UNE ligne par ID (première conservée), quel que
    # soit le support (table miroir, moteur fédéré, ...).
    titres = []
    ids_vus = set()
    for t in lignes:
        if t['ID'] in ids_vus:
            continue
        ids_vus.add(t['ID'])
        titres.append(t)
    return jsonify({"titres": titres, "total": len(titres)})


@metadonnees_bp.route('/api/metadonnees/titre/<int:song_id>')
@login_requis
def api_metadonnees_detail(song_id):
    """Détail d'un titre : valeurs actuelles (source RadioDJ) + résolutions
    AzuraCast connues du cache mapping_radiodj_azura (stations 6/7)."""
    try:
        db = get_db_connection()
        cursor = db.cursor(pymysql.cursors.DictCursor)
        cursor.execute(
            "SELECT t.ID, t.artist, t.title, t.album, g.name AS genre, "
            "t.isrc, t.year, t.bpm, t.duration, t.`path`, t.date_added "
            "FROM songs t "
            # FIX 2026.11.28-D — même genre dédoublonné que la recherche
            # (fetchone était déjà immunisé contre le fan-out ; cohérence
            # des valeurs affichées dans le modal).
            "LEFT JOIN (SELECT ID, MAX(name) AS name FROM genre "
            "           GROUP BY ID) g ON t.id_genre = g.ID "
            "WHERE t.ID = %s AND t.song_type = 0",
            (song_id,)
        )
        titre = cursor.fetchone()
        if not titre:
            cursor.close()
            db.close()
            return jsonify({"erreur": f"Titre {song_id} introuvable."}), 404
        cursor.execute(
            "SELECT station_id, media_id_azura, methode_matching, confiance "
            "FROM mapping_radiodj_azura "
            "WHERE song_id_radiodj = %s AND actif = 1 ORDER BY station_id",
            (song_id,)
        )
        mapping = cursor.fetchall()
        cursor.close()
        db.close()
    except Exception as e:
        return jsonify({"erreur": f"{type(e).__name__}: {e}"}), 500
    return jsonify({"titre": titre, "mapping": mapping})


@metadonnees_bp.route('/api/metadonnees/titre/<int:song_id>/enregistrer',
                      methods=['POST'])
@login_requis
def api_metadonnees_enregistrer(song_id):
    """Enregistre les modifications : valide la saisie, insère la tâche
    worker METADATA_UPDATE (SQL puis PUT delta — cadrage §5.2/§6).
    Corps attendu : {"champs": {key: nouvelle_valeur, ... uniquement les
    champs modifiés}, "station_ids": [6, 7] (optionnel, défaut 6+7)}."""
    body = request.get_json(silent=True) or {}
    champs_recus = body.get('champs')
    if not isinstance(champs_recus, dict) or not champs_recus:
        return jsonify({"erreur":
                        "Aucune modification fournie (champs vide)."}), 400

    # Station ids : filtrées sur les valeurs du parc, défaut 6+7
    stations_recues = body.get('station_ids') or []
    station_ids = []
    for sid in stations_recues:
        try:
            sid_int = int(sid)
        except (TypeError, ValueError):
            continue
        if sid_int in _STATIONS_AUTORISEES and sid_int not in station_ids:
            station_ids.append(sid_int)
    if not station_ids:
        station_ids = list(_STATIONS_AUTORISEES)

    # Validation champ par champ contre la liste effective
    champs_valides = {c['key']: c for c in _media_fields_effectives()
                      if c.get('editable', False)}
    champs_envoyes = {}
    erreurs = []
    avertissement_isrc = None
    for cle, valeur in champs_recus.items():
        champ = champs_valides.get(cle)
        if not champ:
            erreurs.append(f"{cle} : champ inconnu ou non éditable")
            continue
        valeur_ok, err = _valider_saisie_champ(champ, valeur)
        if err:
            erreurs.append(err)
            continue
        if champ.get('format') == 'isrc' and not _isrc_conforme(valeur_ok):
            avertissement_isrc = (
                "Format ISRC inhabituel (2 lettres + 3 alnum éditeur + 7 "
                "chiffres, ex: FR00006000000) — enregistrement effectué "
                "quand même (contrôle non bloquant).")
        champs_envoyes[cle] = valeur_ok

    if erreurs:
        return jsonify({"erreur": " ; ".join(erreurs)}), 400
    if not champs_envoyes:
        return jsonify({"erreur":
                        "Aucun champ modifié exploitable."}), 400

    parametres = {
        "song_id_radiodj": song_id,
        "station_ids": station_ids,
        "champs": champs_envoyes,
    }
    task_id, err = _creer_tache('METADATA_UPDATE', parametres)
    if err:
        return jsonify({"erreur":
                        f"Création de la tâche impossible : {err}"}), 500
    return jsonify({
        "task_id": task_id,
        "station_ids": station_ids,
        "champs": list(champs_envoyes.keys()),
        "avertissement_isrc": avertissement_isrc,
    })


@metadonnees_bp.route('/api/metadonnees/tache/<int:task_id>')
@login_requis
def api_metadonnees_tache(task_id):
    """Statut d'une tâche METADATA_UPDATE + statuts par canal (marqueur
    __METADATA_RESULT__ écrit par le worker, parsé pour l'affichage)."""
    try:
        db = get_db_connection()
        cursor = db.cursor(pymysql.cursors.DictCursor)
        cursor.execute(
            "SELECT id, type_action, statut, log_resultat, date_creation, "
            "date_fin FROM taches_planifiees WHERE id = %s",
            (task_id,)
        )
        tache = cursor.fetchone()
        cursor.close()
        db.close()
    except Exception as e:
        return jsonify({"erreur": f"{type(e).__name__}: {e}"}), 500
    if not tache:
        return jsonify({"erreur": f"Tâche {task_id} introuvable."}), 404

    log = tache.get('log_resultat') or ''
    resultats = None
    resume = []
    # Dernière occurrence du marqueur (la plus récente)
    idx = log.rfind(MARQUEUR_RESULTAT)
    if idx >= 0:
        brut = log[idx + len(MARQUEUR_RESULTAT):].split('\n', 1)[0].strip()
        try:
            resultats = json.loads(brut)
        except (ValueError, TypeError):
            resultats = None
    if resultats:
        if resultats.get('sql_ok'):
            colonnes = ", ".join(resultats.get('champs_sql') or [])
            resume.append({
                "texte": ("RadioDJ : enregistré" +
                          (f" ({colonnes})" if colonnes else "")),
                "classe": "success"})
        else:
            resume.append({
                "texte": "RadioDJ : échec de l'enregistrement SQL — rien "
                         "n'a été poussé vers AzuraCast",
                "classe": "danger"})
        libelles = {
            "ok": ("propagé", "success"),
            "deja_a_jour": ("déjà à jour (aucun envoi nécessaire)", "info"),
            "non_resolu": ("média AzuraCast non résolu — relancer "
                           "l'enregistrement plus tard", "warning"),
            "echec_put": ("propagation en échec — relancer "
                          "l'enregistrement", "danger"),
            "echec_get": ("propagation en échec (lecture) — relancer "
                          "l'enregistrement", "danger"),
            "echec_reseau": ("propagation en échec (réseau) — relancer "
                             "l'enregistrement", "danger"),
            "erreur_config": ("module API indisponible côté worker",
                              "danger"),
        }
        for st in resultats.get('stations') or []:
            libelle, classe = libelles.get(
                st.get('statut'), (st.get('statut') or '?', 'secondary'))
            texte = f"Station {st.get('station_id')} : {libelle}"
            if st.get('media_id'):
                texte += f" (média {st['media_id']})"
            if st.get('detail'):
                texte += f" — {st['detail']}"
            resume.append({"texte": texte, "classe": classe})
        if resultats.get('resume'):
            resume.append({"texte": resultats['resume'],
                           "classe": "secondary"})

    return jsonify({
        "id": tache['id'],
        "type_action": tache['type_action'],
        "statut": tache['statut'],
        "date_creation": str(tache.get('date_creation') or ''),
        "date_fin": str(tache.get('date_fin') or ''),
        "resume_par_canal": resume,
        "log_tail": log[-2000:],
    })
