# CR COURANT — projet AIRVS

> Fichier roulant : remplacé à chaque étape importante (jamais empilé).
> Historique complet : `git log -p -- comptes_rendus/CR_COURANT.md`.
> **Mis à jour** : 17/12/2026 (fin d'après-midi) — **LOT 2026.12.17-A
> LIVRÉ : promotion multi-heures d'une pige en podcast (début/fin en
> heures réelles, concaténation des fichiers horaires) — EN ATTENTE
> D'APPLICATION** · lots 2026.12.10-A/B CLOS (chaîne promotion, poussés
> 10/12 — code `55d4069`, CR `4b6604a`) · lot 2026.12.10-C livré (erreur
> ffmpeg FLAC) TOUJOURS EN ATTENTE D'APPLICATION · **Base git** :
> `db90674` (17/12) = dernier commit poussé sur GitHub · Rédaction :
> session agent IA

## Dernière étape — Promotion multi-heures d'une pige en podcast (lot 2026.12.17-A)

### 1. Le besoin (cadré avec l'exploitant le 17/12)

- Promouvoir en podcast un épisode qui **dépasse une heure pleine, voire
  deux heures pleines**, avec une **durée précisée en amont**. Cas nominal
  donné par l'exploitant : début **20h07**, fin **21h03** — l'objectif est
  d'**éviter les coupures dans les morceaux non terminés à l'heure pleine**.
- Les piges étant des fichiers horaires (Liquidsoap `reopen_when = { 0m }`,
  un fichier par heure, source 96k), un épisode > 1h couvre forcément
  plusieurs fichiers horaires consécutifs : il faut les **assembler**.
- Décisions de cadrage : **192k partout** (statu quo du ré-encodage —
  l'exploitant assume ~84 Mo/h) ; livraison en **série de patchs + CR**
  (protocole du 30/11).

### 2. Conception

- **Saisie** (modal de promotion, onglet Piges) : « Début » en **heure
  réelle** (ex `20:07:00`) ou en offset (≤ `01:00:00`, interprétation
  auto NON destructive — l'ancien handler blur réécrivait le champ) ;
  « Fin » au choix **heure réelle** (défaut, ex `21:03:00`, **passage de
  minuit géré** : 23:30 → 00:15) ou **durée** (`02:00:00` possible).
- **Ligne de couverture en direct** : période, durée, fichiers horaires
  requis, taille estimée @192k (~84 Mo/h), avertissements (fin pas encore
  enregistrée, fichier cliqué hors fenêtre, dépassement du garde-fou).
- **Fenêtre** : de `floor(début)` à `floor(fin − 1 s)` — une fin
  EXACTEMENT à l'heure pleine n'exige pas le fichier suivant ; une fenêtre
  traversant minuit référence le fichier `00h00` (etc.) du **lendemain**
  via une entrée **préfixée par sa date** (`2026-12-18/00h00_…mp3`) —
  liste du lendemain chargée automatiquement à l'ouverture du modal.
- **Assemblage** : le worker **concatène** les fichiers horaires (demuxer
  ffmpeg, fichier liste `/tmp/pige-concat-<tâche>.txt`) **puis** découpe
  (`-ss`/`-t`) et ré-encode en 192k — tout sur le VPS OVH 1, comme avant.
- **Rétro-compatible** : `source_files` absent dans la tâche = un seul
  fichier = comportement d'avant-lot strictement inchangé (mono-fichier
  sans extrait : copie/fallback ré-encodage inchangés ; extraits courts :
  mêmes commandes). La colonne base `source_file` garde le **nom nu du
  premier** fichier couvert ; la liste complète vit dans
  `taches_planifiees.parametres` (aucun changement de schéma DB).

### 3. Contenu du lot (2 commits, conforme au protocole §4)

- **Commit feat** — 6 fichiers :
  - `airvs_dashboard_v2/index.html` : section extrait V2 (Début, mode
    Fin Heure réelle/Durée, ligne de couverture `pp-extract-coverage`).
  - `airvs_dashboard_v2/static/js/modules/piges-podcasts.js` :
    conservation de la liste chargée (+ lendemain), calcul de couverture
    (`_calculerCouverture` : fenêtre, fichiers, offset, taille), validation
    avant soumission, payload `extract.source_files`, polling modal
    35 → **60 min** (2h@192k : concat + scp + 3 uploads retentés).
  - `airvs_dashboard_v2/blueprints/piges.py` : helper
    `_resoudre_source_files` (entrées nom nu ou date-prefixed lendemain,
    dates autorisées = promotion/lendemain, anti-traversal, max 8) ;
    chemins distants transmis à la tâche worker.
  - `airvs_worker/worker_ubuntu.py` : `_pige_extraire_ou_copier` accepte
    une **liste** (str = cas historique) — **pré-vérification d'existence
    par `stat` SSH** (fail fast, message listant les fichiers requis),
    concat demuxer + découpe, **timeout ffmpeg dynamique**
    (`max(180, 90 + durée/8)` — les 180 s fixes ne tenaient pas 2h de
    ré-encodage), helpers `_hms_vers_secondes` / `_lire_seuil_taille_podcast` ;
    `executer_pige_promote_podcast` lit `source_files`, journalise la
    fenêtre multi-heures, **garde-fou taille AVANT scp/upload**.
  - `airvs_dashboard_v2/config.py` + `airvs_worker/worker_ubuntu.py` :
    versions alignées **`2026.12.17-A`**.
  - `airvs_worker/config.json.exemple` : `azuracast2.upload_taille_max_mo`
    (gabarit).
- **Commit docs(cr)** — remplacement du présent CR.
- Tests hors-ligne : `test_lot_20261217a.py` — **49/49 PASS** (A :
  12 vérifications de source/cohérence versions ; B : 24 comportementaux
  worker avec `_pige_ssh` mocké — concat, fail fast, timeouts, refus
  multi-sans-extrait, rétro-compat ; B-bis : 7 backend `_resoudre_source_files`
  — dates, traversal, limites ; C : 23 comportementaux JS sous Node avec
  mock DOM — 20:07→21:03, heure pleine exacte, 1h/2h pleines, minuit
  (23:30→00:15, 23:00→01:30), fichiers manquants, durée max 6h, formats).
  Aucun réseau, aucun ffmpeg, aucune base requis.

### 4. Contrainte serveur à traiter : limite 50 Mo d'AzuraCast #2

- Vigilance déjà consignée au lot 2026.12.10-B : **1h@192k ≈ 84 Mo,
  2h@192k ≈ 168 Mo > limite 50 Mo** (`NGINX_CLIENT_MAX_BODY_SIZE` /
  `PHP_MAX_FILE_SIZE`). **Relever la limite AVANT toute promotion longue**,
  sur le serveur dédié AzuraCast #2 (`web.podcast.2026.airvs.fr`) :
  1. éditer `/var/azuracast/azuracast.env` ;
  2. `NGINX_CLIENT_MAX_BODY_SIZE=512M`, `PHP_MAX_FILE_SIZE=512M`,
     `PHP_MEMORY_LIMIT=512M` (référence : issue AzuraCast #7418) ;
  3. redémarrer les conteneurs (`./docker.sh restart -d` du dossier
     `/var/azuracast/www`).
- Le **garde-fou worker** (`config.json` → `azuracast2.upload_taille_max_mo`,
  défaut **250 Mo**) refuse AVANT le scp/upload avec un message explicite
  si le MP3 dépasse — à garder **cohérent** avec la limite serveur.

### 5. Déploiement et recette (protocole §1/§2)

- Worker ET dashboard cette fois : `git am` des 2 patchs → redémarrage du
  worker (il lit la repo en place) → `deploy_dashboard_vers_windows.sh` +
  redémarrage Flask sur .39. **Relever d'abord la limite AzuraCast #2**
  (§4) si une promotion ≥ ~35 min est prévue en recette.
- Recette (dans l'ordre) :
  1. **Rétro-compat** : promotion classique d'un extrait court
     (ex 10 min sans traversée d'heure) → chaîne identique à avant.
  2. **Cas nominal** : piges du jour, ouvrir « Promouvoir » sur le fichier
     20h00 (ou celui du début d'émission), cocher « Extraire un segment »,
     saisir `20:07:00` → `21:03:00` → la couverture doit afficher
     « Fichiers : 2 (20:00 + 21:00) · ≈ 77 Mo » ; promouvoir → épisode
     d'environ 56 min **sans coupure à 21:00**.
  3. **Une heure pleine** : `21:00:00` → `22:00:00` → « Fichiers : 1
     (21:00) » (fin pile à l'heure pleine = pas de fichier suivant).
  4. **Deux heures pleines** : `20:00:00` → `22:00:00` → « Fichiers : 2,
     ≈ 165 Mo » (nécessite la limite serveur relevée).
  5. **Minuit** : fichier 23h00, `23:30:00` → `00:15:00` → « 23:00 +
     00:00 J+1 » (vérifier l'épisode ~45 min).
  6. **Garde-fou** : extra > seuil config (ex `00:20:00` avec seuil
     abaissé à 5 Mo en test) → refus AVANT scp, message explicite.
- Succès du lot = les 6 scénarios ci-dessus ; en cas d'échec d'un seul :
  `git reset --hard origin/main`, redémarrage worker + re-déploiement
  .39 (protocole §2.5), rapport.

### 6. Points d'attention / limites connues

- **Heure du jour uniquement** : la fenêtre déborde sur la veille →
  refusée avec message (promouvoir depuis le fichier de la veille) ; sur
  le lendemain → OK jusqu'à 8 fichiers (minuit + 7h max, garde 6 h de
  durée max au frontend).
- Le champ Début interprète `≤ 01:00:00` comme un **offset** dans le
  fichier cliqué, au-delà comme une **heure réelle** (même heuristique que
  l'auto-conversion historique — documentée dans l'info-bulle ; la ligne
  de couverture rend l'interprétation visible en direct).
- Le dernier fichier horaire peut être **en cours d'enregistrement**
  (avertissement si la fin est future) : ffmpeg découpe dans ce qui est
  déjà écrit — attendre la fin de l'heure pour un épisode complet.
- Concat + ré-encodage 2h = plusieurs minutes de CPU sur le VPS (timeout
  SSH dynamique `90 s + durée/8`) ; scp et upload ont des timeouts
  dynamiques éprouvés (lots 2026.12.10-A/B).
- `airvs_piges_promotions.extract_start` conserve l'offset **dans la
  concaténation** (sémantique étendue aux multi-fichiers — informer si
  requête SQL manuelle sur cette colonne).

## Étape précédente 1 — Extraction de la vraie erreur ffmpeg, conversion FLAC (lot 2026.12.10-C, livré, EN ATTENTE D'APPLICATION)

- Import & Validation (`import_masse.py`, étape 0) : le journal n'affichait
  que `stderr[-200:]` (tranche arbitraire) qui masquait la cause réelle.
- Fix : helper `_resume_erreur_ffmpeg(stderr)` — lignes avec marqueur
  d'erreur (sans casse, liste élargie), dédupliquées, plafond 5 ; repli
  par la QUEUE (600 derniers caractères) — la tête n'est que la bannière
  ffmpeg. Tests 6/6 source + 11/11 comportemental.
- **Ce lot ne corrige pas la conversion elle-même** : il rend l'erreur
  lisible ; le correctif de fond sera le lot D, guidé par le message révélé
  (candidats : FLAC invalide, permissions/chemin /mnt/stockage_160go,
  encodeur absent, collision de stems). Déploiement worker seul.

## Étape précédente 2 — Chaîne promotion piges durcie (lots 2026.12.10-A + 10-B, clos)

- **10-A** : scp de rapatriement tué après 180 s fixes (tâche 50478) →
  timeout dynamique `max(300, taille/(256 ko/s)+90)`, `ConnectTimeout=15`,
  interception diagnostique de `TimeoutExpired` (octets reçus/attendus) ;
  diagnostic débit livré (`diagnostic_debit_vps.py`, 1306 ko/s mesurés).
- **10-B** : upload AzuraCast #2 tué par arrêt de lecture du serveur
  (constat 10/12 00h24) → retry ×3 (backoff 30/60 s) sur interruption de
  connexion, timeout `(30, T)`, `progress_cb` tracée, polling 22 → 35 min.
- Recette diurne validée ; poussés 10/12 (`55d4069`, CR `4b6604a`).
  Restes en observation : promotion nocturne, enquête crons/backup sur
  AzuraCast #2 (51.79.251.88), épisode orphelin « GINETTE KOLINKA »,
  nettoyage /tmp de la tâche 50478 (worker + VPS).

## État Phase 21

- 21.1 FAIT · 21.3 FAIT · **21.2 CLOS** · **21.4-a OBSERVATION ACTIVE**
  (runs journaliers ; bascule `execution` après 2-3 runs conformes) ·
  **21.7 : P1 CLOSE · P2 VALIDÉE (a→e)** ; op DB genre CLOSE ; **lots
  2026.11.30-A + 30-B CLOS (poussés 01/12, `d046214`)** ; **lots
  2026.12.10-A + 10-B CLOS (chaîne promotion piges — poussés 10/12,
  `55d4069`, CR `4b6604a`)** ; **lot 2026.12.10-C livré, EN ATTENTE
  D'APPLICATION** ; **lot 2026.12.17-A (promotion multi-heures) LIVRÉ,
  EN ATTENTE D'APPLICATION** ; P3 ensuite ; reste 21.6 (~2-3 j) ; **21.5
  mis de côté** (jumeaux AzuraCast + fusion genres à cadrer). GF3
  (indexes) + comptage `IN_AZURACAST` = op DB sur .30/.39 ; GF5 partiel.
- **Prochaines étapes** : (1) appliquer et recetter le lot 2026.12.17-A
  (commencer par relever la limite AzuraCast #2, §4) ; (2) appliquer et
  recetter le lot 2026.12.10-C, relancer l'Import & Validation sur les
  FLAC en cause, relever le message ffmpeg révélé → lot D ; (3)
  observation d'une promotion nocturne + enquête crons/backup AzuraCast
  #2, vérif de l'épisode orphelin « GINETTE KOLINKA » et nettoyage /tmp
  50478 (worker + VPS) ; (4) jumeaux AzuraCast 27418 (volet 21.5) ;
  (5) runs journaliers 21.4-a puis bascule execution ; (6) **21.7 P3**
  (onglet « Fichier » du modal — le fix `s.path` est déjà en place),
  annexe A, P4 ; (7) 21.6. 21.5 : hors lot courant.
