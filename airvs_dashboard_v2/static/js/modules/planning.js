// Programmation avancée (stations 6 et 10) : émission et jours fériés.
(function () {
    'use strict';
    let station = '10';    // la station de test est proposée par défaut
    const CHAMPS = ['playlist', 'jingle_fin', 'debut', 'fin', 'alimentation', 'debut_diffusion', 'nuit', 'fin_diffusion'];
    let etat = null;       // { version, emission, jours_feries, playlists }
    let modifie = false;

    const el = (id) => document.getElementById(id);

    function message(texte, type) {
        const z = el('progavMessage');
        z.textContent = texte || '';
        z.className = texte ? 'alert alert-' + (type || 'info') : 'd-none';
    }

    function alertesPlaylists() {
        const avis = [];
        for (const cle of ['playlist', 'jingle_fin']) {
            const nom = el('progav_' + cle).value.trim();
            const p = etat.playlists.find((x) => x.fichier === nom);
            if (!etat.playlists.length) continue;
            if (!p) avis.push(nom + ' : inconnue dans le cache des playlists');
            else if (!p.active) avis.push(nom + ' : désactivée');
            else if (!p.titres) avis.push(nom + ' : vide');
        }
        el('progavAlertes').textContent = avis.join(' · ');
    }

    function afficherFeries() {
        const z = el('progavFeries');
        z.replaceChildren();
        for (const d of etat.jours_feries) {
            const li = document.createElement('li');
            li.className = 'list-group-item d-flex justify-content-between align-items-center';
            li.textContent = d.split('-').reverse().join('/');
            const b = document.createElement('button');
            b.type = 'button';
            b.className = 'btn btn-outline-danger btn-sm';
            b.textContent = 'Retirer';
            b.addEventListener('click', () => {
                etat.jours_feries = etat.jours_feries.filter((x) => x !== d);
                modifie = true;
                afficherFeries();
            });
            li.appendChild(b);
            z.appendChild(li);
        }
    }

    function afficher() {
        for (const cle of CHAMPS) el('progav_' + cle).value = etat.emission[cle];
        document.querySelectorAll('.progav-jour').forEach((c) => { c.checked = etat.emission.jours.includes(c.value); });
        const liste = el('progavPlaylists');
        liste.replaceChildren(...etat.playlists.map((p) => new Option(p.nom, p.fichier)));
        el('progavVersion').textContent = etat.version ? 'Brouillon v' + etat.version : 'Grille initiale';
        afficherFeries();
        alertesPlaylists();
    }

    async function appel(options, cible = station) {
        const r = await fetch('/api/planning/' + cible, options);
        const corps = await r.json().catch(() => ({}));
        if (!r.ok || !corps) throw new Error(corps.error || 'Erreur HTTP ' + r.status);
        return corps;
    }

    function habiller() {
        el('progavExport').href = '/api/planning/' + station + '/export';
        el('progavCopier').classList.toggle('d-none', station !== '6');
        el('progavProd').classList.toggle('d-none', station !== '6');
    }

    async function copierDepuisTest() {
        if (!etat) return;
        try {
            const test = await appel(undefined, '10');
            etat.emission = test.emission;
            etat.jours_feries = test.jours_feries;
            modifie = true;
            const v = etat.version;
            afficher();
            message('Valeurs de la station 10 reprises (v' + test.version + '). Vérifiez puis enregistrez la station 6 (v' + v + ').', 'warning');
        } catch (e) {
            message(e.message, 'danger');
        }
    }

    async function charger(force) {
        if (etat && modifie && !force) return;
        try {
            const demandee = station;
            const d = await appel();
            if (demandee !== station) return;
            if (!d.emission) throw new Error('Réponse inattendue : reconnectez-vous puis rechargez.');
            etat = d;
            modifie = false;
            afficher();
            message('');
        } catch (e) {
            message(e.message, 'danger');
        }
    }

    async function enregistrer() {
        if (!etat) return;
        const emission = { jours: [...document.querySelectorAll('.progav-jour:checked')].map((c) => c.value) };
        for (const cle of CHAMPS) emission[cle] = el('progav_' + cle).value.trim();
        const demandee = station;
        try {
            const r = await appel({
                method: 'PUT',
                headers: { 'Content-Type': 'application/json', 'X-Requested-With': 'airvs' },
                body: JSON.stringify({ version: etat.version, emission, jours_feries: etat.jours_feries }),
            });
            if (demandee !== station) return;
            etat.version = r.version;
            etat.emission = emission;
            modifie = false;
            afficher();
            message('Brouillon v' + r.version + ' enregistré. Rien n’est encore envoyé à la station.', 'success');
        } catch (e) {
            message(e.message, 'danger');
        }
    }

    function verrouiller(oui) {
        document.querySelectorAll('.progav-publier').forEach((b) => { b.disabled = oui; });
        el('progavStation').disabled = oui;
    }

    async function publier(action) {
        if (!etat) return;
        if (modifie || !etat.version) return message('Enregistrez le brouillon avant.', 'warning');
        const prod = station === '6' ? 'la station 6 en PRODUCTION' : 'la station 10';
        if (action === 'publier' && !window.confirm('Écrire la grille v' + etat.version + ' sur ' + prod + ' ?')) return;
        if (action === 'redemarrer' && !window.confirm('Redémarrer le diffuseur de ' + prod + ' ? La diffusion sera coupée quelques instants.')) return;
        const journal = el('progavJournal');
        verrouiller(true);
        journal.classList.remove('d-none');
        journal.textContent = 'Demande envoyée, en attente du worker…';
        try {
            const d = await appel({
                method: 'POST',
                headers: { 'Content-Type': 'application/json', 'X-Requested-With': 'airvs' },
                body: JSON.stringify({ action, version: etat.version }),
            }, station + '/publication');
            for (let i = 0; i < 260; i++) {
                await new Promise((r) => setTimeout(r, 3000));
                const t = await appel(undefined, 'tache/' + d.tache);
                if (t.journal) journal.textContent = t.journal;
                if (t.statut === 'termine') return message('Opération « ' + action + ' » réussie.', 'success');
                if (t.statut !== 'en_attente' && t.statut !== 'en_cours') return message('Échec : voir le journal.', 'danger');
            }
            message('Pas de réponse du worker : vérifiez qu’il tourne.', 'danger');
        } catch (e) {
            message(e.message, 'danger');
        } finally {
            verrouiller(false);
        }
    }

    document.addEventListener('DOMContentLoaded', () => {
        const pane = el('nav-progav');
        if (!pane) return;
        const choix = el('progavStation');
        choix.value = station;
        habiller();
        choix.addEventListener('change', () => {
            if (modifie && !window.confirm('Abandonner les modifications non enregistrées ?')) {
                choix.value = station;
                return;
            }
            station = choix.value;
            etat = null;       // aucune valeur d'une station ne doit passer dans l'autre
            modifie = false;
            habiller();
            el('progavJournal').classList.add('d-none');
            charger(true);
        });
        el('progavCopier').addEventListener('click', copierDepuisTest);
        document.querySelectorAll('.progav-publier').forEach((b) => b.addEventListener('click', () => publier(b.dataset.action)));
        el('nav-progav-tab').addEventListener('click', () => charger(false));
        pane.addEventListener('input', (ev) => { if (ev.target.id === 'progavStation') return; modifie = true; if (etat) alertesPlaylists(); });
        document.querySelectorAll('.progav-enregistrer').forEach((b) => b.addEventListener('click', enregistrer));
        el('progavRecharger').addEventListener('click', () => charger(true));
        el('progavAjouterFerie').addEventListener('click', () => {
            const d = el('progavNouveauFerie').value;
            if (!etat || !d || etat.jours_feries.includes(d)) return;
            etat.jours_feries = [...etat.jours_feries, d].sort();
            modifie = true;
            afficherFeries();
        });
    });
})();
