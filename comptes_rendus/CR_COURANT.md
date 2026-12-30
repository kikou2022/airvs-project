# CR COURANT — projet AIRVS

> Fichier roulant : remplacé à chaque étape importante (jamais empilé).
> Historique complet : `git log -p -- comptes_rendus/CR_COURANT.md`.
> **Mis à jour : 30/12/2026 — lot « 2026.12.30-C » (nom du planning de la
> station 10)** · base : lot 30-B appliqué · installateur autocontenu, en
> attente d'application.

## Lot 2026.12.30-C

La station 10 génère `planning_airvs10.liq` (au lieu de
`planning_station10.liq`), comme `planning_airvs6.liq` sur la 6. Le JSON
exporté garde son nom. Dashboard et worker inchangés : rien à redéployer.

Sur le VPS, dans cet ordre : copier le générateur ; le lancer SANS
`--reload` ; dans la 3e case de la station 10, remplacer le nom dans la ligne
`%include` ; enregistrer et redémarrer la 10 ; supprimer l'ancien fichier.

Station 10 : générateur + `%include` en test. Station 6 : encore sur son
script .liq historique. Mot de passe de base en clair dans
`worker_ubuntu.py` : à changer.
