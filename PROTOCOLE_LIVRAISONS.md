# PROTOCOLE DES LIVRAISONS — repo, patchs, déploiement

> **Gravé le 30/11/2026 à la demande de l'exploitant ; recalé le même soir
> sur l'architecture réelle (mise au point exploitant, §1).** Ce fichier
> est dans le marbre : tous les agents IA et l'exploitant l'appliquent sans
> exception, sans le renégocier à chaque lot. Toute modification se fait
> par commit dédié, décidé par l'exploitant et mentionné au CR. Il se lit
> seul : c'est la référence unique, le CR renvoie à lui.

## 1. L'architecture — une seule source : la repo

Dépôt git sur la pige (.17) : `~/Documents/Projets_2026/Projet_AIRVS/dashboard/`

- **La repo EST le dossier de production du worker** : le service exécute
  **en place** `airvs_worker/worker_ubuntu.py` directement depuis la repo
  (preuve : `pgrep -af worker_ubuntu` →
  `/usr/bin/python3 /home/sebastien/Documents/Projets_2026/Projet_AIRVS/dashboard/airvs_worker/worker_ubuntu.py`).
  Après `git am`, **le worker n'a besoin que d'un redémarrage** — aucune
  recopie.
- **`airvs_dashboard_v2/` est la source du déploiement vers Windows-39
  (.39)** : recopie par `deploy_dashboard_vers_windows.sh` depuis la repo,
  puis redémarrage Flask. C'est l'**unique** copie vers une machine
  externe.
- Même logique pour les autres dossiers du projet, tous dans la repo :
  `airvs_mirror`, `programmes-vps`, `scripts_monitoring` — pas de copies
  successives, pas de dossiers parallèles (choix de l'exploitant depuis
  l'origine du dépôt git : éviter les erreurs de copies).
- **GitHub** : la publication (`git push`) — après recette uniquement.
- « Déployer » se résume donc à : ① redémarrer le worker (il lit la repo) ;
  ② lancer le script deploy vers Windows-39 + redémarrage Flask ; ③
  recette. **Il n'existe aucun « dossier d'exécution » séparé du dépôt.**

## 2. Cycle standard d'une livraison — dans l'ordre, jamais raccourci

1. L'agent IA livre **un dossier de lot** : `git_commits/` (patchs
   `format-patch`), `CR_COURANT.md` (état final du CR), LISEZMOI,
   `CHECKSUMS.txt`, tests. **Plus aucun dossier de fichiers à copier dans
   la repo** (les livraisons antérieures à ce protocole pouvaient contenir
   `fichiers_a_deployer/` — supprimé du standard par la mise au point du
   30/11).
2. Exploitant : `git checkout main && git pull` (aligné sur GitHub).
3. `git am` des patchs **dans l'ordre** — les commits se créent **en
   local**, rien n'est publié. Un commit local n'est jamais définitif :
   tant que `git push` n'est pas fait, GitHub ne change pas.
4. Déploiement + recette (cf. §1) : redémarrage worker, script deploy
   Windows-39 + redémarrage Flask, recette.
5. Recette OK → **push unique** : tout part ensemble (code, CR,
   protocole). Recette KO → `git reset --hard origin/main`, puis
   redémarrage du worker et re-déploiement Windows-39 depuis la repo
   (l'annulation ramène tout à l'état GitHub). **Jamais de push avant la
   recette.**

## 3. Interdits figés

- **Jamais de copie manuelle de fichiers dans la repo** — les patchs font
  tout (créer/modifier/supprimer + commit).
- **Jamais de push avant la recette.**
- `config.json` jamais commité (hors suivi git ; gabarits
  `config.json.exemple`).
- Les dossiers de lot ne restent pas stockés sur la pige : tout contrôle se
  fait **sans eux** ; **aucun chemin de lot** dans une commande du CR.
- Empreintes en bloc `md5sum -c CHECKSUMS.txt`.
- Tout contrat API AzuraCast est vérifié **à la source du tag exact**
  (0.24.0) avant d'implémenter.
- Lecture **avant** écriture ; résolution sur les valeurs **d'AVANT** ;
  cache mapping auto-réparé (upsert).
- Pas de SHA nu dans un document : toujours « SHA + date + dernier commit
  poussé sur GitHub » ; jamais citer un SHA qui n'existe pas sur
  origin/main.

## 4. Format des commits — la simplicité est la règle

- **1 sujet = 1 commit.** Préfixes : `feat` / `fix` / `docs(cr)` / `chore`.
- Une livraison avec du code = **2 commits au maximum** : 1 commit de code
  (feat/fix) + 1 commit du CR (docs(cr), règle n°10). Documentation seule
  (protocole, point d'application, gabarits) : **un seul commit docs
  suffit**, même s'il touche plusieurs fichiers de doc.
- Sujet court (≤ 72 caractères, sans accents), corps en puces courtes.
  **Le détail vit dans CR_COURANT.md, jamais dans le message de commit.**
- `CR_COURANT.md` est roulant : **remplacé** à chaque étape importante,
  jamais empilé ; son commit est toujours séparé de tout commit de code.
- Séries longues exceptionnelles interdites (le rattrapage 21.2, 9 patchs,
  ne doit pas se reproduire).

## 5. Rôle des agents IA

- Livrer **toujours** en patchs `git format-patch` — jamais en fichiers à
  copier dans la repo ; jamais en bundle.
- Un agent qui ne peut pas pousser (pas de credential) livre des patchs :
  c'est l'exploitant qui applique et pousse — **une seule écriture possible
  de la repo : `git am` chez l'exploitant**.
- **L'architecture de déploiement est celle du §1** : un agent qui rédige
  des instructions de déploiement la reprend mot pour mot, sans inventer
  de dossiers d'exécution ni de copies (leçon du 30/11 : le protocole
  initial supposait un dossier d'exécution séparé — faux, corrigé le soir
  même par l'exploitant avec `pgrep` à l'appui).
- Avant toute implémentation d'API : vérifier le contrat à la source du
  tag exact. Avant toute livraison : vérifier que la base citée existe
  bien sur origin/main.
- LISEZMOI standard (cycle §2), CR remplacé, CHECKSUMS md5 : la forme
  d'une livraison ne se discute plus.
- **LISEZMOI vérifiés mécaniquement avant livraison (ajout du 25/12/2026,
  à la demande de l'exploitant : « trouve définitivement un moyen de
  corriger cela »)** : chaque commande du LISEZMOI exécutable hors pige
  (empreintes md5, `git apply --check` des patchs sur un dépôt témoin
  reconstruit à l'état de départ cité, tests du lot rejoués) est exécutée
  TELLE QUELLE avant livraison ; les commandes propres à la pige (git am,
  push, redémarrages) voient leurs arguments vérifiés — fichiers du lot
  présents, chemins complets (jamais de raccourci « lot/ ») ; l'état git
  de départ est énoncé en commande de CONTRÔLE avec la sortie attendue,
  jamais en supposition figée ; le déploiement est repris mot pour mot
  du §1 (le worker lit la repo en place — aucun « cp » à inventer). Un
  LISEZMOI non vérifié ne part pas.
- **LIVRAISON PAR INSTALLATEUR AUTOCONTENU (ajout du 26/12/2026, norme
  validée par l'exploitant)** : chaque lot est livré sous forme d'UN
  SEUL script bash embarquant physiquement les patchs git du lot + la
  recette de tests (heredocs + md5 internes) — l'exploitant exécute
  `bash installe_lot_<lot>.sh` et rien d'autre. Le script : vérifie ses
  propres empreintes, nettoie une session `git am` interrompue
  (`.git/rebase-apply` — le `git reset --hard` ne le fait PAS, cause de
  l'incident du 26/12), contrôle la base (commit/état requis), applique
  les patchs (LOCAUX — rien n'est poussé), rejoue la recette depuis la
  racine de la repo, et est RÉ-EXÉCUTABLE sans risque (2ᵉ passage :
  lot détecté, recette seule). Le md5 de l'installateur est publié dans
  le chat avec le fichier ; le dossier multi-fichiers + LISEZMOI
  téléchargeable pièce par pièce est ABOLI (cause des incidents 25-26/12 :
  fichier oublié, copie périmée, dossier jamais extrait). L'installateur
  est testé AVANT envoi sur une simulation de l'état exact de la pige
  (base requise + 2 passages). Le CR du lot reste la documentation de
  référence (commit docs).

## 6. Ce que le protocole a clos (pour mémoire)

- Fini les livraisons « fichiers à copier dans la repo » puis commits à la
  main : c'était la source des dérives dépôt/production (whitelist worker
  du 25/11 jamais commitée, détectée le 30/11).
- Fini les copies successives vers des dossiers de production parallèles :
  la repo EST la production worker ; Windows-39 est la seule cible de
  déploiement (script deploy).
- Fini les commandes à deviner : le LISEZMOI contient le cycle complet,
  avec le test avant le push et l'annulation en une commande.
- Fini les protocoles divergents entre agents : ce fichier fait foi.
