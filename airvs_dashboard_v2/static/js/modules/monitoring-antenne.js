// Lot 2026.12.29-A — monitoring-antenne.js (V4)
/**
 * monitoring-antenne.js — Onglet « Monitoring antenne » du dashboard.
 *
 * Pourquoi ce module (retour exploitant 28-29/12 : « le lecteur V3 sort
 * complètement du dashboard… il ne répond pas — à revoir totalement ») :
 *   1. le lecteur EST le dashboard : cet onglet remplace la page séparée
 *      « lecteur V3 » — mêmes sidebar, thème et navigation qu'ailleurs ;
 *   2. la page ne se fige PLUS : elle interroge /api/monitoring/etat qui
 *      répond INSTANTANÉMENT depuis le cache de la sonde (aucun SSH déclenché
 *      par le navigateur) — plus jamais « INJOIGNABLE » partout pendant que
 *      SSH rame : les états transitoires sont explicites ;
 *   3. une carte par STATION × MACHINE : bandeau d'état proéminent
 *      (EN LECTURE / SERVICE ARRÊTÉ / MONITORING ARRÊTÉ / MACHINE
 *      INJOIGNABLE / VÉRIFICATION… / BASCULE EN COURS), titre en cours,
 *      commandes, volume, bascule d'hôte avec étapes + chrono.
 *
 * Les « outils du pont » (journal, spectre, flux, archives) restent gérés
 * par pont-player.js : ce module pilote la station via
 * window._pontSelectionnerStream(sid) et le bandeau de messages via
 * window._airvsMessageMonitoring(html, type, duree).
 *
 * Aucune autre fonction exposée sur window (sauf _monBascule pour le
 * bouton de réactivation en 1 clic).
 */
(function() {
    'use strict';

    var VERSION_UI = '2026.12.29-A';
    var POLL_MS = 5000;          // rafraîchissement de l'état (cache — instantané)
    var FETCH_TIMEOUT_MS = 8000; // si /etat ne répond pas en 8 s : bandeau dédié

    // Libellés / couleurs des streams (alignés sur config.py)
    var STREAMS = {
        stream12: { label: 'Station 7', nom: 'stream12' },
        stream6:  { label: 'Station 6', nom: 'stream6' }
    };
    var HOSTS = {
        dell:   { label: 'DELL .30', ip: '192.168.1.30' },
        k53sc:  { label: 'K53SC .37', ip: '192.168.1.37' },
        stopped:{ label: 'Arrêté', ip: '' }
    };

    var dernierEtat = null;          // dernier /api/monitoring/etat réussi
    var tentativesEchouees = 0;      // reprises après perte du dashboard
    var basculeEnCours = {};         // sid -> true pendant une bascule
    var volumeEnCours = {};          // sid -> true pendant un réglage volume

    // ── Helpers ──
    function $(id) { return document.getElementById(id); }

    function streamLabel(sid) {
        return (STREAMS[sid] ? STREAMS[sid].label : sid) + ' (' + sid + ')';
    }
    function hostLabel(h) {
        return HOSTS[h] ? HOSTS[h].label : (h || '—');
    }
    function fmtAge(sec) {
        if (sec === null || sec === undefined) return '—';
        if (sec < 60) return sec + ' s';
        if (sec < 3600) return Math.floor(sec / 60) + ' min ' + (sec % 60) + ' s';
        return Math.floor(sec / 3600) + ' h ' + Math.floor((sec % 3600) / 60) + ' min';
    }
    function fmtHeure(iso) {
        if (!iso) return '—';
        var m = /^(\d{4}-\d{2}-\d{2})T(\d{2}:\d{2}:\d{2})/.exec(iso);
        return m ? m[2] : iso;
    }

    function fetchAvecTimeout(url, options, ms) {
        var ctrl = new AbortController();
        var t = setTimeout(function() { ctrl.abort(); }, ms || FETCH_TIMEOUT_MS);
        var opts = Object.assign({}, options || {}, { signal: ctrl.signal });
        return fetch(url, opts).then(
            function(r) { clearTimeout(t); return r; },
            function(e) { clearTimeout(t); throw e; }
        );
    }

    function message(html, type, dureeMs) {
        if (typeof window._airvsMessageMonitoring === 'function') {
            window._airvsMessageMonitoring(html, type, dureeMs);
        }
    }

    // Réveille la sonde côté serveur (cache rafraîchi vite après une action)
    function reveillerSonde() {
        fetchAvecTimeout('/api/monitoring/sonde', { method: 'POST' }, 5000).catch(function() {});
    }

    // ── Bandeau d'état : LA table de vérité du lot 2026.12.29-A ──
    // Priorité : bascule en cours > assignment stopped > machine injoignable
    // (CONFIRMÉE après 3 échecs) > vérification > service actif/arrêté.
    function etatBanniere(sid, info) {
        var machine = dernierEtat && info.assigned_to !== 'stopped'
            ? (dernierEtat.machines[info.assigned_to] || null) : null;

        if (basculeEnCours[sid]) {
            return { classe: 'etat-action', icone: '⇄',
                     titre: 'BASCULE EN COURS…',
                     sous: 'Étapes et chrono dans la carte — jusqu\u2019à ~75 s sur machine chargée' };
        }
        if (info.assigned_to === 'stopped') {
            return { classe: 'etat-stopped', icone: '⏸',
                     titre: 'MONITORING ARRÊTÉ',
                     sous: 'Assignment « stopped » — choisissez une machine ci-dessous pour réactiver (1 clic)' };
        }
        if (info.etat_machine === 'injoignable') {
            var dep = machine && machine.sans_reponse_s !== null ? fmtAge(machine.sans_reponse_s) : '?';
            var dern = machine && machine.derniere_reussite ? ' · dernière réponse à ' + fmtHeure(machine.derniere_reussite) : '';
            return { classe: 'etat-injoignable', icone: '✖',
                     titre: 'MACHINE INJOIGNABLE',
                     sous: 'SSH sans réponse depuis ' + dep + ' (' +
                           (machine ? machine.echecs_consecutifs : '?') + ' échecs)' + dern };
        }
        if (info.etat_machine === 'verification' || !info.etat_machine || info.etat_machine === 'inconnu') {
            if (machine && machine.services && info.etat_service) {
                return { classe: 'etat-verification', icone: '⏳',
                         titre: 'VÉRIFICATION…',
                         sous: 'SSH sans réponse — dernier état connu : service ' + info.etat_service +
                               ' · confirmation en cours (jamais « injoignable » avant 3 échecs)' };
            }
            return { classe: 'etat-verification', icone: '⏳',
                     titre: 'VÉRIFICATION EN COURS…',
                     sous: 'Première sonde en cours (≤ 15 s) — la page reste réactive' };
        }
        // Machine OK (ou lente) : état du SERVICE
        var lenteur = info.etat_machine === 'lent'
            ? ' · SSH LENT ' + (info.latence_s !== null && info.latence_s !== undefined ? info.latence_s + ' s' : '') +
              (info.charge ? ' (charge ' + info.charge + ')' : '')
            : '';
        if (info.etat_service === 'active') {
            return { classe: 'etat-lecture', icone: '▶',
                     titre: 'EN LECTURE',
                     sous: 'sur ' + hostLabel(info.assigned_to) + lenteur };
        }
        if (!info.etat_service) {
            return { classe: 'etat-verification', icone: '⏳',
                     titre: 'ÉTAT DU SERVICE…',
                     sous: 'la sonde remonte l\u2019état de ' + hostLabel(info.assigned_to) + lenteur };
        }
        return { classe: 'etat-service-arrete', icone: '⏹',
                 titre: info.etat_service === 'failed' ? 'SERVICE EN ÉCHEC' : 'SERVICE ARRÊTÉ',
                 sous: 'sur ' + hostLabel(info.assigned_to) + ' — ▶ Démarrer ci-dessous' + lenteur };
    }

    // ── Badge SSH de la carte (état de la MACHINE assignée) — voir rendreCarte ──

    function rendreCarte(sid) {
        if (!dernierEtat || !dernierEtat.streams[sid]) return;
        var info = dernierEtat.streams[sid];
        var machine = info.assigned_to !== 'stopped'
            ? (dernierEtat.machines[info.assigned_to] || null) : null;

        // — Badge machine + badge SSH —
        var elMachine = $('mon_machine-' + sid);
        if (elMachine) {
            elMachine.textContent = info.assigned_to === 'stopped'
                ? 'aucune machine (stopped)'
                : hostLabel(info.assigned_to) + ' · ' + (HOSTS[info.assigned_to] ? HOSTS[info.assigned_to].ip : '');
        }
        var elSsh = $('mon_ssh-' + sid);
        if (elSsh) {
            var cls = 'badge mon-badge-ssh ', txt = 'SSH ', titre = '';
            if (info.assigned_to === 'stopped') {
                cls += 'etat-inconnu'; txt = 'SSH —'; titre = 'Stream arrêté — aucune machine';
            } else if (!machine) {
                cls += 'etat-verification'; txt = 'SSH VÉRIF…'; titre = 'Sonde en cours';
            } else if (machine.etat === 'ok') {
                cls += 'etat-ok'; txt = 'SSH OK · ' + machine.latence_s + ' s';
                titre = 'Dernière réponse à ' + fmtHeure(machine.derniere_reussite);
            } else if (machine.etat === 'lent') {
                cls += 'etat-lent'; txt = 'SSH LENT · ' + machine.latence_s + ' s';
                titre = 'Machine chargée (charge ' + (machine.charge || '?') + ') — reste utilisable';
            } else if (machine.etat === 'injoignable') {
                cls += 'etat-injoignable'; txt = 'SSH HORS LIGNE';
                titre = machine.derniere_erreur || 'SSH sans réponse';
            } else {
                cls += 'etat-verification'; txt = 'SSH VÉRIF…';
                titre = 'Confirmation en cours (échecs : ' + machine.echecs_consecutifs + ')';
            }
            elSsh.className = cls;
            elSsh.textContent = txt;
            elSsh.title = titre;
        }

        // — Bandeau d'état —
        var b = etatBanniere(sid, info);
        var elBanner = $('mon_banner-' + sid);
        if (elBanner) {
            elBanner.className = 'mon-banner ' + b.classe;
            $('mon_banner_titre-' + sid).textContent = b.icone + '  ' + b.titre;
            $('mon_banner_sous-' + sid).textContent = b.sous;
        }

        // — Titre en cours + ligne d'infos —
        var elTitre = $('mon_titre-' + sid);
        if (elTitre) {
            elTitre.textContent = info.titre_en_cours
                ? '🎵 Titre en cours : ' + info.titre_en_cours
                : '🎵 Titre en cours : —';
        }
        var elInfos = $('mon_infos-' + sid);
        if (elInfos) {
            var morceaux = [];
            morceaux.push('Service : ' + (info.etat_service || 'inconnu'));
            if (info.assigned_to !== 'stopped') {
                morceaux.push('Machine : ' + hostLabel(info.assigned_to));
                if (machine) {
                    if (machine.uptime) morceaux.push('up ' + machine.uptime);
                    if (machine.charge) morceaux.push('charge ' + machine.charge);
                }
            }
            elInfos.textContent = morceaux.join(' · ');
        }

        // — Volume (valeur du cache ; on n'écrase pas un slider manipulé) —
        var slider = $('mon_volume-' + sid);
        var vLabel = $('mon_volume_label-' + sid);
        if (slider && vLabel) {
            var volume = info.volume;
            if (volumeEnCours[sid]) {
                vLabel.textContent = '…';
            } else if (volume === null || volume === undefined) {
                vLabel.textContent = info.assigned_to === 'stopped'
                    ? 'arrêté' : 'n/d';
                vLabel.title = 'Volume lu par la sonde — indisponible tant que la machine ne répond pas';
            } else {
                vLabel.textContent = volume + '%';
                vLabel.title = '';
                if (document.activeElement !== slider) slider.value = volume;
            }
            slider.disabled = (info.assigned_to === 'stopped') || volumeEnCours[sid];
        }

        // — Sélecteur d'hôte (bascule / réactivation) —
        var select = $('mon_host-' + sid);
        if (select) {
            if (!select.dataset.rempli || select.dataset.streams !== (info.available_hosts || []).join(',')) {
                var html = '';
                (info.available_hosts || []).forEach(function(h) {
                    html += '<option value="' + h + '">' + hostLabel(h) + '</option>';
                });
                html += '<option value="stopped">⏹ Arrêter le monitoring</option>';
                select.innerHTML = html;
                select.dataset.rempli = '1';
                select.dataset.streams = (info.available_hosts || []).join(',');
            }
            if (!basculeEnCours[sid] && select.value !== info.assigned_to) {
                select.value = info.assigned_to;
            }
            select.disabled = !!basculeEnCours[sid];
        }
        var note = $('mon_host_note-' + sid);
        if (note) {
            note.textContent = basculeEnCours[sid]
                ? 'bascule en cours — ne pas fermer la page'
                : 'une seule station par machine (carte son)';
        }

        // — Boutons d'action : actifs SAUF assignment stopped (rien à
        //    démarrer : la réactivation passe par le sélecteur) ou action
        //    déjà en cours. Une machine injoignable ne désactive PAS les
        //    boutons : la réponse SSH (même lente) est la réponse réelle. —
        var arret = (info.assigned_to === 'stopped');
        document.querySelectorAll('[data-mon-action][data-mon-stream="' + sid + '"]').forEach(function(btn) {
            var action = btn.dataset.monAction;
            if (action === 'journal') { btn.disabled = false; return; }
            btn.disabled = arret || !!basculeEnCours[sid];
            btn.title = arret ? 'Stream arrêté — choisissez une machine ci-dessous pour réactiver'
                      : (basculeEnCours[sid] ? 'Bascule en cours…' : '');
        });
    }

    function rendreTout() {
        if (!dernierEtat) return;
        Object.keys(STREAMS).forEach(rendreCarte);

        // Ligne « sonde » du haut de page
        var infoSonde = $('mon_sonde_info');
        if (infoSonde && dernierEtat.sonde) {
            var cycles = Object.keys(dernierEtat.machines).map(function(h) {
                return dernierEtat.machines[h].dernier_cycle;
            }).filter(Boolean).sort();
            infoSonde.textContent = 'intervalle ' + dernierEtat.sonde.intervalle_s + ' s · dernier cycle ' +
                                    (cycles.length ? fmtHeure(cycles[cycles.length - 1]) : 'en cours');
        }
    }

    // ── Polling /api/monitoring/etat (cache — instantané) ──
    function rafraichirEtat() {
        return fetchAvecTimeout('/api/monitoring/etat?t=' + Date.now())
            .then(function(r) {
                if (!r.ok) throw new Error('HTTP ' + r.status);
                return r.json();
            })
            .then(function(data) {
                if (data.status !== 'ok' || !data.streams) throw new Error('réponse invalide');
                dernierEtat = data;
                tentativesEchouees = 0;
                var perdu = $('mon_connexion_perdue');
                if (perdu) perdu.style.display = 'none';
                rendreTout();
            })
            .catch(function() {
                tentativesEchouees++;
                var perdu = $('mon_connexion_perdue');
                var essai = $('mon_connexion_tentative');
                if (perdu) perdu.style.display = '';
                if (essai) essai.textContent = 'tentative n° ' + tentativesEchouees;
                // NB : perte du DASHBOARD ≠ machine injoignable : les cartes
                // gardent leur dernier état connu et reprendront au retour.
            });
    }

    // ── Actions service (start / stop / restart) ──
    function actionService(sid, action) {
        var cible = dernierEtat && dernierEtat.streams[sid]
            ? hostLabel(dernierEtat.streams[sid].assigned_to) : '?';
        var libelles = { start: 'Démarrer', stop: 'Arrêter', restart: 'Redémarrer' };
        if (action !== 'start' &&
            !confirm(libelles[action] + ' le service de ' + streamLabel(sid) + ' sur ' + cible + ' ?')) {
            return;
        }
        message('⏳ ' + libelles[action] + ' sur ' + cible + '… (SSH — jusqu\u2019à 25 s sur machine chargée)', 'info', 0);
        fetchAvecTimeout('/api/airvs_player/' + sid + '/' + action, { method: 'POST' }, 40000)
            .then(function(r) { return r.json(); })
            .then(function(data) {
                message((data.status === 'success' ? '✓ ' : '⚠ ') + (data.message || ''),
                        data.status === 'success' ? 'success' : 'danger', 12000);
                reveillerSonde();
                setTimeout(rafraichirEtat, 1500);
            })
            .catch(function(err) {
                message('⚠ Action interrompue : ' + (err && err.message ? err.message : 'erreur réseau') +
                        ' — la page reste opérationnelle, réessayez.', 'danger', 12000);
            });
    }

    // ── Volume ──
    function reglerVolume(sid, valeur) {
        volumeEnCours[sid] = true;
        var vLabel = $('mon_volume_label-' + sid);
        if (vLabel) vLabel.textContent = valeur + '% …';
        fetchAvecTimeout('/api/monitoring/volume/' + sid, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ volume: parseInt(valeur, 10) })
        }, 20000)
            .then(function(r) { return r.json(); })
            .then(function(data) {
                volumeEnCours[sid] = false;
                if (data.status === 'ok') {
                    message('✓ Volume de ' + streamLabel(sid) + ' réglé à ' + data.volume + '%', 'success', 6000);
                } else {
                    message('⚠ ' + (data.message || 'Réglage du volume refusé.'), 'warning', 12000);
                }
                reveillerSonde();
                rafraichirEtat();
            })
            .catch(function(err) {
                volumeEnCours[sid] = false;
                message('⚠ Volume : ' + (err && err.name === 'AbortError'
                        ? 'la machine n\u2019a pas répondu à temps (chargée ?) — réessayez'
                        : 'erreur réseau vers le dashboard — réessayez'), 'danger', 12000);
                rafraichirEtat();
            });
    }

    // ── Bascule d'hôte (avec étapes + chrono dans la CARTE) ──
    var progresTimers = {};

    function afficherProgression(sid, etapes) {
        var box = $('mon_progress-' + sid);
        var steps = $('mon_progress_steps-' + sid);
        if (!box || !steps) return;
        box.style.display = '';
        var debut = Date.now();
        var numEtape = 0;
        var tick = function() {
            var ecoule = Math.round((Date.now() - debut) / 1000);
            var rendu = 'Bascule de ' + streamLabel(sid) + ' — ' + ecoule + ' s écoulées<br>';
            for (var i = 0; i < etapes.length; i++) {
                rendu += (i < numEtape ? '✓ ' : (i === numEtape ? '⏳ ' : '· ')) + etapes[i] + '<br>';
            }
            steps.innerHTML = rendu;
        };
        tick();
        progresTimers[sid] = setInterval(function() {
            if (numEtape < etapes.length - 1 && Date.now() - debut > (numEtape + 1) * 10000) {
                numEtape++;
            }
            tick();
        }, 1000);
    }

    function masquerProgression(sid) {
        if (progresTimers[sid]) { clearInterval(progresTimers[sid]); progresTimers[sid] = null; }
        var box = $('mon_progress-' + sid);
        if (box) box.style.display = 'none';
    }

    function boutonReactiver(sid, hostCible) {
        return ' <button type="button" class="btn btn-sm btn-outline-success py-0 px-2" ' +
               'style="font-size:.85em;" onclick="window._monBascule(\'' + sid + '\', \'' + hostCible + '\')">' +
               'Réactiver ' + streamLabel(sid) + ' sur ' + hostLabel(hostCible) + '</button>';
    }

    function bascule(sid, nouveauHost) {
        if (!nouveauHost || !sid || basculeEnCours[sid]) return;
        var info = dernierEtat && dernierEtat.streams[sid];
        var actuel = info ? info.assigned_to : '';
        if (nouveauHost === actuel) return;

        // Pré-annonce des streams qui seront ARRÊTÉS sur l'hôte cible
        // (une seule station par machine — conflit carte son ALSA).
        var arretes = [];
        if (dernierEtat) {
            Object.keys(dernierEtat.streams).forEach(function(autre) {
                if (autre !== sid && dernierEtat.streams[autre].assigned_to === nouveauHost) {
                    arretes.push(autre);
                }
            });
        }
        var avertissement = arretes.length
            ? '\n\n⚠ ' + arretes.map(streamLabel).join(', ') +
              (arretes.length > 1 ? ' seront ARRÊTÉS' : ' sera ARRÊTÉ') +
              ' sur ' + hostLabel(nouveauHost) + ' (une seule station par machine — carte son).'
            : '';
        if (!confirm('Basculer le monitoring de ' + streamLabel(sid) + '\n' +
                     'de ' + hostLabel(actuel) + ' vers ' + hostLabel(nouveauHost) + ' ?\n\n' +
                     'Le service actuel sera arrêté et le nouveau démarré.\n' +
                     'L\u2019audio peut être coupé quelques secondes.' + avertissement)) {
            rafraichirEtat(); // remet le sélecteur sur l'hôte réel
            return;
        }

        // Étapes affichées PENDANT la bascule (celles du backend, dans l'ordre)
        var etapes = [];
        if (actuel && actuel !== 'stopped') {
            etapes.push('Arrêt du service sur ' + hostLabel(actuel));
        }
        if (arretes.length) {
            etapes.push('Arrêt de ' + arretes.join(', ') + ' sur ' + hostLabel(nouveauHost) + ' (conflit carte son)');
        }
        etapes.push('Démarrage du service sur ' + hostLabel(nouveauHost) + ' (jusqu\u2019à 25 s si machine chargée)');
        etapes.push('Mise à jour de l\u2019assignment (monitoring_assignment.json)');

        basculeEnCours[sid] = true;
        afficherProgression(sid, etapes);
        rendreCarte(sid); // bandeau « BASCULE EN COURS »

        fetchAvecTimeout('/api/monitoring/switch/' + sid + '/' + nouveauHost, { method: 'POST' }, 95000)
            .then(function(r) { return r.json(); })
            .then(function(data) {
                basculeEnCours[sid] = false;
                masquerProgression(sid);
                if (data.status === 'success' || (data.status === 'ok' && data.changed === false)) {
                    var html = '✓ ' + (data.message || 'Bascule effectuée.') +
                               '<br><small>La carte ci-dessus repasse à l\u2019état réel dès la prochaine sonde.</small>';
                    (data.stopped_streams || []).forEach(function(s) {
                        var autre = s === 'stream12' ? 'k53sc' : 'dell';
                        html += '<br>' + boutonReactiver(s, autre);
                    });
                    message(html, 'success', 0);
                } else {
                    message('⚠ ' + (data.message || 'Échec de la bascule'), 'danger', 0);
                }
                reveillerSonde();
                rafraichirEtat();
            })
            .catch(function(err) {
                basculeEnCours[sid] = false;
                masquerProgression(sid);
                message('⚠ Bascule interrompue : ' + (err && err.message ? err.message : 'erreur réseau') +
                        '. Vérifiez l\u2019état des cartes puis réessayez.', 'danger', 0);
                rafraichirEtat();
            });
    }
    window._monBascule = bascule;

    // ── Câblage des événements (une seule fois) ──
    document.querySelectorAll('[data-mon-action]').forEach(function(btn) {
        btn.addEventListener('click', function() {
            var sid = this.dataset.monStream;
            var action = this.dataset.monAction;
            if (action === 'journal') {
                // Les outils du pont (journal en tête) passent sur cette station
                choisirStationOutils(sid);
                var outils = $('mon_tools_card');
                if (outils) outils.scrollIntoView({ behavior: 'smooth', block: 'start' });
                if (typeof window._pontRafraichirJournal === 'function') window._pontRafraichirJournal();
                return;
            }
            actionService(sid, action);
        });
    });

    Object.keys(STREAMS).forEach(function(sid) {
        var slider = $('mon_volume-' + sid);
        if (slider) {
            slider.addEventListener('input', function() {
                var l = $('mon_volume_label-' + sid);
                if (l) l.textContent = this.value + '%';
            });
            slider.addEventListener('change', function() {
                reglerVolume(sid, this.value);
            });
        }
        var select = $('mon_host-' + sid);
        if (select) {
            select.addEventListener('change', function() {
                bascule(sid, this.value);
            });
        }
    });

    // Boutons Station 7 / Station 6 des outils du pont
    function choisirStationOutils(sid) {
        document.querySelectorAll('[data-mon-tools]').forEach(function(b) {
            b.classList.toggle('active', b.dataset.monTools === sid);
        });
        var label = $('mon_tools_station');
        if (label) label.textContent = streamLabel(sid);
        if (typeof window._pontSelectionnerStream === 'function') {
            window._pontSelectionnerStream(sid);
        } else {
            console.warn('[monitoring-antenne] pont-player indisponible — outils non resynchronisés');
        }
    }
    document.querySelectorAll('[data-mon-tools]').forEach(function(b) {
        b.addEventListener('click', function() {
            choisirStationOutils(this.dataset.monTools);
        });
    });

    // ── Initialisation ──
    // Station des outils mémorisée dans l'URL (#stream6 / #stream12),
    // comme au lot 2026.12.28-A.
    var hashInitial = (location.hash || '').replace('#', '');
    choisirStationOutils(hashInitial === 'stream6' ? 'stream6' : 'stream12');

    rafraichirEtat();
    setInterval(rafraichirEtat, POLL_MS);

})();
