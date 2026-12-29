"""blueprints/programmation.py -- Programmation avancée + Pool + Auto-check AIRVS.

Routes extraites de app.py pour le blueprint programmation_bp.

Programmation avancée :
  - CRUD créneaux (list, create, update, delete)
  - Dry-run, test pool, forcer lancement
  - Statistiques détaillées, historique
  - Import depuis Google Sheets

Pool de titres validés :
  - Validation, migration/réparation schéma
  - Stats, résultats paginés, export CSV
  - Auto-validations (list, upsert, toggle, delete)

Auto-check Google Sheets :
  - Config (get/save), trigger manuel
  - Notifications, dernier résultat
"""

import json
import os
import re
import time
import threading
import traceback
import csv
import io
from datetime import datetime

import pymysql
from flask import Blueprint, request, jsonify, session, Response

from utils import get_db_connection, _logger, _charger_config_json, _assurer_schema_airvs_avance
from blueprints.auth import login_requis
from utils import is_in_azuracast


programmation_bp = Blueprint('programmation', __name__)


# ─── Helpers ────────────────────────────────────────────────────────────


def _calculer_prochaine_execution(frequence, horaires):
    """Calcule la prochaine date/heure d'exécution en fonction de la fréquence et des horaires."""
    from datetime import datetime, timedelta
    now = datetime.now()
    today_str = now.strftime('%Y-%m-%d')
    # Trier les horaires
    horaires_sorted = sorted(horaires)
    for h in horaires_sorted:
        target = datetime.strptime(f"{today_str} {h}", "%Y-%m-%d %H:%M")
        if target > now:
            return target.strftime('%Y-%m-%d %H:%M:%S')
    # Tous les horaires sont passés aujourd'hui → prochain jour, 1er horaire
    if horaires_sorted:
        target = datetime.strptime(f"{today_str} {horaires_sorted[0]}", "%Y-%m-%d %H:%M")
        target += timedelta(days=1)
        return target.strftime('%Y-%m-%d %H:%M:%S')
    return None


# ─── Routes : Programmation avancée ─────────────────────────────────────


# ─── Routes : Pool de titres validés ────────────────────────────────────

@programmation_bp.route('/api/pool/valider', methods=['POST'])
@login_requis
def api_pool_valider():
    """Déclenche une validation manuelle d'un Sheet vers un pool.
    Crée une tâche VALIDATION_POOL_SHEETS que le worker exécutera."""
    _assurer_schema_airvs_avance()
    try:
        data = request.get_json(force=True) or {}
        sheets_id = (data.get('sheets_id') or '').strip()
        onglet = (data.get('onglet') or '').strip()
        semaine = (data.get('semaine') or '').strip()
        dry_run = bool(data.get('dry_run', False))
        demande_par = (data.get('demande_par') or session.get('user', 'inconnu')).strip()

        if not sheets_id or not onglet:
            return jsonify({"status": "error",
                            "message": "Champs requis: sheets_id, onglet"}), 400

        # Résoudre l'alias via config.json
        sheets_resolved = sheets_id
        try:
            with open('config.json', 'r', encoding='utf-8') as f:
                cfg = json.load(f)
            aliases = cfg.get('sheets_aliases', {})
            if sheets_id in aliases:
                sheets_resolved = aliases[sheets_id]
        except Exception:
            pass

        parametres = {
            'sheets_id': sheets_resolved if sheets_resolved != sheets_id else sheets_id,
            'onglet': onglet,
            'semaine': semaine,
            'dry_run': dry_run,
            'demande_par': demande_par,
        }
        db = get_db_connection()
        if not db:
            return jsonify({"status": "error", "message": "DB indisponible"}), 500
        cursor = db.cursor()
        cursor.execute(
            "INSERT INTO taches_planifiees (type_action, statut, parametres, date_creation) "
            "VALUES ('VALIDATION_POOL_SHEETS', 'en_attente', %s, NOW())",
            (json.dumps(parametres),)
        )
        task_id = cursor.lastrowid
        db.commit()
        cursor.close()
        db.close()

        return jsonify({
            "status": "ok",
            "task_id": task_id,
            "message": (f"Tâche de validation pool créée (#{task_id}). "
                        f"Le worker va lire le Sheet '{sheets_id}' onglet '{onglet}'. "
                        + ("Mode DRY-RUN." if dry_run else "Mode ÉCRITURE."))
        })
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


@programmation_bp.route('/api/pool/migrer', methods=['POST'])
@login_requis
def api_pool_migrer():
    actions = []
    erreurs = []

    try:
        if _assurer_schema_airvs_avance():
            actions.append("✓ _assurer_schema_airvs_avance() exécuté (tables + migrations de base)")
        else:
            erreurs.append("_assurer_schema_airvs_avance() a échoué (voir logs Flask)")

        db = get_db_connection()
        if not db:
            return jsonify({"status": "error",
                            "message": "Connexion DB impossible",
                            "actions": actions,
                            "erreurs": erreurs + ["get_db_connection() a retourné None"]}), 500
        cursor = db.cursor()
        dcursor = db.cursor(pymysql.cursors.DictCursor)  # pour information_schema

        # 2. Créer airvs_pool_meta si elle n'existe pas
        try:
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS airvs_pool_meta (
                  id              INT AUTO_INCREMENT PRIMARY KEY,
                  nom             VARCHAR(100) NOT NULL,
                  source          VARCHAR(50)  NOT NULL,
                  sheet_alias     VARCHAR(40)  DEFAULT NULL,
                  jour_defaut     VARCHAR(10)  DEFAULT NULL,
                  actif           TINYINT(1)   NOT NULL DEFAULT 1,
                  date_creation   DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
                  UNIQUE KEY nom (nom)
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
            """)
            actions.append("✓ Table airvs_pool_meta vérifiée/créée")
        except Exception as e:
            erreurs.append(f"CREATE airvs_pool_meta : {type(e).__name__}: {e}")

        # 3. Ajouter les colonnes multiformat à airvs_pool_titres si manquantes
        colonnes_multiformat = [
            ("source",         "VARCHAR(50)  NOT NULL DEFAULT 'inconnu'"),
            ("feuille",        "VARCHAR(50)  DEFAULT NULL"),
            ("ligne",          "INT          DEFAULT NULL"),
            ("jour",           "VARCHAR(10)  DEFAULT NULL"),
            ("artiste_saisi",  "VARCHAR(255) NOT NULL DEFAULT ''"),
            ("titre_saisi",    "VARCHAR(255) NOT NULL DEFAULT ''"),
            ("annee_saisie",   "INT          DEFAULT NULL"),
            ("album_saisi",    "VARCHAR(255) DEFAULT NULL"),
            ("infos_saisi",    "TEXT         DEFAULT NULL"),
            ("score_match",    "INT          DEFAULT NULL"),
            ("motif_rejet",    "VARCHAR(255) DEFAULT NULL"),
            ("valide_par",     "VARCHAR(100) DEFAULT NULL"),
        ]
        for col, defn in colonnes_multiformat:
            try:
                dcursor.execute(
                    "SELECT COLUMN_NAME FROM information_schema.columns "
                    "WHERE table_schema = DATABASE() "
                    "AND table_name = 'airvs_pool_titres' "
                    "AND column_name = %s",
                    (col,)
                )
                if dcursor.fetchone() is None:
                    cursor.execute(
                        f"ALTER TABLE airvs_pool_titres "
                        f"ADD COLUMN {col} {defn}"
                    )
                    actions.append(f"✓ Colonne airvs_pool_titres.{col} ajoutée")
            except Exception as e:
                erreurs.append(f"ADD COLUMN airvs_pool_titres.{col} : {type(e).__name__}: {e}")

        # 4. Sécuriser la colonne onglet
        try:
            dcursor.execute(
                "SELECT COLUMN_DEFAULT FROM information_schema.columns "
                "WHERE table_schema = DATABASE() "
                "AND table_name = 'airvs_pool_titres' "
                "AND column_name = 'onglet'"
            )
            row = dcursor.fetchone()
            if row and row.get('COLUMN_DEFAULT') is None:
                cursor.execute(
                    "ALTER TABLE airvs_pool_titres "
                    "MODIFY COLUMN onglet VARCHAR(60) NOT NULL DEFAULT ''"
                )
                actions.append("✓ Colonne airvs_pool_titres.onglet : DEFAULT '' ajouté (sécurité legacy)")
        except Exception as e:
            erreurs.append(f"MODIFY onglet DEFAULT : {type(e).__name__}: {e}")

        # 4b. Rendre song_id tolérant aux NULL
        try:
            dcursor.execute(
                "SELECT IS_NULLABLE FROM information_schema.columns "
                "WHERE table_schema = DATABASE() "
                "AND table_name = 'airvs_pool_titres' "
                "AND column_name = 'song_id'"
            )
            row = dcursor.fetchone()
            if row and row.get('IS_NULLABLE') == 'NO':
                cursor.execute(
                    "ALTER TABLE airvs_pool_titres "
                    "MODIFY COLUMN song_id INT NULL DEFAULT 0"
                )
                actions.append("✓ Colonne airvs_pool_titres.song_id : NOT NULL → NULL DEFAULT 0 (tolérance worker multiformat)")
        except Exception as e:
            erreurs.append(f"MODIFY song_id NULL DEFAULT 0 : {type(e).__name__}: {e}")

        # 4c. Étendre ENUM statut
        try:
            dcursor.execute(
                "SELECT COLUMN_TYPE FROM information_schema.columns "
                "WHERE table_schema = DATABASE() "
                "AND table_name = 'airvs_pool_titres' "
                "AND column_name = 'statut'"
            )
            row = dcursor.fetchone()
            if row:
                col_type = (row.get('COLUMN_TYPE') or '').lower()
                valeurs_manquantes = [v for v in ("'rejete'", "'doublon'") if v not in col_type]
                if valeurs_manquantes:
                    cursor.execute(
                        "ALTER TABLE airvs_pool_titres "
                        "MODIFY COLUMN statut ENUM('valide','manquant','rejete','doublon') "
                        "NOT NULL DEFAULT 'valide'"
                    )
                    actions.append(f"✓ Colonne airvs_pool_titres.statut : ENUM étendu avec {valeurs_manquantes} (worker multiformat)")
        except Exception as e:
            erreurs.append(f"MODIFY statut ENUM rejete/doublon : {type(e).__name__}: {e}")

        # 5. Index supplémentaire sur source
        try:
            dcursor.execute(
                "SELECT INDEX_NAME FROM information_schema.statistics "
                "WHERE table_schema = DATABASE() "
                "AND table_name = 'airvs_pool_titres' "
                "AND index_name = 'idx_source' "
                "LIMIT 1"
            )
            if dcursor.fetchone() is None:
                cursor.execute(
                    "ALTER TABLE airvs_pool_titres ADD INDEX idx_source (source)"
                )
                actions.append("✓ Index idx_source ajouté sur airvs_pool_titres")
        except Exception as e:
            erreurs.append(f"ADD INDEX idx_source : {type(e).__name__}: {e}")

        # 6. Vérifier que airvs_worker_info existe
        try:
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS airvs_worker_info (
                  id              INT NOT NULL DEFAULT 1,
                  version         VARCHAR(64)  NOT NULL,
                  demarrage_le    DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
                  hostname        VARCHAR(128) DEFAULT NULL,
                  PRIMARY KEY (id)
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
            """)
            actions.append("✓ Table airvs_worker_info vérifiée/créée")
        except Exception as e:
            erreurs.append(f"CREATE airvs_worker_info : {type(e).__name__}: {e}")

        try:
            dcursor.close()
        except Exception:
            pass
        db.commit()
        cursor.close()
        db.close()

        # 7. Statut renvoyé au frontend
        schema_errors = getattr(_assurer_schema_airvs_avance, '_last_errors', [])
        if schema_errors:
            erreurs.extend(schema_errors)

        if erreurs:
            statut = "partiel" if actions else "error"
        else:
            statut = "ok"

        return jsonify({
            "status": statut,
            "actions": actions,
            "erreurs": erreurs,
            "debug_url": "/api/pool/debug_schema",
            "message": (f"Migration terminée — {len(actions)} action(s) effectuée(s), "
                        f"{len(erreurs)} erreur(s). "
                        f"Voir /api/pool/debug_schema pour diagnostic détaillé.")
        })
    except Exception as e:
        import traceback
        return jsonify({
            "status": "error",
            "message": f"Exception pendant la migration : {type(e).__name__}: {e}",
            "actions": actions,
            "erreurs": erreurs + [f"{type(e).__name__}: {e}", traceback.format_exc()]
        }), 500


@programmation_bp.route('/api/pool/debug_schema')
@login_requis
def api_pool_debug_schema():
    """Diagnostique détaillé du schéma SQL."""
    ret = _assurer_schema_airvs_avance()
    erreurs = getattr(_assurer_schema_airvs_avance, '_last_errors', [])

    try:
        db = get_db_connection()
        if not db:
            return jsonify({
                "return_value": ret,
                "erreurs_schema": erreurs,
                "error": "DB indisponible"
            })
        cursor = db.cursor(pymysql.cursors.DictCursor)

        cursor.execute("""
            SELECT table_name, table_rows, engine, table_comment
            FROM information_schema.tables
            WHERE table_schema = DATABASE()
            AND table_name LIKE 'airvs_%'
            ORDER BY table_name
        """)
        tables = [dict(r) for r in cursor.fetchall()]

        cursor.execute("""
            SELECT column_name, column_type, is_nullable, column_default, extra
            FROM information_schema.columns
            WHERE table_schema = DATABASE()
            AND table_name = 'airvs_pool_titres'
            ORDER BY ordinal_position
        """)
        colonnes = [dict(r) for r in cursor.fetchall()]

        tables_attendues = [
            'airvs_grille_avance',
            'airvs_historique_avance',
            'airvs_pool_titres',
            'airvs_pool_auto_validation',
            'airvs_pool_meta',
            'airvs_worker_info',
            'airvs_auto_check_config',
            'airvs_notifications',
        ]
        cursor.execute("""
            SELECT table_name FROM information_schema.tables
            WHERE table_schema = DATABASE()
            AND table_name IN ('airvs_grille_avance','airvs_historique_avance',
                              'airvs_pool_titres','airvs_pool_auto_validation',
                              'airvs_pool_meta','airvs_worker_info',
                              'airvs_auto_check_config','airvs_notifications')
        """)
        existantes = set(r['table_name'] for r in cursor.fetchall())
        tables_attendues_status = [
            {"table": t, "existe": 1 if t in existantes else 0}
            for t in tables_attendues
        ]

        try:
            cursor.execute("SELECT COUNT(*) AS c FROM taches_planifiees")
            taches_count = cursor.fetchone()['c']
        except Exception as e:
            taches_count = f"ERREUR: {type(e).__name__}: {e}"

        cursor.close()
        db.close()

        return jsonify({
            "return_value": ret,
            "erreurs_schema": erreurs,
            "tables_airvs": tables,
            "tables_attendues": tables_attendues_status,
            "colonnes_airvs_pool_titres": colonnes,
            "taches_planifiees_count": taches_count,
            "db_host": getattr(get_db_connection, '_last_host', None),
        })
    except Exception as e:
        import traceback
        return jsonify({
            "return_value": ret,
            "erreurs_schema": erreurs,
            "error": f"{type(e).__name__}: {e}",
            "traceback": traceback.format_exc()
        }), 500


@programmation_bp.route('/api/pool/stats')
@login_requis
def api_pool_stats():
    _assurer_schema_airvs_avance()
    try:
        db = get_db_connection()
        if not db:
            return jsonify({"error": "DB indisponible"}), 500
        cursor = db.cursor(pymysql.cursors.DictCursor)

        cursor.execute("""
            SELECT
                COUNT(*) AS total,
                COUNT(CASE WHEN statut='valide'  THEN 1 END) AS valide,
                COUNT(CASE WHEN statut='rejete'  THEN 1 END) AS rejete,
                COUNT(CASE WHEN statut='doublon' THEN 1 END) AS doublon,
                COUNT(CASE WHEN statut='manquant' THEN 1 END) AS manquant
            FROM airvs_pool_titres
        """)
        totaux = cursor.fetchone() or {}
        result = {
            "total":   int(totaux.get('total')   or 0),
            "valide":  int(totaux.get('valide')  or 0),
            "rejete":  int(totaux.get('rejete')  or 0),
            "doublon": int(totaux.get('doublon') or 0),
            "manquant":int(totaux.get('manquant')or 0),
        }

        try:
            cursor.execute("""
                SELECT
                    COALESCE(source, 'inconnu') AS source,
                    COUNT(*) AS total,
                    COUNT(CASE WHEN statut='valide' THEN 1 END) AS valide,
                    COUNT(CASE WHEN statut='rejete' THEN 1 END) AS rejete
                FROM airvs_pool_titres
                GROUP BY source
                ORDER BY total DESC
            """)
            result["par_source"] = [dict(r) for r in cursor.fetchall()]
        except Exception as e:
            print(f"[pool/stats] par_source ignoré : {type(e).__name__}: {e}")
            result["par_source"] = []

        try:
            cursor.execute("""
                SELECT
                    COALESCE(semaine, '—') AS semaine,
                    COUNT(*) AS total,
                    COUNT(CASE WHEN statut='valide' THEN 1 END) AS valide,
                    COUNT(CASE WHEN statut='rejete' THEN 1 END) AS rejete
                FROM airvs_pool_titres
                GROUP BY semaine
                ORDER BY semaine DESC
            """)
            result["par_semaine"] = [dict(r) for r in cursor.fetchall()]
        except Exception as e:
            print(f"[pool/stats] par_semaine ignoré : {type(e).__name__}: {e}")
            result["par_semaine"] = []

        try:
            cursor.execute("""
                SELECT
                    id_pool,
                    MAX(sheet_alias) AS sheet_alias,
                    MAX(source) AS source,
                    COUNT(*) AS total,
                    COUNT(CASE WHEN statut='valide' THEN 1 END) AS valide,
                    COUNT(CASE WHEN statut='rejete' THEN 1 END) AS rejete,
                    MAX(date_validation) AS derniere_validation
                FROM airvs_pool_titres
                GROUP BY id_pool
                ORDER BY derniere_validation DESC
                LIMIT 10
            """)
            result["derniers_pools"] = [dict(r) for r in cursor.fetchall()]
        except Exception as e:
            print(f"[pool/stats] derniers_pools ignoré : {type(e).__name__}: {e}")
            result["derniers_pools"] = []

        def _ser(o):
            if hasattr(o, 'isoformat'):
                return o.isoformat()
            return str(o)
        for k, v in list(result.items()):
            if isinstance(v, list):
                for row in v:
                    for kk, vv in list(row.items()):
                        if hasattr(vv, 'isoformat'):
                            row[kk] = vv.isoformat()

        cursor.close()
        db.close()
        return jsonify(result)
    except Exception as e:
        import traceback
        print(f"[pool/stats] ERREUR : {type(e).__name__}: {e}")
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500


@programmation_bp.route('/api/pool/resultats')
@login_requis
def api_pool_resultats():
    _assurer_schema_airvs_avance()
    try:
        db = get_db_connection()
        if not db:
            return jsonify({"error": "DB indisponible"}), 500
        cursor = db.cursor(pymysql.cursors.DictCursor)

        where_clauses = []
        params = []

        id_pool = request.args.get('id_pool', '').strip()
        if id_pool:
            where_clauses.append("id_pool = %s")
            params.append(id_pool)

        source = request.args.get('source', '').strip()
        if source:
            where_clauses.append("source = %s")
            params.append(source)

        statut = request.args.get('statut', '').strip()
        if statut:
            where_clauses.append("statut = %s")
            params.append(statut)

        semaine = request.args.get('semaine', '').strip()
        if semaine:
            where_clauses.append("semaine = %s")
            params.append(semaine)

        recherche = request.args.get('recherche', '').strip()
        if recherche:
            where_clauses.append("(artiste_saisi LIKE %s OR titre_saisi LIKE %s OR artist LIKE %s OR title LIKE %s)")
            like = f"%{recherche}%"
            params.extend([like, like, like, like])

        try:
            limit = int(request.args.get('limit', 50))
        except (ValueError, TypeError):
            limit = 50
        try:
            offset = int(request.args.get('offset', 0))
        except (ValueError, TypeError):
            offset = 0
        limit = max(1, min(limit, 500))
        offset = max(0, offset)

        where_sql = (" WHERE " + " AND ".join(where_clauses)) if where_clauses else ""

        cursor.execute(f"SELECT COUNT(*) AS total FROM airvs_pool_titres{where_sql}", params)
        total = cursor.fetchone()['total'] or 0

        cursor.execute(f"""
            SELECT id, id_pool, sheet_alias, source, feuille, ligne, jour, semaine,
                   song_id, artist, title, year, album,
                   artiste_saisi, titre_saisi, annee_saisie, album_saisi, infos_saisi,
                   score_match, motif_rejet, valide_par,
                   statut, date_validation
            FROM airvs_pool_titres
            {where_sql}
            ORDER BY date_validation DESC, id DESC
            LIMIT %s OFFSET %s
        """, params + [limit, offset])
        rows = cursor.fetchall()

        for r in rows:
            if r.get('date_validation') and hasattr(r['date_validation'], 'isoformat'):
                r['date_validation'] = r['date_validation'].isoformat()

        cursor.close()
        db.close()
        return jsonify({"rows": rows, "total": total})
    except Exception as e:
        import traceback
        print(f"[pool/resultats] ERREUR : {type(e).__name__}: {e}")
        traceback.print_exc()
        return jsonify({"error": str(e), "rows": [], "total": 0}), 500


@programmation_bp.route('/api/pool/export')
@login_requis
def api_pool_export():
    _assurer_schema_airvs_avance()
    try:
        db = get_db_connection()
        if not db:
            return jsonify({"error": "DB indisponible"}), 500
        cursor = db.cursor(pymysql.cursors.DictCursor)

        where_clauses = []
        params = []
        for col in ('id_pool', 'source', 'statut', 'semaine'):
            val = request.args.get(col, '').strip()
            if val:
                where_clauses.append(f"{col} = %s")
                params.append(val)
        recherche = request.args.get('recherche', '').strip()
        if recherche:
            where_clauses.append("(artiste_saisi LIKE %s OR titre_saisi LIKE %s OR artist LIKE %s OR title LIKE %s)")
            like = f"%{recherche}%"
            params.extend([like, like, like, like])
        where_sql = (" WHERE " + " AND ".join(where_clauses)) if where_clauses else ""

        cursor.execute(f"""
            SELECT id_pool, sheet_alias, source, feuille, ligne, jour, semaine,
                   song_id, artist, title, year, album,
                   artiste_saisi, titre_saisi, annee_saisie, album_saisi, infos_saisi,
                   score_match, motif_rejet, valide_par,
                   statut, date_validation
            FROM airvs_pool_titres
            {where_sql}
            ORDER BY date_validation DESC, id DESC
            LIMIT 5000
        """, params)
        rows = cursor.fetchall()
        cursor.close()
        db.close()

        si = io.StringIO()
        si.write('\ufeff')
        writer = csv.writer(si, delimiter=';', quoting=csv.QUOTE_MINIMAL)
        writer.writerow([
            'id_pool', 'sheet_alias', 'source', 'feuille', 'ligne', 'jour', 'semaine',
            'song_id', 'artist', 'title', 'year', 'album',
            'artiste_saisi', 'titre_saisi', 'annee_saisie', 'album_saisi', 'infos_saisi',
            'score_match', 'motif_rejet', 'valide_par',
            'statut', 'date_validation'
        ])
        for r in rows:
            writer.writerow([
                r.get('id_pool'), r.get('sheet_alias'), r.get('source'),
                r.get('feuille'), r.get('ligne'), r.get('jour'), r.get('semaine'),
                r.get('song_id'), r.get('artist'), r.get('title'),
                r.get('year'), r.get('album'),
                r.get('artiste_saisi'), r.get('titre_saisi'), r.get('annee_saisie'),
                r.get('album_saisi'), r.get('infos_saisi'),
                r.get('score_match'), r.get('motif_rejet'), r.get('valide_par'),
                r.get('statut'),
                r['date_validation'].isoformat() if r.get('date_validation') and hasattr(r['date_validation'], 'isoformat') else ''
            ])
        csv_data = si.getvalue()
        return Response(
            csv_data,
            mimetype='text/csv; charset=utf-8',
            headers={'Content-Disposition': 'attachment; filename=airvs_pool_titres.csv'}
        )
    except Exception as e:
        import traceback
        print(f"[pool/export] ERREUR : {type(e).__name__}: {e}")
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500


@programmation_bp.route('/api/pools/list')
@login_requis
def api_pools_list():
    """Liste les pools existants (id_pool distincts) avec leur nombre de titres
    validés et leur date de dernière validation."""
    _assurer_schema_airvs_avance()
    try:
        db = get_db_connection()
        if not db:
            return jsonify({"status": "error", "message": "DB indisponible"}), 500
        cursor = db.cursor(pymysql.cursors.DictCursor)
        cursor.execute("""
            SELECT id_pool,
                   COUNT(CASE WHEN statut='valide'  THEN 1 END) AS nb_valide,
                   COUNT(CASE WHEN statut='rejete'  THEN 1 END) AS nb_rejete,
                   COUNT(CASE WHEN statut='manquant' THEN 1 END) AS nb_manquant,
                   COUNT(CASE WHEN statut='doublon' THEN 1 END) AS nb_doublon,
                   MAX(date_validation) AS derniere_validation
            FROM airvs_pool_titres
            GROUP BY id_pool
            ORDER BY derniere_validation DESC
        """)
        rows = cursor.fetchall()
        for r in rows:
            if r.get('derniere_validation') and hasattr(r['derniere_validation'], 'isoformat'):
                r['derniere_validation'] = r['derniere_validation'].isoformat()
        cursor.close()
        db.close()
        return jsonify({"status": "ok", "pools": rows})
    except Exception as e:
        import traceback
        print(f"[pools/list] ERREUR : {type(e).__name__}: {e}")
        traceback.print_exc()
        return jsonify({"status": "error", "message": str(e)}), 500


@programmation_bp.route('/api/pool/auto/list')
@login_requis
def api_pool_auto_list():
    """Liste les auto-validations configurées."""
    _assurer_schema_airvs_avance()
    try:
        db = get_db_connection()
        if not db:
            return jsonify({"status": "error", "message": "DB indisponible"}), 500
        cursor = db.cursor(pymysql.cursors.DictCursor)
        cursor.execute("""
            SELECT id, sheet_alias, onglet, frequence, heure, jour_semaine,
                   actif, derniere_execution, date_creation
            FROM airvs_pool_auto_validation
            ORDER BY id ASC
        """)
        rows = cursor.fetchall()
        cursor.close()
        db.close()
        return jsonify({"status": "ok", "items": rows})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


@programmation_bp.route('/api/pool/auto/upsert', methods=['POST'])
@login_requis
def api_pool_auto_upsert():
    """Crée ou met à jour une auto-validation."""
    _assurer_schema_airvs_avance()
    try:
        data = request.get_json(force=True) or {}
        auto_id = data.get('id')
        sheet_alias = (data.get('sheet_alias') or '').strip()
        onglet = (data.get('onglet') or '').strip()
        frequence = (data.get('frequence') or 'quotidienne').strip()
        heure = (data.get('heure') or '03:00').strip()
        jour_semaine = data.get('jour_semaine')
        actif = 1 if data.get('actif', True) else 0

        if not sheet_alias or not onglet:
            return jsonify({"status": "error",
                            "message": "Champs requis: sheet_alias, onglet"}), 400
        if frequence not in ('quotidienne', 'hebdo'):
            return jsonify({"status": "error",
                            "message": "frequence doit être 'quotidienne' ou 'hebdo'"}), 400
        if frequence == 'hebdo':
            try:
                jour_semaine = int(jour_semaine) if jour_semaine is not None else None
                if jour_semaine is None or not (1 <= jour_semaine <= 7):
                    return jsonify({"status": "error",
                                    "message": "jour_semaine requis (1-7) pour frequence=hebdo"}), 400
            except (ValueError, TypeError):
                return jsonify({"status": "error",
                                "message": "jour_semaine doit être un entier 1-7"}), 400
        else:
            jour_semaine = None

        db = get_db_connection()
        if not db:
            return jsonify({"status": "error", "message": "DB indisponible"}), 500
        cursor = db.cursor()
        if auto_id:
            cursor.execute(
                "UPDATE airvs_pool_auto_validation "
                "SET sheet_alias=%s, onglet=%s, frequence=%s, heure=%s, "
                "    jour_semaine=%s, actif=%s WHERE id=%s",
                (sheet_alias, onglet, frequence, heure + ':00' if heure.count(':') == 1 else heure,
                 jour_semaine, actif, auto_id)
            )
        else:
            cursor.execute(
                "INSERT INTO airvs_pool_auto_validation "
                "(sheet_alias, onglet, frequence, heure, jour_semaine, actif, date_creation) "
                "VALUES (%s, %s, %s, %s, %s, %s, NOW())",
                (sheet_alias, onglet, frequence, heure + ':00' if heure.count(':') == 1 else heure,
                 jour_semaine, actif)
            )
            auto_id = cursor.lastrowid
        db.commit()
        cursor.close()
        db.close()
        return jsonify({"status": "ok", "id": auto_id})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


@programmation_bp.route('/api/pool/auto/toggle', methods=['POST'])
@login_requis
def api_pool_auto_toggle():
    """Active/désactive une auto-validation."""
    _assurer_schema_airvs_avance()
    try:
        data = request.get_json(force=True) or {}
        auto_id = data.get('id')
        actif = 1 if data.get('actif') else 0
        if not auto_id:
            return jsonify({"status": "error", "message": "id requis"}), 400
        db = get_db_connection()
        if not db:
            return jsonify({"status": "error", "message": "DB indisponible"}), 500
        cursor = db.cursor()
        cursor.execute(
            "UPDATE airvs_pool_auto_validation SET actif=%s WHERE id=%s",
            (actif, auto_id)
        )
        db.commit()
        cursor.close()
        db.close()
        return jsonify({"status": "ok"})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


@programmation_bp.route('/api/pool/auto/delete', methods=['POST'])
@login_requis
def api_pool_auto_delete():
    """Supprime une auto-validation."""
    _assurer_schema_airvs_avance()
    try:
        data = request.get_json(force=True) or {}
        auto_id = data.get('id')
        if not auto_id:
            return jsonify({"status": "error", "message": "id requis"}), 400
        db = get_db_connection()
        if not db:
            return jsonify({"status": "error", "message": "DB indisponible"}), 500
        cursor = db.cursor()
        cursor.execute(
            "DELETE FROM airvs_pool_auto_validation WHERE id=%s",
            (auto_id,)
        )
        db.commit()
        cursor.close()
        db.close()
        return jsonify({"status": "ok"})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


# ─── Routes : Auto-check Google Sheets ─────────────────────────────────

@programmation_bp.route('/api/auto_check/config', methods=['GET'])
@login_requis
def api_auto_check_config_get():
    """Retourne la configuration de l'auto-check Google Sheets.
    Si aucune config n'existe encore, retourne les valeurs par défaut."""
    _assurer_schema_airvs_avance()
    try:
        db = get_db_connection()
        if not db:
            return jsonify({"status": "error", "message": "DB indisponible"}), 500
        cursor = db.cursor(pymysql.cursors.DictCursor)
        cursor.execute("SELECT COUNT(*) AS cnt FROM airvs_auto_check_config")
        row = cursor.fetchone()
        if row['cnt'] == 0:
            cursor.close()
            db.close()
            return jsonify({
                "status": "ok",
                "config": {
                    "actif": False,
                    "frequence": "2x_jour",
                    "horaires": ["03:00", "15:00"],
                    "sheets_surveilles": [],
                    "derniere_execution": None,
                    "prochaine_execution": None,
                }
            })
        cursor.execute("""
            SELECT actif, frequence, horaires, sheets_surveilles,
                   derniere_execution, prochaine_execution
            FROM airvs_auto_check_config LIMIT 1
        """)
        cfg = cursor.fetchone()
        cursor.close()
        db.close()
        if isinstance(cfg.get('horaires'), str):
            cfg['horaires'] = json.loads(cfg['horaires'])
        if isinstance(cfg.get('sheets_surveilles'), str):
            cfg['sheets_surveilles'] = json.loads(cfg['sheets_surveilles'])
        return jsonify({"status": "ok", "config": cfg})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


@programmation_bp.route('/api/auto_check/config', methods=['POST'])
@login_requis
def api_auto_check_config_save():
    """Sauvegarde la configuration de l'auto-check."""
    _assurer_schema_airvs_avance()
    try:
        data = request.get_json(force=True) or {}
        actif = 1 if data.get('actif', False) else 0
        frequence = (data.get('frequence') or '2x_jour').strip()
        horaires = data.get('horaires', ['03:00', '15:00'])
        sheets_surveilles = data.get('sheets_surveilles', [])

        frequences_valides = ['1x_jour', '2x_jour', '3x_jour', 'personnalise']
        if frequence not in frequences_valides:
            return jsonify({"status": "error",
                            "message": f"Fréquence invalide. Valeurs: {frequences_valides}"}), 400

        if not isinstance(horaires, list) or len(horaires) == 0:
            return jsonify({"status": "error",
                            "message": "Au moins un horaire requis"}), 400
        for h in horaires:
            import re as _re
            if not _re.match(r'^\d{2}:\d{2}$', h):
                return jsonify({"status": "error",
                                "message": f"Format horaire invalide: {h} (HH:MM attendu)"}), 400

        if not isinstance(sheets_surveilles, list):
            return jsonify({"status": "error",
                            "message": "sheets_surveilles doit être un tableau"}), 400

        prochaine_execution = _calculer_prochaine_execution(frequence, horaires)

        db = get_db_connection()
        if not db:
            return jsonify({"status": "error", "message": "DB indisponible"}), 500
        cursor = db.cursor()

        cursor.execute("SELECT COUNT(*) AS cnt FROM airvs_auto_check_config")
        cnt = cursor.fetchone()[0]
        if cnt > 0:
            cursor.execute("""
                UPDATE airvs_auto_check_config
                SET actif=%s, frequence=%s, horaires=%s, sheets_surveilles=%s,
                    prochaine_execution=%s
            """, (actif, frequence, json.dumps(horaires),
                  json.dumps(sheets_surveilles), prochaine_execution))
        else:
            cursor.execute("""
                INSERT INTO airvs_auto_check_config
                (actif, frequence, horaires, sheets_surveilles, prochaine_execution, date_creation)
                VALUES (%s, %s, %s, %s, %s, NOW())
            """, (actif, frequence, json.dumps(horaires),
                  json.dumps(sheets_surveilles), prochaine_execution))
        db.commit()
        cursor.close()
        db.close()
        return jsonify({"status": "ok", "message": "Configuration auto-check sauvegardée"})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


@programmation_bp.route('/api/auto_check/trigger', methods=['POST'])
@login_requis
def api_auto_check_trigger():
    """Déclenche manuellement une vérification des Google Sheets."""
    _assurer_schema_airvs_avance()
    try:
        data = request.get_json(force=True) or {}
        sheets_a_checker = data.get('sheets', [])

        if not sheets_a_checker:
            db = get_db_connection()
            if not db:
                return jsonify({"status": "error", "message": "DB indisponible"}), 500
            cursor = db.cursor(pymysql.cursors.DictCursor)
            cursor.execute("SELECT sheets_surveilles FROM airvs_auto_check_config LIMIT 1")
            cfg = cursor.fetchone()
            cursor.close()
            db.close()
            if cfg:
                sheets_a_checker = json.loads(cfg['sheets_surveilles']) if isinstance(cfg['sheets_surveilles'], str) else cfg['sheets_surveilles']
            if not sheets_a_checker:
                config = _charger_config_json()
                sheets_a_checker = list(config.get("sheets", {}).keys())

        if not sheets_a_checker:
            return jsonify({"status": "error",
                            "message": "Aucun Sheet à vérifier. Configurez les sheets dans l'auto-check."}), 400

        parametres = {
            'sheets_a_checker': sheets_a_checker,
            'declenche_par': 'manuel',
        }
        db = get_db_connection()
        if not db:
            return jsonify({"status": "error", "message": "DB indisponible"}), 500
        cursor = db.cursor()
        cursor.execute(
            "INSERT INTO taches_planifiees (type_action, statut, parametres, date_creation) "
            "VALUES ('AUTO_CHECK_SHEETS', 'en_attente', %s, NOW())",
            (json.dumps(parametres),)
        )
        task_id = cursor.lastrowid
        db.commit()
        cursor.close()
        db.close()
        return jsonify({
            "status": "ok",
            "task_id": task_id,
            "message": f"Vérification lancée pour {len(sheets_a_checker)} sheet(s) — tâche #{task_id}"
        })
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


@programmation_bp.route('/api/auto_check/notifications', methods=['GET'])
@login_requis
def api_auto_check_notifications():
    """Retourne les notifications de nouvelles entrées Google Sheets."""
    _assurer_schema_airvs_avance()
    try:
        non_lues = request.args.get('non_lues', '0') == '1'
        limit = min(int(request.args.get('limit', '50')), 200)

        db = get_db_connection()
        if not db:
            return jsonify({"status": "error", "message": "DB indisponible"}), 500
        cursor = db.cursor(pymysql.cursors.DictCursor)

        if non_lues:
            cursor.execute("""
                SELECT id, type_notification, sheet_alias, message, lu, date_creation
                FROM airvs_notifications
                WHERE lu = 0
                ORDER BY date_creation DESC LIMIT %s
            """, (limit,))
        else:
            cursor.execute("""
                SELECT id, type_notification, sheet_alias, message, lu, date_creation
                FROM airvs_notifications
                ORDER BY date_creation DESC LIMIT %s
            """, (limit,))

        rows = cursor.fetchall()

        cursor.execute("SELECT COUNT(*) AS cnt FROM airvs_notifications WHERE lu = 0")
        nb_non_lues = cursor.fetchone()['cnt']

        cursor.close()
        db.close()
        return jsonify({
            "status": "ok",
            "notifications": rows,
            "nb_non_lues": nb_non_lues
        })
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


@programmation_bp.route('/api/auto_check/notifications/mark_read', methods=['POST'])
@login_requis
def api_auto_check_notifications_mark_read():
    """Marque des notifications comme lues."""
    _assurer_schema_airvs_avance()
    try:
        data = request.get_json(force=True) or {}
        db = get_db_connection()
        if not db:
            return jsonify({"status": "error", "message": "DB indisponible"}), 500
        cursor = db.cursor()

        if data.get('all'):
            cursor.execute("UPDATE airvs_notifications SET lu = 1 WHERE lu = 0")
        elif data.get('ids'):
            placeholders = ','.join(['%s'] * len(data['ids']))
            cursor.execute(
                f"UPDATE airvs_notifications SET lu = 1 WHERE id IN ({placeholders})",
                tuple(data['ids'])
            )
        else:
            cursor.close()
            db.close()
            return jsonify({"status": "error", "message": "ids[] ou all=true requis"}), 400

        db.commit()
        cursor.close()
        db.close()
        return jsonify({"status": "ok"})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


@programmation_bp.route('/api/auto_check/last_result', methods=['GET'])
@login_requis
def api_auto_check_last_result():
    """Retourne le résultat de la dernière vérification auto-check."""
    _assurer_schema_airvs_avance()
    try:
        db = get_db_connection()
        if not db:
            return jsonify({"status": "error", "message": "DB indisponible"}), 500
        cursor = db.cursor(pymysql.cursors.DictCursor)
        cursor.execute("""
            SELECT id, statut, log_resultat, date_creation, date_fin
            FROM taches_planifiees
            WHERE type_action = 'AUTO_CHECK_SHEETS'
            ORDER BY id DESC LIMIT 1
        """)
        row = cursor.fetchone()
        cursor.close()
        db.close()
        if not row:
            return jsonify({"status": "ok", "last_result": None})
        return jsonify({"status": "ok", "last_result": row})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500
