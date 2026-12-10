# CR COURANT — projet AIRVS

> Fichier roulant : remplacé à chaque étape importante (jamais empilé).
> Historique complet : `git log -p -- comptes_rendus/CR_COURANT.md`.
> **Mis à jour** : 10/12/2026 (soir) — **LOTS 2026.12.10-A + 10-B CLOS
> (chaîne promotion piges, poussés 10/12 — code `55d4069`, CR `4b6604a`) ·
> LOT 2026.12.10-C LIVRÉ : extraction de la vraie erreur ffmpeg dans la
> conversion FLAC (Import & Validation) — EN ATTENTE D'APPLICATION** ·
> **Base git** : `4b6604a` = dernier commit poussé sur GitHub au 10/12
> (soir) · Rédaction : session agent IA

## Dernière étape — Extraction de la vraie erreur ffmpeg, conversion FLAC (lot 2026.12.10-C)

### 1. Le bug constaté

- Problème de conversion FLAC -> MP3 dans **Import & Validation**
  (`import_masse.py`, étape 0 « CONVERSION FLAC -> MP3 ») : quand ffmpeg
  échoue, le journal n'affiche que `ERREUR ffmpeg : <stderr[-200:]>` —
  une tranche arbitraire (statistiques de progression coupées en plein
  milieu de ligne) qui **masque la cause réelle**. Diagnostic impossible
  tant que le message n'est pas lisible : c'est l'objet de ce lot.

### 2. Diagnostic

- Code de conversion relu (import_masse.py, boucle d'étape 0) : commande
  ffmpeg correcte (`-nostdin -y -vn -map 0:a -codec:a libmp3lame
  -b:a {bitrate}k`, `text=True`, timeout 300 s) — l'échec est donc
  environnemental ou fichier (FLAC invalide, montage réseau, permissions,
  encodeur) et **invisible** à cause du découpage de la stderr.
- Fix proposé par un autre agent, évaluée puis corrigée sur 3 points :
  (1) repli par la **tête** (`[:500]` = bannière ffmpeg, inutilisable) →
  repli par la **queue** ; (2) marqueurs trop étroits et sensibles à la
  casse (pas de `permission denied`, `conversion failed`, `unknown
  encoder`, `killed`) → liste élargie, comparaison sans casse ;
  (3) aucune déduplication (une ligne répétée remplissait seule les 5
  places).
- Défauts de même classe repérés, NON traités dans ce lot (périmètre) :
  `_run_mp3gain` l.616 `(stderr or stdout)[:200]` (repli par la tête,
  encore) ; collision potentielle de stems en import récursif (deux FLAC
  de même nom dans des sous-dossiers → même chemin MP3 temporaire,
  écrasement) — à reprendre si le journal le révèle.
- **Ce lot ne corrige PAS la conversion elle-même** (volontaire) : il
  rend l'erreur lisible et actionnable ; le correctif de fond sera le lot
  suivant, guidé par le message révélé.

### 3. Contenu du lot (2 commits, conforme au protocole)

- **Commit fix** — `import_masse.py` : helper module
  `_resume_erreur_ffmpeg(stderr)` : lignes portant un marqueur d'erreur
  (comparaison sans casse), dédupliquées en conservant l'ordre, plafonnées
  à 5 ; à défaut de marqueur, repli sur les 600 DERNIERS caractères (la
  fin contient la cause et le « Conversion failed! » ; le début n'est que
  la bannière) ; « Erreur inconnue » si stderr vide ; octets décodés
  défensivement. Branché sur l'échec ffmpeg de l'étape 0 à la place de
  l'ancienne ligne `proc.stderr[-200:]` (supprimée).
- **Commit docs(cr)** — remplacement du présent CR (coquille « n doivent »
  de la section B corrigée au passage).
- Tests hors-ligne : `test_lot_20261210c.py` — **6/6 source +
  11/11 comportemental PASS** (stderr synthétiques réalistes, aucun
  ffmpeg ni réseau requis) : cause rendue entière, preuve du défaut de
  l'ancienne tranche (cause à plus de 200 caractères de la fin, noyée
  sous des statistiques), permission denied, unknown encoder, no such
  file, repli par la queue (bannière exclue), vide/None, dédoublonnage,
  plafond 5, sans casse, octets.

### 4. Déploiement et recette

- Worker uniquement (import_masse est un module du worker) : `git am`
  des 2 patchs puis redémarrage du worker. **Aucun changement dashboard**
  — pas de déploiement .39 ni redémarrage Flask.
- Recette : relancer l'Import & Validation sur le lot de FLAC en cause
  (execute=true, convert_flac=true). Le journal doit désormais afficher
  des lignes de cause COMPLÈTES (« ...flac: Invalid data found when
  processing input », « Permission denied », « No such file or
  directory », « Unknown encoder 'libmp3lame' »...) à la place de la
  tranche illisible.
- Puis transmettre le message révélé (journal worker) : il désignera la
  cause de fond et le lot suivant la corrigera — candidats : fichier(s)
  FLAC invalide(s) ; permissions/chemin sur le montage
  /mnt/stockage_160go ; encodeur absent du build ffmpeg ; collision de
  stems (import récursif).
- Succès du lot = erreur lisible et actionnable dans le journal (la
  conversion elle-même sera traitée au lot suivant).

## Étape précédente 1 — Fix de l'upload AzuraCast #2 (lot 2026.12.10-B, clos)

- Bug : promotion « GINETTE KOLINKA » du 10/12 00:24:05 tuée par
  `('Connection aborted.', TimeoutError('The write operation timed out'))`
  — étape 4/7, upload multipart vers AzuraCast #2
  (`web.podcast.2026.airvs.fr`, 51.79.251.88, hôte distinct du VPS OVH 1).
- Sémantique établie expérimentalement (serveur muet vs serveur
  lent-lecteur) : un serveur lent mais qui lit régulièrement ne produit
  PAS cette erreur ; elle signifie un **arrêt de lecture complet** du
  corps pendant tout le timeout. Hypothèse principale (non prouvée) :
  tâches nocturnes AzuraCast (backup/analytique, saturation PHP-FPM) ;
  à confirmer côté serveur. La .39 écartée (hors de tout chemin de
  transfert, isolée du web).
- Fix : `upload_podcast_episode_media()` retente l'upload jusqu'à 3 fois
  (backoff 30/60 s) sur interruption de connexion ; timeout `(30, T)` ;
  `progress_cb` trace chaque tentative dans le journal ; les réponses
  HTTP ne sont jamais retentées ; polling du modal 22 → 35 min.
- Résultat : recette diurne validée par l'exploitant ; tests 7/7 ; poussé
  avec le lot A (`55d4069`, CR `4b6604a`). Reste en observation : une
  promotion en fenêtre nocturne, l'enquête crons/backup sur AzuraCast #2,
  l'épisode orphelin « GINETTE KOLINKA » (doublon possible) et le
  nettoyage /tmp de la tâche 50478 (worker + VPS). Vigilance : limite
  AzuraCast 50 Mo (NGINX_CLIENT_MAX_BODY_SIZE / PHP_MAX_FILE_SIZE) pour
  une pige horaire entière ré-encodée (~84 Mo).

## Étape précédente 2 — Fix du timeout scp dans la promotion des piges (lot 2026.12.10-A, clos)

- Bug : scp de rapatriement tué après 180 s fixes (tâche 50478, 85,7 %
  reçus au timeout) → corrigé par timeout dynamique
  `max(300, taille/(256 ko/s)+90)`, `ConnectTimeout=15`, interception
  diagnostique de `TimeoutExpired` (octets reçus/attendus), timeout
  upload aligné, polling modal 5 → 22 min.
- Diagnostic débit livré : `diagnostic_debit_vps.py` — débit mesuré
  1306 ko/s (10,2 Mbit/s) VPS OVH 1 → worker ; l'échec initial était un
  état transitoire (159 ko/s effectifs au moment de la tâche 50478).

## État Phase 21

- 21.1 FAIT · 21.3 FAIT · **21.2 CLOS** · **21.4-a OBSERVATION ACTIVE**
  (runs journaliers ; bascule `execution` après 2-3 runs conformes) ·
  **21.7 : P1 CLOSE · P2 VALIDÉE (a→e)** ; op DB genre CLOSE ; **lots
  2026.11.30-A + 30-B CLOS (poussés 01/12, `d046214`)** ; **lots
  2026.12.10-A + 10-B CLOS (chaîne promotion piges — poussés 10/12,
  code `55d4069`, CR `4b6604a`)** ; **lot 2026.12.10-C (erreur ffmpeg
  FLAC, Import & Validation) LIVRÉ, EN ATTENTE D'APPLICATION** ; P3
  ensuite ; reste 21.6 (~2-3 j) ; **21.5 mis de côté** (jumeaux AzuraCast
  + fusion genres à cadrer). GF3 (indexes) + comptage `IN_AZURACAST` =
  op DB sur .30/.39 ; GF5 partiel.
- **Prochaines étapes** : (1) appliquer et recetter le lot C, relancer
  l'Import & Validation sur les FLAC en cause, relever le message ffmpeg
  révélé → lot D (correctif de fond de la conversion) ; (2) observation
  d'une promotion nocturne + enquête crons/backup sur AzuraCast #2
  (51.79.251.88), vérif de l'épisode orphelin « GINETTE KOLINKA » et
  nettoyage /tmp 50478 (worker + VPS) ; (3) jumeaux AzuraCast 27418
  (volet 21.5) ; (4) runs journaliers 21.4-a puis bascule execution ;
  (5) **21.7 P3** (onglet « Fichier » du modal — le fix `s.path` est
  déjà en place), annexe A, P4 ; (6) 21.6. 21.5 : hors lot courant.
