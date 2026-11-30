// PATCH 01/09/2026 v2 — Sécurité frontend (ne pas écraser dossiers si résultat suspect)
// + Message « Scan worker en cours… » (le bouton délègue maintenant au worker qui scanne SSHFS)
// [P3-S4] Phase 3 Étape 4 — Extraction JS sync-azuracast
/**
 * sync-azuracast.js — Module AzuraCast
 * Extrait de index.html (Phase 3 Step 4)
 *
 * Dépendances (window globals) :
 *   window.escapeHtml, window.escapeAttr, window.formatDuration,
 *   window.showToast, window.copierTexteSansClipboardAPI,
 *   window.loadCategories, window.loadSubcategories  (utils.js)
 *   window.formatDurationLong, window.rechercheEnCours, window.refreshExplorateur
 */
(function() {

    // ── Aliases vers les modules externes ──
    var escapeHtml = window.escapeHtml;
    var escapeAttr = window.escapeAttr;
    var formatDuration = window.formatDuration;
    var showToast = window.showToast;
    var copierTexteSansClipboardAPI = window.copierTexteSansClipboardAPI;
    var loadCategories = window.loadCategories;
    var loadSubcategories = window.loadSubcategories;
    // formatDurationLong : défini dans le monolithe (DOMContentLoaded), avec fallback inline
    function formatDurationLong(totalSeconds) {
        if (window.formatDurationLong) return window.formatDurationLong(totalSeconds);
        if (!totalSeconds || isNaN(totalSeconds) || totalSeconds <= 0) return '0:00';
        var mins = Math.floor(totalSeconds / 60);
        var secs = Math.floor(totalSeconds % 60);
        return mins + ':' + (secs < 10 ? '0' : '') + secs;
    }
    // refreshExplorateur est appelé plus tard (après DOMContentLoaded) → accès via window au moment de l'appel

    // ── Colonnes disponibles par onglet (définit lesquelles sont pertinentes) ──
    var COLONNES_PAR_ONGLET = {
        sheets:     { id: false, annee: true, album: true, bpm: true, duree: true, note: true, poids: true, play: true, ajoute: true, azuracast: true, shazam: true },
        shazam:     { id: false, annee: true, album: true, bpm: true, duree: true, note: false, poids: false, play: false, ajoute: false, azuracast: true, shazam: true },
        animateurs: { id: false, annee: true, album: true, bpm: true, duree: true, note: false, poids: false, play: false, ajoute: false, azuracast: true, shazam: true },
        assiste:    { id: false, annee: true, album: true, bpm: true, duree: true, note: false, poids: false, play: false, ajoute: false, azuracast: true, shazam: true },
        sql:        { id: false, annee: true, album: true, bpm: true, duree: true, note: false, poids: false, play: false, ajoute: false, azuracast: true, shazam: false },
        m3u:        { id: false, annee: true, album: true, bpm: true, duree: true, note: false, poids: false, play: false, ajoute: false, azuracast: true, shazam: false }
    };

    // Libellé dynamique pour la colonne shazam selon l'onglet
    var COL_SHAZAM_LABEL = {
        sheets: 'Shazam', shazam: 'Shazam', animateurs: 'Source',
        assiste: 'Shazam', sql: 'Shazam', m3u: 'Shazam'
    };

    // ── PushBuffer : buffer par onglet (spéc Buffer par onglet) ──
    function PushBuffer(key) {
        this.key = key;
        this.selectedFiles = [];
        this.previewHTML = '';
        this.statsText = '';
        this.missingHTML = '';
        this.missingCountText = '';
        this.pushLogText = '';
        this.playlistLogText = '';
        this.pushTaskId = null;
        this.playlistTaskIds = [];
        this.playlistAccumLog = '';
        this.isPushing = false;
        this.isPlaylistPending = false;
        this.intervalPush = null;
        this.intervalPlaylist = null;
        // Initialiser colonnesVisibles depuis le profil de l'onglet
        var profil = COLONNES_PAR_ONGLET[key];
        this.colonnesVisibles = profil ? Object.assign({}, profil) : {
            id: false, annee: true, album: true, bpm: true, duree: true,
            note: false, poids: false, play: false, ajoute: false,
            azuracast: true, shazam: true
        };
    }

    var pushBuffers = {
        assiste: new PushBuffer('assiste'),
        sql: new PushBuffer('sql'),
        m3u: new PushBuffer('m3u'),
        sheets: new PushBuffer('sheets'),
        shazam: new PushBuffer('shazam'),
        animateurs: new PushBuffer('animateurs')
    };
    // Exposer globalement pour accès depuis index.html (populatePushPreviewFromSheet)
    window.pushBuffers = pushBuffers;

    function getActiveBufferKey() {
        if (getPushMode() === 'bulk') return null;
        return getPushMode();
    }

    function getActiveBuffer() {
        var key = getActiveBufferKey();
        return key ? pushBuffers[key] : null;
    }

    function getBufferKeyFromTabId(tabId) {
        var map = {
            'push-assiste-tab': 'assiste',
            'push-sql-tab': 'sql',
            'push-m3u-tab': 'm3u',
            'push-sheets-tab': 'sheets',
            'push-shazam-tab': 'shazam',
            'push-animateurs-tab': 'animateurs'
        };
        return map[tabId] || null;
    }

    // ── Toggle colonnes ──
    var TOGGLABLE_COLS = ['id','annee','album','bpm','duree','note','poids','play','ajoute','azuracast','shazam'];

    function saveColonneStateToBuffer(buffer) {
        if (!buffer) return;
        var state = {};
        document.querySelectorAll('.push-col-toggle').forEach(function(cb) {
            state[cb.dataset.col] = cb.checked;
        });
        buffer.colonnesVisibles = state;
    }

    function restoreColonneStateFromBuffer(buffer) {
        if (!buffer || !buffer.colonnesVisibles) return;
        // Mettre à jour les checkboxes du dropdown
        document.querySelectorAll('.push-col-toggle').forEach(function(cb) {
            var col = cb.dataset.col;
            if (buffer.colonnesVisibles.hasOwnProperty(col)) {
                cb.checked = buffer.colonnesVisibles[col];
            }
        });
        // Appliquer les classes sur le thead et le tbody
        _applyColonnesFromBuffer(buffer);
    }

    // Appliquer les col-hidden sur le th et les td du tbody à partir du buffer
    function _applyColonnesFromBuffer(buffer) {
        if (!buffer || !buffer.colonnesVisibles) return;
        TOGGLABLE_COLS.forEach(function(col) {
            var visible = buffer.colonnesVisibles[col] !== false;
            _toggleColElements(col, visible);
        });
    }

    // Adapter le dropdown de toggles au contexte de l'onglet actif :
    // - désactiver (disabled + unchecked) les colonnes non pertinentes
    // - renommer le label « Shazam » → « Source » pour Animateurs
    function adaptColumnToggleToTab(tabKey) {
        var profil = COLONNES_PAR_ONGLET[tabKey];
        var label = COL_SHAZAM_LABEL[tabKey] || 'Shazam';
        document.querySelectorAll('.push-col-toggle').forEach(function(cb) {
            var col = cb.dataset.col;
            if (!profil || !profil.hasOwnProperty(col)) {
                cb.disabled = true;
                cb.checked = false;
            } else {
                cb.disabled = false;
                // checked sera restauré par restoreColonneStateFromBuffer
            }
            // Renommer dynamiquement le label Shazam
            if (col === 'shazam') {
                var labelEl = cb.parentElement.querySelector('small');
                if (labelEl) labelEl.textContent = label;
            }
        });
        // Renommer aussi le <th> header
        var srcHeader = document.getElementById('push_preview_header_source');
        if (srcHeader) srcHeader.textContent = label;
    }

    function _toggleColElements(col, visible) {
        // Toggle sur le <th>
        var th = document.querySelector('th[data-col="' + col + '"]');
        if (th) {
            if (visible) th.classList.remove('col-hidden');
            else th.classList.add('col-hidden');
        }
        // Toggle sur tous les <td> de cette colonne
        document.querySelectorAll('td[data-col="' + col + '"]').forEach(function(td) {
            if (visible) td.classList.remove('col-hidden');
            else td.classList.add('col-hidden');
        });
    }

    // ── Cache des colonnes optionnelles détectées par le backend ──
    var _colonnesDisponiblesCache = null;

    // Mapping clé logique → éléments DOM associés (filtres + toggle checkboxes)
    var _COL_OPT_ELEMENTS = {
        sm_weight:  { filtre: 'push_poids_min',       toggle: 'poids' },
        sm_rating:  { filtre: 'push_note_min',        toggle: 'note' },
        play_count: { filtre: 'push_play_count_mode',  toggle: 'play' },
        date_played:{ filtre: 'push_pas_diffuse_jours',toggle: null }  // pas de colonne dédiée, filtre seulement
    };

    function _adapterColonnesDisponibles(colonnes) {
        if (!colonnes || typeof colonnes !== 'object') return;
        _colonnesDisponiblesCache = colonnes;

        // Mapping clé logique → options de tri
        var triOptions = {
            sm_weight:  { desc: 'opt_tri_poids_desc',  asc: 'opt_tri_poids_asc' },
            sm_rating:  { desc: 'opt_tri_note_desc',   asc: 'opt_tri_note_asc' },
            play_count: { desc: 'opt_tri_play_desc',   asc: 'opt_tri_play_asc' }
        };

        for (var cle in _COL_OPT_ELEMENTS) {
            var disponible = !!colonnes[cle];
            var elems = _COL_OPT_ELEMENTS[cle];
            var realName = colonnes[cle] || '';

            // Masquer/afficher le filtre associé
            if (elems.filtre) {
                var filtreEl = document.getElementById(elems.filtre);
                if (filtreEl) {
                    var wrapper = filtreEl.closest('.col-6, .col-md-6, .col-auto, div');
                    if (wrapper) wrapper.style.display = disponible ? '' : 'none';
                }
            }

            // Désactiver/activer la checkbox du toggle ⚙
            if (elems.toggle) {
                var cb = document.querySelector('.push-col-toggle[data-col="' + elems.toggle + '"]');
                if (cb) {
                    cb.disabled = !disponible;
                    cb.closest('li').style.display = disponible ? '' : 'none';
                    if (!disponible) {
                        cb.checked = false;
                        _toggleColElements(elems.toggle, false);
                    }
                }
            }

            // Activer/masquer les options de tri
            if (triOptions[cle] && disponible) {
                var descOpt = document.getElementById(triOptions[cle].desc);
                var ascOpt = document.getElementById(triOptions[cle].asc);
                if (descOpt) { descOpt.disabled = false; descOpt.value = 's.' + realName + ' DESC'; }
                if (ascOpt)  { ascOpt.disabled = false;  ascOpt.value  = 's.' + realName + ' ASC'; }
            }
        }
    }

    function initColToggle() {
        document.querySelectorAll('.push-col-toggle').forEach(function(cb) {
            cb.addEventListener('change', function() {
                var col = this.dataset.col;
                _toggleColElements(col, this.checked);
                // Sauvegarder dans le buffer actif
                saveColonneStateToBuffer(getActiveBuffer());
            });
        });
    }

    function saveBufferToDOM(buffer) {
        if (!buffer) return;
        saveColonneStateToBuffer(buffer);
        var _pbb = document.getElementById('push_preview_body');
        var _ps = document.getElementById('push_preview_stats');
        var _tp = document.getElementById('terminal_push_output');
        var _tpl = document.getElementById('terminal_playlist_output');
        var _psa = document.getElementById('push_select_all');
        var _psab = document.getElementById('push_select_all_bottom');
        var _mw = document.getElementById('push_missing_wrapper');
        var _mc = document.getElementById('push_missing_count');
        var _ml = document.getElementById('push_missing_list');
        var _lw = document.getElementById('push_log_wrapper');
        var _plw = document.getElementById('playlist_log_wrapper');
        var _pw = document.getElementById('push_preview_wrapper');

        buffer.previewHTML = _pbb ? _pbb.innerHTML : '';
        buffer.statsText = _ps ? _ps.textContent : '';
        buffer.pushLogText = _tp ? _tp.textContent : '';
        buffer.playlistLogText = _tpl ? _tpl.textContent : '';
        // Hotfix 2026.11.21-B2 — persistance des titres de cartes harmonisés
        // et des en-têtes contextuels (cohérence titre ⇄ journal au retour sur l'onglet)
        var _plbl = document.getElementById('push_log_label');
        var _pllb = document.getElementById('playlist_log_label');
        buffer.pushLogLabelText = _plbl ? _plbl.textContent : '';
        buffer.playlistLogLabelText = _pllb ? _pllb.textContent : '';
        buffer.pushLogHeaderText = (typeof _pushLogHeader === 'string') ? _pushLogHeader : '';
        buffer.playlistLogHeaderText = (typeof _playlistLogHeader === 'string') ? _playlistLogHeader : '';
        buffer.selectedFiles = getCurrentSelectedFilesFromCheckboxes();
        if (_psa) buffer._selectAllChecked = _psa.checked;
        if (_psab) buffer._selectAllBottomChecked = _psab.checked;
        if (_mw) buffer._missingWrapperDisplay = _mw.style.display;
        if (_mc) buffer.missingCountText = _mc.textContent;
        if (_ml) buffer.missingHTML = _ml.innerHTML;
        if (_lw) buffer._logWrapperDisplay = _lw.style.display;
        if (_plw) buffer._playlistLogWrapperDisplay = _plw.style.display;
        if (_pw) buffer._previewWrapperDisplay = _pw.style.display;

        // Sauvegarder l'etat du push en cours et pauser les intervals
        buffer.pushTaskId = currentPushTaskId;
        buffer.intervalPush = intervalPush;
        if (intervalPush) { clearInterval(intervalPush); intervalPush = null; }
        buffer.intervalPlaylist = intervalPlaylist;
        if (intervalPlaylist) { clearInterval(intervalPlaylist); intervalPlaylist = null; }
    }

    function restoreBufferFromDOM(buffer) {
        if (!buffer) return;
        var _pbb = document.getElementById('push_preview_body');
        var _ps = document.getElementById('push_preview_stats');
        var _tp = document.getElementById('terminal_push_output');
        var _tpl = document.getElementById('terminal_playlist_output');
        var _psa = document.getElementById('push_select_all');
        var _psab = document.getElementById('push_select_all_bottom');
        var _mw = document.getElementById('push_missing_wrapper');
        var _mc = document.getElementById('push_missing_count');
        var _ml = document.getElementById('push_missing_list');
        var _lw = document.getElementById('push_log_wrapper');
        var _plw = document.getElementById('playlist_log_wrapper');
        var _pw = document.getElementById('push_preview_wrapper');

        if (_pbb) _pbb.innerHTML = buffer.previewHTML || '';
        if (_ps) _ps.textContent = buffer.statsText || '';
        if (_tp) _tp.textContent = buffer.pushLogText || '';
        if (_tpl) _tpl.textContent = buffer.playlistLogText || '';
        // Hotfix 2026.11.21-B2 — restaurer les titres de cartes harmonisés
        var _plbl = document.getElementById('push_log_label');
        var _pllb = document.getElementById('playlist_log_label');
        if (_plbl) _plbl.textContent = buffer.pushLogLabelText || _journalLabelDefault;
        if (_pllb) _pllb.textContent = buffer.playlistLogLabelText || _journalLabelDefault;
        if (typeof buffer.pushLogHeaderText === 'string') _pushLogHeader = buffer.pushLogHeaderText;
        if (typeof buffer.playlistLogHeaderText === 'string') _playlistLogHeader = buffer.playlistLogHeaderText;
        if (_psa) _psa.checked = !!buffer._selectAllChecked;
        if (_psab) _psab.checked = !!buffer._selectAllBottomChecked;
        if (_mc) _mc.textContent = buffer.missingCountText || '';
        if (_ml) _ml.innerHTML = buffer.missingHTML || '';
        if (_mw) _mw.style.display = buffer._missingWrapperDisplay || 'none';
        if (_lw) _lw.style.display = buffer._logWrapperDisplay || 'none';
        if (_plw) _plw.style.display = buffer._playlistLogWrapperDisplay || 'none';
        if (_pw) _pw.style.display = buffer._previewWrapperDisplay || 'none';

        // Restaurer l'etat des colonnes visibles
        restoreColonneStateFromBuffer(buffer);

        // Re-attacher les evenements sur les checkboxes restaurees
        rebindPushCheckboxes();
        updatePushCount();

        // Restaurer l'etat du push en cours et reprendre les intervals
        currentPushTaskId = buffer.pushTaskId;
        currentPlaylistTaskId = null;  // sera restaure via playlistTaskIds si besoin
        pendingPlaylistTaskIds = buffer.playlistTaskIds ? buffer.playlistTaskIds.slice() : [];
        playlistAccumulatedLog = buffer.playlistAccumLog || '';

        if (buffer.isPushing && buffer.pushTaskId) {
            intervalPush = setInterval(fetchLogPush, 500);
        }
        if (buffer.isPlaylistPending && buffer.playlistTaskIds && buffer.playlistTaskIds.length > 0) {
            currentPlaylistTaskId = pendingPlaylistTaskIds.length > 0 ? pendingPlaylistTaskIds.shift() : null;
            intervalPlaylist = setInterval(fetchLogPlaylist, 500);
            surveillerFinPlaylist();
        }
    }

    function getCurrentSelectedFilesFromCheckboxes() {
        var files = [];
        document.querySelectorAll('.push-checkbox:not(:disabled):checked').forEach(function(cb) {
            files.push({
                path: cb.dataset.path,
                artist: cb.dataset.artist,
                title: cb.dataset.title,
                inAzura: cb.dataset.inAzura === 'true'
            });
        });
        return files;
    }

    function rebindPushCheckboxes() {
        // Les listeners sur .push-checkbox sont attaches via un delegue sur document (deja existant)
        // Pas besoin de re-attacher individuellement.
    }

    function updateBufferBadge(key) {
        var bar = document.getElementById('push_buffer_bar');
        var badge = document.getElementById('push_buffer_badge');
        if (!bar || !badge) return;
        if (!key) {
            bar.style.display = 'none';
            return;
        }
        var labels = {
            assiste: 'Assiste', sql: 'SQL', m3u: 'M3U',
            sheets: 'Google Sheet', shazam: 'Shazam', animateurs: 'Animateurs'
        };
        badge.textContent = labels[key] || key;
        bar.style.display = 'flex';
    }

    // ── Compatibilite window.* avec le monolithe ──
    // window.pushSelectedFiles est un getter/setter qui delegue au buffer actif
    Object.defineProperty(window, 'pushSelectedFiles', {
        get: function() { var b = getActiveBuffer(); return b ? b.selectedFiles : []; },
        set: function(v) { var b = getActiveBuffer(); if (b) b.selectedFiles = v; }
    });
    // window.pushPreviewPrefix reste une variable normale (utilisee par shazam-animateurs.js)
    window.pushPreviewPrefix = null;

    // ── Etat partage avec le monolithe (accessible via window) ──
    window.actionPlaylistsLoaded = false;
    window.pushPlaylistsLoaded = false;

// ── Synchronisation complète AzuraCast (Maintenance) ──
document.getElementById('btn_sync_azura_full').addEventListener('click', function() {
    let btn = this;
    let terminal = document.getElementById('terminal_sync_azura');
    let statusDiv = document.getElementById('sync_azura_status');
    btn.disabled = true;
    btn.innerHTML = '⏳ Envoi au worker...';
    terminal.textContent = 'Lancement de la synchronisation complète...\n';
    statusDiv.textContent = '';

    // Récupérer le choix de l'utilisateur pour les stations
    let stationChoice = document.getElementById('sync_azura_station_select').value;
    let station_ids;
    if (stationChoice === 'all') {
        // Laisser le backend résoudre "toutes les stations" (par défaut si aucun station_ids)
        station_ids = null;
    } else {
        station_ids = [parseInt(stationChoice)];
    }

    // Afficher le choix utilisateur dans le terminal
    let choixLabel = (stationChoice === 'all')
        ? 'TOUTES les stations configurées (résolution backend)'
        : 'Station ' + stationChoice + ' uniquement';
    terminal.textContent += '▸ Choix utilisateur : ' + choixLabel + '\n';
    terminal.textContent += '▸ Payload envoyé : ' + JSON.stringify(station_ids ? { station_ids: station_ids } : {}) + '\n';

    // Étape 1 : Sync badges IN_AZURACAST
    let payload1 = station_ids ? { station_ids: station_ids } : {};
    fetch('/api/sync_azura_status', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload1)
    })
        .then(function(r) { return r.json(); })
        .then(function(data) {
            // ── Diagnostic : afficher les stations configurées et résolues ──
            if (data.stations_configurees) {
                let noms = data.stations_configurees.map(function(s) {
                    return 'S' + s.id + ' (' + s.nom + ')';
                }).join(', ');
                terminal.textContent += '▸ Stations configurées côté Windows : ' + noms + '\n';
            }
            if (data.station_ids) {
                terminal.textContent += '▸ Stations résolues pour la sync : [' + data.station_ids.join(', ') + ']\n';
            }
            if (data.warning) {
                terminal.textContent += data.warning + '\n';
                console.warn('[Sync AzuraCast]', data.warning);
            }

            if (data.status === 'ok' && data.task_id) {
                btn.innerHTML = '⏳ Sync badges en cours...';
                terminal.textContent += '── Étape 1/3 : Synchronisation des badges IN_AZURACAST ──\n';
                let syncInterval = setInterval(function() {
                    fetch('/lire_log_push?task_id=' + data.task_id)
                        .then(function(r2) { return r2.json(); })
                        .then(function(logData) {
                            if (logData.log) {
                                terminal.textContent = '── Étape 1/3 : Synchronisation des badges IN_AZURACAST ──\n' + logData.log;
                            }
                            if (logData.statut === 'termine') {
                                clearInterval(syncInterval);
                                terminal.textContent += '\n✅ Badges IN_AZURACAST synchronisés.\n';
                                statusDiv.textContent = '✅ Badges synchronisés';
                                lancerEtape2Playlists(btn, terminal, statusDiv, station_ids);
                            } else if (logData.statut === 'erreur') {
                                clearInterval(syncInterval);
                                terminal.textContent += '\n❌ Erreur lors de la sync des badges.\n';
                                statusDiv.textContent = '❌ Erreur badges';
                                lancerEtape2Playlists(btn, terminal, statusDiv, station_ids);
                            }
                        });
                }, 3000);
            } else if (data.status === 'ok') {
                terminal.textContent += 'Sync badges déjà en attente.\n';
                statusDiv.textContent = '⏳ Sync badges en attente';
                lancerEtape2Playlists(btn, terminal, statusDiv, station_ids);
            } else {
                terminal.textContent += '❌ Erreur : ' + (data.message || 'Inconnue') + '\n';
                btn.disabled = false;
                btn.innerHTML = '🔄 Sync complète AzuraCast';
            }
        })
        .catch(function(err) {
            terminal.textContent += '❌ Erreur réseau : ' + err + '\n';
            btn.disabled = false;
            btn.innerHTML = '🔄 Sync complète AzuraCast';
        });
});

function lancerEtape2Playlists(btn, terminal, statusDiv, station_ids) {
    // Étape 2 : Sync cache playlists
    terminal.textContent += '\n── Étape 2/3 : Synchronisation des playlists ──\n';
    btn.innerHTML = '⏳ Sync playlists...';
    let payload2 = station_ids ? { station_ids: station_ids } : {};
    fetch('/api/azuracast/sync_cache', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload2)
    })
        .then(function(r) { return r.json(); })
        .then(function(data) {
            if (data.status === 'ok' && data.task_id) {
                let tentatives = 0;
                let pollInterval = setInterval(function() {
                    tentatives++;
                    fetch('/lire_log_copie?task_id=' + data.task_id)
                        .then(function(r2) { return r2.json(); })
                        .then(function(taskData) {
                            if (taskData.statut === 'termine' || taskData.statut === 'erreur' || tentatives >= 30) {
                                clearInterval(pollInterval);
                                terminal.textContent += '✅ Playlists synchronisées.\n';
                                statusDiv.textContent = '✅ Badges + Playlists OK';
                                lancerEtape3Dossiers(btn, terminal, statusDiv, station_ids);
                            }
                        })
                        .catch(function() {
                            if (tentatives >= 30) {
                                clearInterval(pollInterval);
                                lancerEtape3Dossiers(btn, terminal, statusDiv, station_ids);
                            }
                        });
                }, 2000);
            } else {
                terminal.textContent += '⚠ Erreur sync playlists, passage à l\'étape suivante.\n';
                lancerEtape3Dossiers(btn, terminal, statusDiv, station_ids);
            }
        })
        .catch(function() {
            terminal.textContent += '⚠ Erreur réseau playlists, passage à l\'étape suivante.\n';
            lancerEtape3Dossiers(btn, terminal, statusDiv, station_ids);
        });
}

function lancerEtape3Dossiers(btn, terminal, statusDiv, station_ids) {
    // Étape 3 : Rechargement des dossiers + playlists dans l'interface
    terminal.textContent += '\n── Étape 3/3 : Rafraîchissement de l\'interface ──\n';
    btn.innerHTML = '⏳ Rafraîchissement...';
    loadActionFolders();
    window.actionPlaylistsLoaded = false;
    loadActionPlaylists();
    window.pushPlaylistsLoaded = false;
    loadPushPlaylists();
    if (typeof chargerPlaylistsCache === 'function') chargerPlaylistsCache();
    // Rafraîchir l'Explorateur
    if (rechercheEnCours) {
        document.getElementById('btn_search').click();
    } else {
        window.refreshExplorateur();
    }
    terminal.textContent += '✅ Dossiers, playlists et badges mis à jour dans l\'interface.\n\n';
    terminal.textContent += '═══════════════════════════════════\n';
    terminal.textContent += '  SYNCHRONISATION COMPLÈTE TERMINÉE\n';
    terminal.textContent += '═══════════════════════════════════\n';
    statusDiv.textContent = '✅ Synchronisation complète terminée';
    btn.disabled = false;
    btn.innerHTML = '🔄 Sync complète AzuraCast';
    // Rafraîchir aussi le diagnostic (au cas où config.json a été corrigé)
    if (typeof loadSyncAzuraDiagnostic === 'function') loadSyncAzuraDiagnostic();
}

// ════════════════════════════════════
// EXPLORATEUR : Panneau d'action AzuraCast
// ════════════════════════════════════
let actionTrack = null;
let actionLogInterval = null;

// Ouvrir le panneau d'action au clic sur un bouton d'action
// (split-button option A : .action-btn-main = action directe, .action-btn-more = panneau complet)
document.addEventListener('click', function(e) {
    let btn = e.target.closest('.action-btn');
    if (!btn) return;
    let isMore = btn.classList.contains('action-btn-more');
    actionTrack = {
        ID: btn.dataset.id,
        artist: btn.dataset.artist,
        title: btn.dataset.title,
        path: btn.dataset.path,
        inAzura: btn.dataset.inAzura === 'true'
    };
    document.getElementById('action_track_label').textContent = actionTrack.artist + ' — ' + actionTrack.title;
    if (actionTrack.inAzura) {
        document.getElementById('action_track_badge').innerHTML = AzuraFlags.getBadgeHTML(actionTrack.comments || 'AZURA_PUSHED_S6_S7');
    } else {
        document.getElementById('action_track_badge').textContent = '(pas encore dans AzuraCast)';
    }
    // Onglet auto-sélectionné : seulement sur le bouton principal (data-action-tab),
    // pas sur le chevron ▾ qui ouvre le panneau sans changer d'onglet.
    // Valeurs : 'copier' (titre pas encore dans AzuraCast) | 'ajouter' (déjà dans AzuraCast).
    let targetPanel = btn.dataset.actionTab;
    if (!isMore && targetPanel && typeof showActionPanel === 'function') {
        showActionPanel(targetPanel);
    }
    document.getElementById('explorer_action_panel').style.display = 'block';
    document.getElementById('explorer_action_panel').scrollIntoView({ behavior: 'smooth', block: 'nearest' });
    // Charger les dossiers et playlists si pas encore fait
    loadActionFolders();
    loadActionPlaylists();
});

// Fermer le panneau
document.getElementById('btn_close_action_panel').addEventListener('click', function() {
    document.getElementById('explorer_action_panel').style.display = 'none';
});

// ═══════════════════════════════════════════════════════════════════
// PHASE 1 — Retrait d'un titre d'une playlist AzuraCast
// ═══════════════════════════════════════════════════════════════════

/**
 * Retire le titre courant (actionTrack) d'une playlist AzuraCast sélectionnée.
 * Affiche un dropdown des playlists du titre (récupérées via API async),
 * au lieu d'un prompt texte manuel.
 *
 * Le worker traitera la tâche en arrière-plan et mettra à jour le flag
 * AZURA_*_S* dans RadioDJ (→ AZURA_RETIRED_S* si plus aucune playlist,
 *  → AZURA_ACTIVE_S* sinon).
 */
function retirerTitrePlaylistAzura() {
    if (!actionTrack || !actionTrack.inAzura) {
        alert('Ce titre n\'est pas dans AzuraCast, impossible de le retirer d\'une playlist.');
        return;
    }

    var stationId = getActionStationId();
    if (!stationValideOuMessage(stationId, '➖ Retirer de la playlist', 'terminal_action_output')) return; // Hotfix 2026.11.21-C
    var songId = actionTrack.ID;

    // Afficher le chargement dans la zone dropdown (pas le terminal)
    var dropdownArea = document.getElementById('retire_playlist_area');
    if (dropdownArea) {
        dropdownArea.innerHTML = '<div class="alert alert-info py-2 small">' +
            '⏳ Récupération des playlists AzuraCast...<br>' +
            'Titre : ' + (actionTrack.artist || '?') + ' - ' + (actionTrack.title || '?') + '<br>' +
            'Station : ' + stationId + ' · Song ID : ' + songId + '</div>';
    }

    // Appel API pour récupérer les playlists du média (async via worker)
    fetch('/api/azura/media/' + encodeURIComponent(songId) + '/playlists?station_id=' + encodeURIComponent(stationId), {
        method: 'GET'
    })
    .then(function(res) { return res.json(); })
    .then(function(data) {
        if (data.status === 'pending' && data.task_id) {
            // Poll du résultat (pattern identique à surveillerActionLog)
            pollMediaPlaylists(data.task_id, songId, stationId);
        } else {
            alert('Erreur : ' + (data.message || 'réponse inattendue'));
        }
    })
    .catch(function(err) {
        alert('Erreur réseau : ' + err.message);
    });
}

/**
 * Poll le résultat de la tâche GET_MEDIA_PLAYLISTS.
 * Quand le worker a terminé, le résultat JSON est dans log_resultat
 * avec le marqueur __RESULT__.
 */
function pollMediaPlaylists(taskId, songId, stationId, areaId, onResult) {
    // Lot 21.2 — areaId/onResult paramétrables (défauts : zone du retrait +
    // showPlaylistDropdown) pour réutiliser ce flux GET/poll dans le
    // déplacement inter-playlists (R2). Les appels existants sont inchangés.
    areaId = areaId || 'retire_playlist_area';
    onResult = onResult || showPlaylistDropdown;
    var attempts = 0;
    var maxAttempts = 60;  // 60 tentatives × 2 sec = 120 sec max
    var dropdownArea = document.getElementById(areaId);

    function poll() {
        fetch('/lire_log_push?task_id=' + encodeURIComponent(taskId))
        .then(function(res) { return res.json(); })
        .then(function(data) {
            attempts++;

            // Le résultat JSON est dans data.log (pas data.log_resultat)
            if (data.log && data.log.indexOf('__RESULT__') !== -1) {
                var startIdx = data.log.indexOf('__RESULT__') + 9;
                var jsonStart = data.log.indexOf('{', startIdx);
                var jsonEnd = data.log.lastIndexOf('}');
                if (jsonStart >= 0 && jsonEnd > jsonStart) {
                    var jsonStr = data.log.substring(jsonStart, jsonEnd + 1);
                    var result;
                    try {
                        result = JSON.parse(jsonStr);
                    } catch (e) {
                        if (dropdownArea) {
                            dropdownArea.innerHTML = '<div class="alert alert-danger py-2 small">Erreur parsing : ' + e.message + '</div>';
                        }
                        return;
                    }
                    onResult(result, songId, stationId, taskId);
                    return;
                }
            }

            if (data.statut === 'erreur') {
                if (dropdownArea) {
                    dropdownArea.innerHTML = '<div class="alert alert-danger py-2 small">' +
                        '❌ Erreur lors de la récupération des playlists.<br><br>' +
                        '<pre class="small mb-0">' + (data.log || '(vide)') + '</pre></div>';
                }
                return;
            }

            // Continuer à poller
            if (attempts < maxAttempts) {
                if (dropdownArea) {
                    dropdownArea.innerHTML = '<div class="alert alert-info py-2 small">' +
                        '⏳ Récupération des playlists... (' + attempts + '/' + maxAttempts + ')</div>';
                }
                setTimeout(poll, 2000);
            } else {
                if (dropdownArea) {
                    dropdownArea.innerHTML = '<div class="alert alert-warning py-2 small">' +
                        '❌ Timeout : le worker n\'a pas répondu à temps.</div>';
                }
            }
        })
        .catch(function(err) {
            if (attempts < maxAttempts) {
                setTimeout(poll, 2000);
            }
        });
    }

    poll();
}

/**
 * Affiche le dropdown des playlists et gère le retrait.
 */
function showPlaylistDropdown(result, songId, stationId, fetchTaskId) {
    var playlists = result.playlists || [];
    var mediaId = result.media_id;
    
    // Injecter le dropdown dans la zone dédiée (pas dans le terminal)
    var dropdownArea = document.getElementById('retire_playlist_area');
    var terminal = document.getElementById('terminal_action_output');

    if (playlists.length === 0) {
        if (dropdownArea) {
            dropdownArea.innerHTML = '<div class="alert alert-secondary py-2 small">' +
                'ℹ️ Ce titre n\'est dans aucune playlist AzuraCast.<br>' +
                'Aucun retrait possible.</div>';
        }
        return;
    }

    // Construire le HTML du dropdown dans la zone dédiée
    var html = '<div class="card card-body p-2 mb-2">';
    html += '<label class="form-label small fw-bold mb-1">Sélectionnez la playlist à retirer :</label>';
    html += '<select class="form-select form-select-sm mb-2" id="retire_playlist_select">';
    html += '<option value="">— Choisir une playlist —</option>';
    playlists.forEach(function(p) {
        var typeStr = p.is_folder_based ? ' (⚠️ folder-based)' : '';
        var name = p.name || ('Playlist ' + p.id);
        html += '<option value="' + p.id + '">' + name + ' (ID ' + p.id + ')' + typeStr + '</option>';
    });
    html += '</select>';
    html += '<div class="form-text small mb-2">';
    html += '⚠️ = playlist folder-based (le retrait peut être ignoré par AzuraCast).';
    html += '</div>';
    html += '<button class="btn btn-warning btn-sm" id="btn_confirm_retire" disabled>';
    html += '➖ Retirer de cette playlist';
    html += '</button>';
    html += '</div>';

    if (dropdownArea) {
        dropdownArea.innerHTML = html;
    }

    // Hotfix 2026.11.21-B — journal contextuel : vidage des deux zones à chaque opération
    viderJournaux('');

    // Activer le bouton quand une playlist est sélectionnée
    var select = document.getElementById('retire_playlist_select');
    var btn = document.getElementById('btn_confirm_retire');
    if (select && btn) {
        select.addEventListener('change', function() {
            btn.disabled = (this.value === '');
        });

        btn.addEventListener('click', function() {
            var playlistId = parseInt(select.value);
            if (!playlistId) return;

            // Trouver la playlist sélectionnée pour info
            var selectedPlaylist = playlists.find(function(p) { return p.id === playlistId; });
            var playlistName = selectedPlaylist ? selectedPlaylist.name : '?';

            if (!confirm(
                'Confirmer le retrait ?\n\n' +
                'Titre : ' + (actionTrack.artist || '?') + ' - ' + (actionTrack.title || '?') + '\n' +
                'Playlist : ' + playlistName + ' (ID ' + playlistId + ')\n' +
                'Station : ' + stationId + '\n\n' +
                'Le fichier ne sera PAS supprimé d\'AzuraCast.\n' +
                'Il sera simplement retiré de cette playlist.'
            )) return;

            // Appel API pour le retrait
            fetch('/api/azura/media/' + encodeURIComponent(mediaId || 0) +
                  '/playlists/' + encodeURIComponent(playlistId), {
                method: 'DELETE',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    station_id: stationId,
                    song_id_radiodj: songId
                })
            })
            .then(function(res) { return res.json(); })
            .then(function(data) {
                if (data.status === 'ok') {
                    // Afficher le statut dans la zone dropdown
                    if (dropdownArea) {
                        dropdownArea.innerHTML = '<div class="alert alert-success py-2 small">' +
                            '✅ Tâche de retrait créée (ID ' + data.task_id + ')<br>' +
                            'Média : ' + data.media_id + ' · Playlist : ' + data.playlist_id + ' · Station : ' + data.station_id + '<br>' +
                            '⏳ Le worker va traiter la tâche prochainement.</div>';
                    }
                    // Afficher les logs worker dans le terminal
                    if (terminal) {
                        terminal.textContent = '⏳ En attente du worker...';
                    }
                    // Poll du statut de la tâche (hotfix 2026.11.21-B : en-tête contextuel)
                    // Hotfix 2026.11.21-B2 — titre de carte harmonisé
                    journalLabel('action', 'Journal · ➖ Retirer de la playlist :');
                    if (typeof surveillerActionLog === 'function') {
                        surveillerActionLog(data.task_id, [], journalActionHeader('➖ Retirer PLS',
                            (selectedPlaylist ? selectedPlaylist.name : 'Playlist ' + playlistId) + ' (ID ' + playlistId + ') · Station ' + stationId));
                    }
                } else {
                    alert('Erreur : ' + (data.message || 'réponse inattendue'));
                }
            })
            .catch(function(err) {
                alert('Erreur réseau : ' + err.message);
            });
        });
    }
}

// Exposer la fonction globalement pour le onclick HTML
window.retirerTitrePlaylistAzura = retirerTitrePlaylistAzura;


// ════════════════════════════════════════════════════════════════════════
// PHASE 3 — Suppression définitive d'un titre d'AzuraCast
// ════════════════════════════════════════════════════════════════════════

/**
 * Phase 3 — Supprime définitivement un titre d'AzuraCast.
 * Demande confirmation, puis appelle l'API DELETE /api/azura/media/<song_id>/delete.
 */
function supprimerTitreAzuraCast() {
    if (!actionTrack || !actionTrack.inAzura) {
        alert('Ce titre n\'est pas dans AzuraCast, impossible de le supprimer.');
        return;
    }

    var stationId = getActionStationId();
    if (!stationValideOuMessage(stationId, '🗑️ Supprimer d\'AzuraCast', 'terminal_action_output')) return; // Hotfix 2026.11.21-C
    var songId = actionTrack.ID;

    // Hotfix 2026.11.21-B — journal contextuel : vidage à chaque opération
    // Hotfix 2026.11.21-B2 — titre de carte harmonisé
    viderJournaux('action');
    journalLabel('action', 'Journal · 🗑️ Supprimer d\'AzuraCast :');

    if (!confirm(
        '⚠️ SUPPRESSION DÉFINITIVE ⚠️\n\n' +
        'Titre : ' + (actionTrack.artist || '?') + ' - ' + (actionTrack.title || '?') + '\n' +
        'Station : ' + stationId + '\n' +
        'Song ID : ' + songId + '\n\n' +
        'Le fichier sera SUPPRIMÉ d\'AzuraCast :\n' +
        '• Fichier physique supprimé\n' +
        '• Entrée DB supprimée\n' +
        '• Associations playlists supprimées\n\n' +
        'RadioDJ n\'est PAS affecté — le fichier source reste intact.\n' +
        'Le flag passera à AZURA_REMOVED_S' + stationId + '.\n\n' +
        'Cette action est IRRÉVERSIBLE côté AzuraCast.\n\n' +
        'Confirmer la suppression ?'
    )) return;

    var resultArea = document.getElementById('supprimer_result_area');
    if (resultArea) {
        resultArea.innerHTML = '<div class="alert alert-info py-2 small">⏳ Suppression en cours...</div>';
    }

    fetch('/api/azura/media/' + encodeURIComponent(songId) + '/delete', {
        method: 'DELETE',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ station_id: stationId })
    })
    .then(function(res) { return res.json(); })
    .then(function(data) {
        if (data.status === 'ok') {
            if (resultArea) {
                resultArea.innerHTML = '<div class="alert alert-success py-2 small">' +
                    '✅ Tâche de suppression créée (ID ' + data.task_id + ')<br>' +
                    'Station : ' + data.station_id + '<br>' +
                    '⏳ Le worker va traiter la suppression...</div>';
            }
            // Surveiller le journal d'action (hotfix 2026.11.21-B : en-tête contextuel)
            if (typeof surveillerActionLog === 'function') {
                surveillerActionLog(data.task_id, [], journalActionHeader('🗑️ Supprimer d\'AzuraCast',
                    actionTrack.artist + ' — ' + actionTrack.title + ' · Station ' + stationId));
            }
        } else {
            if (resultArea) {
                resultArea.innerHTML = '<div class="alert alert-danger py-2 small">❌ Erreur : ' + (data.message || 'réponse inattendue') + '</div>';
            }
        }
    })
    .catch(function(err) {
        if (resultArea) {
            resultArea.innerHTML = '<div class="alert alert-danger py-2 small">❌ Erreur réseau : ' + err.message + '</div>';
        }
    });
}

window.supprimerTitreAzuraCast = supprimerTitreAzuraCast;


// ════════════════════════════════════════════════════════════════════════
// LOT 21.2 — Opérations "retour" complémentaires (R2 move / R4 empty / R5 rename)
// Pattern journal : viderJournaux + journalLabel + surveillerActionLog (21-B).
// RadioDJ = référence ultime : aucune de ces actions ne touche RadioDJ.
// ════════════════════════════════════════════════════════════════════════

/**
 * Charge la liste des playlists de la station (cache SQL) dans le select
 * passé en argument (panneau « Vider PLS » et cible du « Déplacer »).
 */
function chargerPlaylistsStationAzura(targetSelectId) {
    var stationId = getActionStationId();
    if (!stationValideOuMessage(stationId, 'Chargement des playlists', 'terminal_action_output')) return;
    var el = document.getElementById(targetSelectId);
    if (!el) return;
    el.innerHTML = '<option value="">⏳ Chargement…</option>';
    fetch('/api/azuracast/playlists?station_id=' + encodeURIComponent(stationId), { method: 'GET' })
    .then(function(res) { return res.json(); })
    .then(function(data) {
        var list = Array.isArray(data) ? data : (data.playlists || []);
        if (!list.length) {
            el.innerHTML = '<option value="">(aucune playlist connue en cache — lancez un SYNC_PLAYLISTS_CACHE)</option>';
            return;
        }
        var html = '<option value="">— Choisir une playlist —</option>';
        list.forEach(function(p) {
            var pid = p.id || p.playlist_id;
            var name = p.name || p.nom || ('Playlist ' + pid);
            html += '<option value="' + pid + '">' + name + ' (ID ' + pid + ')</option>';
        });
        el.innerHTML = html;
    })
    .catch(function(err) {
        el.innerHTML = '<option value="">Erreur de chargement</option>';
        alert('Erreur réseau : ' + err.message);
    });
}
window.chargerPlaylistsStationAzura = chargerPlaylistsStationAzura;

/**
 * Lot 21.2 (R2) — Déplace le titre d'une playlist à une autre.
 * 1. Récupère les playlists ACTUELLES du média (même flux GET/poll que le retrait)
 * 2. Propose source (playlists du titre) + cible (playlists de la station)
 */
function deplacerTitrePlaylistAzura() {
    if (!actionTrack || !actionTrack.inAzura) {
        alert('Ce titre n\'est pas dans AzuraCast, impossible de le déplacer.');
        return;
    }
    var stationId = getActionStationId();
    if (!stationValideOuMessage(stationId, '↔ Déplacer entre playlists', 'terminal_action_output')) return;
    var songId = actionTrack.ID;
    var area = document.getElementById('deplacer_area');
    if (area) {
        area.innerHTML = '<div class="alert alert-info py-2 small">' +
            '⏳ Récupération des playlists AzuraCast...<br>' +
            'Titre : ' + (actionTrack.artist || '?') + ' - ' + (actionTrack.title || '?') + '<br>' +
            'Station : ' + stationId + ' · Song ID : ' + songId + '</div>';
    }
    fetch('/api/azura/media/' + encodeURIComponent(songId) + '/playlists?station_id=' + encodeURIComponent(stationId), { method: 'GET' })
    .then(function(res) { return res.json(); })
    .then(function(data) {
        if (data.status === 'pending' && data.task_id) {
            pollMediaPlaylists(data.task_id, songId, stationId, 'deplacer_area', renderMoveArea);
        } else if (area) {
            area.innerHTML = '<div class="alert alert-danger py-2 small">❌ Erreur : ' + (data.message || 'réponse inattendue') + '</div>';
        }
    })
    .catch(function(err) { alert('Erreur réseau : ' + err.message); });
}

/**
 * Lot 21.2 (R2) — Rendu de la zone de déplacement (source + cible + confirmation).
 */
function renderMoveArea(result, songId, stationId, fetchTaskId) {
    var playlists = result.playlists || [];
    var mediaId = result.media_id;
    var area = document.getElementById('deplacer_area');
    if (!area) return;
    if (!playlists.length) {
        area.innerHTML = '<div class="alert alert-secondary py-2 small">ℹ️ Ce titre n\'est dans aucune playlist AzuraCast — rien à déplacer.</div>';
        return;
    }
    var html = '<div class="card card-body p-2 mb-2">';
    html += '<label class="form-label small fw-bold mb-1">Playlist source (actuelle du titre) :</label>';
    html += '<select class="form-select form-select-sm mb-2" id="move_source_select">';
    html += '<option value="">— Choisir la playlist source —</option>';
    playlists.forEach(function(p) {
        var typeStr = p.is_folder_based ? ' (⚠️ folder-based)' : '';
        var name = p.name || ('Playlist ' + p.id);
        html += '<option value="' + p.id + '">' + name + ' (ID ' + p.id + ')' + typeStr + '</option>';
    });
    html += '</select>';
    html += '<label class="form-label small fw-bold mb-1">Playlist cible :</label>';
    html += '<div class="d-flex gap-2 mb-2">';
    html += '<select class="form-select form-select-sm" id="move_target_select"><option value="">⏳ Chargement…</option></select>';
    html += '<button type="button" class="btn btn-outline-secondary btn-sm text-nowrap" onclick="chargerPlaylistsStationAzura(\'move_target_select\')">⟳</button>';
    html += '</div>';
    html += '<button class="btn btn-info btn-sm" id="btn_confirm_move" disabled>↔ Déplacer vers cette playlist</button>';
    html += '</div>';
    area.innerHTML = html;
    chargerPlaylistsStationAzura('move_target_select');

    // Hotfix 2026.11.21-B — journal contextuel : vidage des zones à chaque opération
    viderJournaux('');

    var srcSel = document.getElementById('move_source_select');
    var tgtSel = document.getElementById('move_target_select');
    var btn = document.getElementById('btn_confirm_move');
    if (!srcSel || !tgtSel || !btn) return;
    function majBouton() {
        btn.disabled = !(srcSel.value && tgtSel.value && (srcSel.value !== tgtSel.value));
    }
    srcSel.addEventListener('change', majBouton);
    tgtSel.addEventListener('change', majBouton);
    btn.addEventListener('click', function() {
        var fromId = parseInt(srcSel.value);
        var toId = parseInt(tgtSel.value);
        if (!fromId || !toId || fromId === toId) return;
        var fromName = ((playlists.find(function(p) { return p.id === fromId; })) || {}).name || ('Playlist ' + fromId);
        var toName = (tgtSel.options[tgtSel.selectedIndex] || {}).text || ('Playlist ' + toId);
        if (!confirm(
            'Confirmer le déplacement ?\n\n' +
            'Titre : ' + (actionTrack.artist || '?') + ' - ' + (actionTrack.title || '?') + '\n' +
            'Source : ' + fromName + ' (ID ' + fromId + ')\n' +
            'Cible : ' + toName + '\n' +
            'Station : ' + stationId + '\n\n' +
            'Le fichier n\'est ni supprimé ni dupliqué.\n' +
            'RadioDJ n\'est pas affecté.'
        )) return;
        fetch('/api/azura/media/' + encodeURIComponent(songId) + '/playlists/move', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                station_id: stationId,
                from_playlist_id: fromId,
                to_playlist_id: toId,
                media_id: mediaId
            })
        })
        .then(function(res) { return res.json(); })
        .then(function(data) {
            if (data.status === 'ok') {
                area.innerHTML = '<div class="alert alert-success py-2 small">' +
                    '✅ Tâche de déplacement créée (ID ' + data.task_id + ')<br>' +
                    '⏳ Le worker va traiter la tâche prochainement.</div>';
                journalLabel('action', 'Journal · ↔ Déplacer PLS :');
                if (typeof surveillerActionLog === 'function') {
                    surveillerActionLog(data.task_id, [], journalActionHeader('↔ Déplacer PLS',
                        fromName + ' → ' + toName + ' · Station ' + stationId));
                }
            } else {
                alert('Erreur : ' + (data.message || 'réponse inattendue'));
            }
        })
        .catch(function(err) { alert('Erreur réseau : ' + err.message); });
    });
}
window.deplacerTitrePlaylistAzura = deplacerTitrePlaylistAzura;

/**
 * Lot 21.2 (R4) — Vide une playlist AzuraCast (double confirmation).
 * Le worker enchaîne un resync des flags AZURA et demande la regen miroir.
 */
function viderPlaylistAzura() {
    var stationId = getActionStationId();
    if (!stationValideOuMessage(stationId, '🧹 Vider une playlist', 'terminal_action_output')) return;
    var sel = document.getElementById('vider_playlist_select');
    if (!sel || !sel.value) {
        alert('Choisissez d\'abord la playlist à vider (bouton ⟳ Recharger si la liste est vide).');
        return;
    }
    var playlistId = parseInt(sel.value);
    var playlistName = (sel.options[sel.selectedIndex] || {}).text || ('Playlist ' + playlistId);
    if (!confirm(
        '⚠️ VIDAGE DE PLAYLIST ⚠️\n\n' +
        'Playlist : ' + playlistName + '\n' +
        'Station : ' + stationId + '\n\n' +
        'TOUS les titres de cette playlist seront retirés de celle-ci :\n' +
        '• Les fichiers restent dans AzuraCast (aucune suppression)\n' +
        '• La playlist elle-même n\'est pas supprimée\n' +
        '• Les flags AZURA_* seront réalignés automatiquement (resync enchaîné)\n' +
        '• RadioDJ n\'est pas affecté\n\n' +
        'Confirmer le vidage ?'
    )) return;
    if (!confirm('Dernière confirmation : vider TOUT le contenu de « ' + playlistName + ' » ?')) return;
    var resultArea = document.getElementById('vider_result_area');
    if (resultArea) resultArea.innerHTML = '<div class="alert alert-info py-2 small">⏳ Vidage en cours...</div>';
    viderJournaux('action');
    fetch('/api/azura/playlist/' + encodeURIComponent(playlistId) + '/empty', {
        method: 'DELETE',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ station_id: stationId })
    })
    .then(function(res) { return res.json(); })
    .then(function(data) {
        if (data.status === 'ok') {
            if (resultArea) resultArea.innerHTML = '<div class="alert alert-success py-2 small">' +
                '✅ Tâche de vidage créée (ID ' + data.task_id + ')<br>' +
                'Un resync des flags AZURA est enchaîné automatiquement.</div>';
            journalLabel('action', 'Journal · 🧹 Vider PLS :');
            if (typeof surveillerActionLog === 'function') {
                surveillerActionLog(data.task_id, [], journalActionHeader('🧹 Vider PLS',
                    playlistName + ' · Station ' + stationId));
            }
        } else if (resultArea) {
            resultArea.innerHTML = '<div class="alert alert-danger py-2 small">❌ Erreur : ' + (data.message || 'réponse inattendue') + '</div>';
        }
    })
    .catch(function(err) {
        if (resultArea) resultArea.innerHTML = '<div class="alert alert-danger py-2 small">❌ Erreur réseau : ' + err.message + '</div>';
    });
}
window.viderPlaylistAzura = viderPlaylistAzura;

/**
 * Lot 21.2 (R5) — Renomme/déplace le fichier du titre dans l'arborescence AzuraCast.
 * Le worker résout le media_id, lit le chemin actuel si absent, met à jour
 * le cache de mapping et demande la regen miroir.
 */
function renommerFichierAzura() {
    if (!actionTrack || !actionTrack.inAzura) {
        alert('Ce titre n\'est pas dans AzuraCast, impossible de renommer le fichier.');
        return;
    }
    var stationId = getActionStationId();
    if (!stationValideOuMessage(stationId, '📁 Renommer fichier', 'terminal_action_output')) return;
    var songId = actionTrack.ID;
    var toPath = ((document.getElementById('renommer_chemin_cible') || {}).value || '').trim();
    if (!toPath) {
        alert('Indiquez le chemin cible complet (ex : CHRONIQUES/MERCREDI/titre.mp3).');
        return;
    }
    if (!confirm(
        'Confirmer le renommage/déplacement du fichier ?\n\n' +
        'Titre : ' + (actionTrack.artist || '?') + ' - ' + (actionTrack.title || '?') + '\n' +
        'Chemin cible : ' + toPath + '\n' +
        'Station : ' + stationId + '\n\n' +
        'Le fichier sera renommé/déplacé côté AzuraCast.\n' +
        'Le cache de mapping sera mis à jour.\n' +
        'RadioDJ n\'est pas affecté.'
    )) return;
    var resultArea = document.getElementById('renommer_result_area');
    if (resultArea) resultArea.innerHTML = '<div class="alert alert-info py-2 small">⏳ Renommage en cours...</div>';
    viderJournaux('action');
    fetch('/api/azura/media/' + encodeURIComponent(songId) + '/rename', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ station_id: stationId, to_path: toPath })
    })
    .then(function(res) { return res.json(); })
    .then(function(data) {
        if (data.status === 'ok') {
            if (resultArea) resultArea.innerHTML = '<div class="alert alert-success py-2 small">' +
                '✅ Tâche de renommage créée (ID ' + data.task_id + ')<br>' +
                '⏳ Le worker va traiter la tâche prochainement.</div>';
            journalLabel('action', 'Journal · 📁 Renommer fichier :');
            if (typeof surveillerActionLog === 'function') {
                surveillerActionLog(data.task_id, [], journalActionHeader('📁 Renommer fichier',
                    toPath + ' · Station ' + stationId));
            }
        } else if (resultArea) {
            resultArea.innerHTML = '<div class="alert alert-danger py-2 small">❌ Erreur : ' + (data.message || 'réponse inattendue') + '</div>';
        }
    })
    .catch(function(err) {
        if (resultArea) resultArea.innerHTML = '<div class="alert alert-danger py-2 small">❌ Erreur réseau : ' + err.message + '</div>';
    });
}
window.renommerFichierAzura = renommerFichierAzura;


// ════════════════════════════════════════════════════════════════════════
// LOT 2026.11.30-A — R2/R4/R5 contextuels au panneau Programmation
// (décision exploitant 30/11 : mêmes opérations que le panneau Explorateur,
//  appliquées à la sélection de la prévisualisation — la colonne statut
//  AzuraCast porte l'information « déjà dans AzuraCast » ; renommage limité
//  à 1 seul titre, décision explicite : multiple = risqué).
// Pattern Phase 17 (Supprimer) : collecte au clic, panneau peuplé par
// showPanel()/updatePushCount(), journal contextuel push.
// ════════════════════════════════════════════════════════════════════════

/**
 * Charge les playlists de la STATION PUSH (sticky_station_select) dans le
 * select passé en argument — variante push de chargerPlaylistsStationAzura
 * (qui reste branchée sur la station du panneau Explorateur, Hotfix 21-C).
 */
function chargerPlaylistsStationPush(targetSelectId) {
    var stationId = getPushStationId();
    if (!stationValideOuMessage(stationId, 'Chargement des playlists', 'terminal_push_output')) return;
    var el = document.getElementById(targetSelectId);
    if (!el) return;
    el.innerHTML = '<option value="">⏳ Chargement…</option>';
    fetch('/api/azuracast/playlists?station_id=' + encodeURIComponent(stationId), { method: 'GET' })
    .then(function(res) { return res.json(); })
    .then(function(data) {
        var list = Array.isArray(data) ? data : (data.playlists || []);
        if (!list.length) {
            el.innerHTML = '<option value="">(aucune playlist connue en cache — lancez un SYNC_PLAYLISTS_CACHE)</option>';
            return;
        }
        var html = '<option value="">— Choisir une playlist —</option>';
        list.forEach(function(p) {
            var pid = p.id || p.playlist_id;
            var name = p.name || p.nom || ('Playlist ' + pid);
            html += '<option value="' + pid + '">' + name + ' (ID ' + pid + ')</option>';
        });
        el.innerHTML = html;
        if (targetSelectId === 'push_move_source_select' || targetSelectId === 'push_move_target_select') {
            majBoutonMoveGo();
        }
    })
    .catch(function(err) {
        el.innerHTML = '<option value="">Erreur de chargement</option>';
        alert('Erreur réseau : ' + err.message);
    });
}
window.chargerPlaylistsStationPush = chargerPlaylistsStationPush;

/**
 * Collecte les titres cochés déjà dans AzuraCast (même convention que la
 * Phase 17 : .push-checkbox:checked[data-in-azura="true"]) → liste
 * [{id, artist, title, badge}].
 */
function collecterSelectionAzuraPush() {
    var out = [];
    document.querySelectorAll('.push-checkbox:checked[data-in-azura="true"]').forEach(function(cb) {
        var row = cb.closest('tr');
        var badgeTxt = '';
        if (row) {
            var badge = row.querySelector('td[data-col="azuracast"] span');
            if (badge) badgeTxt = badge.textContent.trim();
        }
        out.push({
            id: parseInt(cb.value),
            artist: cb.dataset.artist || '?',
            title: cb.dataset.title || '?',
            badge: badgeTxt
        });
    });
    return out;
}

/**
 * R2 batch — rafraîchit le récap de la sélection du panneau Déplacer.
 * rechargeSelects=true → recharge aussi les 2 selects (ouverture du panneau).
 */
function majPanelDeplacerPush(rechargeSelects) {
    var zone = document.getElementById('push_move_selection');
    if (zone) {
        var sel = collecterSelectionAzuraPush();
        if (!sel.length) {
            zone.innerHTML = '<span class="text-muted small">Aucun titre coché déjà présent dans AzuraCast — ' +
                'cochez des titres « ACTIF » dans la prévisualisation.</span>';
        } else {
            var lignes = [];
            sel.forEach(function(t) {
                lignes.push('<div class="small">🎵 ' + escapeHtml(t.artist) + ' — ' + escapeHtml(t.title) +
                            ' <span class="text-muted small">(' + escapeHtml(t.badge) + ')</span></div>');
            });
            zone.innerHTML = '<strong class="small">' + sel.length + ' titre(s) à déplacer :</strong>' + lignes.join('');
        }
    }
    if (rechargeSelects) {
        chargerPlaylistsStationPush('push_move_source_select');
        chargerPlaylistsStationPush('push_move_target_select');
    }
    majBoutonMoveGo();
}
window.majPanelDeplacerPush = majPanelDeplacerPush;

/**
 * R2 batch — n'active le bouton « ↔ Déplacer » que si au moins 1 titre coché
 * est dans AzuraCast ET source ≠ cible renseignées.
 */
function majBoutonMoveGo() {
    var btn = document.getElementById('btn_push_move_go');
    if (!btn) return;
    var src = document.getElementById('push_move_source_select');
    var tgt = document.getElementById('push_move_target_select');
    var nb = collecterSelectionAzuraPush().length;
    btn.disabled = !(nb > 0 && src && src.value && tgt && tgt.value && src.value !== tgt.value);
}
window.majBoutonMoveGo = majBoutonMoveGo;

/**
 * R2 batch — déplace les titres cochés de la playlist source vers la cible.
 * UNE seule tâche AZURA_MOVE_MEDIA_BATCH (pattern Phase 2 retrait batch) ;
 * les titres absents de la source sont ignorés par le worker ([INFO] + récap).
 */
function deplacerSelectionPlaylistAzura() {
    var sel = collecterSelectionAzuraPush();
    if (!sel.length) {
        alert('Aucun titre éligible : le déplacement ne s\'applique qu\'aux titres cochés déjà présents dans AzuraCast.');
        return;
    }
    var stationId = getPushStationId();
    if (!stationValideOuMessage(stationId, '↔ Déplacer PLS (sélection)', 'terminal_push_output')) return;
    var srcSel = document.getElementById('push_move_source_select');
    var tgtSel = document.getElementById('push_move_target_select');
    if (!srcSel || !srcSel.value || !tgtSel || !tgtSel.value) {
        alert('Choisissez la playlist source ET la playlist cible.');
        return;
    }
    var fromId = parseInt(srcSel.value);
    var toId = parseInt(tgtSel.value);
    if (fromId === toId) {
        alert('La playlist source et la playlist cible sont identiques.');
        return;
    }
    var fromName = (srcSel.options[srcSel.selectedIndex] || {}).text || ('Playlist ' + fromId);
    var toName = (tgtSel.options[tgtSel.selectedIndex] || {}).text || ('Playlist ' + toId);
    if (!confirm(
        'Confirmer le déplacement ?\n\n' +
        sel.length + ' titre(s) coché(s)\n' +
        'Source : ' + fromName + '\n' +
        'Cible : ' + toName + '\n' +
        'Station : ' + stationId + '\n\n' +
        'Les titres absents de la playlist source seront ignorés.\n' +
        'Le fichier n\'est ni supprimé ni dupliqué — RadioDJ n\'est pas affecté.'
    )) return;
    var resultArea = document.getElementById('push_move_result');
    if (resultArea) {
        resultArea.innerHTML = '<div class="alert alert-info py-2 small">⏳ Création de la tâche de déplacement batch (' +
                               sel.length + ' titre(s))...</div>';
    }
    fetch('/api/azura/batch/move_playlists', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
            song_ids: sel.map(function(t) { return t.id; }),
            from_playlist_id: fromId,
            to_playlist_id: toId,
            station_id: stationId
        })
    })
    .then(function(res) { return res.json(); })
    .then(function(data) {
        if (data.status === 'ok') {
            if (resultArea) {
                resultArea.innerHTML = '<div class="alert alert-success py-2 small">' +
                    '✅ Tâche de déplacement batch créée (ID ' + data.task_id + ') — ' +
                    data.count + ' titre(s), playlist ' + data.from_playlist_id +
                    ' → playlist ' + data.to_playlist_id + '.<br>' +
                    '⏳ Le worker va traiter les déplacements...</div>';
            }
            viderJournaux('push');
            journalLabel('push', 'Journal · ↔ Déplacer PLS (batch) :');
            var terminal = document.getElementById('terminal_push_output');
            var logWrapper = document.getElementById('push_log_wrapper');
            if (logWrapper) logWrapper.style.display = 'block';
            var header = journalActionHeader('↔ Déplacer PLS (batch)',
                sel.length + ' titre(s) · ' + fromName + ' → ' + toName + ' · Station ' + stationId);
            if (terminal) {
                terminal.textContent = header + '↔ Déplacement batch lancé (' + sel.length +
                    ' titre(s), station ' + stationId + ') — tâche ' + data.task_id + '\n' +
                    '⏳ Le worker traite les déplacements...';
            }
            surveillerPushLog(data.task_id, header);
        } else if (resultArea) {
            resultArea.innerHTML = '<div class="alert alert-danger py-2 small">❌ Erreur : ' +
                                   (data.message || 'réponse inattendue') + '</div>';
        }
    })
    .catch(function(err) {
        if (resultArea) {
            resultArea.innerHTML = '<div class="alert alert-danger py-2 small">❌ Erreur réseau : ' + err.message + '</div>';
        }
    });
}
window.deplacerSelectionPlaylistAzura = deplacerSelectionPlaylistAzura;

/**
 * R4 — vide une playlist depuis le panneau Programmation (double confirmation
 * par 2 confirm(), même contrat que le panneau Explorateur : route et tâche
 * identiques, journal contextuel push).
 */
function viderPlaylistAzuraPush() {
    var stationId = getPushStationId();
    if (!stationValideOuMessage(stationId, '🧹 Vider une playlist', 'terminal_push_output')) return;
    var sel = document.getElementById('push_vider_playlist_select');
    if (!sel || !sel.value) {
        alert('Choisissez d\'abord la playlist à vider (bouton ⟳ Recharger si la liste est vide).');
        return;
    }
    var playlistId = parseInt(sel.value);
    var playlistName = (sel.options[sel.selectedIndex] || {}).text || ('Playlist ' + playlistId);
    if (!confirm(
        '⚠️ VIDAGE DE PLAYLIST ⚠️\n\n' +
        'Playlist : ' + playlistName + '\n' +
        'Station : ' + stationId + '\n\n' +
        'TOUS les titres de cette playlist seront retirés de celle-ci :\n' +
        '• Les fichiers restent dans AzuraCast (aucune suppression)\n' +
        '• La playlist elle-même n\'est pas supprimée\n' +
        '• Les flags AZURA_* seront réalignés automatiquement (resync enchaîné)\n' +
        '• RadioDJ n\'est pas affecté\n\n' +
        'Confirmer le vidage ?'
    )) return;
    if (!confirm('Dernière confirmation : vider TOUT le contenu de « ' + playlistName + ' » ?')) return;
    var resultArea = document.getElementById('push_vider_result');
    if (resultArea) resultArea.innerHTML = '<div class="alert alert-info py-2 small">⏳ Vidage en cours...</div>';
    viderJournaux('push');
    fetch('/api/azura/playlist/' + encodeURIComponent(playlistId) + '/empty', {
        method: 'DELETE',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ station_id: stationId })
    })
    .then(function(res) { return res.json(); })
    .then(function(data) {
        if (data.status === 'ok') {
            if (resultArea) resultArea.innerHTML = '<div class="alert alert-success py-2 small">' +
                '✅ Tâche de vidage créée (ID ' + data.task_id + ')<br>' +
                'Un resync des flags AZURA est enchaîné automatiquement.</div>';
            journalLabel('push', 'Journal · 🧹 Vider PLS :');
            var terminal = document.getElementById('terminal_push_output');
            var logWrapper = document.getElementById('push_log_wrapper');
            if (logWrapper) logWrapper.style.display = 'block';
            var header = journalActionHeader('🧹 Vider PLS', playlistName + ' · Station ' + stationId);
            if (terminal) {
                terminal.textContent = header + '🧹 Vidage lancé — tâche ' + data.task_id +
                    '\n⏳ Le worker traite le vidage...';
            }
            surveillerPushLog(data.task_id, header);
        } else if (resultArea) {
            resultArea.innerHTML = '<div class="alert alert-danger py-2 small">❌ Erreur : ' +
                                   (data.message || 'réponse inattendue') + '</div>';
        }
    })
    .catch(function(err) {
        if (resultArea) {
            resultArea.innerHTML = '<div class="alert alert-danger py-2 small">❌ Erreur réseau : ' + err.message + '</div>';
        }
    });
}
window.viderPlaylistAzuraPush = viderPlaylistAzuraPush;

/**
 * R5 — rafraîchit le récap du panneau Renommer (exactement 1 titre coché
 * déjà dans AzuraCast ; décision exploitant 30/11 : multiple = interdit).
 */
function majPanelRenommerPush() {
    var zone = document.getElementById('push_renommer_selection');
    var btn = document.getElementById('btn_push_renommer_go');
    var sel = collecterSelectionAzuraPush();
    if (zone) {
        if (sel.length === 1) {
            zone.innerHTML = '<strong class="small">Titre sélectionné :</strong> <span class="small">🎵 ' +
                escapeHtml(sel[0].artist) + ' — ' + escapeHtml(sel[0].title) +
                ' <span class="text-muted small">(' + escapeHtml(sel[0].badge) + ')</span></span>';
        } else if (sel.length === 0) {
            zone.innerHTML = '<span class="text-muted small">Cochez exactement 1 titre déjà présent dans ' +
                'AzuraCast pour activer le renommage.</span>';
        } else {
            zone.innerHTML = '<span class="text-warning small">' + sel.length +
                ' titres cochés — le renommage n\'est autorisé qu\'avec 1 seul titre ' +
                '(risque d\'erreur massive).</span>';
        }
    }
    if (btn) btn.disabled = (sel.length !== 1);
}
window.majPanelRenommerPush = majPanelRenommerPush;

/**
 * R5 — renommage/déplacement du fichier du titre coché (exactement 1) depuis
 * le panneau Programmation. Même route et même tâche que le panneau
 * Explorateur (POST /api/azura/media/{song}/rename → AZURA_RENAME_MEDIA).
 */
function renommerFichierAzuraPush() {
    var sel = collecterSelectionAzuraPush();
    if (sel.length !== 1) {
        alert('Sélectionnez exactement 1 titre (déjà présent dans AzuraCast) pour renommer son fichier.');
        return;
    }
    var stationId = getPushStationId();
    if (!stationValideOuMessage(stationId, '📁 Renommer fichier', 'terminal_push_output')) return;
    var songId = sel[0].id;
    var toPath = ((document.getElementById('push_renommer_chemin_cible') || {}).value || '').trim();
    if (!toPath) {
        alert('Indiquez le chemin cible complet (ex : CHRONIQUES/MERCREDI/titre.mp3).');
        return;
    }
    if (!confirm(
        'Confirmer le renommage/déplacement du fichier ?\n\n' +
        'Titre : ' + sel[0].artist + ' - ' + sel[0].title + '\n' +
        'Chemin cible : ' + toPath + '\n' +
        'Station : ' + stationId + '\n\n' +
        'Le fichier sera renommé/déplacé côté AzuraCast.\n' +
        'Le cache de mapping sera mis à jour — RadioDJ n\'est pas affecté.'
    )) return;
    var resultArea = document.getElementById('push_renommer_result');
    if (resultArea) resultArea.innerHTML = '<div class="alert alert-info py-2 small">⏳ Renommage en cours...</div>';
    viderJournaux('push');
    fetch('/api/azura/media/' + encodeURIComponent(songId) + '/rename', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ station_id: stationId, to_path: toPath })
    })
    .then(function(res) { return res.json(); })
    .then(function(data) {
        if (data.status === 'ok') {
            if (resultArea) resultArea.innerHTML = '<div class="alert alert-success py-2 small">' +
                '✅ Tâche de renommage créée (ID ' + data.task_id + ')<br>' +
                '⏳ Le worker va traiter la tâche prochainement.</div>';
            journalLabel('push', 'Journal · 📁 Renommer fichier :');
            var terminal = document.getElementById('terminal_push_output');
            var logWrapper = document.getElementById('push_log_wrapper');
            if (logWrapper) logWrapper.style.display = 'block';
            var header = journalActionHeader('📁 Renommer fichier', toPath + ' · Station ' + stationId);
            if (terminal) {
                terminal.textContent = header + '📁 Renommage lancé — tâche ' + data.task_id +
                    '\n⏳ Le worker traite le renommage...';
            }
            surveillerPushLog(data.task_id, header);
        } else if (resultArea) {
            resultArea.innerHTML = '<div class="alert alert-danger py-2 small">❌ Erreur : ' +
                                   (data.message || 'réponse inattendue') + '</div>';
        }
    })
    .catch(function(err) {
        if (resultArea) {
            resultArea.innerHTML = '<div class="alert alert-danger py-2 small">❌ Erreur réseau : ' + err.message + '</div>';
        }
    });
}
window.renommerFichierAzuraPush = renommerFichierAzuraPush;


// ════════════════════════════════════════════════════════════════════════
// PHASE 2 — Retrait BATCH de plusieurs titres d'une playlist AzuraCast
// ════════════════════════════════════════════════════════════════════════

/**
 * Retire plusieurs titres cochés du push preview d'une même playlist AzuraCast.
 *
 * Workflow :
 *   1. Collecte des checkboxes `.push-checkbox:checked` avec `data-in-azura="true"`
 *   2. Extraction des song_ids (attribut `value` de la checkbox)
 *   3. Si rien de sélectionné ou aucun dans AzuraCast → alerte
 *   4. Demande la playlist_id via prompt texte (le dropdown sera amélioré en Phase 9)
 *   5. POST /api/azura/batch/remove_from_playlist { song_ids, playlist_id, station_id }
 *   6. Affiche le statut dans le terminal push (terminal_push_output)
 *   7. Poll avec surveillerActionLog
 */
function retirerSelectionPlaylistAzura() {
    // 1. Collecter les checkboxes cochées appartenant à AzuraCast
    var checkboxes = document.querySelectorAll('.push-checkbox:checked[data-in-azura="true"]');
    var songIds = [];
    checkboxes.forEach(function(cb) {
        var sid = cb.value;
        if (sid !== null && sid !== undefined && sid !== '') {
            songIds.push(parseInt(sid));
        }
    });

    // 2. Vérifier qu'au moins un titre coché est dans AzuraCast
    if (songIds.length === 0) {
        // Soit rien de coché, soit rien dans AzuraCast — différencier le message
        var totalChecked = document.querySelectorAll('.push-checkbox:checked').length;
        if (totalChecked === 0) {
            alert('Aucun titre sélectionné. Cochez d\'abord les titres à retirer dans le push preview.');
        } else {
            alert('Aucun des titres sélectionnés n\'est dans AzuraCast.\n' +
                  'Le retrait de playlist ne s\'applique qu\'aux titres déjà poussés vers AzuraCast.');
        }
        return;
    }

    // 3. Afficher un panneau multi-playlists (même logique que "Ajouter à une playlist")
    var stationId = getPushStationId();
    if (!stationValideOuMessage(stationId, '➖ Retirer des playlists (sélection)', 'terminal_push_output')) return; // Hotfix 2026.11.21-C
    
    // Refactoring UI unifié V3 : le contenu du retrait batch est injecté dans #panel-retirer-content
    // (sous-élément de #panel-retirer, lui-même enfant de #dynamic_action_panel).
    // La visibilité du panneau parent est gérée par showPanel('retirer') via la classe .active.
    var dropdownArea = document.getElementById('panel-retirer-content');
    if (!dropdownArea) {
        // Fallback 1 : ancien conteneur unique dynamic_action_panel (rétro-compat)
        dropdownArea = document.getElementById('dynamic_action_panel');
    }
    if (!dropdownArea) {
        // Fallback 2 : créer une zone ad-hoc si ni panel-retirer-content ni dynamic_action_panel
        dropdownArea = document.createElement('div');
        dropdownArea.id = 'panel-retirer-content';
        dropdownArea.className = 'mt-2';
        var logWrapper = document.getElementById('push_log_wrapper');
        if (logWrapper) {
            logWrapper.parentNode.insertBefore(dropdownArea, logWrapper);
        }
    }

    // Récupérer les playlists du cache (déjà chargé par Phase 1.5)
    // ou utiliser les options de la zone d'envoi
    var playlistOptions = (typeof _pushPlaylistOptionsHtml !== 'undefined') 
        ? _pushPlaylistOptionsHtml 
        : '<option value="">-- Aucune playlist chargée --</option>';

    // Construire le HTML (même structure que "Ajouter à une playlist")
    dropdownArea.innerHTML = 
        '<div class="card card-body p-2 mb-2">' +
            '<label class="form-label small fw-bold mb-1">Retrait batch de ' + songIds.length + ' titre(s) — sélectionnez les playlists à retirer :</label>' +
            '<div id="batch_retire_playlist_container"></div>' +
            '<button type="button" class="btn btn-outline-secondary btn-sm mt-1" id="btn_batch_retire_add_row">➕ Ajouter une playlist à retirer</button>' +
            '<div class="mt-2">' +
                '<button class="btn btn-warning btn-sm" id="btn_batch_retire_confirm">➖ Retirer ces ' + songIds.length + ' titre(s) des playlists sélectionnées</button>' +
                ' <button class="btn btn-outline-secondary btn-sm" id="btn_batch_retire_cancel">Annuler</button>' +
            '</div>' +
        '</div>';

    dropdownArea.style.display = 'block';

    // Système de lignes dynamiques (comme push_playlist_container)
    var batchRowCounter = 0;
    var batchContainer = document.getElementById('batch_retire_playlist_container');

    function addBatchRetireRow() {
        var rowId = 'batch_retire_row_' + (++batchRowCounter);
        var rowHtml = '<div class="row g-1 mb-1 batch-retire-row" id="' + rowId + '">' +
            '<div class="col-md-10">' +
                '<select class="form-select form-select-sm batch-retire-playlist-select" data-row-id="' + rowId + '">' +
                    playlistOptions +
                '</select>' +
            '</div>' +
            '<div class="col-md-2">' +
                '<button class="btn btn-outline-danger btn-sm w-100 btn-batch-retire-remove" data-row-id="' + rowId + '" title="Retirer cette ligne">✕</button>' +
            '</div>' +
        '</div>';
        batchContainer.insertAdjacentHTML('beforeend', rowHtml);
    }

    // Ajouter la première ligne
    addBatchRetireRow();

    // Bouton "+ Ajouter une playlist à retirer"
    document.getElementById('btn_batch_retire_add_row').addEventListener('click', addBatchRetireRow);

    // Bouton "Retirer ligne" (délégation)
    batchContainer.addEventListener('click', function(e) {
        if (e.target.classList.contains('btn-batch-retire-remove')) {
            var rowId = e.target.dataset.rowId;
            var row = document.getElementById(rowId);
            if (row) row.remove();
            // Si plus aucune ligne, en rajouter une
            if (batchContainer.children.length === 0) addBatchRetireRow();
        }
    });

    // Bouton Annuler
    document.getElementById('btn_batch_retire_cancel').addEventListener('click', function() {
        dropdownArea.style.display = 'none';
        dropdownArea.innerHTML = '';
    });

    // Bouton Confirmer
    document.getElementById('btn_batch_retire_confirm').addEventListener('click', function() {
        // Collecter les playlist_ids sélectionnés (uniques, non vides)
        var selects = document.querySelectorAll('.batch-retire-playlist-select');
        var playlistIds = [];
        selects.forEach(function(sel) {
            var val = parseInt(sel.value);
            if (val && val > 0 && playlistIds.indexOf(val) === -1) {
                playlistIds.push(val);
            }
        });

        if (playlistIds.length === 0) {
            alert('Sélectionnez au moins une playlist à retirer.');
            return;
        }

        // Construire le message de confirmation
        var playlistNames = [];
        playlistIds.forEach(function(pid) {
            selects.forEach(function(sel) {
                if (parseInt(sel.value) === pid && playlistNames.indexOf(sel.options[sel.selectedIndex].text) === -1) {
                    playlistNames.push(sel.options[sel.selectedIndex].text);
                }
            });
        });

        if (!confirm(
            'Confirmer le retrait batch ?\n\n' +
            'Titres à traiter : ' + songIds.length + '\n' +
            'Playlists à retirer : ' + playlistIds.length + '\n' +
            playlistNames.map(function(n) { return '  • ' + n; }).join('\n') + '\n' +
            'Station : ' + stationId + '\n\n' +
            'Les fichiers ne seront PAS supprimés d\'AzuraCast.\n' +
            'Ils seront simplement retirés des playlists sélectionnées.'
        )) return;

        // Masquer le panneau
        dropdownArea.style.display = 'none';
        dropdownArea.innerHTML = '';

        // Hotfix 2026.11.21-B — journal contextuel : en-tête + vidage à chaque opération
        // Hotfix 2026.11.21-B2 — titre de carte harmonisé
        _pushLogHeader = journalActionHeader('➖ Retirer PLS (batch)',
            songIds.length + ' titre(s) · ' + playlistIds.length + ' playlist(s) · Station ' + stationId);
        viderJournaux('push');
        journalLabel('push', 'Journal · ➖ Retirer des playlists :');
        var terminal = document.getElementById('terminal_push_output');
        var logWrapper2 = document.getElementById('push_log_wrapper');
        if (logWrapper2) logWrapper2.style.display = 'block';
        if (terminal) {
            terminal.textContent = _pushLogHeader + '⏳ Création de la tâche de retrait batch (' +
                                    songIds.length + ' titre(s) ← ' + playlistIds.length + ' playlist(s))...';
        }

        // Pour chaque playlist, créer une tâche batch séparée
        // (le worker traitera chaque playlist indépendamment)
        var tasksCreated = 0;
        var totalTasks = playlistIds.length;

        playlistIds.forEach(function(playlistId) {
            fetch('/api/azura/batch/remove_from_playlist', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    song_ids: songIds,
                    playlist_id: playlistId,
                    station_id: stationId
                })
            })
            .then(function(res) { return res.json(); })
            .then(function(data) {
                tasksCreated++;
                if (data.status === 'ok' && tasksCreated === 1) {
                    // Afficher la première tâche et commencer le poll
                    if (terminal) {
                        terminal.textContent = '✅ Tâche 1/' + totalTasks + ' créée (ID ' + data.task_id + ')\n' +
                                                '⏳ Le worker traite les retraits...';
                    }
                    // Poll la première tâche dans le terminal push (hotfix 2026.11.21-B)
                    if (typeof surveillerPushLog === 'function') {
                        surveillerPushLog(data.task_id, _pushLogHeader);
                    }
                } else if (data.status === 'ok') {
                    if (terminal) {
                        terminal.textContent += '\n✅ Tâche ' + tasksCreated + '/' + totalTasks + ' créée (ID ' + data.task_id + ')';
                    }
                }
            })
            .catch(function(err) {
                if (terminal) {
                    terminal.textContent += '\n❌ Erreur : ' + err.message;
                }
            });
        });

        if (terminal && totalTasks > 1) {
            terminal.textContent += '\n📋 ' + totalTasks + ' tâches créées au total (1 poll actif).';
        }
    });
}

// Exposer la fonction globalement pour le onclick HTML
window.retirerSelectionPlaylistAzura = retirerSelectionPlaylistAzura;

// ═══════════════════════════════════════════════════════════════════
// PHASE 17 — Suppression définitive BATCH d'AzuraCast (barre sticky)
// ═══════════════════════════════════════════════════════════════════
// 4ᵉ action de la barre sticky du push preview (maquette UX v4 validée).
// Mêmes conventions que le retrait batch (Phase 2) : collecte des titres
// cochés `.push-checkbox:checked[data-in-azura="true"]` au moment du clic,
// création d'UNE tâche worker AZURA_DELETE_MEDIA_BATCH, suivi dans le
// terminal push via surveillerPushLog().
// Double confirmation (maquette v4) : panneau explicite + case à cocher
// qui active le bouton ; la case est réinitialisée à chaque changement
// de sélection (updatePushCount → remplirPanelSupprimer).

/**
 * remplirPanelSupprimer() — Phase 17
 *
 * Injecte dans #panel-supprimer-content la liste des titres cochés déjà
 * présents dans AzuraCast, met à jour les compteurs (spans data-count-supprimer
 * / data-count-ignores) et réinitialise la case de confirmation.
 * Appelée par showPanel('supprimer') et par updatePushCount() quand le
 * panneau est actif (sélection modifiée → liste et compteurs rafraîchis).
 */
function remplirPanelSupprimer() {
    var zoneListe = document.getElementById('panel-supprimer-content');
    if (!zoneListe) return;

    var totalCoche = document.querySelectorAll('.push-checkbox:not(:disabled):checked').length;
    var checkboxesAzura = document.querySelectorAll('.push-checkbox:checked[data-in-azura="true"]');
    var nbAzura = checkboxesAzura.length;

    // Compteurs (convention maquette v4 : spans data-count-*)
    document.querySelectorAll('[data-count-supprimer]').forEach(function(el) { el.textContent = nbAzura; });
    document.querySelectorAll('[data-count-ignores]').forEach(function(el) { el.textContent = Math.max(0, totalCoche - nbAzura); });

    if (nbAzura === 0) {
        zoneListe.innerHTML = '<span class="text-muted small">' +
            (totalCoche === 0
                ? 'Cochez d\'abord des titres dans la prévisualisation.'
                : 'Aucun titre coché n\'est présent dans AzuraCast — la suppression ne s\'applique qu\'aux titres déjà poussés.') +
            '</span>';
    } else {
        var lignes = [];
        checkboxesAzura.forEach(function(cb) {
            var artist = cb.dataset.artist || '?';
            var title = cb.dataset.title || '?';
            var badgeTxt = '';
            var row = cb.closest('tr');
            if (row) {
                var badge = row.querySelector('td[data-col="azuracast"] span');
                if (badge) badgeTxt = ' <span class="text-muted small">(' + badge.textContent.trim() + ')</span>';
            }
            lignes.push('<div class="small">🎵 ' + escapeHtml(artist) + ' — ' + escapeHtml(title) + badgeTxt + '</div>');
        });
        zoneListe.innerHTML = lignes.join('');
    }

    // Sélection potentiellement modifiée → réinitialiser la double confirmation
    var conf = document.getElementById('push_confirm_supprimer');
    if (conf) conf.checked = false;
    majBoutonSupprimerGo();
}
window.remplirPanelSupprimer = remplirPanelSupprimer;

/**
 * majBoutonSupprimerGo() — Phase 17
 *
 * Active le bouton « 🗑️ Supprimer définitivement » uniquement si la case de
 * confirmation est cochée ET qu'au moins un titre coché est dans AzuraCast.
 * Appelée par onchange de la case et après chaque rafraîchissement du panneau.
 */
function majBoutonSupprimerGo() {
    var conf = document.getElementById('push_confirm_supprimer');
    var btn = document.getElementById('btn_push_supprimer_go');
    if (!btn) return;
    var nbAzura = document.querySelectorAll('.push-checkbox:checked[data-in-azura="true"]').length;
    btn.disabled = !(conf && conf.checked && nbAzura > 0);
}
window.majBoutonSupprimerGo = majBoutonSupprimerGo;

/**
 * supprimerSelectionAzuraCast() — Phase 17
 *
 * Suppression définitive BATCH des titres cochés déjà présents dans AzuraCast.
 *
 * Workflow :
 *   1. Re-collecte des song_ids au moment du clic (sécurité)
 *   2. Vérifie la double confirmation (case cochée)
 *   3. POST /api/azura/batch/delete_media { song_ids, station_id }
 *   4. Accusé de création dans #push_supprimer_result + suivi détaillé
 *      dans le terminal push (surveillerPushLog)
 *
 * Les fichiers ABSENTS d'AzuraCast dans la sélection sont ignorés
 * (compteur « ignorés » du panneau).
 */
function supprimerSelectionAzuraCast() {
    // 1. Re-collecter les song_ids cochés présents dans AzuraCast
    var checkboxes = document.querySelectorAll('.push-checkbox:checked[data-in-azura="true"]');
    var songIds = [];
    checkboxes.forEach(function(cb) {
        var sid = cb.value;
        if (sid !== null && sid !== undefined && sid !== '') {
            songIds.push(parseInt(sid));
        }
    });

    var conf = document.getElementById('push_confirm_supprimer');
    if (songIds.length === 0) {
        alert('Aucun titre éligible : la suppression ne s\'applique qu\'aux titres cochés déjà présents dans AzuraCast.');
        return;
    }
    if (!conf || !conf.checked) {
        alert('Cochez d\'abord la case de confirmation dans le panneau.');
        return;
    }

    var stationId = getPushStationId();
    if (!stationValideOuMessage(stationId, '🗑️ Supprimer d\'AzuraCast (sélection)', 'terminal_push_output')) return; // Hotfix 2026.11.21-C
    var resultArea = document.getElementById('push_supprimer_result');
    if (resultArea) {
        resultArea.innerHTML = '<div class="alert alert-info py-2 small">⏳ Création de la tâche de suppression batch (' +
                                songIds.length + ' titre(s))...</div>';
    }

    fetch('/api/azura/batch/delete_media', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
            song_ids: songIds,
            station_id: stationId
        })
    })
    .then(function(res) { return res.json(); })
    .then(function(data) {
        if (data.status === 'ok') {
            if (resultArea) {
                resultArea.innerHTML = '<div class="alert alert-success py-2 small">' +
                    '✅ Tâche de suppression batch créée (ID ' + data.task_id + ') — ' +
                    data.count + ' titre(s), station ' + data.station_id + '.<br>' +
                    '⏳ Le worker va traiter les suppressions...</div>';
            }
            // Suivi détaillé dans le terminal push (hotfix 2026.11.21-B : en-tête contextuel)
            // Hotfix 2026.11.21-B2 — titre de carte harmonisé
            _pushLogHeader = journalActionHeader('🗑️ Supprimer d\'AzuraCast (batch)',
                songIds.length + ' titre(s) · Station ' + stationId);
            viderJournaux('push');
            journalLabel('push', 'Journal · 🗑️ Supprimer d\'AzuraCast :');
            var terminal = document.getElementById('terminal_push_output');
            var logWrapper = document.getElementById('push_log_wrapper');
            if (logWrapper) logWrapper.style.display = 'block';
            if (terminal) {
                terminal.textContent = _pushLogHeader + '🗑️ Suppression batch lancée (' + songIds.length + ' titre(s), station ' + stationId + ') — tâche ' + data.task_id + '\n' +
                                        '⏳ Le worker traite les suppressions...';
            }
            surveillerPushLog(data.task_id, _pushLogHeader);

            // Réinitialiser la double confirmation après lancement
            if (conf) conf.checked = false;
            majBoutonSupprimerGo();
        } else {
            if (resultArea) {
                resultArea.innerHTML = '<div class="alert alert-danger py-2 small">❌ Erreur : ' +
                                        (data.message || 'réponse inattendue') + '</div>';
            }
        }
    })
    .catch(function(err) {
        if (resultArea) {
            resultArea.innerHTML = '<div class="alert alert-danger py-2 small">❌ Erreur réseau : ' + err.message + '</div>';
        }
    });
}
window.supprimerSelectionAzuraCast = supprimerSelectionAzuraCast;

// ═══════════════════════════════════════════════════════════════════
// Refactoring UI unifié V3 — Pattern panneau dynamique
// ═══════════════════════════════════════════════════════════════════
// Deux helpers symétriques pour gérer l'affichage exclusif d'un panneau
// parmi 3 panneaux frères (.dynamic-panel) portant la classe .active.
//
// 1. Programmation push preview :
//      #dynamic_action_panel > .dynamic-panel#panel-copier|#panel-ajouter|#panel-retirer
//      Boutons sticky : showPanel('copier' | 'ajouter' | 'retirer')
//
// 2. Explorateur action panel :
//      #action_dynamic_panel > .dynamic-panel#action-panel-copier|#action-panel-ajouter|#action-panel-retirer
//      Boutons : showActionPanel('copier' | 'ajouter' | 'retirer')
//
// Cas particulier : showPanel('retirer') appelle aussi retirerSelectionPlaylistAzura()
// pour peupler le contenu du panneau #panel-retirer-content (les titres cochés du push
// preview doivent être collectés au moment du clic, on ne peut pas pré-rendre le panneau).

/**
 * showPanel(name) — Programmation push preview
 *
 * Active un seul panneau parmi #panel-copier / #panel-ajouter / #panel-retirer
 * dans #dynamic_action_panel. Tous les autres panneaux sont désactivés.
 *
 * Si name === 'retirer', appelle aussi retirerSelectionPlaylistAzura() pour
 * peupler dynamiquement le contenu de #panel-retirer-content (batch de retrait).
 * Phase 17 : 'supprimer' est également peuplé dynamiquement (remplirPanelSupprimer).
 * Phase 18 (V5) : déplace aussi le bloc playlists unique #push_pls_bloc vers la
 * zone du panneau actif (Copier ⇄ Ajouter) et rafraîchit le libellé du bouton
 * combiné / le rappel du dossier.
 * Lot 2026.11.30-A : 'deplacer' / 'vider' / 'renommer' peuplent leurs panneaux
 * (R2/R4/R5 contextuels à la sélection — décision exploitant 30/11).
 *
 * @param {string} name — 'copier' | 'ajouter' | 'retirer' | 'supprimer' |
 *                        'deplacer' | 'vider' | 'renommer'
 */
function showPanel(name) {
    document.querySelectorAll('#dynamic_action_panel .dynamic-panel').forEach(function(p) {
        p.classList.remove('active');
    });
    var panel = document.getElementById('panel-' + name);
    if (panel) panel.classList.add('active');

    // Hotfix 2026.11.21-B — journal contextuel : vidage à chaque changement d'opération
    viderJournaux('');

    // Le panneau « retirer » doit être peuplé dynamiquement à chaque activation
    // (les titres cochés peuvent avoir changé depuis le dernier affichage).
    if (name === 'retirer' && typeof retirerSelectionPlaylistAzura === 'function') {
        try { retirerSelectionPlaylistAzura(); } catch (_e) { /*silencieux*/ }
    }
    // Phase 17 — idem pour le panneau « supprimer » (liste + compteurs + reset
    // de la case de confirmation).
    if (name === 'supprimer' && typeof remplirPanelSupprimer === 'function') {
        try { remplirPanelSupprimer(); } catch (_e) { /*silencieux*/ }
    }
    // Lot 2026.11.30-A — R2/R4/R5 contextuels :
    //  - 'deplacer' : recharge les 2 selects (station push) + rafraîchit le récap ;
    //  - 'vider'    : recharge la liste des playlists de la station push ;
    //  - 'renommer' : rafraîchit le récap (exactement 1 titre coché obligatoire).
    if (name === 'deplacer' && typeof majPanelDeplacerPush === 'function') {
        try { majPanelDeplacerPush(true); } catch (_e) { /*silencieux*/ }
    } else if (name === 'vider' && typeof chargerPlaylistsStationPush === 'function') {
        try { chargerPlaylistsStationPush('push_vider_playlist_select'); } catch (_e) { /*silencieux*/ }
    } else if (name === 'renommer' && typeof majPanelRenommerPush === 'function') {
        try { majPanelRenommerPush(); } catch (_e) { /*silencieux*/ }
    }

    // Phase 18 (V5) — bloc playlists UNIQUE partagé Copier ⇄ Ajouter :
    // on DÉPLACE #push_pls_bloc dans la zone du panneau actif. L'état des
    // lignes choisies est conservé d'un panneau à l'autre (aucune duplication,
    // aucun état divergent).
    var plsBloc = document.getElementById('push_pls_bloc');
    if (plsBloc) {
        if (name === 'copier') {
            var zoneCopier = document.getElementById('copier_pls_zone');
            if (zoneCopier && plsBloc.parentElement !== zoneCopier) zoneCopier.appendChild(plsBloc);
        } else if (name === 'ajouter') {
            var zoneAjouter = document.getElementById('ajouter_pls_zone');
            if (zoneAjouter && plsBloc.parentElement !== zoneAjouter) zoneAjouter.appendChild(plsBloc);
        }
    }
    // Phase 18 (V5) — rafraîchissements contextuels :
    //  - Copier  : libellé dynamique du bouton combiné (« Copier + Ajouter aux N PLS ») ;
    //  - Ajouter : rappel du dossier de copie courant (transparence).
    if (name === 'copier') {
        try { updateBoutonCopierCombine(); } catch (_e) { /*silencieux*/ }
    } else if (name === 'ajouter') {
        try { updateRappelDossierAjouter(); } catch (_e) { /*silencieux*/ }
    }
}
window.showPanel = showPanel;

// ═══════════════════════════════════════════════════════════════
// PHASE 18 (V5) — Envoi combiné « Copier + Ajouter PLS » restauré
// ═══════════════════════════════════════════════════════════════
// Retour utilisateur 06/11/2026 : la séparation des panneaux Copier /
// Ajouter (V4) avait rendu invisible le dossier cible lors d'un ajout
// playlist sur des titres pas encore dans AzuraCast (copie silencieuse
// vers imports_push) et impossible le choix dossier + playlists dans la
// même action. La V5 réunit les deux dans le panneau Copier :
//   - #panel-copier  : dossier cible + section playlists (.pls-section)
//                      → UNE SEULE action (l'ancien « 🚀 Envoyer ») ;
//   - #panel-ajouter : ajout seul, avec transparence (compteurs + rappel
//                      du dossier, modifiable en 1 clic) ;
//   - bloc playlists UNIQUE (#push_pls_bloc) déplacé par showPanel() ;
//   - dernier dossier utilisé mémorisé (localStorage, défaut imports_push).

/**
 * nbPlaylistsChoisiesPush() — Phase 18 (V5)
 *
 * Compte les playlists choisies dans le bloc partagé : lignes avec une
 * playlist sélectionnée + création éventuelle d'une nouvelle playlist.
 * Sert au libellé dynamique du bouton combiné du panneau Copier.
 */
function nbPlaylistsChoisiesPush() {
    var n = getPushPlaylistIds().length;
    var np = document.getElementById('push_new_playlist_name');
    if (np && np.value.trim()) n++;
    return n;
}

/**
 * updateBoutonCopierCombine() — Phase 18 (V5)
 *
 * Adapte le libellé du bouton d'envoi du panneau Copier :
 * « 🚀 Copier vers AzuraCast » (copie seule) ou
 * « 🚀 Copier + Ajouter aux N PLS » (envoi combiné).
 */
function updateBoutonCopierCombine() {
    var btn = document.getElementById('btn_push_copier_go');
    if (!btn) return;
    var n = nbPlaylistsChoisiesPush();
    btn.textContent = (n > 0)
        ? '🚀 Copier + Ajouter aux ' + n + ' PLS'
        : '🚀 Copier vers AzuraCast';
}
window.updateBoutonCopierCombine = updateBoutonCopierCombine;

/**
 * updateRappelDossierAjouter() — Phase 18 (V5)
 *
 * Met à jour le rappel du dossier de copie courant affiché dans le
 * panneau Ajouter (#push_rappel_dossier) : les titres cochés pas encore
 * dans AzuraCast seront copiés vers ce dossier avant ajout aux playlists.
 */
function updateRappelDossierAjouter() {
    var rappel = document.getElementById('push_rappel_dossier');
    if (!rappel) return;
    var sel = document.getElementById('push_dossier_cible');
    var inp = document.getElementById('push_new_folder_name');
    var dossier;
    if (sel && sel.value === '__new_folder__') {
        dossier = (inp && inp.value.trim())
            ? 'nouveau dossier : ' + inp.value.trim()
            : 'nouveau dossier…';
    } else {
        dossier = (sel && sel.value) ? sel.value : 'imports_push';
    }
    rappel.textContent = dossier;
}
window.updateRappelDossierAjouter = updateRappelDossierAjouter;

/**
 * showActionPanel(name) — Explorateur action panel
 *
 * Active un seul panneau parmi #action-panel-copier / #action-panel-ajouter /
 * #action-panel-retirer / #action-panel-supprimer dans #action_dynamic_panel.
 * Tous les autres panneaux sont désactivés.
 *
 * @param {string} name — 'copier' | 'ajouter' | 'retirer' | 'supprimer'
 */
function showActionPanel(name) {
    document.querySelectorAll('#action_dynamic_panel .dynamic-panel').forEach(function(p) {
        p.classList.remove('active');
    });
    var panel = document.getElementById('action-panel-' + name);
    if (panel) panel.classList.add('active');

    // Hotfix 2026.11.21-C — réaligner la station du panneau sur celle de la zone
    // d'envoi à l'ouverture : l'état de départ est toujours sain et la divergence
    // devient un choix délibéré (besoin validé : envoyer vers S6 en écoutant S7
    // dans le Monitoring antenne). Glossaire 21-D : « Pont » = zone d'envoi.
    var _pushSel = document.getElementById('push_station_cible');
    var _actionSel = document.getElementById('action_station_cible');
    if (_pushSel && _actionSel && _pushSel.value && _pushSel.value !== _actionSel.value) {
        _actionSel.value = _pushSel.value;
        reloadActionPanelForStation();
    }

    // Hotfix 2026.11.21-C — indicateur de cible (badge panneau ↔ zone d'envoi)
    majIndicateurCibleAction();

    // Hotfix 2026.11.21-B — journal contextuel : vidage à chaque changement d'opération
    viderJournaux('');
}
window.showActionPanel = showActionPanel;

/**
 * scrollToPushPlaylists()
 *
 * Appelée par le bouton "➕ Ajouter playlist" de la barre sticky (zone d'envoi RadioDJ → AzuraCast).
 *
 * Rôle : défiler la page vers la section « Playlists cibles » (push_playlist_container)
 * et la mettre temporairement en évidence (animation .airvs-highlight-flash définie
 * dans le <style> de index.html).
 *
 * On cible le bloc parent (.mt-2 contenant le label "🎵 Playlists cibles :", le container
 * des lignes dynamiques et le bouton "➕ Ajouter une playlist") pour que l'utilisateur
 * voit toute la zone d'ajout, pas seulement les lignes vides.
 *
 * NB : on ne déclenche PAS un click sur btn_action_ajouter_playlist (panneau Explorateur)
 *      car ce dernier travaille sur actionTrack (titre unique de l'explorateur), pas sur
 *      les titres cochés du push preview.
 */
function scrollToPushPlaylists() {
    var c = document.getElementById('push_playlist_container');
    if (!c) return;
    var block = c.closest('.mt-2') || c;
    // Si le panneau push_preview_wrapper est replié, l'afficher pour que le scroll ait une cible visible
    var wrapper = document.getElementById('push_preview_wrapper');
    if (wrapper && wrapper.style.display === 'none') {
        // Le wrapper est caché tant qu'aucune prévisualisation n'a été faite :
        // on ne le force pas ici, on défile juste vers le bloc playlists qui reste visible en haut.
    }
    try {
        block.scrollIntoView({ behavior: 'smooth', block: 'center' });
    } catch (e) {
        // Fallback navigateurs anciens
        block.scrollIntoView();
    }
    // Highlight temporaire (classe définie dans index.html)
    block.classList.remove('airvs-highlight-flash');  // éviter accumulation
    // Forcer le reflow pour pouvoir réappliquer l'animation
    void block.offsetWidth;
    block.classList.add('airvs-highlight-flash');
    setTimeout(function() {
        block.classList.remove('airvs-highlight-flash');
    }, 1600);
}
window.scrollToPushPlaylists = scrollToPushPlaylists;

// Charger les dossiers AzuraCast dans les select
// Récupère l'ID de station actuellement sélectionné dans le header de la zone d'envoi.
// Hotfix 2026.11.21-C — plus de fallback silencieux vers la station 7 : renvoie
// null si la station n'est pas résolue ; les points d'entrée refusent alors
// l'action avec un message explicite (le masquage rendait une divergence
// involontaire indétectable — incident média 13650 du 20/11).
function getPushStationId() {
    let sel = document.getElementById('push_station_cible');
    if (!sel) return null;
    let v = parseInt(sel.value);
    return isNaN(v) ? null : v;
}

// Récupère l'ID de station sélectionné dans le panneau "Action AzuraCast" (explorateur).
// Indépendant du sélecteur de la zone d'envoi → l'utilisateur peut cibler une station
// différente dans chaque section (explorateur vs zone d'envoi). Besoin validé le 21/11 :
// pousser vers la station 6 tout en écoutant la station 7 dans le Monitoring antenne.
// Hotfix 2026.11.21-C — plus de fallback silencieux (vers zone d'envoi ou station 7) :
// renvoie null si la station n'est pas résolue.
function getActionStationId() {
    let sel = document.getElementById('action_station_cible');
    if (!sel) return null;
    let v = parseInt(sel.value);
    return isNaN(v) ? null : v;
}

// ── Hotfix 2026.11.21-C — station explicite obligatoire à l'entrée des actions ──
// Refuse l'action avec un message net si la station cible n'est pas résolue,
// au lieu de basculer silencieusement en station 7.
function stationValideOuMessage(stationId, libelleAction, zoneJournalId) {
    if (stationId !== null && stationId !== undefined && !isNaN(stationId)) return true;
    var message = '⚠ ' + libelleAction + ' : aucune station cible valide. Sélectionnez une station dans la liste déroulante.';
    var zone = zoneJournalId ? document.getElementById(zoneJournalId) : null;
    if (zone) {
        zone.innerHTML = '<div class="alert alert-warning py-2 small">' + message + '</div>';
    } else {
        alert(message);
    }
    console.warn('[station] ' + message);
    return false;
}

// ── Hotfix 2026.11.21-C — indicateur de cible du panneau Assisté ──
// Affiche en permanence la station ciblée par le panneau et signale la divergence
// volontaire avec la station d'envoi (badge ambre « Cible … ≠ Envoi … »).
// Hotfix 2026.11.21-D — glossaire : « Pont » devient « Envoi ».
function majIndicateurCibleAction() {
    var badge = document.getElementById('badge_cible_action');
    if (!badge) return;
    var aSel = document.getElementById('action_station_cible');
    var pSel = document.getElementById('push_station_cible');
    var aId = getActionStationId();
    var pId = getPushStationId();
    if (aId === null) {
        badge.textContent = '⚠ Aucune station cible';
        badge.className = 'badge bg-danger ms-2 align-middle';
        return;
    }
    var nomA = (aSel && aSel.selectedIndex >= 0 && aSel.options[aSel.selectedIndex]) ? aSel.options[aSel.selectedIndex].text : ('Station ' + aId);
    if (pId !== null && aId !== pId) {
        var nomP = (pSel && pSel.selectedIndex >= 0 && pSel.options[pSel.selectedIndex]) ? pSel.options[pSel.selectedIndex].text : ('Station ' + pId);
        badge.textContent = 'Cible : ' + nomA + '  ≠  Envoi : ' + nomP;
        badge.className = 'badge bg-warning text-dark ms-2 align-middle';
    } else {
        badge.textContent = 'Cible : ' + nomA;
        badge.className = 'badge bg-secondary ms-2 align-middle';
    }
}
window.majIndicateurCibleAction = majIndicateurCibleAction;

function loadActionFolders() {
    let sid = getActionStationId();
    if (sid === null) return; // Hotfix 2026.11.21-C — station non résolue, pas de fetch
    fetch('/api/azuracast/folders?station_id=' + sid)
        .then(function(r) { return r.json(); })
        .then(function(folders) {
            if (!Array.isArray(folders)) return;
            // Sécurité (310826) : ne pas remplacer la liste si le résultat est suspect
            var existingCount = 0;
            ['action_dossier_cible', 'action_playlist_dossier'].forEach(function(id) {
                var el = document.getElementById(id);
                if (el) existingCount = Math.max(existingCount, el.options.length);
            });
            if (folders.length <= 1 && existingCount > 3) {
                console.warn('[loadActionFolders] Résultat suspect (' + folders.length + ' vs ' + existingCount + ' existants) — liste conservée.');
                return;
            }
            let html = '<option value="">-- Sélectionner un dossier --</option>';
            // Grouper par niveau pour affichage indenté
            folders.forEach(function(f) {
                let depth = f.split('/').length - 1;
                let indent = '\u00A0\u00A0'.repeat(depth);
                let arrow = depth > 0 ? '└ ' : '';
                html += '<option value="' + f + '">' + indent + arrow + f + '</option>';
            });
            html += '<option value="__new_folder__">+ Nouveau dossier…</option>';
            // Remplir UNIQUEMENT les selects du panneau Action AzuraCast (explorateur)
            ['action_dossier_cible', 'action_playlist_dossier'].forEach(function(id) {
                var el = document.getElementById(id);
                if (el) el.innerHTML = html;
            });
            document.getElementById('action_folders_hint').textContent = folders.length + ' dossier(s) connu(s) — union S6/S7 (station cible : ' + sid + ')';
            // Sélectionner "imports_push" par défaut si présent
            var defaut = 'imports_push';
            ['action_dossier_cible', 'action_playlist_dossier'].forEach(function(id) {
                var el = document.getElementById(id);
                if (el) {
                    var opts = Array.from(el.options).map(function(o) { return o.value; });
                    if (opts.indexOf(defaut) >= 0) el.value = defaut;
                }
            });
        })
        .catch(function(err) {
            console.warn('[loadActionFolders] Erreur réseau/API:', err);
        });
}

// Charge les dossiers AzuraCast POUR LA ZONE D'ENVOI RadioDJ (indépendante du panneau Action).
// Met à jour uniquement push_dossier_cible en utilisant la station d'envoi.
function loadPushFolders() {
    let sid = getPushStationId();
    if (sid === null) return; // Hotfix 2026.11.21-C — station non résolue, pas de fetch
    fetch('/api/azuracast/folders?station_id=' + sid)
        .then(function(r) { return r.json(); })
        .then(function(folders) {
            if (!Array.isArray(folders)) return;
            // Sécurité (310826) : ne pas remplacer si résultat suspect
            var el = document.getElementById('push_dossier_cible');
            if (folders.length <= 1 && el && el.options.length > 3) {
                console.warn('[loadPushFolders] Résultat suspect (' + folders.length + ' vs ' + el.options.length + ' existants) — liste conservée.');
                return;
            }
            let html = '<option value="">-- Sélectionner un dossier --</option>';
            folders.forEach(function(f) {
                let depth = f.split('/').length - 1;
                let indent = '\u00A0\u00A0'.repeat(depth);
                let arrow = depth > 0 ? '└ ' : '';
                html += '<option value="' + f + '">' + indent + arrow + f + '</option>';
            });
            html += '<option value="__new_folder__">+ Nouveau dossier…</option>';
            if (el) {
                el.innerHTML = html;
                var opts = Array.from(el.options).map(function(o) { return o.value; });
                if (opts.indexOf('imports_push') >= 0) el.value = 'imports_push';
                // Phase 18 (V5) — restaurer le dernier dossier utilisé (mémorisé
                // en localStorage) : priorité dernier utilisé > défaut imports_push.
                try {
                    var memoDossier = window.localStorage
                        ? localStorage.getItem('airvs_push_dernier_dossier') : null;
                    if (memoDossier && opts.indexOf(memoDossier) >= 0) el.value = memoDossier;
                } catch (_e) { /* silencieux (navigation privée etc.) */ }
            }
        })
        .catch(function(err) {
            console.warn('[loadPushFolders] Erreur réseau/API:', err);
        });
}

// Afficher/masquer le champ "Nouveau dossier" selon la sélection
function bindNewFolderToggle(selectId, colId, inputId) {
    var sel = document.getElementById(selectId);
    if (!sel) return;
    sel.addEventListener('change', function() {
        var col = document.getElementById(colId);
        var inp = document.getElementById(inputId);
        if (this.value === '__new_folder__') {
            if (col) col.style.display = '';
            if (inp) inp.focus();
        } else {
            if (col) col.style.display = 'none';
            if (inp) inp.value = '';
        }
    });
}
bindNewFolderToggle('action_dossier_cible', 'action_new_folder_col', 'action_new_folder_name');
bindNewFolderToggle('action_playlist_dossier', 'action_playlist_new_folder_col', 'action_playlist_new_folder_name');
bindNewFolderToggle('push_dossier_cible', 'push_new_folder_row', 'push_new_folder_name');

// Phase 18 (V5) — le rappel du dossier (panneau Ajouter) suit le sélecteur
// et le champ « nouveau dossier » du panneau Copier.
var _selDossierPush = document.getElementById('push_dossier_cible');
if (_selDossierPush) _selDossierPush.addEventListener('change', function() {
    try { updateRappelDossierAjouter(); } catch (_e) { /*silencieux*/ }
});
var _inpDossierPush = document.getElementById('push_new_folder_name');
if (_inpDossierPush) _inpDossierPush.addEventListener('input', function() {
    try { updateRappelDossierAjouter(); } catch (_e) { /*silencieux*/ }
});

// Récupérer le dossier effectif (existant ou nouveau saisi)
function getDossierCible(selectId, inputId) {
    var sel = document.getElementById(selectId);
    var inp = document.getElementById(inputId);
    if (sel && sel.value === '__new_folder__' && inp) {
        return inp.value.trim() || '';
    }
    return sel ? sel.value.trim() : '';
}

// Charger les playlists AzuraCast dans les dropdowns dynamiques (action)
function loadActionPlaylists() {
    if (window.actionPlaylistsLoaded) return;
    let sid = getActionStationId();
    if (sid === null) return; // Hotfix 2026.11.21-C — station non résolue, pas de fetch
    console.log('[loadActionPlaylists] Fetching playlists for station_id=' + sid);
    fetch('/api/azuracast/playlists?t=' + Date.now() + '&station_id=' + sid)
        .then(function(r) { return r.json(); })
        .then(function(playlists) {
            if (!Array.isArray(playlists)) return;
            console.log('[loadActionPlaylists] Got ' + playlists.length + ' playlists for station ' + sid);
            var html = '<option value="">-- Sélectionner --</option>';
            playlists.forEach(function(pl) {
                html += '<option value="' + pl.id + '" title="' + pl.name + '">' + pl.name + ' (' + pl.nb_tracks + ' titres)</option>';
            });
            _actionPlaylistOptionsHtml = html;
            window.actionPlaylistsLoaded = true;
            // Mettre à jour TOUS les <select> existants (pas seulement le template)
            var existingSelects = document.querySelectorAll('#action_playlist_container .action-playlist-select');
            console.log('[loadActionPlaylists] Updating ' + existingSelects.length + ' existing <select> elements');
            existingSelects.forEach(function(sel) {
                var prev = sel.value;
                sel.innerHTML = _actionPlaylistOptionsHtml;
                // Ne pas restaurer la sélection précédente : on change de station,
                // les IDs de playlists sont différents entre stations
            });
            // Ajouter une première ligne si vide
            var container = document.getElementById('action_playlist_container');
            if (container && container.children.length === 0) {
                addActionPlaylistRow();
            }
        });
}

// (getActionPlaylistIds est déjà défini plus haut dans la section dynamique)

// Action : Copier vers AzuraCast
document.getElementById('btn_action_copier').addEventListener('click', function() {
    if (!actionTrack) return;
    viderJournaux('action'); // Hotfix 2026.11.21-B — journal contextuel
    journalLabel('action', 'Journal · 🚀 Copier vers AzuraCast :'); // Hotfix 2026.11.21-B2
    if (!stationValideOuMessage(getActionStationId(), '🚀 Copier vers AzuraCast', 'terminal_action_output')) return; // Hotfix 2026.11.21-C
    let dossier = getDossierCible('action_dossier_cible', 'action_new_folder_name') || 'imports_push';
    // Si déjà IN_AZURACAST, pas besoin de copier
    if (actionTrack.inAzura) {
        alert('Ce titre est déjà dans AzuraCast. Utilisez le bouton ➕ pour l\'ajouter à une playlist.');
        return;
    }
    fetch('/lancer_push_azura', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
            fichiers: [{ path: actionTrack.path, artist: actionTrack.artist, title: actionTrack.title }],
            dossier_cible: dossier,
            creer_playlist: false,
            station_id: getActionStationId()
        })
    })
    .then(function(r) { return r.json(); })
    .then(function(data) {
        if (data.task_id) {
            surveillerActionLog(data.task_id, [], journalActionHeader('📋 Copier vers AzuraCast',
                actionTrack.artist + ' — ' + actionTrack.title + ' · dossier ' + dossier + ' · Station ' + getActionStationId()));
        } else if (data.message) {
            alert('Erreur : ' + data.message);
        }
    });
});

// Action : Ajouter à une ou plusieurs playlists existantes
document.getElementById('btn_action_ajouter_playlist').addEventListener('click', function() {
    if (!actionTrack) return;
    viderJournaux('action'); // Hotfix 2026.11.21-B — journal contextuel
    journalLabel('action', 'Journal · ➕ Ajouter aux playlists :'); // Hotfix 2026.11.21-B2
    if (!stationValideOuMessage(getActionStationId(), '➕ Ajouter aux playlists', 'terminal_action_output')) return; // Hotfix 2026.11.21-C
    let playlistIds = getActionPlaylistIds();
    // Lecture null-safe (l'élément a été supprimé puis réintroduit en v2.7)
    let npEl = document.getElementById('action_new_playlist_name');
    let newPlaylistName = npEl ? npEl.value.trim() : '';
    let dossier = getDossierCible('action_playlist_dossier', 'action_playlist_new_folder_name') || 'imports_push';

    if (playlistIds.length === 0 && !newPlaylistName) {
        alert('Sélectionnez au moins une playlist ou saisissez un nouveau nom.');
        return;
    }
    if (!actionTrack.inAzura) {
        if (confirm('Ce titre n\'est pas encore dans AzuraCast.\n\nVoulez-vous le copier vers AzuraCast ET l\'ajouter aux playlists en une seule opération ?')) {
            document.getElementById('btn_action_copier_et_playlist').click();
        }
        return;
    }

    // Titre déjà dans AzuraCast → ajouter aux playlists sélectionnées
    let fichiers_deja_azura = [{ path: actionTrack.path, artist: actionTrack.artist, title: actionTrack.title }];

    if (newPlaylistName && playlistIds.length === 0) {
        // Créer une nouvelle playlist + ajouter le titre
        let payload = {
            dossier_cible: dossier,
            creer_playlist: true,
            nom_playlist: newPlaylistName,
            playlist_type: getActionNewPlaylistType(),
            playlist_order: getActionNewPlaylistOrder(),
            fichiers: [],
            fichiers_deja_azura: fichiers_deja_azura,
            station_id: getActionStationId()
        };
        fetch('/lancer_push_azura', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
        })
        .then(function(r) { return r.json(); })
        .then(function(data) {
            let plIds = data.playlist_task_ids || (data.playlist_task_id ? [data.playlist_task_id] : []);
            if (data.task_id || plIds.length > 0) {
                surveillerActionLog(data.task_id, plIds, journalActionHeader('➕ Ajouter aux playlists',
                    actionTrack.artist + ' — ' + actionTrack.title + ' · ' + (playlistIds.length + (newPlaylistName ? 1 : 0)) + ' playlist(s) · Station ' + getActionStationId()));
            }
        });
    } else {
        // Ajouter à une ou plusieurs playlists existantes
        let payload = {
            dossier_cible: dossier,
            creer_playlist: true,
            playlist_ids: playlistIds,
            nom_playlist: newPlaylistName || '',
            playlist_type: getActionNewPlaylistType(),
            playlist_order: getActionNewPlaylistOrder(),
            fichiers: [],
            fichiers_deja_azura: fichiers_deja_azura,
            station_id: getActionStationId()
        };
        fetch('/lancer_push_azura', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
        })
        .then(function(r) { return r.json(); })
        .then(function(data) {
            let plIds = data.playlist_task_ids || (data.playlist_task_id ? [data.playlist_task_id] : []);
            if (data.task_id || plIds.length > 0) {
                surveillerActionLog(data.task_id, plIds, journalActionHeader('➕ Ajouter aux playlists',
                    actionTrack.artist + ' — ' + actionTrack.title + ' · ' + (playlistIds.length + (newPlaylistName ? 1 : 0)) + ' playlist(s) · Station ' + getActionStationId()));
            }
        });
    }
});

// Action : Copier + Ajouter à playlists
document.getElementById('btn_action_copier_et_playlist').addEventListener('click', function() {
    if (!actionTrack) return;
    viderJournaux('action'); // Hotfix 2026.11.21-B — journal contextuel
    if (!stationValideOuMessage(getActionStationId(), '🚀 Copier + ➕ Playlists', 'terminal_action_output')) return; // Hotfix 2026.11.21-C
    journalLabel('action', 'Journal · 🚀 Copier + ➕ Playlists :'); // Hotfix 2026.11.21-B2
    let playlistIds = getActionPlaylistIds();
    // Lecture null-safe (l'élément a été supprimé puis réintroduit en v2.7)
    let npEl = document.getElementById('action_new_playlist_name');
    let newPlaylistName = npEl ? npEl.value.trim() : '';
    let dossier = getDossierCible('action_playlist_dossier', 'action_playlist_new_folder_name') || 'imports_push';

    if (playlistIds.length === 0 && !newPlaylistName) {
        alert('Sélectionnez au moins une playlist ou saisissez un nouveau nom.');
        return;
    }

    let payload = {
        dossier_cible: dossier,
        creer_playlist: true,
        playlist_ids: playlistIds,
        nom_playlist: newPlaylistName || '',
        playlist_type: getActionNewPlaylistType(),
        playlist_order: getActionNewPlaylistOrder(),
        station_id: getActionStationId()
    };

    if (actionTrack.inAzura) {
        payload.fichiers = [];
        payload.fichiers_deja_azura = [{ path: actionTrack.path, artist: actionTrack.artist, title: actionTrack.title }];
    } else {
        payload.fichiers = [{ path: actionTrack.path, artist: actionTrack.artist, title: actionTrack.title }];
        payload.fichiers_deja_azura = [];
    }

    fetch('/lancer_push_azura', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
    })
    .then(function(r) { return r.json(); })
    .then(function(data) {
        let plIds = data.playlist_task_ids || (data.playlist_task_id ? [data.playlist_task_id] : []);
        if (data.task_id || plIds.length > 0) {
            surveillerActionLog(data.task_id, plIds, journalActionHeader('🚀 Copier + Ajouter aux playlists',
                actionTrack.artist + ' — ' + actionTrack.title + ' · dossier ' + dossier + ' · ' + (playlistIds.length + (newPlaylistName ? 1 : 0)) + ' playlist(s) · Station ' + getActionStationId()));
        } else if (data.message) {
            alert('Erreur : ' + data.message);
        }
    });
});

// Surveiller le journal d'action
// playlistTaskIds : tableau d'IDs de tâches playlist à surveiller séquentiellement
// ═══════════════════════════════════════════════════════════════════════
// PHASE 2 — Surveillance des logs dans le terminal push (Programmation)
// ═══════════════════════════════════════════════════════════════════════

var pushLogInterval = null;

// ═══ Hotfix 2026.11.21-B — journaux contextuels (vidage à chaque opération) ═══
// ═══ Hotfix 2026.11.21-B2 — titres de cartes harmonisés ═══
// Chaque opération (Copier / Ajouter PLS / Retirer PLS / Supprimer — unitaire,
// batch ou envoi combiné) démarre un journal propre :
//   1. les zones de journal non concernées sont vidées (aucune trace résiduelle) ;
//   2. le titre de la carte passe au format uniforme « Journal · <opération> : » ;
//   3. un en-tête horodaté est écrit dans la zone de l'opération et le poll du
//      log s'affiche sous cet en-tête.
// Au repos (changement de panneau ou de section), les titres reviennent au
// libellé neutre commun « Journal : ».
var _actionLogHeader = '';
var _pushLogHeader = '';
var _playlistLogHeader = '';

// Libellés neutres communs (harmonisation B2 — identiques dans les deux menus)
var _journalLabelDefault = 'Journal :';

function journalLabel(zone, texte) {
    // Titre de carte harmonisé : zone ∈ { push, playlist, action }
    var el = document.getElementById(zone + '_log_label');
    if (el && typeof texte === 'string') el.textContent = texte;
}

function resetJournalLabel(zone) {
    journalLabel(zone, _journalLabelDefault);
}

function journalActionHeader(type, details) {
    var now = new Date();
    var hh = ('0' + now.getHours()).slice(-2) + ':' +
             ('0' + now.getMinutes()).slice(-2) + ':' +
             ('0' + now.getSeconds()).slice(-2);
    return '═══ ' + type + (details ? ' · ' + details : '') + ' · ' + hh + ' ═══\n';
}

function viderJournaux(zoneActive) {
    // Hotfix 2026.11.21-B2 — vide les zones de journal non concernées par
    // l'opération en cours et ramène leurs titres de carte au libellé neutre.
    //   zoneActive 'push'    → l'opération écrit dans terminal_push_output ;
    //                          la carte playlist est vidée et son label ramené
    //                          au neutre (elle sera réécrite immédiatement si
    //                          l'envoi combiné comporte une phase playlist) ;
    //   zoneActive 'action'  → l'opération écrit dans terminal_action_output (Explorateur) ;
    //   zoneActive ''        → repos : tout est vidé et ramené au libellé neutre.
    var tAction = document.getElementById('terminal_action_output');
    var tPush = document.getElementById('terminal_push_output');
    var tPl = document.getElementById('terminal_playlist_output');
    if (tAction && zoneActive !== 'action') {
        tAction.textContent = '';
        _actionLogHeader = '';
        resetJournalLabel('action');
    }
    if (zoneActive !== 'push') {
        if (tPush) {
            tPush.textContent = '';
        }
        _pushLogHeader = '';
        resetJournalLabel('push');
    }
    // La carte playlist est vidée pour toute zone active autre que
    // « playlist » (elle n'a pas de zone propre : seule la phase playlist
    // d'un envoi combiné l'écrit, et elle réécrit son contenu de tête).
    if (tPl) {
        tPl.textContent = '';
    }
    _playlistLogHeader = '';
    resetJournalLabel('playlist');
}

function surveillerPushLog(taskId, header) {
    var logWrapper = document.getElementById('push_log_wrapper');
    var terminal = document.getElementById('terminal_push_output');
    if (logWrapper) logWrapper.style.display = 'block';
    if (!terminal) return;

    // Hotfix 2026.11.21-B — journal contextuel : en-tête + vidage de l'autre zone
    if (typeof header === 'string') _pushLogHeader = header;
    viderJournaux('push');
    terminal.textContent = _pushLogHeader + '⏳ En attente du worker Ubuntu...';

    if (pushLogInterval) clearInterval(pushLogInterval);

    pushLogInterval = setInterval(function() {
        fetch('/lire_log_push?task_id=' + taskId)
            .then(function(r) { return r.json(); })
            .then(function(data) {
                terminal.textContent = _pushLogHeader + '\n' + (data.log || '...');
                terminal.scrollTop = terminal.scrollHeight;

                if (data.statut === 'termine' || data.statut === 'erreur') {
                    clearInterval(pushLogInterval);
                    // Rafraîchir les playlists après l'opération
                    window.pushPlaylistsLoaded = false;
                    loadPushPlaylists();
                    if (typeof chargerPlaylistsCache === 'function') chargerPlaylistsCache();
                    // Re-fetch des badges PLS
                    _pushPreviewPlaylistsCache = {};
                    fetchBatchMediaPlaylists();
                }
            })
            .catch(function(err) {
                console.log('[surveillerPushLog] Erreur:', err);
            });
    }, 2000);
}

function surveillerActionLog(taskId, playlistTaskIds, header) {
    document.getElementById('action_log_wrapper').style.display = 'block';
    let terminal = document.getElementById('terminal_action_output');

    // Hotfix 2026.11.21-B — journal contextuel : en-tête + vidage de l'autre zone
    if (typeof header === 'string') _actionLogHeader = header;
    viderJournaux('action');

    // Normaliser en tableau
    if (!Array.isArray(playlistTaskIds)) {
        playlistTaskIds = playlistTaskIds ? [playlistTaskIds] : [];
    }

    // Si pas de tâche de copie mais des tâches playlist → surveiller directement les playlists
    if (!taskId && playlistTaskIds.length > 0) {
        let nbPl = playlistTaskIds.length;
        terminal.textContent = _actionLogHeader + 'Titre déjà dans AzuraCast. Ajout à ' + nbPl + ' playlist(s) en cours...';
        surveillerPlaylistActionLogChain(playlistTaskIds, '');
        return;
    }

    terminal.textContent = _actionLogHeader + '⏳ En attente du worker Ubuntu...';
    if (actionLogInterval) clearInterval(actionLogInterval);

    actionLogInterval = setInterval(function() {
        fetch('/lire_log_push?task_id=' + taskId)
            .then(function(r) { return r.json(); })
            .then(function(data) {
                document.getElementById('terminal_action_output').textContent = _actionLogHeader + '\n' + (data.log || '...');
                if (data.statut === 'termine' || data.statut === 'erreur') {
                    // v2.7 — marquage IN_AZURACAST renvoyé par /lire_log_push (radiodb.songs)
                    if (data.marquage && data.marquage.updated > 0) {
                        data.log = (data.log || '') + '\n🏷️ ' + data.marquage.updated + ' titre(s) marqué(s) IN_AZURACAST dans RadioDJ.';
                        document.dispatchEvent(new CustomEvent('azura:marked', { detail: { paths: data.marquage.paths || [] } }));
                    }
                    if (data.statut === 'termine' && actionTrack) {
                        // Ne marquer IN_AZURACAST que si la copie a réussi (au moins 1 copié, 0 erreur)
                        let logText = data.log || '';
                        let matchCopie = logText.match(/(\d+)\s+copié\(s\)/);
                        let matchErreur = logText.match(/(\d+)\s+erreur\(s\)/);
                        let nbCopies = matchCopie ? parseInt(matchCopie[1]) : 0;
                        let nbErreurs = matchErreur ? parseInt(matchErreur[1]) : 0;
                        if (nbCopies > 0 && nbErreurs === 0) {
                            actionTrack.inAzura = true;
                            document.getElementById('action_track_badge').innerHTML = AzuraFlags.getBadgeHTML(actionTrack.comments || 'AZURA_PUSHED_S6_S7');
                        }
                    }
                    if (playlistTaskIds.length > 0) {
                        // Surveiller les tâches playlist séquentiellement
                        let prefixCopie = data.log || '';
                        if (prefixCopie) prefixCopie += '\n\n── Playlists ──\n';
                        surveillerPlaylistActionLogChain(playlistTaskIds, prefixCopie);
                    }
                    clearInterval(actionLogInterval);
                    // Auto-sync : rafraîchir les playlists, dossiers et cache après chaque opération
                    window.actionPlaylistsLoaded = false;
                    window.pushPlaylistsLoaded = false;
                    loadActionFolders();
                    loadActionPlaylists();
                    loadPushPlaylists();
                    if (typeof chargerPlaylistsCache === 'function') chargerPlaylistsCache();
                }
            });
    }, 2000);
}

// Chaîne la surveillance de plusieurs tâches playlist, une par une
// remainingIds : tableau d'IDs restant à surveiller
// prefixLog : texte à afficher avant le log de la playlist courante
function surveillerPlaylistActionLogChain(remainingIds, prefixLog) {
    if (remainingIds.length === 0) return;

    let currentId = remainingIds[0];
    let nextIds = remainingIds.slice(1);
    let accumulatedLog = prefixLog || '';
    let terminal = document.getElementById('terminal_action_output');

    let interval = setInterval(function() {
        fetch('/lire_log_playlist?task_id=' + currentId)
            .then(function(r) { return r.json(); })
            .then(function(data) {
                terminal.textContent = _actionLogHeader + accumulatedLog + (data.log || '...');
                terminal.scrollTop = terminal.scrollHeight;
                if (data.statut === 'termine' || data.statut === 'erreur') {
                    clearInterval(interval);
                    // Archiver le log de cette playlist
                    accumulatedLog += (data.log || '') + '\n';
                    if (nextIds.length > 0) {
                        // Passer à la playlist suivante
                        accumulatedLog += '\n── Playlist suivante (tâche #' + nextIds[0] + ') ──\n';
                        surveillerPlaylistActionLogChain(nextIds, accumulatedLog);
                    } else {
                        // Toutes les playlists sont terminées
                        terminal.textContent = _actionLogHeader + accumulatedLog;
                        terminal.scrollTop = terminal.scrollHeight;
                    }
                    // Auto-sync après chaque playlist terminée
                    window.actionPlaylistsLoaded = false;
                    window.pushPlaylistsLoaded = false;
                    loadActionPlaylists();
                    loadPushPlaylists();
                    loadActionFolders();
                    if (typeof chargerPlaylistsCache === 'function') chargerPlaylistsCache();
                }
            });
    }, 2000);
}

// Fonction conservée pour compatibilité (appel unique de playlist)
function surveillerPlaylistActionLog(taskId) {
    surveillerPlaylistActionLogChain([taskId], '');
}

// ── Évolution majeure : charger la liste des stations depuis config.json ──
function loadStationsList() {
    fetch('/api/azuracast/stations?t=' + Date.now())
        .then(function(r) { return r.json(); })
        .then(function(data) {
            // Construire le HTML des options une seule fois
            let optionsHtml = '';
            if (!data.stations || data.stations.length === 0) {
                // Hotfix 2026.11.21-C — plus d'option fantôme station 7 : liste vide
                // explicite → les actions seront refusées jusqu'à sélection valide.
                optionsHtml = '<option value="">— Aucune station —</option>';
            } else {
                // Hotfix 2026.11.21-C — défaut = default_station_id de la config,
                // sinon la première station de la liste (plus de 7 implicite).
                let defaultId = data.default_station_id;
                if (!defaultId) {
                    defaultId = data.stations[0].id;
                    console.warn('[stations] default_station_id absent de la config — présélection de la première station (' + defaultId + ')');
                }
                data.stations.forEach(function(s) {
                    let selected = (s.id === defaultId) ? ' selected' : '';
                    optionsHtml += '<option value="' + s.id + '"' + selected + '>'
                                 + s.nom + '</option>';
                });
            }
            // Appliquer aux deux sélecteurs : zone d'envoi ET Action AzuraCast (explorateur)
            let pushSel = document.getElementById('push_station_cible');
            let actionSel = document.getElementById('action_station_cible');
            if (pushSel) pushSel.innerHTML = optionsHtml;
            if (actionSel) actionSel.innerHTML = optionsHtml;
            // Phase 1.5 — synchroniser aussi le mini-sélecteur sticky
            let stickySel = document.getElementById('sticky_station_select');
            if (stickySel) stickySel.innerHTML = optionsHtml;
            // Déclencher le rechargement des playlists/dossiers pour la station par défaut
            reloadPlaylistsAndFoldersForStation();
            majIndicateurCibleAction(); // Hotfix 2026.11.21-C — badge de divergence
        })
        .catch(function(err) {
            console.error('loadStationsList:', err);
            ['push_station_cible', 'action_station_cible'].forEach(function(id) {
                var el = document.getElementById(id);
                if (el) el.innerHTML = '<option value="">— Erreur chargement stations —</option>';
            });
            console.error('[stations] chargement impossible — les actions seront refusées tant qu\'aucune station n\'est résolue'); // Hotfix 2026.11.21-C
        });
}

// Recharge les playlists et dossiers pour la station actuellement sélectionnée
// (utilisé au chargement initial pour initialiser toutes les UI d'un coup)
function reloadPlaylistsAndFoldersForStation() {
    // Forcer le rechargement même si déjà "loaded"
    window.actionPlaylistsLoaded = false;
    window.pushPlaylistsLoaded = false;
    loadActionFolders();
    loadActionPlaylists();
    loadPushFolders();
    loadPushPlaylists();
    if (typeof chargerPlaylistsCache === 'function') chargerPlaylistsCache();
}

// Recharge UNIQUEMENT la partie "Action AzuraCast" (explorateur) quand l'utilisateur
// change la station dans ce panneau. La zone d'envoi reste sur sa propre station.
function reloadActionPanelForStation() {
    console.log('[reloadActionPanelForStation] Station changed to ' + getActionStationId());
    window.actionPlaylistsLoaded = false;
    loadActionFolders();
    loadActionPlaylists();
}

// Recharge UNIQUEMENT la partie "Envoi RadioDJ → AzuraCast" quand l'utilisateur
// change la station d'envoi. L'Action AzuraCast reste sur sa propre station.
function reloadPushPanelForStation() {
    console.log('[reloadPushPanelForStation] Station changed to ' + getPushStationId());
    window.pushPlaylistsLoaded = false;
    loadPushFolders();
    loadPushPlaylists();
    if (typeof chargerPlaylistsCache === 'function') chargerPlaylistsCache();
}

// Écouteur : quand on change la station d'envoi, recharger UNIQUEMENT
// les playlists + dossiers de la zone d'envoi (sans perturber l'Action AzuraCast de l'explorateur)
// + re-fetch des badges PLS + sync avec le sélecteur sticky
(function bindStationChangeListener() {
    let sel = document.getElementById('push_station_cible');
    if (!sel) return;
    sel.addEventListener('change', function() {
        console.log('[push_station_cible] Change event fired, new value=' + this.value);
        reloadPushPanelForStation();
        // Phase 1.5 — re-fetch des badges PLS pour la nouvelle station
        _pushPreviewPlaylistsCache = {};
        // Réinitialiser les badges (retirer le marquage enriched)
        document.querySelectorAll('td[data-col="azuracast"]').forEach(function(cell) {
            cell.removeAttribute('data-pl-enriched');
        });
        fetchBatchMediaPlaylists();
        majIndicateurCibleAction(); // Hotfix 2026.11.21-C — badge de divergence
    });
})();

// Écouteur : quand on change de station cible dans le panneau Action AzuraCast (explorateur),
// recharger UNIQUEMENT les dossiers + playlists de ce panneau — sans impacter la zone d'envoi.
(function bindActionStationChangeListener() {
    let sel = document.getElementById('action_station_cible');
    if (!sel) return;
    sel.addEventListener('change', function() {
        console.log('[action_station_cible] Change event fired, new value=' + this.value);
        reloadActionPanelForStation();
        majIndicateurCibleAction(); // Hotfix 2026.11.21-C — badge de divergence
    });
})();

loadStationsList();

// ── Diagnostic multi-station : affiche les stations détectées côté backend ──
function loadSyncAzuraDiagnostic() {
    let diagEl = document.getElementById('sync_azura_stations_diag');
    if (!diagEl) return;
    fetch('/api/azuracast/diagnostic?t=' + Date.now())
        .then(function(r) { return r.json(); })
        .then(function(data) {
            if (data.status !== 'ok') {
                diagEl.innerHTML = '<span class="text-danger">⚠ Erreur diagnostic : ' + (data.message || '?') + '</span>';
                return;
            }
            let nb = data.nombre_stations;
            let noms = (data.stations_detectees || [])
                .map(function(s) { return 'S' + s.id; })
                .join(', ');
            let cfgExists = data.config_json_exists;
            let cfgPath = data.config_json_path;
            let azuraOk = data.azura_section_present;

            if (!cfgExists) {
                diagEl.innerHTML =
                    '<span class="text-danger">❌ config.json INTROUVABLE</span> ' +
                    '<span class="text-muted">(' + cfgPath + ')</span><br>' +
                    '<span class="text-warning">→ Le backend retombe sur le fallback [7] seul.</span>';
                return;
            }
            if (!azuraOk) {
                diagEl.innerHTML =
                    '<span class="text-warning">⚠ config.json présent mais SANS section "azuracast"</span><br>' +
                    '<span class="text-muted">Clés trouvées : ' + (data.config_keys.join(', ') || 'aucune') + '</span><br>' +
                    '<span class="text-warning">→ Ajoute la section "azuracast.stations" avec les stations 6 et 7.</span>';
                return;
            }
            if (nb < 2) {
                diagEl.innerHTML =
                    '<span class="text-warning">⚠ ' + nb + ' station(s) détectée(s) : ' + noms + '</span><br>' +
                    '<span class="text-muted">Station 6 manquante — vérifie config.json côté Windows.</span>';
                return;
            }
            // Cas nominal
            diagEl.innerHTML =
                '<span class="text-success">✓ ' + nb + ' stations détectées : ' + noms + '</span>';
        })
        .catch(function(err) {
            diagEl.innerHTML = '<span class="text-danger">⚠ Erreur réseau diagnostic : ' + err + '</span>';
        });
}
loadSyncAzuraDiagnostic();

// ══════════════════════════════════════════════════════
// AZURACAST : CACHE PLAYLISTS (LECTURE DEPUIS SQL)
// ══════════════════════════════════════════════════════

var azuraPlaylistsBody = document.getElementById('azura_playlists_body');
var azuraCacheDate = document.getElementById('azura_playlists_cache_date');

function chargerPlaylistsCache() {
    let sid = getPushStationId();
    if (sid === null) return; // Hotfix 2026.11.21-C — station non résolue, pas de fetch
    fetch('/api/azuracast/playlists?t=' + Date.now() + '&station_id=' + sid)
        .then(function(r) {
            if (!r.ok) throw new Error('HTTP ' + r.status);
            return r.json();
        })
        .then(function(playlists) {
            // Diagnostic : vérifier si la réponse contient station_id
            let missingStationId = Array.isArray(playlists) && playlists.length > 0
                && !playlists[0].hasOwnProperty('station_id');
            if (missingStationId) {
                console.warn('[AzuraCast] Cache playlists sans colonne station_id — '
                           + 'relancez une "Sync complète AzuraCast" depuis l\'onglet Maintenance '
                           + 'pour déclencher la migration SQL.');
            }
            // Garde : l'API peut retourner un objet erreur au lieu d'un tableau
            if (!Array.isArray(playlists)) {
                let detail = '';
                if (playlists && playlists.error) detail = playlists.error;
                else if (playlists && playlists.message) detail = playlists.message;
                console.warn('[AzuraCast] Réponse playlists inattendue :', playlists);
                azuraPlaylistsBody.innerHTML = '<tr><td colspan="8" class="text-center text-muted p-2 small">'
                    + 'Erreur serveur : ' + (detail || 'réponse inattendue') + '</td></tr>';
                return;
            }
            // Mettre à jour le badge de filtre dans le titre
            let filterBadge = document.getElementById('azura_playlists_station_filter');
            if (filterBadge) {
                filterBadge.textContent = 'Station ' + sid;
                filterBadge.className = 'badge ms-1';
                // Couleur distincte par station
                if (sid === 6) {
                    filterBadge.classList.add('bg-warning', 'text-dark');
                } else if (sid === 7) {
                    filterBadge.classList.add('bg-primary');
                } else {
                    filterBadge.classList.add('bg-secondary');
                }
            }

            if (!playlists || playlists.length === 0) {
                azuraPlaylistsBody.innerHTML = '<tr><td colspan="8" class="text-center text-muted p-2 small">' +
                    'Aucune playlist en cache pour la station ' + sid + '. Lancez une "Sync complète" depuis l\'onglet Maintenance.</td></tr>';
                azuraCacheDate.textContent = 'Cache vide (station ' + sid + ')';
                return;
            }

            azuraPlaylistsBody.innerHTML = '';
            let dateStr = '';

            playlists.forEach(function(pl) {
                if (pl.date_sync && !dateStr) dateStr = pl.date_sync;

                let typeLabel = {
                    'default': 'Standard',
                    'scheduled': 'Programmée',
                    'once_per_x_songs': '1/X titres',
                    'once_per_x_minutes': '1/X min',
                    'custom': 'Custom'
                }[pl.type] || pl.type;

                let orderLabel = pl.order === 'shuffle' ? 'Aléa.' : 'Séq.';

                // Badge de station (S6 = orange, S7 = bleu)
                let stationBadge;
                if (pl.station_id === 6) {
                    stationBadge = '<span class="badge bg-warning text-dark" title="Station 6">S6</span>';
                } else if (pl.station_id === 7) {
                    stationBadge = '<span class="badge bg-primary" title="Station 7">S7</span>';
                } else if (pl.station_id) {
                    stationBadge = '<span class="badge bg-secondary" title="Station ' + pl.station_id + '">S' + pl.station_id + '</span>';
                } else {
                    // station_id absent = cache pré-multi-station ou migration pas encore faite
                    stationBadge = '<span class="badge bg-light text-muted border" title="Cache pré-multi-station — relancez une Sync complète" '
                                 + 'style="cursor:help">? <small>(re-sync)</small></span>';
                }

                let row = '<tr>'
                    + '<td class="small">' + pl.id + '</td>'
                    + '<td class="small fw-bold">' + pl.name + '</td>'
                    + '<td class="text-center">' + stationBadge + '</td>'
                    + '<td class="small">' + typeLabel + '</td>'
                    + '<td class="small">' + orderLabel + '</td>'
                    + '<td class="small text-center">' + pl.nb_tracks + '</td>'
                    + '<td class="small text-center">' + formatDurationLong(pl.total_duration) + '</td>'
                    + '<td class="text-center">' + (pl.is_enabled
                        ? '<span class="badge bg-success">ON</span>'
                        : '<span class="badge bg-secondary">OFF</span>') + '</td>'
                    + '</tr>';
                azuraPlaylistsBody.innerHTML += row;
            });

            azuraCacheDate.textContent = dateStr
                ? 'Sync: ' + dateStr.substring(0, 16)
                : 'Date inconnue';
        })
        .catch(function(err) {
            let msg = 'Erreur de chargement du cache.';
            if (err && err.message) msg += ' (' + err.message + ')';
            azuraPlaylistsBody.innerHTML = '<tr><td colspan="8" class="text-center text-danger p-2 small">' +
                msg + '</td></tr>';
        });
}

// ── Charger les playlists existantes dans les sélecteurs dynamiques ──
// Stocke le HTML des options pour pouvoir peupler de nouveaux sélecteurs
var _pushPlaylistOptionsHtml = '<option value="">-- Aucune --</option>';
var _pushPlaylistCounter = 0;
var _actionPlaylistOptionsHtml = '<option value="">-- Aucune --</option>';
var _actionPlaylistCounter = 0;

function loadPushPlaylists() {
    let sid = getPushStationId();
    if (sid === null) return; // Hotfix 2026.11.21-C — station non résolue, pas de fetch
    console.log('[loadPushPlaylists] Fetching playlists for station_id=' + sid);
    fetch('/api/azuracast/playlists?t=' + Date.now() + '&station_id=' + sid)
        .then(function(r) { return r.json(); })
        .then(function(playlists) {
            // Construire le HTML des options (sans l'option "nouvelle" qui est gérée séparément)
            var html = '<option value="">-- Aucune --</option>';
            if (Array.isArray(playlists) && playlists.length > 0) {
                playlists.forEach(function(pl) {
                    html += '<option value="' + pl.id + '" title="' + pl.name + '">' + pl.name + ' (' + pl.nb_tracks + ' titres)</option>';
                });
            }
            _pushPlaylistOptionsHtml = html;
            window.pushPlaylistsLoaded = true;
            console.log('[loadPushPlaylists] Got ' + (Array.isArray(playlists) ? playlists.length : 0) + ' playlists for station ' + sid);
            // Mettre à jour TOUS les <select> existants (pas seulement le template)
            var existingSelects = document.querySelectorAll('#push_playlist_container .push-playlist-select');
            console.log('[loadPushPlaylists] Updating ' + existingSelects.length + ' existing <select> elements');
            existingSelects.forEach(function(sel) {
                sel.innerHTML = _pushPlaylistOptionsHtml;
                // Ne pas restaurer la sélection : changement de station = IDs différents
            });
            // Ajouter une première ligne vide
            var container = document.getElementById('push_playlist_container');
            if (container && container.children.length === 0) {
                addPushPlaylistRow();
            }
            // Phase 18 (V5) — les sélections des lignes ont été réinitialisées
            // (changement de station) → rafraîchir le libellé du bouton combiné.
            try { updateBoutonCopierCombine(); } catch (_e) { /*silencieux*/ }
            // NOTE : on ne modifie PAS _actionPlaylistOptionsHtml ici —
            // l'Action panel a son propre sélecteur de station (action_station_cible)
            // et sa propre fonction loadActionPlaylists() qui gère ses options.
        })
        .catch(function() {
            _pushPlaylistOptionsHtml = '<option value="">-- Erreur de chargement --</option>';
            // Mettre à jour les <select> existants même en cas d'erreur
            document.querySelectorAll('#push_playlist_container .push-playlist-select').forEach(function(sel) {
                sel.innerHTML = _pushPlaylistOptionsHtml;
            });
            // NOTE : on ne modifie PAS _actionPlaylistOptionsHtml ici (voir commentaire plus haut)
            if (document.getElementById('push_playlist_container').children.length === 0) {
                addPushPlaylistRow();
            }
        });
}

// Ajouter une ligne de sélecteur de playlist (Push)
function addPushPlaylistRow() {
    var container = document.getElementById('push_playlist_container');
    if (!container) return;
    _pushPlaylistCounter++;
    var rowId = 'push_pl_row_' + _pushPlaylistCounter;
    
    var row = document.createElement('div');
    row.className = 'row g-1 mb-1 push-playlist-row';
    row.id = rowId;
    row.innerHTML = 
        '<div class="col">' +
            '<select class="form-select form-select-sm push-playlist-select" data-row-id="' + rowId + '">' +
                _pushPlaylistOptionsHtml +
            '</select>' +
            '<div class="select-display" id="' + rowId + '_display"></div>' +
        '</div>' +
        '<div class="col-auto">' +
            '<button type="button" class="btn btn-outline-danger btn-sm py-0 px-2" ' +
                    'onclick="removePushPlaylistRow(\'' + rowId + '\')" title="Retirer">✕</button>' +
        '</div>';
    container.appendChild(row);
    
    // Attacher l'événement change pour afficher le texte complet
    var sel = row.querySelector('select');
    var display = row.querySelector('.select-display');
    sel.addEventListener('change', function() {
        var opt = sel.options[sel.selectedIndex];
        display.textContent = opt && opt.value ? opt.text : '';
        // Phase 18 (V5) — libellé dynamique du bouton combiné (panneau Copier)
        try { updateBoutonCopierCombine(); } catch (_e) { /*silencieux*/ }
    });
}

// Retirer une ligne de sélecteur de playlist (Push)
function removePushPlaylistRow(rowId) {
    var row = document.getElementById(rowId);
    if (row) row.remove();
    // Phase 18 (V5) — libellé dynamique du bouton combiné (panneau Copier)
    try { updateBoutonCopierCombine(); } catch (_e) { /*silencieux*/ }
}

// Collecter les IDs de playlists sélectionnées (Push) — version dynamique
function getPushPlaylistIds() {
    var ids = [];
    var selects = document.querySelectorAll('#push_playlist_container .push-playlist-select');
    selects.forEach(function(sel) {
        var v = sel.value;
        if (v && v !== '__new__' && v !== '') {
            ids.push(parseInt(v));
        }
    });
    return ids;
}

// Ajouter une ligne de sélecteur de playlist (Action sur 1 titre)
function addActionPlaylistRow() {
    var container = document.getElementById('action_playlist_container');
    if (!container) return;
    _actionPlaylistCounter++;
    var rowId = 'action_pl_row_' + _actionPlaylistCounter;
    
    var row = document.createElement('div');
    row.className = 'row g-1 mb-1 action-playlist-row';
    row.id = rowId;
    row.innerHTML = 
        '<div class="col">' +
            '<select class="form-select form-select-sm action-playlist-select" data-row-id="' + rowId + '">' +
                _actionPlaylistOptionsHtml +
            '</select>' +
            '<div class="select-display" id="' + rowId + '_display"></div>' +
        '</div>' +
        '<div class="col-auto">' +
            '<button type="button" class="btn btn-outline-danger btn-sm py-0 px-2" ' +
                    'onclick="removeActionPlaylistRow(\'' + rowId + '\')" title="Retirer">✕</button>' +
        '</div>';
    container.appendChild(row);
    
    var sel = row.querySelector('select');
    var display = row.querySelector('.select-display');
    sel.addEventListener('change', function() {
        var opt = sel.options[sel.selectedIndex];
        display.textContent = opt && opt.value ? opt.text : '';
    });
}

// Retirer une ligne de sélecteur de playlist (Action)
function removeActionPlaylistRow(rowId) {
    var row = document.getElementById(rowId);
    if (row) row.remove();
}

// Collecter les IDs de playlists sélectionnées (Action)
function getActionPlaylistIds() {
    var ids = [];
    var selects = document.querySelectorAll('#action_playlist_container .action-playlist-select');
    selects.forEach(function(sel) {
        var v = sel.value;
        if (v && v !== '') {
            ids.push(parseInt(v));
        }
    });
    return ids;
}

// Type / ordre de lecture pour la création d'une nouvelle playlist (panneau Action)
function getActionNewPlaylistType() {
    var sel = document.getElementById('action_playlist_type');
    return (sel && sel.value) ? sel.value : 'default';
}
function getActionNewPlaylistOrder() {
    var sel = document.getElementById('action_playlist_order');
    return (sel && sel.value) ? sel.value : 'shuffle';
}

// Boutons "Ajouter une playlist"
document.getElementById('btn_add_push_playlist').addEventListener('click', addPushPlaylistRow);
document.getElementById('btn_add_action_playlist').addEventListener('click', addActionPlaylistRow);

// Champ "Ou nouvelle playlist" (panneau Action) → affiche Type/Lecture (miroir du Push)
var actionNewPlNameEl = document.getElementById('action_new_playlist_name');
if (actionNewPlNameEl) {
    actionNewPlNameEl.addEventListener('input', function() {
        var typeCol = document.getElementById('action_new_playlist_type_col');
        var orderCol = document.getElementById('action_new_playlist_order_col');
        var show = this.value.trim() !== '';
        if (typeCol) typeCol.style.display = show ? '' : 'none';
        if (orderCol) orderCol.style.display = show ? '' : 'none';
    });
}

// Quand on choisit "Créer nouvelle playlist" (géré par le champ texte)
document.getElementById('push_new_playlist_name').addEventListener('input', function() {
    var typeCol = document.getElementById('push_new_playlist_type_col');
    var orderCol = document.getElementById('push_new_playlist_order_col');
    if (this.value.trim()) {
        if (typeCol) typeCol.style.display = '';
        if (orderCol) orderCol.style.display = '';
    } else {
        if (typeCol) typeCol.style.display = 'none';
        if (orderCol) orderCol.style.display = 'none';
    }
    // Phase 18 (V5) — la nouvelle playlist compte dans le libellé du bouton combiné
    try { updateBoutonCopierCombine(); } catch (_e) { /*silencieux*/ }
});

// Charger le cache et les dossiers au démarrage
chargerPlaylistsCache();
loadActionFolders();
loadPushPlaylists();

// ══════════════════════════════════════════════════════
// ZONE D'ENVOI RADIODJ → AZURACAST (AVEC CRÉATION PLAYLIST)
// ══════════════════════════════════════════════════════
var pushPreviewBody = document.getElementById('push_preview_body');
var pushPreviewWrapper = document.getElementById('push_preview_wrapper');
var pushLogWrapper = document.getElementById('push_log_wrapper');
var playlistLogWrapper = document.getElementById('playlist_log_wrapper');
var pushStats = document.getElementById('push_preview_stats');
var pushCount = document.getElementById('push_count');
var btnPreview = document.getElementById('btn_push_preview');
var btnEnvoyer = document.getElementById('btn_push_envoyer');
if (btnEnvoyer) btnEnvoyer.style.display = 'none';  // Masquer — remplacé par "🚀 Copier" dans la barre sticky
var terminalPush = document.getElementById('terminal_push_output');
var terminalPlaylist = document.getElementById('terminal_playlist_output');
var pushSelectAll = document.getElementById('push_select_all');
var pushSelectAllBottom = document.getElementById('push_select_all_bottom');

var pushCancelled = false;  // true quand l'utilisateur a demandé l'annulation

let currentPushTaskId = null;
let currentPlaylistTaskId = null;       // ID de la tâche playlist EN COURS de surveillance
let pendingPlaylistTaskIds = [];        // File d'attente des tâches playlist restantes
let playlistAccumulatedLog = '';        // Log cumulé de toutes les tâches playlist
let intervalPush = null;
let intervalPlaylist = null;

// ── Parsing M3U côté navigateur ──
let m3uPaths = [];

document.getElementById('push_m3u_fichier').addEventListener('change', function(e) {
    const file = e.target.files[0];
    if (!file) return;
    const reader = new FileReader();
    reader.onload = function(ev) {
        const lines = ev.target.result.split('\n');
        m3uPaths = [];
        lines.forEach(function(line) {
            line = line.trim();
            if (line && !line.startsWith('#')) {
                m3uPaths.push(line);
            }
        });
        document.getElementById('push_m3u_info').textContent =
            m3uPaths.length + " chemin(s) détecté(s) dans " + file.name;
    };
    reader.readAsText(file);
});

// Charger catégories/sous-catégories une fois le DOM et le monolithe prêts
// (loadCategories est exporté par le monolithe via window.loadCategories)
document.addEventListener('DOMContentLoaded', function() {
    if (window.loadCategories) {
        window.loadCategories('push_category_select', function(catId) {
            window.loadSubcategories(catId, 'push_subcategory_select');
        });
    }
    initColToggle();
});

function getPushMode() {
    var active = document.querySelector('#pushTabContent .tab-pane.active');
    if (!active) return 'assiste';
    if (active.id === 'push-bulk') return 'bulk';
    if (active.id === 'push-sql') return 'sql';
    if (active.id === 'push-m3u') return 'm3u';
    if (active.id === 'push-sheets') return 'sheets';
    if (active.id === 'push-manquants') return null;
    if (active.id === 'push-shazam') return 'shazam';
    if (active.id === 'push-animateurs') return 'animateurs';
    return 'assiste';
}

function updatePushCount() {
    var totalCoche = document.querySelectorAll('.push-checkbox:not(:disabled):checked').length;
    var inAzuraCoche = document.querySelectorAll('.push-checkbox:checked[data-in-azura="true"]').length;
    btnEnvoyer.disabled = window.pushSelectedFiles.length === 0;
    pushCount.textContent = window.pushSelectedFiles.length + " fichier(s) sélectionné(s).";

    // Phase 17 — activation contextuelle de la barre sticky (maquette UX v4,
    // même logique adaptative que l'explorateur) :
    //   Copier / Ajouter   → actifs dès qu'une sélection existe ;
    //   Retirer / Supprimer → uniquement si des titres cochés sont déjà dans AzuraCast.
    var bCopier = document.getElementById('btn_sticky_copier');
    var bAjouter = document.getElementById('btn_sticky_ajouter');
    var bRetirer = document.getElementById('btn_push_retire_playlist');
    var bSupprimer = document.getElementById('btn_push_supprimer');
    if (bCopier) bCopier.disabled = (totalCoche === 0);
    if (bAjouter) bAjouter.disabled = (totalCoche === 0);
    if (bRetirer) bRetirer.disabled = (inAzuraCoche === 0);
    if (bSupprimer) bSupprimer.disabled = (inAzuraCoche === 0);

    // Lot 2026.11.30-A — R2/R4/R5 contextuels :
    //   Déplacer → au moins 1 titre coché déjà dans AzuraCast ;
    //   Vider    → dès qu'une prévisualisation est affichée (playlist entière,
    //              indépendant de la sélection cochée) ;
    //   Renommer → exactement 1 titre coché déjà dans AzuraCast (décision
    //              exploitant 30/11 : renommage multiple = risqué, interdit).
    var bDeplacer = document.getElementById('btn_sticky_deplacer');
    var bVider = document.getElementById('btn_sticky_vider');
    var bRenommer = document.getElementById('btn_sticky_renommer');
    var nbLignesPreview = document.querySelectorAll('#push_preview_body tr').length;
    if (bDeplacer) bDeplacer.disabled = (inAzuraCoche === 0);
    if (bVider) bVider.disabled = (nbLignesPreview === 0);
    if (bRenommer) bRenommer.disabled = (inAzuraCoche !== 1);

    // Sélection modifiée → rafraîchir les panneaux R2/R5 s'ils sont affichés
    // (même logique que le panneau Supprimer ci-dessus).
    var pDepl = document.getElementById('panel-deplacer');
    if (pDepl && pDepl.classList.contains('active') && typeof majPanelDeplacerPush === 'function') {
        try { majPanelDeplacerPush(false); } catch (_e) { /*silencieux*/ }
    }
    var pRen = document.getElementById('panel-renommer');
    if (pRen && pRen.classList.contains('active') && typeof majPanelRenommerPush === 'function') {
        try { majPanelRenommerPush(); } catch (_e) { /*silencieux*/ }
    }

    // Phase 17 — sélection modifiée → réinitialiser la double confirmation
    // de suppression et rafraîchir le panneau s'il est affiché.
    var pSup = document.getElementById('panel-supprimer');
    if (pSup && pSup.classList.contains('active') && typeof remplirPanelSupprimer === 'function') {
        try { remplirPanelSupprimer(); } catch (_e) { /*silencieux*/ }
    } else {
        var confSup = document.getElementById('push_confirm_supprimer');
        if (confSup) confSup.checked = false;
        majBoutonSupprimerGo();
    }

    // Phase 18 (V5) — compteurs de transparence du panneau Ajouter :
    // combien de titres cochés sont déjà dans AzuraCast (ajout direct)
    // et combien seront d'abord copiés (vers le dossier rappelé).
    var cDeja = document.querySelectorAll('#panel-ajouter [data-count-deja]');
    var cNonAzura = document.querySelectorAll('#panel-ajouter [data-count-nonazura]');
    cDeja.forEach(function(el) { el.textContent = inAzuraCoche; });
    cNonAzura.forEach(function(el) { el.textContent = (totalCoche - inAzuraCoche); });
    try { updateRappelDossierAjouter(); } catch (_e) { /*silencieux*/ }

    // Phase 1.5 — après rendu du push preview, fetch les playlists des titres AZURA
    fetchBatchMediaPlaylists();
}

// ═══════════════════════════════════════════════════════════════════════
// PHASE 1.5 — Affichage des playlists AzuraCast dans le push preview
// ═══════════════════════════════════════════════════════════════════════

var _batchPlaylistsTaskId = null;

function fetchBatchMediaPlaylists() {
    // Collecter les song_ids des titres déjà dans AzuraCast
    var azuraCheckboxes = document.querySelectorAll('.push-checkbox[data-in-azura="true"]');
    if (azuraCheckboxes.length === 0) return;

    var songIds = [];
    azuraCheckboxes.forEach(function(cb) {
        var sid = cb.value;
        if (sid) songIds.push(parseInt(sid));
        // Ajouter spinner sur le badge
        var row = cb.closest('tr');
        if (row) {
            var badge = row.querySelector('td[data-col="azuracast"] span');
            if (badge && badge.textContent.indexOf('⏳') === -1) {
                badge.textContent = badge.textContent.trim() + ' ⏳';
            }
        }
    });
    if (songIds.length === 0) return;

    var stationId = getPushStationId();
    if (stationId === null) return; // Hotfix 2026.11.21-C — station non résolue, pas de fetch

    // Lancer la tâche batch
    fetch('/api/azura/batch/media_playlists', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ song_ids: songIds, station_id: stationId })
    })
    .then(function(res) { return res.json(); })
    .then(function(data) {
        if (data.status === 'pending' && data.task_id) {
            _batchPlaylistsTaskId = data.task_id;
            pollBatchMediaPlaylists(data.task_id);
        }
    })
    .catch(function(err) {
        console.log('[Phase 1.5] Erreur fetch batch playlists:', err);
    });
}

function pollBatchMediaPlaylists(taskId) {
    var attempts = 0;
    var maxAttempts = 60;

    function poll() {
        fetch('/lire_log_push?task_id=' + encodeURIComponent(taskId))
        .then(function(res) { return res.json(); })
        .then(function(data) {
            attempts++;
            if (data.log && data.log.indexOf('__RESULT__') !== -1) {
                var startIdx = data.log.indexOf('__RESULT__') + 9;
                var jsonStart = data.log.indexOf('{', startIdx);
                var jsonEnd = data.log.lastIndexOf('}');
                if (jsonStart >= 0 && jsonEnd > jsonStart) {
                    var jsonStr = data.log.substring(jsonStart, jsonEnd + 1);
                    try {
                        var result = JSON.parse(jsonStr);
                        renderPlaylistsInPreview(result.results || []);
                    } catch (e) {
                        console.log('[Phase 1.5] Erreur parsing:', e);
                    }
                }
                return;
            }
            if (data.statut === 'erreur') return;
            if (attempts < maxAttempts) setTimeout(poll, 2000);
        })
        .catch(function() {
            if (attempts < maxAttempts) setTimeout(poll, 2000);
        });
    }
    poll();
}

// Cache local des playlists par song_id
var _pushPreviewPlaylistsCache = {};

function renderPlaylistsInPreview(results) {
    results.forEach(function(item) {
        var songId = item.song_id;
        var playlists = item.playlists || [];

        _pushPreviewPlaylistsCache[songId] = playlists;

        // Trouver la cellule AzuraCast
        var checkbox = document.querySelector('.push-checkbox[value="' + songId + '"]');
        if (!checkbox) return;
        var row = checkbox.closest('tr');
        if (!row) return;
        var azuraCell = row.querySelector('td[data-col="azuracast"]');
        if (!azuraCell) return;

        // Vérifier si déjà enrichi
        if (azuraCell.getAttribute('data-pl-enriched') === '1') return;

        var badgeSpan = azuraCell.querySelector('span');
        if (!badgeSpan) return;

        // Retirer le spinner
        badgeSpan.textContent = badgeSpan.textContent.replace(' ⏳', '');

        // Retirer le title anglais (AZURA_PUSHED_S6_S7) mis par getBadgeHTML
        badgeSpan.removeAttribute('title');
        badgeSpan.removeAttribute('data-bs-toggle');

        if (playlists.length === 0) {
            azuraCell.setAttribute('data-pl-enriched', '1');
            return;
        }

        // Mettre le compteur + rendre cliquable
        var originalText = badgeSpan.textContent.trim();
        badgeSpan.textContent = originalText + ' · ' + playlists.length + ' PLS ▾';
        badgeSpan.style.cursor = 'pointer';
        badgeSpan.style.borderBottom = '2px solid #0dcaf0';

        // Créer la zone dépliable avec createElement (PAS innerHTML += qui détruit les listeners)
        var plExpand = document.createElement('div');
        plExpand.id = 'pl-expand-' + songId;
        plExpand.style.cssText = 'display:none; margin-top:4px; padding:3px; background:#f8f9fa; border-radius:4px; border:1px solid #dee2e6;';

        playlists.forEach(function(p) {
            var plDiv = document.createElement('div');
            var icon = p.is_folder_based ? '📁 ' : '🎵 ';
            var shortName = p.name.length > 18 ? p.name.substring(0, 16) + '…' : p.name;
            plDiv.textContent = icon + shortName + ' (ID ' + p.id + ')';
            plDiv.style.cssText = 'font-size:0.65em; white-space:nowrap; padding:1px 0;';
            plDiv.style.color = p.is_folder_based ? '#fd7e14' : '#0d6efd';
            plDiv.title = p.name + (p.is_folder_based ? ' (folder-based)' : '');
            plExpand.appendChild(plDiv);
        });

        // Ajouter avec appendChild (préserve les event listeners existants)
        azuraCell.appendChild(plExpand);

        // Toggle au clic (closure pour capturer les bonnes références)
        (function(span, expand) {
            span.onclick = function(e) {
                e.stopPropagation();
                expand.style.display = (expand.style.display === 'none') ? 'block' : 'none';
            };
        })(badgeSpan, plExpand);

        azuraCell.setAttribute('data-pl-enriched', '1');
    });
}

function synchroniserPushSelectAll(source) {
    pushSelectAll.checked = source.checked;
    pushSelectAllBottom.checked = source.checked;
    const checkboxes = document.querySelectorAll('.push-checkbox:not(:disabled)');
    window.pushSelectedFiles = [];
    checkboxes.forEach(function(cb) {
        cb.checked = source.checked;
        if (source.checked) {
            window.pushSelectedFiles.push({
                path: cb.dataset.path,
                artist: cb.dataset.artist,
                title: cb.dataset.title,
                inAzura: cb.dataset.inAzura === 'true'
            });
        }
    });
    updatePushCount();
}

// ── Helper partagé : rend la section manquants et sauvegarde dans le buffer ──
function _renderPushMissingSection(normalizedMissing, buffer) {
    var missingWrapper = document.getElementById('push_missing_wrapper');
    var missingCount = document.getElementById('push_missing_count');
    var missingList = document.getElementById('push_missing_list');
    var nbManquants = normalizedMissing.length;

    if (nbManquants > 0) {
        missingWrapper.style.display = 'block';
        missingCount.textContent = nbManquants + ' titre(s) absent(s) de la base RadioDJ — non copiables vers AzuraCast.';
        missingList.innerHTML = normalizedMissing.map(function(item) {
            var texte = escapeHtml(item.display);
            return '<div class="d-flex align-items-center justify-content-between py-1 push-missing-line">' +
                   '<span class="push-missing-text" style="user-select: text; cursor: text;" ' +
                   'ondblclick="(function(el){var r=document.createRange();r.selectNodeContents(el);' +
                   'var s=window.getSelection();s.removeAllRanges();s.addRange(r);})(this)">' +
                   texte + '</span>' +
                   '<button class="btn btn-sm btn-link text-muted p-0 ms-2 btn-copy-missing-line" ' +
                   'data-text="' + escapeHtml(item.display) + '" title="Copier">📋</button>' +
                   '</div>';
        }).join('');
        missingList.querySelectorAll('.btn-copy-missing-line').forEach(function(btn) {
            btn.addEventListener('click', function() {
                copierTexteSansClipboardAPI(btn.dataset.text, btn);
            });
        });
    } else {
        missingWrapper.style.display = 'none';
        if (missingList) missingList.innerHTML = '';
    }
    buffer.missingHTML = missingList ? missingList.innerHTML : '';
    buffer.missingCountText = missingCount ? missingCount.textContent : '';
    buffer._missingWrapperDisplay = missingWrapper ? missingWrapper.style.display : 'none';
}

// ── Peupler le push preview depuis résultats Shazam (appelé par shazam-animateurs.js) ──
function populatePushPreviewFromShazam(found, notFound, apiData) {
    var buffer = pushBuffers.shazam;
    var statusEl = document.getElementById('shazam_prefill_status');

    // Guard : ne pas écraser le DOM si l'utilisateur a quitté l'onglet Shazam
    if (getPushMode() !== 'shazam') {
        buffer._pendingResult = { found: found, notFound: notFound, apiData: apiData };
        return;
    }

    pushPreviewWrapper.style.display = 'block';
    pushPreviewBody.innerHTML = '';
    buffer.selectedFiles = [];
    pushSelectAll.checked = false;
    pushSelectAllBottom.checked = false;

    // S'assurer que la zone partagée est visible
    var _sp = document.getElementById('push_shared_params');
    if (_sp) _sp.style.display = '';

    var normalizedMissing = (notFound || []).map(function(item) {
        if (typeof item === 'string') {
            return {artist: '', title: '', annee: '', album: '', display: item};
        }
        return {
            artist: item.artist || '', title: item.title || '',
            annee: '', album: '',
            display: item.display || ((item.artist || '') + ' — ' + (item.title || ''))
        };
    });

    var nbTrouves = found ? found.length : 0;
    var nbManquants = normalizedMissing.length;
    var nbInAzura = 0;

    if (found && found.length > 0) {
        found.forEach(function(t) {
            var inAzura = (AzuraFlags.isInAzuracast(t.comments));
            if (inAzura) nbInAzura++;
            var statusIcon = '<span class="text-success" title="Match Shazam">✓</span>';
            var azuraBadge = AzuraFlags.getBadgeHTML(t.comments);
            var shazamSrc = (t._shazam_source || '');
            var src2 = shazamSrc.toLowerCase();
            var shazamBadge = (src2.includes('formulaire') || src2.includes('web') || src2.includes('programmeur') || src2.includes('animateur'))
                ? '<span class="badge" style="background:#0ea5e9;color:#fff;font-size:0.7em;padding:2px 6px;border-radius:4px;">VIA_WEB</span>'
                : (src2.includes('externe'))
                ? '<span class="badge" style="background:#f59e0b;color:#000;font-size:0.7em;padding:2px 6px;border-radius:4px;">SHAZAM_EXT</span>'
                : '<span class="badge-shazam badge-shazam-sm">VIA_SHAZAM</span>';
            var anneeCell = (t.year || '')
                ? '<span class="text-muted">' + escapeHtml(String(t.year)) + '</span>'
                : '<span class="text-muted">—</span>';
            var albumCell = (t.album || '')
                ? '<span class="text-muted">' + escapeHtml(t.album) + '</span>'
                : '<span class="text-muted">—</span>';
            var row = '<tr>'
                + '<td data-col="check"><input class="form-check-input push-checkbox" type="checkbox" '
                + 'value="' + (t.ID || '') + '" data-path="' + (t.path || '') + '" '
                + 'data-artist="' + escapeAttr(t.artist || '') + '" '
                + 'data-title="' + escapeAttr(t.title || '') + '" '
                + 'data-in-azura="' + (inAzura ? 'true' : 'false') + '"></td>'
                + '<td data-col="status" class="text-center">' + statusIcon + '</td>'
                + '<td data-col="artist" class="small"><button class="btn btn-sm btn-outline-secondary play-btn me-1" '
                + 'data-id="' + (t.ID || '') + '" data-artist="' + escapeAttr(t.artist || '') + '" '
                + 'data-title="' + escapeAttr(t.title || '') + '" title="Écouter">▶</button>'
                + (t.artist || '?') + ' - ' + (t.title || '?') + '</td>'
                + '<td data-col="annee" class="small text-center">' + anneeCell + '</td>'
                + '<td data-col="album" class="small">' + albumCell + '</td>'
                + '<td data-col="bpm" class="small text-center">' + (t.bpm || 0) + '</td>'
                + '<td data-col="duree" class="small text-center">' + formatDuration(t.duration) + '</td>'
                + '<td data-col="azuracast" class="text-center">' + azuraBadge + '</td>'
                + '<td data-col="shazam" class="text-center">' + shazamBadge + '</td>'
                + '</tr>';
            pushPreviewBody.innerHTML += row;
        });
        // Phase 17.1 — sécurité (remarque test 06/11/2026) : plus de pré-cochage
        // massif à l'affichage de la prévisualisation. La sélection démarre vide ;
        // les actions de masse (dont Supprimer) redeviennent opt-in via les cases
        // ou « Tout sélectionner ».
        pushSelectAll.checked = false;
        pushSelectAllBottom.checked = false;
        synchroniserPushSelectAll(pushSelectAll);
    }

    // Statut riche : total entrées + trouvés + absents
    var statsText = (apiData && apiData.total_shazam ? apiData.total_shazam + ' entrées · ' : '') +
        nbTrouves + ' trouvé(s)';
    if (nbInAzura > 0) statsText += ' · ' + nbInAzura + ' déjà dans AzuraCast';
    if (nbManquants > 0) statsText += ' · ' + nbManquants + ' absent(s) de RadioDJ';
    if (apiData && apiData.cancelled) {
        statsText = '[Annulé] ' + (apiData.processed || '?') + '/' + (apiData.total_shazam || '?') + ' traités — ' + statsText;
    }
    pushStats.textContent = statsText;
    if (statusEl) statusEl.textContent = statsText;

    buffer.previewHTML = pushPreviewBody.innerHTML;
    buffer.statsText = statsText;
    buffer._previewWrapperDisplay = 'block';

    _renderPushMissingSection(normalizedMissing, buffer);
    _applyColonnesFromBuffer(buffer);
    adaptColumnToggleToTab('shazam');

    setTimeout(function() {
        pushPreviewWrapper.scrollIntoView({behavior: 'smooth', block: 'nearest'});
    }, 100);
}


// ── Peupler le push preview depuis résultats Animateurs (appelé par shazam-animateurs.js) ──
function populatePushPreviewFromAnimateurs(found, notFound, apiData) {
    var buffer = pushBuffers.animateurs;
    var statusEl = document.getElementById('animateurs_prefill_status');

    // Guard : ne pas écraser le DOM si l'utilisateur a quitté l'onglet Animateurs
    if (getPushMode() !== 'animateurs') {
        buffer._pendingResult = { found: found, notFound: notFound, apiData: apiData };
        return;
    }

    pushPreviewWrapper.style.display = 'block';
    pushPreviewBody.innerHTML = '';
    buffer.selectedFiles = [];
    pushSelectAll.checked = false;
    pushSelectAllBottom.checked = false;

    // S'assurer que la zone partagée est visible
    var _sp = document.getElementById('push_shared_params');
    if (_sp) _sp.style.display = '';

    var normalizedMissing = (notFound || []).map(function(item) {
        if (typeof item === 'string') {
            return {artist: '', title: '', annee: '', album: '', display: item};
        }
        return {
            artist: item.artist || '', title: item.title || '',
            annee: '', album: '',
            display: item.display || ((item.artist || '') + ' — ' + (item.title || ''))
        };
    });

    var nbTrouves = found ? found.length : 0;
    var nbManquants = normalizedMissing.length;
    var nbInAzura = 0;

    if (found && found.length > 0) {
        found.forEach(function(t) {
            var inAzura = (AzuraFlags.isInAzuracast(t.comments));
            if (inAzura) nbInAzura++;
            var statusIcon = '<span class="text-success" title="Match Animateur">✓</span>';
            var azuraBadge = AzuraFlags.getBadgeHTML(t.comments);
            var shazamSrc = (t._shazam_source || '');
            var shazamBadge = (function(src) {
                var s = (src || '').toLowerCase();
                if (!s) return '<span class="text-muted" style="font-size:0.75rem">—</span>';
                if (s.includes('formulaire') || s.includes('programmeur'))
                    return '<span class="badge" style="background:#0ea5e9;color:#fff;font-size:0.7rem;padding:2px 6px;border-radius:4px;">📝 Formulaire</span>';
                if (s.includes('shazam'))
                    return '<span class="badge" style="background:#6366f1;color:#fff;font-size:0.7rem;padding:2px 6px;border-radius:4px;">♫ Shazam</span>';
                if (s.includes('recommandation'))
                    return '<span class="badge" style="background:#10b981;color:#fff;font-size:0.7rem;padding:2px 6px;border-radius:4px;">★ Reco</span>';
                if (s.includes('saisie') || s.includes('manuelle'))
                    return '<span class="badge" style="background:#f59e0b;color:#000;font-size:0.7rem;padding:2px 6px;border-radius:4px;">✏ Saisie</span>';
                return '<span class="badge" style="background:#6b7280;color:#fff;font-size:0.7rem;padding:2px 6px;border-radius:4px;">Autre</span>';
            })(shazamSrc);
            var anneeCell = (t.year || '')
                ? '<span class="text-muted">' + escapeHtml(String(t.year)) + '</span>'
                : '<span class="text-muted">—</span>';
            var albumCell = (t.album || '')
                ? '<span class="text-muted">' + escapeHtml(t.album) + '</span>'
                : '<span class="text-muted">—</span>';
            var row = '<tr>'
                + '<td data-col="check"><input class="form-check-input push-checkbox" type="checkbox" '
                + 'value="' + (t.ID || '') + '" data-path="' + (t.path || '') + '" '
                + 'data-artist="' + escapeAttr(t.artist || '') + '" '
                + 'data-title="' + escapeAttr(t.title || '') + '" '
                + 'data-in-azura="' + (inAzura ? 'true' : 'false') + '"></td>'
                + '<td data-col="status" class="text-center">' + statusIcon + '</td>'
                + '<td data-col="artist" class="small"><button class="btn btn-sm btn-outline-secondary play-btn me-1" '
                + 'data-id="' + (t.ID || '') + '" data-artist="' + escapeAttr(t.artist || '') + '" '
                + 'data-title="' + escapeAttr(t.title || '') + '" title="Écouter">▶</button>'
                + (t.artist || '?') + ' - ' + (t.title || '?') + '</td>'
                + '<td data-col="annee" class="small text-center">' + anneeCell + '</td>'
                + '<td data-col="album" class="small">' + albumCell + '</td>'
                + '<td data-col="bpm" class="small text-center">' + (t.bpm || 0) + '</td>'
                + '<td data-col="duree" class="small text-center">' + formatDuration(t.duration) + '</td>'
                + '<td data-col="azuracast" class="text-center">' + azuraBadge + '</td>'
                + '<td data-col="shazam" class="text-center">' + shazamBadge + '</td>'
                + '</tr>';
            pushPreviewBody.innerHTML += row;
        });
        // Phase 17.1 — sécurité (remarque test 06/11/2026) : plus de pré-cochage
        // massif à l'affichage de la prévisualisation. La sélection démarre vide ;
        // les actions de masse (dont Supprimer) redeviennent opt-in via les cases
        // ou « Tout sélectionner ».
        pushSelectAll.checked = false;
        pushSelectAllBottom.checked = false;
        synchroniserPushSelectAll(pushSelectAll);
    }

    // Statut riche : total entrées + matchés + absents + info sync VPS
    var statsText = (apiData && apiData.total_shazam ? apiData.total_shazam + ' entrées · ' : '') +
        nbTrouves + ' matché(s)';
    if (nbInAzura > 0) statsText += ' · ' + nbInAzura + ' déjà dans AzuraCast';
    if (nbManquants > 0) statsText += ' · ' + nbManquants + ' absent(s) de RadioDJ';
    if (apiData && apiData.cancelled) {
        statsText = '[Annulé] ' + (apiData.processed || '?') + '/' + (apiData.total_shazam || '?') + ' traités — ' + statsText;
    }
    if (apiData && apiData.sync_logs && apiData.sync_logs.length > 0) {
        statsText = '[Sync VPS OK] ' + statsText;
        console.log('[Animateurs] sync_logs:', apiData.sync_logs);
    }
    pushStats.textContent = statsText;
    if (statusEl) statusEl.textContent = statsText;

    buffer.previewHTML = pushPreviewBody.innerHTML;
    buffer.statsText = statsText;
    buffer._previewWrapperDisplay = 'block';

    _renderPushMissingSection(normalizedMissing, buffer);
    _applyColonnesFromBuffer(buffer);
    adaptColumnToggleToTab('animateurs');

    setTimeout(function() {
        pushPreviewWrapper.scrollIntoView({behavior: 'smooth', block: 'nearest'});
    }, 100);
}
window._onShazamMatchResult = populatePushPreviewFromShazam;
window._onAnimateursMatchResult = populatePushPreviewFromAnimateurs;
window.getPushMode = getPushMode;
console.log('[INIT-DEBUG] window._onShazamMatchResult + window._onAnimateursMatchResult + window.getPushMode assignés OK');

pushSelectAll.addEventListener('change', function() {
    synchroniserPushSelectAll(pushSelectAll);
});

pushSelectAllBottom.addEventListener('change', function() {
    synchroniserPushSelectAll(pushSelectAllBottom);
});

document.addEventListener('change', function(e) {
    if (!e.target.classList.contains('push-checkbox')) return;
    if (e.target.disabled) return;

    if (e.target.checked) {
        window.pushSelectedFiles.push({
            path: e.target.dataset.path,
            artist: e.target.dataset.artist,
            title: e.target.dataset.title,
            inAzura: e.target.dataset.inAzura === 'true'
        });
    } else {
        window.pushSelectedFiles = window.pushSelectedFiles.filter(function(f) {
            return f.path !== e.target.dataset.path;
        });
    }

    const total = document.querySelectorAll('.push-checkbox:not(:disabled)').length;
    const checked = document.querySelectorAll('.push-checkbox:not(:disabled):checked').length;
    const allChecked = total > 0 && checked === total;
    pushSelectAll.checked = allChecked;
    pushSelectAllBottom.checked = allChecked;
    updatePushCount();
});

// ── Prévisualisation ──
btnPreview.addEventListener('click', function() {
    let mode = getPushMode();

    // Le mode Google Sheet et Shazam ont leur propre bouton d'analyse
    if (mode === 'sheets') {
        document.getElementById('btn_push_sheets_preview').click();
        return;
    }
    if (mode === 'shazam') {
        document.getElementById('btn_shazam_prefill').click();
        return;
    }
    if (mode === 'animateurs') {
        document.getElementById('btn_animateurs_prefill').click();
        return;
    }

    let payload = { mode: mode };

    if (mode === 'assiste') {
        payload.artiste = document.getElementById('push_artiste').value;
        payload.titre = document.getElementById('push_titre').value;
        // Évolution 2b : champ Album (filtrage sur s.album)
        payload.album = document.getElementById('push_album').value;
        payload.bpm_min = document.getElementById('push_bpm_min').value;
        payload.bpm_max = document.getElementById('push_bpm_max').value;
        payload.annee_min = document.getElementById('push_annee_min').value;
        payload.annee_max = document.getElementById('push_annee_max').value;
        payload.limite = document.getElementById('push_limite').value || 10;
        payload.ordre = document.getElementById('push_ordre').value;
        payload.category_id = document.getElementById('push_category_select').value;
        payload.subcategory_id = document.getElementById('push_subcategory_select').value;
        payload.genre = document.getElementById('push_genre').value;
        payload.exclure_bpm_zero = document.getElementById('push_exclure_bpm_zero').checked;
        payload.date_added_apres = document.getElementById('push_date_added_apres').value;
        payload.poids_min = document.getElementById('push_poids_min').value;
        payload.note_min = document.getElementById('push_note_min').value;
        payload.play_count_mode = document.getElementById('push_play_count_mode').value;
        payload.pas_diffuse_jours = document.getElementById('push_pas_diffuse_jours').value;
    } else if (mode === 'sql') {
        payload.requete = document.getElementById('push_sql_textarea').value;
    } else if (mode === 'm3u') {
        if (m3uPaths.length > 0) {
            payload.chemins_m3u = m3uPaths;
        } else {
            payload.chemin_m3u = document.getElementById('push_m3u_chemin').value;
            if (!payload.chemin_m3u) {
                btnPreview.disabled = false;
                btnPreview.textContent = "🔍 Prévisualiser";
                alert("Sélectionnez un fichier M3U ou indiquez un chemin.");
                return;
            }
        }
    }

    btnPreview.disabled = true;
    btnPreview.textContent = "Analyse...";

    fetch('/api/push_preview', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
    })
    .then(function(r) { return r.json(); })
    .then(function(data) {
        btnPreview.disabled = false;
        btnPreview.textContent = "🔍 Prévisualiser";

        if (data.error) {
            pushPreviewWrapper.style.display = 'none';
            alert("Erreur : " + data.error);
            return;
        }

        // ── Gérer colonnes_disponibles : adapter filtres et toggle ──
        _adapterColonnesDisponibles(data.colonnes_disponibles);

        pushPreviewWrapper.style.display = 'block';
        pushPreviewBody.innerHTML = '';
        var activeBuffer = getActiveBuffer();
        if (activeBuffer) activeBuffer.selectedFiles = [];
        pushSelectAll.checked = false;
        pushSelectAllBottom.checked = false;
        document.getElementById('push_missing_wrapper').style.display = 'none';

        let nbDispo = 0, nbAbsent = 0;
        data.titres.forEach(function(t) {
            let absent = t._absent || false;
            if (absent) { nbAbsent++; } else { nbDispo++; }

            let statusIcon = absent
                ? '<span class="text-danger" title="Absent du disque">✗</span>'
                : '<span class="text-success" title="Disponible">✓</span>';

            let disabledAttr = absent ? 'disabled' : '';
            let rowClass = absent ? 'table-secondary' : '';

            let azuraBadge = AzuraFlags.getBadgeHTML(t.comments);
            let shazamBadge = !!t.in_shazam
                ? '<span class="badge-shazam badge-shazam-sm">VIA_SHAZAM</span>'
                : '';

            let inAzuraFlag = (AzuraFlags.isInAzuracast(t.comments)) ? 'true' : 'false';

            // ── Évolution 2b : afficher Année et Album depuis la DB (mode assisté)
            //    Pour le mode Google Sheet, c'est populatePushPreviewFromSheet()
            //    qui gère l'affichage (priorité _sheet_annee/_sheet_album).
            let anneeDisplay = (t.year || '').toString();
            let albumDisplay = (t.album || '').toString();
            let anneeCell = anneeDisplay
                ? '<span class="text-muted">' + escapeHtml(anneeDisplay) + '</span>'
                : '<span class="text-muted">—</span>';
            let albumCell = albumDisplay
                ? '<span class="text-muted">' + escapeHtml(albumDisplay) + '</span>'
                : '<span class="text-muted">—</span>';

            // ── Nouvelles colonnes : note, poids, play, ajouté, ID ──
            let ratingVal = (t.sm_rating || 0);
            let ratingStars = ratingVal > 0 ? '\u2605'.repeat(ratingVal) : '<span class="text-muted">0</span>';
            let weightVal = (t.sm_weight != null && t.sm_weight !== '') ? parseFloat(t.sm_weight).toFixed(1) : '<span class="text-muted">—</span>';
            let playVal = (t.play_count || 0);
            let playClass = playVal === 0 ? 'text-muted fw-bold' : 'text-muted';
            let dateAddedVal = '';
            if (t.date_added) {
                try {
                    let d = new Date(t.date_added);
                    if (!isNaN(d.getTime())) {
                        dateAddedVal = ('0' + d.getDate()).slice(-2) + '/' + ('0' + (d.getMonth()+1)).slice(-2) + '/' + d.getFullYear();
                    }
                } catch(e) {}
            }
            let dateAddedCell = dateAddedVal
                ? '<span class="text-muted" style="font-size:0.75em">' + dateAddedVal + '</span>'
                : '<span class="text-muted">—</span>';

            // La visibilité des colonnes est gérée uniquement par le toggle ⚙
            // (non par le mode). Toutes les colonnes sont rendues avec data-col
            // et le toggle applique/retire .col-hidden uniformément.

            let row = '<tr class="' + rowClass + '">'
                + '<td data-col="check"><input class="form-check-input push-checkbox" type="checkbox" '
                + 'value="' + (t.ID || '') + '" data-path="' + t.path + '" '
                + 'data-artist="' + (t.artist || '') + '" '
                + 'data-title="' + (t.title || '') + '" '
                + 'data-in-azura="' + inAzuraFlag + '" ' + disabledAttr + '></td>'
                + '<td data-col="status" class="text-center">' + statusIcon + '</td>'
                + '<td data-col="artist" class="small"><button class="btn btn-sm btn-outline-secondary play-btn me-1" '
                + 'data-id="' + (t.ID || '') + '" data-artist="' + (t.artist || '') + '" '
                + 'data-title="' + (t.title || '') + '" title="\u00c9couter">\u25b6</button>'
                + (t.artist || '?') + ' - ' + (t.title || '?') + '</td>'
                + '<td data-col="id" class="small text-center">' + (t.ID || '') + '</td>'
                + '<td data-col="annee" class="small text-center">' + anneeCell + '</td>'
                + '<td data-col="album" class="small">' + albumCell + '</td>'
                + '<td data-col="bpm" class="small text-center">' + (t.bpm || 0) + '</td>'
                + '<td data-col="duree" class="small text-center">' + formatDuration(t.duration) + '</td>'
                + '<td data-col="note" class="small text-center">' + ratingStars + '</td>'
                + '<td data-col="poids" class="small text-center"><span class="text-muted">' + weightVal + '</span></td>'
                + '<td data-col="play" class="small text-center ' + playClass + '">' + playVal + '</td>'
                + '<td data-col="ajoute" class="small text-center">' + dateAddedCell + '</td>'
                + '<td data-col="azuracast" class="text-center">' + azuraBadge + '</td>'
                + '<td data-col="shazam" class="text-center">' + shazamBadge + '</td>'
                + '</tr>';
            pushPreviewBody.innerHTML += row;
        });

        pushStats.textContent = nbDispo + " disponible(s), " + nbAbsent + " absent(s) du disque.";

        // Appliquer la visibilité des colonnes depuis le buffer actif
        if (activeBuffer) {
            restoreColonneStateFromBuffer(activeBuffer);
        } else {
            // Pas de buffer : appliquer l'état par défaut des checkboxes du toggle
            document.querySelectorAll('.push-col-toggle:not(:disabled)').forEach(function(cb) {
                _toggleColElements(cb.dataset.col, cb.checked);
            });
        }

        // Sauvegarder dans le buffer actif
        if (activeBuffer) {
            activeBuffer.previewHTML = pushPreviewBody.innerHTML;
            activeBuffer.statsText = pushStats.textContent;
            activeBuffer._previewWrapperDisplay = 'block';
        }

        // Phase 17.1 — sécurité (remarque test 06/11/2026) : plus de pré-cochage
        // massif à l'affichage de la prévisualisation. La sélection démarre vide ;
        // les actions de masse (dont Supprimer) redeviennent opt-in via les cases
        // ou « Tout sélectionner ».
        pushSelectAll.checked = false;
        pushSelectAllBottom.checked = false;
        synchroniserPushSelectAll(pushSelectAll);
    })
    .catch(function() {
        btnPreview.disabled = false;
        btnPreview.textContent = "🔍 Prévisualiser";
        alert("Erreur de communication.");
    });
});

// ── Utilitaire : réinitialiser le bouton Envoyer ──
function _resetBtnEnvoyer() {
    btnEnvoyer.disabled = false;
    btnEnvoyer.textContent = '🚀 Envoyer';
    btnEnvoyer.classList.remove('btn-danger');
    btnEnvoyer.classList.add('btn-primary');
    pushCancelled = false;
}

// ── Annulation de push en cours ──
function _annulerPush() {
    if (!currentPushTaskId && !pendingPlaylistTaskIds.length) return;
    var taskIdToCancel = currentPushTaskId;
    if (!taskIdToCancel && pendingPlaylistTaskIds.length > 0) {
        // Pas de tâche SFTP, mais des tâches playlist en attente
        // On annule la première tâche playlist comme proxy
        taskIdToCancel = currentPlaylistTaskId || pendingPlaylistTaskIds[0];
    }
    if (!taskIdToCancel) return;
    pushCancelled = true;
    btnEnvoyer.disabled = true;
    btnEnvoyer.textContent = 'Annulation...';
    fetch('/api/push/cancel', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ task_id: taskIdToCancel })
    })
    .then(function(r) { return r.json(); })
    .then(function(data) {
        if (data.ok) {
            // Le polling détectera "=== ANNULÉ ===" dans le log et réactivera le bouton
            btnEnvoyer.textContent = 'Annulation demandée...';
        } else {
            _resetBtnEnvoyer();
            alert('Erreur : ' + (data.error || 'impossible d\'annuler'));
            pushCancelled = false;
        }
    })
    .catch(function() {
        _resetBtnEnvoyer();
        alert('Erreur de communication.');
        pushCancelled = false;
    });
}

// ── Raccourci Echap pour annuler un push en cours ──
document.addEventListener('keydown', function(e) {
    if (e.key === 'Escape' && pushCancelled === false) {
        var ab = getActiveBuffer();
        if (ab && ab.isPushing) {
            e.preventDefault();
            _annulerPush();
        }
    }
});

// ── Envoi vers AzuraCast (AVEC option playlist) ──
btnEnvoyer.addEventListener('click', function() {
    // Si un push est en cours, le bouton sert à annuler
    var activeBuffer = getActiveBuffer();
    if (activeBuffer && activeBuffer.isPushing && !pushCancelled) {
        _annulerPush();
        return;
    }
    if (pushCancelled) return;  // Ignorer les clics pendant l'annulation

    var selectedFiles = activeBuffer ? activeBuffer.selectedFiles : window.pushSelectedFiles;
    if (selectedFiles.length === 0) return alert("Aucun fichier sélectionné dans cet onglet !");
    if (!stationValideOuMessage(getPushStationId(), '🚀 Envoi vers AzuraCast', 'terminal_push_output')) return; // Hotfix 2026.11.21-C

    var dossierCible = getDossierCible('push_dossier_cible', 'push_new_folder_name');
    var playlistIds = getPushPlaylistIds();
    var newPlaylistName = document.getElementById('push_new_playlist_name').value.trim();
    var playlistType = document.getElementById('push_playlist_type').value;
    var playlistOrder = document.getElementById('push_playlist_order').value;

    // Déterminer l'action playlist : existante(s), nouvelle, ou aucune
    var creerPlaylist = (playlistIds.length > 0) || !!newPlaylistName;
    var nomPlaylist = newPlaylistName || '';

    var msg = "Envoyer vers AzuraCast dans le dossier : " + (dossierCible || "imports_push") + " ?";
    var fichiersACopier = selectedFiles.filter(function(f) { return !f.inAzura; });
    var fichiersDejaAzura = selectedFiles.filter(function(f) { return f.inAzura; });
    if (fichiersACopier.length > 0) msg += "\n\n📡 " + fichiersACopier.length + " fichier(s) à copier par SFTP";
    if (fichiersDejaAzura.length > 0) msg += "\n✅ " + fichiersDejaAzura.length + " fichier(s) déjà dans AzuraCast (ajout playlist uniquement)";
    if (creerPlaylist && playlistIds.length > 0) {
        msg += "\n\n🎵 + Ajouter à " + playlistIds.length + " playlist(s) existante(s) (IDs: " + playlistIds.join(', ') + ")";
    }
    if (nomPlaylist) {
        msg += "\n🎵 + Créer la playlist : " + nomPlaylist;
    }
    if (!creerPlaylist) {
        msg += "\n\n🎵 Aucune playlist (copie uniquement)";
    }

    if (!confirm(msg)) return;

    // Phase 18 (V5) — mémoriser le dossier utilisé pour la prochaine session
    // (restauré par loadPushFolders() ; défaut usine : imports_push).
    try {
        if (dossierCible && window.localStorage) {
            localStorage.setItem('airvs_push_dernier_dossier', dossierCible);
        }
    } catch (_e) { /* silencieux */ }

    // Marquer le buffer comme en cours d'envoi
    if (activeBuffer) activeBuffer.isPushing = true;

    // Hotfix 2026.11.21-B2 — journal contextuel : en-tête horodaté + titre de
    // carte harmonisé + vidage des zones non concernées (aucun résidu d'une
    // opération batch précédente, et la carte playlist est réinitialisée).
    var _opType = '🚀 Copier vers AzuraCast';
    if (creerPlaylist && fichiersACopier.length === 0) _opType = '➕ Ajouter aux playlists';
    else if (creerPlaylist) _opType = '🚀 Copier + ➕ Playlists';
    var _opDetails = fichiersACopier.length + ' copie(s) SFTP · ' +
                     fichiersDejaAzura.length + ' déjà dans AzuraCast';
    if (creerPlaylist && playlistIds.length > 0) _opDetails += ' · ' + playlistIds.length + ' playlist(s)';
    if (creerPlaylist && nomPlaylist) _opDetails += ' · nouvelle PLS « ' + nomPlaylist + ' »';
    _opDetails += ' · Station ' + getPushStationId();
    _pushLogHeader = journalActionHeader(_opType, _opDetails);
    viderJournaux('push');
    journalLabel('push', 'Journal · ' + _opType + ' :');
    pushLogWrapper.style.display = 'block';
    terminalPush.textContent = _pushLogHeader + "Envoi au Worker Ubuntu...\n";
    btnEnvoyer.disabled = false;  // reste cliquable pour pouvoir annuler
    btnEnvoyer.textContent = "✕ Annuler l'envoi";
    btnEnvoyer.classList.add('btn-danger');
    btnEnvoyer.classList.remove('btn-primary', 'btn-success');

    // Séparer les fichiers à copier de ceux déjà dans AzuraCast (déjà calculés ci-dessus)
    fetch('/lancer_push_azura', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
            fichiers: fichiersACopier,
            fichiers_deja_azura: fichiersDejaAzura,
            dossier_cible: dossierCible,
            creer_playlist: creerPlaylist,
            nom_playlist: nomPlaylist,
            playlist_type: playlistType,
            playlist_order: playlistOrder,
            playlist_ids: playlistIds,
            station_id: getPushStationId()
        })
    })
    .then(function(r) { return r.json(); })
    .then(function(data) {
        if (data.status === "error") {
            alert(data.message);
            if (activeBuffer) activeBuffer.isPushing = false;
            _resetBtnEnvoyer();
            return;
        }
        currentPushTaskId = data.task_id;
        if (activeBuffer) activeBuffer.pushTaskId = data.task_id;

        // Si une ou plusieurs tâches playlist ont été créées
        var playlistTaskIds = data.playlist_task_ids || (data.playlist_task_id ? [data.playlist_task_id] : []);
        if (playlistTaskIds.length > 0) {
            // File d'attente : on surveille les playlists séquentiellement
            pendingPlaylistTaskIds = playlistTaskIds.slice();   // copie du tableau
            currentPlaylistTaskId = pendingPlaylistTaskIds.shift();  // prendre la 1ère
            playlistAccumulatedLog = '';
            if (activeBuffer) {
                activeBuffer.playlistTaskIds = playlistTaskIds.slice();
                activeBuffer.isPlaylistPending = true;
            }
            playlistLogWrapper.style.display = 'block';
            // Hotfix 2026.11.21-B2 — titre de carte harmonisé + en-tête de la zone playlist
            _playlistLogHeader = journalActionHeader('➕ Ajout aux playlists',
                playlistTaskIds.length + ' playlist(s) en file');
            journalLabel('playlist', 'Journal · ➕ Ajout aux playlists :');
            if (currentPushTaskId) {
                terminalPlaylist.textContent = _playlistLogHeader + "En attente de la copie SFTP avant ajout à " + playlistTaskIds.length + " playlist(s)...\n";
            } else {
                // Pas de copie SFTP nécessaire (tous déjà IN_AZURACAST) → playlist directement
                if (playlistTaskIds.length > 1) {
                    terminalPlaylist.textContent = _playlistLogHeader + "Titre(s) déjà dans AzuraCast. Ajout à " + playlistTaskIds.length + " playlists en cours...\n";
                } else {
                    terminalPlaylist.textContent = _playlistLogHeader + "Titre déjà dans AzuraCast. Ajout à la playlist en cours...\n";
                }
                if (intervalPlaylist) clearInterval(intervalPlaylist);
                intervalPlaylist = setInterval(fetchLogPlaylist, 500);
                surveillerFinPlaylist();
            }
        }

        if (currentPushTaskId) {
            // Il y a une tâche de copie SFTP à surveiller
            pushLogWrapper.style.display = 'block';
            if (intervalPush) clearInterval(intervalPush);
            intervalPush = setInterval(fetchLogPush, 500);
            surveillerFinPush();
            if (data.nb_deja_azura) {
                terminalPush.textContent = fichiersDejaAzura.length + " titre(s) déjà dans AzuraCast → ajout direct à la playlist.\n" +
                    fichiersACopier.length + " titre(s) à copier par SFTP...\n";
            }
        } else if (playlistTaskIds.length === 0) {
            // Aucune tâche créée (ne devrait pas arriver)
            _resetBtnEnvoyer();
        }
    })
    .catch(function() {
        alert("Erreur de communication.");
        if (activeBuffer) activeBuffer.isPushing = false;
        _resetBtnEnvoyer();
    });
});

function fetchLogPush() {
    var url = '/lire_log_push?t=' + Date.now();
    if (currentPushTaskId) url += '&task_id=' + currentPushTaskId;
    fetch(url)
        .then(function(r) { return r.json(); })
        .then(function(data) {
            if (data && data.log) {
                // v2.7 — marquage IN_AZURACAST renvoyé par /lire_log_push (radiodb.songs)
                if (data.marquage && data.marquage.updated > 0) {
                    data.log += '\n✅ ' + data.marquage.updated + ' titre(s) marqué(s) IN_AZURACAST dans RadioDJ.';
                    document.dispatchEvent(new CustomEvent('azura:marked', { detail: { paths: data.marquage.paths || [] } }));
                }
                terminalPush.textContent = _pushLogHeader + data.log;
                terminalPush.scrollTop = terminalPush.scrollHeight;
                var ab = getActiveBuffer();
                if (ab) ab.pushLogText = data.log;
            }
        })
        .catch(function() {});
}

function fetchLogPlaylist() {
    var url = '/lire_log_playlist?t=' + Date.now();
    if (currentPlaylistTaskId) url += '&task_id=' + currentPlaylistTaskId;
    fetch(url)
        .then(function(r) { return r.json(); })
        .then(function(data) {
            if (data && data.log) {
                terminalPush.textContent = data.log;
                terminalPush.scrollTop = terminalPush.scrollHeight;
                var ab = getActiveBuffer();
                if (ab) ab.pushLogText = data.log;
            }
        })
        .catch(function() {});
}

function fetchLogPlaylist() {
    var url = '/lire_log_playlist?t=' + Date.now();
    if (currentPlaylistTaskId) url += '&task_id=' + currentPlaylistTaskId;
    fetch(url)
        .then(function(r) { return r.json(); })
        .then(function(data) {
            if (data && data.log) {
                // Hotfix 2026.11.21-B2 — en-tête contextuel conservé pendant le poll
                terminalPlaylist.textContent = _playlistLogHeader + data.log;
                terminalPlaylist.scrollTop = terminalPlaylist.scrollHeight;
                var ab = getActiveBuffer();
                if (ab) ab.playlistLogText = data.log;
            }
        })
        .catch(function() {});
}

function surveillerFinPush() {
    let c = setInterval(function() {
        let t = terminalPush.textContent;
        if (t.includes("=== TERMINÉ ===") || t.includes("ERREUR FATALE") || t.includes("=== ANNULÉ ===")) {
            clearInterval(c);
            clearInterval(intervalPush);
            var _wasCancelled = t.includes("=== ANNULÉ ===");

            // Si annulé, vider les tâches playlist en attente pour ne pas les lancer
            if (_wasCancelled) {
                pendingPlaylistTaskIds = [];
                currentPlaylistTaskId = null;
            }

            // Auto-sync : rafraîchir les dossiers et playlists après copie
            loadActionFolders();
            window.pushPlaylistsLoaded = false;
            loadPushPlaylists();
            window.actionPlaylistsLoaded = false;

            // Si une tâche playlist est en attente, commencer à la surveiller
            if (!_wasCancelled && currentPlaylistTaskId) {
                let nbRestantes = pendingPlaylistTaskIds.length + 1;  // celle en cours + la file
                terminalPlaylist.textContent = _playlistLogHeader + "La copie SFTP est terminée. Ajout à " + nbRestantes + " playlist(s) en cours...\n";
                if (intervalPlaylist) clearInterval(intervalPlaylist);
                intervalPlaylist = setInterval(fetchLogPlaylist, 500);
                surveillerFinPlaylist();
            } else {
                // Aucune playlist à surveiller → réactiver le bouton
                var _buf = getActiveBuffer();
                if (_buf) _buf.isPushing = false;
                _resetBtnEnvoyer();
            }
        }
    }, 2000);
}

function surveillerFinPlaylist() {
    var c = setInterval(function() {
        var t = terminalPlaylist.textContent;
        if (t.includes("=== TERMINÉ PLAYLIST AZURACAST ===") ||
            t.includes("=== TERMINÉ PLAYLIST AZURACAST (ERREUR) ===") ||
            t.includes("=== TERMINÉ IMPORT M3U ===") ||
            t.includes("=== TERMINÉ IMPORT M3U (ÉCHEC) ===") ||
            t.includes("=== TERMINÉ IMPORT M3U (ERREUR) ===") ||
            t.includes("ERREUR API") ||
            t.includes("=== ANNULÉ ===")) {
            clearInterval(c);
            clearInterval(intervalPlaylist);
            var _wasCancelled = t.includes("=== ANNULÉ ===");

            // Si annulé, arrêter la chaîne de playlists
            if (_wasCancelled) {
                pendingPlaylistTaskIds = [];
                playlistAccumulatedLog += terminalPlaylist.textContent + '\n';
                terminalPlaylist.textContent = playlistAccumulatedLog;
                terminalPlaylist.scrollTop = terminalPlaylist.scrollHeight;
                var _buf2 = getActiveBuffer();
                if (_buf2) {
                    _buf2.isPushing = false;
                    _buf2.isPlaylistPending = false;
                    _buf2.playlistAccumLog = playlistAccumulatedLog;
                }
                _resetBtnEnvoyer();
                return;
            }

            // Archiver le log de cette tâche playlist dans le log cumulé
            playlistAccumulatedLog += terminalPlaylist.textContent + '\n';

            // Y a-t-il d'autres tâches playlist en attente ?
            if (pendingPlaylistTaskIds.length > 0) {
                // Passer à la playlist suivante
                currentPlaylistTaskId = pendingPlaylistTaskIds.shift();
                terminalPlaylist.textContent = playlistAccumulatedLog +
                    '\n── Playlist suivante (tâche #' + currentPlaylistTaskId + ') ──\n' +
                    'Ajout en cours...\n';
                if (intervalPlaylist) clearInterval(intervalPlaylist);
                intervalPlaylist = setInterval(fetchLogPlaylist, 500);
                surveillerFinPlaylist();  // chaîner la surveillance
            } else {
                // Toutes les playlists sont terminées → afficher le résumé cumulé
                terminalPlaylist.textContent = playlistAccumulatedLog;
                terminalPlaylist.scrollTop = terminalPlaylist.scrollHeight;

                // Réactiver le bouton Envoyer
                var _buf2 = getActiveBuffer();
                if (_buf2) {
                    _buf2.isPushing = false;
                    _buf2.isPlaylistPending = false;
                    _buf2.playlistAccumLog = playlistAccumulatedLog;
                }
                _resetBtnEnvoyer();

                // Auto-sync : rafraîchir les playlists, dossiers et cache après playlist
                window.actionPlaylistsLoaded = false;
                window.pushPlaylistsLoaded = false;
                loadActionPlaylists();
                loadPushPlaylists();
                loadActionFolders();
                setTimeout(chargerPlaylistsCache, 3000);
            }
        }
    }, 2000);
}

// ════════════════════════════════════════════════════════════════
// ═══ BULK SCHEDULE AZURACAST ════════════════════════════════════
// ════════════════════════════════════════════════════════════════
    // Variables d'état
    let bulkPlaylists = [];
    let lastPreview = null;

    // Charger les stations dans le select au chargement de la page
    function loadBulkStations() {
        fetch('/api/azuracast/stations')
            .then(r => r.json())
            .then(data => {
                if (data.status === 'ok') {
                    const sel = document.getElementById('bulk_station_select');
                    sel.innerHTML = '<option value="">-- Choisir --</option>';
                    (data.stations || []).forEach(s => {
                        sel.innerHTML += `<option value="${s.id}">${s.name} (ID ${s.id})</option>`;
                    });
                    if (data.default_station_id) sel.value = data.default_station_id;
                }
            })
            .catch(e => console.error('loadBulkStations:', e));
    }

    // Charger les playlists d'une station — réutilise le cache SQL existant
    // (route /api/azuracast/playlists déjà utilisée par les autres onglets)
    function loadBulkPlaylists() {
        const stationId = document.getElementById('bulk_station_select').value;
        if (!stationId) { alert('Sélectionnez une station d\'abord'); return; }

        document.getElementById('bulk_load_playlists').disabled = true;
        document.getElementById('bulk_load_playlists').textContent = '⏳ Chargement…';

        // Utiliser la route existante qui lit le cache SQL local (instantané)
        fetch(`/api/azuracast/playlists?station_id=${stationId}`)
            .then(r => r.json())
            .then(data => {
                // data est directement un tableau de playlists (pas un objet {status, playlists})
                const playlists = Array.isArray(data) ? data : (data.playlists || []);
                bulkPlaylists = playlists;
                document.getElementById('bulk_playlists_count').textContent =
                    `${bulkPlaylists.length} playlist(s) chargée(s)`;

                // Remplir le dropdown du mode insert
                const insertSel = document.getElementById('bulk_insert_playlist');
                insertSel.innerHTML = '<option value="">-- Choisir --</option>';
                bulkPlaylists.forEach(p => {
                    insertSel.innerHTML += `<option value="${p.id}">${p.name} (ID ${p.id})</option>`;
                });

                // Remplir les checkboxes du mode shift
                const shiftDiv = document.getElementById('bulk_shift_playlists');
                shiftDiv.innerHTML = '';
                bulkPlaylists.forEach(p => {
                    shiftDiv.innerHTML += `
                        <div class="form-check">
                            <input class="form-check-input" type="checkbox" value="${p.id}" id="bulk_shift_${p.id}">
                            <label class="form-check-label small" for="bulk_shift_${p.id}">
                                ${p.name} (ID ${p.id})
                            </label>
                        </div>`;
                });
            })
            .catch(e => { console.error(e); alert('Erreur réseau: ' + e.message); })
            .finally(() => {
                document.getElementById('bulk_load_playlists').disabled = false;
                document.getElementById('bulk_load_playlists').textContent = '🔄 Charger les playlists';
            });
    }

    // Détecter le mode actif et le mapper vers le nom attendu par le worker
    function getActiveMode() {
        const activeTab = document.querySelector('#bulkModeContent .tab-pane.active');
        if (!activeTab) return null;
        const shortMode = activeTab.id.replace('bulk-mode-', '');
        // Mapping : insert → insert_event, shift → shift, json → json_override
        const modeMap = { 'insert': 'insert_event', 'shift': 'shift', 'json': 'json_override' };
        return modeMap[shortMode] || shortMode;
    }

    // Construire le payload selon le mode
    function buildPreviewPayload() {
        const stationId = parseInt(document.getElementById('bulk_station_select').value);
        const mode = getActiveMode();
        if (!stationId) { alert('Sélectionnez une station'); return null; }

        const payload = { station_id: stationId, mode: mode };

        if (mode === 'insert_event') {
            const playlistId = parseInt(document.getElementById('bulk_insert_playlist').value);
            const startTime = document.getElementById('bulk_insert_start').value;
            const duration = parseInt(document.getElementById('bulk_insert_duration').value);
            const dayVal = document.getElementById('bulk_insert_day').value;
            if (!playlistId || !startTime || !duration) {
                alert('Playlist, heure de début et durée requis'); return null;
            }
            payload.insert = { playlist_id: playlistId, start_time: startTime, duration_minutes: duration };
            if (dayVal) payload.insert.day = parseInt(dayVal);
        } else if (mode === 'shift') {
            const delta = parseInt(document.getElementById('bulk_shift_delta').value);
            const checked = Array.from(document.querySelectorAll('#bulk_shift_playlists input:checked'))
                .map(c => parseInt(c.value));
            if (!delta || checked.length === 0) {
                alert('Delta et au moins une playlist requis'); return null;
            }
            payload.shift = { playlist_ids: checked, delta_minutes: delta };
        } else if (mode === 'json_override') {
            const idsRaw = document.getElementById('bulk_json_ids').value.trim();
            const jsonRaw = document.getElementById('bulk_json_config').value.trim();
            if (!idsRaw || !jsonRaw) {
                alert('IDs et configuration JSON requis'); return null;
            }
            let scheduleConfig;
            try { scheduleConfig = JSON.parse(jsonRaw); }
            catch (e) { alert('JSON invalide: ' + e.message); return null; }
            const ids = idsRaw.split(',').map(s => parseInt(s.trim())).filter(n => !isNaN(n));
            if (ids.length === 0) { alert('Aucun ID valide'); return null; }
            payload.json_override = { playlist_ids: ids, schedule_config: scheduleConfig };
        }

        return payload;
    }

    // Prévisualiser
    function previewBulk() {
        const payload = buildPreviewPayload();
        if (!payload) return;

        document.getElementById('bulk_preview_btn').disabled = true;
        document.getElementById('bulk_preview_btn').textContent = '⏳ Calcul…';

        fetch('/api/azuracast/bulk_schedule/preview', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
        })
        .then(r => r.json())
        .then(data => {
            if (data.status === 'ok') {
                lastPreview = data;
                displayResults(data);
                document.getElementById('bulk_apply_btn').disabled = false;
            } else {
                alert('Erreur: ' + (data.message || 'inconnue'));
            }
        })
        .catch(e => { console.error(e); alert('Erreur réseau: ' + e.message); })
        .finally(() => {
            document.getElementById('bulk_preview_btn').disabled = false;
            document.getElementById('bulk_preview_btn').textContent = '👁️ Prévisualiser (dry-run)';
        });
    }

    // Afficher les résultats de la prévisualisation
    function displayResults(data) {
        const div = document.getElementById('bulk_results');
        const content = document.getElementById('bulk_results_content');
        div.style.display = 'block';

        let html = `<div class="alert ${data.total_affected > 0 ? 'alert-warning' : 'alert-success'} py-2 small">`;
        html += `<b>${data.total_affected}</b> playlist(s) affectée(s). Cochez/décochez celles à modifier réellement.`;
        html += '</div>';

        // Playlist à insérer (mode insert_event)
        if (data.insert_playlist) {
            html += '<div class="card border-success mb-2"><div class="card-header bg-success text-white py-1 small">';
            html += `<b>➕ Playlist à insérer :</b> ${data.insert_playlist.name} (ID ${data.insert_playlist.playlist_id})`;
            html += '</div><div class="card-body py-1 small">';
            html += `<span>Début: <code>${data.insert_playlist.start_time}</code> — Fin: <code>${data.insert_playlist.end_time}</code></span>`;
            html += '</div></div>';
        }

        // Playlists affectées avec checkboxes
        if (data.planned_updates && data.planned_updates.length > 0) {
            html += '<div class="table-responsive"><table class="table table-sm table-bordered">';
            html += '<thead><tr><th width="40px"><input type="checkbox" id="bulk_select_all" checked></th><th>Playlist</th><th>Items</th><th>Changements</th></tr></thead><tbody>';
            data.planned_updates.forEach((u, i) => {
                html += `<tr><td class="text-center"><input type="checkbox" class="bulk-item-check" data-index="${i}" data-playlist-id="${u.playlist_id}" checked></td>`;
                html += `<td><b>${u.name}</b><br><small class="text-muted">ID ${u.playlist_id}</small></td>`;
                html += `<td><small>${u.old_items || '?'} → ${u.new_items_count || u.changes || '?'}</small></td>`;
                html += `<td><span class="badge bg-warning">${u.changes || '?'}</span></td>`;
                html += '</tr>';
            });
            html += '</tbody></table></div>';
        }

        content.innerHTML = html;

        // "Select all" checkbox handler
        const selectAll = document.getElementById('bulk_select_all');
        if (selectAll) {
            selectAll.addEventListener('change', function() {
                document.querySelectorAll('.bulk-item-check').forEach(cb => {
                    cb.checked = this.checked;
                });
            });
        }
    }

    // Appliquer
    function applyBulk() {
        if (!lastPreview) { alert('Prévisualisez d\'abord'); return; }

        // Récupérer les IDs cochés
        const checkedIds = Array.from(document.querySelectorAll('.bulk-item-check:checked'))
            .map(cb => parseInt(cb.dataset.playlistId));
        if (checkedIds.length === 0) { alert('Cochez au moins une playlist à modifier'); return; }

        if (!confirm(`Confirmer l'application sur ${checkedIds.length} playlist(s) ? Un backup sera créé.`)) return;

        document.getElementById('bulk_apply_btn').disabled = true;
        document.getElementById('bulk_apply_btn').textContent = '⏳ Application…';

        const stationId = parseInt(document.getElementById('bulk_station_select').value);
        const mode = getActiveMode();

        // L'apply recalcule côté worker — on renvoie les mêmes paramètres que le preview
        // + la liste des IDs sélectionnés pour filtrer
        const payload = buildPreviewPayload();
        if (!payload) return;
        payload.sub_mode = 'apply';
        payload.selected_playlist_ids = checkedIds;

        fetch('/api/azuracast/bulk_schedule/apply', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
        })
        .then(r => r.json())
        .then(data => {
            if (data.status === 'ok' || data.status === 'partial') {
                let msg = `✅ ${data.message}`;
                if (data.backup_path) msg += `\n\nBackup: ${data.backup_path}`;
                if (data.failures && data.failures.length > 0) {
                    msg += `\n\nÉchecs: ${data.failures.map(f => `#${f.playlist_id}: ${f.error}`).join(', ')}`;
                }
                alert(msg);
                // Recharger les playlists pour refléter les changements
                loadBulkPlaylists();
                document.getElementById('bulk_apply_btn').disabled = true;
            } else {
                alert('Erreur: ' + (data.message || 'inconnue'));
            }
        })
        .catch(e => { console.error(e); alert('Erreur réseau: ' + e.message); })
        .finally(() => {
            document.getElementById('bulk_apply_btn').disabled = false;
            document.getElementById('bulk_apply_btn').textContent = '⚡ Appliquer';
        });
    }

    // Event listeners (inline — already inside DOMContentLoaded)
    (function() {
        loadBulkStations();
        document.getElementById('bulk_load_playlists').addEventListener('click', loadBulkPlaylists);
        document.getElementById('bulk_preview_btn').addEventListener('click', previewBulk);
        document.getElementById('bulk_apply_btn').addEventListener('click', applyBulk);

        // Gestion des changements d'onglets de la zone d'envoi (sous-onglets push)
        document.querySelectorAll('#pushTabs button[data-bs-toggle="pill"]').forEach(function(pill) {
            pill.addEventListener('shown.bs.tab', function(e) {
                // 1. Sauvegarder le buffer quitté
                var oldKey = e.relatedTarget ? getBufferKeyFromTabId(e.relatedTarget.id) : null;
                if (oldKey && pushBuffers[oldKey]) {
                    saveBufferToDOM(pushBuffers[oldKey]);
                }

                // 2. Masquer les consoles si un push était en cours dans l'ancien onglet
                //    (les intervals sont déjà pausés par saveBufferToDOM)

                // 3. Restaurer le buffer cible
                var newKey = getBufferKeyFromTabId(e.target.id);
                if (newKey && pushBuffers[newKey]) {
                    // Si des résultats sont en attente (arrivés hors onglet),
                    // les rendre via la fonction de peuplement dédiée au lieu de restoreBufferFromDOM
                    if (newKey === 'sheets' && pushBuffers.sheets._pendingSheetResult) {
                        var pending = pushBuffers.sheets._pendingSheetResult;
                        delete pushBuffers.sheets._pendingSheetResult;
                        if (typeof window.populatePushPreviewFromSheet === 'function') {
                            window.populatePushPreviewFromSheet(pending.found, pending.not_found);
                        }
                    } else if (newKey === 'shazam' && pushBuffers.shazam._pendingResult) {
                        var pending = pushBuffers.shazam._pendingResult;
                        delete pushBuffers.shazam._pendingResult;
                        populatePushPreviewFromShazam(pending.found, pending.notFound, pending.apiData);
                    } else if (newKey === 'animateurs' && pushBuffers.animateurs._pendingResult) {
                        var pending = pushBuffers.animateurs._pendingResult;
                        delete pushBuffers.animateurs._pendingResult;
                        populatePushPreviewFromAnimateurs(pending.found, pending.notFound, pending.apiData);
                    } else {
                        restoreBufferFromDOM(pushBuffers[newKey]);
                    }
                }

                // 4. Adapter les toggles de colonnes au nouvel onglet
                adaptColumnToggleToTab(newKey);

                // 5. Masquer/afficher les paramètres partagés
                var sharedParams = document.getElementById('push_shared_params');
                if (sharedParams) {
                    var _hide = e.target.id === 'push-bulk-tab' || e.target.id === 'push-manquants-tab';
                    sharedParams.style.display = _hide ? 'none' : '';
                }

                // 6. Mettre à jour le badge de buffer actif
                updateBufferBadge(newKey);
            });
        });
    })();

    // ── Bouton Inverser sélection ──
    (function() {
        var btn = document.getElementById('btn_push_invert_selection');
        if (!btn) return;
        btn.addEventListener('click', function() {
            var checkboxes = document.querySelectorAll('.push-checkbox:not(:disabled)');
            var buffer = getActiveBuffer();
            if (!buffer) return;
            checkboxes.forEach(function(cb) {
                cb.checked = !cb.checked;
            });
            // Reconstruire selectedFiles depuis les checkboxes cochées
            buffer.selectedFiles = [];
            checkboxes.forEach(function(cb) {
                if (cb.checked) {
                    buffer.selectedFiles.push({
                        path: cb.dataset.path,
                        artist: cb.dataset.artist,
                        title: cb.dataset.title,
                        inAzura: cb.dataset.inAzura === 'true'
                    });
                }
            });
            // Mettre à jour l'état des select-all
            var total = checkboxes.length;
            var checked = document.querySelectorAll('.push-checkbox:not(:disabled):checked').length;
            var allChecked = total > 0 && checked === total;
            pushSelectAll.checked = allChecked;
            pushSelectAllBottom.checked = allChecked;
            updatePushCount();
        });
    })();

    // ── Bouton Vider le buffer ──
    (function() {
        var btn = document.getElementById('btn_push_clear_buffer');
        if (!btn) return;
        btn.addEventListener('click', function() {
            var buffer = getActiveBuffer();
            if (!buffer) return;
            buffer.selectedFiles = [];
            buffer.previewHTML = '';
            buffer.statsText = '';
            buffer.missingHTML = '';
            buffer.pushLogText = '';
            buffer.playlistLogText = '';
            buffer.pushTaskId = null;
            buffer.playlistTaskIds = [];
            buffer.playlistAccumLog = '';
            buffer.isPushing = false;
            buffer.isPlaylistPending = false;
            buffer._selectAllChecked = false;
            buffer._selectAllBottomChecked = false;
            buffer._previewWrapperDisplay = 'none';
            buffer._missingWrapperDisplay = 'none';
            buffer._logWrapperDisplay = 'none';
            buffer._playlistLogWrapperDisplay = 'none';
            // Vider le DOM
            pushPreviewBody.innerHTML = '';
            pushStats.textContent = '';
            terminalPush.textContent = '';
            terminalPlaylist.textContent = '';
            // Hotfix 2026.11.21-B2 — titres de cartes ramenés au libellé neutre
            resetJournalLabel('push');
            resetJournalLabel('playlist');
            _pushLogHeader = '';
            _playlistLogHeader = '';
            pushPreviewWrapper.style.display = 'none';
            var _mw = document.getElementById('push_missing_wrapper');
            if (_mw) { _mw.style.display = 'none'; }
            var _ml = document.getElementById('push_missing_list');
            if (_ml) { _ml.innerHTML = ''; }
            pushLogWrapper.style.display = 'none';
            playlistLogWrapper.style.display = 'none';
            pushSelectAll.checked = false;
            pushSelectAllBottom.checked = false;
            updatePushCount();
        });
    })();

    // ── Bouton Rafraîchir les dossiers AzuraCast ──
    (function() {
        // Lier le bouton du panneau Action (explorateur)
        var btnAction = document.getElementById('btn_refresh_action_folders');
        if (btnAction) {
            btnAction.addEventListener('click', function() {
                _refreshAzuraFolders(this);
            });
        }
        // Lier le bouton du panneau d'envoi (push)
        var btnPush = document.getElementById('btn_refresh_push_folders');
        if (btnPush) {
            btnPush.addEventListener('click', function() {
                _refreshAzuraFolders(this);
            });
        }
    })();

    /** Rafraîchit le cache des dossiers AzuraCast et recharge les selects.
     *  Appelé par les boutons « Rafraîchir les dossiers » (Action + zone d'envoi).
     *  [PATCH 01/09/2026 v2] Délègue au worker qui scanne API + SSHFS (quelques secondes). */
    function _refreshAzuraFolders(btnEl) {
        var originalText = btnEl.textContent;
        btnEl.disabled = true;
        btnEl.textContent = 'Scan en cours…';

        fetch('/api/azuracast/refresh-folders', {method: 'POST'})
            .then(function(r) { return r.json(); })
            .then(function(data) {
                btnEl.disabled = false;
                btnEl.textContent = originalText;
                if (data.status === 'ok') {
                    // Recharger les deux séries de dossiers
                    loadActionFolders();
                    loadPushFolders();
                    // Toast de succès avec source
                    if (window.showToast) {
                        var source = data.source || '';
                        var msg = data.count + ' dossier(s)';
                        if (source) msg += ' (' + source + ')';
                        window.showToast(msg, 'success');
                    }
                } else {
                    if (window.showToast) {
                        window.showToast('Erreur : ' + (data.message || 'inconnue'), 'danger');
                    }
                }
            })
            .catch(function(err) {
                btnEl.disabled = false;
                btnEl.textContent = originalText;
                if (window.showToast) {
                    window.showToast('Erreur réseau : ' + err.message, 'danger');
                }
            });
    }

    // ── Exports vers window (utilisés par le monolithe ou d'autres modules) ──
    window._onShazamMatchResult = populatePushPreviewFromShazam;
    window._onAnimateursMatchResult = populatePushPreviewFromAnimateurs;
    window._applyColonnesFromBuffer = _applyColonnesFromBuffer;
    window._adaptColumnToggleToTab = adaptColumnToggleToTab;
    window.loadActionFolders = loadActionFolders;
    window.loadActionPlaylists = loadActionPlaylists;
    window.loadPushPlaylists = loadPushPlaylists;
    window.loadPushFolders = loadPushFolders;
    window.chargerPlaylistsCache = chargerPlaylistsCache;
    window.synchroniserPushSelectAll = synchroniserPushSelectAll;
    window.pushPreviewWrapper = pushPreviewWrapper;
    window.pushPreviewBody = pushPreviewBody;
    window.pushSelectAll = pushSelectAll;
    window.pushSelectAllBottom = pushSelectAllBottom;
    window.pushStats = pushStats;

    // Fonction utilitaire pour le monolithe : réinitialiser les playlists AzuraCast
    window.resetAzuraPlaylists = function() {
        window.actionPlaylistsLoaded = false;
        window.pushPlaylistsLoaded = false;
        loadActionFolders();
        loadActionPlaylists();
        loadPushPlaylists();
        chargerPlaylistsCache();
    };

    console.log('[sync-azuracast.js] Module chargé — v5 (phase 18 : envoi combiné Copier + PLS restauré, bloc playlists partagé).');
})();
