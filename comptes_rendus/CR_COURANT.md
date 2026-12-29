# CR COURANT — projet AIRVS

> Fichier roulant : remplacé à chaque étape importante (jamais empilé).
> Historique complet : `git log -p -- comptes_rendus/CR_COURANT.md`.
> **Mis à jour : 29/12/2026 — lot « 2026.12.29-D » (Programmation avancée,
> étape 1) — livré par installateur autocontenu, en attente d'application** ·
> base : a20add7 (29/12/2026, dernier commit de origin/main à la rédaction).

## Lot 2026.12.29-D : retrait de l'ancien outil, coquille du nouvel onglet

Décision exploitant du 29/12 : « Programmation avancée » change de contenu
(séquences Liquidsoap de la station 6, maquette validée). L'ancien outil,
jamais utilisé, est retiré.

- Front : ancien panneau, 2 modales, `couleur.js`. Nouveau sous-menu et 4
  sous-onglets (Émission, Jours fériés, Séquences, Publication), vides.
- Back : routes `/api/programmation_avance*`. Les routes `/api/pool/*` et
  `/api/auto_check/*` du même blueprint sont CONSERVÉES (pool intervenants).
- Worker 2026.12.29-D : plus de vérification ni d'exécution des créneaux.
- Tables `airvs_grille_avance` / `airvs_historique_avance` conservées.

### Avant application : créneaux actifs

```sql
SELECT id, station_id, jour_semaine, heure, dry_run FROM airvs_grille_avance WHERE actif = 1;
```

Des lignes avec `dry_run = 0` signifient que l'outil agit encore : les
examiner avant d'appliquer, ils ne seront plus exécutés.

### Recette navigateur

1. Menu Antenne : « Programmation avancée » déplie 4 sous-onglets cliquables.
2. Pool Intervenants : statistiques et résultats s'affichent comme avant.
3. Worker : démarre sans erreur, cache « nowplaying » (barre du haut) à jour.
4. Onglet Séquences et Monitoring antenne inchangés.

### Vérifications de l'agent (hors pige et .39)

Recette statique du lot ; navigation essayée dans un navigateur sans écran
avec une API simulée. Non testé : base MySQL, worker en service, .39.

### Restes connus

- Tâches `PROGRAMMATION_COULEUR` déjà en attente : elles le resteront.
- `IMPORT_SHEETS_COULEUR` et `utils.py` (migration des anciennes tables) non
  touchés (hors périmètre validé).
- Prochain lot : grille de la station 6 en JSON et sous-onglets Émission et
  Jours fériés.
