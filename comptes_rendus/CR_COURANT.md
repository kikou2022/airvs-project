# CR COURANT — projet AIRVS

> Fichier roulant : remplacé à chaque étape importante (jamais empilé).
> Historique complet : `git log -p -- comptes_rendus/CR_COURANT.md`.
> **Mis à jour** : 29/11/2026 (recette finale 21.7 P2 : **a→e VALIDÉES** ;
> op DB genre **2026.11.29-A EXÉCUTÉE ET VALIDÉE** sur .30 — checkpoints
> verts, PK posée, test d'écriture RadioDJ concluant, artefacts de test
> nettoyés — **584 lignes**) · **Base git** : `d889eac`
> (origin/main au 26/11 soir — lots 26-G/27-A/27-B/28-A/28-B/28-C/28-D en
> attente de commit, voir « État Phase 21 ») · Rédaction : session agent IA

## Dernière étape — OP DB 2026.11.29-A EXÉCUTÉE ET VALIDÉE (29/11) : genre dédoublonné + PRIMARY KEY ; op CLOSE

Exécution intégrale du paquet `op_db_2026.11.29-A_dedup_genre` sur .30
(RadioDJ fermé pour les parties 3-4, sauvegarde HeidiSQL de `radiodb`
faite en amont, compte root, exécution bloc par bloc sous HeidiSQL) —
tous les checkpoints rapportés et confirmés verts :

- **CHECKPOINT 1 (PARTIE 1, lectures)** : confirmations initiales
  exactes — `genre` 869 lignes / **585 ID** / **284 doublons bénins**
  (même ID, même nom) / **0 conflit** ; `songs` 52152/52152 titres avec
  genre ; AUTO_INCREMENT = 588 ; vue dashboard cohérente (585).
- **CHECKPOINT 2 (PARTIE 3, swap atomique)** : `genre_dedup_20261129`
  promue `genre` → **585 lignes** ; la vue `airvs_dashboard.genre` suit
  le renommage (585). L'original est conservé sous
  **`genre_bak_20261129`** (renommage = structure/index/AUTO_INCREMENT
  intacts) : c'est la sauvegarde ET le rollback (PARTIE 6 du script —
  non exécutée).
- **PARTIE 4 (PRIMARY KEY)** : posée — `PRIMARY KEY (id)` confirmé par
  `SHOW CREATE TABLE`. Incident **1068 « multiple primary key defined »**
  au 2e appel : le 1er ALTER avait DÉJÀ réussi (un ALTER réussi ne
  produit aucune grille dans HeidiSQL) — aucun dégât possible (585 ID
  uniques), partie close sans nouvel ALTER. Le `KEY id` redondant
  préexistant est volontairement laissé en place.
- **CHECKPOINT 3 (PARTIE 5 + sondes)** : IDs en double = **0** côté
  radiodb ET côté vue dashboard ; `songs_avec_genre` = **52152
  exactement** (aucun titre touché) ; sondes
  `sonde_genre_recherche_217.py` « genre SAIN » sur les 2 schémas,
  requête ANCIENNE == NOUVELLE (« Wrecking Ball » 3 lignes, « le dimanche
  au soleil » 2 lignes) ; PK OUI côté radiodb, NON sur la vue (normal —
  la PK d'une table n'est pas exposée par une vue).
- **Test d'écriture RadioDJ (ÉTAPE 6)** : création d'un genre via
  RadioDJ → « TEST OP 2911 » reçoit **ID 588** (= AUTO_INCREMENT 588
  conservé par le swap), **une seule ligne**, COUNT(*) = **586**
  (585 + 1). La chaîne d'écriture RadioDJ (INSERT dans `genre`) est
  intacte après l'op et la PK anti-récidive fonctionne.

**Ce que l'op n'a PAS fait** (conforme) : aucune écriture dans `songs`
(52152 intacts) ; aucune fusion des « mêmes noms / IDs différents »
(Humour 72/404, OLDIES 94/551 — dossier 21.5) ; aucun changement de
code, aucun redémarrage.

**Solde de l'op et étapes suivantes** :
1. **Nettoyage des artefacts de test — FAIT le 29/11 soir, avec un
   résiduel à solder** : le pré-contrôle a rendu une grille NON vide
   (`587;4` — le genre « 0 » était référencé par 4 lignes de `songs`,
   qui EST la base RadioDJ). Décision exploitant : le genre « 0 » date
   de tests antérieurs et les 4 titres concernés sont des restes de
   tests n'apparaissant plus dans RadioDJ → DELETE de 587 + 588 exécuté.
   Résultat COUNT(*) = **584** — valeur exacte (586 − 2 suppressions ;
   le « 585 attendu » annoncé par l'agent était une erreur de calcul,
   corrigée ici). **État final : 584 lignes, PK active, AUTO_INCREMENT
   589, plus aucun genre de test.**
   - **Résiduel — SOLDÉ le 29/11 soir via RadioDJ** : les 4 titres-test
     référencés par `id_genre=587` ont été traités directement dans
     RadioDJ (décision exploitant) — référence pendante levée, plus rien
     à faire côté SQL.
2. **ÉTAPE 7 + session de commits — une seule commande** :
   `CR_SRC=<dossier de ce CR>/CR_COURANT.md
   ./commit_217_P2_recette_validee.sh <dossier_paquet_2026.11.28-D>`
   — le script copie **ce CR** (livraison
   `cr_2026.11.29-B_cloture_op_genre`) vers
   `comptes_rendus/CR_COURANT.md` (il remplace l'exemplaire du paquet
   op, qui décrivait l'état d'AVANT exécution), crée le commit feat
   (8 fichiers de code) puis le commit docs(cr), et pousse
   (SKIP_PUSH=1 pour créer les commits sans pousser). Sondes = fichiers
   d'exploitation, **non commités** — décision 21.2 maintenue.
   Procédure phase par phase : LISEZMOI du lot
   `commit_217_P2_recette_validee_2026.11.29-A`.
3. **Réparation 68799** : aligner le média radio-édité côté AzuraCast
   ou MAPPING_BOOTSTRAP (cf. « Lecture de l'étape d »), puis remettre le
   titre exact via le modal → le cache s'écrit.
4. Puis **P3** (onglet « Fichier » : renommage R5 + Explorateur +
   panneau post-action — y embarquer le fix 1 ligne `s.path`), annexe A,
   P4 ; 21.6 ensuite ; 21.5 mis de côté.

## Étape précédente 1 — RECETTE FINALE 29/11 : 21.7 P2 VALIDÉE (a→e) ; commits DÉBLOQUÉS ; op DB genre livrée

**Ce qui est VALIDÉ par l'exploitant ce 29/11** — recette complète du
chantier 21.7 P2 après déploiement du lot 2026.11.28-D :

- **a, b, c : OK** — édition + propagation (dont le cas de l'étape c qui
  avait révélé les défauts ⑥⑦⑧ du 28/11 : recherche ×2, résolution titre,
  priorité/file — corrigés et désormais conformes).
- **d : OK (scénario légitime)** — voir « Lecture de l'étape d » ci-dessous.
- **e : OK (racine données confirmée)** — la sonde
  `sonde_genre_recherche_217.py` tranche : `radiodb`.`genre` porte **284 ID
  en double** (869 lignes / 585 ID uniques, MyISAM, **sans PRIMARY KEY**) ;
  `airvs_dashboard`.`genre` = VUE sur cette table → c'était bien la cause du
  ×2 du modal (reproduite chiffrément : « Wrecking Ball » 6→3 lignes,
  « le dimanche au soleil » 4→2 lignes). Le lot 28-D garde l'affichage ;
  **l'assainissement données = op DB 2026.11.29-A** (paquet livré :
  `dedup_genre.sql` + LISEZMOI — sauvegarde par renommage, dédoublonnage
  GROUP BY ID, swap atomique, PRIMARY KEY anti-récidive, checkpoints).

**Conséquence** : la consigne « commits reportés dans l'attente de la
recette totale » est **levée** — session de commits prête
(`commit_217_P2_recette_validee.sh` version **2026.11.29-A**, feat puis
docs(cr), versions finales uniquement ; voir « État Phase 21 »).

### Lecture de l'étape d — média remplacé côté AzuraCast : comportement voulu

- **Scénario** : le média AzuraCast de la chanson a été **remplacé par une
  version radio éditée** (titre différent côté AzuraCast). Édition via le
  modal : SQL RadioDJ OK, puis les 2 stations `non_resolu`.
- **Le worker a fait exactement ce que les lots 28-B/28-D prescrivent** :
  résolution sur les **valeurs d'AVANT enregistrement** (« Les Fatals
  Picards - test ») ; cache mapping sans entrée active pour ce song →
  recherche dans les 7883 médias station par station → **aucune
  correspondance** (AzuraCast porte la version radio éditée) → statut
  honnête `non_resolu` + ATTN, **aucun PUT à l'aveugle** (garde lecture
  obligatoire avant écriture). La recherche de l'étape d n'a tourné qu'une
  fois par station comme conçu (7883 médias listés une fois dans le log).
- **Reprise possible (exploitation)** : tant que le média radio-édité ne
  partage ni titre/artiste ni basename avec la chanson RadioDJ, aucune
  résolution automatique n'est possible — **aligner d'abord les
  métadonnées du média radio-édité dans AzuraCast** (titre/artiste
  identiques à RadioDJ), puis relancer l'enregistrement depuis le modal →
  la recherche sur valeurs d'avant matchera et le cache s'écrira (éditions
  suivantes instantanées).
- **Défaut mineur relevé à la relecture du code (non bloquant, à corriger
  au prochain lot worker)** : la capture `song_avant` lit
  `song.get('path')` depuis un SELECT qui **ne porte pas `s.path`** →
  l'indice path est toujours vide dans les éditions du modal (d'où le
  `(path=)` du log) → la **passe basename** du résolveur est muette pour
  ce flux (cache + recherche artiste/titre restent efficaces — c validé).
  Correctif : 1 ligne (`s.path` dans le SELECT pré-update). À embarquer
  dans le prochain lot worker (avec le temps, il aurait peut-être résolu
  l'étape d si le média remplacé avait gardé le même nom de fichier).
- L'exploitant confirme l'utilité du dashboard pour ce scénario :
  RadioDJ n'agit pas toujours sur les tags ID3 du MP3 — l'édition des
  bases via modal reste le levier fiable (cf. réponse ID3 ci-dessous).

### Réponses hors périmètre demandées par l'exploitant (29/11)

- **Q1 — tags ID3 du MP3 (équivalent Kid3) : le dashboard n'écrit JAMAIS
  dans le fichier.** Vérifié dans le code : la tâche METADATA_UPDATE
  n'écrit que **deux bases** — `radiodb.songs` (SQL, worker) et les médias
  AzuraCast (PUT `/api/station/{id}/file/{id}`, station par station).
  Aucune écriture de fichier nulle part (ni dashboard, ni worker). Les
  tags ID3 du MP3 restent donc **ceux d'origine** :
  - RadioDJ joue/annote depuis **sa base** (songs) → les éditions du modal
    sont immédiates côté RadioDJ sans toucher au fichier ;
  - AzuraCast sert depuis **sa base** → le PUT suffit ;
  - divergence possible : si un jour un re-scan/re-import relit les tags
    du fichier (import RadioDJ, scan AzuraCast sur fichier modifié), les
    valeurs fichier peuvent **écraser** les valeurs éditées en base —
    garder la règle : *les bases font foi, les tags fichier ne sont pas
    resynchronisés automatiquement*.
  - Si une propagation tags devient nécessaire : chantier à cadrer
    (Kid3/kid3-cli côté Windows pour `D:\…`, ou mutagen via un partage —
    hors périmètre, SSHFS→SAMBA déjà exclu). Rien d'automatique aujourd'hui.
- **Q2 — propagation du Genre vers RadioDJ : OUI, elle existe depuis le
  hotfix 27-A.** Le modèle RadioDJ est exactement celui décrit par
  l'exploitant : table `genre` (ID, name) référencée par
  `songs.id_genre` — quel que soit le libellé dans l'interface RadioDJ
  (« Genre »/« Style »), la donnée est ce couple. Le worker
  (`executer_metadonnees_update`) résout **nom → id_genre**
  (`SELECT ID FROM radiodb.genre WHERE name = %s ORDER BY ID LIMIT 1`) puis
  `UPDATE songs SET id_genre = …` ; genre absent de la table → `[INFO]`,
  RadioDJ inchangé, propagation AzuraCast assurée (aucun INSERT). **Vérif
  de l'étape a** : dans le journal de la tâche, la ligne
  `[OK] genre '…' résolu vers genre.ID N` (RadioDJ mis à jour) ou
  `[INFO] genre '…' absent de la table radiodb.genre` (non mis à jour) ;
  contrôle SQL direct :
  `SELECT s.ID, s.title, s.id_genre, g.name FROM radiodb.songs s LEFT JOIN
  radiodb.genre g ON s.id_genre = g.ID WHERE s.ID = <id>;`
  NB : l'op DB 2026.11.29-A ne change rien à ce comportement (elle garde
  un ID par ligne) — elle fiabilise en plus le `ORDER BY ID LIMIT 1`.

### Étape suivante immédiate (telle qu'établie avant exécution de l'op)

Plan du 29/11 midi : (1) session de commits via
`commit_217_P2_recette_validee.sh` (CR via CR_SRC) ; (2) op DB
2026.11.29-A sur .30 (checkpoints + sondes) ; (3) réparation 68799 ;
(4) P3 puis annexe A, P4, 21.6. — **L'op DB (2) est faite et validée** :
l'état d'après exécution et les étapes à jour figurent dans la section
« Dernière étape », « Solde de l'op et étapes suivantes ».

## Étape précédente 2 — recette UI v3 28/11 soir : l'étape c révèle 3 défauts → lot 2026.11.28-D

UI v3 validée (a/b/d/e OK : bouton « Mettre à jour » gris sans delta,
libellé, champ « commentaires » retiré, remontée par canal). L'étape c a
révélé 3 défauts d'arrière-plan, corrigés par le lot 2026.11.28-D :

- **⑥ Recherche ×2** : « Wrecking Ball » 6 lignes = 3 IDs ×2 (21250,
  25876, 6573) ; « le dimanche au soleil » 4 = 2 IDs ×2 (68799, 68907) —
  dédoublement d'affichage (même ID), pas le doublon « assumé »
  (2 IDs distincts, volet 21.5). La requête du modal est la seule à faire
  `LEFT JOIN genre` → racine : IDs de genre en double côté support
  (confirmé par la sonde du 29/11, cf. « Dernière étape »). Correctifs
  (double garde) : JOIN sur genre dédoublonné par ID
  (`(SELECT ID, MAX(name) FROM genre GROUP BY ID)`) + dédoublonnage
  applicatif par ID ; détail cohérent.
- **⑦ Tâche #47141 (song 68799, titre → « test »)** : le worker résolvait
  APRÈS l'UPDATE SQL et cherchait le NOUVEAU titre, inexistant côté
  AzuraCast → échec systématique pour toute édition de titre. Correctif :
  résolution sur les **valeurs d'AVANT** (`song_avant` capturé avant
  l'UPDATE ; hints artiste/titre/path sur les 2 appels du résolveur).
- **⑧ Lenteur** : 49 s d'attente en file (METADATA_UPDATE hors GF1) +
  62 s d'exécution (2 × list_media_all, cache vide). Correctifs :
  METADATA_UPDATE en **priorité haute GF1** ; **auto-réparation du cache
  mapping** (résolution par recherche écrite en base, upsert rotation
  21.3, confiance 1.0/0.75) → l'enregistrement suivant sort du cache.

## Étape précédente 3 — lots 2026.11.28-A/B (28/11) : propagation AzuraCast durcie — CONFIRMÉE en recette

Worker **2026.11.28-A** (lot 28-B) confirmé en production : ① lecture
OBLIGATOIRE avant écriture (plus aucun PUT sans GET 200 → `echec_get`) ;
② GET 404 → re-résolution par recherche (preuve : Marvin Gaye 27418 —
cache 5937 en 404 sur 6/7 → re-résolution 7883 médias → **8748** → PUT 200
station 6, station 7 déjà à jour) ; ③ custom_fields en chaînes
(`_cf_pour_put` — le 500 `?string` de #46969 ne peut plus se produire ;
preuve : BPM Orelsan 28146, PUT 200, validé AzuraCast ET RadioDJ) ;
④ delta réel. Sonde `sonde_media_217_p2.py` v2 : 5937 ABSENT confirmé
(wma supprimé le 28/11 ; 2 mp3 jumeaux restent — volet 21.5 : mise à jour
ou suppression du jumeau à l'exploitation).

## Étape précédente 4 — HOTFIX 21.7 (27/11, lot 27-B) : genre RadioDJ

`songs.genre` n'existe pas (MySQL 1054) — RadioDJ v2 = `songs.id_genre` →
table `genre` (nom). Recherche + détail : LEFT JOIN genre ; worker :
résolution nom → `id_genre`, aucun INSERT dans genre ; MEDIA_FIELDS genre
normalisées (fallback ET surcharge). Déployé et recetté. **Leçon
consignée** : toute colonne RadioDJ citée dans un cadrage doit être
vérifiée sur la vraie base avant livraison.

## État Phase 21

- 21.1 FAIT · 21.3 FAIT · **21.2 CLOS** (`b6002b4`) · **21.4-a
  OBSERVATION ACTIVE** (runs journaliers ; bascule execution après 2-3
  runs conformes) · **21.7 : P1 CLOSE · P2 VALIDÉE en recette le 29/11
  (a→e)** — lots 26-G/27-A/27-B/28-A/28-B/28-C/28-D déployés et recettés ;
  **op DB genre FAITE et validée le 29/11** (checkpoints verts, PK
  posée, artefacts de test supprimés — **584 lignes**, résiduel 4
  titres soldé via RadioDJ) ; reste : réparation 68799 ;
  **commits DÉBLOQUÉS** (recette totale validée — consigne exploitant du
  28/11 levée) ; **P3 ensuite** ; reste 21.6 (~2-3 j) ; **21.5 mis de
  côté** (décision exploitant 26/11 — nourrie par les jumeaux AzuraCast
  et les doublons genre ; l'op DB 29-A assainit les données genre, la
  fusion « mêmes noms / IDs différents » reste à cadrer). GF3 (indexes) +
  comptage `IN_AZURACAST` = op DB sur .30/.39 ; GF5 partiel.
- **21.4-a trace courante** : premier run (manuel, 26/11 00h10) conforme
  — 0 candidat, zéro écriture ; 3 titres RETIRED ignorés volontairement
  (sort = décision manuelle). Bascule `auto_purge_mode: "execution"` =
  une clé dans le config.json.
- **Prochaines étapes opérationnelles** : (1) **session de commits**
  (`commit_217_P2_recette_validee.sh` v2026.11.29-A, CR 2026.11.29-B
  via CR_SRC — feat : 8 fichiers ; docs(cr) : le script copie lui-même
  le CR dans `comptes_rendus/` ; procédure phase par phase dans le
  LISEZMOI du lot `commit_217_P2_recette_validee_2026.11.29-A`) ;
  (2) **réparation 68799** (aligner le média radio-édité côté AzuraCast
  ou MAPPING_BOOTSTRAP, puis remettre le titre exact via modal → cache
  écrit) ; (3) jumeaux AzuraCast 27418 : vérifier le fichier programmé,
  mettre à jour ou supprimer le jumeau non concerné (volet 21.5) ;
  (4) runs journaliers 21.4-a puis bascule execution ; (5) **21.7 P3
  ensuite** (onglet « Fichier » : renommage R5 + point d'entrée
  Explorateur + panneau post-action — y embarquer le fix 1 ligne
  `s.path` du hint), annexe A, P4 ; (6) 21.6 ensuite. 21.5 : hors lot
  courant (mis de côté).
- **21.7 (cadrage v3)** : modal d'édition média — métadonnées, renommage
  via R5 (P3), champs pilotés par config (`MEDIA_FIELDS`),
  `login_requis`, journal en base ; PUT porté par le worker (dashboard
  sans internet — §5.2). Enveloppe 6,5–8 j inchangée. `songs.comments` =
  flag AZURA réservé — double garde implémentée (dashboard ET worker).

## Architecture (référence — vérifiée avec l'exploitant le 26/11)

- **AzuraCast** (stations 6/7) : **serveur dédié OVH**
  (`azuracast.2026.airvs.fr`) — 24/7. AzuraCast n'a **jamais** tourné
  sur radiodb.
- **Miroir public** : VPS OVH 1 (`miroir.db.airvs.fr`) — 24/7.
- **radiodb** (debian .30) : **serveur SQL pour RadioDJ ET pour le
  dashboard** (base `airvs_dashboard`) — **éteinte la nuit**. Schéma
  RadioDJ : `songs.id_genre` → table **`genre`** (colonne `name`) — pas
  de colonne `songs.genre`. La table `genre` est **dédoublonnée et porte
  une PRIMARY KEY** depuis l'op DB **2026.11.29-A** (exécutée et validée
  le 29/11 : 585 lignes, sauvegarde `genre_bak_20261129` conservée sur
  .30, PK anti-récidive). Le worker interroge `radiodb.songs`
  / `radiodb.genre` **qualifiés** ; la blueprint dashboard interroge
  `songs` / `genre` **non qualifiés** (base par défaut de sa connexion).
- **Worker** : **pige** (machine studio, jamais « pigeon »), service
  **`airvs-worker.service`** (systemd : relance au boot). Boucle de prise
  de tâche : **sériel**, polling 2 s, priorité GF1
  (interactifs > autres > crons de fond — METADATA_UPDATE interactif).
- **Dashboard v2** : machine **Windows**, **tâche planifiée au
  démarrage** — **sans accès internet** (appels API AzuraCast via le
  worker, jamais par le dashboard).
- Conséquence : machines locales éteintes la nuit → les cycles
  quotidiens du worker intègrent le **rattrapage au démarrage (GF4)** ;
  absence de lignes en base pendant la nuit = normal (base éteinte).

## Sonde doublons + volet genre (consignée 25/11, étendue 28-29/11)

- `airvs_worker/sonde_doublons_v1.py` : fichier non suivi sur pige, mis
  de côté — point d'appui d'une campagne de dédoublonnage (→ lot 21.5).
- **Triplon 27418** : le wma a été supprimé par l'exploitant le 28/11 ;
  2 mp3 jumeaux restent côté AzuraCast (un seul a reçu les valeurs).
- **`sonde_genre_recherche_217.py` (lot 28-D, lecture seule)** : verdict
  du 29/11 = **RACINE CONFIRMÉE** — `radiodb.genre` 869 lignes, **284 ID
  en double** (2 occurrences chacun), MyISAM, sans PK ; la vue
  `airvs_dashboard.genre` n'ajoute rien (simple select). Requête ancienne
  vs nouvelle reproduites (6→3 / 4→2 lignes). Assainissement = **op DB
  2026.11.29-A** — **exécutée et validée le 29/11** (585 lignes, PK
  posée, 0 ID en double côté radiodb ET vue, `genre_bak_20261129`
  conservée ; les `songs.id_genre` n'ont jamais bougé — 52152 titres
  intacts ; cf. « Dernière étape »).

## Contexte persistant

- T2 SYNCHRO_DIFFUSION : clos et validé (hotfix 2026.11.24-A `d64d1e3`,
  cycle quotidien 8h-20h + rattrapage au démarrage).
- Miroir public : lot 2026.11.25-A clos — chaîne complète opérationnelle.
- Lot 21.2 CLOS : plus aucune clé API réelle dans le dépôt (hotfix
  2026.11.25-B) ; `azuracast_api.py` md5 `1d0518afc00b585cefa954be21b034a3`.
- **Production au 29/11** : worker `2026.11.28-A` actif (résolution sur
  valeurs d'avant + re-résolution 404 + custom_fields en chaînes +
  priorité GF1 + cache auto-réparé — recette a/b/c OK) ; dashboard Windows
  au vert avec hotfix genre + UI v3 (lot 28-C) + recherche dédoublonnée
  (lot 28-D) — **recette a→e validée** ; table `genre` assainie (op DB
  2026.11.29-A exécutée : dédoublonnage + PK, sauvegarde
  `genre_bak_20261129` sur .30). Dépôt : commits G + 27-A + 27-B +
  28-A + 28-B + 28-C + 28-D **prêts à passer** en une seule session
  `feat` + `docs(cr)` via `commit_217_P2_recette_validee.sh` version
  **2026.11.29-A** (versions finales uniquement). config.json **hors
  suivi git** (commit 0006). Diagnostic réseau : en pause (consigne),
  SSHFS→SAMBA hors périmètre.
- Nettoyage à la convenance (21.2 clos) : `git_commits/`,
  `LISEZMOI_APPLICATION_2026-11-25.md`, `/tmp/backup_prod_2026-11-25/`
  archivables ; restent en non-suivi :
  `comptes_rendus/CR_COURANT_2026.11.25-A.md` (archive CR), les sondes
  (`sonde_doublons_v1.py`, `sonde_media_217_p2.py`,
  `sonde_genre_recherche_217.py` — fichiers d'exploitation sur la pige).

## Règles actives

- 9 consignes permanentes + **n°10 opérationnelle** : le CR est
  **rédigé par l'agent et livré en fichier complet** dans le paquet de
  déploiement — jamais de bloc à coller à la main ; `git pull` + lecture
  du CR avant chaque étape importante ; l'historique git fait foi.
- **Leçon 27/11 (hotfix genre)** : toute colonne RadioDJ citée dans un
  cadrage ou une MEDIA_FIELDS doit être **vérifiée sur la vraie base**
  avant livraison (`songs.genre` n'existe pas ; RadioDJ v2 =
  `songs.id_genre` → table `genre`, pattern 21.3).
- **Leçon 28/11 (recette UI)** : tout modal d'édition doit **actualiser
  sa référence après un succès** (`_valeursInitiales`) ; tout statut
  affiché utilise la **convention badges** du dashboard (jamais
  `alert-light`/`alert-secondary` : non surchargées par le thème sombre).
- **Leçon 28/11 (recette UI v3)** : le bouton d'action d'un modal se
  **grise réactivement tant que le delta est vide** ; libellé « Mettre à
  jour » ; un champ jamais utilisé en exploitation ne reste pas dans un
  modal (`CHAMPS_RETIRES`).
- **Leçon 28/11 (lot 28-B, propagation AzuraCast)** : 1) **lecture
  obligatoire avant écriture** — aucun PUT sans GET 200 préalable ; 2)
  **toute valeur de custom_fields part en chaîne** (`_cf_pour_put` —
  l'entité exige `?string`, un int → HTTP 500) ; 3) le **cache mapping
  peut devenir obsolète à tout instant** (média supprimé/déplacé hors du
  système) — tout GET 404 déclenche une re-résolution par recherche ;
  4) un média disparu n'est **pas** « déjà à jour » : statuts honnêtes.
- **Leçon 28/11 (lot 28-D, résolution et jointures)** : 1) **la
  résolution AzuraCast d'une édition doit se faire sur les valeurs
  d'AVANT enregistrement** — après l'UPDATE SQL, chercher le nouveau
  titre échoue à coup sûr (AzuraCast porte encore l'ancien — tâche
  #47141) ; 2) **une résolution par recherche doit être écrite dans le
  cache mapping** (upsert rotation) — sinon chaque enregistrement refait
  un `list_media_all()` ~35 s par station ; 3) **tout JOIN ajouté à une
  requête de recherche doit être audité en fan-out** — une table jointe
  portant des ID en double double l'affichage : comparer avec la requête
  de référence (ici la recherche accueil, sans JOIN, qui ne dédouble pas)
  et garder un dédoublonnage par clé primaire applicatif ; 4) les tâches
  **interactives** (l'utilisateur attend) vont en **priorité haute GF1**
  — un travail sériel ne peut jamais être préempté, la file est donc le
  seul levier.
- **Leçon 29/11 (recette finale, étape d)** : un **média remplacé hors du
  système** (version radio éditée) doit produire un statut **honnête**
  `non_resolu` (jamais de PUT à l'aveugle) ; la reprise se fait en
  **alignant les métadonnées** du média côté AzuraCast, pas en
  réessayant à l'identique. NB code : la capture `song_avant` doit
  **porter toutes les colonnes utilisées par le matching** (`s.path`
  manquant au SELECT pré-update → passe basename muette sur le flux
  modal — à corriger au prochain lot worker).
- **Leçon 29/11 (op DB genre, exécution HeidiSQL)** : 1) un **ALTER
  réussi ne produit aucune grille de résultats** (ligne « OK » facile à
  manquer) — toujours `SHOW CREATE TABLE` avant de re-tenter (le 2e
  `ADD PRIMARY KEY` a produit un 1068 **sans aucun dégât** : 585 ID
  uniques) ; 2) un swap par **RENAME conserve structure, index et
  AUTO_INCREMENT** (preuve : genre créé après l'op → ID 588 attendu et
  obtenu) ; 3) toute **donnée de test créée en production** (genre
  « TEST OP 2911 ») se solde par un **nettoyage tracé** — pré-contrôle
  des références (`songs.id_genre`) AVANT le DELETE ; si le pré-contrôle
  n'est pas vide, la décision exploitant et le résiduel (ici 4 titres à
  re-pointer) sont consignés au CR, jamais un DELETE silencieux.
- **Protocole de vérification des lots (GELÉ 28/11)** : UN lot = UN
  dossier ; manifeste toujours `MD5SUMS.txt` ; outil `verifier.sh`
  identique dans tous les lots — `bash verifier.sh` depuis n'importe où :
  il ne regarde QUE son dossier (jamais la production ni le dépôt),
  accepte fichiers à plat ou arborescence, refuse plusieurs manifestes.
  NE PLUS CHANGER ce protocole (retour d'expérience exploitant du 28/11).
  **Précision 29/11 (retour d'expérience exploitant)** : pour un lot
  **documentaire** (CR sans code — cas du présent lot), « lot intact »
  ne protège qu'une chose : la **version du CR** qui sera commitée —
  rien n'y est déployable ; un ÉCHEC y signifie une **vieille copie**
  d'un fichier d'accompagnement (chaque lot livre son LISEZMOI et son
  manifeste, tous du même nom) → recopier le fichier du lot puis
  relancer — jamais un motif de blocage. En conséquence, chaque lot
  livre désormais son LISEZMOI **sous son propre nom**
  (`LISEZMOI_<lot>.txt`) : une vieille copie ne peut plus masquer la
  nouvelle. L'outil gelé ne change pas — sa formule « Ne rien
  déployer… » vise les lots de code : pour un lot documentaire, lire
  « ne pas lancer les commits tant que le RÉSULTAT n'annonce pas lot
  intact » (une reformulation du message pourra être faite à la
  prochaine révision du protocole si l'exploitant le souhaite).
- **Leçon 29/11 (livraisons — mode de travail exploitant)** : les lots ne
  sont **jamais stockés comme dossiers** sur la pige — chaque fichier
  utile est copié à la main vers son emplacement de production, validé,
  puis vient la session de commits ; **aucun dossier
  `fichiers_a_deployer_*` n'existe chez l'exploitant**. Conséquences : 1)
  tout contrôle de version doit fonctionner **sans le dossier du lot** —
  empreintes de référence des fichiers finaux fournies dans le CR ou en
  bloc à coller (md5sum -c) ; 2) ne jamais prescrire un chemin de lot
  dans une commande ; 3) machine studio = **pige** (jamais « pigeon »).
- **Garde outillage (27/11)** : tout fichier NOUVEAU ajouté au dashboard
  doit être ajouté **le jour même** aux listes de
  `deploy_dashboard_vers_windows.sh` (blueprint → `BLUEPRINT_FILES` ;
  module JS sous `static/` = couvert récursivement, vérifier le
  cache-buster). Le script s'arrête si un fichier listé manque — voulu
  (fail-fast).
- **Architecture : se référer à la section Architecture, jamais de
  supposition** sur l'emplacement des composants.
- **SHA vérifiables** : tout SHA cité dans un document poussé doit exister
  sur `origin/main` après fetch — jamais un SHA local de session non
  poussée.
- `config.json` de production **jamais commités** — hors suivi git ;
  gabarits `config.json.exemple` pour les clones neufs.
- **Contrat API AzuraCast** (validé V6 26/11 + recette 27/11 + lot 28-B) :
  GET/PUT `/api/station/{id}/file/{id}` (singulier), payload partiel
  accepté, `custom_fields` **en chaînes** (?string), GET 404 possible
  (média disparu) → re-résolution par recherche avant tout PUT.
- **Application de séries `git am`** : sauvegarder puis ramener à l'état
  du dépôt les fichiers touchés AVANT d'appliquer ; un seul `git am` à la
  fois ; en cas de refus : ne rien enchaîner,
  `git am --show-current-patch=diff` puis rapport.
- Nom de la machine studio : **pige** (jamais « pigeon »).
