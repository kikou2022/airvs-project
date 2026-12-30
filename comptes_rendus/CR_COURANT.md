# CR COURANT — projet AIRVS

> Fichier roulant : remplacé à chaque étape importante (jamais empilé).
> Historique complet : `git log -p -- comptes_rendus/CR_COURANT.md`.
> **Mis à jour : 30/12/2026 — lot « 2026.12.30-E » (docs seuls) :
> publication du planning — RECETTE RÉUSSIE en réel sur la station 10.**
> · base : lot 2026.12.30-D appliqué (worker, dashboard et serveur
> opérationnels).

## Publication du planning — OPÉRATIONNELLE sur la station 10

Dashboard (Vérifier / Publier / Redémarrer) → tâche `PLANNING_PUBLIER` →
worker 2026.12.30-D → SSH (port 49200, clé limitée) → serveur :
`/opt/airvs_planning/generateur_planning.py --publication` (v1.4).

### Recette — station 10, EN RÉEL, réussie le 30/12

- `redemarrer` (grille v2) : « Diffuseur redémarré. »
- `publier` (grille v3) : « Écrit et contrôlé :
  /var/lib/docker/volumes/azuracast_station_data/_data/airvs_2025-3/
  planning_airvs10.liq »
- `redemarrer` (grille v3) : « Diffuseur redémarré. »
- Le moteur fonctionne sur la station 10 : la nouvelle grille est bien
  passée à l'antenne. Recette OK.

### Mise en place — FAITE le 30/12 (précisions retenues pour l'avenir)

1. La clé du worker vit dans `/root/.ssh/airvs_publication` sur la
   PIGE : le service `airvs-worker` tourne en ROOT, c'est donc le
   `~/.ssh` de CE compte qui est vérifié — pas celui du compte perso.
2. Entrée known_hosts requise : `[azuracast.2026.airvs.fr]:49200`
   (SSH SYSTÈME du serveur) — distincte de l'entrée port 2022 (SFTP
   AzuraCast) ; le ssh du worker est en BatchMode, il échoue sans elle.
3. `installer_serveur.sh` se lance depuis le compte `ubuntu` du
   serveur : la clé restreinte va dans l'authorized_keys du compte qui
   fait sudo — ubuntu, celui vers lequel le worker se connecte.
4. Installé côté serveur : générateur v1.4 dans `/opt/airvs_planning`,
   `.env` (600), sudoers NOPASSWD limité à la seule commande
   `--publication`. À chaque version du générateur : recopier puis
   relancer `installer_serveur.sh` (la copie de production est /opt).

## La suite

1. Station 6 (production) : encore sur son script historique. Bascule
   comme la 10 au lot 30-C : `%include` vers `planning_airvs6.liq`
   dans la config de la station (admin AzuraCast, cf. MISE_EN_PLACE.md
   §4.3), puis enregistrer la grille, Vérifier, Publier, Redémarrer —
   hors fenêtre lun-ven 19h50-22h40 (le générateur refuse le
   redémarrage de la 6 pendant l'émission ; --force passe outre).
2. Publication vers la 6 non encore exercée : à tester après bascule.

### Limites

- La boucle du worker est occupée pendant une publication.
- Tout compte connecté au dashboard peut publier, y compris sur la 6.
- Mot de passe de base en clair dans `worker_ubuntu.py` : à changer.

## État des stations (30/12)

Station 10 : générateur + `%include` + publication dashboard
opérationnelle (recette en réel du 30/12). Station 6 : script
historique — bascule vers `planning_airvs6.liq` à faire, puis
publication à tester.
