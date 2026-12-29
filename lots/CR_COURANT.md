# CR COURANT — projet AIRVS

> Fichier roulant : remplacé à chaque étape importante (jamais empilé).
> Historique complet : `git log -p -- comptes_rendus/CR_COURANT.md`.
> **Mis à jour : 25/12/2026 (soir) — lot « 2026.12.25-B » (horloge 24 h +
> thème sombre Bootstrap + garde générateur) : LIVRÉ EN PATCHS v2, EN
> ATTENTE d'application par l'exploitant (git am + déploiement + recette
> + push)** · les 3 commits du lot 22/12 (onglet Séquences + hotfix
> date_export) SONT POUSSÉS — ils forment la base du présent lot ·
> **Amendement protocole §5 : LISEZMOI vérifiés mécaniquement avant
> livraison (commit docs du présent lot)**, cf. §2 · Rédaction : session
> agent IA du 25/12.

## Dernière étape — Lot 2026.12.25-B : horloge 24 h, thème sombre, garde générateur (onglet Séquences)

### 0. Origine (25/12)

- Suite au 1ᵉʳ déploiement de l'onglet Séquences (lot 22/12, poussé),
  l'exploitant demande : (1) les noms de jours écrits ENTIÈREMENT ;
  (2) des info-bulles explicites sur les horaires affichés, dans les
  trois modes d'affichage ; (3) finaliser l'intégration Bootstrap SANS
  fond blanc — fond noir inversé comme les autres pages du dashboard ;
  (4) reprise sur le fichier générateur fourni en pièce jointe. Le rendu
  « horloge 24 h en tranches » avait été validé en maquette le matin
  même (lot 2026.12.25-A, non commité — donnée d'entrée).

### 1. Contenu livré — 2 commits (1 feat + 1 docs(cr), protocole §4)

| Fichier | Nature |
|---|---|
| `airvs_worker/generateur_grille_sequences.py` | v2026.12.25-B — vue HORLOGE (cadran en tranches / anneaux / lignes), thème sombre Bootstrap autonome (aucun CDN), jours entiers, info-bulles explicites, familles enrichies (code/picto/groupe/desc) |
| `airvs_worker/worker_ubuntu.py` | GARDE GÉNÉRATEUR : le md5-skip compare AUSSI la clé `meta 'generateur'` du cache à `VERSION_GENERATEUR` — un cache écrit par une ancienne version du générateur est RÉGÉNÉRÉ même si le .liq source n'a pas changé ; `SELECT source_md5, meta` ; méta `generateur` stockée à l'UPSERT ; `_version_generateur()` (import sans effet de bord) ; `WORKER_VERSION 2026.12.25-B` |
| `airvs_dashboard_v2/config.py` | `WORKER_VERSION_ATTENDUE = 2026.12.25-B` |
| `airvs_dashboard_v2/blueprints/sequences.py` | `_page_message` sombre (#0F172A / #E2E8F0) |
| `airvs_dashboard_v2/index.html` | iframe `#seq-iframe` : fond `#fff` → `#0f172a` |
| `PROTOCOLE_LIVRAISONS.md` | amendement §5 (voir §2) |

### 2. L'incident LISEZMOI — et le correctif structurel (demande exploitant : « trouve définitivement un moyen de corriger cela »)

- Le LISEZMOI v1 du lot contenait des erreurs de commandes et de
  consignes : chemins raccourcis « lot/ » (le dossier réel étant
  `lot_2026.12.25-B_horloge_theme_noir`), état git supposé « 3 commits
  non poussés » alors qu'ils VENAIENT d'être poussés, consigne « cp du
  générateur dans airvs_worker/ » CONTRAIRE au protocole §1 (la repo est
  le dossier de production du worker — le git am suffit, aucune copie),
  absence du contrôle d'empreintes et d'une annulation en une commande,
  test lançable depuis un dossier ambigu.
- **Correctif structurel (amendement protocole §5, présent lot)** :
  tout LISEZMOI est désormais vérifié MÉCANIQUEMENT avant livraison —
  les commandes exécutables hors pige sont exécutées telles quelles sur
  un dépôt témoin reconstruit à l'état de départ cité (git apply --
  check, git am, tests rejoués) ; les chemins cités existent réellement
  ; l'état git de départ devient une commande de contrôle avec sortie
  attendue. La v2 du LISEZMOI du présent lot est la première à passer ce
  contrôle (vérificateur rejoué : 0 erreur, recette 60/60).
- **Constat associé, corrigé dans le même lot** : sans la garde
  générateur, le md5-skip aurait conservé l'ANCIENNE grille claire en
  cache (le .liq source ne changeant pas à config stationnaire) — la
  recette « Régénérer → grille sombre » aurait échoué. C'est en
  rédigeant le contrôle mécanique que le piège a été détecté.

### 3. Tests hors-ligne — 60/60 PASS (rejoués sur témoin)

`test_lot_20261225b.py` (dossier du lot, export .liq de recette
EMBARQUÉ — aucun fichier externe, aucun réseau, aucune base réelle) :
H1–H9 générateur (version, horloge 3 modes, Bootstrap réel sans CDN,
jours entiers aux 4 points d'usage, info-bulles, familles, API
inchangée, CLI --verifier/-o/--json, rétro-compatibilité des vues du lot
22) + **W1–W4 worker** (garde : régénération quand la version du
générateur diffère, skip quand tout est identique, `_version_generateur()`
renvoie 2026.12.25-B, méta `generateur` stockée dans l'UPSERT).

### 4. Déploiement et recette (protocole §1/§2, repris mot pour mot)

- Déploiement : ① redémarrage du worker .17 (la repo est son dossier de
  production — le git am a déjà tout mis à jour, AUCUNE copie) ;
  ② `deploy_dashboard_vers_windows.sh` + relance Flask sur .39 ;
  ③ recette. Rien d'autre.
- Recette : « 🔄 Régénérer » → log « [SEQUENCES] Générateur mis à jour
  (2026.12.22-A → 2026.12.25-B) — régénération du cache » puis
  « Cache mis à jour : 102 déclencheurs… » — la grille NOIRE en horloge
  remplace l'ancienne dans l'iframe ; jours en toutes lettres ;
  2ᵉ clic → « Inchangé (md5 identique, générateur 2026.12.25-B) — cache
  conservé, aucune écriture » ; Ctrl+Shift+R ; KO simulé : `git reset
  --hard origin/main` + redémarrages. Push unique ensuite.

### 5. Points de vigilance

1. `categories_radiodj.json` : modification locale non commitée (dossier
   22/12) — hors périmètre, aucun patch du lot ne la touche.
2. `WORKER_VERSION` (worker) et `WORKER_VERSION_ATTENDUE` (dashboard)
   montent ENSEMBLE à 2026.12.25-B : redémarrer le worker APRÈS le git
   am et AVANT de servir la nouvelle page (l'appariement des versions
   reste le garde-fou de déploiement).
3. Le md5 comparé reste celui du CONTENU du .liq (hotfix 22/12-B
   inchangé) : la garde générateur s'y AJOUTE sans le modifier.
4. La v1 du lot (LISEZMOI erroné + 2 patchs séparés générateur /
   dashboard, sans garde) est REMPLACÉE par la v2 : si des patchs v1
   avaient déjà été appliqués, `git reset --hard origin/main` avant
   d'appliquer la v2 (rien n'avait été poussé).

## Contexte antérieur (clos — détail dans `git log`)

- **Lot 22/12-A + hotfix 22/12-B (onglet Séquences)** : POUSSÉS le
  25/12 (recette 55/55, md5-skip réel vérifié) — base du présent lot.
- 2026.12.25-A (maquette horloge) : donnée d'entrée du présent lot, non
  commitée.
- Lots 2026.12.10-A/B/C, 2026.12.17-A OBS/PROMO : clos, poussés.
  Diagnostic FLAC (`ls -l` + `file`) et évolution UI monitoring : en
  attente exploitant. 21.4-a auto-purge : observation active (runs
  journaliers conformes). Vigilance clé API worker ~ligne 211 : lot
  dédié à décider.

## État Phase 21

- 21.1 FAIT · 21.3 FAIT · 21.2 CLOS · **21.4-a OBSERVATION ACTIVE** ;
  lots 11.30, 12.10, 12.17, 22/12 : clos/poussés ; **lot 2026.12.25-B
  : LIVRÉ EN PATCHS v2 — application, déploiement, recette et push EN
  ATTENTE** ; 21.5 mis de côté ; reste 21.6 (~2-3 j) ; 21.7 P3/P4.
- **Prochaines étapes** : (1) appliquer le lot 2026.12.25-B (checkout
  main → pull → git am 0001+0002 → redémarrage worker → deploy
  Windows-39 → recette §4 → push unique) ; (2) diagnostic FLAC → lot D
  éventuel ; (3) évolution UI monitoring ; (4) promotion nocturne,
  enquête crons/backup AzuraCast #2, orphelin « GINETTE KOLINKA »,
  /tmp 50478 ; (5) runs 21.4-a puis bascule execution ; (6) décision
  clé API worker ; (7) jumeaux AzuraCast 27418 (21.5) ; (8) 21.7 P3,
  annexe A, P4 ; (9) 21.6.
