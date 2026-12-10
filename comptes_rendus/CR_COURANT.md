# CR COURANT — projet AIRVS

> Fichier roulant : remplacé à chaque étape importante (jamais empilé).
> Historique complet : `git log -p -- comptes_rendus/CR_COURANT.md`.
> **Mis à jour** : 10/12/2026 — **LOTS 2026.12.10-A + 2026.12.10-B APPLIQUÉS,
> TESTÉS ET POUSSÉS : fix timeout scp (A) puis fix retry upload AzuraCast #2
> (B) — chaîne promotion piges. Recette diurne validée par l'exploitant, tests
> hors-ligne 16/16 + 7/7 rejoués sur la repo de prod, push unique le 10/12
> (`73eb7db..55d4069`) — observation nocturne en cours** ·
> **Base git** : `55d4069` = dernier commit poussé sur GitHub au 10/12 ·
> Rédaction : session agent IA

## Dernière étape — Fix de l'upload AzuraCast #2 (lot 2026.12.10-B)

### 1. Le bug constaté

- Après application du lot 2026.12.10-A (le scp passe désormais), la
  promotion « 9 DÉCEMBRE 2026 - GINETTE KOLINKA » échoue le 10/12 à
  00:24:05 avec : `('Connection aborted.', TimeoutError('The write
  operation timed out'))` — étape 4/7, upload du MP3 vers AzuraCast #2.

### 2. Diagnostic

- **Localisation** : l'upload vise `web.podcast.2026.airvs.fr`
  (51.79.251.88) — hôte **distinct** du VPS OVH 1 (54.37.38.117, piges)
  et du worker (.17). L'étape 3 (création d'épisode, petit JSON) avait
  réussi juste avant : le serveur était joignable et l'API fonctionnelle.
- **Sémantique de l'erreur établie expérimentalement** (2 bancs de test
  locaux : serveur muet vs serveur lent-lecteur) : un serveur **lent mais
  qui lit régulièrement ne produit PAS** cette erreur ; elle signifie que
  l'écriture TLS est restée bloquée **tout le timeout** (300+ s) — le
  serveur (ou le chemin réseau) a **cessé de lire le corps** de la
  requête. Le libellé « The write operation timed out » provient de la
  couche SSL (HTTPS), pas d'une spécificité de version.
- **État au moment du contrôle** : AzuraCast #2 répond vite et sain
  (HTTP 302 en 0,17 s ; `/api/status` 200 en 0,9 s). L'incident était
  donc **transitoire ou ponctuel à cette heure**.
- **Hypothèse principale (à confirmer côté serveur, non prouvée)** :
  échec à 00h24, juste après minuit — fenêtre typique des tâches
  nocturnes AzuraCast (backup, analytique) qui peuvent saturer PHP-FPM
  et empêcher la lecture du corps d'upload ; coupure réseau transitoire
  possible aussi.
- **La .39 est définitivement écartée** : elle n'est dans aucun chemin de
  transfert (scp = VPS OVH 1 → worker ; upload = worker → 51.79.251.88 ;
  base = .30), et elle est de toute façon isolée du web (pas de Windows
  Update ; l'hypothèse « saturation par les mises à jour Windows » du
  diagnostic 10-A est retirée). La dégradation à 159 ko/s constatée sur
  la tâche 50478 reste inexpliquée (piste non creusée : VPS occupé par
  ses propres encodages horaires au même moment).
- Résidu de l'incident : l'épisode « GINETTE KOLINKA » a été créé sur
  AzuraCast #2 **sans média** — à supprimer ou re-promouvoir.

### 3. Contenu du lot (2 commits, conforme au protocole)

- **Commit fix** — `azuracast_api.py` : `upload_podcast_episode_media()`
  retente l'upload jusqu'à 3 fois (backoff 30 s puis 60 s) quand la
  connexion est interrompue/le serveur cesse de lire ; timeout
  `(30, T)` (hôte injoignable détecté en 30 s au lieu de brûler T s par
  essai) ; nouveaux paramètres `tentatives_max` et `progress_cb` ;
  l'erreur finale détaille chaque tentative (type, durée, nature :
  « corps entièrement envoyé sans réponse » vs « serveur a cessé de lire
  en cours d'envoi ») avec les actions serveur à mener. **Les réponses
  HTTP — même en erreur — ne sont jamais retentées** (un refus type
  limite 50 Mo ne se corrige pas en réessayant). `worker_ubuntu.py` :
  `progress_cb` branché sur le journal de la tâche (chaque tentative
  d'upload y est tracée). `piges-podcasts.js` : polling du statut étendu
  de ~22 à ~35 min (la chaîne ffmpeg + scp + 3 uploads peut dépasser
  22 min).
- **Commit docs(cr)** — remplacement du présent CR.
- Tests hors-ligne : `test_lot_20261210b.py` — 7/7 PASS (contrôles de
  source + tests comportementaux : retry puis succès au 3e essai, échec
  total avec détails, aucune retentée sur erreur HTTP, tuple de timeout,
  progress_cb défaillant sans impact). Aucun réseau requis.

### 4. Déploiement et recette

- Prérequis : lot 2026.12.10-A appliqué (c'est le cas). Puis `git am`
  des patchs B, redémarrage du worker, déploiement dashboard Windows-39
  + redémarrage Flask.
- Recette : re-promouvoir la pige « GINETTE KOLINKA » (ou une pige
  horaire complète). Dans le journal worker : les lignes « Upload
  interrompu — tentative N/3 » n'apparaissent que si un blocage survient
  (avec reprise automatique) ; succès = « ✓ Publié » dans le modal.
- Si échec persiste après 3 tentatives : le message final liste chaque
  tentative — contrôler alors l'hôte AzuraCast #2 (51.79.251.88) :
  `docker ps` (conteneurs), `df -h` (disque), planification des crons/
  backups nocturnes AzuraCast, logs nginx/PHP-FPM vers 00h00-00h30.
- **Point de vigilance taille** : une pige horaire ré-encodée à 192k
  (~84 Mo) dépasse la limite d'upload par défaut d'AzuraCast (50 Mo,
  NGINX_CLIENT_MAX_BODY_SIZE/PHP_MAX_FILE_SIZE) — si la recette promeut
  une pige entière d'1 h, augmenter ces valeurs dans `azuracast.env`
  côté AzuraCast #2 et redémarrer les conteneurs (le worker produit déjà
  un message dédié dans ce cas précis).
- **Résultat (10/12 au soir)** : promotion de contrôle en journée réussie
  par l'exploitant avant application du lot B (cohérent avec la piste
  nocturne) ; tests hors-ligne rejoués sur la repo de production :
  lot A v2 **16/16**, lot B **7/7** ; push unique `73eb7db..55d4069`.
  Reste en observation : une promotion en fenêtre nocturne (00h00-01h00)
  — les lignes « tentative N/3 » n doivent y apparaître qu'en cas de
  vrai blocage, avec reprise autonome ; sinon rien de visible.

## Étape précédente 1 — Fix du timeout scp dans la promotion des piges (lot 2026.12.10-A, clos)

- Bug : scp de rapatriement tué après 180 s fixes (tâche 50478, 85,7 %
  reçus au timeout) → corrigé par timeout dynamique
  `max(300, taille/(256 ko/s)+90)`, `ConnectTimeout=15`, interception
  diagnostique de `TimeoutExpired` (octets reçus/attendus), timeout
  upload aligné, polling modal 5 → 22 min.
- Diagnostic débit livré : `diagnostic_debit_vps.py` — débit mesuré
  1306 ko/s (10,2 Mbit/s) VPS OVH 1 → worker, très au-dessus du
  plancher ; l'échec initial était un état transitoire (159 ko/s
  effectifs au moment de la tâche 50478).

## État Phase 21

- 21.1 FAIT · 21.3 FAIT · **21.2 CLOS** · **21.4-a OBSERVATION ACTIVE**
  (runs journaliers ; bascule `execution` après 2-3 runs conformes) ·
  **21.7 : P1 CLOSE · P2 VALIDÉE (a→e)** ; op DB genre CLOSE ; **lots
  2026.11.30-A + 30-B CLOS (poussés 01/12, `d046214`)** ; **lots
  2026.12.10-A + 10-B CLOS (chaîne promotion piges : scp puis upload
  AzuraCast #2 — poussés 10/12, `55d4069`)** ; P3 ensuite ; reste
  21.6 (~2-3 j) ; **21.5 mis de côté** (jumeaux AzuraCast + fusion
  genres à cadrer). GF3 (indexes) + comptage `IN_AZURACAST` = op DB sur
  .30/.39 ; GF5 partiel.
- **Prochaines étapes** : (1) observation d'une promotion nocturne +
  enquête crons/backup sur AzuraCast #2 (51.79.251.88), vérif de
  l'épisode orphelin « GINETTE KOLINKA » (doublon possible) et
  nettoyage /tmp 50478 (worker + VPS) ; (2) jumeaux AzuraCast 27418
  (volet 21.5) ; (3) runs journaliers 21.4-a puis bascule execution ;
  (4) **21.7 P3** (onglet « Fichier » du modal — le fix `s.path` est
  déjà en place), annexe A, P4 ; (5) 21.6. 21.5 : hors lot courant.
