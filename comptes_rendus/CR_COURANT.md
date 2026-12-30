# CR COURANT — projet AIRVS

> Fichier roulant : remplacé à chaque étape importante (jamais empilé).
> Historique complet : `git log -p -- comptes_rendus/CR_COURANT.md`.
> **Mis à jour : 30/12/2026 — lot « 2026.12.30-A » (Programmation avancée,
> étape 2)** · base : lot 29-E appliqué · livré par installateur autocontenu,
> en attente d'application.

## Lot 2026.12.30-A : émission et jours fériés (station 6)

- `blueprints/planning.py` : lecture, enregistrement, export de la grille.
  Table `airvs_planning` créée au premier accès (une ligne par version).
- `blueprints/planning_station6.json` : grille initiale.
- Sous-onglets Émission, Jours fériés ; Publication = export JSON.
- `airvs_planning/generateur_planning_airvs6.py` v1.2 : lit le JSON
  (`--grille`), même planning que la v1.1 avec la grille initiale.
- Worker inchangé. RIEN n'est envoyé au VPS par le dashboard.

### Déploiement

Script deploy, puis relance Flask sur .39. Sur le VPS : copier le générateur
et `planning_station6.json` dans le même dossier que `.env`.

### Recette navigateur

1. Comparer les valeurs « Grille initiale » avec la grille réellement en
   service sur la station 6 avant tout enregistrement.
2. Modifier un champ, enregistrer : « Brouillon v1 » ; recharger la page.
3. Exporter le JSON, puis `--dry-run --grille planning_station6.json`.

### Limites

Pas d'historique ni de retour arrière dans l'interface ; séquences non
éditables ; tout compte connecté peut enregistrer. Non testé : MySQL réel, .39.

## Rappel

Mot de passe de base en clair dans `worker_ubuntu.py` et l'historique Git :
à changer, puis à déplacer dans un `.env`.
