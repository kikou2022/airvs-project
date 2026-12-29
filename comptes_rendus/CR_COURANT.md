# CR COURANT — projet AIRVS

> Fichier roulant : remplacé à chaque étape importante (jamais empilé).
> Historique complet : `git log -p -- comptes_rendus/CR_COURANT.md`.
> **Mis à jour : 29/12/2026 — lot « 2026.12.29-C » (monitoring fidèle .39 :
> assignment .39 corrigé + divergence visible à chaque déploiement) —
> livré par INSTALLATEUR AUTOCONTENU, en attente d'application** · base :
> lots 27-A + 28-A + 29-A BIS appliqués localement (origin/main a29d150 +
> 6 commits locaux, push en attente) · Rédaction : session agent IA du
> 29/12.

## Dernière étape — Lot 2026.12.29-C : le monitoring doit refléter la réalité de l'antenne

### 0. Origine (29/12, 11:00 — capture de .39)

Retour exploitant après consultation du dashboard sur .39
(http://192.168.1.39:5000/#stream6, 11:00:05) :

> « visuellement retour en arrière et de plus le monitoring ne
> correspond pas à la réalité audio, le stream12 est monitoré par .30
> et le stream6 par .37 »

La capture montrait : l'ANCIENNE carte « Monitoring antenne (Player) »
de Maintenance, Station 6 « monitoré par DELL_30 », volume 90 %, état
« Arrêté » — alors que l'audio de stream6 était bien ON AIR (monitoré
par K53SC .37). Diagnostic en deux causes indépendantes :

1. **L'interface vue est l'ANCIENNE** : le V4 (onglet « Monitoring
   antenne » de 1er niveau, 2 cartes station×machine) n'a jamais été
   DÉPLOYÉ sur .39 — la machine servait encore le déploiement d'avant
   le lot 29-A BIS. Le « retour en arrière » visuel n'est pas le lot
   V4 : c'est l'ancienne carte, jamais remplacée sur .39.
2. **L'assignment de .39 a dérivé sans qu'aucun contrôle ne le voie** :
   `monitoring_assignment.json` est un fichier d'ÉTAT runtime de .39
   (relu à chaque requête, réécrit par la bascule UI). Le script de
   déploiement ne le copie PAS (choix historique) — mais ne l'AFFICHAIT
   pas non plus. Résultat : la copie de .39 disait toujours
   « stream6 → dell » alors que la réalité (et la repo) est
   « stream12 → dell (.30) · stream6 → k53sc (.37) ». Le dashboard
   interrogeait donc .30 pour stream6 : service inactif → « Arrêté »,
   volume lu sur la carte son de .30 (90 %), journal de .30. **Aucune
   de ces données n'était la réalité.**

### 1. Contenu livré — 2 commits (1 fix + 1 docs(cr), protocole §4)

| Fichier | Nature |
|---|---|
| `airvs_dashboard_v2/deploy_dashboard_vers_windows.sh` | **Version 2026.12.29-C.** (1) **Nouvelle ÉTAPE 10 « Assignment monitoring (LECTURE SEULE) »** : affiche côte à côte l'assignment de .39 (prod) et celui de la repo (source), et alerte en cas de DIVERGENCE avec la consigne de correction (sélecteur « Monitoring par » du panneau, ou installe_lot_20261229C.sh) — le fichier n'est JAMAIS écrasé par le déploiement : c'est un état runtime. (2) `monitoring_assignment.json` est désormais SAUVEGARDÉ dans le backup pré-déploiement. (3) Cache-busters vérifiés pour les modules du panneau : `monitoring-antenne.js` ≥ 1, `pont-player.js` ≥ 5, `navigation.js` ≥ 6. (4) Nettoyage des fichiers inertes de l'ancien lecteur V3 (29-B non retenu) : `templates/player_v3.html`, `player_v3_config.json` (`blueprints/player_v3.py` déjà nettoyé automatiquement). (5) `DEST_DIR` surchargeable via `DEST_DIR_DEPLOY` (tests). (6) Message final actualisé : l'onglet « 📡 Monitoring antenne » de 1er niveau remplace l'ancienne carte « Monitoring & Player ». |

`monitoring_assignment.json` (repo) : DÉJÀ CORRECT —
`stream12 → dell (.30) · stream6 → k53sc (.37)` — inchangé par le lot
(c'est la valeur de réalité confirmée par l'exploitant le 29/12).

**Actions hors-git de l'installateur** (exécutées sur la pige, via le
montage /mnt/win_dashboard_v2 — aucune n'agit sur l'historique git) :
1. **Correction de l'assignment de .39** : si le fichier de .39 diverge
   de `{"stream12": "dell", "stream6": "k53sc"}`, il est SAUVEGARDÉ
   (monitoring_assignment.json.avant-29C-<horodatage>) puis réécrit, et
   relu pour vérification. La correction est immédiate sur le dashboard
   en cours (le fichier est relu à chaque requête — pas de relance Flask
   nécessaire pour ÇA) : stream6 repasse « En lecture » sur K53SC .37,
   volume et journal lus sur la BONNE machine.
2. **Déploiement .39** : si le montage est présent et que .39 ne sert
   pas encore le V4 (ancienne carte détectée), l'installateur exécute
   `deploy_dashboard_vers_windows.sh` (backup + copie + MD5 + cache-
   busters) puis re-vérifie les marqueurs V4 côté .39 (onglet
   nav-monitoring, cartes mon-card-stream12/6, monitoring-antenne.js,
   ?v=5). Si .39 est déjà à jour : « déjà déployé », rien à faire.
3. **Verdict final** affiché : état repo / assignment .39 / interface
   .39, avec la SEULE étape manuelle restante (relancer Flask sur .39 :
   `python app.py`, puis Ctrl+Shift+R dans le navigateur).

### 2. Pourquoi ça marchera (mécanique)

- La donnée affichée redevient la réalité : l'assignment .39 corrigé =
  stream12 interrogé sur .30, stream6 sur .37 — services actifs, titres,
  volumes et journaux lus sur les BONNES machines.
- La dérive ne peut plus être invisible : chaque déploiement AFFICHE
  l'assignment de .39 et le compare à la repo ; chaque carte du panneau
  V4 affiche son hôte (« Monitoring par ») — un stream qui pointe sur
  la mauvaise machine se voit EN UN REGARD.
- Le déploiement reste non destructeur pour l'état runtime : jamais
  d'écrasement de l'assignment (le sélecteur « Monitoring par » reste
  la source de vérité côté exploitation), mais sauvegarde + visibilité.

### 3. Tests hors-ligne — 12/12 PASS (rejoués sur témoin)

`test_lot_20261229c.py` (embarqué dans l'installateur, exécuté depuis
la racine de la repo, zéro réseau) : C1 version 2026.12.29-C du script
de déploiement · C2 DEST_DIR surchargeable · C3 étape assignment présente
(lecture seule) · C4 JAMAIS d'écriture de l'assignment par le
déploiement (aucun cp vers monitoring_assignment.json) · C5 assignment
sauvegardé dans le backup · C6 cache-busters antenne vérifiés (3
modules) · C7 nettoyage des fichiers V3 inertes · C8 syntaxe bash
valide · C9 assignment repo = réalité (dell/k53sc) · C10 marqueurs V4
toujours en place (sonde + ?v=5 + monitoring-antenne.js) · C11 CR
remplacé · C12 pas de modification de monitoring_assignment.json par
les patchs du lot.

Déploiement testé sur cible simulée : MD5 OK, cache-busters antenne OK,
divergence détectée et affichée SANS écrire, fichiers V3 nettoyés,
assignment inchangé par le déploiement (vérifié avant/après).

### 4. Livraison — installateur autocontenu (protocole §5)

- **`installe_lot_20261229C.sh`** : UN fichier contenant les 2 patchs
  git + la recette 12 tests ; `bash installe_lot_20261229C.sh` fait
  tout : contrôle md5 interne, nettoyage d'une session `git am`
  interrompue, contrôle de base (lot 29-A BIS requis), `git am` des
  2 commits — LOCAUX, rien n'est poussé —, correction de l'assignment
  .39 (avec sauvegarde), déploiement .39 si nécessaire, vérifications
  finales, recette depuis la racine de la repo. Ré-exécutable sans
  risque (2ᵉ passage : lot détecté, actions .39 seules). md5 publié
  dans le chat.
- **Prérequis** : lot 2026.12.29-A BIS appliqué (contrôlé par marqueurs :
  `MONITORING_ETAT_VERSION = "2026.12.29-A"` dans player.py +
  `pont-player.js?v=5` dans index.html). Annulation du lot seul :
  `git reset --hard HEAD~2` (les 6 commits précédents restent).
- **Sans le montage /mnt/win_dashboard_v2** : le lot s'applique quand
  même ; les actions .39 sont affichées comme conduite à tenir
  manuelle (monter le partage puis relancer l'installateur, ou corriger
  via le sélecteur « Monitoring par » + déployer à la main).

### 5. Déploiement et recette (protocole §1/§2)

1. Worker .17 : NON modifié — aucun redémarrage requis.
2. L'installateur déploie déjà si le montage est présent. Reste à faire
   SUR .39 : relancer Flask (`python app.py`) — indispensable pour
   player.py (sonde d'état) — puis Ctrl+Shift+R dans le navigateur.
3. Recette navigateur : la sidebar affiche « 📡 Monitoring antenne »
   (section ANTENNE) ; PLUS D'ANCIENNE CARTE dans Maintenance ; les 2
   cartes montrent **stream12 → DELL .30 et stream6 → K53SC .37**, état
   réel en ≤ ~15 s, bandeaux « EN LECTURE » si l'audio est on air ;
   volume et journal de la BONNE machine ; l'URL /#stream6 conserve
   l'onglet outils sélectionné.
4. Push unique après recette OK (`git push origin main`) : les 8 commits
   locaux (27-A ×2, 28-A ×2, 29-A ×2, 29-C ×2) partent ENSEMBLE.

### 6. Points de vigilance

1. L'assignment .39 reste un état runtime : le sélecteur « Monitoring
   par » du panneau le modifie (bascule). Le déploiement l'affiche et
   le sauvegarde mais ne l'écrase plus JAMAIS.
2. Si la bascule UI est utilisée, le fichier .39 diverge de la repo :
   c'est NORMAL (la prod est la vérité) — le déploiement l'indiquera
   comme divergence informative, pas comme une erreur.
3. La correction d'assignment est efficace immédiatement (fichier relu
   à chaque requête) mais le NOUVEAU player.py (sonde) exige la relance
   de Flask sur .39 : sans relance, l'ancien player tourne avec le bon
   assignment (données correctes), sans les bénéfices V4.
4. `categories_radiodj.json` : toujours hors périmètre, aucun patch du
   lot ne le touche.
5. Le premier cycle de la sonde affiche « VÉRIFICATION EN COURS… »
   (≤ ~15 s) — voulu : jamais de faux injoignable instantané.

## Contexte antérieur (clos — détail dans `git log`)

- **Lot 2026.12.29-A BIS (lecteur intégré AU dashboard + sonde)** :
  appliqué localement — le V4 corrigeait l'installateur d'origine
  (contrôle de base faux négatif + patchs régénérés sur la base 28-A
  réelle, pont-player ?v=5). Le 29-C pose dessus.
- **Lot 2026.12.28-A (onglets temps réel + bascule robuste + volume
  1-ssh)** : appliqué localement — correctifs intégrés au V4.
- **Lot 2026.12.27-A (résilience SSH monitoring)** : appliqué localement,
  contenu conservé (journal 30 s, garde stopped, ConnectTimeout).
- Page « lecteur V3 » (29-B non retenu) : REMPLACÉE par le V4 ; ses
  fichiers inertes sur .39 sont nettoyés par le déploiement 29-C.
- **Lot 2026.12.26-A (ergonomie grille)** + lot 2025-B : POUSSÉS
  (origin/main a29d150). Incident livraison 25-26/12 : clos par la
  norme installateur autocontenu (§5).
- 27/12 : reprise manuelle du monitoring (monitoring_assignment.json
  réécrit ; player relancé) ; incident « Timeout SSH (10s) » à
  l'origine du lot 28-A ; incident assignment invisible (stream6 sur
  .30) clôturé par le présent lot 29-C.
- Lots 2026.12.10-A/B/C, 2026.12.17-A : clos, poussés. Diagnostic FLAC :
  en attente exploitant. 21.4-a auto-purge : observation active.
  Vigilance clé API worker ~ligne 211 : lot dédié.

## État Phase 21

- 21.1 FAIT · 21.3 FAIT · 21.2 CLOS · **21.4-a OBSERVATION ACTIVE** ;
  lots 11.30, 12.10, 12.17, 22/12, 25-B, 26-A : clos/poussés ; 27-A,
  28-A, 29-A BIS appliqués localement (push après recette) ; **lot
  2026.12.29-C LIVRÉ (installateur : commits + correction .39 +
  déploiement) — application, recette puis push EN ATTENTE** ; 21.5 mis
  de côté ; reste 21.6 (~2-3 j) ; 21.7 P3/P4.
- **Prochaines étapes** : (1) `bash installe_lot_20261229C.sh` →
  relancer Flask sur .39 → Ctrl+Shift+R → recette navigateur → push
  unique (8 commits) ; (2) diagnostic FLAC → lot D éventuel ; (3)
  promotion nocturne, enquête crons/backup AzuraCast #2, orphelin
  « GINETTE KOLINKA », /tmp 50478 ; (4) runs 21.4-a puis bascule
  execution ; (5) décision clé API worker ; (6) jumeaux AzuraCast
  27418 (21.5) ; (7) 21.7 P3, annexe A, P4 ; (8) 21.6.
