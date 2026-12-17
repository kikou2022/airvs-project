// [P3-S5] Phase 3 Étape 5 — Extraction JS piges-podcasts (piges, lectures, promotion podcast)
/**
 * AIRVS Dashboard - piges-podcasts
 * Extrait de index.html (Phase 3, etape 5b)
 * Onglet Piges & Podcasts.
 */

// ════════════════════════════════════════════════════════════════
// ONGLET PIGES & PODCASTS — Évolution 1, Phase 1B
// ════════════════════════════════════════════════════════════════
(function pigesModule() {
    'use strict';

    // Base publique de streaming des piges (VPS OVH 1, accessible directement
    // depuis le navigateur du client — le dashboard Flask n'a pas d'accès Internet).
    const PIGE_HTTP_BASE = 'https://pige.airvs.fr';

    // Préfixe HTTP par source (synchro avec config.py PIGES_HTTP_PREFIXES).
    // 'radio'    → ''           → URL : https://pige.airvs.fr/<date>/<file>
    // 'station6' → '/azuracast6' → URL : https://pige.airvs.fr/azuracast6/<date>/<file>
    const PIGE_HTTP_PREFIXES = {
        radio: '',
        station6: '/azuracast6',
    };

    function currentPigeSource() {
        const sel = document.getElementById('piges-source-select');
        return sel ? (sel.value || 'radio') : 'radio';
    }

    function buildPigeUrl(dateStr, fileName) {
        const source = currentPigeSource();
        const prefix = PIGE_HTTP_PREFIXES[source] || '';
        return `${PIGE_HTTP_BASE}${prefix}/${dateStr}/${fileName}`;
    }

    let pigesDatesLoaded = false;

    function formatDuration(sec) {
        if (sec === null || sec === undefined) return '—';
        const h = Math.floor(sec / 3600);
        const m = Math.floor((sec % 3600) / 60);
        const s = Math.floor(sec % 60);
        return h > 0
            ? `${h}h${String(m).padStart(2, '0')}m${String(s).padStart(2, '0')}s`
            : `${m}m${String(s).padStart(2, '0')}s`;
    }

    function extraireHeure(filename) {
        // Format observé : "10h00_00_+0100.mp3" -> "10:00"
        // Lot 2026.12.17-A : tolère le préfixe de date des entrées du lendemain
        // ("2026-12-18/00h00_..." -> "00:00").
        const m = String(filename).split('/').pop().match(/^(\d{1,2})h(\d{2})/);
        return m ? `${m[1].padStart(2, '0')}:${m[2]}` : filename;
    }

    async function chargerDates() {
        try {
            const r = await fetch('/api/piges/dates');
            const data = await r.json();
            const select = document.getElementById('piges-date-select');
            select.innerHTML = '';
            (data.dates || []).forEach((d, i) => {
                const opt = document.createElement('option');
                opt.value = d;
                opt.textContent = i === 0 ? `${d} (aujourd'hui)` : d;
                select.appendChild(opt);
            });
            if (data.dates && data.dates.length > 0) {
                chargerFichiers(data.dates[0]);
            }
        } catch (e) {
            console.error('Erreur chargement dates piges:', e);
        }
    }

    async function chargerFichiers(dateStr) {
        const tbody = document.getElementById('piges-files-tbody');
        const statusEl = document.getElementById('piges-list-status');
        tbody.innerHTML = '<tr><td colspan="5" class="text-muted">Chargement...</td></tr>';
        statusEl.textContent = '';

        const source = currentPigeSource();
        try {
            const r = await fetch(`/api/piges/list/${encodeURIComponent(dateStr)}?source=${encodeURIComponent(source)}`);
            const data = await r.json();

            if (data.error) {
                pp_loadedFiles = [];
                tbody.innerHTML = `<tr><td colspan="5" class="text-danger">Erreur : ${data.error}</td></tr>`;
                return;
            }

            const files = data.files || [];
            // Lot 2026.12.17-A : conservation de la liste chargée pour le calcul
            // de couverture multi-heures du modal de promotion (fenêtre 20:07 → 21:03
            // = fichiers 20h00 + 21h00).
            pp_loadedFiles = files;
            if (files.length === 0) {
                tbody.innerHTML = '<tr><td colspan="5" class="text-muted">Aucun fichier pour cette date.</td></tr>';
                statusEl.textContent = '';
                return;
            }

            statusEl.textContent = `${data.total_files} fichier(s) — ${data.total_size_human || data.total_size || ''} au total`;

            tbody.innerHTML = files.map(f => `
                <tr>
                    <td>${extraireHeure(f.name)}</td>
                    <td><code class="small">${f.name}</code></td>
                    <td>${f.size_human || f.size || '—'}</td>
                    <td>${formatDuration(f.duration_sec)}</td>
                    <td>
                        <button class="btn btn-sm btn-outline-primary btn-piges-ecouter"
                                data-date="${dateStr}" data-file="${f.name}">▶ Écouter</button>
                        <button class="btn btn-sm btn-outline-success btn-piges-promouvoir"
                                data-date="${dateStr}" data-file="${f.name}">🎙️ Promouvoir</button>
                    </td>
                </tr>
            `).join('');

            tbody.querySelectorAll('.btn-piges-ecouter').forEach(btn => {
                btn.addEventListener('click', function() {
                    const d = btn.dataset.date;
                    const f = btn.dataset.file;
                    const url = buildPigeUrl(d, f);
                    const card = document.getElementById('piges-player-card');
                    const audio = document.getElementById('piges-player-audio');
                    document.getElementById('piges-player-title').textContent = `${f} — ${d}`;
                    audio.src = url;
                    card.style.display = '';
                    audio.play().catch(() => {});
                });
            });

            tbody.querySelectorAll('.btn-piges-promouvoir').forEach(btn => {
                btn.addEventListener('click', function() {
                    ouvrirModalPromotion(btn.dataset.date, btn.dataset.file);
                });
            });
        } catch (e) {
            tbody.innerHTML = '<tr><td colspan="5" class="text-danger">Erreur de chargement.</td></tr>';
            console.error('Erreur chargement fichiers piges:', e);
        }
    }

    // ─── Phase 1E : Modal de promotion ───
    let pp_currentDate = null;
    let pp_currentFile = null;
    let pp_currentSource = 'radio';
    let pp_artworkWindowsPath = null;
    let pp_podcastsLoaded = false;
    let pp_statusPollTimer = null;
    // Lot 2026.12.17-A : fichiers horaires chargés pour la date/source courante
    // (calcul de couverture multi-heures : [{name, size, duration_sec}, ...])
    // + liste du LENDEMAIN (fenêtre traversant minuit : 23:30→00:15 exige le
    // fichier 00h00 du jour suivant, stocké dans un autre dossier date du VPS).
    let pp_loadedFiles = [];
    let pp_loadedFilesNextDay = [];
    let pp_nextDateStr = null;

    function _dateSuivante(dateStr) {
        // +1 jour en calendrier UTC pur (aucune dérive de fuseau)
        const m = (dateStr || '').match(/^(\d{4})-(\d{2})-(\d{2})$/);
        if (!m) return null;
        const d = new Date(Date.UTC(+m[1], +m[2] - 1, +m[3]));
        d.setUTCDate(d.getUTCDate() + 1);
        return d.toISOString().slice(0, 10);
    }

    async function chargerPigesLendemain() {
        pp_loadedFilesNextDay = [];
        pp_nextDateStr = _dateSuivante(pp_currentDate);
        if (!pp_nextDateStr) return;
        try {
            const r = await fetch(`/api/piges/list/${encodeURIComponent(pp_nextDateStr)}?source=${encodeURIComponent(pp_currentSource)}`);
            const data = await r.json();
            if (!data.error) pp_loadedFilesNextDay = data.files || [];
        } catch (e) {
            // Liste du lendemain indisponible (date future, worker indisponible) :
            // une fenêtre traversant minuit signalera le fichier manquant.
        }
        _majCouverture();
    }

    // ─── Helpers temps (lot 2026.12.17-A) ───
    function _parseHMS(str) {
        const m = (str || '').trim().match(/^(\d{1,2}):(\d{2}):(\d{2})$/);
        if (!m) return null;
        const v = parseInt(m[1], 10) * 3600 + parseInt(m[2], 10) * 60 + parseInt(m[3], 10);
        return isNaN(v) ? null : v;
    }

    function _formatHMS(sec) {
        sec = Math.max(0, Math.round(sec));
        const h = Math.floor(sec / 3600), m = Math.floor((sec % 3600) / 60), s = sec % 60;
        return String(h).padStart(2, '0') + ':' + String(m).padStart(2, '0') + ':' + String(s).padStart(2, '0');
    }

    function _formatHeureHorloge(sec) {
        sec = Math.round(sec) % 86400;
        const h = Math.floor(sec / 3600), m = Math.floor((sec % 3600) / 60), s = sec % 60;
        return String(h).padStart(2, '0') + ':' + String(m).padStart(2, '0') + ':' + String(s).padStart(2, '0');
    }

    async function chargerPodcastsSiBesoin() {
        if (pp_podcastsLoaded) return;
        const select = document.getElementById('pp-podcast-select');
        try {
            const r = await fetch('/api/podcasts/list');
            const data = await r.json();
            if (data.error) {
                select.innerHTML = `<option value="">Erreur : ${data.error}</option>`;
                return;
            }
            const podcasts = data.podcasts || [];
            select.innerHTML = podcasts.length
                ? podcasts.map(p => `<option value="${p.id}">${p.title || p.name || ('Podcast #' + p.id)}</option>`).join('')
                : '<option value="">Aucun podcast trouvé sur Azuracast #2</option>';
            pp_podcastsLoaded = true;
        } catch (e) {
            select.innerHTML = '<option value="">Erreur de chargement des podcasts</option>';
            console.error('Erreur chargement podcasts:', e);
        }
    }

    // ─── Helper : heure de début d'un fichier pige ───
    // Les fichiers pige sont nommés "17h00_01_+0200.mp3" (commence à 17h00).
    function _parsePigeStartHour(fileName) {
        var m = (fileName || '').match(/^(\d{1,2})h(\d{2})/);
        if (!m) return null;
        return { hour: parseInt(m[1], 10), minute: parseInt(m[2], 10) };
    }

    function _pigeStartSec(fileName) {
        // Lot 2026.12.17-A : tolère le préfixe de date (entrées du lendemain).
        var base = String(fileName || '').split('/').pop();
        var s = _parsePigeStartHour(base);
        return s ? s.hour * 3600 + s.minute * 60 : null;
    }

    // ─── Couverture multi-heures (lot 2026.12.17-A) ───
    // Interprète les champs Début/Fin du modal et calcule la fenêtre réelle :
    // période horloge, durée, fichiers horaires requis (concaténation worker),
    // offset dans la concaténation et taille estimée @192k.
    // Début : valeur ≤ 01:00:00 = offset dans le fichier cliqué ; au-delà =
    // heure réelle (même heuristique que l'auto-conversion historique, mais
    // NON destructive : le champ n'est plus réécrit, l'interprétation est
    // affichée dans la ligne de couverture).
    function _calculerCouverture() {
        var erreurs = [];
        var avertissements = [];

        var baseSec = _pigeStartSec(pp_currentFile);
        if (baseSec === null) {
            return { ok: false, erreurs: ['Impossible de lire l\'heure du fichier source (' + pp_currentFile + ')'], avertissements: [] };
        }

        var startVal = _parseHMS(document.getElementById('pp-extract-start').value);
        if (startVal === null) {
            return { ok: false, erreurs: ['Début invalide (format HH:MM:SS attendu)'], avertissements: [] };
        }
        var startWallSec = (startVal <= 3600) ? (baseSec + startVal) : startVal;

        var modeHorloge = document.getElementById('pp-end-mode-horloge').checked;
        var finVal = _parseHMS(document.getElementById('pp-extract-end').value);
        if (finVal === null) {
            return { ok: false, erreurs: [modeHorloge ? 'Heure de fin invalide (format HH:MM:SS attendu)' : 'Durée invalide (format HH:MM:SS attendu)'], avertissements: [] };
        }

        var durationSec, endWallSec;
        if (modeHorloge) {
            endWallSec = finVal;
            if (endWallSec <= startWallSec) endWallSec += 86400;  // passage de minuit (ex 23:30 → 00:15)
            durationSec = endWallSec - startWallSec;
        } else {
            durationSec = finVal;
            if (durationSec <= 0) {
                return { ok: false, erreurs: ['La durée doit être supérieure à 00:00:00'], avertissements: [] };
            }
            endWallSec = startWallSec + durationSec;
        }

        if (durationSec > 6 * 3600) {
            erreurs.push('Durée ' + _formatHMS(durationSec) + ' > maximum 06:00:00');
        }

        // Fenêtre horaire nécessaire : de floor(début) à floor(fin - 1s), sur
        // une chronologie « jour étendu » (les heures ≥ 24 = lendemain).
        // Une fin EXACTEMENT à l'heure pleine (21:00:00) n'exige pas le fichier 21h00.
        // Une fenêtre traversant minuit référence le fichier 00h00 (etc.) du
        // LENDEMAIN — entrée préfixée par sa date pour le backend/worker.
        var h0 = Math.floor(startWallSec / 3600);
        var h1 = Math.floor((endWallSec - 1) / 3600);
        if (h0 < 0) {
            erreurs.push('La fenêtre déborde sur la veille — promouvoir depuis le fichier horaire de la veille');
        }

        var fichiers = [];
        var heuresManquantes = [];
        for (var h = Math.max(0, h0); h <= h1; h++) {
            var heureCible = (h % 24) * 3600;
            var duLendemain = (h >= 24);
            var liste = duLendemain ? pp_loadedFilesNextDay : pp_loadedFiles;
            var prefixe = duLendemain ? (pp_nextDateStr ? pp_nextDateStr + '/' : null) : '';
            var trouve = null;
            if (prefixe !== null) {
                for (var i = 0; i < liste.length; i++) {
                    if (_pigeStartSec(liste[i].name) === heureCible) { trouve = liste[i].name; break; }
                }
            }
            if (trouve) { fichiers.push(prefixe + trouve); }
            else { heuresManquantes.push(_formatHeureHorloge(h * 3600) + (duLendemain ? ' (J+1)' : '')); }
        }
        if (heuresManquantes.length) {
            erreurs.push('Fichier(s) horaire(s) introuvable(s) : ' + heuresManquantes.join(', '));
        }

        // Le fichier cliqué doit rester dans la fenêtre couverte (cohérence).
        if (baseSec < Math.max(0, h0) * 3600 || baseSec > h1 * 3600) {
            avertissements.push('le fichier sélectionné n\'est pas dans la fenêtre calculée');
        }

        // Heure de fin pas encore enregistrée (pige en cours) — uniquement
        // si la date chargée est aujourd'hui.
        var maintenant = new Date();
        var aujourdhui = maintenant.toISOString().slice(0, 10);
        var nowSec = maintenant.getHours() * 3600 + maintenant.getMinutes() * 60 + maintenant.getSeconds();
        if (pp_currentDate === aujourdhui && endWallSec > nowSec + 60) {
            avertissements.push('l\'heure de fin n\'est pas encore enregistrée (pige en cours)');
        }

        // Taille estimée : 192 kbit/s → 24 000 octets/s (~ 84 Mo / heure).
        var tailleMo = durationSec * 192000 / 8 / (1024 * 1024);
        if (tailleMo > 250) {
            avertissements.push('≈ ' + tailleMo.toFixed(0) + ' Mo : dépassera probablement le garde-fou worker (250 Mo par défaut)');
        }

        // Offset dans la concaténation : origine = début RÉEL du premier
        // fichier couvert (heure du jour, ou 24h + heure si le premier fichier
        // est déjà du lendemain — chronologie « jour étendu »).
        var premier = fichiers[0] || pp_currentFile;
        var originSec = _pigeStartSec(premier);
        if (originSec === null) originSec = 0;
        if (String(premier).indexOf('/') >= 0) originSec += 86400;
        var offsetSec = startWallSec - originSec;
        if (offsetSec < 0) offsetSec = 0;

        return {
            ok: erreurs.length === 0,
            erreurs: erreurs,
            avertissements: avertissements,
            startWallSec: startWallSec,
            endWallSec: endWallSec,
            durationSec: durationSec,
            offsetSec: offsetSec,
            fichiers: fichiers,
            tailleMo: tailleMo,
        };
    }

    // Lot 2026.12.17-B : l'aide du champ Fin suit le mode choisi
    // (heure réelle vs durée) — auparavant figée sur « heure de fin réelle ».
    function _majHintFin() {
        var el = document.getElementById('pp-extract-end-hint');
        if (!el) return;
        el.textContent = document.getElementById('pp-end-mode-horloge').checked
            ? 'Heure de fin réelle (ex 21:03:00) — passage de minuit géré'
            : 'Durée de l\'épisode comptée depuis le début (ex 00:56:00)';
    }

    function _majCouverture() {
        var el = document.getElementById('pp-extract-coverage');
        if (!el) return;
        if (!document.getElementById('pp-extract-enabled').checked) {
            el.style.display = 'none';
            el.innerHTML = '';
            return;
        }
        el.style.display = '';
        var c = _calculerCouverture();
        if (!c.ok) {
            el.innerHTML = '<span class="text-danger">✗ ' + c.erreurs.join(' · ') + '</span>';
            return;
        }
        // Lot 2026.12.17-B : « Fichiers : 2 » prêtait à confusion (compris comme
        // 2 fichiers livrés). Nouveau libellé : N = fichiers horaires SOURCES
        // à assembler côté worker ; le livré reste TOUJOURS 1 épisode MP3.
        var nbFichiers = c.fichiers.length;
        var html = 'Période : <b>' + _formatHeureHorloge(c.startWallSec) + ' → ' + _formatHeureHorloge(c.endWallSec)
            + '</b> (' + formatDuration(c.durationSec) + ')'
            + ' · Sources : <b>' + nbFichiers + '</b> fichier' + (nbFichiers > 1 ? 's' : '') + ' horaire' + (nbFichiers > 1 ? 's' : '')
            + ' (' + c.fichiers.map(function(f) {
                return extraireHeure(f) + (String(f).indexOf('/') >= 0 ? ' J+1' : '');
            }).join(' + ') + ') assemblé' + (nbFichiers > 1 ? 's' : '') + ' → <b>1 épisode</b>'
            + ' · ≈ <b>' + c.tailleMo.toFixed(0) + ' Mo</b> @192k';
        if (c.avertissements.length) {
            html += '<br><span class="text-warning">⚠ ' + c.avertissements.join(' · ') + '</span>';
        }
        el.innerHTML = html;
    }

    function ouvrirModalPromotion(dateStr, fileName) {
        pp_currentDate = dateStr;
        pp_currentFile = fileName;
        pp_currentSource = currentPigeSource();
        pp_artworkWindowsPath = null;

        document.getElementById('pp-source-label').textContent = `${dateStr}/${fileName}`;
        document.getElementById('pp-extract-enabled').checked = false;
        document.getElementById('pp-extract-fields').style.display = 'none';

        // Lot 2026.12.17-A : défauts en HEURES RÉELLES (cas d'usage principal :
        // émission 20:07 → 21:03 sans coupure à l'heure pleine). Le début
        // préréglé = heure de début du fichier cliqué, la fin = +1h. Le champ
        // Fin est en mode « Heure réelle » par défaut (bascule « Durée » possible).
        var fileStart = _parsePigeStartHour(fileName);
        var startDefaut = fileStart
            ? _formatHeureHorloge(fileStart.hour * 3600 + fileStart.minute * 60)
            : '00:00:00';
        var finDefaut = fileStart
            ? _formatHeureHorloge(fileStart.hour * 3600 + fileStart.minute * 60 + 3600)
            : '01:00:00';
        document.getElementById('pp-extract-start').value = startDefaut;
        document.getElementById('pp-end-mode-horloge').checked = true;
        document.getElementById('pp-end-mode-duree').checked = false;
        document.getElementById('pp-extract-end').value = finDefaut;
        _majHintFin();  // lot 2026.12.17-B : réinitialise l'aide du champ Fin

        // Mettre à jour le hint avec l'heure de début du fichier
        var hintEl = document.getElementById('pp-extract-start-hint');
        if (hintEl && fileStart) {
            var startStr = String(fileStart.hour).padStart(2, '0') + 'h' + String(fileStart.minute).padStart(2, '0');
            hintEl.textContent = `Fichier démarre à ${startStr} — entrez l'heure réelle (ex ${startDefaut}) ou un offset ≤ 01:00:00`;
        }
        _majCouverture();
        chargerPigesLendemain();

        document.getElementById('pp-title').value = '';
        document.getElementById('pp-description').value = '';
        document.getElementById('pp-episode-number').value = '';
        document.getElementById('pp-season-number').value = '';
        document.getElementById('pp-category').value = 'Music';
        document.getElementById('pp-explicit').checked = false;
        document.getElementById('pp-artwork-file').value = '';
        document.getElementById('pp-artwork-preview').style.display = 'none';
        document.getElementById('pp-submit-status').innerHTML = '';

        // Date de publication par défaut : maintenant
        const now = new Date();
        now.setMinutes(now.getMinutes() - now.getTimezoneOffset());
        document.getElementById('pp-publish-date').value = now.toISOString().slice(0, 16);

        chargerPodcastsSiBesoin();

        const modalEl = document.getElementById('pigesPromoteModal');
        bootstrap.Modal.getOrCreateInstance(modalEl).show();
    }

    document.getElementById('pp-extract-enabled').addEventListener('change', function() {
        document.getElementById('pp-extract-fields').style.display = this.checked ? '' : 'none';
        _majCouverture();
    });

    // Lot 2026.12.17-A : recalcul de la couverture en direct (interprétation
    // NON destructive — le champ garde la valeur saisie, la ligne de couverture
    // affiche la période/fichiers/taille compris). Remplace l'ancien handler
    // blur qui réécrivait l'heure horloge en offset.
    ['pp-extract-start', 'pp-extract-end'].forEach(function(id) {
        document.getElementById(id).addEventListener('input', _majCouverture);
    });
    ['pp-end-mode-horloge', 'pp-end-mode-duree'].forEach(function(id) {
        document.getElementById(id).addEventListener('change', function() {
            _majHintFin();  // lot 2026.12.17-B : l'aide suit le mode
            _majCouverture();
        });
    });

    document.getElementById('pp-artwork-file').addEventListener('change', async function() {
        const file = this.files[0];
        const preview = document.getElementById('pp-artwork-preview');
        const statusEl = document.getElementById('pp-submit-status');
        if (!file) { preview.style.display = 'none'; return; }

        if (file.size > 2 * 1024 * 1024) {
            statusEl.innerHTML = '<span class="text-danger">Image trop lourde (max 2 Mo)</span>';
            this.value = '';
            return;
        }

        preview.src = URL.createObjectURL(file);
        preview.style.display = '';

        const formData = new FormData();
        formData.append('file', file);
        statusEl.innerHTML = '<span class="text-muted">Upload de l\'artwork...</span>';
        try {
            const r = await fetch('/api/piges/upload_artwork', { method: 'POST', body: formData });
            const data = await r.json();
            if (data.error) {
                statusEl.innerHTML = `<span class="text-danger">Erreur artwork : ${data.error}</span>`;
                pp_artworkWindowsPath = null;
            } else {
                pp_artworkWindowsPath = data.artwork_windows_path;
                statusEl.innerHTML = '<span class="text-success">Artwork prêt ✓</span>';
            }
        } catch (e) {
            statusEl.innerHTML = '<span class="text-danger">Erreur upload artwork</span>';
            console.error(e);
        }
    });

    document.getElementById('pp-submit-btn').addEventListener('click', async function() {
        const statusEl = document.getElementById('pp-submit-status');
        const title = document.getElementById('pp-title').value.trim();
        const podcastId = document.getElementById('pp-podcast-select').value;
        const publishDate = document.getElementById('pp-publish-date').value;
        const description = document.getElementById('pp-description').value.trim();

        if (!title) { statusEl.innerHTML = '<span class="text-danger">Le titre est obligatoire</span>'; return; }
        if (!podcastId) { statusEl.innerHTML = '<span class="text-danger">Sélectionne un podcast</span>'; return; }
        if (!description) { statusEl.innerHTML = '<span class="text-danger">La description est obligatoire (Azuracast la requiert)</span>'; return; }
        if (!publishDate) { statusEl.innerHTML = '<span class="text-danger">Date de publication requise</span>'; return; }

        // Le <input type="datetime-local"> renvoie une chaîne SANS fuseau,
        // que le navigateur interprète comme l'heure LOCALE de l'utilisateur.
        // new Date(str) la parse donc correctement en heure locale, et
        // toISOString() la convertit en UTC réel — sans ce passage, la
        // valeur était envoyée telle quelle et traitée comme si elle était
        // déjà en UTC côté serveur, avec un décalage égal au fuseau horaire
        // (l'épisode restait "non publié" car publish_at semblait futur).
        const publishDateUtcIso = new Date(publishDate).toISOString();

        // ─── Lot 2026.12.17-A : couverture multi-heures ───
        // L'extrait est validé puis converti en {offset dans la concaténation,
        // durée, liste des fichiers horaires couverts}. Le worker concatène
        // ces fichiers (ffmpeg) avant la découpe — un épisode 20:07 → 21:03
        // couvre les fichiers 20h00 + 21h00 sans coupure à l'heure pleine.
        var extractEnabled = document.getElementById('pp-extract-enabled').checked;
        var couverture = null;
        if (extractEnabled) {
            couverture = _calculerCouverture();
            if (!couverture.ok) {
                statusEl.innerHTML = '<span class="text-danger">✗ ' + couverture.erreurs.join(' · ') + '</span>';
                return;
            }
        }

        var sourceFilePourPayload = pp_currentFile;
        var extractPourPayload = { enabled: false };
        if (extractEnabled && couverture) {
            // Nom NU (sans préfixe de date) : la validation d'entrée du backend
            // interdit tout '/' dans source_file ; les entrées datées ne vivent
            // que dans extract.source_files.
            sourceFilePourPayload = String(couverture.fichiers[0] || pp_currentFile).split('/').pop();
            extractPourPayload = {
                enabled: true,
                start_time: _formatHMS(couverture.offsetSec),
                duration: _formatHMS(couverture.durationSec),
                source_files: couverture.fichiers,
            };
        }

        const payload = {
            source: pp_currentSource,
            source_date: pp_currentDate,
            source_file: sourceFilePourPayload,
            podcast_id: podcastId,
            title: title,
            description: description,
            episode_number: document.getElementById('pp-episode-number').value
                ? parseInt(document.getElementById('pp-episode-number').value, 10) : null,
            season_number: document.getElementById('pp-season-number').value
                ? parseInt(document.getElementById('pp-season-number').value, 10) : null,
            publish_date: publishDateUtcIso,
            category: document.getElementById('pp-category').value,
            explicit: document.getElementById('pp-explicit').checked,
            extract: extractPourPayload,
            artwork_windows_path: pp_artworkWindowsPath,
        };

        this.disabled = true;
        statusEl.innerHTML = '<span class="text-muted">Envoi de la demande de promotion...</span>';

        try {
            const r = await fetch('/api/piges/promote', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(payload)
            });
            const data = await r.json();
            if (data.error) {
                statusEl.innerHTML = `<span class="text-danger">Erreur : ${data.error}</span>`;
                this.disabled = false;
                return;
            }
            statusEl.innerHTML = '<span class="text-info">⏳ Promotion en cours (upload MP3, création épisode)...</span>';
            pollStatutPromotion(data.task_id);
            chargerPromotionsRecentes();
        } catch (e) {
            statusEl.innerHTML = '<span class="text-danger">Erreur réseau lors de la promotion</span>';
            console.error(e);
            this.disabled = false;
        }
    });

    function pollStatutPromotion(taskId) {
        if (pp_statusPollTimer) clearInterval(pp_statusPollTimer);
        const statusEl = document.getElementById('pp-submit-status');
        const submitBtn = document.getElementById('pp-submit-btn');
        let tentatives = 0;

        pp_statusPollTimer = setInterval(async () => {
            tentatives++;
            if (tentatives > 1200) {  // ~60 min à 3s d'intervalle — EXTENSION lot 2026.12.17-A :
                // un épisode multi-heures (2h@192k ≈ 168 Mo) enchaîne concat
                // ffmpeg (~5-15 min) + scp (~3-13 min au plancher 256 ko/s)
                // + jusqu'à 3 uploads retentés — les 35 min du lot 2026.12.10-B
                // ne suffisaient plus.
                clearInterval(pp_statusPollTimer);
                statusEl.innerHTML = '<span class="text-warning">Toujours en cours après 60 min — vérifie les promotions récentes plus tard.</span>';
                submitBtn.disabled = false;
                return;
            }
            try {
                const r = await fetch(`/api/piges/promote/status/${taskId}`);
                const data = await r.json();
                if (data.error) return;

                if (data.status === 'termine') {
                    clearInterval(pp_statusPollTimer);
                    statusEl.innerHTML = `<span class="text-success">✓ Publié : <a href="${data.episode_url}" target="_blank">${data.episode_url}</a></span>`;
                    submitBtn.disabled = false;
                    chargerPromotionsRecentes();
                    // Fermeture auto après un court délai, pour laisser le temps
                    // de lire/cliquer le lien avant que le modal ne disparaisse.
                    setTimeout(() => {
                        const modalEl = document.getElementById('pigesPromoteModal');
                        const instance = bootstrap.Modal.getOrCreateInstance(modalEl);
                        instance.hide();
                    }, 3000);
                } else if (data.status === 'erreur') {
                    clearInterval(pp_statusPollTimer);
                    statusEl.innerHTML = `<span class="text-danger">✗ Échec : ${data.error_message || 'erreur inconnue'}</span>`;
                    submitBtn.disabled = false;
                    chargerPromotionsRecentes();
                }
                // sinon (en_attente / en_cours) : on continue de poller silencieusement
            } catch (e) {
                console.error('Erreur poll statut promotion:', e);
            }
        }, 3000);
    }

    async function chargerPromotionsRecentes() {
        const container = document.getElementById('piges-promotions-recent');
        try {
            const r = await fetch('/api/piges/promotions/recent?limit=10');
            const data = await r.json();
            const promos = data.promotions || [];
            if (promos.length === 0) {
                container.innerHTML = '<span class="text-muted">Aucune promotion pour le moment.</span>';
                return;
            }
            const icones = { termine: '✓', erreur: '✗', en_cours: '⏳', en_attente: '⏳' };
            const couleurs = { termine: 'text-success', erreur: 'text-danger', en_cours: 'text-info', en_attente: 'text-muted' };
            const supprimable = { termine: true, erreur: true, en_cours: false, en_attente: false };
            container.innerHTML = promos.map(p => {
                const icone = icones[p.status] || '•';
                const couleur = couleurs[p.status] || '';
                const date = p.created_at ? new Date(p.created_at).toLocaleString('fr-FR') : '';
                let ligne = `<div class="${couleur} d-flex justify-content-between align-items-start py-1">`;
                ligne += `<div>${date} ${icone} "${p.title}"`;
                if (p.status === 'termine' && p.episode_url) {
                    ligne += ` — <a href="${p.episode_url}" target="_blank">voir l'épisode</a>`;
                } else if (p.status === 'erreur' && p.error_message) {
                    ligne += ` — ${p.error_message}`;
                } else {
                    ligne += ' — en cours';
                }
                ligne += '</div>';
                if (supprimable[p.status]) {
                    ligne += `<button class="btn btn-sm btn-link text-muted p-0 ms-2 btn-piges-promo-delete" data-id="${p.id}" title="Supprimer cette entrée">🗑️</button>`;
                }
                ligne += '</div>';
                return ligne;
            }).join('');

            container.querySelectorAll('.btn-piges-promo-delete').forEach(btn => {
                btn.addEventListener('click', async function() {
                    if (!confirm('Supprimer cette entrée de l\'historique ? (n\'affecte pas l\'épisode déjà publié)')) return;
                    try {
                        const r = await fetch(`/api/piges/promotions/${btn.dataset.id}`, { method: 'DELETE' });
                        const data = await r.json();
                        if (data.error) { alert(`Erreur : ${data.error}`); return; }
                        chargerPromotionsRecentes();
                    } catch (e) {
                        console.error('Erreur suppression promotion:', e);
                    }
                });
            });
        } catch (e) {
            container.innerHTML = '<span class="text-danger">Erreur de chargement</span>';
            console.error('Erreur chargement promotions récentes:', e);
        }
    }

    document.getElementById('btn-piges-purge-errors').addEventListener('click', async function() {
        if (!confirm('Supprimer toutes les promotions en erreur de l\'historique ?')) return;
        try {
            const r = await fetch('/api/piges/promotions/purge_errors', { method: 'POST' });
            const data = await r.json();
            if (data.error) { alert(`Erreur : ${data.error}`); return; }
            chargerPromotionsRecentes();
        } catch (e) {
            console.error('Erreur purge promotions en erreur:', e);
        }
    });

    document.getElementById('piges-date-select').addEventListener('change', function() {
        chargerFichiers(this.value);
    });

    document.getElementById('piges-source-select').addEventListener('change', function() {
        // Recharger les fichiers pour la date sélectionnée avec la nouvelle source
        const dateSel = document.getElementById('piges-date-select');
        if (dateSel && dateSel.value) {
            chargerFichiers(dateSel.value);
        }
    });

    document.getElementById('btn-piges-refresh').addEventListener('click', function() {
        const select = document.getElementById('piges-date-select');
        if (select.value) chargerFichiers(select.value);
    });

    document.querySelectorAll('button[data-bs-toggle="tab"], .sb-link[data-target]').forEach(function(tab) {
        tab.addEventListener('shown.bs.tab', function(e) {
            if (e.target.id === 'nav-piges-tab' && !pigesDatesLoaded) {
                pigesDatesLoaded = true;
                chargerDates();
                chargerPromotionsRecentes();
            }
        });
    });
})();
