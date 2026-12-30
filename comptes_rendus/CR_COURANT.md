# CR COURANT — projet AIRVS

> Fichier roulant : remplacé à chaque étape importante (jamais empilé).
> Historique complet : `git log -p -- comptes_rendus/CR_COURANT.md`.
> **Mis à jour : 30/12/2026 — lot « 2026.12.30-D » (docs : MISE_EN_PLACE +
> dénomination machines)** · base : c7f196f du 30/12/2026 = dernier commit
> poussé sur GitHub (lot 2026.12.30-C poussé) · installateur autocontenu,
> en attente d'application.

## Lot 2026.12.30-D (docs)

Nouveau `MISE_EN_PLACE.md` à la racine : carte des machines et
dénominations officielles, chaîne planning de bout en bout (dashboard →
export JSON → générateur → AzuraCast), prérequis par machine,
installation pas à pas (repo/worker .17, dashboard Windows-39, générateur
sur le serveur dédié OVH), fichiers de configuration, sécurité.

Dénomination fixée (application de la correction du 22/12/2026) : la
machine AzuraCast de production est le **serveur dédié OVH**
(`azuracast.2026.airvs.fr`, SSH port 2022) ; le « VPS » non qualifié des
CR historiques et du code (`SYNC_VPS_*`, `automate__vps_OVH`, « Shazam
(VPS) ») désigne cette même machine ; le **VPS OVH 1** (54.37.38.117 —
programmes.airvs.fr, piges, Shazam extérieur, miroir public) est une
machine distincte. En particulier, « Sur le VPS » du lot 30-C ci-dessous
= le serveur dédié OVH. Le renommage dans le code reste un lot dédié à
décider ; en attendant, règle de lecture dans `MISE_EN_PLACE.md` §1.1.

Docs seuls : aucun changement de code — pas de redémarrage worker, pas de
déploiement Windows-39. Après `git am` (installateur autocontenu), seule
la recette de lecture puis le push restent à faire.

## Application serveur du lot 2026.12.30-C (en attente)

La station 10 génère `planning_airvs10.liq` (au lieu de
`planning_station10.liq`), comme `planning_airvs6.liq` sur la 6. Le JSON
exporté garde son nom. Dashboard et worker inchangés : rien à redéployer.

Sur le serveur dédié OVH, dans cet ordre : copier le générateur ; le
lancer SANS `--reload` ; dans la 3e case de la station 10, remplacer le
nom dans la ligne `%include` ; enregistrer et redémarrer la 10 ;
supprimer l'ancien fichier.

## Points en cours

Station 10 : générateur + `%include` en test. Station 6 : encore sur son
script `.liq` historique. Mot de passe de base en clair dans
`worker_ubuntu.py` : à changer. Harmonisation du vocabulaire « VPS » dans
le code : lot dédié à décider (voir `MISE_EN_PLACE.md` §1.2).
