# CR COURANT — projet AIRVS

> Fichier roulant : remplacé à chaque étape importante (jamais empilé).
> Historique complet : `git log -p -- comptes_rendus/CR_COURANT.md`.
> **Mis à jour** : 30/11/2026 soir (lot **2026.11.30-A** : boutons R2/R4/R5
> dans le panneau d'action Programmation + hotfix info-bulles Explorateur
> + **réalignement** liste blanche worker + fix `s.path` — **patchs 0001→0003
> appliqués proprement sur la pige, tests hors-ligne 30/30 PASS ; reste
> déploiement + recette a→g puis push** ; protocole des livraisons GRAVÉ
> puis **RECALKÉ sur l'architecture réelle** : la repo = dossier de
> production du worker — `PROTOCOLE_LIVRAISONS.md` à la racine)
> · **Base git** : `2082a13` = dernier commit poussé sur GitHub au 29/11 ·
> Rédaction : session agent IA

## Dernière étape — LOT 2026.11.30-A : R2/R4/R5 au panneau Programmation, info-bulles Explorateur, réalignement worker

### 1. Contexte — décisions de l'exploitant ce 30/11

- **Audit des boutons R2/R4/R5 (demande du 29/11) tranché** : les 3 boutons
  existent, sont déployés (fichiers du 25/11, md5 vérifiés) et fonctionnent —
  mais uniquement au **panneau « Action AzuraCast » de l'Explorateur**
  (lot 21.2, commit `43d8d6a`). Ils n'ont **jamais été prévus** pour la barre
  d'action des onglets Programmation. **Placement Explorateur VALIDÉ par
  l'exploitant** ; il y a vérifié les 7 boutons.
- **Décision d'évolution acceptée** : intégrer aussi les 3 opérations au
  panneau d'action Programmation. Argument validé : la colonne statut de la
  prévisualisation porte l'information « déjà dans AzuraCast » (ACTIF S6+S7 ·
  N PLS) — c'est la philosophie du dashboard (vérifier la proposition de
  titre dans RadioDJ **et** dans AzuraCast), donc les opérations retour y sont
  contextuelles. **Contrainte posée par l'exploitant** : le renommage ne
  s'applique qu'à **exactement 1 titre coché** (renommage multiple = risqué,
  interdit) ; Déplacer et Vider sont batch/contextuels.
- **PS du 30/11 — bug info-bulles** : les 7 boutons du panneau Explorateur
  n'avaient **aucun attribut `title`** (contrairement à la barre sticky
  Programmation) → aucune bulle. Corrigé dans ce lot.

### 2. Contenu du lot (feat de la série — 5 fichiers, +949/−10)

Remise au passage du **bit exécutable** perdu sur
`deploy_dashboard_vers_windows.sh` (100644 → 100755, signalé le 29/11 —
utilisable de nouveau en `./deploy_dashboard_vers_windows.sh`).

**Dashboard (Windows-39)** :
- `index.html` : ① hotfix — `title` sur les **7 boutons** du panneau
  Explorateur ; ② barre sticky Programmation : 3 boutons
  (`btn_sticky_deplacer` / `btn_sticky_vider` / `btn_sticky_renommer`) ;
  ③ 3 panneaux dans `#dynamic_action_panel` (`panel-deplacer` / `panel-vider`
  / `panel-renommer`).
- `static/js/modules/sync-azuracast.js` : `chargerPlaylistsStationPush`
  (station push — variante de `chargerPlaylistsStationAzura`, Hotfix 21-C),
  `collecterSelectionAzuraPush`, `majPanelDeplacerPush` + `majBoutonMoveGo`,
  `deplacerSelectionPlaylistAzura` (❗**UNE seule tâche**
  `AZURA_MOVE_MEDIA_BATCH` pour toute la sélection — pattern Phase 2),
  `viderPlaylistAzuraPush` (double `confirm()`, même route/tâche que
  l'Explorateur), `majPanelRenommerPush` + `renommerFichierAzuraPush`
  (1 titre exactement) ; `showPanel()` étendu (deplacer/vider/renommer) ;
  `updatePushCount()` : règles d'activation (Déplacer ≥ 1 titre ACTIF coché,
  Vider dès que la prévisualisation est affichée, Renommer == 1 titre ACTIF
  coché) + rafraîchissement des panneaux affichés à chaque changement de
  sélection ; journal contextuel push
  (`viderJournaux`/`journalLabel`/`surveillerPushLog`, pattern 21-B).
- `blueprints/azuracast.py` : **POST `/api/azura/batch/move_playlists`** —
  validations song_ids (normalisation Phase 2), source ≠ cible, station
  explicite (Hotfix 21-C) ; insère **une** tâche `AZURA_MOVE_MEDIA_BATCH`
  (vs N déplacements unitaires : un seul `list_media_all` côté worker,
  ~35 s/station évités).

**Worker Ubuntu (2026.11.30-A)** :
- Nouvel exécuteur `executer_azura_move_media_batch` : garde source ≠ cible
  + playlists source ET cible dans la station (garde 2026.11.21-A), lecture
  groupée `songs`, index partagé basename / artist+title, `no_change`
  (« déjà absent de la source ») = ignoré [INFO], journal `move` **par média
  déplacé**, regen miroir **unique** si ≥ 1 déplacement, **aucun flag
  RadioDJ modifié** (le média reste dans au moins une playlist — même
  contrat que le déplacement unitaire).
- **RÉALIGNEMENT liste blanche de polling** : `AZURA_MOVE_MEDIA`,
  `AZURA_EMPTY_PLAYLIST`, `AZURA_RENAME_MEDIA` étaient présents dans le
  fichier déployé le 25/11 mais **n'ont jamais été commités** — un
  redéploiement depuis le dépôt (fait le 28/11 pour 21.7 P2) les aurait
  perdues (tâches restées « en_attente » pour toujours). Les 3 entrées sont
  désormais dans le dépôt + la nouvelle `AZURA_MOVE_MEDIA_BATCH`.
- **GF1** : les 4 opérations retour interactives passent en priorité haute
  (même critère que `METADATA_UPDATE` — l'utilisateur attend devant le
  dashboard).
- **Fix `s.path` (initialement prévu pour P3, embarqué ici — « prochain lot
  worker » du 29/11)** : `s.path` ajouté au SELECT pré-update de
  `METADATA_UPDATE` ; `song_avant['path']` était **toujours vide** → l'indice
  path du résolveur était muet et la **passe basename ne pouvait jamais
  matcher** pour les éditions du modal (constat étape d du 29/11 — le cas
  68799 : média remplacé ayant gardé le même nom de fichier, il aurait été
  résolu du premier coup avec le hint path).

### 3. ⚠️ Point d'attention exploitation (avant recette)

Le worker actuellement déployé sur **pige** (version « 2026.11.28-A » du
28/11) provient **peut-être** d'un fichier reconstruit depuis le dépôt — auquel
cas les 3 entrées whitelist du 25/11 y ont disparu et **R2/R4/R5 sont
silencieusement bloqués en attente depuis le 28/11** (les tâches ne sont plus
pollées ; le dispatch, lui, existe toujours). Contrôle à faire sur le fichier
déployé (une occurrence de chacune dans la requête `SELECT * FROM
taches_planifiees ... type_action IN (...)`) :

```
findstr /c:"AZURA_MOVE_MEDIA" /c:"AZURA_EMPTY_PLAYLIST" /c:"AZURA_RENAME_MEDIA" worker_ubuntu.py
```
(à exécuter dans le dossier worker de pige ; au besoin équivalent
`grep -c` côté Linux). Le lot règle le problème **définitivement** dans les
deux cas : les entrées sont committées et le fichier livré les porte.

### 4. Recette proposée (a→g, exploitation)

- **a — Info-bulles** : Explorateur → ▾ « Ouvrir le panneau d'actions » →
  survoler les 7 boutons : bulles visibles.
- **b — Boutons Programmation** : prévisualiser → barre sticky : 3 boutons
  présents ; Déplacer actif dès ≥ 1 ACTIF coché ; Vider actif dès la
  prévisualisation ; Renommer actif **seulement** avec exactement 1 ACTIF
  coché (grisé sinon, panneau explicite).
- **c — Déplacer batch** : cocher 2 titres ACTIF → source + cible →
  confirmer → journal contextuel push, **tâche unique**
  `AZURA_MOVE_MEDIA_BATCH`, récapitulatif worker
  (OK / no_change / non résolus / erreurs), regen miroir demandée ; contrôle
  AzuraCast (les titres quittent la source, rejoignent la cible).
- **d — Vider** : playlist de test → double confirmation → tâche
  `AZURA_EMPTY_PLAYLIST` + resync enchaîné (comportement identique à
  l'Explorateur).
- **e — Renommer** : 1 titre → chemin cible complet → tâche
  `AZURA_RENAME_MEDIA` ; avec 2 titres cochés le bouton est grisé.
- **f — Fix s.path** : modal Métadonnées → édition d'un titre → le journal
  montre l'indice `path=` renseigné (plus de `(path=)` vide).
- **g — Badge** : sidebar → « Worker: 2026.11.30-A ».

**Tests hors-ligne** : `tests/test_lot_2130.py` **30/30 PASS** (contrôles de
source des 4 fichiers, route batch via test_client + FakeDB, exécuteur batch
via FakeAPI/FakeDB : nominal, no_change, erreur isolée, non résolu, gardes,
pas de regen sans déplacement, pas d'UPDATE RadioDJ, fallback artist+title) ;
**régression lot 21.2 : 52/52 PASS** sur le dépôt (les checks E2 de la suite
21.2 ne passaient jusqu'ici que sur des copies de travail — ils passent
maintenant sur un clone propre).

### 5. Mode opératoire git — acté par l'exploitant le 30/11

- **Un commit créé par `git am` n'est jamais définitif** : la publication,
  c'est `git push`, et elle ne se fait **qu'après la recette**. Annulation
  totale avant publication : `git reset --hard origin/main` (on revient à
  l'état exact de GitHub, comme si les patchs n'avaient jamais été
  appliqués).
- **Ordre standard d'une livraison** : ① aligner le clone sur GitHub
  (`git checkout main && git pull`) → ② `git am` des patchs (les commits
  se créent en local) → ③ déploiement production depuis le clone + recette
  → ④ `git push` si tout est OK, `git reset --hard origin/main` sinon.
  **Jamais de push avant la recette.**
- **La repo n'est plus jamais alimentée à la main** : les fichiers arrivent
  par patchs (`git am`), jamais par copier-coller dans le dépôt. Le dossier
  `fichiers_a_deployer/` d'une livraison ne sert qu'au déploiement
  production (Windows-39 / pige), jamais à la repo.
- **Format des commits (simplicité actée)** : 1 sujet = 1 commit ; une
  livraison = 1 commit de code (feat/fix) + 1 commit CR (docs(cr), règle
  n°10) — jamais plus (les séries longues type lot 21.2, 9 patchs, étaient
  un rattrapage exceptionnel) ; sujet court, le détail vit dans ce CR, pas
  dans le message de commit.
- **Référence de base toujours citée en clair** : SHA + date + « dernier
  commit poussé sur GitHub » (ex. ici `2082a13`, origin/main au 29/11) —
  pas de SHA nu sans traduction.

### 6. État d'application au 30/11 soir + MISE AU POINT ARCHITECTURE (retour pige)

- `git am` 0001, 0002 puis 0003 (protocole gravé) : **sorties propres,
  aucun conflit** ; `test_hotfix_e.py` restauré (`git restore`, suppression
  non voulue).
- **Tests hors-ligne 30/30 PASS** (`test_lot_2130.py`, depuis
  SAS_DE_VERIFICATION) : contrôles de source E1→E11, route batch F1→F6,
  exécuteur batch G1→G9.
- **MISE AU POINT ARCHITECTURE DE L'EXPLOITANT (30/11, gravée au
  protocole §1)** : la repo `~/Documents/Projets_2026/Projet_AIRVS/dashboard/`
  sur la pige (.17) **EST le dossier de production du worker** — le service
  exécute **en place** `airvs_worker/worker_ubuntu.py` depuis la repo
  (preuve exploitant : `pgrep -af worker_ubuntu` → PID 63565,
  `/usr/bin/python3` + chemin de la repo) ; `airvs_dashboard_v2/` est
  déployée vers Windows-39 (.39) par `deploy_dashboard_vers_windows.sh` ;
  `airvs_mirror`, `programmes-vps`, `scripts_monitoring` vivent aussi dans
  la repo. **Aucun dossier de production parallèle, aucune recopie du
  worker** : après `git am`, il ne demande qu'un redémarrage. C'était le
  choix de l'exploitant depuis l'origine du dépôt git (éviter les erreurs
  de copies successives).
- **Leçon CORRIGÉE** (remplace la leçon initiale de ce §6, fausse) : il
  n'existe **pas** de « dossier d'exécution séparé » ; le grep initial
  échouait simplement parce qu'il était lancé depuis la racine du dépôt
  alors que le fichier est dans le sous-dossier `airvs_worker/`. Le
  protocole a été recalé le soir même (patch suivant dans la série) — les
  agents ne rédigent plus d'instructions de déploiement sans reprendre le
  protocole §1 mot pour mot.
- **Contrôle whitelist fait** (après patchs) : `grep -c` = **11 lignes**
  sur `airvs_worker/worker_ubuntu.py` (≥ 3 attendu) → l'après est sain
  (réalignement + exécuteurs + dispatch). L'état d'AVANT (28/11→30/11)
  reste indéterminé — non bloquant : le lot règle le problème dans tous
  les cas, et un éventuel stock de tâches « en attente » sera drainé au
  redémarrage du worker réaligné.
- **Reste à faire** : redémarrage du worker (badge « Worker: 2026.11.30-A »),
  `deploy_dashboard_vers_windows.sh` + redémarrage Flask sur Windows-39,
  recette a→g, puis **push unique** (le protocole recalé part avec le lot).
  **Les lots futurs ne contiennent plus de `fichiers_a_deployer/`**
  (protocole §2).

## Étape précédente 1 — Réparation 68799 : SANS OBJET (décision 30/11)

Constaté sur les exports fournis par l'exploitant : ① `songs` 68799 =
« Le Dimanche Au Soleil / Les Fatals Picards / 7ème Ciel » (titre déjà
corrigé via l'UI) ; ② `mapping_radiodj_azura` porte déjà **2 lignes**
68799 → média 13854 (stations 6 et 7, `path_exact`, dates 24-25/11). Les deux
effets que la « réparation » devait produire (titre exact côté RadioDJ, ligne
de cache) sont donc déjà en place. Le correctif 28-D n'a rien à re-prouver
sur ce song (chemin positif validé en étape c, chemin négatif honnête en
étape d). **La seule réserve** : l'export ne montre ni `actif` ni `confiance`
— les lignes étaient probablement inactives au 29/11 (le journal montrait la
recherche 7883 médias), mais la prochaine résolution réussie les réactive par
upsert : aucune action manuelle. Si un alignement AzuraCast↔RadioDJ est
souhaité pour le média 13854, c'est une saisie directe dans la fiche média
AzuraCast (pas une procédure AIRVS). **Le point utile reste le fix `s.path`
(livré dans ce lot)** : avec l'indice path, la passe basename aurait résolu
68799 du premier coup (le fichier a gardé son nom), cache vide compris.

## Étape précédente 2 — Audit boutons R2/R4/R5 (29-30/11) : conformes, emplacement Explorateur

Code complet et déployé (commit `43d8d6a` du 25/11 : boutons, panneaux,
handlers JS, routes ; md5 livrés = md5 déployés — index.html `617bc35a…`,
sync-azuracast.js `9da4418b…`) ; recettes R2/R4 du 25/11 passées par ce
panneau (LISEZMOI : « titre test → Action AzuraCast → ↔ Déplacer PLS »).
Ils n'apparaissaient pas côté Programmation car **aucun lot ne les y avait
prévus** — ni bug de code ni défaut de déploiement. Décision 30/11 : voir
« Dernière étape ». **Leçon consignée** : les hotfix appliqués en exploitation
(ici les 3 entrées de whitelist du 25/11) doivent être **committés dans la
foulée** — la dérive dépôt/production n'a été détectée que par l'audit du
lot 30-A (le test 21.2 E2 ne passait que sur les copies de travail).

## Étape précédente 3 — 21.7 P2 VALIDÉE (29/11) ; op DB genre CLOSE ; commits débloqués

- Recette 21.7 P2 **a→e VALIDÉE** (lots 26-G/27-A/27-B/28-A/28-B/28-C/28-D) :
  édition + propagation, média remplacé = `non_resolu` honnête (étape d),
  racine du ×2 genre = doublons `genre` (étape e). Fix 28-D : résolution sur
  les valeurs d'AVANT + auto-réparation du cache mapping + priorité GF1 +
  recherche ×2 dédoublonnée.
- **Op DB 2026.11.29-A exécutée et validée** sur .30 : `genre` dédoublonné
  (585 lignes), PK posée, sauvegarde `genre_bak_20261129`, test d'écriture
  RadioDJ concluant, artefacts de test nettoyés → **584 lignes** ; résiduel
  4 titres soldé via RadioDJ. CLOSE.
- Commits poussés : `ae66d77` (feat 21.7 P2) + `2082a13` (docs CR
  2026.11.29-B).

## État Phase 21

- 21.1 FAIT · 21.3 FAIT · **21.2 CLOS** · **21.4-a OBSERVATION ACTIVE**
  (runs journaliers ; bascule `execution` après 2-3 runs conformes) ·
  **21.7 : P1 CLOSE · P2 VALIDÉE (a→e)** ; op DB genre CLOSE ;
  **réparation 68799 : SANS OBJET** ; **nouveau : lot 2026.11.30-A**
  (boutons Programmation + info-bulles + réalignement worker + s.path) —
  en attente de recette exploitation ; P3 ensuite ; reste 21.6 (~2-3 j) ;
  **21.5 mis de côté** (jumeaux AzuraCast + fusion genres « mêmes noms /
  IDs différents » à cadrer). GF3 (indexes) + comptage `IN_AZURACAST` =
  op DB sur .30/.39 ; GF5 partiel.
- **Prochaines étapes** : (1) **recette du lot 2026.11.30-A** (a→g) —
  incluant le contrôle whitelist du worker déployé (point d'attention
  ci-dessus) ; (2) jumeaux AzuraCast 27418 : vérifier le fichier programmé,
  mettre à jour ou supprimer le jumeau non concerné (volet 21.5) ;
  (3) runs journaliers 21.4-a puis bascule execution ; (4) **21.7 P3
  ensuite** (onglet « Fichier » du modal : renommage R5 + point d'entrée
  Explorateur + panneau post-action — **le fix `s.path` est déjà livré** dans
  le lot 30-A), annexe A, P4 ; (5) 21.6 ensuite. 21.5 : hors lot courant.
