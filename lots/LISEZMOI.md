# LISEZMOI — Lot 2026.12.25-B **v2** — horloge 24 h + thème noir + garde générateur

> **Cette v2 REMPLACE le LISEZMOI v1 du lot** (et les 2 patchs v1 :
> générateur / dashboard séparés). La v1 contenait des erreurs de
> commandes et de consignes : chemins raccourcis « lot/ », état git
> supposé « non poussé » alors que les commits du 22/12 VENAIENT d'être
> poussés, consigne « cp du générateur » contraire au protocole §1 (la
> repo est le dossier de production du worker — aucune copie), pas de
> contrôle d'empreintes, annulation imprécise. **Chaque commande de ce
> LISEZMOI a été exécutée telle quelle** sur un dépôt témoin reconstruit
> à l'état exact de la repo (contrôles : cf. §10). Ne pas repartir de la
> v1.

## 0. Contenu du lot

| Fichier | Rôle |
|---|---|
| `git_commits/0001-feat-sequences-horloge-24h-theme-noir-garde-generateur.patch` | LE commit de code (générateur + worker + dashboard — 1 seul sujet, protocole §4) |
| `git_commits/0002-docs-cr-remplace-lot-2026.12.25-B-protocole-lisezmoi-verifies.patch` | commit docs : CR remplacé + amendement protocole §5 (LISEZMOI vérifiés mécaniquement) |
| `test_lot_20261225b.py` | recette 60 tests (H1–H9 générateur + W1–W4 worker), export .liq EMBARQUÉ — aucun fichier externe requis |
| `generateur_grille_sequences.py` | copie de contrôle du générateur v2026.12.25-B (le patch 0001 l'installe — NE PAS la copier à la main) |
| `grille_sequences_exemple_horloge.html` | aperçu visuel (données de recette, pas de production) |
| `CR_COURANT.md` | état final du CR (installé par le patch 0002) |
| `CHECKSUMS.txt` | empreintes md5 (contrôle : `md5sum -c`) |

## ① Contrôle des empreintes (avant tout)

```bash
cd <dossier du lot>          # ex. ~/Téléchargements/lot_2026.12.25-B_horloge_theme_noir
md5sum -c CHECKSUMS.txt      # → tout « OK », rien d'autre
```

## ② Contrôle de l'état de la repo (protocole §2.2)

```bash
cd ~/Documents/Projets_2026/Projet_AIRVS/dashboard
git checkout main && git pull
git log --oneline -3
```

Sortie **attendue** — les 3 commits du 22/12, DÉJÀ POUSSÉS (c'est la
base du lot) :
```
<sha> fix(sequences): date_export ISO -> DATETIME + md5 de contenu
<sha> docs(cr): CR remplace - lot 2026.12.22-A onglet Sequences
<sha> feat(dashboard): onglet Sequences - grille Liquidsoap en
```
`git status` : propre, SAUF éventuellement
`airvs_dashboard_v2/categories_radiodj.json` (modification locale
connue, hors périmètre — aucun patch du lot ne la touche).

**⚠️ Si vous aviez déjà appliqué les patchs v1 de ce lot** (l'ancien
LISEZMOI) : rien n'a été poussé les concernant, remettez la repo à
l'état GitHub avant de continuer :
```bash
git reset --hard origin/main
```

## ③ Application des patchs — dans l'ordre (protocole §2.3)

```bash
LOT=/chemin/vers/lot_2026.12.25-B_horloge_theme_noir   # ← à adapter UNE seule fois
git am "$LOT/git_commits/0001-feat-sequences-horloge-24h-theme-noir-garde-generateur.patch"
git am "$LOT/git_commits/0002-docs-cr-remplace-lot-2026.12.25-B-protocole-lisezmoi-verifies.patch"
```
→ 2 commits locaux, **rien n'est publié**. En cas d'accroche :
`git am --abort` puis reprendre au début du ③.

## ④ Tests hors-ligne — 60/60 attendus

```bash
python3 "$LOT/test_lot_20261225b.py"
```
→ dernière ligne : `RECETTE LOT 2026.12.25-B : OK`
(à lancer depuis la racine de la repo — les tests W lisent le worker
réel `airvs_worker/worker_ubuntu.py`).

## ⑤ Déploiement (protocole §1, repris MOT POUR MOT — rien d'autre)

1. **Redémarrer le worker sur .17** — la repo est son dossier de
   production : le `git am` a déjà mis à jour
   `airvs_worker/generateur_grille_sequences.py` et
   `airvs_worker/worker_ubuntu.py`. **AUCUNE copie de fichier à faire.**
2. **Déployer le dashboard** : lancer
   `airvs_dashboard_v2/deploy_dashboard_vers_windows.sh` depuis la repo
   (cible Windows-39 .39), puis relancer Flask comme d'habitude.
3. Passer à la recette ⑥.

Rappel protocole §1 : « Il n'existe aucun "dossier d'exécution" séparé
du dépôt. »

## ⑥ Recette (après déploiement)

1. Onglet « Séquences » → bouton « 🔄 Régénérer » → statut terminée.
   Log worker attendu :
   `[SEQUENCES] Générateur mis à jour (2026.12.22-A → 2026.12.25-B) — régénération du cache`
   puis `[SEQUENCES] Cache mis à jour : 102 déclencheurs…` — la grille
   **NOIRE en horloge 24 h** remplace l'ancienne dans l'iframe
   (c'est la **garde générateur** du lot : sans elle, le md5-skip
   aurait gardé l'ancienne grille claire en cache, le .liq source
   n'ayant pas changé).
2. Jours en toutes lettres (Lundi…Dimanche) : onglets, sélecteurs,
   tableau, export CSV.
3. **Second clic** « Régénérer » (sans changement du .liq) :
   `[SEQUENCES] Inchangé (md5 identique, générateur 2026.12.25-B) — cache conservé, aucune écriture`.
4. Ctrl+Shift+R : la grille sombre est servie depuis le cache.

## ⑦ Annulation — UNE commande (protocole §2.5)

```bash
git reset --hard origin/main
```
→ retour exact à GitHub (les 3 commits du 22/12 restent poussés),
puis redémarrer le worker et re-déployer Windows-39 depuis la repo.

## ⑧ Push unique — seulement si recette OK (protocole §2.5)

```bash
git push origin main
```
→ partent ensemble : le commit feat 25-B + le commit docs (CR +
protocole).

## ⑨ Nettoyage (protocole §3)

Supprimer le dossier du lot de la pige après recette + push : tout
contrôle se fait sans lui.

## 10. Contrôles exécutés mécaniquement avant cette livraison

| Contrôle | Résultat |
|---|---|
| `md5sum -c CHECKSUMS.txt` (contenu final du lot) | tout OK |
| `git am` des 2 patchs sur dépôt témoin reconstruit à l'état poussé (pré-lot-22 + les 3 patchs du 22/12) | OK, sans accroche |
| `python3 test_lot_20261225b.py` depuis la racine du témoin après `git am` | **60/60** |
| Chaque commande bash des sections ① à ⑧ : exécutée telle quelle (①④⑦ vérifiées en local ; ③ rejouée sur clone frais ; ②⑤⑧ : arguments vérifiés, chemins réels — commandes propres à la pige) | OK |
