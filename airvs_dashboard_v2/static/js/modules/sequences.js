// ═══════════════════════════════════════════════════════════════════════════
// sequences.js — Lot 2026.12.22-A : onglet Séquences (v1)
//
// Grille Liquidsoap en cache worker (option A — iframe). Le dashboard .39
// est isolé d'internet : la régénération passe par la tâche worker
// SEQUENCES_REGEN (blueprints/sequences.py), puis polling du statut
// (modèle rotation.js). Cache-buster : l'iframe est chargée avec
// ?v=<md5-8> pour que le navigateur serve la nouvelle grille après une
// régénération. La page servie est autonome (aucune dépendance externe).
// ═══════════════════════════════════════════════════════════════════════════
(function() {
    'use strict';

    var _pollTimer = null;

    function $(id) { return document.getElementById(id); }

    function _esc(t) {
        if (t === null || t === undefined) return '';
        return String(t).replace(/&/g, '&amp;').replace(/</g, '&lt;')
                        .replace(/>/g, '&gt;').replace(/"/g, '&quot;');
    }

    function _get(url) {
        return fetch(url, { cache: 'no-store' })
            .then(function(r) { return r.json(); });
    }
    function _post(url, body) {
        return fetch(url, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(body || {})
        }).then(function(r) { return r.json(); });
    }

    // ── Méta du cache (ligne d'en-tête) + iframe ──
    function appliquerMeta(m) {
        var el = $('seq-meta-ligne');
        if (el) {
            if (m.vide) {
                el.innerHTML = '<span class="text-warning">Cache vide — ' +
                    'cliquer « Régénérer » pour la première génération.</span>';
            } else if (m.erreur) {
                el.innerHTML = '<span class="text-warning">⚠ ' + _esc(m.erreur) + '</span>';
            } else {
                var meta = m.meta || {};
                var tot = meta.totaux || {};
                var bits = [];
                if (meta.nb_triggers !== undefined && meta.nb_triggers !== null) {
                    bits.push('<strong>' + meta.nb_triggers + '</strong> déclencheurs');
                }
                if (tot.toth) { bits.push(tot.toth + ' TOTH'); }
                if (tot.relais) { bits.push(tot.relais + ' relais'); }
                if (meta.version) { bits.push('séquences ' + _esc(meta.version)); }
                if (m.source_md5) { bits.push('export .liq ' + _esc(String(m.source_md5).substring(0, 8))); }
                if (m.date_export) {
                    bits.push('exporté le ' + _esc(String(m.date_export).substring(0, 16).replace('T', ' ')));
                }
                el.innerHTML = bits.join(' · ') || 'Cache présent.';
            }
        }
        var fr = $('seq-iframe');
        if (fr) { fr.src = '/api/sequences/grille?v=' + (m.source_md5 || '0').substring(0, 8); }
    }

    function chargerMeta() {
        return _get('/api/sequences/meta?station_id=7').then(appliquerMeta)
            .catch(function() {
                appliquerMeta({ vide: false, erreur: 'méta indisponible (cache worker absent ?)' });
            });
    }

    // ── Statut de la dernière tâche ──
    var _LIBELLES_STATUT = {
        'en_attente': 'en attente…', 'en_cours': 'en cours…',
        'termine': 'terminée', 'erreur': 'EN ERREUR', 'annule': 'annulée'
    };

    function afficherStatut(t) {
        var el = $('seq-statut-tache');
        if (!el || !t) return;
        var lib = _LIBELLES_STATUT[t.statut] || t.statut;
        el.innerHTML = 'Régénération #' + t.task_id + ' : ' + lib;
        el.className = 'small ' + (t.statut === 'erreur' ? 'text-danger fw-bold' : 'text-muted');
    }

    function afficherLog(texte) {
        var zone = $('seq-zone-log');
        if (!zone || !texte) return;
        zone.classList.remove('d-none');
        zone.textContent = texte;
    }

    function armerBouton() {
        var btn = $('seq-btn-regen');
        if (!btn) return;
        btn.disabled = false;
        btn.innerHTML = '🔄 Régénérer';
    }

    // ── Polling de la tâche (modèle rotation.js) ──
    function poller(taskId) {
        if (_pollTimer) { clearTimeout(_pollTimer); _pollTimer = null; }
        var essais = 0;
        function tick() {
            _get('/api/sequences/task/' + taskId).then(function(t) {
                essais++;
                if (t.erreur && !t.statut) {
                    afficherStatut({ task_id: taskId, statut: 'erreur' });
                    armerBouton();
                    return;
                }
                if (t.statut === 'termine') {
                    afficherStatut(t);
                    afficherLog(t.log_tail);
                    // Rafraîchir méta + iframe (cache-buster md5)
                    setTimeout(chargerMeta, 400);
                    armerBouton();
                    return;
                }
                if (t.statut === 'erreur' || t.statut === 'annule') {
                    afficherStatut(t);
                    afficherLog(t.log_tail);
                    armerBouton();
                    return;
                }
                afficherStatut(t);
                if (essais < 200) {
                    _pollTimer = setTimeout(tick, 2000);
                } else {
                    armerBouton();
                }
            }).catch(function() {
                essais++;
                if (essais < 200) { _pollTimer = setTimeout(tick, 2000); }
                else { armerBouton(); }
            });
        }
        tick();
    }

    // ── Initialisation ──
    function init() {
        chargerMeta();

        // État de la dernière régénération (à l'ouverture de l'onglet)
        _get('/api/sequences/task/last').then(function(t) {
            if (t && t.task_id) { afficherStatut(t); }
        }).catch(function() {});

        var btn = $('seq-btn-regen');
        if (btn) {
            btn.addEventListener('click', function() {
                btn.disabled = true;
                btn.innerHTML = '⏳ Régénération…';
                var zone = $('seq-zone-log');
                if (zone) { zone.classList.add('d-none'); }
                _post('/api/sequences/regenerer', { station_id: 7 }).then(function(r) {
                    if (r.erreur) {
                        afficherStatut({ task_id: '?', statut: 'erreur' });
                        afficherLog('ERREUR : ' + r.erreur);
                        armerBouton();
                        return;
                    }
                    afficherStatut({ task_id: r.task_id, statut: 'en_attente' });
                    poller(r.task_id);
                }).catch(function() {
                    afficherLog('ERREUR : requête /api/sequences/regenerer impossible.');
                    armerBouton();
                });
            });
        }
    }

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', init);
    } else {
        init();
    }
})();
