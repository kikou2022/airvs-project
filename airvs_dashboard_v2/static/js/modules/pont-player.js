// [P3-S3] Phase 3 Étape 3 — Extraction JS shazam-animateurs + pont-player
// MONITORING_UI_VERSION = "2026.12.29-A"
/**
 * pont-player.js — Module OUTILS DU PONT AzuraCast / RadioDJ
 *
 * Gère, pour la station sélectionnée (stream12 / stream6) :
 *   - journal du player, archives M3U, flux actif,
 *   - config des flux Icecast (changement, ajout, CORS, validation, sync),
 *   - spectre audio (Web Audio API), lecteur audio barre fixe.
 *
 * Lot 2026.12.29-A (retour exploitant 28-29/12 : « le lecteur V3 sort
 * complètement du dashboard… il ne répond pas — à revoir totalement ») :
 *   - le module est RECENTRÉ sur les outils du pont uniquement ;
 *   - l'ÉTAT du monitoring (2 cartes station×machine, bandeaux, volume,
 *     bascules) vit dans monitoring-antenne.js, qui pilote la sélection
 *     via window._pontSelectionnerStream(sid) ;
 *   - les anciens onglets/bandeaux de station (lot 2026.12.28-A) et la
 *     page séparée « lecteur V3 » sont remplacés par l'onglet dashboard
 *     « Monitoring antenne » ;
 *   - le polling du flux actif est ralenti (30 s) et ne tourne QUE si le
 *     pane monitoring est affiché (moins de SSH vers les machines).
 */
(function() {
    'use strict';
    // Station alimentant les outils (positionnée par monitoring-antenne.js
    // via window._pontSelectionnerStream, ou par l'URL #stream6/#stream12).
    var currentStreamId = 'stream12';
    var _selectionInitialeFaite = false;

    // fetch avec délai d'attente maîtrisé (AbortController) : évite les
    // « NetworkError when attempting to fetch resource » nus quand la
    // machine cible tarde à répondre. (lot 2026.12.28-A, conservé)
    function fetchAvecTimeout(url, options, ms) {
        var ctrl = new AbortController();
        var t = setTimeout(function() { ctrl.abort(); }, ms || 15000);
        var opts = Object.assign({}, options || {}, { signal: ctrl.signal });
        return fetch(url, opts).then(
            function(r) { clearTimeout(t); return r; },
            function(e) { clearTimeout(t); throw e; }
        );
    }

    // Bandeau de messages du panneau monitoring (remplace les alert bloquants)
    // Lot 2026.12.29-A : exposé pour monitoring-antenne.js (même bandeau).
    var monitoringMessageTimer = null;
    function monitoringMessage(html, type, dureeMs) {
        var box = document.getElementById('monitoring_message');
        var txt = document.getElementById('monitoring_message_text');
        if (!box || !txt) return;
        txt.innerHTML = html;
        box.className = 'alert alert-dismissible fade show mb-2 alert-' + (type || 'info');
        box.style.display = '';
        if (monitoringMessageTimer) clearTimeout(monitoringMessageTimer);
        if (dureeMs !== 0) {
            monitoringMessageTimer = setTimeout(function() {
                box.style.display = 'none';
            }, dureeMs || 9000);
        }
    }
    window._airvsMessageMonitoring = monitoringMessage;

    // ── Références DOM ──
    var archiveContent = document.getElementById('flux_archive_content');
    var actifContent = document.getElementById('flux_actif_content');
    var archiveCount = document.getElementById('flux_archive_count');
    var actifCount = document.getElementById('flux_actif_count');
    var lecteurCard = document.getElementById('lecteur_audio_card');
    var audioPlayer = document.getElementById('global_audio_player');
    var lecteurTitre = document.getElementById('lecteur_titre');
    var lecteurClose = document.getElementById('lecteur_close');

    // ════════════════════════════════════
    // JOURNAL DU PLAYER (station sélectionnée)
    // ════════════════════════════════════
    function fetchPlayerJournal() {
        fetch('/api/airvs_player/' + currentStreamId + '/journal?lignes=50&t=' + Date.now())
            .then(function(r) { return r.json(); })
            .then(function(data) {
                let terminal = document.getElementById('terminal_player_journal');
                // On affiche TOUJOURS data.journal même s'il est "vide" visuellement,
                // car le backend y met maintenant un message explicite quand stdout est vide.
                // Le fallback ci-dessous ne se déclenche que si data lui-même est cassé.
                let contenu = data.journal;
                if (!contenu) {
                    contenu = '[Réponse inattendue du serveur]\n' +
                              'status=' + (data.status || '?') + '\n' +
                              'Le backend n\'a renvoyé aucun champ "journal".';
                }
                // Préfixe visuel pour distinguer erreur / ok
                if (data.status === 'error') {
                    terminal.innerHTML = '<span style="color:#ff6b6b;">⚠ ' +
                                         contenu.replace(/</g, '&lt;').replace(/\n/g, '<br>') +
                                         '</span>';
                } else {
                    terminal.textContent = contenu;
                }
                terminal.scrollTop = terminal.scrollHeight;
            })
            .catch(function(err) {
                document.getElementById('terminal_player_journal').textContent =
                    'Erreur réseau lors de la récupération du journal : ' + err;
            });
    }

    document.getElementById('btn_player_journal_refresh').addEventListener('click', function() {
        document.getElementById('terminal_player_journal').textContent = 'Chargement...';
        fetchPlayerJournal();
    });

    // ════════════════════════════════════
    // ARCHIVES M3U (station sélectionnée)
    // ════════════════════════════════════
    function fetchArchivesList() {
        fetch('/api/airvs_archives/' + currentStreamId + '?t=' + Date.now())
            .then(function(r) { return r.json(); })
            .then(function(data) {
                if (data.status !== 'ok') return;
                let sel = document.getElementById('archive_date_select');
                let html = '<option value="">-- Choisir une date (' + data.archives.length + ' archives) --</option>';
                data.archives.forEach(function(a) {
                    html += '<option value="' + a.date + '">' + a.date + ' (' + a.nb_titres + ' titres, ' + a.taille_ko + ' Ko)</option>';
                });
                sel.innerHTML = html;
                // Sélectionner la date du jour par défaut (heure locale, pas UTC)
                let now = new Date();
                let today = now.getFullYear() + '-'
                    + String(now.getMonth() + 1).padStart(2, '0') + '-'
                    + String(now.getDate()).padStart(2, '0');
                if (data.archives.some(function(a) { return a.date === today; })) {
                    sel.value = today;
                    loadArchiveContent(today);
                }
            });
    }

    function loadArchiveContent(dateStr) {
        if (!dateStr) {
            archiveContent.textContent = 'Sélectionnez une date...';
            archiveCount.textContent = '0 titres';
            return;
        }
        fetch('/api/airvs_archive/' + currentStreamId + '/' + dateStr + '?t=' + Date.now())
            .then(function(r) { return r.json(); })
            .then(function(data) {
                if (data.status === 'ok') {
                    archiveContent.textContent = data.contenu || 'Archive vide.';
                    archiveContent.scrollTop = archiveContent.scrollHeight;
                    archiveCount.textContent = data.nb_titres + ' titres';
                } else {
                    archiveContent.textContent = data.message || 'Erreur';
                    archiveCount.textContent = '0 titres';
                }
            })
            .catch(function() {
                archiveContent.textContent = 'Erreur de chargement.';
            });
    }

    document.getElementById('archive_date_select').addEventListener('change', function() {
        loadArchiveContent(this.value);
    });

    document.getElementById('btn_archives_refresh').addEventListener('click', function() {
        fetchArchivesList();
    });

    // ── Bouton « Archive du jour » intelligent ──
    // Le fichier archive_{today}.m3u est généré par le service airvs-radio
    // (Debian 3) ou une tâche planifiée, pas par le dashboard.
    // Si le fichier n'existe pas encore, on affiche un message explicatif
    // au lieu de naviguer vers une page 404 brute.
    document.getElementById('btn_export_archive_today').addEventListener('click', function() {
        var btn = this;
        btn.disabled = true;
        var originalText = btn.innerHTML;
        btn.innerHTML = '⏳ Vérification…';

        fetch('/api/flux_status/' + currentStreamId + '?t=' + Date.now())
            .then(function(r) {
                if (!r.ok) throw new Error('HTTP ' + r.status);
                return r.json();
            })
            .then(function(data) {
                btn.disabled = false;
                btn.innerHTML = originalText;

                if (data.statut === 'ok' && data.nb_titres_archive > 0) {
                    // L'archive du jour existe, lancer le téléchargement
                    window.location.href = '/export_archive/' + currentStreamId;
                } else {
                    // Archive du jour non encore générée
                    var msg = '⏳ Archive du jour non encore disponible.\n\n';
                    if (data.nb_titres_actif > 0) {
                        msg += 'Le flux actif contient ' + data.nb_titres_actif + ' titre(s).\n';
                        msg += 'L\'archive journalière est générée automatiquement\n';
                        msg += 'par le service airvs-radio (généralement en fin de journée).\n\n';
                        msg += '→ Utilisez le bouton « Flux actif .m3u » pour télécharger\n   le fichier live en attendant.';
                    } else {
                        msg += 'Aucun titre en archive ni en flux actif pour le moment.\n';
                        msg += 'Le service airvs-radio est peut-être arrêté.';
                    }
                    alert(msg);
                }
            })
            .catch(function() {
                btn.disabled = false;
                btn.innerHTML = originalText;
                alert('Erreur de communication avec le serveur.');
            });
    });

    // ── Flux actif (M3U live) ──
    function fetchFluxStatus() {
        fetch('/api/flux_status/' + currentStreamId + '?t=' + Date.now())
            .then(function(res) { return res.json(); })
            .then(function(data) {
                if (data.statut === "ok") {
                    actifContent.textContent = data.actif || "Flux vide.";
                } else {
                    actifContent.textContent = data.message || "Erreur";
                }
                actifCount.textContent = data.nb_titres_actif + " titres dans la file RadioDJ";
            })
            .catch(function() {
                actifContent.textContent = "Impossible de contacter le pont.";
            });
    }

    // ════════════════════════════════════
    // SÉLECTEUR DE FLUX
    // ════════════════════════════════════

    let currentFluxConfig = null;

    // ── Charger la config des flux ──
    function fetchFluxConfig() {
        fetch('/api/flux_config?t=' + Date.now())
            .then(function(r) { return r.json(); })
            .then(function(data) {
                let sel = document.getElementById('flux_select');
                if (data.status !== 'ok') {
                    // Erreur (JSON corrompu ou autre)
                    sel.innerHTML = '<option value="">-- Erreur config --</option>';
                    console.error('Erreur flux_config :', data.message);
                    if (data.error_type === 'json_decode') {
                        alert('⚠️ Le fichier flux_radio.json local est invalide !\n\n'
                              + 'Erreur : ' + data.message + '\n\n'
                              + 'Suggestion : ' + (data.suggestion || ''));
                    }
                    return;
                }
                currentFluxConfig = data.config;
                let html = '';
                let fluxList = data.config.flux_disponibles || [];
                fluxList.forEach(function(f) {
                    let actif = f.id === data.config.flux_actif ? ' [ACTIF]' : '';
                    html += '<option value="' + f.id + '"' + (f.id === data.config.flux_actif ? ' selected' : '') + '>'
                            + f.nom + ' (' + (f.bitrate ? f.bitrate + 'k - ' : '') + f.codec + ')' + actif + '</option>';
                });
                if (fluxList.length === 0) {
                    html = '<option value="">-- Aucun flux configuré --</option>';
                    console.warn('Aucun flux dans flux_radio.json local. Ajoutez-en via le formulaire.');
                }
                sel.innerHTML = html;
                document.getElementById('btn_flux_switch').disabled = (fluxList.length === 0);
            })
            .catch(function(err) {
                console.error('Erreur fetchFluxConfig :', err);
            });
    }

    // ── Changer de flux actif ──
    document.getElementById('btn_flux_switch').addEventListener('click', function() {
        let sel = document.getElementById('flux_select');
        let newFluxId = sel.value;
        if (!newFluxId) return;
        if (currentFluxConfig && newFluxId === currentFluxConfig.flux_actif) {
            alert('Ce flux est déjà actif.');
            return;
        }
        if (!confirm('Changer le flux du player vers : ' + sel.options[sel.selectedIndex].text + ' ?\nLe service sera redémarré.')) return;
        let btn = this;
        btn.disabled = true;
        btn.innerHTML = '⏳ Changement...';
        fetch('/api/flux_config', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ flux_actif: newFluxId })
        })
        .then(function(r) { return r.json(); })
        .then(function(data) {
            btn.disabled = false;
            btn.innerHTML = '🔄 Changer de flux';
            alert(data.message);
            fetchFluxConfig();
            setTimeout(function() {
                fetchPlayerJournal();
            }, 2000);
        })
        .catch(function() {
            btn.disabled = false;
            btn.innerHTML = '🔄 Changer de flux';
            alert('Erreur de communication.');
        });
    });

    // ── Ajouter un flux ──
    document.getElementById('btn_flux_add_confirm').addEventListener('click', function() {
        let id = document.getElementById('flux_add_id').value.trim();
        let nom = document.getElementById('flux_add_nom').value.trim();
        let url = document.getElementById('flux_add_url').value.trim();
        let codec = document.getElementById('flux_add_codec').value;
        let bitrate = parseInt(document.getElementById('flux_add_bitrate').value) || 0;
        let detail = document.getElementById('flux_add_detail').value.trim();
        if (!id || !nom || !url) {
            alert('ID, nom et URL sont requis.');
            return;
        }
        let payload = { id: id, nom: nom, url: url, codec: codec };
        if (bitrate > 0) payload.bitrate = bitrate;
        if (detail) payload.detail = detail;
        fetch('/api/flux_config/add', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
        })
            .then(function(r) { return r.json(); })
            .then(function(data) {
                if (data.status === 'ok') {
                    alert(data.message);
                    document.getElementById('flux_add_id').value = '';
                    document.getElementById('flux_add_nom').value = '';
                    document.getElementById('flux_add_url').value = '';
                    document.getElementById('flux_add_bitrate').value = '';
                    document.getElementById('flux_add_detail').value = '';
                    document.getElementById('flux_add_form').classList.remove('show');
                    fetchFluxConfig();
                } else {
                    alert('Erreur : ' + data.message);
                }
            })
            .catch(function() {
                alert('Erreur de communication.');
            });
    });

    // ── Vérifier CORS Icecast ──
    document.getElementById('btn_flux_cors_check').addEventListener('click', function() {
        let sel = document.getElementById('flux_select');
        let fluxId = sel.value;
        if (!fluxId) {
            alert('Sélectionnez d\'abord un flux.');
            return;
        }
        let btn = this;
        btn.disabled = true;
        btn.innerHTML = '⏳ Vérification...';
        fetch('/api/flux_cors_check?flux=' + encodeURIComponent(fluxId) + '&t=' + Date.now())
            .then(function(r) { return r.json(); })
            .then(function(data) {
                btn.disabled = false;
                btn.innerHTML = '🔒 Vérifier CORS';
                if (data.status !== 'ok') {
                    alert('Erreur : ' + data.message);
                    return;
                }
                let msg = 'Flux : ' + data.flux_id + '\n';
                msg += 'URL : ' + data.url + '\n';
                msg += 'CORS : ' + (data.cors_ok ? '✅ Autorisé (' + data.cors_header + ')' : '❌ Non configuré') + '\n';
                msg += 'Content-Type : ' + data.content_type + '\n\n';
                if (data.cors_ok) {
                    msg += 'Le spectre audio fonctionnera en accès direct.';
                } else {
                    msg += 'Le spectre utilisera le proxy Flask via Debian 3 (automatique).\n';
                    msg += 'Pour configurer CORS sur Icecast, ajoutez dans icecast.xml :\n';
                    msg += '<http-headers>\n  <header name="Access-Control-Allow-Origin" value="*" />\n</http-headers>';
                }
                alert(msg);
            })
            .catch(function() {
                btn.disabled = false;
                btn.innerHTML = '🔒 Vérifier CORS';
                alert('Erreur de communication.');
            });
    });

    // ── Valider le JSON sur Debian 3 ──
    document.getElementById('btn_flux_validate_remote').addEventListener('click', function() {
        let btn = this;
        btn.disabled = true;
        btn.innerHTML = '⏳...';
        fetch('/api/flux_config/validate_remote?t=' + Date.now())
            .then(function(r) { return r.json(); })
            .then(function(data) {
                btn.disabled = false;
                btn.innerHTML = '✓ Valider';
                if (data.valide) {
                    alert('✅ ' + data.message);
                } else {
                    alert('❌ ' + data.message + '\n\n' + (data.suggestion || ''));
                }
            })
            .catch(function() {
                btn.disabled = false;
                btn.innerHTML = '✓ Valider';
                alert('Erreur de communication.');
            });
    });

    // ── Synchroniser le JSON local vers Debian 3 ──
    document.getElementById('btn_flux_sync_remote').addEventListener('click', function() {
        if (!confirm('Synchroniser le flux_radio.json LOCAL (Windows) vers Debian 3 ?\n'
                    + 'Le service airvs-radio sera redémarré.')) return;
        let btn = this;
        btn.disabled = true;
        btn.innerHTML = '⏳...';
        fetch('/api/flux_config/sync_remote', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' }
        })
            .then(function(r) { return r.json(); })
            .then(function(data) {
                btn.disabled = false;
                btn.innerHTML = '⇄ Sync';
                alert(data.message);
                if (data.status === 'ok') {
                    setTimeout(function() {
                        fetchPlayerJournal();
                    }, 2000);
                }
            })
            .catch(function() {
                btn.disabled = false;
                btn.innerHTML = '⇄ Sync';
                alert('Erreur de communication.');
            });
    });

    // ════════════════════════════════════
    // VISUALISEUR SPECTRE AUDIO (Web Audio API)
    // ════════════════════════════════════

    let audioCtx = null;
    let analyserNode = null;
    let spectrumAnimId = null;
    let spectrumActive = false;
    let spectrumMediaSourceCreated = false;  // Un seul createMediaElementSource par élément

    const spectrumCanvas = document.getElementById('spectrum_canvas');
    const spectrumCtx = spectrumCanvas.getContext('2d');
    const spectrumAudio = document.getElementById('spectrum_audio');
    const spectrumPlaceholder = document.getElementById('spectrum_placeholder');
    const btnSpectrumToggle = document.getElementById('btn_spectrum_toggle');

    // Ajuster la résolution du canvas à la taille réelle
    function resizeSpectrumCanvas() {
        let rect = spectrumCanvas.parentElement.getBoundingClientRect();
        spectrumCanvas.width = Math.floor(rect.width);
        spectrumCanvas.height = Math.floor(rect.height);
    }
    window.addEventListener('resize', function() {
        if (spectrumActive) resizeSpectrumCanvas();
    });

    // Palette de couleurs pour le spectre (dégradé bleu → cyan → vert)
    function spectrumBarColor(ratio) {
        // ratio = 0 (basses fréquences) à 1 (hautes fréquences)
        let r, g, b;
        if (ratio < 0.5) {
            // Bleu → Cyan
            let t = ratio * 2;
            r = Math.floor(20 * (1 - t));
            g = Math.floor(100 + 155 * t);
            b = Math.floor(200 + 55 * t);
        } else {
            // Cyan → Vert
            let t = (ratio - 0.5) * 2;
            r = Math.floor(20 + 30 * t);
            g = Math.floor(255 - 55 * t);
            b = Math.floor(255 - 200 * t);
        }
        return 'rgb(' + r + ',' + g + ',' + b + ')';
    }

    function drawSpectrum() {
        if (!analyserNode || !spectrumActive) return;
        spectrumAnimId = requestAnimationFrame(drawSpectrum);

        let bufferLength = analyserNode.frequencyBinCount;
        let dataArray = new Uint8Array(bufferLength);
        analyserNode.getByteFrequencyData(dataArray);

        let width = spectrumCanvas.width;
        let height = spectrumCanvas.height;

        // Fond sombre
        spectrumCtx.fillStyle = '#0a0a1a';
        spectrumCtx.fillRect(0, 0, width, height);

        // Nombre de barres à afficher (64 pour un bel equalizer)
        let numBars = 64;
        let step = Math.floor(bufferLength / numBars);
        let barWidth = Math.max(1, Math.floor(width / numBars) - 1);
        let barGap = 1;

        for (let i = 0; i < numBars; i++) {
            // Moyenner les fréquences dans cette bande
            let sum = 0;
            for (let j = 0; j < step; j++) {
                sum += dataArray[i * step + j];
            }
            let avg = sum / step;
            let barHeight = Math.max(1, (avg / 255) * height * 0.9);

            let x = i * (barWidth + barGap);
            let ratio = i / numBars;

            // Dégradé vertical dans chaque barre
            let gradient = spectrumCtx.createLinearGradient(x, height, x, height - barHeight);
            gradient.addColorStop(0, spectrumBarColor(ratio));
            gradient.addColorStop(0.7, spectrumBarColor(ratio));
            gradient.addColorStop(1, 'rgba(255,255,255,0.8)');
            spectrumCtx.fillStyle = gradient;
            spectrumCtx.fillRect(x, height - barHeight, barWidth, barHeight);

            // Reflet subtil en bas
            spectrumCtx.fillStyle = 'rgba(255,255,255,0.03)';
            spectrumCtx.fillRect(x, height - 2, barWidth, 2);
        }
    }

    btnSpectrumToggle.addEventListener('click', function() {
        if (spectrumActive) {
            // Arrêter
            spectrumActive = false;
            if (spectrumAnimId) cancelAnimationFrame(spectrumAnimId);
            spectrumAudio.pause();
            spectrumAudio.src = '';
            spectrumPlaceholder.style.display = '';
            btnSpectrumToggle.innerHTML = '🎧 Écouter';
            btnSpectrumToggle.classList.remove('btn-info');
            btnSpectrumToggle.classList.add('btn-outline-info');
            // Effacer le canvas
            spectrumCtx.fillStyle = '#0a0a1a';
            spectrumCtx.fillRect(0, 0, spectrumCanvas.width, spectrumCanvas.height);
            return;
        }

        // Récupérer l'URL du flux à écouter
        if (!currentFluxConfig || !currentFluxConfig.flux_disponibles || currentFluxConfig.flux_disponibles.length === 0) {
            alert('Aucun flux configuré.\n\n'
                  + 'Ajoutez un flux via le formulaire "➕ Ajouter un flux" ci-contre, '
                  + 'puis cliquez sur ⇄ Sync pour l\'envoyer vers Debian 3.');
            return;
        }

        // Priorité : flux sélectionné dans le dropdown > flux actif > premier flux disponible
        let selFluxId = document.getElementById('flux_select').value;
        let fluxActif = null;

        if (selFluxId) {
            fluxActif = currentFluxConfig.flux_disponibles.find(function(f) {
                return f.id === selFluxId;
            });
        }
        if (!fluxActif && currentFluxConfig.flux_actif) {
            fluxActif = currentFluxConfig.flux_disponibles.find(function(f) {
                return f.id === currentFluxConfig.flux_actif;
            });
        }
        if (!fluxActif) {
            // Fallback : premier flux disponible
            fluxActif = currentFluxConfig.flux_disponibles[0];
        }

        // Démarrer la lecture
        resizeSpectrumCanvas();
        spectrumPlaceholder.style.display = 'none';
        btnSpectrumToggle.innerHTML = '⏹ Arrêter';
        btnSpectrumToggle.classList.remove('btn-outline-info');
        btnSpectrumToggle.classList.add('btn-info');

        // Essayer d'abord l'URL directe (CORS doit être autorisé sur Icecast)
        // Si échec, basculer vers le proxy Flask
        let directUrl = fluxActif.url;
        let proxyUrl = '/api/stream_proxy/' + encodeURIComponent(fluxActif.id);

        function connectSpectrumAudio() {
            // Créer le contexte audio si nécessaire
            if (!audioCtx) {
                audioCtx = new (window.AudioContext || window.webkitAudioContext)();
            }
            if (audioCtx.state === 'suspended') {
                audioCtx.resume();
            }

            // Ne créer le MediaElementSource qu'une seule fois par élément audio
            if (!spectrumMediaSourceCreated) {
                let source = audioCtx.createMediaElementSource(spectrumAudio);
                analyserNode = audioCtx.createAnalyser();
                analyserNode.fftSize = 256;
                analyserNode.smoothingTimeConstant = 0.8;
                source.connect(analyserNode);
                analyserNode.connect(audioCtx.destination);
                spectrumMediaSourceCreated = true;
            }

            spectrumActive = true;
            drawSpectrum();
        }

        // Tentative 1 : via le proxy Flask (passe par Debian 3 → VPS OVH)
        // C'est le chemin prioritaire car le navigateur est sur Windows (pas d'internet)
        spectrumAudio.removeAttribute('crossorigin');
        spectrumAudio.src = proxyUrl;
        spectrumAudio.play().then(function() {
            connectSpectrumAudio();
        }).catch(function(err) {
            // Tentative 2 : accès direct au flux Icecast (si le navigateur a internet par un autre chemin)
            console.warn('Proxy échoué (' + err.message + '), tentative accès direct Icecast...');
            spectrumAudio.setAttribute('crossorigin', 'anonymous');
            spectrumAudio.src = directUrl;
            spectrumAudio.play().then(function() {
                connectSpectrumAudio();
            }).catch(function(err2) {
                alert('Impossible de lire le flux (proxy + direct) : ' + err2.message
                      + '\n\nVérifiez que Debian 3 est accessible en SSH et que le service Icecast fonctionne.');
                spectrumPlaceholder.style.display = '';
                btnSpectrumToggle.innerHTML = '🎧 Écouter';
                btnSpectrumToggle.classList.remove('btn-info');
                btnSpectrumToggle.classList.add('btn-outline-info');
            });
        });
    });

    // ════════════════════════════════════
    // LECTEUR AUDIO — Barre fixe basse
    // ════════════════════════════════════
    function ajusterPaddingLecteur() {
        if (lecteurCard.style.display !== 'none') {
            document.body.style.paddingBottom = '60px';
        } else {
            document.body.style.paddingBottom = '';
        }
    }

    if (lecteurCard && audioPlayer && lecteurClose) {
        document.addEventListener('click', function(e) {
            if (e.target.classList.contains('play-btn')) {
                lecteurTitre.textContent = e.target.dataset.artist + " - " + e.target.dataset.title;
                lecteurCard.style.display = 'block';
                audioPlayer.src = '/ecouter/' + e.target.dataset.id;
                audioPlayer.play().catch(function() {});
                ajusterPaddingLecteur();
            }
        });

        lecteurClose.addEventListener('click', function() {
            audioPlayer.pause();
            audioPlayer.src = '';
            lecteurCard.style.display = 'none';
            ajusterPaddingLecteur();
        });
    }

    // ════════════════════════════════════
    // SÉLECTION DE LA STATION DES OUTILS
    // (Lot 2026.12.29-A : pilotée par monitoring-antenne.js)
    // ════════════════════════════════════
    function selectionnerStream(sid) {
        if (sid !== 'stream12' && sid !== 'stream6') sid = 'stream12';
        if (sid === currentStreamId && _selectionInitialeFaite) return;
        currentStreamId = sid;
        _selectionInitialeFaite = true;
        try { history.replaceState(null, '', '#' + sid); } catch (e) {}
        fetchPlayerJournal();
        fetchArchivesList();
        fetchFluxStatus();
        fetchFluxConfig();
    }

    // Pont public pour monitoring-antenne.js (et usage manuel en console)
    window._pontSelectionnerStream = selectionnerStream;
    window._pontRafraichirJournal = fetchPlayerJournal;

    // INITIALISATION DU PONT
    // ════════════════════════════════════
    // Lot 2026.12.29-A : le flux actif est rafraîchi toutes les 30 s et
    // UNIQUEMENT quand le pane monitoring est affiché (avant : 10 s en
    // permanence — des SSH inutiles vers des machines parfois chargées).
    setInterval(function() {
        var pane = document.getElementById('nav-monitoring');
        if (pane && !pane.classList.contains('active')) return;
        fetchFluxStatus();
    }, 30000);

    // Onglet mémorisé dans l'URL (#stream6 / #stream12) — conservé du
    // lot 2026.12.28-A : les outils s'ouvrent sur la dernière station.
    var hashInitial = (location.hash || '').replace('#', '');
    selectionnerStream(hashInitial === 'stream6' ? 'stream6' : 'stream12');

})();
