/**
 * grille-editoriale.js — Module Grille Éditoriale AIRVS
 *
 * Gestion de la grille de programmation hebdomadaire :
 *   - Chargement / rendu de la grille
 *   - CRUD blocs (création, édition, suppression)
 *   - Duplication d'un bloc vers un autre créneau/jour (horaires modifiables)
 *   - Créneaux répétés : même bloc à plusieurs horaires d'un coup (manuel
 *     ou « toutes les N heures ») — création et duplication
 *   - Export JSON / Import / Validation / Publication
 *   - Versions (création, activation)
 *   - Copie d'un jour vers un autre
 *   - Pré-remplissage depuis AzuraCast (Évolution 2 — sept. 2026)
 *
 * Exposé global (window.*) :
 *   chargerGrille, ouvrirModalBloc, sauvegarderBloc, supprimerBloc,
 *   dupliquerBloc, dupliquerBlocDepuisModal,
 *   ajouterCreneauSupp, genererCreneauxRepetition, viderCreneauxSupp,
 *   exporterGrille, telechargerExport, validerGrille,
 *   ouvrirModalCopierJour, copierJour,
 *   ouvrirModalVersions, creerVersion, activerVersion,
 *   ouvrirModalImport, importerGrille, publierGrille,
 *   selectColor, onTypeChange, appliquerPresetJour,
 *   _remplirBlocsDepuisAzura
 */
(function() {
    'use strict';

    // ── Wrapper fetch sécurisé (évite JSON.parse sur réponse HTML) ──
    async function apiFetch(url, options) {
        const r = await fetch(url, options);
        const ct = r.headers.get('content-type') || '';
        if (r.status === 401) throw new Error('Session expirée — rechargez la page');
        if (r.status === 0) throw new Error('Réseau indisponible (connexion perdue ?)');
        if (ct.includes('text/html')) throw new Error('Réponse inattendue (HTML au lieu de JSON)');
        try {
            return await r.json();
        } catch (e) {
            const text = await r.text().catch(() => '');
            throw new Error('Réponse non-JSON : ' + (text.substring(0, 80) || 'vide'));
        }
    }

    // ── Constantes ──
    const JOURS_MAP = {1:'lundi',2:'mardi',3:'mercredi',4:'jeudi',5:'vendredi',6:'samedi',7:'dimanche'};
    const JOURS_LABELS = {1:'Lundi',2:'Mardi',3:'Mercredi',4:'Jeudi',5:'Vendredi',6:'Samedi',7:'Dimanche'};
    const JOURS_COURTS = {1:'Lun',2:'Mar',3:'Mer',4:'Jeu',5:'Ven',6:'Sam',7:'Dim'};
    const GRID_START = 6;
    const GRID_END = 24;
    const TOTAL_HOURS = GRID_END - GRID_START;
    const DISPLAY_HOURS = [6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,0];
    const H = 50; // hauteur par heure en px

    // Palette de couleurs (sera écrasée par l'API si dispo)
    let PALETTE = [
        {name:"Vert AIRVS",hex:"#1DB954"},{name:"Rouge Outre-Manche",hex:"#E8405E"},
        {name:"Violet Mary",hex:"#A855F7"},{name:"Bleu Baleine",hex:"#3B82F6"},
        {name:"Bleu Atlantique",hex:"#0EA5E9"},{name:"Orange Europe",hex:"#F59E0B"},
        {name:"Rouge Metal",hex:"#EF4444"},{name:"Rose Funk",hex:"#EC4899"},
        {name:"Cyan Jazz",hex:"#06B6D4"},{name:"Violet Cinéma",hex:"#8B5CF6"}
    ];

    let grilleData = null; // Données complètes de la grille

    // ── Utilitaires ──
    const $ = id => document.getElementById(id);

    function timeToPercent(t) {
        const [h, m] = t.split(':').map(Number);
        let mins = h * 60 + m;
        if (mins < GRID_START * 60) mins += 24 * 60; // passage minuit
        return ((mins - GRID_START * 60) / (TOTAL_HOURS * 60)) * 100;
    }

    function todayJour() {
        const jsDay = new Date().getDay();
        return [6, 0, 1, 2, 3, 4, 5][jsDay] + 1; // 1=lundi
    }

    function dbIdFromId(id) {
        return id ? parseInt(id.replace('bloc-', '').replace('sub-', '')) : null;
    }

    // ── Toast ──
    window.showToast = window.showToast || function(msg, type) {
        const existing = document.querySelector('.airvs-toast');
        if (existing) existing.remove();
        const div = document.createElement('div');
        div.className = 'airvs-toast';
        const bgClass = type === 'error' ? 'danger' : type === 'warning' ? 'warning' : 'success';
        div.innerHTML = `<div class="alert alert-${bgClass} alert-dismissible py-2 mb-0 shadow">
            ${msg}<button type="button" class="btn-close btn-close-sm" data-bs-dismiss="alert"></button></div>`;
        document.body.appendChild(div);
        setTimeout(() => { if (div.parentNode) div.remove(); }, 4000);
    };

    // ── Charger la grille ──
    window.chargerGrille = async function() {
        try {
            const json = await apiFetch('/api/grille_editoriale/data?t=' + Date.now());
            if (json.status !== 'ok') throw new Error(json.message);
            grilleData = json.data;
            if (grilleData.meta && grilleData.meta.palette) {
                PALETTE = grilleData.meta.palette;
            }
            $('versionLabel').textContent = grilleData.meta.label;
            renderGrille();
            renderPalette();
        } catch (e) {
            console.error('Erreur chargement grille:', e);
            showToast('Erreur chargement: ' + e.message, 'error');
        }
    };

    // ── Rendu de la grille ──
    function renderGrille() {
        const grid = $('grilleGrid');
        if (!grilleData) return;
        const schedule = grilleData.schedule;
        const today = todayJour();
        let html = '';

        // Coin supérieur gauche
        html += '<div class="ge-corner">HEURE</div>';

        // En-têtes jours
        for (let j = 1; j <= 7; j++) {
            const isToday = j === today;
            html += `<div class="ge-day-header ${isToday ? 'ge-today-header' : ''}" 
                          onclick="ouvrirModalBloc(null, ${j})" title="Cliquer pour ajouter un bloc">
                          ${JOURS_LABELS[j]}</div>`;
        }

        // Colonne des heures
        html += '<div>';
        DISPLAY_HOURS.forEach(h => {
            const label = h < 10 ? '0' + h + ':00' : h + ':00';
            html += `<div class="ge-time-label">${label}</div>`;
        });
        html += '</div>';

        // Colonnes jours
        for (let j = 1; j <= 7; j++) {
            const cle = JOURS_MAP[j];
            const dayData = schedule[cle];
            const blocks = dayData ? dayData.blocks : [];

            html += `<div class="ge-day-col">`;
            html += `<div style="position:relative; height:${TOTAL_HOURS * H}px;">`;

            // Lignes horaires
            for (let h = 0; h <= TOTAL_HOURS; h++) {
                html += `<div class="ge-hour-line" style="top:${(h / TOTAL_HOURS) * 100}%;${h >= 17 ? ' border-top:1px dashed rgba(0,0,0,0.15);' : ''}"></div>`;
            }

            // Blocs
            blocks.forEach(block => {
                const top = timeToPercent(block.start);
                let height = timeToPercent(block.end) - top;
                if (height <= 0) height = (timeToPercent('01:00') - top);
                const bg = block.color + '18';
                const typeColors = {
                    focus: { bg: '#e3f2fd', color: '#1565c0' },
                    emission: { bg: '#f3e5f5', color: '#7b1fa2' },
                    chronique: { bg: '#e8f5e9', color: '#2e7d32' },
                    interview: { bg: '#fce4ec', color: '#c62828' },
                    meteo: { bg: '#e0f7fa', color: '#00838f' },
                    infos: { bg: '#fff8e1', color: '#f57f17' },
                    special: { bg: '#fff3e0', color: '#e65100' }
                };
                const tc = typeColors[block.type] || typeColors.focus;

                html += `<div class="ge-block" 
                    style="top:${top}%; height:${height}%; background:${bg}; border-left-color:${block.color};"
                    onclick="ouvrirModalBloc('${block.id}')" title="${block.title}\n${block.start}-${block.end}">
                    <div class="ge-gb-title">${block.title}</div>
                    <span class="gb-type" style="background:${tc.bg}; color:${tc.color};">${block.type}</span>
                    ${block.host ? '<div class="ge-gb-host"><i class="bi bi-person"></i> ' + block.host + '</div>' : ''}
                </div>`;
            });

            html += '</div></div>';
        }

        // ── Ligne Nuit (01:00 - 06:00) ──
        html += '<div class="ge-corner" style="background:#1a1a2e; font-size:0.7rem; padding:0.3rem;">🌙 Nuit</div>';
        for (let j = 1; j <= 7; j++) {
            html += `<div style="background:linear-gradient(180deg,#1a1a2e,#0d0d1a); color:#6b7280; text-align:center; padding:0.5rem 0.2rem; font-size:0.75rem; border-left:1px solid rgba(255,255,255,0.05);">
                01:00 – 06:00<br><span style="font-size:0.65rem; opacity:0.6;">Programme nuit</span>
            </div>`;
        }

        grid.innerHTML = html;
    }

    // ── Palette de couleurs ──
    function renderPalette() {
        const container = $('colorPalette');
        if (!container) return;
        container.innerHTML = PALETTE.map((c, i) =>
            `<div class="color-swatch" style="background:${c.hex};" 
                  title="${c.name}" data-color="${c.hex}" 
                  onclick="selectColor(this, '${c.hex}')"></div>`
        ).join('');
    }

    let selectedColor = '#1DB954';
    window.selectColor = function(el, hex) {
        document.querySelectorAll('.color-swatch').forEach(s => s.classList.remove('selected'));
        if (el) el.classList.add('selected');
        selectedColor = hex;
        const custom = $('blocCouleurCustom');
        if (custom) custom.value = hex;
    };

    const customColorEl = $('blocCouleurCustom');
    if (customColorEl) {
        customColorEl.addEventListener('input', function() {
            selectedColor = this.value;
            document.querySelectorAll('.color-swatch').forEach(s => s.classList.remove('selected'));
        });
    }

    // ── Gestion type libre ──
    window.onTypeChange = function() {
        const libreEl = $('blocTypeLibre');
        const typeEl = $('blocType');
        if (libreEl && typeEl) libreEl.style.display = typeEl.value === 'libre' ? 'block' : 'none';
    };

    // ── Gestion presets jours ──
    window.appliquerPresetJour = function(preset) {
        const map = { tous: [1,2,3,4,5,6,7], semaine: [1,2,3,4,5], saufven: [1,2,3,4,6,7], weekend: [6,7] };
        for (let j = 1; j <= 7; j++) {
            const cb = document.getElementById('jc' + j);
            if (cb) cb.checked = (map[preset] || []).includes(j);
        }
    };

    function getJoursSelectionnes() {
        const jours = [];
        for (let j = 1; j <= 7; j++) {
            const cb = document.getElementById('jc' + j);
            if (cb && cb.checked) jours.push(j);
        }
        return jours;
    }

    function setJoursSelectionnes(liste) {
        for (let j = 1; j <= 7; j++) {
            const cb = document.getElementById('jc' + j);
            if (cb) cb.checked = liste.includes(j);
        }
    }

    // ── Modal Bloc (Création / Édition) ──
    window.ouvrirModalBloc = function(blocId, prefillJour) {
        const modal = bootstrap.Modal.getOrCreateInstance($('modalBloc'));
        const isEdit = blocId !== null && blocId !== undefined;

        $('modalBlocTitle').textContent = isEdit ? 'Modifier le bloc' : 'Nouveau bloc';
        $('btnSupprimerBloc').style.display = isEdit ? 'inline-block' : 'none';
        $('btnDupliquerBloc').style.display = isEdit ? 'inline-block' : 'none';

        const jourBoxes = document.querySelectorAll('#jourCheckboxes input');
        const presetsBtns = document.querySelectorAll('#jourPresets button');

        if (isEdit && grilleData) {
            let bloc = null;
            let blocJourNum = null;
            for (const [num, cle] of Object.entries(JOURS_MAP)) {
                const dayBlocks = grilleData.schedule[cle]?.blocks || [];
                bloc = dayBlocks.find(b => b.id === blocId);
                if (bloc) { blocJourNum = parseInt(num); break; }
            }
            if (!bloc) { showToast('Bloc introuvable', 'error'); return; }

            $('blocDbId').value = bloc.db_id || dbIdFromId(blocId);
            $('blocTitre').value = bloc.title;
            $('blocDebut').value = bloc.start;
            $('blocFin').value = bloc.end;
            $('blocAnimateur').value = bloc.host || '';
            $('blocDescription').value = bloc.description || '';
            selectColor(null, bloc.color);

            const typeVal = bloc.type;
            const select = $('blocType');
            const libreOption = select.querySelector('option[value="libre"]');
            if ([...select.options].some(o => o.value === typeVal)) {
                select.value = typeVal;
                $('blocTypeLibre').style.display = 'none';
            } else if (typeVal) {
                select.value = 'libre';
                $('blocTypeLibre').value = typeVal;
                $('blocTypeLibre').style.display = 'block';
            }

            setJoursSelectionnes([blocJourNum]);
            jourBoxes.forEach(cb => cb.disabled = true);
            presetsBtns.forEach(b => b.disabled = true);

            // Un bloc existant = un seul créneau : zone masquée et vidée
            if ($('zoneCreneauxSupp')) $('zoneCreneauxSupp').style.display = 'none';
            viderCreneauxSupp();

        } else {
            $('formBloc').reset();
            $('blocDbId').value = '';
            $('blocDebut').value = '06:00';
            $('blocFin').value = '23:00';
            $('blocTypeLibre').style.display = 'none';
            selectColor(null, '#1DB954');

            // Création : les créneaux répétés sont proposés d'emblée
            if ($('zoneCreneauxSupp')) $('zoneCreneauxSupp').style.display = '';
            viderCreneauxSupp();

            if (prefillJour) {
                setJoursSelectionnes([prefillJour]);
            } else {
                setJoursSelectionnes([1]);
            }
            jourBoxes.forEach(cb => cb.disabled = false);
            presetsBtns.forEach(b => b.disabled = false);
        }

        modal.show();
    };

    // ── Sauvegarder un bloc ──
    window.sauvegarderBloc = async function() {
        const dbId = $('blocDbId').value;
        const isEdit = !!dbId;

        let typeValeur = $('blocType').value;
        if (typeValeur === 'libre') {
            typeValeur = $('blocTypeLibre').value.trim();
            if (!typeValeur) { showToast('Précisez le nom du type personnalisé', 'warning'); return; }
        }

        const payload = {
            heure_debut: $('blocDebut').value,
            heure_fin: $('blocFin').value,
            titre: $('blocTitre').value.trim(),
            type: typeValeur,
            animateur: $('blocAnimateur').value.trim(),
            description: $('blocDescription').value.trim(),
            couleur: selectedColor
        };

        if (!payload.titre) { showToast('Le titre est requis', 'warning'); return; }
        if (payload.heure_debut === payload.heure_fin) { showToast('Les heures de début et fin ne peuvent pas être identiques', 'warning'); return; }

        try {
            if (isEdit) {
                const jours = getJoursSelectionnes();
                payload.jour_semaine = jours[0] || 1;

                const json = await apiFetch(`/api/grille_editoriale/bloc/${dbId}`, {
                    method: 'PUT',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify(payload)
                });
                if (json.status === 'ok') {
                    showToast(json.message, 'success');
                    bootstrap.Modal.getInstance($('modalBloc')).hide();
                    chargerGrille();
                } else {
                    showToast(json.message, 'error');
                }
            } else {
                const jours = getJoursSelectionnes();
                if (!jours.length) { showToast('Sélectionnez au moins un jour', 'warning'); return; }

                // Créneaux répétés : le créneau principal + les créneaux
                // supplémentaires du modal. Chaque créneau × jour coché =
                // un POST = un bloc ; le contrôle de chevauchement serveur
                // s'applique individuellement à chaque créneau/jour.
                const cr = lireCreneauxSupp();
                if (cr.incomplets > 0) {
                    showToast('Créneau supplémentaire incomplet : renseignez début ET fin (ou retirez la ligne)', 'warning');
                    return;
                }
                const creneaux = [{ debut: payload.heure_debut, fin: payload.heure_fin }, ...cr.valides];
                for (let i = 1; i < creneaux.length; i++) {
                    if (creneaux[i].debut === creneaux[i].fin) {
                        showToast(`Créneau supplémentaire n°${i + 1} : début et fin identiques`, 'warning');
                        return;
                    }
                }

                let ok = 0, erreurs = [];
                for (const j of jours) {
                    for (const c of creneaux) {
                        const p = { ...payload, jour_semaine: j, heure_debut: c.debut, heure_fin: c.fin };
                        try {
                            const json = await apiFetch('/api/grille_editoriale/bloc', {
                                method: 'POST',
                                headers: {'Content-Type': 'application/json'},
                                body: JSON.stringify(p)
                            });
                            if (json.status === 'ok') ok++;
                            else erreurs.push(JOURS_LABELS[j] + ' ' + c.debut + ' : ' + json.message);
                        } catch (e) {
                            erreurs.push(JOURS_LABELS[j] + ' ' + c.debut + ' : ' + e.message);
                        }
                    }
                }
                if (ok > 0) {
                    bootstrap.Modal.getInstance($('modalBloc')).hide();
                    chargerGrille();
                    let msg = `${ok} bloc(s) créé(s)`;
                    if (jours.length > 1 || creneaux.length > 1) {
                        msg += ` (${creneaux.length} créneau(x) × ${jours.length} jour(s))`;
                    }
                    if (erreurs.length) msg += ` — ${erreurs.length} erreur(s)`;
                    showToast(msg, erreurs.length ? 'warning' : 'success');
                } else {
                    showToast(erreurs.join(' | '), 'error');
                }
            }
        } catch (e) {
            showToast('Erreur: ' + e.message, 'error');
        }
    };

    // ── Supprimer un bloc ──
    window.supprimerBloc = async function() {
        const dbId = $('blocDbId').value;
        if (!dbId) return;
        if (!confirm('Supprimer ce bloc et ses sous-blocs ?')) return;

        try {
            const json = await apiFetch(`/api/grille_editoriale/bloc/${dbId}`, { method: 'DELETE' });
            if (json.status === 'ok') {
                showToast(json.message, 'success');
                bootstrap.Modal.getInstance($('modalBloc')).hide();
                chargerGrille();
            } else {
                showToast(json.message, 'error');
            }
        } catch (e) {
            showToast('Erreur: ' + e.message, 'error');
        }
    };

    // ── Dupliquer un bloc (FEAT « copie de créneau ») ──
    // Cas d'usage : copier un bloc A à un AUTRE MOMENT de la journée (ou
    // vers un autre jour) en modifiant les horaires avant sauvegarde.
    // Principe : réutilise le modal bloc en mode CRÉATION (dbId vide →
    // POST /api/grille_editoriale/bloc) mais pré-rempli avec toutes les
    // données du bloc source. Les cases jours restent ACTIVES (contrairement
    // au mode édition) : on peut cocher plusieurs jours pour créer autant
    // de copies d'un coup ; le contrôle de chevauchement serveur protège
    // chaque jour indépendamment (si un jour chevauche, les autres sont
    // créés et l'erreur est remontée dans le toast).
    // Limite connue : les sous-blocs du bloc source ne sont pas copiés
    // (la route de création n'accepte pas les sous-blocs — cohérent avec
    // le reste de l'UI, qui ne permet pas non plus d'en créer).
    window.dupliquerBlocDepuisModal = function() {
        const dbId = $('blocDbId').value;
        if (!dbId) return;
        dupliquerBloc('bloc-' + dbId);
    };

    window.dupliquerBloc = function(blocId) {
        if (!grilleData) { showToast('Grille non chargée', 'error'); return; }

        // Retrouver le bloc source dans la grille affichée (même recherche
        // que ouvrirModalBloc, jours 1..7)
        let bloc = null, blocJourNum = null;
        for (const [num, cle] of Object.entries(JOURS_MAP)) {
            const dayBlocks = grilleData.schedule[cle]?.blocks || [];
            bloc = dayBlocks.find(b => b.id === blocId);
            if (bloc) { blocJourNum = parseInt(num); break; }
        }
        if (!bloc) { showToast('Bloc introuvable', 'warning'); return; }

        const modal = bootstrap.Modal.getOrCreateInstance($('modalBloc'));

        // Mode copie : pas de dbId (→ création à la sauvegarde), pas de
        // bouton Supprimer ni Dupliquer (le second appui n'a pas de sens
        // sans db_id), jour(s) actifs
        $('modalBlocTitle').textContent = 'Dupliquer le bloc';
        $('btnSupprimerBloc').style.display = 'none';
        $('btnDupliquerBloc').style.display = 'none';

        $('formBloc').reset();
        $('blocDbId').value = '';

        // Duplication : les créneaux répétés sont proposés (le créneau
        // principal est pré-rempli du bloc source, on peut ensuite générer
        // les répétitions « toutes les N h » ou les ajouter à la main)
        if ($('zoneCreneauxSupp')) $('zoneCreneauxSupp').style.display = '';
        viderCreneauxSupp();

        // Pré-remplissage identique au mode édition
        $('blocTitre').value = bloc.title;
        $('blocDebut').value = bloc.start;
        $('blocFin').value = bloc.end;
        $('blocAnimateur').value = bloc.host || '';
        $('blocDescription').value = bloc.description || '';
        selectColor(null, bloc.color);

        const typeVal = bloc.type;
        const select = $('blocType');
        if ([...select.options].some(o => o.value === typeVal)) {
            select.value = typeVal;
            $('blocTypeLibre').style.display = 'none';
        } else if (typeVal) {
            select.value = 'libre';
            $('blocTypeLibre').value = typeVal;
            $('blocTypeLibre').style.display = 'block';
        } else {
            select.value = 'focus';
            $('blocTypeLibre').style.display = 'none';
        }

        // Jours ACTIFS (différence clé avec le mode édition) : le jour
        // source est pré-coché, on peut le changer ou en cocher plusieurs
        const jourBoxes = document.querySelectorAll('#jourCheckboxes input');
        const presetsBtns = document.querySelectorAll('#jourPresets button');
        setJoursSelectionnes([blocJourNum]);
        jourBoxes.forEach(cb => cb.disabled = false);
        presetsBtns.forEach(b => b.disabled = false);

        modal.show();
    };

    // ═══ FEAT « créneaux répétés » ═══════════════════════════════════════
    // Créer le même bloc à plusieurs horaires d'un coup : le créneau
    // principal (Début/Fin) + des créneaux supplémentaires ajoutés dans le
    // modal (manuellement, ou générés par « répéter toutes les N h »).
    // Chaque créneau × chaque jour coché = un bloc créé (POST individuel,
    // donc le contrôle de chevauchement serveur s'applique à chacun).
    // Zone visible en création et duplication ; masquée en édition.

    function _fmtMinutes(mins) {
        const h = Math.floor(mins / 60) % 24;
        const m = mins % 60;
        return String(h).padStart(2, '0') + ':' + String(m).padStart(2, '0');
    }

    window.viderCreneauxSupp = function() {
        const liste = $('creneauxSuppListe');
        if (liste) liste.innerHTML = '';
    };

    window.ajouterCreneauSupp = function(debut, fin) {
        const liste = $('creneauxSuppListe');
        if (!liste) return;
        const row = document.createElement('div');
        row.className = 'd-flex align-items-center gap-2 mb-1 creneau-supp-row';
        row.innerHTML =
            '<input type="time" class="form-control form-control-sm" style="max-width:110px;" value="' + (debut || '') + '" aria-label="Début du créneau supplémentaire">' +
            '<span class="text-muted">&rarr;</span>' +
            '<input type="time" class="form-control form-control-sm" style="max-width:110px;" value="' + (fin || '') + '" aria-label="Fin du créneau supplémentaire">' +
            '<button type="button" class="btn btn-sm btn-outline-danger" title="Retirer ce créneau" onclick="this.closest(\'.creneau-supp-row\').remove()">&times;</button>';
        liste.appendChild(row);
    };

    function lireCreneauxSupp() {
        const valides = [];
        let incomplets = 0;
        document.querySelectorAll('#creneauxSuppListe .creneau-supp-row').forEach(row => {
            const ins = row.querySelectorAll('input[type="time"]');
            const d = ins[0] ? ins[0].value : '';
            const f = ins[1] ? ins[1].value : '';
            if (d && f) valides.push({ debut: d, fin: f });
            else if (d || f) incomplets++;
        });
        return { valides, incomplets };
    }

    window.genererCreneauxRepetition = function() {
        const debut = $('blocDebut') ? $('blocDebut').value : '';
        const fin = $('blocFin') ? $('blocFin').value : '';
        if (!debut || !fin || debut === fin) {
            showToast("Renseignez d'abord le créneau principal (début et fin différents)", 'warning');
            return;
        }
        const interval = parseInt($('repIntervalle') ? $('repIntervalle').value : '4', 10);
        const nombre = parseInt($('repNombre') ? $('repNombre').value : '3', 10);
        if (!(interval >= 1 && interval <= 12) || !(nombre >= 1 && nombre <= 10)) {
            showToast('Intervalle : 1 à 12 h — répétitions : 1 à 10', 'warning');
            return;
        }
        const [h1, m1] = debut.split(':').map(Number);
        const [h2, m2] = fin.split(':').map(Number);
        const s = h1 * 60 + m1;
        const duree = ((h2 * 60 + m2) - s + 1440) % 1440;

        // La génération REMPLACE les créneaux supplémentaires existants
        // (relancer « Générer » après ajustement de l'intervalle).
        viderCreneauxSupp();
        const generes = [];
        let arretNuit = '';
        for (let i = 1; i <= nombre; i++) {
            const st = (s + i * interval * 60) % 1440;
            // Plage nuit 01:00-06:00 : HORS grille (06:00 → 01:00). Un bloc
            // qui y démarrerait serait créé en base mais invisible sur le
            // dashboard et le site public → on arrête la génération là et
            // on prévient (l'utilisateur ajuste l'intervalle ou le départ).
            if (st >= 60 && st < 360) { arretNuit = _fmtMinutes(st); break; }
            const en = (st + duree) % 1440;
            ajouterCreneauSupp(_fmtMinutes(st), _fmtMinutes(en));
            generes.push(_fmtMinutes(st));
        }
        let msg = generes.length + ' créneau(x) généré(s)';
        if (generes.length) msg += ' : ' + generes.join(', ');
        if (arretNuit) {
            msg += ' — arrêt avant ' + arretNuit + ' (plage nuit 01:00-06:00, hors grille 06:00-01:00)';
            showToast(msg, 'warning');
        } else {
            showToast(msg, 'success');
        }
    };

    // ── Export ──
    window.exporterGrille = async function() {
        try {
            const json = await apiFetch('/api/grille_editoriale/export?t=' + Date.now());
            $('exportJsonBox').textContent = JSON.stringify(json, null, 2);
            bootstrap.Modal.getOrCreateInstance($('modalExport')).show();
        } catch (e) {
            showToast('Erreur export: ' + e.message, 'error');
        }
    };

    window.telechargerExport = function() {
        const text = $('exportJsonBox').textContent;
        const blob = new Blob([text], { type: 'application/json' });
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = 'grille.json';
        a.click();
        URL.revokeObjectURL(url);
    };

    // ── Validation ──
    window.validerGrille = async function() {
        try {
            const json = await apiFetch('/api/grille_editoriale/valider?t=' + Date.now());
            const container = $('validationResult');
            if (json.valide) {
                container.innerHTML = `
                    <div class="alert alert-success mb-3">
                        <h5 class="alert-heading"><i class="bi bi-check-circle-fill"></i> Grille valide</h5>
                        <p class="mb-0">${json.nb_blocs} bloc(s) configuré(s). Aucun chevauchement détecté.</p>
                    </div>`;
            } else {
                let html = `<div class="alert alert-danger mb-3"><h5 class="alert-heading">Erreurs</h5><ul class="mb-0">`;
                json.erreurs.forEach(e => html += `<li>${e}</li>`);
                html += '</ul></div>';
                if (json.avertissements.length) {
                    html += '<div class="alert alert-warning"><h6>Avertissements</h6><ul>';
                    json.avertissements.forEach(a => html += `<li>${a}</li>`);
                    html += '</ul></div>';
                }
                container.innerHTML = html;
            }
            bootstrap.Modal.getOrCreateInstance($('modalValidation')).show();
        } catch (e) {
            showToast('Erreur validation: ' + e.message, 'error');
        }
    };

    // ── Copier un jour ──
    window.ouvrirModalCopierJour = function() {
        bootstrap.Modal.getOrCreateInstance($('modalCopierJour')).show();
    };

    window.copierJour = async function() {
        const src = parseInt($('copierSrc').value);
        const dst = parseInt($('copierDst').value);
        if (src === dst) { showToast('Les jours doivent être différents', 'warning'); return; }

        try {
            const json = await apiFetch('/api/grille_editoriale/copier_jour', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({ jour_source: src, jour_destination: dst })
            });
            if (json.status === 'ok') {
                showToast(json.message, 'success');
                bootstrap.Modal.getInstance($('modalCopierJour')).hide();
                chargerGrille();
            } else {
                showToast(json.message, 'error');
            }
        } catch (e) {
            showToast('Erreur: ' + e.message, 'error');
        }
    };

    // ── Versions ──
    window.ouvrirModalVersions = async function() {
        const modalEl = $('modalVersions');
        const modal = bootstrap.Modal.getOrCreateInstance(modalEl);
        try {
            const json = await apiFetch('/api/grille_editoriale/versions?t=' + Date.now());
            if (json.status !== 'ok') throw new Error(json.message);

            // Formatteur de date FR
            function fmtDate(iso) {
                if (!iso) return '';
                try {
                    const d = new Date(iso);
                    if (isNaN(d)) return iso;
                    return d.toLocaleDateString('fr-FR', { day:'2-digit', month:'short', year:'numeric', hour:'2-digit', minute:'2-digit' });
                } catch { return iso; }
            }

            let html = '<div class="list-group">';
            json.versions.forEach(v => {
                // Escaping sécurisé pour data-label : encoder " en &quot; pour l'attribut HTML
                const safeLabel = v.label.replace(/&/g, '&amp;').replace(/"/g, '&quot;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
                const activeBadge = v.actif
                    ? '<span class="badge bg-success ms-2">Active</span>'
                    : '';
                const activateBtn = !v.actif
                    ? `<button class="btn btn-sm btn-outline-success" onclick="activerVersion(${v.id})" title="Activer cette version"><i class="bi bi-check-circle"></i> Activer</button>`
                    : '';
                const renameBtn = `<button class="btn btn-sm btn-outline-secondary" onclick="renommerVersion(${v.id}, this.dataset.label)" data-label="${safeLabel}" title="Renommer"><i class="bi bi-pencil"></i> Renommer</button>`;
                const duplicateBtn = `<button class="btn btn-sm btn-outline-info" onclick="dupliquerVersion(${v.id}, this.dataset.label)" data-label="${safeLabel}" title="Dupliquer"><i class="bi bi-copy"></i> Dupliquer</button>`;
                const deleteBtn = `<button class="btn btn-sm btn-outline-danger" onclick="supprimerVersion(${v.id}, this.dataset.label, ${v.actif})" data-label="${safeLabel}" title="Supprimer"><i class="bi bi-trash"></i> Supprimer</button>`;

                html += `<div class="list-group-item${v.actif ? ' list-group-item-success' : ''}">
                    <div class="d-flex align-items-center">
                        <div class="flex-grow-1" style="min-width:0;">
                            <div class="d-flex align-items-center flex-wrap gap-1">
                                <strong class="text-nowrap">${v.label}</strong>
                                ${activeBadge}
                            </div>
                            <small class="text-muted">${fmtDate(v.date_creation)}</small>
                        </div>
                        <div class="d-flex align-items-center flex-wrap gap-1 ms-2 flex-shrink-0">
                            ${renameBtn}${duplicateBtn}${activateBtn}${deleteBtn}
                        </div>
                    </div>
                </div>`;
            });
            html += '</div>';
            $('versionsList').innerHTML = html;
        } catch (e) {
            $('versionsList').innerHTML = `<div class="alert alert-danger">${e.message}</div>`;
        }
        modal.show();
    };

    window.creerVersion = async function() {
        const label = $('nouvelleVersion').value.trim();
        if (!label) { showToast('Nom requis', 'warning'); return; }
        try {
            const json = await apiFetch('/api/grille_editoriale/version', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({ label })
            });
            if (json.status === 'ok') {
                showToast(json.message, 'success');
                $('nouvelleVersion').value = '';
                ouvrirModalVersions();
            } else {
                showToast(json.message, 'error');
            }
        } catch (e) {
            showToast('Erreur: ' + e.message, 'error');
        }
    };

    window.activerVersion = async function(versionId) {
        try {
            const json = await apiFetch(`/api/grille_editoriale/version/activer/${versionId}`, { method: 'PUT' });
            if (json.status === 'ok') {
                showToast(json.message, 'success');
                // Fermer modale proprement + nettoyer backdrop
                const modalEl = $('modalVersions');
                const modalInstance = bootstrap.Modal.getInstance(modalEl);
                if (modalInstance) modalInstance.hide();
                document.querySelectorAll('.modal-backdrop').forEach(b => b.remove());
                document.body.classList.remove('modal-open');
                document.body.style.overflow = '';
                chargerGrille();
            } else {
                showToast(json.message, 'error');
            }
        } catch (e) {
            showToast('Erreur: ' + e.message, 'error');
        }
    };

    // ── Renommer une version ──
    window.renommerVersion = async function(versionId, ancienLabel) {
        const nouveauLabel = prompt('Nouveau nom de la version :', ancienLabel);
        if (!nouveauLabel || !nouveauLabel.trim() || nouveauLabel.trim() === ancienLabel) return;
        try {
            const json = await apiFetch(`/api/grille_editoriale/version/renommer/${versionId}`, {
                method: 'PUT',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({ label: nouveauLabel.trim() })
            });
            if (json.status === 'ok') {
                showToast(json.message, 'success');
                ouvrirModalVersions();
            } else {
                showToast(json.message, 'error');
            }
        } catch (e) {
            showToast('Erreur: ' + e.message, 'error');
        }
    };

    // ── Dupliquer une version ──
    window.dupliquerVersion = async function(versionId, label) {
        if (!confirm(`Dupliquer la version "${label}" ?\nUne copie inactive sera créée.`)) return;
        try {
            const json = await apiFetch(`/api/grille_editoriale/version/dupliquer/${versionId}`, { method: 'POST' });
            if (json.status === 'ok') {
                showToast(json.message, 'success');
                ouvrirModalVersions();
            } else {
                showToast(json.message, 'error');
            }
        } catch (e) {
            showToast('Erreur: ' + e.message, 'error');
        }
    };

    // ── Supprimer une version ──
    window.supprimerVersion = async function(versionId, label, estActive) {
        let msg = `Supprimer la version "${label}" et tous ses blocs ?\nCette action est irréversible.`;
        if (estActive) {
            msg = `⚠️ La version "${label}" est ACTIVE.\nElle sera désactivée puis supprimée.\nVous devrez activer une autre version ensuite.\n\nContinuer ?`;
        }
        if (!confirm(msg)) return;
        try {
            // Si active, désactiver d'abord
            if (estActive) {
                await apiFetch(`/api/grille_editoriale/version/desactiver/${versionId}`, { method: 'PUT' });
            }
            const json = await apiFetch(`/api/grille_editoriale/version/${versionId}`, { method: 'DELETE' });
            if (json.status === 'ok') {
                showToast(json.message, 'success');
                ouvrirModalVersions();
                chargerGrille();
            } else {
                showToast(json.message, 'error');
            }
        } catch (e) {
            showToast('Erreur: ' + e.message, 'error');
        }
    };

    // ── Import ──
    window.ouvrirModalImport = function() {
        $('importJsonInput').value = '';
        bootstrap.Modal.getOrCreateInstance($('modalImport')).show();
    };

    window.importerGrille = async function() {
        const text = $('importJsonInput').value.trim();
        if (!text) { showToast('Collez un JSON valide', 'warning'); return; }
        try {
            const data = JSON.parse(text);
            if (!data.schedule) throw new Error('Clé "schedule" manquante');
        } catch (e) {
            showToast('JSON invalide: ' + e.message, 'error');
            return;
        }
        if (!confirm('Cela remplacera intégralement la grille active. Continuer ?')) return;

        try {
            const json = await apiFetch('/api/grille_editoriale/import', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: text
            });
            if (json.status === 'ok') {
                showToast(json.message, 'success');
                bootstrap.Modal.getInstance($('modalImport')).hide();
                chargerGrille();
            } else {
                showToast(json.message, 'error');
            }
        } catch (e) {
            showToast('Erreur: ' + e.message, 'error');
        }
    };

    // ── Publier ──
    window.publierGrille = async function() {
        try {
            const json = await apiFetch('/api/grille_editoriale/publier', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'}
            });
            if (json.status === 'ok') {
                showToast(json.message, 'success');
            } else {
                showToast('Erreur publication: ' + json.message, 'error');
            }
        } catch (e) {
            showToast('Erreur publication: ' + e.message, 'error');
        }
    };

    // ═══════════════════════════════════════════════════════════════
    // ═══ PRÉ-REMPLISSAGE DEPUIS AZURACAST (Évolution 2 — sept. 2026) ═══
    // ═══════════════════════════════════════════════════════════════
    // Appelé par le bouton « Remplir depuis AzuraCast » dans la toolbar.
    // Reçoit les blocs de l'endpoint /api/azuracast/grille_editoriale
    // et crée les blocs correspondants via l'API grille_editoriale/bloc.
    //
    // Logique :
    //   - mode "auto" (1 playlist) → crée un bloc directement
    //   - mode "multi" (>1 playlists) → ne crée rien, affiche un badge
    // ═══════════════════════════════════════════════════════════════

    // ── Pile d'undo pour les remplissages AzuraCast ──
    // Chaque entrée = { ids: [bloc_db_ids], timestamp, label }
    let _azuraFillUndoStack = [];

    window._remplirBlocsDepuisAzura = async function(blocs, joursFiltre) {
        if (!blocs || !blocs.length) {
            showToast('Aucun bloc à pré-remplir', 'warning');
            return;
        }

        // joursFiltre : tableau de numéros ISO (1=Lun...7=Dim) ou null/undefined = tous les jours
        // Si joursFiltre est fourni, on ne crée des blocs QUE pour les jours dans ce filtre

        // Mapping jours abrégés → numéro ISO (Lun=1, Mar=2, … Dim=7)
        const JOURS_AZURA_MAP = { 'Lun': 1, 'Mar': 2, 'Mer': 3, 'Jeu': 4, 'Ven': 5, 'Sam': 6, 'Dim': 7 };

        // Couleurs par défaut pour les types de playlists
        const COULEURS_PLAYLIST = [
            '#1DB954', '#3B82F6', '#A855F7', '#F59E0B', '#EC4899',
            '#06B6D4', '#EF4444', '#8B5CF6', '#0EA5E9', '#E8405E'
        ];

        let crees = 0, ignores = 0, erreurs = 0;
        const createdIds = []; // IDs des blocs créés pour l'undo

        for (const bloc of blocs) {
            // Ne traiter que les blocs "auto" (1 playlist)
            if (bloc.mode !== 'auto') {
                ignores++;
                continue;
            }

            const pl = bloc.playlists[0];
            if (!pl) { ignores++; continue; }

            // Convertir start_time (HHMM int) en "HH:MM"
            const st = String(bloc.start_time).padStart(4, '0');
            const et = String(bloc.end_time).padStart(4, '0');
            const heureDebut = st.slice(0, 2) + ':' + st.slice(2);
            const heureFin = et.slice(0, 2) + ':' + et.slice(2);

            // Résoudre les jours
            const joursNums = (bloc.days || [])
                .map(d => JOURS_AZURA_MAP[d])
                .filter(d => d !== undefined);

            if (!joursNums.length) {
                // Si aucun jour spécifié, appliquer à tous les jours (1-7)
                joursNums.push(1, 2, 3, 4, 5, 6, 7);
            }

            // Appliquer le filtre de jours si spécifié
            const joursCibles = joursFiltre
                ? joursNums.filter(j => joursFiltre.includes(j))
                : joursNums;

            if (!joursCibles.length) {
                // Aucun jour du bloc ne correspond au filtre → ignorer
                ignores++;
                continue;
            }

            // Choisir une couleur (rotation selon l'index)
            const couleur = COULEURS_PLAYLIST[crees % COULEURS_PLAYLIST.length];

            // Créer le bloc pour chaque jour ciblé
            for (const jour of joursCibles) {
                const payload = {
                    heure_debut: heureDebut,
                    heure_fin: heureFin,
                    titre: pl.name,
                    type: 'emission',
                    animateur: '',
                    description: `AzuraCast : ${pl.num_songs} titres, poids ${pl.weight}, mode ${pl.order}`,
                    couleur: couleur,
                    jour_semaine: jour
                };

                try {
                    const json = await apiFetch('/api/grille_editoriale/bloc', {
                        method: 'POST',
                        headers: { 'Content-Type': 'application/json' },
                        body: JSON.stringify(payload)
                    });
                    if (json.status === 'ok') {
                        crees++;
                        if (json.id) createdIds.push(json.id);
                    } else {
                        erreurs++;
                        console.warn(`[grille] Erreur création bloc ${pl.name} (${JOURS_LABELS[jour]}):`, json.message);
                    }
                } catch (e) {
                    erreurs++;
                    console.warn(`[grille] Exception création bloc ${pl.name}:`, e.message);
                }
            }
        }

        // Stocker dans la pile d'undo
        if (createdIds.length > 0) {
            const joursLabel = joursFiltre
                ? joursFiltre.map(j => JOURS_COURTS[j]).join('/')
                : 'semaine';
            _azuraFillUndoStack.push({
                ids: createdIds,
                timestamp: Date.now(),
                label: `${createdIds.length} bloc(s) [${joursLabel}]`
            });
            _updateUndoButton();
        }

        // Rafraîchir la grille
        if (crees > 0) {
            await chargerGrille();
        }

        // Résumé
        let msg = `${crees} bloc(s) créé(s) depuis AzuraCast`;
        if (ignores > 0) msg += ` — ${ignores} ignoré(s) (multi-playlists)`;
        if (erreurs > 0) msg += ` — ${erreurs} erreur(s)`;
        showToast(msg, erreurs > 0 ? 'warning' : 'success');
    };

    // ── Undo dernier remplissage AzuraCast ──
    function _updateUndoButton() {
        const btn = document.getElementById('btn_annuler_remplissage');
        if (!btn) return;
        if (_azuraFillUndoStack.length > 0) {
            const last = _azuraFillUndoStack[_azuraFillUndoStack.length - 1];
            btn.classList.remove('d-none');
            btn.innerHTML = `<i class="bi bi-arrow-counterclockwise"></i> Annuler (${last.label})`;
        } else {
            btn.classList.add('d-none');
        }
    }

    window._annulerDernierRemplissage = async function() {
        if (_azuraFillUndoStack.length === 0) {
            showToast('Rien à annuler', 'warning');
            return;
        }
        const last = _azuraFillUndoStack[_azuraFillUndoStack.length - 1];
        if (!confirm(`Annuler le dernier remplissage (${last.label}) ?\n${last.ids.length} bloc(s) seront supprimés.`)) return;

        let supprimes = 0, erreurs = 0;
        for (const blocId of last.ids) {
            try {
                const json = await apiFetch(`/api/grille_editoriale/bloc/${blocId}`, { method: 'DELETE' });
                if (json.status === 'ok') {
                    supprimes++;
                } else {
                    erreurs++;
                    console.warn(`[grille] Erreur suppression bloc ${blocId}:`, json.message);
                }
            } catch (e) {
                erreurs++;
                console.warn(`[grille] Exception suppression bloc ${blocId}:`, e.message);
            }
        }

        // Retirer de la pile
        _azuraFillUndoStack.pop();
        _updateUndoButton();

        // Rafraîchir
        if (supprimes > 0) await chargerGrille();

        let msg = `${supprimes} bloc(s) annulé(s)`;
        if (erreurs > 0) msg += ` — ${erreurs} erreur(s)`;
        showToast(msg, erreurs > 0 ? 'warning' : 'success');
    };

    // ── Init ──
    chargerGrille();

})();
