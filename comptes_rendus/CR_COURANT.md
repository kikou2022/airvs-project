# CR COURANT — projet AIRVS

> Fichier roulant : remplacé à chaque étape importante (jamais empilé).
> Historique complet : `git log -p -- comptes_rendus/CR_COURANT.md`.
> **Mis à jour : 29/12/2026 — lot « 2026.12.29-A BIS » (monitoring
> antenne V4 : lecteur intégré AU dashboard + sonde d'état en
> arrière-plan — réponse instantanée, fin des faux « injoignable ») —
> livré par INSTALLATEUR AUTOCONTENU corrigé, en attente
> d'application** · base : lots 27-A + 28-A appliqués localement
> (origin/main a29d150 + 4 commits locaux, push en attente) · Rédaction :
> session agent IA du 29/12.

## Dernière étape — Lot 2026.12.29-A : le monitoring antenne revu de A à Z, DANS le dashboard

### 0. Origine (28/12 au soir — 29/12)

Retour exploitant après test de la page « lecteur V3 » (page séparée
`/player/v3`, capture du 28/12 23:51 — les DEUX stations affichaient
« INJOIGNABLE / SSH ne répond pas, timeout 12 s », commandes désactivées,
volume « n/d ») :

> « le lecteur V3 sort complètement du dashboard ? ce n'est pas
> satisfaisant et de plus il ne répond pas. À revoir totalement. »

Diagnostic de fond (confirmé par la capture) :

1. **Sortie du dashboard** : le lecteur V3 était une PAGE SÉPARÉE — la
   navigation, le thème et les repères du dashboard disparaissaient.
2. **Page qui « ne répond pas »** : chaque affichage de l'état déclenchait
   des SSH SYNCHRONES (statut, volume, overview, 10-25 s chacun) ; les
   machines chargées (dell .30) dépassaient les délais => tout affichait
   « INJOIGNABLE » alors que le monitoring tournait, et les commandes se
   retrouvaient désactivées d'office. La page paraissait morte.

### 1. Contenu livré — 2 commits (1 feat + 1 docs(cr), protocole §4)

| Fichier | Nature |
|---|---|
| `airvs_dashboard_v2/blueprints/player.py` | **Sonde d'état en arrière-plan** : un thread démon sonde CHAQUE machine (1 SSH combiné : services systemctl + volume ALSA + charge + uptime + dernier titre du journal) toutes les 10 s, timeout SSH 15 s, et alimente un cache thread-safe. **`INJOIGNABLE` n'est affiché qu'après 3 échecs consécutifs** — avant : « VÉRIFICATION » avec la dernière donnée connue ; une réponse lente (> 5 s) reste UTILISABLE (« SSH LENT » + charge). **Anti-contention** : pendant une action (bascule/volume/systemctl), la sonde ne lance PAS de SSH concurrent sur la même machine (cause profonde des faux « injoignable »), et elle est RÉVEILLÉE à la fin (cache frais aussitôt). **Nouvelle route `/api/monitoring/etat`** : réponse INSTANTANÉE (< 50 ms, lue dans le cache) — c'est la seule route d'état appelée par le navigateur (polling 5 s) : ZÉRO SSH déclenché par le navigateur. **Nouvelle route `/api/monitoring/sonde` (POST)** : réveille la sonde après une action. `/api/monitoring/overview` réécrite sur le cache (forme de réponse 28-A inchangée + champs enrichis — plus AUCUN SSH ici, c'était la cause de l'onglet figé). Toutes les routes 27-A/28-A conservées (start/stop/restart/journal/volume/switch/assignment, garde is-active, timeout systemctl 25 s, journal 30 s, garde stopped). |
| `airvs_dashboard_v2/index.html` | **Onglet sidebar « 📡 Monitoring antenne » de 1er niveau** (section Antenne, après Piges & Podcasts) : le lecteur EST le dashboard — mêmes sidebar, thème, navigation ; plus aucune page séparée. Le pane contient : **2 CARTES STATION × MACHINE** (Station 7/stream12 vert, Station 6/stream6 bleu) avec **bandeau d'état proéminent** (EN LECTURE / SERVICE ARRÊTÉ / MONITORING ARRÊTÉ / MACHINE INJOIGNABLE / VÉRIFICATION / BASCULE EN COURS), badge SSH par carte (OK + latence / LENT + charge / HORS LIGNE / VÉRIF…), titre en cours, commandes ▶⏹🔄📄, volume, **sélecteur « Monitoring par » = bascule + réactivation 1 clic**, progression d'étapes + chrono DANS la carte. Puis la carte **« Outils du pont »** (boutons Station 7 / Station 6) : journal, sélecteur de flux, spectre, archives, flux actif — **déplacés de la carte Maintenance (ids inchangés)**. Bandeau dédié si le dashboard lui-même est injoignable (≠ machine injoignable). Ancienne carte « Monitoring & Player » du pane Maintenance supprimée (entrée sous-menu retirée). Cache-busters `navigation.js?v=6` + `pont-player.js?v=5` + `monitoring-antenne.js?v=1`. |
| `airvs_dashboard_v2/static/js/modules/navigation.js` | **`MAIN_PANE_IDS` += `nav-monitoring`** : le nouveau pane est une vue de 1er niveau — sans cette entrée, il ne serait PAS masqué en quittant l'onglet (superposition de panes). Cache-buster `navigation.js?v=6`. |
| `airvs_dashboard_v2/static/js/modules/pont-player.js` | Module **recentré sur les outils du pont** (journal, archives, flux actif, config des flux, spectre Web Audio, lecteur audio barre) : l'ancienne UI d'état (onglets de station, bandeau « Affiché », dropdown hôte, slider volume, logique de bascule) est retirée au profit de monitoring-antenne.js. **Pont public `window._pontSelectionnerStream(sid)`** : les cartes pilotent la station des outils ; `window._pontRafraichirJournal()` ; bandeau de messages partagé `window._airvsMessageMonitoring()`. Polling du flux actif : 30 s (au lieu de 10) et UNIQUEMENT si le pane monitoring est affiché (moins de SSH vers des machines chargées). Station mémorisée dans l'URL (#stream6) conservée. |
| `airvs_dashboard_v2/static/js/modules/monitoring-antenne.js` | **NOUVEAU module** (V4) : polling `/api/monitoring/etat` toutes les 5 s (fetch borné 8 s, backoff d'affichage) ; rendu des 2 cartes — **table de vérité du bandeau** (bascule en cours > stopped > machine injoignable confirmée > vérification > service actif/arrêté), machine lente ≠ injoignable ; commandes service (confirm pour arrêter/relancer) avec messages explicites — boutons actifs même machine lente : la réponse SSH est la réponse réelle ; volume optimiste puis confirmé par la sonde ; bascule avec pré-annonce du conflit carte son, étapes + chrono dans la carte, réactivation en 1 clic ; pilotage des outils via `_pontSelectionnerStream` ; bandeau « connexion dashboard perdue » avec compteur de tentatives ; aucun `alert()` nu. |
| `airvs_dashboard_v2/static/css/style.css` | `.mon-banner` : bandeau XXL proéminent (titre 1,3 rem, 800) + 6 états code-couleur + bordure gauche 6 px ; états transitoires animés (respiration 1,6 s, jamais clignotants) ; `.mon-badge-ssh` 5 états ; thème clair + thème sombre complets. Remplace les styles `.player-tab-dot`/`#player_streams_tabs` du lot 28-A (éléments retirés). **BUG DÉCOUVERT ET CORRIGÉ (préexistant, phase 19.1)** : un commentaire de ce fichier contenait une séquence star-slash parasite (« AZURA_ACTIVE_ » suivi de « /etc. ») qui fermait le commentaire EN PLEIN MILIEU — depuis la phase 19.1, le parseur CSS de **Chromium ignorait TOUTE la fin du fichier** (règles `.badge-azura*`, onglets 28-A, et les bandeaux du présent lot) : 144 règles chargées sur 179. Commentaire réécrit, contrôlé par recette (M41) et vérifié au navigateur (179/179 règles chargées, bandeaux colorés). |

### 2. Pourquoi ça marchera (mécanique)

- **« Il ne répond pas » disparaît à la racine** : le navigateur n'émet
  plus AUCUN SSH pour l'état — il lit un cache maintenu par la sonde
  (2 SSH de 15 s max toutes les 10 s, un par machine, en parallèle).
  La page affiche l'état connu en < 50 ms, même si les machines rament.
- **Plus de faux « injoignable »** : il faut 3 échecs SSH CONSÉCUTIFS
  avant d'afficher MACHINE INJOIGNABLE ; un simple timeout (machine
  chargée) laisse la carte en « VÉRIFICATION… » avec le dernier état
  connu et l'âge de la dernière réponse. La capture du 28/12 (les deux
  stations « INJOIGNABLE » d'un coup) ne peut plus se produire.
- **La page reste dans le dashboard** : c'est un onglet de 1er niveau,
  pas une page séparée — on ne « sort » plus du dashboard pour piloter
  l'antenne.
- **Les commandes répondent toujours** : boutons actifs même machine
  lente (message « SSH LENT + charge » explicite) ; désactivés UNIQUEMENT
  si le stream est « stopped » (réactivation = choisir une machine dans
  la carte, 1 clic, progression étape par étape avec chrono).
- **Anti-contention** : la sonde ne concurrence plus les actions SSH
  sur une machine chargée — elle attend, puis est réveillée.

### 3. Tests hors-ligne — 42/42 PASS (rejoués sur témoin)

`test_lot_20261229a.py` (embarqué dans l'installateur, exécuté depuis la
racine de la repo, stubs flask/pymysql/config/utils — zéro réseau) :
M1 marqueurs version + seuils · M2 cartographie machines (dell + k53sc,
2 services chacune) · M3 commande sonde unique (K|ok/charge/uptime/svc/
vol/titre, amixer Master/Speaker/PCM, journalctl « Titre : ») · M4 regex
volume identique au 28-A · M5 parse complet (pipe dans un titre) · M6
sans K|ok => None · M7 sonde OK (etat/volume/titres) · M8 machine lente
=> « lent » (pas injoignable) · M9 1er échec => VÉRIFICATION (pas de faux
injoignable) · M10 3 échecs => injoignable confirmé · M11 rétablissement
=> ok + remise à zéro · M12 `/etat` instantané, 2 machines + 2 streams,
ZÉRO SSH pendant l'appel · M13 stream12 actif (titre, volume, host) ·
M14 stream6 stopped (volume null) · M15 overview 28-A inchangée depuis
le cache · M16 overview injoignable => erreur=ssh · M17 anti-contention
(sonde bloquée pendant action, relancée après) · M18 réveil de sonde ·
M19 démarrage unique du thread (2 appels => 1 thread) · M20 sidebar
onglet 1er niveau + entrée Maintenance retirée · M21 pane présent +
ancienne carte supprimée · M22 ids des 2 cartes complets · M23 ids des
outils déplacés UNIQUES (pas de doublon) · M24 cache-busters v=5/v=1 ·
M25 pont-player sans référence obsolète · M26 ponts publics + polling
flux 30 s filtré par visibilité · M27 outils conservés · M28 polling
`/etat` + réveil + fetch borné · M29 les 6 états de bandeau · M30
machine lente ≠ injoignable · M31 actions/volume/bascule/réactivation ·
M32 pré-annonce carte son + chrono + fin des alert nus · M33 pilotage
des outils · M34 CSS 6 états + badges + 2 thèmes · M35 toutes les routes
27-A/28-A + nouvelles · M36 garde is-active 28-A intacte · M37 assignment
intact · M38 config.py cohérente · M39 CR remplacé · M40 syntaxe JS
(node --check) · M41 plus aucune séquence de commentaire parasite dans
style.css (bug phase 19.1 corrigé) · M42 navigation.js : MAIN_PANE_IDS
contient nav-monitoring (sinon superposition de panes) + cache-buster ?v=6.

### 4. Livraison — installateur autocontenu CORRIGÉ (protocole §5)

- **POURQUOI CE « BIS »** : la première livraison du 29-A V4 (md5
  8854ea…) avait DEUX défauts découverts lors de la vérification du
  29/12 sur la repo réelle : (a) son contrôle de base exigeait le
  marqueur `pont-player.js?v=2` — or le lot 28-A écrit `?v=3`, le
  contrôleur refusait donc TOUJOURS (« Base requise ABSENTE ») alors
  que la base 28-A était bien appliquée (faux négatif) ; (b) les
  patchs avaient été calibrés sur un banc de test dont l'état « 28-A »
  divergeait de la repo réelle (contenu 27-A absent, `?v=2` au lieu de
  `?v=3`, utils.py différent) — le `git am` y aurait échoué de toute
  façon. Le BIS régénère les 2 patchs SUR LA BASE 28-A RÉELLE, corrige
  le contrôle (marqueurs `?v=3` + repli sur les sujets de commits) et
  porte le cache-buster pont-player à `?v=5` (v=3 du 28-A et v=4 des
  anciens 29-A/29-B ont déjà été servis aux navigateurs : le module
  réécrit doit être rechargé partout).
- **`installe_lot_20261229A_bis.sh`** : UN fichier contenant les 2
  patchs git (régénérés) + la recette 42 tests ; `bash
  installe_lot_20261229A_bis.sh` fait tout (contrôle md5 interne,
  nettoyage d'une session `git am` interrompue le cas échéant, contrôle
  de base, `git am` des 2 commits — LOCAUX, rien n'est poussé —,
  recette depuis la racine de la repo). Ré-exécutable sans risque
  (2ᵉ passage : lot détecté, recette seule). md5 publié dans le chat.
- **Prérequis** : lots 27-A + 28-A appliqués (contrôlé par marqueurs sur
  l'état 28-A réel : `SSH_SYSTEMCTL_TIMEOUT = 25` dans player.py +
  `pont-player.js?v=3` dans index.html, avec repli sur les sujets de
  commits si les fichiers ont été touchés). Annulation du lot seul :
  `git reset --hard HEAD~2` (les 4 commits 27-A/28-A restent).
- ⚠ **Si un lot « lecteur V3 » (page séparée /player/v3) avait été
  appliqué** sur la repo : le retirer d'abord (`git am --abort` puis
  reset vers le commit CR 28-A — `git log --oneline | grep 2026.12.28-A`)
  — le présent lot le REMPLACE intégralement (aucun fichier /player/v3
  n'est attendu dans la base).
- Les DEUX anciens fichiers `installe_lot_20261229A.sh` (V4 d'origine
  md5 8854ea… et ancien « une carte par station » md5 b0d7e0…) ne sont
  plus à lancer — à ranger dans `Archives/`.

### 5. Déploiement et recette (protocole §1/§2)

1. Worker .17 : NON modifié par ce lot — aucun redémarrage requis.
2. `airvs_dashboard_v2/deploy_dashboard_vers_windows.sh` + relance Flask
   sur .39 (player.py, index.html, pont-player.js?v=5,
   monitoring-antenne.js?v=1, navigation.js?v=6, style.css).
3. Recette navigateur (Ctrl+Shift+R) : l'onglet « 📡 Monitoring antenne »
   est dans la section ANTENNE de la sidebar ; les 2 cartes s'affichent
   immédiatement (« VÉRIFICATION EN COURS… ») puis passent à l'état réel
   en ≤ ~15 s SANS jamais figer la page ; **quitter l'onglet le masque
   proprement** (superposition impossible — M42) ; rafraîchir pendant qu'une
   machine est chargée : la page répond instantanément (cache) ; couper
   une machine : « VÉRIFICATION… » puis « MACHINE INJOIGNABLE » seulement
   après ~30 s (3 échecs), avec l'âge de la dernière réponse ; bascule
   stream6 → DELL .30 : confirm avec pré-annonce, étapes + chrono dans
   la carte, réactivation de l'autre station en 1 clic ; le slider volume
   répond (~1 SSH) et ne produit plus de NetworkError ; les boutons
   Station 7 / Station 6 basculent les outils du pont (journal, spectre,
   archives) ; la carte « Monitoring & Player » n'existe plus dans
   Maintenance.
4. Push unique après recette OK (`git push origin main`) : les 6 commits
   locaux (27-A ×2, 28-A ×2, 29-A ×2) partent ENSEMBLE.

### 6. Points de vigilance

1. `monitoring_assignment.json` n'est PAS modifié par le lot (le fichier
   de prod garde l'état réel du 27/12 — stream12 sur dell, stream6 sur
   k53sc) ; la recette vérifie sa structure intacte.
2. La sonde fait 1 SSH par machine toutes les 10 s (2 au total) : c'est
   MOINS qu'avant (statut 15 s + flux 10 s + overview 20 s par stream, en
   série) ; le polling du flux actif passe à 30 s et ne tourne que pane
   affiché. Sur machine chargée, la latence et la charge sont AFFICHÉES
   sur la carte (badge « SSH LENT »).
3. `/api/monitoring/overview` garde sa forme 28-A (compat) mais est
   désormais servie par le cache — un éventuel consommateur externe
   verrait un état au plus vieux de 10 s.
4. Le titre « en cours » vient du journalctl (30 dernières lignes) lu
   par la sonde : rafraîchi au rythme de la sonde (≤ 10 s), pas en
   continu.
5. `categories_radiodj.json` : modification locale non commitée
   (dossier 22/12) — toujours hors périmètre, aucun patch du lot ne la
   touche.
6. La sonde démarre au PREMIER appel d'une route d'état (thread démon)
   ; le premier cycle (≤ ~15 s) affiche « VÉRIFICATION EN COURS… » —
   c'est voulu : jamais de faux injoignable instantané.

## Contexte antérieur (clos — détail dans `git log`)

- **Lot 2026.12.28-A (onglets temps réel + bascule robuste + volume
  1-ssh)** : appliqué localement, recette exploitant en cours — ses
  correctifs (timeout systemctl 25 s, garde is-active, volume 1 SSH)
  sont INTÉGRÉS au présent lot (routes inchangées).
- **Lot 2026.12.27-A (résilience SSH monitoring)** : appliqué en local,
  non poussé — contenu CONSERVÉ par le présent lot (journal 30 s, garde
  stopped, ConnectTimeout, message actionnable).
- Page « lecteur V3 » (page séparée, lot 2026.12.29-B non retenu) :
  REMPLACÉE par le présent lot — fin de l'objet du retour du 28-29/12.
  Si elle avait été déployée sur .39, trois fichiers inertes y resteront
  (blueprints/player_v3.py, templates/player_v3.html,
  player_v3_config.json) : plus importés par app.py donc inoffensifs ;
  à supprimer à la main sur .39 pour une copie propre.
- **Lot 2026.12.26-A (ergonomie grille)** + lot 2025-B : POUSSÉS
  (origin/main a29d150). Incident livraison 25-26/12 : clos par la norme
  installateur autocontenu (§5).
- 27/12 : reprise manuelle du monitoring (monitoring_assignment.json
  réécrit ; player relancé) ; incident « Timeout SSH (10s) » à
  l'origine du lot 28-A.
- Lots 2026.12.10-A/B/C, 2026.12.17-A : clos, poussés. Diagnostic FLAC :
  en attente exploitant. 21.4-a auto-purge : observation active.
  Vigilance clé API worker ~ligne 211 : lot dédié.

## État Phase 21

- 21.1 FAIT · 21.3 FAIT · 21.2 CLOS · **21.4-a OBSERVATION ACTIVE** ;
  lots 11.30, 12.10, 12.17, 22/12, 25-B, 26-A : clos/poussés ; 27-A et
  28-A appliqués localement (push après recette) ; **lot 2026.12.29-A
  BIS LIVRÉ (installateur corrigé) — application, déploiement, recette
  puis push EN ATTENTE** ; 21.5 mis de côté ; reste 21.6 (~2-3 j) ;
  21.7 P3/P4.
- **Prochaines étapes** : (1) `bash installe_lot_20261229A_bis.sh` →
  déploiement §5 → recette → push unique (27-A + 28-A + 29-A ensemble,
  cf. protocole §2 : un seul push après recette) ; (2) diagnostic FLAC →
  lot D éventuel ; (3) promotion nocturne, enquête crons/backup
  AzuraCast #2, orphelin « GINETTE KOLINKA », /tmp 50478 ; (4) runs
  21.4-a puis bascule execution ; (5) décision clé API worker ;
  (6) jumeaux AzuraCast 27418 (21.5) ; (7) 21.7 P3, annexe A, P4 ;
  (8) 21.6.
