# CR COURANT — projet AIRVS

> Fichier roulant : remplacé à chaque étape importante (jamais empilé).
> Historique complet : `git log -p -- comptes_rendus/CR_COURANT.md`.
> **Mis à jour : 26/12/2026 — lot « 2026.12.26-A » (ergonomie de lecture
> de la grille : séparation des lignes, détourage des cadrans, fenêtre
> doublée) — livré par INSTALLATEUR AUTOCONTENU, en attente
> d'application** · base : lot 25-B appliqué localement (non poussé —
> les 2 commits 25-B + les 2 commits 26-A partiront ENSEMBLE au push ·
> les 3 commits du 22/12 sont poussés) · Rédaction : session agent IA
> du 26/12.

## Dernière étape — Lot 2026.12.26-A : ergonomie de la grille Séquences

### 0. Origine (26/12)

- Recette 25-B PASSÉE côté exploitation (cadran + tableau OK avec les
  données réelles). Avant le push, l'exploitant demande trois retouches
  de lecture : (1) séparation visuelle de chaque ligne de séquence dans
  chaque mode ; (2) détourage des cadrans par un cercle bien marqué ;
  (3) hauteur de la fenêtre d'affichage de la grille AU MOINS DOUBLÉE
  (ne plus dépendre de l'ascenseur du navigateur). Même message :
  l'exploitant VALIDE l'installateur autocontenu comme norme de
  livraison des lots à venir.

### 1. Contenu livré — 2 commits (1 feat + 1 docs(cr), protocole §4)

| Fichier | Nature |
|---|---|
| `airvs_worker/generateur_grille_sequences.py` | v2026.12.26-A — **séparation des lignes** : filets renforcés (var(--ligne2)) + zébrure alternée (une ligne sur deux) sur journée, patron de l'heure, tableau et horloge « lignes horaires » ; maille semaine doublée (2 px) ; **détourage** : cercle extérieur bien marqué (r 237) + cercle du moyeu (r 120) en mode cadran, cercle r 242 + graduations dégagées (r 254) en mode anneaux (anneaux compactés pas 13) ; VERSION_GENERATEUR 2026.12.26-A |
| `airvs_dashboard_v2/index.html` | iframe `#seq-iframe` : hauteur DOUBLÉE — `calc(100vh - 250px)` → `calc(200vh - 500px)`, `min-height` 480 → 960 px |
| `PROTOCOLE_LIVRAISONS.md` | amendement §5 : la livraison d'un lot devient un INSTALLATEUR AUTOCONTENU (1 fichier, 1 commande) — remplace le dossier multi-fichiers + LISEZMOI |

### 2. La garde générateur joue (pourquoi la recette marchera)

Le cache .17 a été écrit par le générateur 2026.12.25-B (méta
`generateur`). Au premier « Régénérer » après redémarrage du worker,
le md5-skip détecte `2026.12.25-B ≠ 2026.12.26-A` → régénération
complète (log « Générateur mis à jour (2026.12.25-B → 2026.12.26-A) »)
→ la grille avec filets/zébrures/cercles remplace l'actuelle dans
l'iframe doublée. Second clic : « Inchangé (md5 identique, générateur
2026.12.26-A) ».

### 3. Tests hors-ligne — 68/68 PASS (rejoués sur témoin)

`test_lot_20261226a.py` (embarqué dans l'installateur — export .liq de
recette intégré, aucun fichier externe) : H1–H9 + W1–W4 = recette 25-B
inchangée aux versions près (la non-régression est re-testée à chaque
lot) + **E1–E8** : filets/zébrures journée (E1), maille semaine (E2),
patron heure (E3), tableau (E4), horloge lignes avec piste teintée
(E5), cercles cadran r 237/r 120 (E6), cercle anneaux r 242 +
graduations r 254 + pas 13 (E7), iframe doublée `calc(200vh - 500px)`/
960 px (E8). Contrôle visuel (captures des 7 vues) : cercles confirmés
cadran + anneaux, filets confirmés partout, zébrure vérifiée aux styles
calculés et au pixel.

### 4. Livraison — installateur autocontenu (nouvelle norme)

- **`installe_lot_20261226A.sh`** : UN fichier contenant les 2 patchs
  git + la recette 68 tests ; `bash installe_lot_20261226A.sh` fait
  tout (contrôle md5 interne, nettoyage d'une session git am
  interrompue le cas échéant, git am des 2 commits — LOCAUX, rien n'est
  poussé —, recette depuis la racine de la repo). Ré-exécutable sans
  risque (2ᵉ passage : lot détecté, recette seule). md5 publié dans le
  chat.
- Prérequis : lot 25-B appliqué (le contrôleur refuse sinon, message
  explicite). Annulation : `git reset --hard` à l'état d'avant-lot
  (les 2 commits 25-B restent, non poussés).

### 5. Déploiement et recette (protocole §1/§2)

1. Redémarrer le worker .17 (repo = dossier de production, le git am a
   déjà mis à jour le générateur — AUCUNE copie).
2. `deploy_dashboard_vers_windows.sh` + relance Flask sur .39
   (index.html : iframe doublée).
3. Recette navigateur : onglet « Séquences » → « 🔄 Régénérer » →
   log worker « Générateur mis à jour (2026.12.25-B → 2026.12.26-A) »
   → grille actualisée dans la fenêtre DOUBLÉE ; vérifier : filets
   entre lignes (journée/patron/tableau/lignes horaires), cercles de
   détourage (cadran + anneaux) ; 2ᵉ clic → « Inchangé (md5
   identique, générateur 2026.12.26-A) ».
4. Push unique : les 4 commits (25-B feat+docs, 26-A feat+docs)
   partent ENSEMBLE (`git push origin main`) une fois la recette OK.

### 6. Points de vigilance

1. WORKER_VERSION reste 2026.12.25-B : le worker n'est PAS modifié par
   ce lot (seuls générateur + index.html changent) — l'appariement
   worker/dashboard reste apparié ; seul VERSION_GENERATEUR monte à
   2026.12.26-A (c'est lui qui déclenche la régénération du cache).
2. `categories_radiodj.json` : modification locale non commitée (dossier
   22/12) — toujours hors périmètre, aucun patch du lot ne la touche.
3. La hauteur doublée de l'iframe se combine avec l'ascenseur propre de
   la page (barre de défilement DANS la fenêtre), pas avec une page
   dashboard étirée : le chrome du dashboard reste visible.

## Contexte antérieur (clos — détail dans `git log`)

- **Lot 2026.12.25-B (horloge 24 h + thème sombre + garde générateur)** :
  APPLIQUÉ sur la pige (recette exploitation OK — base du présent lot),
  NON POUSSÉ — pousse avec le présent lot.
- Lot 22/12-A + hotfix 22/12-B (onglet Séquences) : POUSSÉS le 25/12.
- Incident livraison 25-26/12 (dossier multi-fichiers incomplet sur la
  pige + session git am interrompue) : clos par la norme installateur
  autocontenu (§5 amendé) — l'installateur 25-B a été validé par
  l'exploitant puis exécuté avec succès.
- Lots 2026.12.10-A/B/C, 2026.12.17-A : clos, poussés. Diagnostic FLAC,
  évolution UI monitoring : en attente exploitant. 21.4-a auto-purge :
  observation active. Vigilance clé API worker ~ligne 211 : lot dédié.

## État Phase 21

- 21.1 FAIT · 21.3 FAIT · 21.2 CLOS · **21.4-a OBSERVATION ACTIVE** ;
  lots 11.30, 12.10, 12.17, 22/12 : clos/poussés ; **lot 25-B appliqué
  (non poussé) · lot 26-A LIVRÉ (installateur) — application,
  déploiement, recette puis push unique des 4 commits EN ATTENTE** ;
  21.5 mis de côté ; reste 21.6 (~2-3 j) ; 21.7 P3/P4.
- **Prochaines étapes** : (1) `bash installe_lot_20261226A.sh` →
  déploiement §5 → recette → push unique ; (2) diagnostic FLAC → lot D
  éventuel ; (3) évolution UI monitoring ; (4) promotion nocturne,
  enquête crons/backup AzuraCast #2, orphelin « GINETTE KOLINKA »,
  /tmp 50478 ; (5) runs 21.4-a puis bascule execution ; (6) décision
  clé API worker ; (7) jumeaux AzuraCast 27418 (21.5) ; (8) 21.7 P3,
  annexe A, P4 ; (9) 21.6.
