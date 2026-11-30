# CR COURANT — projet AIRVS

> Fichier roulant : remplacé à chaque étape importante (jamais empilé).
> Historique complet : `git log -p -- comptes_rendus/CR_COURANT.md`.
> **Mis à jour** : 01/12/2026 — lot **2026.11.30-B** : **hotfix info-bulles**
> des 3 boutons d'action des nouveaux panneaux R2/R4/R5 du panneau
> Programmation (constat exploitant à la recette : les 3 boutons sticky
> avaient leur bulle, les 3 boutons d'action des panneaux non) — **le push
> final du lot 2026.11.30-A est SUSPENDU** jusqu'à application de ce hotfix
> et recette complète ; · **Base git** : `2082a13` = dernier commit poussé
> sur GitHub au 29/11 · Rédaction : session agent IA

## Dernière étape — LOT 2026.11.30-B : hotfix info-bulles des boutons d'action R2/R4/R5

### 1. Constat de l'exploitant (01/12, à la recette du lot 30-A)

- L'exploitant teste la recette **avant le push** et constate qu'il manque
  les info-bulles sur les **nouveaux boutons du panneau Programmation**.
  Précisément : les 3 boutons **sticky** de la barre (`↔ Déplacer PLS`,
  `🧹 Vider PLS`, `📁 Renommer fichier`) avaient déjà leur attribut `title`
  (posé au lot 30-A), mais les **3 boutons d'action à l'intérieur des 3
  nouveaux panneaux** contextuels n'en avaient aucun — aucun survol n'affiche
  de bulle : `↔ Déplacer` (`btn_push_move_go`, panneau Déplacer), `🧹 Vider
  cette playlist` (panneau Vider), `📁 Renommer / déplacer`
  (`btn_push_renommer_go`, panneau Renommer).
- **Le push final est suspendu** tant que ce hotfix n'est pas appliqué et la
  recette a→g pas entièrement passée (protocole §2 : jamais de push avant la
  recette — le push partira avec code + CR + protocole ensemble).

### 2. Correctif (1 fichier : `airvs_dashboard_v2/index.html`, +9 lignes)

- `title` en français sur les **3 boutons d'action**, même format que le
  hotfix info-bulles Explorateur du 30/11 (action décrite + garde-fous entre
  parenthèses) :
  - `↔ Déplacer` : « Déplacer les titres cochés de la playlist source vers
    la playlist cible (une seule tâche worker pour toute la sélection ;
    titres absents de la source ignorés) » ;
  - `🧹 Vider cette playlist` : « Vider toute la playlist choisie : retire
    TOUS ses titres de la playlist (double confirmation ; les fichiers
    restent dans AzuraCast) » ;
  - `📁 Renommer / déplacer` : « Renommer/déplacer le fichier du titre coché
    vers le chemin cible (1 seul titre ; cache de mapping mis à jour par le
    worker) ».
- Commentaire HTML court devant chaque bouton (`Hotfix 2026.12.01`).
- **Aucun autre fichier touché** : pas de changement de comportement, ni
  JS, ni worker, ni route — uniquement les info-bulles. Le worker ne bouge
  pas pour ce correctif.

### 3. État d'application au 01/12 (pige) + ce qui reste à faire

- **0001→0004 : déjà appliqués proprement** sur la pige (`git am` sans
  conflit) — feat lot 30-A, CR, protocole gravé, protocole recalé. Ne pas
  les ré-appliquer.
- **Il ne reste que deux patchs** : `0005` (fix info-bulles) puis `0006`
  (ce CR) — série complète recalée plus bas ; un clone propre aligné sur
  GitHub applique la série entière 0001→0006.
- Le hotfix ne touchant que `index.html`, il n'impose pas de redémarrage
  supplémentaire du worker ; le reste du lot 30-A n'ayant pas encore été
  redémarré/déployé, la séquence complète du reste est celle du lot 30-A :
  redémarrage du worker (badge « Worker: 2026.11.30-A »), deploy Windows-39
  par le script de la repo + redémarrage Flask, recette a→g, puis **push
  unique**.
- Recette KO avant tout push → `git reset --hard origin/main`, redémarrage
  du worker et re-déploiement Windows-39 depuis la repo : tout revient à
  l'état GitHub (le protocole des livraisons repartira avec le prochain
  lot).

### 4. Recette — étape a élargie (le reste de a→g inchangé, cf. étape précédente)

- **a — Info-bulles Explorateur** : survoler les 7 boutons du panneau
  d'actions → bulles visibles (déjà hotfixé au lot 30-A).
- **a2 — Info-bulles Programmation** : barre sticky → 3 bulles ; puis ouvrir
  chacun des 3 panneaux (Déplacer / Vider / Renommer) → survoler le bouton
  d'action (`↔ Déplacer`, `🧹 Vider cette playlist`, `📁 Renommer /
  déplacer`) → **bulle visible sur chacun** (ce hotfix) + bulles des 3
  boutons « ⟳ » déjà présentes.
- **b→g** : inchangées (boutons sticky et règles d'activation, déplacer
  batch, vider, renommer 1 titre, fix s.path, badge worker).

## Étape précédente 1 — LOT 2026.11.30-A (non poussé) : R2/R4/R5 au panneau Programmation

### Contenu du lot (feat, 5 fichiers, +949/−10)

- `index.html` : hotfix info-bulles 7 boutons Explorateur + barre sticky
  Programmation (3 boutons : `btn_sticky_deplacer` / `btn_sticky_vider` /
  `btn_sticky_renommer`) + 3 panneaux dans `#dynamic_action_panel`
  (`panel-deplacer` / `panel-vider` / `panel-renommer`).
- `static/js/modules/sync-azuracast.js` : `chargerPlaylistsStationPush`
  (station push, Hotfix 21-C), `collecterSelectionAzuraPush`,
  `majPanelDeplacerPush` + `majBoutonMoveGo`, `deplacerSelectionPlaylistAzura`
  (**UNE seule tâche** `AZURA_MOVE_MEDIA_BATCH` pour toute la sélection —
  pattern Phase 2), `viderPlaylistAzuraPush` (double `confirm()`, même
  route/tâche que l'Explorateur), `majPanelRenommerPush` +
  `renommerFichierAzuraPush` (1 titre exactement) ; `showPanel()` étendu ;
  `updatePushCount()` : règles d'activation (Déplacer ≥ 1 titre ACTIF coché,
  Vider dès la prévisualisation, Renommer == 1 titre ACTIF coché) +
  rafraîchissement des panneaux affichés ; journal contextuel push.
- `blueprints/azuracast.py` : **POST `/api/azura/batch/move_playlists`** —
  validations song_ids (normalisation Phase 2), source ≠ cible, station
  explicite ; insère **une** tâche `AZURA_MOVE_MEDIA_BATCH`.
- `airvs_worker/worker_ubuntu.py` (2026.11.30-A) : nouvel exécuteur
  `executer_azura_move_media_batch` (gardes source ≠ cible + playlists dans
  la station, lecture groupée `songs`, index basename / artist+title,
  `no_change` = ignoré [INFO], journal `move` par média déplacé, regen
  miroir unique si ≥ 1 déplacement, **aucun flag RadioDJ modifié**) ;
  **réalignement liste blanche polling** (`AZURA_MOVE_MEDIA`,
  `AZURA_EMPTY_PLAYLIST`, `AZURA_RENAME_MEDIA` présents dans le fichier
  déployé du 25/11 mais jamais commités) + `AZURA_MOVE_MEDIA_BATCH` ;
  **GF1** pour les 4 opérations retour ; **fix `s.path`** (SELECT
  pré-update METADATA_UPDATE — l'indice path du résolveur était muet,
  `song_avant['path']` toujours vide).
- `deploy_dashboard_vers_windows.sh` : bit exécutable restauré (100755).
- Tests hors-ligne du lot : `test_lot_2130.py` **30/30 PASS** (E contrôles
  de source, F route batch via test_client + FakeDB, G exécuteur batch
  FakeAPI/FakeDB) ; régression 21.2 : 52/52 PASS sur le dépôt.
- Point d'attention whitelist (contrôle fait le 30/11 après patchs :
  `grep -c` = **11 lignes** ≥ 3 attendu — l'après est sain ; l'état
  d'AVANT 28/11→30/11 reste indéterminé, non bloquant : le lot règle le
  problème dans tous les cas, un éventuel stock de tâches « en attente »
  sera drainé au redémarrage du worker réaligné).

### Recette complète du lot 30-A (a→g) — à passer après application du hotfix

- **a — Info-bulles** : Explorateur → 7 bulles ; **a2 — bulles boutons
  d'action Programmation** (cf. « Dernière étape » §4).
- **b — Boutons Programmation** : prévisualiser → barre sticky : 3 boutons
  présents ; Déplacer actif dès ≥ 1 ACTIF coché ; Vider actif dès la
  prévisualisation ; Renommer actif **seulement** avec exactement 1 ACTIF
  coché (grisé sinon, panneau explicite).
- **c — Déplacer batch** : cocher 2 titres ACTIF → source + cible →
  confirmer → journal contextuel push, **tâche unique**
  `AZURA_MOVE_MEDIA_BATCH`, récapitulatif worker (OK / no_change / non
  résolus / erreurs), regen miroir demandée ; contrôle AzuraCast (les
  titres quittent la source, rejoignent la cible).
- **d — Vider** : playlist de test → double confirmation → tâche
  `AZURA_EMPTY_PLAYLIST` + resync enchaîné (identique à l'Explorateur).
- **e — Renommer** : 1 titre → chemin cible complet → tâche
  `AZURA_RENAME_MEDIA` ; avec 2 titres cochés le bouton est grisé.
- **f — Fix s.path** : modal Métadonnées → édition d'un titre → le journal
  montre l'indice `path=` renseigné (plus de `(path=)` vide).
- **g — Badge** : sidebar → « Worker: 2026.11.30-A ».

## Étape précédente 2 — Mise au point architecture (30/11, gravée au protocole §1)

La repo `~/Documents/Projets_2026/Projet_AIRVS/dashboard/` sur la pige
(.17) **EST le dossier de production du worker** — le service exécute **en
place** `airvs_worker/worker_ubuntu.py` depuis la repo (preuve exploitant :
`pgrep -af worker_ubuntu`) ; `airvs_dashboard_v2/` est déployée vers
Windows-39 (.39) par `deploy_dashboard_vers_windows.sh` ; `airvs_mirror`,
`programmes-vps`, `scripts_monitoring` vivent aussi dans la repo. Aucun
dossier de production parallèle, aucune recopie du worker : après `git am`,
il ne demande qu'un redémarrage. **`PROTOCOLE_LIVRAISONS.md` fait foi pour
tous les agents** (gravé puis recalé le 30/11 — patchs 0003 et 0004 de la
série). Les lots futurs ne contiennent plus de `fichiers_a_deployer/`.

## Étape précédente 3 — Points soldés (mémoire)

- **Réparation 68799 : SANS OBJET** (décision 30/11) — titre déjà corrigé
  via l'UI + 2 lignes de cache existantes (stations 6 et 7) ; le point
  utile était le fix `s.path`, livré au lot 30-A.
- **Audit boutons R2/R4/R5 (29-30/11)** : conformes au panneau Explorateur
  (commit `43d8d6a` poussé du 25/11) — aucun lot ne les avait prévus pour
  Programmation ; décision 30/11 : les intégrer (lot 30-A). Leçon consignée :
  les hotfix appliqués en exploitation doivent être **committés dans la
  foulée** (les 3 entrées whitelist du 25/11 avaient échappé au dépôt).
- **21.7 P2 VALIDÉE (29/11)** ; op DB genre CLOSE (584 lignes) ; commits
  poussés `ae66d77` (feat 21.7 P2) + `2082a13` (docs CR 2026.11.29-B).

## État Phase 21

- 21.1 FAIT · 21.3 FAIT · **21.2 CLOS** · **21.4-a OBSERVATION ACTIVE** ·
  **21.7 : P1 CLOSE · P2 VALIDÉE (a→e)** · op DB genre CLOSE · réparation
  68799 SANS OBJET · **lot 2026.11.30-A + hotfix 30-B** (boutons
  Programmation + info-bulles + réalignement worker + s.path) — en attente
  de recette exploitation puis push unique ; P3 ensuite ; reste 21.6
  (~2-3 j) ; **21.5 mis de côté** (jumeaux AzuraCast + fusion genres à
  cadrer). GF3 (indexes) + comptage `IN_AZURACAST` = op DB sur .30/.39 ;
  GF5 partiel.
- **Prochaines étapes** : (1) appliquer `0005`+`0006` (hotfix info-bulles),
  redémarrage worker + deploy Windows-39, **recette a→g complète** puis
  **push unique** ; (2) jumeaux AzuraCast 27418 : vérifier le fichier
  programmé, mettre à jour ou supprimer le jumeau non concerné (volet 21.5) ;
  (3) runs journaliers 21.4-a puis bascule execution ; (4) **21.7 P3**
  (onglet « Fichier » du modal : renommage R5 + point d'entrée Explorateur +
  panneau post-action — le fix `s.path` est déjà livré), annexe A, P4 ;
  (5) 21.6 ensuite. 21.5 : hors lot courant.
