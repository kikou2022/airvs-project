// [P3-S3] Phase 3 Étape 3 — Extraction JS shazam-animateurs + pont-player
/**
 * pont-player.js — Module Pont AzuraCast / RadioDJ
 * Gère : contrôle du player service, archives M3U, flux actif,
 *         sélecteur de flux, spectre audio (Web Audio API),
 *         lecteur audio barre fixe.
 *
 * Aucune fonction exposée sur window : tout est interne (addEventListener).
 */
(function() {
    'use strict';
    // Phase 1 multi-stations (2026-10-29) : stream actuellement sélectionné dans les tabs.
    // 'stream12' = Station 7 (DELL .30), 'stream6' = Station 6 (K53SC .37).
    // Toutes les routes de monitoring utilisent cette variable dans l'URL.
    var currentStreamId = 'stream12';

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
    // PONT AZURACAST / RADIODJ — PLAYER
    // ════════════════════════════════════

    // ── Status du player ──
    function fetchPlayerStatus() {
        fetch('/api/airvs_player/' + currentStreamId + '/status?t=' + Date.now())
            .then(function(r) { return r.json(); })
            .then(function(data) {
                let dot = document.getElementById('player_status_dot');
                let txt = document.getElementById('player_status_text');
                let uptime = document.getElementById('player_uptime');
                let titreEncours = document.getElementById('player_titre_en_cours');

                if (data.erreur) {
                    dot.style.background = '#dc3545';
                    txt.textContent = 'Inaccessible';
                    uptime.textContent = data.erreur;
                    titreEncours.textContent = '—';
                } else if (data.service_actif) {
                    dot.style.background = '#198754';
                    txt.textContent = 'En lecture';
                    uptime.textContent = data.service_depuis ? 'Depuis : ' + data.service_depuis : '';
                    titreEncours.textContent = data.titre_en_cours || '(aucun titre détecté)';
                } else {
                    dot.style.background = '#ffc107';
                    txt.textContent = 'Arrêté';
                    uptime.textContent = data.service_statut || '';
                    titreEncours.textContent = '—';
                }
            })
            .catch(function() {
                document.getElementById('player_status_dot').style.background = '#6c757d';
                document.getElementById('player_status_text').textContent = 'Erreur SSH';
            });
    }

    // ── Journal du player ──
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

    // ── Boutons de contrôle du service ──
    // Helper (v6.6 fix) : récupère le label du host actuellement assigné au currentStreamId.
    // Utilise le dataset du dropdown monitoring_host_select qui est peuplé par fetchMonitoringAssignment().
    // Retourne "DELL .30", "K53SC .37", ou fallback générique "le serveur" si pas encore chargé.
    function getCurrentHostLabel() {
        var sel = document.getElementById('monitoring_host_select');
        if (!sel) return 'le serveur';
        var currentHost = sel.dataset.currentHost || '';
        if (currentHost === 'dell') return 'DELL .30';
        if (currentHost === 'k53sc') return 'K53SC .37';
        if (currentHost === 'stopped') return 'aucun hôte (stream arrêté)';
        return 'le serveur';
    }

    function playerAction(action, btn) {
        let originalText = btn.innerHTML;
        btn.disabled = true;
        btn.innerHTML = '⏳...';
        fetch('/api/airvs_player/' + currentStreamId + '/' + action, { method: 'POST' })
            .then(function(r) { return r.json(); })
            .then(function(data) {
                btn.innerHTML = originalText;
                btn.disabled = false;
                // Lot 2026.12.27-A : délai AVANT de rafraîchir le statut, puis le
                // journal un peu plus tard — juste après une relance, la machine
                // cible est chargée (mpv, ALSA, DB) : décaler les deux appels SSH
                // évite de faire concourir deux poignées de main SSH et le
                // « ⚠ Timeout SSH » dans le journal.
                setTimeout(function() {
                    fetchPlayerStatus();
                }, 1500);
                setTimeout(function() {
                    fetchPlayerJournal();
                }, 4000);
                alert(data.message);
            })
            .catch(function() {
                btn.innerHTML = originalText;
                btn.disabled = false;
                alert("Erreur de communication avec " + getCurrentHostLabel() + ".");
            });
    }

    document.getElementById('btn_player_start').addEventListener('click', function() {
        playerAction('start', this);
    });
    document.getElementById('btn_player_stop').addEventListener('click', function() {
        if (confirm("Arrêter le player sur " + getCurrentHostLabel() + " ?")) {
            playerAction('stop', this);
        }
    });
    document.getElementById('btn_player_restart').addEventListener('click', function() {
        if (confirm("Redémarrer le player sur " + getCurrentHostLabel() + " ?")) {
            playerAction('restart', this);
        }
    });

    // ── Archives M3U ──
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
            // Lot 2026.12.27-A : statut puis journal décalés (machine chargée
            // juste après le changement de flux — même motif que playerAction).
            setTimeout(function() {
                fetchPlayerStatus();
            }, 2000);
            setTimeout(function() {
                fetchPlayerJournal();
            }, 4500);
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
                        fetchPlayerStatus();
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
    // Phase 1 multi-stations (2026-10-29) : handler tab switching
    document.querySelectorAll('#player_streams_tabs a').forEach(function(tab) {
        tab.addEventListener('click', function(e) {
            e.preventDefault();
            document.querySelectorAll('#player_streams_tabs a').forEach(function(t) {
                t.classList.remove('active');
            });
            this.classList.add('active');
            currentStreamId = this.dataset.stream;
            fetchPlayerStatus();
            fetchPlayerJournal();
            fetchArchivesList();
            fetchFluxStatus();
            fetchMonitoringAssignment();
            fetchMonitoringVolume();
        });
    });

    // Phase 2 (2026-10-29) : fetch l'assignment courant + populate le dropdown
    function fetchMonitoringAssignment() {
        fetch('/api/monitoring/assignment?t=' + Date.now())
            .then(function(r) { return r.json(); })
            .then(function(data) {
                if (data.status !== 'ok') return;
                var assignment = data.assignment || {};
                var streamInfo = assignment[currentStreamId];
                if (!streamInfo) return;

                var sel = document.getElementById('monitoring_host_select');
                if (!sel) return;

                // Stocker le host courant dans le dataset
                sel.dataset.currentHost = streamInfo.assigned_to;

                // Peupler le dropdown avec les hosts disponibles
                var html = '';
                (streamInfo.available_hosts || []).forEach(function(h) {
                    var selected = (h === streamInfo.assigned_to) ? ' selected' : '';
                    var label = h === 'dell' ? 'DELL .30' : (h === 'k53sc' ? 'K53SC .37' : h);
                    html += '<option value="' + h + '"' + selected + '>' + label + '</option>';
                });
                // Lot 2026.12.27-A : option « ⛔ Arrêté » TOUJOURS visible et
                // sélectionnée quand c'est l'état réel — avant, un stream assigné
                // « stopped » n'apparaissait nulle part dans le dropdown (aucune
                // option sélectionnée → le navigateur affichait le 1er hôte :
                // confusion, l'exploitant a dû éditer le JSON à la main).
                html += '<option value="stopped"'
                      + (streamInfo.assigned_to === 'stopped' ? ' selected' : '')
                      + '>⛔ Arrêté (aucun hôte)</option>';
                sel.innerHTML = html;
            })
            .catch(function(err) {
                console.warn('[monitoring] fetchAssignment error:', err);
            });
    }

    // Phase 2 (2026-10-30) : fetch le volume ALSA du stream courant
    function fetchMonitoringVolume() {
        var slider = document.getElementById('monitoring_volume_slider');
        var label = document.getElementById('monitoring_volume_label');
        if (!slider || !label) return;

        fetch('/api/monitoring/volume/' + currentStreamId + '?t=' + Date.now())
            .then(function(r) { return r.json(); })
            .then(function(data) {
                if (data.status === 'ok' && data.volume !== null && data.volume !== undefined) {
                    slider.value = data.volume;
                    slider.disabled = false;
                    label.textContent = data.volume + '%';
                } else {
                    slider.value = 0;
                    slider.disabled = true;
                    // Lot 2026.12.27-A : le message backend « Stream arrêté (… » est
                    // désormais plus long — préfixe au lieu d'égalité stricte.
                    label.textContent = String(data.message || '').indexOf('Stream arrêté') === 0 ? 'Arrêté' : '—';
                }
            })
            .catch(function(err) {
                console.warn('[monitoring] fetchVolume error:', err);
                label.textContent = '—';
            });
    }

    // Phase 2 (2026-10-30) : set le volume ALSA
    window._setMonitoringVolume = function(volume) {
        var slider = document.getElementById('monitoring_volume_slider');
        var label = document.getElementById('monitoring_volume_label');
        if (label) label.textContent = volume + '%';
        if (slider) slider.disabled = true;

        fetch('/api/monitoring/volume/' + currentStreamId, {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({ volume: parseInt(volume) })
        })
            .then(function(r) { return r.json(); })
            .then(function(data) {
                if (slider) slider.disabled = false;
                if (data.status === 'ok') {
                    if (label) label.textContent = data.volume + '%';
                } else {
                    alert('Erreur volume: ' + (data.message || ''));
                    fetchMonitoringVolume();
                }
            })
            .catch(function(err) {
                if (slider) slider.disabled = false;
                alert('Erreur réseau volume: ' + err.message);
                fetchMonitoringVolume();
            });
    };

    // Phase 2 (2026-10-29) : handler pour basculer le monitoring vers un autre host
    window._switchMonitoringHost = function(newHost) {
        if (!newHost || !currentStreamId) return;

        var sel = document.getElementById('monitoring_host_select');
        var currentHost = sel ? (sel.dataset.currentHost || '') : '';

        if (newHost === currentHost) return;

        var streamLabel = currentStreamId === 'stream12' ? 'Station 7 (stream12)' : 'Station 6 (stream6)';
        // Lot 2026.12.27-A : libellés et message adaptés à « stopped »
        var newHostLabel = newHost === 'dell' ? 'DELL .30'
            : (newHost === 'k53sc' ? 'K53SC .37' : '⛔ Arrêté (aucun hôte)');
        var currentHostLabel = currentHost === 'dell' ? 'DELL .30'
            : (currentHost === 'k53sc' ? 'K53SC .37'
            : (currentHost === 'stopped' ? '⛔ Arrêté' : 'le serveur'));
        var actionTxt = newHost === 'stopped'
            ? 'Le service actuel sera ARRÊTÉ (aucun redémarrage ailleurs).'
            : 'Le service actuel sera arrêté et le nouveau sera démarré.\nL\'audio peut être coupé pendant quelques secondes.';

        if (!confirm(
            'Basculer le monitoring de ' + streamLabel + '\n' +
            'de ' + currentHostLabel + ' vers ' + newHostLabel + ' ?\n\n' +
            actionTxt
        )) {
            // Annulé : remettre le dropdown à la valeur courante
            fetchMonitoringAssignment();
            return;
        }

        // Désactiver le dropdown pendant la bascule
        if (sel) sel.disabled = true;

        fetch('/api/monitoring/switch/' + currentStreamId + '/' + newHost, { method: 'POST' })
            .then(function(r) { return r.json(); })
            .then(function(data) {
                if (sel) sel.disabled = false;
                if (data.status === 'success' || (data.status === 'ok' && data.changed === false)) {
                    alert(data.message);
                    // Re-fetch toutes les données depuis le nouveau host
                    fetchPlayerStatus();
                    fetchPlayerJournal();
                    fetchArchivesList();
                    fetchFluxStatus();
                    fetchMonitoringAssignment();
                    fetchMonitoringVolume();
                } else {
                    alert('Erreur: ' + (data.message || 'Échec de la bascule'));
                    fetchMonitoringAssignment();
                }
            })
            .catch(function(err) {
                if (sel) sel.disabled = false;
                alert('Erreur réseau: ' + err.message);
                fetchMonitoringAssignment();
            });
    };

    // INITIALISATION DU PONT
    // ════════════════════════════════════
    setInterval(fetchPlayerStatus, 15000);
    setInterval(fetchFluxStatus, 10000);
    fetchPlayerStatus();
    fetchPlayerJournal();
    fetchArchivesList();
    fetchFluxStatus();
    fetchFluxConfig();
    fetchMonitoringAssignment();
    fetchMonitoringVolume();

})();
