# FEAT « Dupliquer un bloc » — copie de créneau dans la grille éditoriale

Livré le 29/12/2026 — dashboard `airvs_dashboard_v2` (frontend uniquement, **aucun changement backend**).

## Ce que ça apporte

Nouveau bouton **« Dupliquer »** dans le modal d'édition d'un bloc. Il ouvre le même modal
en mode **copie** :

- **toutes les données du bloc source pré-remplies** (titre, type, animateur, description, couleur) ;
- **horaires pré-remplis mais modifiables** : on change Début/Fin avant de sauvegarder →
  le bloc source reste intact, une **nouvelle entrée** est créée au nouveau créneau ;
- **cases jours ACTIVES** (contrairement au mode édition où elles sont verrouillées) :
  on peut copier sur le même jour à un autre moment, **ou vers un autre jour**, **ou cocher
  plusieurs jours** pour créer autant de copies d'un coup ;
- en cas de **chevauchement**, le serveur refuse (`409`) → le modal **reste ouvert, entièrement
  rempli**, avec le toast qui nomme le bloc en conflit : on ajuste l'heure et on re-sauvegarde,
  **sans rien ressaisir**.

## Fichiers modifiés (2)

| Fichier | Changement |
|---|---|
| `airvs_dashboard_v2/index.html` | +7 lignes : bouton `btnDupliquerBloc` dans le footer du modal `modalBloc` |
| `airvs_dashboard_v2/static/js/modules/grille-editoriale.js` | +80 lignes : fonctions `dupliquerBloc()` / `dupliquerBlocDepuisModal()`, affichage conditionnel du bouton dans `ouvrirModalBloc()`, en-tête docblock |

Le patch : `airvs-dashboard-dupliquer-bloc.patch` (diff git, 87 insertions, 0 suppression — vérifié applicable sur `main` propre).

## Intégration (selon PROTOCOLE_LIVRAISONS.md)

Sur la machine de la pige (.17), dépôt propre :

```bash
cd <repo airvs-project>
git checkout main && git pull
git apply --check airvs-dashboard-dupliquer-bloc.patch   # doit être silencieux
git apply airvs-dashboard-dupliquer-bloc.patch
git add -A && git commit -m "FEAT 2026.12.29-A : grille editoriale — bouton Dupliquer (copie de bloc vers un autre créneau/jour, horaires modifiables)"
# puis déployer le dashboard vers Windows-39 comme d'habitude
# (deploy_dashboard_vers_windows.sh) et redémarrer Flask, recette, push.
```

Aucune migration DB, aucune route nouvelle : la copie passe par la route existante
`POST /api/grille_editoriale/bloc` (création), donc le contrôle de chevauchement serveur
s'applique naturellement à chaque jour visé.

## Recette (tests déjà passés en environnement simulé — à refaire en réel)

1. Ouvrir un bloc → le modal « Modifier le bloc » contient le nouveau bouton **Dupliquer** (vert, à côté de Supprimer).
2. Cliquer **Dupliquer** → titre « Dupliquer le bloc », champ dbId vide, données pré-remplies, jours actifs, jour source pré-coché.
3. Modifier les heures (ex. 17:15→18:15), cocher un 2e jour, **Sauvegarder** → toast « 2 bloc(s) créé(s) » ; la grille affiche les deux copies au nouveau créneau ; le bloc source est intact.
4. Tenter une copie qui chevauche un bloc existant → toast « Chevauchement avec : <titre> », modal **resté ouvert et rempli** → corriger l'heure → re-sauvegarder.
5. Si plusieurs jours cochés dont un seul chevauche → les autres jours sont créés, l'erreur du jour en conflit apparaît dans le toast (comportement identique à la création multi-jours existante).

## Limites connues (assumées)

- Les **sous-blocs** du bloc source ne sont pas copiés (la route de création n'accepte pas
  de sous-blocs — cohérent avec l'UI actuelle, qui ne permet pas non plus d'en créer).
- Le bouton n'apparaît qu'en **mode édition** (il faut d'abord cliquer un bloc existant) ;
  c'est voulu : la duplication part toujours d'un bloc réel de la grille.
