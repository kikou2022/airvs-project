# CR COURANT — projet AIRVS

> Fichier roulant : remplacé à chaque étape importante (jamais empilé).
> Historique complet : `git log -p -- comptes_rendus/CR_COURANT.md`.
> **Mis à jour : 30/12/2026 — lot « 2026.12.30-D » (publication du planning)**
> · base : lot 30-C appliqué · installateur autocontenu, en attente
> d'application.

## Lot 2026.12.30-D

Dashboard (Vérifier / Publier / Redémarrer) → tâche `PLANNING_PUBLIER` →
worker 2026.12.30-D → SSH (port 49200, clé limitée) → serveur :
`/opt/airvs_planning/generateur_planning.py --publication` (v1.4).

### Mise en place (une fois)

1. Worker : `ssh-keygen -t ed25519 -N '' -C airvs-publication -f ~/.ssh/airvs_publication`
   (compte qui exécute le worker ; hôte déjà dans son known_hosts).
2. Copier `generateur_planning.py` et `installer_serveur.sh` dans
   `~/airvs_planning` du serveur ; `sudo bash installer_serveur.sh "<clé publique>"`.
3. Redémarrer le worker ; script deploy ; relancer Flask.

À chaque nouvelle version du générateur : recopier puis relancer
`installer_serveur.sh` (la copie utilisée est celle de /opt).

### Recette

Station 10 : enregistrer, Vérifier, Publier, Redémarrer. Puis seulement la 6.

### Limites

La boucle du worker est occupée pendant une publication. Tout compte connecté
au dashboard peut publier, y compris sur la 6. Non testé : serveur réel,
MySQL, .39. Testé avec un serveur SSH local, AzuraCast et Docker simulés.

## État des stations (30/12)

Station 10 : générateur + `%include`, déploiement validé. Station 6 : script
historique. Mot de passe de base en clair dans `worker_ubuntu.py` : à changer.
