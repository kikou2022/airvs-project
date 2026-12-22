# CR COURANT — projet AIRVS

> Fichier roulant : remplacé à chaque étape importante (jamais empilé).
> Historique complet : `git log -p -- comptes_rendus/CR_COURANT.md`.
> **Mis à jour** : 22/12/2026 (soir, 2ᵉ vague) — **Lot 2026.12.22-A
> (onglet Séquences) : patchs appliqués (53/53 hors-ligne), worker .17
> redémarré + dashboard .39 déployé, MAIS 1ᵉʳ passage réel EN ERREUR
> (MySQL 1292 — date ISO « +00:00 » refusée en DATETIME) → HOTFIX
> 2026.12.22-B LIVRÉ EN PATCH, EN ATTENTE (git am + redémarrage worker
> + re-recette + push unique A+B)** — intégration des deux outils du 22/12 (générateur
> + grille) dans le dashboard, option A validée (iframe + cache MySQL
> worker), trois décisions tranchées par l'exploitant le 22/12 (position
> de l'onglet, contrôle auto 1×/jour 8h-20h md5-skip, data_json dès le
> lot 1) · **Correction de dénomination enregistrée : la machine
> AzuraCast de production est un « SERVEUR DÉDIÉ OVH SPÉCIFIQUE » et non
> un « VPS OVH »** (AzuraCast v0.24.1, station 7 « AIRVS 2025-2 ») — le
> vocabulaire « VPS » historique du code (SYNC_VPS_*, automate__vps_OVH,
> libellés « Shazam (VPS) ») désigne la même machine, harmonisation
> éventuelle en lot dédié · Lots 2026.12.17-A OBS + 17-A PROMO +
> 2026.12.10-A/B/C : CLOS ET POUSSÉS · **Base git** : `597a54f` (21/12)
> = dernier commit poussé sur GitHub = base du présent lot · En attente
> exploitant : diagnostic FLAC (`ls -l` + `file`), évolution UI
> monitoring (onglet actif Station 6/7) · **Vigilance constatée par le
> test E3 du lot : clé API de repli en dur dans worker_ubuntu.py
> (préexistante, ~ligne 211 — cf. §5)** · Rédaction : session agent IA
> du 22/12.

## Dernière étape — Onglet « Séquences » : grille Liquidsoap en cache worker (lot 2026.12.22-A)

### 0. Origine et décisions (22/12)

- Les deux outils livrés le 22/12 — le générateur
  (`generateur_grille_sequences.py` v2.0, stdlib seule, accepte
  l'export .liq complet de la station) et la grille HTML autonome
  (203 Ko, 6 vues : chaîne audio, journée, semaine, heure, tableau,
  playlists ; 102 déclencheurs + 19 TOTH + 1 relais) — intègrent le
  dashboard. Pré-étude livrée le 22/12 midi ; l'exploitant a validé
  **l'option A** (iframe alimentée par un cache MySQL régénéré côté
  worker) et tranché les trois points en suspens :
  1. **Position de l'onglet** : section « Antenne », **entre
     « Programmation avancée » et « Grille éditoriale »** (thème : ce
     qui est programmé → ce qui se déclenche → ce qui tourne) ;
  2. **Contrôle auto** : **1×/jour, plage 8h-20h, avec md5-skip**
     (coût quasi nul) ; le bouton « Régénérer » reste le canal
     principal ;
  3. **data_json stocké dès le lot 1** (colonne `data_json`) —
     gratuit, prépare l'option B (rendu natif Bootstrap) sans
     migration.
- **Gel respecté par construction** : créneaux / séquences / jingles
  intouchables — le lot n'écrit RIEN dans AzuraCast (aucun POST/PUT ;
  un seul GET d'export en lecture).

### 1. La chaîne de données (lecture pure)

```
SERVEUR DÉDIÉ OVH — AzuraCast v0.24.1 (station 7 « AIRVS 2025-2 »)
   │ GET /api/station/7/liquidsoap-config/export (Bearer, clé
   │ existante du config.json §azuracast ; %include aplatis,
   │ mots de passe masqués)
   ▼
WORKER .17 — tâche SEQUENCES_REGEN (GF1)
   │ md5 de l'export vs cache → si inchangé : log + arrêt (aucune
   │ écriture) ; sinon : generateur_grille_sequences.py --verifier
   │ puis -o html --json ; UPSERT airvs_sequences_cache
   ▼
MySQL .30 — table airvs_sequences_cache (1 ligne/station :
   source_md5, source_taille, date_export, html, data_json, meta,
   maj_le) ; contrôle auto 1×/jour 8h-20h (garde de file + garde
   journalière, débrayable sequences.auto_regen_actif=false)
   ▼
DASHBOARD .39 (isolé d'internet) — onglet « Séquences » :
   iframe /api/sequences/grille?v=<md5-8> + en-tête méta + bouton
   « Régénérer » + statut de la tâche en direct (polling 2 s)
```

### 2. Contenu du lot — 1 commit feat (`b934b48`, +2999/−8)

| Fichier | Nature |
|---|---|
| `airvs_worker/generateur_grille_sequences.py` | NOUVEAU — l'outil v2.0 importé TEL QUEL (livraison 22/12, stdlib seule) |
| `airvs_worker/worker_ubuntu.py` | section 2026.12.22-A : `lire_config_sequences()`, `_assurer_schema_sequences_cache()`, `_fetch_liquidsoap_export()`, `executer_sequences_regen()` (md5-skip, --verifier puis -o/--json, UPSERT), `_sequences_regen_automatique()` (1×/jour 8h-20h, gardes file+journalière) ; SELECT priorisé + TYPES_PRIORITE_HAUTE + dispatch elif + appel schéma au démarrage ; version 2026.12.22-A |
| `airvs_dashboard_v2/blueprints/sequences.py` | NOUVEAU — 5 routes (grille, meta, regenerer, task/<id>, task/last), `login_requis`, aucun appel réseau |
| `airvs_dashboard_v2/app.py` | import + register (15 blueprints, bannière) |
| `airvs_dashboard_v2/index.html` | item sidebar (entre Programmation avancée et Grille éditoriale) + pane `#nav-sequences` (méta, bouton, zone log, iframe) + `sequences.js?v=1` + `navigation.js?v=5` |
| `airvs_dashboard_v2/static/js/modules/sequences.js` | NOUVEAU — méta, régénérer + polling 2 s (modèle rotation.js), iframe cache-buster `?v=<md5-8>` |
| `airvs_dashboard_v2/static/js/modules/navigation.js` | `MAIN_PANE_IDS += 'nav-sequences'` |
| `airvs_dashboard_v2/deploy_dashboard_vers_windows.sh` | `BLUEPRINT_FILES += blueprints/sequences.py` + `check_cache_buster "sequences.js" 1` |
| `airvs_worker/config.json.exemple` | §`sequences` : `station_id` (défaut 7), `auto_regen_actif` (défaut true) + note |
| `airvs_dashboard_v2/config.py` | `WORKER_VERSION_ATTENDUE = '2026.12.22-A'` |

### 3. Tests hors-ligne — 53/53 PASS

`test_lot_20261222.py` (dossier de lot, avec fixture
`data/liquidsoap_airvs_2025-2.liq` — l'export réel) : A. générateur
sur l'export réel (vérificateur 102 déclencheurs, 6 vues, autonomie
réseau, JSON 102/19/1, export_le) · B. worker SEQUENCES_REGEN avec DB
et fetch simulés (UPSERT complet, md5-skip sans écriture, branchage
SELECT/GF1/dispatch, contrôle auto débrayable + garde journalière) ·
C. blueprint Flask (login_requis, méta, grille, regenerer → tâche,
polling, task/last) · D. DOM/statique (ordre sidebar, pane, includes
?v=, deploy, config, versions) · E. protocole/sécurité (GET
uniquement, dashboard sans appel réseau, aucune clé en dur dans les
fichiers du lot). **Aucun réseau, aucune base, aucun AzuraCast
requis.**

### 4. Déploiement et recette (protocole §1/§2)

- Déploiement = ① redémarrage du worker (il lit la repo en place —
  crée `airvs_sequences_cache` au démarrage) ; ② script
  `deploy_dashboard_vers_windows.sh` + relance Flask sur .39 ; ③
  recette. Rien d'autre.
- Recette proposée : (1) worker redémarré → log « Table
  airvs_sequences_cache créée/vérifiée » ; (2) 1er passage (bouton ou
  auto 8h-20h) → export récupéré, tâche terminée, `meta.nb_triggers` =
  102 ; (3) onglet « Séquences » : grille complète dans l'iframe, 6
  vues navigables, en-tête méta (export .liq <md5-8> · exporté le
  22/12 11:58) ; (4) second clic sans changement du .liq → tâche
  terminée « Inchangé (md5 identique) », aucune écriture ; (5)
  Ctrl+Shift+R : version affichée = version du cache ; (6) KO simulé :
  `git reset --hard origin/main` + redémarrages → retour à l'état
  GitHub.
- **Point confirmé au 1er passage (22/12)** : le GET d'export répond
  HTTP 200 avec la clé worker — **pas de 403** (§5.3 CLOS).

### 4bis. Hotfix 2026.12.22-B — date_export ISO → DATETIME (erreur 1292)

- **Constat au 1er passage réel (22/12 soir, tâche #54715)** : export
  récupéré (183 337 octets, md5 65fde382…), parsage OK, puis
  `OperationalError: (1292, "Incorrect datetime value:
  '2026-12-22T15:11:26+00:00' for column date_export")` — l'ISO 8601
  de l'en-tête « # Exported » (suffixe fuseau) est refusé par MySQL
  pour une colonne DATETIME. **Les tests hors-ligne ne pouvaient pas
  l'attraper** : le faux curseur n'interprète pas les types SQL
  (limite assumée de la recette sans base — un conteneur MySQL de
  test pourrait l'équilibrer, à décider en lot dédié si l'exploitant
  le souhaite).
- **Complément découvert au 1er passage — en-tête horodaté à chaque
  GET** : la fixture porte « # Exported 2026-12-22T11:58:31+00:00 »
  (heure de sa capture) et l'export live « 2026-12-22T15:11:26+00:00 »
  (heure de la tâche) — AzuraCast régénère l'export à chaque requête
  avec un horodatage neuf → le md5 du texte brut changerait à chaque
  GET et le md5-skip (décision 22/12) ne se déclencherait jamais.
  Le hotfix hashe donc le CONTENU seul (lignes « # Exported »
  retirées — `_md5_export_stable()`) : empreinte stable à config
  identique ; en cas d'écart, régénération de trop, jamais de cache
  périmé.
- **Correctif (worker seul — dashboard inchangé, version
  2026.12.22-A conservée)** : nouvelles fonctions
  `_iso_vers_datetime_mysql()` (en-tête normalisé en
  « YYYY-MM-DD HH:MM:SS » UTC avant l'UPSERT ; None si invalide →
  colonne NULL ; l'ISO d'origine reste dans data_json) et
  `_md5_export_stable()` (md5 du contenu).
  sequences.js affichait déjà les deux formats (.replace('T',' ')) —
  rien à redéployer sur .39. Schéma inchangé (la colonne était déjà
  DATETIME) : aucune migration. Log « Cache mis à jour » enrichi de
  la date d'export.
- **Tests étendus 53 → 55** : B4 attend le format DATETIME MySQL ;
  B4b verrouille la normalisation (UTC, « Z », « +01:00 », invalide,
  None) ; B4c verrouille le md5 de contenu (même contenu ≠
  horodatage → même md5). **55/55 PASS vérifiés sur base 597a54f +
  patchs A + B.**
- **Déploiement du hotfix = `git am` + redémarrage du worker .17,
  RIEN sur .39** ; puis re-recette (points 2-5 du §4). Le md5
  affiché en méta devient l'empreinte du CONTENU (stable à config
  inchangée — log worker : « md5 contenu … ») ; l'en-tête
  « exporté le » porte, lui, l'heure du dernier GET d'export.

### 5. Points de vigilance

1. **Clé API de repli en dur dans worker_ubuntu.py (~ligne 211)** —
   constatée par le test E3 du lot (le scan est donc limité à la
   nouvelle section). PRÉEXISTANTE sur origin/main : elle échappe au
   hotfix 2026.11.25-B (« plus aucune clé API dans le dépôt »).
   Hors périmètre du présent lot — à traiter en lot dédié si l'exploitant
   le décide (retrait du repli, clé uniquement via config.json/env).
2. **Contrat API au tag exact** (protocole §3) : vérifié sur le code
   v0.24.1 Stable (identique au déployé — en-tête de l'export réel à
   l'appui). Si AzuraCast est mis à jour entre-temps, reverrouiller
   `ExportAction.php` au nouveau tag avant d'appliquer le lot.
3. **Rôle de la clé API** : l'export est un GET station-scoped ; la
   clé worker devrait suffire — **CONFIRMÉ au 1er passage du 22/12
   (HTTP 200, pas de 403)**.
4. **iframe** : page interne (pas de sandbox), hauteur
   `calc(100vh − 250px)`, src suffixée `?v=<md5-8>` (cache-buster).
5. **Déclencheur TEST « Lundi — C4 test 19h45-19h59 »** : il apparaît
   dans la grille (marqué TEST par le générateur) — cohérent avec le
   dossier du 22/12 ; il disparaîtra de l'affichage le jour où il
   sera nettoyé côté station.
6. **Station 6** : paramétrable (`sequences.station_id`) mais hors
   périmètre du lot (station 7 par défaut).
7. **Dénomination** : « serveur dédié OVH » partout dans le lot ; le
   vocabulaire « VPS » historique du code (SYNC_VPS_*,
   `automate__vps_OVH`, libellés sidebar) désigne la même machine —
   harmonisation éventuelle en lot dédié.

## Contexte antérieur (clos — détail dans `git log`)

- **Lot 2026.12.17-A OBS (player K53SC)** — CLOS, POUSSÉ : fix v2
  (`--quiet`, exit codes, garde fantôme, socket 30 s) déployé sur
  .37, recettes PASSÉES ; évolution UI monitoring reportée (cf.
  en-tête).
- **Lot 2026.12.17-A PROMO (promotion multi-heures piges→podcast)** —
  CLOS, POUSSÉ : recette 6/6 (dont garde-fou taille 19 Mo vs seuil 5)
  ; nettoyage fait le 20/12 ; la faiblesse « cache-buster
  piges-podcasts.js non incrémenté » a été CLOS par `597a54f`
  (v1→v2, contrôle au deploy). En observation : promotion nocturne,
  enquête crons/backup AzuraCast #2, épisode orphelin
  « GINETTE KOLINKA », nettoyage /tmp 50478 (worker + serveur dédié).
- **Lots 2026.12.10-A/B/C** — CLOS, POUSSÉS : timeouts scp/upload,
  extraction erreur ffmpeg ; **diagnostic FLAC (`ls -l` + `file`)
  EN ATTENTE de l'exploitant** → décidera du lot D.
- **21.4-a auto-purge RETIRED** — observation active (runs
  journaliers) ; bascule `execution` après 2-3 runs conformes.

## État Phase 21

- 21.1 FAIT · 21.3 FAIT · 21.2 CLOS · **21.4-a OBSERVATION ACTIVE** ·
  21.7 : P1 CLOSE · P2 VALIDÉE ; **lots 2026.11.30-A/30-B, 12.10-A/B/C,
  17-A OBS, 17-A PROMO : CLOS ET POUSSÉS** ; **lot 2026.12.22-A
  (onglet Séquences) : appliqué + déployé le 22/12, 1er passage en
  erreur 1292 → hotfix 2026.12.22-B LIVRÉ — application, re-recette
  et push EN ATTENTE** ; 21.5 mis de côté (jumeaux AzuraCast
  + fusion genres à cadrer) ; reste 21.6 (~2-3 j) ; 21.7 P3 (onglet
  « Fichier »), P4 ensuite.
- **Prochaines étapes** : (1) appliquer le hotfix 2026.12.22-B (git
  am → redémarrage worker .17 — RIEN sur .39 → re-recette §4/§4bis →
  push unique A+B) ; (2) `ls -l` + `file` sur
  les 6 FLAC en cause → lot D éventuel ; (3) **évolution UI
  monitoring** (onglet actif distinct par station — cadrage en lot
  dédié) ; (4) promotion nocturne + enquête crons/backup AzuraCast
  #2, épisode orphelin « GINETTE KOLINKA », /tmp 50478 ; (5) runs
  journaliers 21.4-a puis bascule execution ; (6) décision clé API
  en dur worker (§5.1) ; (7) jumeaux AzuraCast 27418 (21.5) ;
  (8) 21.7 P3, annexe A, P4 ; (9) 21.6.
