# CR COURANT — projet AIRVS

> Fichier roulant : remplacé à chaque étape importante (jamais empilé).
> Historique complet : `git log -p -- comptes_rendus/CR_COURANT.md`.
> **Mis à jour** : 01/12/2026 — **LOTS 2026.11.30-A + 2026.11.30-B POUSSES
> ET CLOS** : recette a→g (incl. a2 info-bulles) validée par l'exploitant,
> push unique exécuté le 01/12 → · **Base git** : `d046214` = dernier
> commit poussé sur GitHub au 01/12 · Rédaction : session agent IA

## Dernière étape — Clôture des lots 2026.11.30-A et 2026.11.30-B (poussés le 01/12)

### 1. Ce qui a été validé et publié

- **Recette a→g complète passée par l'exploitant** (« Tout est ok » —
  01/12), incluant l'**étape a2** ajoutée par le hotfix 30-B : bulles
  visibles sur les 3 boutons sticky et sur les 3 boutons d'action des
  panneaux Déplacer / Vider / Renommer du panneau Programmation.
- **Push unique le 01/12** : `2082a13..d046214 main -> main` — tout est
  parti ensemble (code, CR, protocole). Vérification agent : les 6 commits
  publiés portent exactement le contenu validé (arbres identiques au clone
  de référence) et le test info-bulles rejoué sur origin/main donne
  **9/9 PASS**.
- Les 6 commits publiés sur GitHub (SHAs locaux régénérés par `git am`, ce
  qui est normal — messages et contenus identiques) :
  `ef5800e` feat(lot 2026.11.30-A) boutons R2/R4/R5 au panneau
  Programmation · `d0bcca7` docs(cr) CR remplacé + mode opératoire git acté ·
  `54cee95` docs protocole livraisons gravé (marbre) · `0c32e9a` docs
  protocole recalé sur l'architecture réelle · `6c82c17` fix(lot
  2026.11.30-A) info-bulles des boutons d'action R2/R4/R5 · `d046214`
  docs(cr) lot 2026.11.30-A/B hotfix info-bulles avant push.

### 2. Ce que le lot 30-A/30-B laisse en place (pour mémoire)

- **Pan Programmation** : 3 boutons sticky + 3 panneaux contextuels
  (Déplacer batch = **UNE** tâche `AZURA_MOVE_MEDIA_BATCH` ; Vider =
  double confirmation + resync ; Renommer = exactement 1 titre) — routes
  `POST /api/azura/batch/move_playlists`, exécuteur worker
  `executer_azura_move_media_batch`, GF1 pour les 4 opérations retour.
- **Réalignement liste blanche polling worker** : `AZURA_MOVE_MEDIA`,
  `AZURA_EMPTY_PLAYLIST`, `AZURA_RENAME_MEDIA` désormais commités (les
  entrées du 25/11 n'avaient jamais quitté le fichier déployé pour le
  dépôt) + `AZURA_MOVE_MEDIA_BATCH`.
- **Fix `s.path`** METADATA_UPDATE : l'indice path du résolveur fonctionne
  (base du futur onglet « Fichier » du modal, P3).
- **Info-bulles** : 7 boutons Explorateur + tous les boutons du panneau
  Programmation (sticky + action + ⟳) dotés de leur info-bulle (hotfixes
  30-A et 30-B).
- **PROTOCOLE_LIVRAISONS.md** gravé et recalé — repo = production worker,
  patchs `git am`, push unique après recette ; fait foi pour tous les
  agents.
- Tests hors-ligne livrés avec les lots : `test_lot_2130.py` 30/30 PASS,
  `test_hotfix_infobulles_2130.py` 9/9 PASS (contrôles de source, rejouables
  sur le dépôt ; le second est dans le dossier de livraison 30-B).

### 3. Rien en attente côté 30-A/30-B

Aucun reste à faire sur ces lots : code déployé (worker redémarré, Windows-39
redéployé + Flask redémarré pendant la recette), recette validée, push
effectué. La page suivante du projet repart du propre : base `d046214`,
tout agent aligne son clone avec `git pull` avant de travailler.

## Étape précédente 1 — Points soldés (mémoire)

- **Réparation 68799 : SANS OBJET** (décision 30/11) — titre déjà corrigé
  via l'UI + 2 lignes de cache existantes (stations 6 et 7) ; le point
  utile était le fix `s.path`, livré et publié dans le lot 30-A.
- **Audit boutons R2/R4/R5 (29-30/11)** : conformes au panneau Explorateur
  (commit `43d8d6a` poussé du 25/11) ; décision 30/11 : les intégrer au
  panneau Programmation (fait — lot 30-A). Leçon consignée : les hotfix
  appliqués en exploitation doivent être **committés dans la foulée**.
- **21.7 P2 VALIDÉE (29/11)** ; op DB genre CLOSE (584 lignes) ; commits
  poussés `ae66d77` (feat 21.7 P2) + `2082a13` (docs CR 2026.11.29-B).
- **Mise au point architecture (30/11, protocole §1)** : la repo sur la
  pige (.17) EST le dossier de production du worker (exécution en place,
  preuve `pgrep`) ; `airvs_dashboard_v2/` déployée vers Windows-39 par le
  script de la repo ; `airvs_mirror`, `programmes-vps`, `scripts_monitoring`
  vivent aussi dans la repo. Gravé au protocole, publié avec le lot.

## État Phase 21

- 21.1 FAIT · 21.3 FAIT · **21.2 CLOS** · **21.4-a OBSERVATION ACTIVE**
  (runs journaliers ; bascule `execution` après 2-3 runs conformes) ·
  **21.7 : P1 CLOSE · P2 VALIDÉE (a→e)** ; op DB genre CLOSE ; réparation
  68799 SANS OBJET ; **lots 2026.11.30-A + 30-B CLOS (poussés 01/12,
  `d046214`)** ; P3 ensuite ; reste 21.6 (~2-3 j) ; **21.5 mis de côté**
  (jumeaux AzuraCast + fusion genres « mêmes noms / IDs différents » à
  cadrer). GF3 (indexes) + comptage `IN_AZURACAST` = op DB sur .30/.39 ;
  GF5 partiel.
- **Prochaines étapes** : (1) jumeaux AzuraCast 27418 : vérifier le fichier
  programmé, mettre à jour ou supprimer le jumeau non concerné (volet 21.5) ;
  (2) runs journaliers 21.4-a puis bascule execution ; (3) **21.7 P3**
  ensuite (onglet « Fichier » du modal : renommage R5 + point d'entrée
  Explorateur + panneau post-action — le fix `s.path` est déjà en place),
  annexe A, P4 ; (4) 21.6 ensuite. 21.5 : hors lot courant.
