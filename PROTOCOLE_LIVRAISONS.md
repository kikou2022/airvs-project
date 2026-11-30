# PROTOCOLE DES LIVRAISONS — repo, patchs, déploiement

> **Gravé le 30/11/2026 à la demande de l'exploitant.** Ce fichier est dans
> le marbre : tous les agents IA et l'exploitant l'appliquent sans exception,
> sans le renégocier à chaque lot. Toute modification se fait par commit
> dédié, décidé par l'exploitant et mentionné au CR. Il se lit seul : c'est
> la référence unique, le CR renvoie à lui.

## 1. Les deux mondes — à ne jamais confondre

| Monde | Emplacement | Qui y écrit |
|---|---|---|
| **LA REPO** (dépôt git) | clone `~/Documents/Projets_2026/Projet_AIRVS/dashboard` | **UNIQUEMENT les patchs (`git am`)** — jamais une copie manuelle de fichier |
| **LA PRODUCTION** | Windows-39 (dashboard Flask) + dossier d'exécution du worker sur la pige | copie depuis la repo (script deploy) ou depuis `fichiers_a_deployer/` — puis **redémarrage du service** |

- La repo est la **source** ; la production est la **cible** du déploiement.
  Jamais l'inverse, jamais de copie de production vers la repo.
- **Un patch écrit déjà les fichiers aux bons emplacements de la repo et
  crée le commit.** Après `git am`, la repo est à jour : il ne reste QUE le
  déploiement vers les machines à faire.
- Le dossier d'exécution du worker (sur la pige) n'est **pas** la repo :
  c'est le répertoire depuis lequel le service tourne. Le localiser par
  `pgrep -af worker_ubuntu` (il montre la ligne de commande et son chemin).

## 2. Cycle standard d'une livraison — dans l'ordre, jamais raccourci

1. L'agent IA livre **un dossier de lot** : `git_commits/` (patchs),
   `fichiers_a_deployer/` (miroir production identique, mêmes md5),
   `CR_COURANT.md` (état final du CR), LISEZMOI, `CHECKSUMS.txt`, tests.
2. Exploitant : `git checkout main && git pull` (aligné sur GitHub).
3. `git am` des patchs **dans l'ordre** — les commits se créent **en local**,
   rien n'est publié. Un commit local n'est jamais définitif : tant que
   `git push` n'est pas fait, GitHub ne change pas.
4. Déploiement **depuis la repo** vers les machines + recette
   (`git reset --hard origin/main` si KO avant tout push).
5. Recette OK → **push unique** : tout part ensemble (code, CR, protocole).
   **Jamais de push avant la recette.**

## 3. Interdits figés

- **Jamais de copie manuelle de fichiers dans la repo** — les patchs font
  tout (créer/modifier/supprimer + commit).
- **Jamais de push avant la recette.**
- `config.json` jamais commité (hors suivi git ; gabarits `config.json.exemple`).
- Les dossiers de lot ne restent pas stockés sur la pige : tout contrôle se
  fait **sans eux** ; **aucun chemin de lot** dans une commande du CR.
- Empreintes en bloc `md5sum -c CHECKSUMS.txt`.
- Tout contrat API AzuraCast est vérifié **à la source du tag exact**
  (0.24.0) avant d'implémenter.
- Lecture **avant** écriture ; résolution sur les valeurs **d'AVANT** ;
  cache mapping auto-réparé (upsert).
- Pas de SHA nu dans un document : toujours « SHA + date + dernier commit
  poussé sur GitHub » ; jamais citer un SHA qui n'existe pas sur origin/main.

## 4. Format des commits — la simplicité est la règle

- **1 sujet = 1 commit.** Préfixes : `feat` / `fix` / `docs(cr)` / `chore`.
- Une livraison avec du code = **2 commits au maximum** :
  1 commit de code (feat/fix) + 1 commit du CR (docs(cr), règle n°10).
  Documentation seule (protocole, point d'application, gabarits) :
  **un seul commit docs suffit**, même s'il touche plusieurs fichiers de doc.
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
- Avant toute implémentation d'API : vérifier le contrat à la source du tag
  exact. Avant toute livraison : vérifier que la base citée existe bien sur
  origin/main.
- LISEZMOI standard (cycle §2), CR remplacé, CHECKSUMS md5 : la forme d'une
  livraison ne se discute plus.

## 6. Ce que le protocole a clos (pour mémoire)

- Fini les livraisons « fichiers à copier dans la repo » puis commits à la
  main : c'était la source des dérives dépôt/production (whitelist worker du
  25/11 jamais commitée, détectée le 30/11).
- Fini les commandes à deviner : le LISEZMOI contient le cycle complet, avec
  le test avant le push et l'annulation en une commande.
- Fini les protocoles divergents entre agents : ce fichier fait foi.
