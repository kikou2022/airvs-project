# CR COURANT — projet AIRVS

> Fichier roulant : remplacé à chaque étape importante (jamais empilé).
> Historique complet : `git log -p -- comptes_rendus/CR_COURANT.md`.
> **Mis à jour : 28/12/2026 — lot « 2026.12.28-A » (monitoring antenne :
> visibilité des onglets de station, bascule d'hôte robuste, volume en
> 1 SSH, overview temps réel) — livré par INSTALLATEUR AUTOCONTENU, en
> attente d'application** · base : lot 2026.12.27-A APPLIQUÉ en local
> (non poussé — origin/main est à a29d150, lot 26-A) · les commits 27-A
> et 28-A partiront ENSEMBLE au push · Rédaction : session agent IA du
> 28/12.

## Dernière étape — Lot 2026.12.28-A : le panneau Monitoring antenne répond aux 4 retours d'exploitation

### 0. Origine (28/12)

Recette du lot 27-A (résilience SSH monitoring) par l'exploitant :
quatre retours, après la reprise manuelle du monitoring du 27/12
(réécriture de `monitoring_assignment.json` : stream12 sur dell,
stream6 sur k53sc) :

1. **« ⚠ Stream arrêté (assignment « stopped ») — réactivez-le via le
   sélecteur d'hôte du panneau monitoring »** (message 27-A, validé)
   pour la station 6 basculée sur .30 : la réactivation par le
   sélecteur est LENTE et sans retour — « pas simple d'identifier ce
   qui se déroule ».
2. **« Échec démarrage sur dell : Timeout SSH (10s) —
   sebastien@192.168.1.30 ne repond pas assez vite (machine chargée ?) »**
   alors que le monitoring FINIT par se lancer : faux échec —
   l'implémentation 27-A n'a pas touché la route de bascule
   (`api_monitoring_switch` reste à 10 s, sans relecture d'état), et
   le rollback redémarrait alors l'ancien service en double.
3. **« Erreur réseau volume : NetworkError when attempting to fetch
   resource »** : la lecture du volume faisait jusqu'à 4 SSH de 10 s
   (détection Master/Speaker/PCM + lecture) = jusqu'à 40 s de réponse
   — le navigateur coupait la requête.
4. **Visibilité des 2 onglets de station** : impossible de savoir
   lequel est actif et lequel affiche ses informations en dessous.

### 1. Contenu livré — 2 commits (1 feat + 1 docs(cr), protocole §4)

| Fichier | Nature |
|---|---|
| `airvs_dashboard_v2/blueprints/player.py` | `PLAYER_BP_VERSION = "2026.12.28-A"` (marqueur de base pour le lot suivant) ; `SSH_SYSTEMCTL_TIMEOUT = 25` : start/stop/restart/switch/relancer_flux passent par le helper `_systemctl_ssh` ; **garde anti-faux-échec** : sur timeout au start, RELECTURE `is-active` — service actif => succès assumé et AUCUN rollback (le piège du 28/12) ; rollback seulement sur échec réel, avec message complet « Échec démarrage sur DELL .30 (sebastien@192.168.1.30) : … » ; **volume ALSA en 1 SEULE commande SSH** (lecture « Master\|45% » et réglage, clamp 0-100 conservé) ; **NOUVELLE route `/api/monitoring/overview`** : état des 2 streams + assignment en un appel (1 SSH `is-active` par stream non stoppé, timeout lecture) ; `_host_label` (DELL .30 / K53SC .37 / Arrêté). Tout le lot 27-A est conservé (journal 30 s, garde stopped, message actionnable) |
| `airvs_dashboard_v2/index.html` | onglets de station : **point d'état temps réel** (vert actif / jaune arrêté / rouge injoignable / gris inconnu) + **badge hôte dans chaque onglet** ; **bandeau « Affiché »** (station + hôte + état) sous les onglets ; **zone de progression de bascule** (barre animée + étapes + chrono) ; **zone de messages** (remplace les alert bloquants) ; cache-buster `pont-player.js?v=3` (le ?v=2 était pris par le 27-A) |
| `airvs_dashboard_v2/static/css/style.css` | `.player-tab-dot` + 4 états ; onglet sélectionné souligné bleu franc (inset 3 px #0d6efd) |
| `airvs_dashboard_v2/static/js/modules/pont-player.js` | `MONITORING_UI_VERSION = "2026.12.28-A"` ; polling **overview toutes les 20 s** (les 2 onglets vivent en continu) ; onglet mémorisé dans l'URL (`#stream6`) et restauré au chargement ; état « stopped » EXPLICITE dans la carte statut (« Monitoring arrêté — choisissez un hôte pour réactiver »), détection par préfixe ; bascule : **pré-annonce des streams qui seront arrêtés** (conflit carte son ALSA) AVANT le confirm, progression étape par étape + chrono PENDANT, résultat en bandeau + **bouton « Réactiver stream12 sur K53SC .37 » en 1 clic** APRÈS ; volume : `fetchAvecTimeout` (AbortController 15 s) + messages explicites (« machine chargée ? réessayez ») — fin des NetworkError nus ; l'option « ⛔ Arrêté (aucun hôte) » et les rafraîchissements décalés du 27-A sont CONSERVÉS |

`utils.py` n'est PAS retouché : le lot 27-A y a déjà mis les timeouts
paramétrables + ConnectTimeout — le 28-A vérifie leur présence
(non-régression testée M2).

### 2. Pourquoi ça marchera (mécanique)

- Le faux échec du 28/12 disparaît : `systemctl start` dans la bascule
  dispose de 25 s (au lieu de 10) ; s'il expire quand même, `is-active`
  tranche — le service démarre réellement => la bascule est un succès
  et l'ancien service n'est PAS relancé en double sur l'hôte libéré.
- La réactivation d'un stream « stopped » (retour n° 1) devient lisible :
  l'onglet de la station montre en continu son état ET son hôte
  (badge + point coloré) ; la carte statut dit « Monitoring arrêté » ;
  la bascule affiche ses étapes et son chrono, et propose la
  réactivation de l'autre station en 1 clic.
- Le bandeau « Affiché » lève l'ambiguïté entre l'onglet sélectionné
  et les infos en dessous (retour n° 4).
- Le NetworkError du volume (retour n° 3) disparaît à la racine : la
  lecture ET le réglage tiennent en 1 SSH de 10 s (réponse < ~11 s au
  lieu de 40 s), et côté navigateur le fetch est borné à 15 s avec un
  message explicite en cas de dépassement.

### 3. Tests hors-ligne — 70/70 PASS (rejoués sur témoin)

`test_lot_20261228a.py` (embarqué dans l'installateur) : M1 marqueurs
de version (JS + PLAYER_BP_VERSION 28-A + ?v=3) · M2 base 27-A
conservée dans utils.py (timeouts paramétrables, ConnectTimeout ×2,
message « machine chargee ») · M3 `_systemctl_ssh` (timeout 25 + garde
is-active ; stop exclu de la garde) · M4 `api_monitoring_switch`
COMPORTEMENTAL : bascule avec start lent => SUCCÈS sans rollback ni
double démarrage ; échec réel => rollback 1 fois sur l'ancien hôte +
assignment intact + message complet · M5 volume : lecture et réglage
en 1 SSH, parse « Master\|45% », clamp 150→100 · M6
`/api/monitoring/overview` : 2 stations actives en 1 appel, stopped
sans SSH, machine injoignable => erreur=ssh · M7 index.html (ids
onglets, bandeau, progression, messages, badges conservés) · M8
style.css · M9 pont-player.js (polling 20 s, hash, stopped explicite
par préfixe, AbortController, réactivation 1 clic, pré-annonce carte
son, fin des alert nus, option ⛔ et délais décalés 27-A conservés) ·
M10 non-régression (routes, assignment.json intact, journal 30 s,
garde stopped, CR).

### 4. Livraison — installateur autocontenu (protocole §5)

- **`installe_lot_20261228A.sh`** : UN fichier contenant les 2 patchs
  git + la recette 70 tests ; `bash installe_lot_20261228A.sh` fait
  tout (contrôle md5 interne, nettoyage d'une session git am
  interrompue le cas échéant, contrôle de base sur PLAYER_BP_VERSION,
  git am des 2 commits — LOCAUX, rien n'est poussé —, recette depuis
  la racine de la repo). Ré-exécutable sans risque (2ᵉ passage : lot
  détecté, recette seule). md5 publié dans le chat.
- Prérequis : lot 2026.12.27-A appliqué (PLAYER_BP_VERSION
  « 2026.12.27-A » détecté — le contrôleur refuse sinon). Annulation
  du lot seul : `git reset --hard HEAD~2` (les 2 commits 27-A restent).

### 5. Déploiement et recette (protocole §1/§2)

1. Worker .17 : NON modifié par ce lot — aucun redémarrage requis.
2. `airvs_dashboard_v2/deploy_dashboard_vers_windows.sh` + relance
   Flask sur .39 (player.py, index.html, pont-player.js?v=3,
   style.css — utils.py est inchangé par le lot mais le déploiement
   le recopie à l'identique).
3. Recette navigateur (Ctrl+Shift+R) : onglets monitoring — chaque
   station montre un point d'état + son hôte ; bandeau « Affiché »
   cohérent avec l'onglet cliqué ; l'URL porte #stream6 après clic,
   conservée au rechargement. Bascule stream6 → DELL .30 : le confirm
   pré-annonce l'arrêt de stream12 ; barre de progression + étapes ;
   à la fin, bandeau + bouton « Réactiver stream12 sur K53SC .37 » → 1
   clic re-bascule. Le slider volume répond en ~1 s (1 SSH) et ne
   produit plus de NetworkError ; en cas de machine chargée, message
   explicite. Sur une station « stopped » : carte statut jaune
   « Monitoring arrêté » + consigne de réactivation.
4. Push unique après recette OK (`git push origin main`) : les 4
   commits locaux (27-A feat+docs et 28-A feat+docs) partent
   ENSEMBLE.

### 6. Points de vigilance

1. `monitoring_assignment.json` n'est PAS modifié par le lot (le
   fichier de prod garde l'état réel écrit le 27/12 à la main) — la
   recette vérifie sa structure intacte.
2. `/api/monitoring/overview` fait 2 SSH `is-active` toutes les 20 s
   (un par stream non stoppé) : négligeable devant le polling existant
   (statut 15 s + flux 10 s), et le stream « stopped » ne déclenche
   AUCUN SSH.
3. La garde is-active s'applique uniquement à start/restart : un STOP
   lent reste un échec retourné tel quel (systemctl finit de toute
   façon sa file — pas de double arrêt possible).
4. Les navigateurs doivent accepter AbortController (Firefox 57+) —
   déjà requis par le reste du dashboard (Bootstrap 5.2+).
5. `categories_radiodj.json` : modification locale non commitée
   (dossier 22/12) — toujours hors périmètre, aucun patch du lot ne
   la touche.

## Contexte antérieur (clos — détail dans `git log`)

- **Lot 2026.12.27-A (résilience SSH monitoring player)** : appliqué
  en local (base du présent lot), NON POUSSÉ — recette exploitation
  en cours → les retours du 28/12 ci-dessus en découlent ; pousse
  avec le présent lot.
- **Lot 2026.12.26-A (ergonomie de la grille)** + lot 2026.12.25-B :
  POUSSÉS (origin/main a29d150) — recette exploitation OK.
- Lot 22/12-A + hotfix 22/12-B (onglet Séquences) : POUSSÉS le 25/12.
- Incident livraison 25-26/12 : clos par la norme installateur
  autocontenu (§5 amendé) — installateurs 25-B, 26-A puis 27-A
  exécutés avec succès.
- 27/12 : reprise manuelle du monitoring par l'exploitant
  (monitoring_assignment.json réécrit — stream12 sur dell, stream6
  sur k53sc ; player relancé).
- Lots 2026.12.10-A/B/C, 2026.12.17-A : clos, poussés. Diagnostic FLAC
  : en attente exploitant. 21.4-a auto-purge : observation active.
  Vigilance clé API worker ~ligne 211 : lot dédié.

## État Phase 21

- 21.1 FAIT · 21.3 FAIT · 21.2 CLOS · **21.4-a OBSERVATION ACTIVE** ;
  lots 11.30, 12.10, 12.17, 22/12, 25-B, 26-A : clos/poussés ; **lot
  27-A appliqué (non poussé) · lot 2026.12.28-A LIVRÉ (installateur)
  — application, déploiement, recette puis push unique des 4 commits
  EN ATTENTE** ; 21.5 mis de côté ; reste 21.6 (~2-3 j) ; 21.7 P3/P4.
- **Prochaines étapes** : (1) `bash installe_lot_20261228A.sh` →
  déploiement §5 → recette → push unique ; (2) diagnostic FLAC → lot D
  éventuel ; (3) promotion nocturne, enquête crons/backup AzuraCast #2,
  orphelin « GINETTE KOLINKA », /tmp 50478 ; (4) runs 21.4-a puis
  bascule execution ; (5) décision clé API worker ; (6) jumeaux
  AzuraCast 27418 (21.5) ; (7) 21.7 P3, annexe A, P4 ; (8) 21.6.
