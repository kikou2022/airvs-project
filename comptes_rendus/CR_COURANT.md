# CR COURANT — projet AIRVS

> Fichier roulant : remplacé à chaque étape importante (jamais empilé).
> Historique complet : `git log -p -- comptes_rendus/CR_COURANT.md`.
> **Mis à jour : 30/12/2026 — lot « 2026.12.30-B » (station 10 dans la
> Programmation avancée)** · base : lot 30-A appliqué · installateur
> autocontenu, en attente d'application.

## Lot 2026.12.30-B

- Sélecteur : station 10 (test, par défaut) ou 6 (production). Un brouillon
  par station ; bouton « Reprendre les valeurs de la station 10 » sur la 6
  (rien n'est écrit avant « Enregistrer »).
- `airvs_planning/generateur_planning.py` v1.3 remplace
  `generateur_planning_airvs6.py` : `--grille` obligatoire, station lue dans
  le JSON, identifiant contrôlé par l'API.
- Worker inchangé. Rien n'est envoyé au VPS par le dashboard.

### État des stations (exploitant, 30/12)

Station 10 : générateur + `%include` en test. Station 6 : encore sur son
script .liq complet historique ; bascule après validation sur la 10.

### Déploiement et recette

Script deploy, relance Flask sur .39. Vérifier : changement de station,
enregistrement sur la 10 sans effet sur la 6, export de chaque station.
VPS : `generateur_planning.py`, `.env`, JSON exporté dans le même dossier ;
`--dry-run` d'abord.

### Limites

Séquences non éditables, pas d'historique dans l'interface. Listes de
playlists de la 10 seulement si le worker les met en cache. Non testé :
MySQL réel, .39, VPS.

## Rappel

Mot de passe de base en clair dans `worker_ubuntu.py` et l'historique Git.
