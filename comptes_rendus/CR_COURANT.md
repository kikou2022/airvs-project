# CR COURANT — projet AIRVS

> Fichier roulant : remplacé à chaque étape importante (jamais empilé).
> Historique complet : `git log -p -- comptes_rendus/CR_COURANT.md`.
> **Mis à jour : 27/12/2026 — lot « 2026.12.27-A » (résilience SSH du
> monitoring player : garde « stopped », timeout journal 30 s +
> ConnectTimeout 8 s, option « ⛔ Arrêté » visible dans le sélecteur,
> rafraîchissements statut/journal décalés) — livré par INSTALLATEUR
> AUTOCONTENU, en attente d'application** · base : lots 25-B et 26-A
> APPLIQUÉS ET POUSSÉS (origin/main à jour) · Rédaction : session agent
> IA du 27/12.

## Dernière étape — Lot 2026.12.27-A : résilience SSH du monitoring player (onglet Pont Player)

### 0. Origine (27/12)

- Incident en deux temps sur l'onglet Pont Player :
  (1) `monitoring_assignment.json` portait `stream12: "stopped"`
  (arrêt volontaire, Option C) — la relance du player .30 depuis l'UI
  était impossible : le dropdown d'hôte n'affiche PAS l'état « arrêté »
  (aucune option sélectionnée → le navigateur montre le premier hôte,
  DELL, qui n'est PAS l'état réel), les boutons renvoient un « Stream
  arrêté » sec sans recette, et la route `/relancer_flux` construisait
  carrément `ssh None@None`. Correctif rapide manuel (PowerShell) :
  `stream12 → "dell"` → la relance du player .30 a fonctionné.
  (2) juste après, le journal du player affichait « ⚠ Timeout SSH
  (10s) » : le journalctl est lu par SSH avec un timeout subprocess de
  10 s non paramétrable, et la page rafraîchit statut ET journal 1,5 s
  après l'action — deux poignées de main SSH simultanées vers une
  machine alors chargée (démarrage du service : mpv, ALSA, DB), le tout
  sur un flux permanent (statut toutes les 15 s, flux toutes les 10 s —
  chaque appel ouvre une NOUVELLE session SSH ; l'OpenSSH de Windows ne
  fait pas de multiplexage).
- L'exploitant demande le lot de correctif conforme à la norme
  installateur autocontenu (§5).

### 1. Contenu livré — 2 commits (1 fix + 1 docs(cr), protocole §4)

| Fichier | Nature |
|---|---|
| `airvs_dashboard_v2/utils.py` | `_ssh_debian3` / `_ssh_generic` : timeout **paramétrable** (10 s par défaut) ; **`ConnectTimeout=8`** dans la commande ssh (un hôte injoignable échoue VITE avec le message propre de ssh, distinguable du timeout global) ; le message de timeout cite le délai ET l'hôte — plus de « Timeout SSH (10s) » brut |
| `airvs_dashboard_v2/blueprints/player.py` | journal du player lu avec **timeout=30** (journalctl sur machine chargée pouvait dépasser 10 s → « ⚠ Timeout SSH (10s) » juste après une relance RÉUSSIE) ; **garde « stopped »** sur `relancer_flux` (avant : `ssh None@None`) ; message « Stream arrêté » **actionnable** (« réactivez-le via le sélecteur d'hôte du panneau monitoring ») ; `PLAYER_BP_VERSION = "2026.12.27-A"` (marqueur du lot) |
| `airvs_dashboard_v2/static/js/modules/pont-player.js` | statut puis journal **décalés** après une action (1500/4000 ms) et après un changement de flux (2000/4500 ms) — plus de poignées de main SSH concurrentes sur une machine chargée ; option **« ⛔ Arrêté (aucun hôte) »** toujours construite dans le dropdown et sélectionnée quand l'assignment est « stopped » ; libellés de bascule adaptés (arrêt pur vs stop-and-replace) ; libellé volume testé au préfixe |
| `airvs_dashboard_v2/index.html` | `pont-player.js ?v=1 → ?v=2` (cache-buster — le navigateur ne servira plus l'ancien JS) |

### 2. Pourquoi ça marche

- La relance sur un stream « stopped » dit désormais exactement quoi
  faire (le sélecteur d'hôte) — plus jamais d'édition manuelle du JSON ;
  l'option « ⛔ Arrêté » affiche l'état RÉEL dans le dropdown (fin de la
  confusion du 27/12 : le dropdown montrait DELL alors que l'assignment
  était « stopped »).
- Journal à 30 s + ConnectTimeout 8 s : un journalctl lent sur une
  machine qui vient de relancer son service passe ; un hôte réellement
  injoignable est signalé en 8 s avec le message de ssh (et non plus le
  timeout brut du subprocess).
- Rafraîchissements décalés : plus jamais deux SSH simultanés vers la
  même machine juste après une action.

### 3. Tests hors-ligne — 31/31 PASS (rejoués sur témoin)

`test_lot_20261227a.py` (embarqué dans l'installateur — stdlib seule,
aucun réseau, aucun module externe : la repo de la pige n'a pas
flask/dotenv) : **V1-V3** versions (marqueur du lot ; générateur
2026.12.26-A et WORKER_VERSION 2026.12.25-B inchangés — aucun fichier
worker modifié) · **C1** config réelle du dépôt (Debian 3 =
sebastien@192.168.1.30) · **S1-S6** helpers SSH réels de utils.py
(extraction texte + instrumentation : signature timeout,
ConnectTimeout=8, `min(8, timeout)`, message « Timeout SSH (30s) —
user@host … », passthrough des défauts) · **P0-P6** helpers player
réels avec la VRAIE config MONITORING_STREAMS extraite de config.py
(assignment « stopped » → config minimale ; hosts réels dell/k53sc ;
message actionnable ; transmission du timeout ; fallback du fichier
d'assignment absent) · **R1-R3** routes (garde dans relancer_flux, plus
de `None@None`, journal timeout=30, les 28 routes du blueprint toujours
là) · **J1-J7** frontend (rafraîchissements décalés 1500/4000 et
2000/4500, option « ⛔ Arrêté », libellés bascule, polling 15 s intact,
cache-buster ?v=2, libellé volume au préfixe) · **N1** non-régression
26-A (iframe Séquences toujours doublée).

### 4. Livraison — installateur autocontenu (norme §5)

- **`installe_lot_20261227A.sh`** : UN fichier contenant les 2 patchs
  git + la recette 31 tests ; `bash installe_lot_20261227A.sh` fait tout
  (contrôle md5 interne, nettoyage d'une session git am interrompue le
  cas échéant, git am des 2 commits — LOCAUX, rien n'est poussé —,
  recette depuis la racine de la repo). Ré-exécutable sans risque
  (2ᵉ passage : lot détecté, recette seule). md5 publié dans le chat.
- Prérequis : lot 2026.12.26-A appliqué (le contrôleur vérifie le
  générateur 2026.12.26-A et le marqueur PLAYER_BP_VERSION, il refuse
  sinon avec un message explicite). Annulation : `git reset --hard
  HEAD~2` (retire les 2 commits du lot 27-A uniquement).

### 5. Déploiement et recette (protocole §1/§2)

1. **AUCUN redémarrage du worker .17** : le lot ne touche AUCUN fichier
   `airvs_worker/` (le git am ne fait qu'avancer la repo — le worker
   tourne en place, rien ne change pour lui).
2. Déployer le dashboard : `airvs_dashboard_v2/deploy_dashboard_vers_windows.sh`
   puis relancer Flask sur .39 (utils.py, player.py, pont-player.js,
   index.html).
3. Recette navigateur (Ctrl+Shift+R d'abord — pont-player.js ?v=2) :
   onglet « Pont Player » → (a) dropdown hôte de stream12 : « DELL
   .30 » ET « ⛔ Arrêté (aucun hôte) » listés, la valeur affichée =
   l'état réel ; (b) « 🔄 Redémarrer le player » → alert de succès →
   journal rafraîchi à +4 s SANS « ⚠ Timeout SSH » ; (c) bascule
   « ⛔ Arrêté » → « DELL .30 » → service démarré + assignment réécrit
   par l'UI (plus jamais à la main) ; (d) sur un stream arrêté :
   libellé volume « Arrêté ».
4. Push : `git push origin main` — les 2 commits du lot 27-A partent
   seuls (25-B et 26-A sont déjà poussés).

### 6. Points de vigilance

1. Worker non modifié : WORKER_VERSION 2026.12.25-B et
   VERSION_GENERATEUR 2026.12.26-A inchangés — l'appariement
   worker/dashboard reste en place (aucune garde de déploiement jouée).
2. `categories_radiodj.json` : modification locale non commitée
   (dossier 22/12) — toujours hors périmètre, aucun patch du lot ne la
   touche.
3. Le lot rend la page RÉSILIENTE, il ne change pas la machine cible :
   si des timeouts persistent AU REPOS (hors relance), investiguer
   .30 (charge, sshd : UseDNS, MaxStartups) — le nouveau message cite
   désormais l'hôte et le délai accordé, ce qui distinguera « connexion
   impossible » (échec ssh à 8 s) de « machine lente » (timeout à 30 s).
4. `monitoring_assignment.json` reste le fichier de vérité (édité à la
   main le 27/12 : stream12 → dell) — depuis ce lot, l'UI le réécrit
   proprement via `/api/monitoring/switch` dans les deux sens
   (host ↔ stopped).

## Contexte antérieur (clos — détail dans `git log`)

- **Lots 2026.12.25-B et 2026.12.26-A** : appliqués, recettes OK,
  POUSSÉS — origin/main à jour (base du présent lot).
- Incident livraison 25-26/12 (dossier multi-fichiers incomplet sur la
  pige + session git am interrompue) : clos par la norme installateur
  autocontenu (§5).
- Lot 22/12-A + hotfix 22/12-B (onglet Séquences) : poussés le 25/12.
- Lots 2026.12.10-A/B/C, 2026.12.17-A : clos, poussés. Diagnostic FLAC :
  en attente exploitant. 21.4-a auto-purge : observation active.
  Vigilance clé API worker ~ligne 211 : lot dédié.

## État Phase 21

- 21.1 FAIT · 21.3 FAIT · 21.2 CLOS · **21.4-a OBSERVATION ACTIVE** ;
  lots 11.30, 12.10, 12.17, 22/12, 25-B, 26-A : clos/poussés ;
  **lot 27-A LIVRÉ (installateur) — application, déploiement, recette
  puis push EN ATTENTE** ; 21.5 mis de côté ; reste 21.6 (~2-3 j) ;
  21.7 P3/P4.
- **Prochaines étapes** : (1) `bash installe_lot_20261227A.sh` →
  déploiement §5 → recette → push ; (2) diagnostic FLAC → lot D
  éventuel ; (3) évolution UI monitoring (le présent lot couvre la
  résilience SSH ; les demandes d'affichage restent ouvertes) ;
  (4) promotion nocturne, enquête crons/backup AzuraCast #2, orphelin
  « GINETTE KOLINKA », /tmp 50478 ; (5) runs 21.4-a puis bascule
  execution ; (6) décision clé API worker ; (7) jumeaux AzuraCast
  27418 (21.5) ; (8) 21.7 P3, annexe A, P4 ; (9) 21.6.
