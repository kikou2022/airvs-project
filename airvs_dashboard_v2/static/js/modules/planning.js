// Programmation avancée (station 6) : émission et jours fériés.
(function () {
    'use strict';
    const URL = '/api/planning/6';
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

    async function appel(options) {
        const r = await fetch(URL, options);
        const corps = await r.json().catch(() => ({}));
        if (!r.ok || !corps) throw new Error(corps.error || 'Erreur HTTP ' + r.status);
        return corps;
    }

    async function charger(force) {
        if (etat && modifie && !force) return;
        try {
            const d = await appel();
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
        try {
            const r = await appel({
                method: 'PUT',
                headers: { 'Content-Type': 'application/json', 'X-Requested-With': 'airvs' },
                body: JSON.stringify({ version: etat.version, emission, jours_feries: etat.jours_feries }),
            });
            etat.version = r.version;
            etat.emission = emission;
            modifie = false;
            afficher();
            message('Brouillon v' + r.version + ' enregistré. Rien n’est encore envoyé à la station.', 'success');
        } catch (e) {
            message(e.message, 'danger');
        }
    }

    document.addEventListener('DOMContentLoaded', () => {
        const pane = el('nav-progav');
        if (!pane) return;
        el('nav-progav-tab').addEventListener('click', () => charger(false));
        pane.addEventListener('input', () => { modifie = true; if (etat) alertesPlaylists(); });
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
