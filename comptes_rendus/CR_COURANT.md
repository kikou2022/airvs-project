# CR COURANT — projet AIRVS

> Fichier roulant : remplacé à chaque étape importante (jamais empilé).
> Historique complet : `git log -p -- comptes_rendus/CR_COURANT.md`.
> **Mis à jour** : 19/12/2026 (matin) — **DEUX lots « 2026.12.17-A » en parallèle
> (collision de désignation — distingués ci-dessous : « 17-A OBS » et
> « 17-A PROMO »)** : 17-A OBS (observabilité player K53SC, cette session)
> **CLOS côté déploiement ET recette** — fix + docs commités à la repo,
> v2 DÉPLOYÉE sur .37, recette journal PASSÉE (19/12 10:00) et recette
> dashboard .39 REÇUE (19/12 10:09, « En lecture ») — push après recette
> PROMO · 17-A PROMO (promotion multi-heures, AUTRE session EN COURS, non
> bouclée) appliqué localement (bac1d62 + 682fe7a + dcc0dba), recette +
> push en attente · **évolution UI monitoring ENREGISTRÉE (onglet actif
> Station 6/7 non identifiable — cf. 17-A OBS §4, à cadrer après clôture
> PROMO)** · lot 2026.12.10-C CLOS, POUSSÉ (02e2410 + c91fe53) —
> diagnostic FLAC (ls/file) en attente · **Base git** : `db90674` (17/12) =
> dernier commit poussé sur GitHub au 19/12 · Rédaction : session agent IA
> — CR **fusionné à la main le 19/12** (le patch docs a buté sur un CR déjà
> remplacé par le lot PROMO — conflit de contexte), résolu par remplacement
> manuel + `git am --continue`, puis **amendé le 19/12** (état
> post-déploiement, puis recette .39 + évolution UI).

## Dernière étape — Observabilité du player K53SC (lot 2026.12.17-A OBS)

### 1. L'incident constaté (2026-12-17)

- `airvs-monitor-stream6.service` (K53S, .37, Ubuntu 24.04) en boucle de
  redémarrage toutes les ~11 s : journal répétant `[CONFIG] Flux actif` →
  `Lecture du flux en cours` → `Fin du flux.` → exit 0, NRestarts
  croissant ; monitoring dashboard (.39) affichant « Inaccessible /
  Stream arrêté ».
- Diagnostic établi à la main sur .37 : réseau OK (HTTP 200, ~23 ko/s en
  continu depuis le VPS) ; un **mpv fantôme (PID 473921)** tenait
  `/dev/snd/pcmC0D0p` (`[ao/alsa] Playback open error: Device or
  resource busy`). Deux défauts du player masquaient tout :
  `--really-quiet` étouffait les erreurs mpv dans journald, et exit 0 sur
  panne rendait l'échec indiscernable d'une fin de flux légitime (relancé
  en boucle par `Restart=always`/`RestartSec=10`).
- Remédiation immédiate faite le 17/12 à 11:26 (kill du fantôme +
  restart) : détection des titres et mises à jour RadioDJ revenues. Elle
  était perdue depuis le boot 06:17 (socket IPC non créé dans les 15 s
  d'attente → détection désactivée, puis mort silencieuse).

### 2. Le fix v2 (commits fix + docs appliqués à la repo le 19/12)

- (1) `--really-quiet` remplacé par `--quiet` : erreurs mpv visibles dans
  journald, SANS la ligne d'état `A: ...` — la v1 du fix (sans option),
  déployée sur .37 le 17/12 vers 13 h, floode le journal à ~10 lignes/s
  (constat 14:19), d'où la v2 ; (2) code retour mpv logué : panne →
  `[ERREUR] ... (code N)` + **exit 1** (unit failed côté systemd), fin
  légitime → « Fin du flux. » + exit 0 ; (3) garde anti-fantôme au
  démarrage (`fuser -s /dev/snd/pcmC0D0p` : occupé → `[ERREUR]
  Périphérique audio déjà occupé ... probable mpv fantôme` + exit 1) ;
  (4) attente du socket IPC 15 → **30 s**.
- Tests hors-ligne : `test_lot_20261217.py` — **12/12 PASS** (aucun mpv,
  réseau, DB ni ALSA requis).

### 3. État au 19/12 — déploiement v2 FAIT, recette COMPLÈTE, reste le push

- Repo (pige) : les 2 commits du lot créés localement — fix
  (`1055b6a`, md5 repo vérifié `a704d5b8109cfc8cf86e0546807fdf9c`) et
  docs(cr) du présent CR (patch 0002 en échec de contexte car le CR avait
  été remplacé entre-temps par le lot PROMO — CR fusionné à la main puis
  `git am --continue` ; amendé ensuite : état post-déploiement, puis
  recette .39 + évolution UI §4).
- **.37 : v2 DÉPLOYÉE le 19/12 à ~10:00** — scp OK, copie vers
  `/opt/airvs_player/airvs_player.py` (md5 vérifié
  `a704d5b8109cfc8cf86e0546807fdf9c`), restart OK.
- **Recette journal PASSÉE** : dès 10:00:32 (PID player 323192, mpv
  323287) — `[CONFIG] Flux actif : AIRVS Station 6`, `AO: [alsa]
  44100Hz stereo 2ch`, `Lecture du flux en cours (Mode Résilient +
  Historique)...`, titres détectés et poussés à RadioDJ (`Titre :
  Catherine Sauvage - L'homme` à 10:00:34, `Mes souliers sont rouges -
  Garçon sur le bateau` à 10:02:16, `-> [RADIODJ]`), **aucune ligne
  `[ERREUR]` et aucune ligne d'état `A: ...` depuis le restart** (le flood
  v1 s'arrête pile au restart) — preuve v2 en service. Les 2 lignes
  `File tags:` / `icy-title:` par changement de titre sont normales avec
  `--quiet` (info utile, pas du flood). L'historique du flood v1 (PID
  1651, jusqu'à 10:00:31) vieillira seul — `sudo journalctl
  --vacuum-time=3d` en option.
- **Recette dashboard .39 REÇUE le 19/12 à 10:09** (copie d'écran
  exploitant : « Monitoring antenne (Player) » en lecture — Pierre
  Bachelet - San Francisco, volume 79 %, journal player visible, 9 min
  après le déploiement v2). **La recette 17-A OBS est donc COMPLÈTE
  (journal .37 + dashboard .39) — seul le push reste, après recette
  PROMO.** L'onglet actif (Station 6 / Station 7) n'est pas identifiable
  avec certitude sur la copie — cf. §4.
- Note d'exploitation : les commandes `sudo cp` / `systemctl restart` ont
  d'abord été lancées SUR LA PIGE (no-op sans aucun dégât — unit inconnue
  et sudo refusé) puis refaites correctement dans une session ssh sur
  .37 — **toujours lire la machine dans l'invite avant un sudo**.
- Vigilance : `KillMode` du service à laisser au défaut (control-group,
  pour que les enfants mpv meurent avec l'unit — `systemctl cat
  airvs-monitor-stream6.service`) ; nom réel du service =
  `airvs-monitor-stream6.service` (écart vs README k53sc) ; origine du
  fantôme PID 473921 inexpliquée (probables essais manuels). Recette
  optionnelle de la garde : occuper la sortie (mpv manuel) puis restart →
  attendu `[ERREUR] Périphérique audio déjà occupé` + unit failed ;
  `pkill mpv` puis restart → service OK.

### 4. Évolution UI demandée par l'exploitant (enregistrée le 19/12, à cadrer)

- Constat à l'appui de la recette .39 : sur « Monitoring antenne
  (Player) », les onglets Station 6 / Station 7 se ressemblent et
  **l'onglet actif n'est pas identifiable d'un coup d'œil** — les deux
  monitorings sont confondables (vérifié sur la copie d'écran de recette
  elle-même).
- Piste à cadrer en lot dédié : **couleur d'accent par station** — onglet
  actif rempli/coloré (inactifs en contour gris), badge « Station 6 —
  K53SC (.37) » dans l'en-tête du panneau, liseré coloré du panneau
  actif ; en option, préfixe station dans l'en-tête du journal player et
  titre d'onglet navigateur.
- **Timing : APRÈS clôture de la session PROMO** (index.html et modules
  dashboard en cours d'évolution par l'autre session — risque de conflit
  sur les mêmes fichiers).

## Étape en cours (AUTRE SESSION, non bouclée) — Promotion multi-heures d'une pige en podcast (lot 2026.12.17-A PROMO)

> Section de l'autre session, conservée et réalignée sur l'état git réel
> au 19/12 : **APPLIQUÉ localement (bac1d62 + 682fe7a + dcc0dba
> « retouches UI modal »), NON poussé — recette 6 scénarios et push EN
> ATTENTE** ; session de l'autre agent en cours.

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
  auto NON destructive) ; « Fin » au choix **heure réelle** (défaut, ex
  `21:03:00`, **passage de minuit géré** : 23:30 → 00:15) ou **durée**
  (`02:00:00` possible).
- **Ligne de couverture en direct** : période, durée, fichiers horaires
  requis, taille estimée @192k (~84 Mo/h), avertissements (fin pas
  encore enregistrée, fichier cliqué hors fenêtre, dépassement garde-fou).
- **Fenêtre** : de `floor(début)` à `floor(fin − 1 s)` — une fin
  EXACTEMENT à l'heure pleine n'exige pas le fichier suivant ; une
  fenêtre traversant minuit référence le fichier `00h00` du **lendemain**
  via une entrée **préfixée par sa date** — liste du lendemain chargée
  automatiquement à l'ouverture du modal.
- **Assemblage** : le worker **concatène** les fichiers horaires (demuxer
  ffmpeg, fichier liste `/tmp/pige-concat-<tâche>.txt`) **puis** découpe
  (`-ss`/`-t`) et ré-encode en 192k — tout sur le VPS OVH 1, comme avant.
- **Rétro-compatible** : `source_files` absent = un seul fichier =
  comportement d'avant-lot strictement inchangé. La colonne base
  `source_file` garde le **nom nu du premier** fichier couvert ; la liste
  complète vit dans `taches_planifiees.parametres` (schéma DB inchangé).

### 3. Contenu du lot

- **Commit feat** — 6 fichiers : `index.html` (section extrait V2),
  `piges-podcasts.js` (couverture, validation, payload
  `extract.source_files`, polling modal 35 → 60 min), `piges.py`
  (helper `_resoudre_source_files` : dates autorisées, anti-traversal,
  max 8), `worker_ubuntu.py` (liste + pré-vérification `stat` SSH fail
  fast, concat demuxer + découpe, **timeout ffmpeg dynamique**
  `max(180, 90 + durée/8)`, garde-fou taille AVANT scp/upload),
  `config.py` + `worker_ubuntu.py` (versions **`2026.12.17-A``),
  `config.json.exemple` (`azuracast2.upload_taille_max_mo`).
- **Commit docs(cr)** — remplacement du CR. **+ 1 commit venu après**
  (autre session, non bouclée) : `dcc0dba` retouches UI modal promotion
  (plage, sources).
- Tests hors-ligne : `test_lot_20261217a.py` — **49/49 PASS** (A : 12
  source/cohérence ; B : 24 worker, `_pige_ssh` mocké ; B-bis : 7
  backend `_resoudre_source_files` ; C : 23 JS sous Node avec mock DOM).
  Aucun réseau, ffmpeg ni base requis.

### 4. Contrainte serveur à traiter : limite 50 Mo d'AzuraCast #2

- 1h@192k ≈ 84 Mo, 2h@192k ≈ 168 Mo > limite 50 Mo
  (`NGINX_CLIENT_MAX_BODY_SIZE` / `PHP_MAX_FILE_SIZE`). **Relever la
  limite AVANT toute promotion longue** sur AzuraCast #2
  (`web.podcast.2026.airvs.fr`) : éditer `/var/azuracast/azuracast.env`
  → `NGINX_CLIENT_MAX_BODY_SIZE=512M`, `PHP_MAX_FILE_SIZE=512M`,
  `PHP_MEMORY_LIMIT=512M` (réf. issue AzuraCast #7418) → redémarrer les
  conteneurs (`./docker.sh restart -d` depuis `/var/azuracast/www`).
- Garde-fou worker (`azuracast2.upload_taille_max_mo`, défaut **250 Mo**)
  refuse AVANT scp/upload si dépassement — à garder **cohérent** avec la
  limite serveur.

### 5. Déploiement et recette (protocole §1/§2)

- Déjà appliqué localement (cf. en-tête de section) ; déploiements
  restants : redémarrage du worker (lit la repo en place) +
  `deploy_dashboard_vers_windows.sh` + redémarrage Flask sur .39.
  **Relever d'abord la limite AzuraCast #2 (§4)** si une promotion
  ≥ ~35 min est prévue en recette.
- Recette (dans l'ordre) : (1) **rétro-compat** : extrait court sans
  traversée d'heure → chaîne identique à avant ; (2) **cas nominal**
  20h07 → 21h03 → couverture « Fichiers : 2 (20:00 + 21:00) · ≈ 77 Mo »
  → épisode ~56 min **sans coupure à 21:00** ; (3) **une heure pleine**
  21:00 → 22:00 → « Fichiers : 1 (21:00) » ; (4) **deux heures pleines**
  20:00 → 22:00 → « Fichiers : 2, ≈ 165 Mo » (limite serveur requise) ;
  (5) **minuit** : fichier 23h00, 23:30 → 00:15 → « 23:00 + 00:00 J+1 »
  (épisode ~45 min) ; (6) **garde-fou** : extra > seuil abaissé en test →
  refus AVANT scp, message explicite.
- Succès = les 6 scénarios ; échec d'un seul → `git reset --hard
  origin/main`, redémarrage worker + re-déploiement .39 (protocole
  §2.5), rapport.

### 6. Points d'attention / limites connues

- Heure du jour uniquement : débordement sur la veille → refusé avec
  message ; sur le lendemain → OK jusqu'à 8 fichiers (minuit + 7h ;
  garde 6 h de durée max au frontend).
- Champ Début : `≤ 01:00:00` = offset dans le fichier cliqué, au-delà =
  heure réelle (info-bulle + ligne de couverture en direct).
- Le dernier fichier horaire peut être en cours d'enregistrement :
  ffmpeg découpe dans ce qui est déjà écrit — attendre la fin de l'heure
  pour un épisode complet.
- Concat + ré-encodage 2h = plusieurs minutes de CPU VPS (timeout SSH
  dynamique `90 s + durée/8`) ; scp et uploads ont des timeouts
  dynamiques éprouvés (lots 2026.12.10-A/B).
- `airvs_piges_promotions.extract_start` conserve l'offset **dans la
  concaténation** (sémantique étendue multi-fichiers — informer si
  requête SQL manuelle).

### Clôture — recette complète 6/6 (20/12/2026) — lot 2026.12.17-A clos

- **Recette 6/6 conforme** : a→e PASS le 17/12 (voir ci-dessus) ; **f.
  garde-fou taille PASS le 19/12** — clé `azuracast2.upload_taille_max_mo`
  = 5 créée temporairement dans `airvs_worker/config.json` (relu à chaque
  promotion, sans redémarrage worker), promotion d'un extrait ≈ 19 Mo →
  **refus AVANT scp**, message exact attendu reçu : « MP3 produit (19 Mo)
  au-dessus du seuil autorisé (5 Mo — config.json
  azuracast2.upload_taille_max_mo). Réduire la durée de l'extrait, ou
  relever le seuil ET la limite d'upload AzuraCast #2
  (NGINX_CLIENT_MAX_BODY_SIZE / PHP_MAX_FILE_SIZE dans azuracast.env —
  procédure CR lot 2026.12.17-A). MP3 conservé pour inspection :
  /tmp/podcast-promote-53220.mp3 » ; aucun épisode créé sur AzuraCast #2,
  rien de rapatrié sur la pige.
- **Incidents de soumission du 19/12 (élucidés, sans impact)** : 1er essai
  — « Envoi de la demande de promotion... » sans réponse visible, puis la
  tâche « test supérieur à 5 Mo » apparue tardivement dans la liste
  (créée 14:26:18, restée « en cours » : le POST a abouti après coup) ;
  2e essai — bouton « promouvoir en podcast » figé, simple conséquence du
  1er (bouton désactivé à l'envoi, réarmé uniquement sur réponse d'erreur ;
  remède Ctrl+F5) ; 3e essai — scénario f PASS (message ci-dessus).
- **Nettoyage effectué le 20/12/2026** : purge des erreurs du dashboard (tâche
  orpheline « test supérieur à 5 Mo » comprise), suppression du MP3
  conservé (/tmp/podcast-promote-53220.mp3, VPS OVH 1), retrait de la clé
  de test du config.json (retour à l'état d'origine : clé optionnelle,
  défaut 250 Mo si absente), JSON revalidé.
- **Faiblesses relevées (non bloquantes, hors périmètre de ce lot)** :
  cache-buster `piges-podcasts.js?v=1` non incrémenté par le lot B
  (remède recette Ctrl+Shift+R ; durcissement possible : incrément du
  ?v= et contrôle dans deploy_dashboard_vers_windows.sh — en attente de
  décision) ; handler JS du modal sans timeout, bouton réarmé uniquement
  sur réponse d'erreur (durcissement possible en lot UI futur) ;
  évolution UI « Station 6/7 non identifiable » relevée en recette et
  reportée à la section OBS du présent CR.
- **Lot 2026.12.17-A clos** — prêt au push avec le lot 2026.12.17-B
  (push unique exploitant, ~6 commits).

## Étape précédente 1 — Extraction erreur ffmpeg FLAC (lot 2026.12.10-C, CLOS, POUSSÉ)

- Fix appliqué, fonctionnel et **poussé le 17/12** (`02e2410` fix +
  `c91fe53` docs, constatés sur origin/main ; suivi de `db90674`, fix
  dashboard d'une autre session).
- Le journal de l'Import & Validation montre désormais les lignes de
  cause complètes. Message révélé pour les **6/6 FLAC** : `Cannot
  determine format of input stream 0:0 after EOF` → fichiers
  vides/tronqués/non-FLAC probable (cause commune amont), le code du
  worker est hors de cause ; `flac_delete_source` n'efface qu'en cas de
  succès → sources intactes. **Diagnostic `ls -l` + `file` EN ATTENTE** de
  l'exploitant → décidera du lot D (micro-garde taille < 64 ko + taille
  dans le journal) ou d'aucun code (fichiers amont à remplacer).

## Étape précédente 2 — Fix de l'upload AzuraCast #2 (lot 2026.12.10-B, clos)

- Bug : promotion « GINETTE KOLINKA » du 10/12 00:24:05 tuée par
  `('Connection aborted.', TimeoutError('The write operation timed out'))`
  — étape 4/7, upload multipart vers AzuraCast #2
  (`web.podcast.2026.airvs.fr`, 51.79.251.88).
- Fix : retry x3 (backoff 30/60 s), timeout `(30, T)`, `progress_cb`
  tracé, polling modal 22 → 35 min. Poussé 10/12 (`55d4069`, CR
  `4b6604a`). Reste en observation : promotion nocturne, enquête
  crons/backup AzuraCast #2, épisode orphelin « GINETTE KOLINKA », /tmp
  50478 (worker + VPS), limite 50 Mo → traitée au 17-A PROMO §4.

## Étape précédente 3 — Fix du timeout scp dans la promotion des piges (lot 2026.12.10-A, clos)

- scp de rapatriement tué après 180 s fixes → timeout dynamique
  `max(300, taille/(256 ko/s)+90)`, `ConnectTimeout=15`, interception
  diagnostique de `TimeoutExpired`, polling modal 5 → 22 min. Poussé
  10/12. Diagnostic débit livré (`diagnostic_debit_vps.py`, 1306 ko/s
  mesurés).

## État Phase 21

- 21.1 FAIT · 21.3 FAIT · **21.2 CLOS** · **21.4-a OBSERVATION ACTIVE**
  (runs journaliers ; bascule `execution` après 2-3 runs conformes) ·
  **21.7 : P1 CLOSE · P2 VALIDÉE (a→e)** ; op DB genre CLOSE ; **lots
  2026.11.30-A + 30-B CLOS (poussés 01/12, `d046214`)** ; **lots
  2026.12.10-A + 10-B CLOS (poussés 10/12, `55d4069` + `4b6604a`)** ;
  **lot 2026.12.10-C CLOS (poussé 17/12, `02e2410` + `c91fe53`) —
  diagnostic FLAC en attente** ; **lot 2026.12.17-A OBS (cette session) :
  CLOS côté déploiement ET RECETTE — 2 commits à la repo, v2 déployée sur
  .37, recette journal (19/12 10:00) + dashboard .39 (10:09) PASSÉES —
  push après recette PROMO ; évolution UI monitoring enregistrée (§4)** ;
  **lot 2026.12.17-A PROMO (autre session, non bouclée) : APPLIQUÉ
  localement (bac1d62 + 682fe7a + dcc0dba) — recette + push en attente** ;
  P3 ensuite ; reste 21.6 (~2-3 j) ; **21.5 mis de côté** (jumeaux
  AzuraCast + fusion genres à cadrer). GF3 (indexes) + comptage
  `IN_AZURACAST` = op DB sur .30/.39 ; GF5 partiel.
- **Prochaines étapes** : (1) recetter le 17-A PROMO (6 scénarios §5 —
  relever d'abord la limite AzuraCast #2, §4) et boucler l'autre
  session ; (2) **push unique** des 5 commits locaux dès que les recettes
  sont OK ; (3) `ls -l` + `file` sur les 6 FLAC en cause → lot D
  éventuel ; (4) **évolution UI monitoring** (onglet actif distinct par
  station — cf. 17-A OBS §4) : cadrage en lot dédié APRÈS clôture PROMO ;
  (5) observation d'une promotion nocturne + enquête crons/backup
  AzuraCast #2, vérif épisode orphelin « GINETTE KOLINKA », nettoyage
  /tmp 50478 (worker + VPS) ; (6) jumeaux AzuraCast 27418 (21.5) ;
  (7) runs journaliers 21.4-a puis bascule execution ; (8) **21.7 P3**
  (onglet « Fichier » du modal), annexe A, P4 ; (9) 21.6.
