// ═══════════════════════════════════════════════════════════════════════════
// metadonnees.js — Chantier 21.7 P2 : onglet « Métadonnées » (modal d'édition)
//
// Pattern rotation.js : le dashboard ne touche jamais l'API AzuraCast
// (machine sans internet). Recherche locale SQL + modal construit
// dynamiquement depuis MEDIA_FIELDS (/api/metadonnees/champs) ;
// l'enregistrement crée une tâche worker METADATA_UPDATE (SQL RadioDJ
// d'abord, puis PUT AzuraCast delta) et le modal affiche les statuts
// par canal (marqueur __METADATA_RESULT__ parsé par le blueprint).
// Chantier 21.7 — P2 (onglet « Fichier »/renommage R5 : phase P3).
//
// v2 (28/11 — affinage recette P2) :
//   ① anti double-envoi : après une tâche terminée SANS canal en échec,
//     les valeurs saisies deviennent la référence (_valeursInitiales
//     actualisées) — un 2e clic sur « Enregistrer » sans modification
//     affiche « Aucune modification détectée » au lieu de relancer une
//     tâche inutile (delta vide côté worker) ; si un canal est en échec,
//     les valeurs initiales restent inchangées → le re-clic relance
//     (réessai voulu) ;
//   ② récap harmonisé : alert-info + badges par canal (convention badges
//     du dashboard, lisible en thème clair ET sombre — alert-light
//     restait blanc sur le thème sombre : style.css ne la surcharge pas).
//
// v3 (28/11 — recette complète, retours exploitant) :
//   ③ ergonomie bouton : libellé « Mettre à jour » (dans index.html) et
//     GRISAGE RÉACTIF — le bouton est désactivé tant qu'aucun champ ne
//     diffère de la référence : gris à l'ouverture du modal, re-gris
//     après un succès (référence actualisée par _majInitialesSiSucces),
//     actif dès la première vraie modification (listeners 'input'
//     délégués sur #meta-form), toujours gris tant qu'une tâche est en
//     cours (_tacheEnCours). La ligne de récap « Un nouvel Enregistrer
//     sans nouvelle modification ne relance pas de tâche » est retirée
//     (le bouton gris l'exprime sans un mot) ; la garde « Aucune
//     modification détectée » reste en filet de sécurité uniquement.
//   ④ champ « commentaires » retiré du modal (liste effective MEDIA_FIELDS
//     filtrée côté blueprint : CHAMPS_RETIRES — jamais utilisé en
//     exploitation, libellé brut P1 « comments » ambigu) ; le champ
//     personnalisé AzuraCast n'est pas supprimé. Les branches JS du
//     formulaire qui le traitaient sont retirées en conséquence.
// ═══════════════════════════════════════════════════════════════════════════
(function() {
    'use strict';

    var _champs = null;          // MEDIA_FIELDS effectives (liste serveur)
    var _titreCourant = null;    // détail du titre ouvert dans le modal
    var _valeursInitiales = {};  // {key: valeur} à l'ouverture du modal
    var _pollTimer = null;
    var _champsCharges = false;

    function $(id) { return document.getElementById(id); }

    function _esc(t) {
        if (t === null || t === undefined) return '';
        return String(t).replace(/&/g, '&amp;').replace(/</g, '&lt;')
                        .replace(/>/g, '&gt;').replace(/"/g, '&quot;');
    }

    function _logConsole(msg) {
        try { console.log('[METADONNEES]', msg); } catch (e) {}
    }

    // ── Fetch wrappers (pattern rotation.js) ──
    function _get(url) {
        return fetch(url, { cache: 'no-store' })
            .then(function(r) {
                if (!r.ok) return r.json().then(function(j) {
                    throw new Error(j.erreur || ('HTTP ' + r.status));
                });
                return r.json();
            });
    }
    function _post(url, body) {
        return fetch(url, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(body || {})
        }).then(function(r) {
            return r.json().then(function(j) {
                if (!r.ok) throw new Error(j.erreur || ('HTTP ' + r.status));
                return j;
            });
        });
    }

    function _duree(seconds) {
        var s = parseInt(seconds, 10);
        if (isNaN(s) || s < 0) return '—';
        var h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60),
            sec = s % 60;
        if (h > 0) return h + ':' + String(m).padStart(2, '0') + ':' +
            String(sec).padStart(2, '0');
        return m + ':' + String(sec).padStart(2, '0');
    }

    // ═════════════════════════════════════════════════════════
    // MEDIA_FIELDS (chargées une fois, avant l'ouverture du modal)
    // ═════════════════════════════════════════════════════════

    function chargerChamps() {
        if (_champsCharges) return Promise.resolve(_champs);
        return _get('/api/metadonnees/champs').then(function(r) {
            _champs = r.champs || [];
            _champsCharges = true;
            _logConsole(_champs.length + ' champ(s) MEDIA_FIELDS chargés');
            return _champs;
        });
    }

    // ═════════════════════════════════════════════════════════
    // Recherche + tableau de résultats
    // ═════════════════════════════════════════════════════════

    function rechercher() {
        var q = $('meta-recherche').value.trim();
        var status = $('meta-recherche-status');
        if (q.length < 2) {
            status.textContent = '2 caractères minimum.';
            return;
        }
        status.textContent = 'Recherche…';
        _get('/api/metadonnees/recherche?q=' + encodeURIComponent(q))
            .then(function(r) {
                var tbody = $('meta-tbody');
                if (!r.titres || !r.titres.length) {
                    tbody.innerHTML = '<tr><td colspan="8" class="text-muted ' +
                        'p-3">Aucun titre trouvé pour « ' + _esc(q) + ' ».</td></tr>';
                    status.textContent = '0 résultat';
                    return;
                }
                var lignes = r.titres.map(function(t) {
                    return '<tr><td class="text-muted">' + t.ID + '</td>' +
                        '<td>' + _esc(t.artist) + '</td>' +
                        '<td>' + _esc(t.title) + '</td>' +
                        '<td class="small">' + _esc(t.album || '') + '</td>' +
                        '<td>' + _esc(t.year || '') + '</td>' +
                        '<td>' + _esc(t.bpm || '') + '</td>' +
                        '<td class="small">' + _esc(t.isrc || '') + '</td>' +
                        '<td><button type="button" class="btn btn-sm ' +
                        'btn-outline-primary" data-song="' + t.ID + '">✏️ Éditer</button></td></tr>';
                }).join('');
                tbody.innerHTML = lignes;
                status.textContent = r.total + ' résultat(s) — clic sur « Éditer »';
            })
            .catch(function(e) {
                status.innerHTML = '<span class="text-danger">⚠ ' +
                    _esc(e.message) + '</span>';
            });
    }

    function rendreTableau() {
        var tbody = $('meta-tbody');
        if (!tbody) return;
        tbody.addEventListener('click', function(e) {
            var btn = e.target.closest('button[data-song]');
            if (!btn) return;
            ouvrirEdition(parseInt(btn.getAttribute('data-song'), 10));
        });
    }

    // ═════════════════════════════════════════════════════════
    // Modal d'édition
    // ═════════════════════════════════════════════════════════

    function ouvrirEdition(songId) {
        chargerChamps().then(function() {
            $('meta-recherche-status').textContent = 'Ouverture du titre ' + songId + '…';
            return _get('/api/metadonnees/titre/' + songId);
        }).then(function(d) {
            _titreCourant = d.titre;
            _valeursInitiales = {};
            remplirEntete(d);
            construireFormulaire(d);
            $('meta-modal-resultat').style.display = 'none';
            $('meta-modal-resultat').innerHTML = '';
            majBoutonSelonDelta();
            var el = $('metadonneesEditModal');
            bootstrap.Modal.getOrCreateInstance(el).show();
            $('meta-recherche-status').textContent = '';
        }).catch(function(e) {
            $('meta-recherche-status').innerHTML =
                '<span class="text-danger">⚠ ' + _esc(e.message) + '</span>';
        });
    }

    function remplirEntete(d) {
        var t = d.titre;
        $('meta-modal-titre').textContent =
            'Édition — ' + (t.artist || '(sans artiste)') + ' : ' +
            (t.title || '(sans titre)');
        $('meta-modal-entete').innerHTML =
            '<strong>ID RadioDJ ' + t.ID + '</strong> — ' + _esc(t.artist) +
            ' — ' + _esc(t.title);
        $('meta-modal-technique').innerHTML =
            'Fichier : <code>' + _esc(t.path || '—') + '</code> · Durée : ' +
            _duree(t.duration) +
            ' <span class="text-muted">(infos techniques en lecture seule — cadrage §3.3)</span>';
        // Résolutions AzuraCast connues (cache mapping)
        var st = d.mapping || [];
        if (!st.length) {
            $('meta-modal-stations').innerHTML =
                '<span class="badge bg-secondary">Aucune résolution AzuraCast en cache — ' +
                'la propagation se fera par recherche du média au moment de l\'enregistrement</span>';
        } else {
            var badges = st.map(function(m) {
                var conf = (m.confiance !== null && m.confiance !== undefined)
                    ? parseFloat(m.confiance).toFixed(2) : '?';
                return '<span class="badge bg-info text-dark me-1">Station ' +
                    m.station_id + ' → média ' + m.media_id_azura +
                    ' (conf. ' + conf + ')</span>';
            }).join('');
            $('meta-modal-stations').innerHTML =
                '<span class="small text-muted">Propagation : </span>' + badges;
        }
    }

    function construireFormulaire(d) {
        var form = $('meta-form');
        var t = d.titre;
        var html = '';
        (_champs || []).forEach(function(c) {
            var valSql = t[c.key];
            var val = (valSql === null || valSql === undefined) ? '' : String(valSql);
            var initiale = val;
            _valeursInitiales[c.key] = initiale;
            var note = '';
            if (c.key === 'isrc') {
                note = '<div class="form-text">Format ISRC : 2 lettres + 3 alnum + 7 chiffres ' +
                    '(contrôle tolérant, avertissement sans blocage).</div>';
            }
            var type = (c.type === 'number') ? 'number' : 'text';
            var extra = (c.type === 'number' && c.key === 'annee')
                ? ' min="1000" max="9999" step="1"' : '';
            var input = '<input type="' + type + '" class="form-control" ' +
                'id="meta-champ-' + _esc(c.key) + '" value="' + _esc(initiale) +
                '"' + extra + '>';
            html += '<div class="mb-2"><label class="form-label mb-0 fw-bold" for="meta-champ-' +
                _esc(c.key) + '">' + _esc(c.label || c.key) + '</label>' + input + note + '</div>';
        });
        form.innerHTML = html;
    }

    function collecterModifications() {
        var champs = {};
        (_champs || []).forEach(function(c) {
            var el = $('meta-champ-' + c.key);
            if (!el) return;
            var val = el.value.trim();
            var initiale = _valeursInitiales[c.key] || '';
            if (val === initiale) return;      // champ non modifié → delta strict
            if (val === '') return;            // vide = « ne rien changer »
            champs[c.key] = (c.type === 'number') ? Number(val) : val;
        });
        return champs;
    }

    // v3 : grisage réactif du bouton « Mettre à jour » — actif seulement
    // si au moins un champ diffère de la référence (gris à l'ouverture,
    // re-gris après un succès, actif dès la première vraie modification)
    // et toujours gris tant qu'une tâche est en cours (_tacheEnCours).
    var _tacheEnCours = false;

    function majBoutonSelonDelta() {
        var btn = $('meta-btn-enregistrer');
        if (!btn) return;
        btn.disabled = _tacheEnCours ||
            Object.keys(collecterModifications()).length === 0;
    }

    function validationClient(champs) {
        var erreurs = [];
        if (champs.annee !== undefined) {
            var a = champs.annee;
            if (!Number.isInteger(a) || a < 1000 || a > 9999) {
                erreurs.push('Année : nombre à 4 chiffres attendu.');
            }
        }
        if (champs.bpm !== undefined && (isNaN(champs.bpm))) {
            erreurs.push('BPM : valeur numérique attendue.');
        }
        return erreurs;
    }

    function avertissementIsrc(champs) {
        var el = $('meta-champ-isrc');
        if (!el || champs.isrc === undefined) return null;
        var compact = el.value.replace(/[\s\-]/g, '');
        if (/^[A-Za-z]{2}[A-Za-z0-9]{3}[0-9]{7}$/.test(compact)) return null;
        return 'Format ISRC inhabituel — l\'enregistrement restera possible ' +
            '(contrôle non bloquant).';
    }

    function enregistrer() {
        var champs = collecterModifications();
        var zone = $('meta-modal-resultat');
        var erreurs = validationClient(champs);
        if (erreurs.length) {
            zone.style.display = 'block';
            zone.innerHTML = '<div class="alert alert-danger py-2 mb-0">' +
                erreurs.map(_esc).join('<br>') + '</div>';
            return;
        }
        if (!Object.keys(champs).length) {
            zone.style.display = 'block';
            zone.innerHTML = '<div class="alert alert-info py-2 mb-0">' +
                'Aucune modification détectée par rapport aux valeurs ' +
                'affichées — rien à enregistrer, aucune tâche lancée.</div>';
            return;
        }
        var av = avertissementIsrc(champs);
        _tacheEnCours = true;
        $('meta-btn-enregistrer').disabled = true;
        zone.style.display = 'block';
        zone.innerHTML = '<div class="alert alert-info py-2 mb-0">Mise à jour en cours… ' +
            (av ? '<div class="small text-warning">' + _esc(av) + '</div>' : '') +
            '</div>';
        _post('/api/metadonnees/titre/' + _titreCourant.ID + '/enregistrer',
              { champs: champs })
            .then(function(r) {
                pollerTache(r.task_id);
            })
            .catch(function(e) {
                _tacheEnCours = false;
                majBoutonSelonDelta();
                zone.innerHTML = '<div class="alert alert-danger py-2 mb-0">⚠ ' +
                    _esc(e.message) + '</div>';
            });
    }

    function pollerTache(taskId) {
        var zone = $('meta-modal-resultat');
        var essais = 0;
        if (_pollTimer) { clearTimeout(_pollTimer); _pollTimer = null; }

        function _badge(classe) {
            var badges = {
                success:   '<span class="badge bg-success me-1">OK</span>',
                info:      '<span class="badge bg-info text-dark me-1">INFO</span>',
                warning:   '<span class="badge bg-warning text-dark me-1">ATTN</span>',
                danger:    '<span class="badge bg-danger me-1">ÉCHEC</span>',
                secondary: '<span class="badge bg-secondary me-1">RÉCAP</span>'
            };
            return badges[classe] || badges.secondary;
        }

        function _bandeauEtat(statut) {
            if (statut === 'termine') {
                return '<div class="small mb-1"><span class="badge ' +
                    'bg-success">Terminé</span> Tâche #' + taskId + '</div>';
            }
            if (statut === 'erreur') {
                return '<div class="small mb-1"><span class="badge ' +
                    'bg-danger">Erreur</span> Tâche #' + taskId + '</div>';
            }
            return '<div class="small mb-1"><span class="badge bg-info ' +
                'text-dark">En cours</span> Tâche #' + taskId +
                ' — statut : ' + _esc(statut) + '</div>';
        }

        function _majInitialesSiSucces(t) {
            // v2 : après une tâche terminée SANS canal en échec, les valeurs
            // saisies deviennent la référence. v3 : le bouton se re-grise
            // (majBoutonSelonDelta) tant que rien ne diffère de la
            // référence ; en cas d'échec par canal, rien ne change → le
            // bouton reste actif (réessai voulu).
            var enEchec = (t.resume_par_canal || []).some(function(l) {
                return l.classe === 'danger';
            });
            if (enEchec) return;
            (_champs || []).forEach(function(c) {
                var el = $('meta-champ-' + c.key);
                if (el) _valeursInitiales[c.key] = el.value.trim();
            });
        }

        function tick() {
            essais++;
            _get('/api/metadonnees/tache/' + taskId).then(function(t) {
                if (t.resume_par_canal && t.resume_par_canal.length) {
                    var items = t.resume_par_canal.map(function(l) {
                        return '<li class="d-flex align-items-start">' +
                            _badge(l.classe) + '<span>' + _esc(l.texte) +
                            '</span></li>';
                    }).join('');
                    zone.innerHTML = '<div class="alert alert-info py-2 mb-0">' +
                        _bandeauEtat(t.statut) +
                        '<ul class="mb-0 small list-unstyled">' + items + '</ul>' +
                        '</div>';
                    if (t.statut === 'termine') _majInitialesSiSucces(t);
                } else {
                    zone.innerHTML = '<div class="alert alert-info py-2 mb-0">' +
                        _bandeauEtat(t.statut) +
                        '<pre class="small mb-0 mt-1" style="max-height:120px;' +
                        'overflow-y:auto">' + _esc(t.log_tail || '') + '</pre></div>';
                }
                if (t.statut === 'termine' || t.statut === 'erreur') {
                    _tacheEnCours = false;
                    majBoutonSelonDelta();
                    // Valeurs SQL rafraîchies dans le tableau de recherche
                    rechercher();
                } else if (essais < 300) {
                    _pollTimer = setTimeout(tick, 2000);
                } else {
                    _tacheEnCours = false;
                    majBoutonSelonDelta();
                }
            }).catch(function() {
                if (essais < 300) _pollTimer = setTimeout(tick, 2000);
                else { _tacheEnCours = false; majBoutonSelonDelta(); }
            });
        }
        tick();
    }

    // ═════════════════════════════════════════════════════════
    // Init
    // ═════════════════════════════════════════════════════════

    function init() {
        var pane = $('nav-metadonnees');
        if (!pane) return;  // onglet absent (déploiement partiel)

        $('meta-btn-recherche').addEventListener('click', rechercher);
        $('meta-recherche').addEventListener('keydown', function(e) {
            if (e.key === 'Enter') { e.preventDefault(); rechercher(); }
        });
        $('meta-btn-enregistrer').addEventListener('click', enregistrer);
        // v3 : grisage réactif — toute saisie dans le formulaire recalcule
        // l'état du bouton (délégation d'événement : le form est reconstruit
        // à chaque ouverture mais l'élément #meta-form persiste).
        $('meta-form').addEventListener('input', majBoutonSelonDelta);
        rendreTableau();
        chargerChamps();

        // Rechargement des champs à chaque affichage de l'onglet
        var btnTab = $('nav-metadonnees-tab');
        if (btnTab) {
            btnTab.addEventListener('click', function() {
                setTimeout(function() { chargerChamps(); }, 150);
            });
        }
        _logConsole('onglet Métadonnées initialisé (21.7 P2 v3)');
    }

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', init);
    } else {
        init();
    }
})();
