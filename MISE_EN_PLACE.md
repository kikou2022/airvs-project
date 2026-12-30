# MISE EN PLACE — chaîne dashboard → worker → planning → AzuraCast

> Document de référence pour la mise en place de la chaîne « planning » :
> édition de la grille dans le dashboard, export JSON, génération du script
> Liquidsoap et application sur les stations AzuraCast (6 = production,
> 10 = test). Créé le 30/12/2026 (lot 2026.12.30-D, docs). Il se lit avec
> `PROTOCOLE_LIVRAISONS.md` (cycle des livraisons, déploiement §1) et
> `comptes_rendus/CR_COURANT.md` (état courant). Les chemins et valeurs
> cités ici viennent du code de la repo : en cas de divergence, le code
> fait foi et le présent document se corrige par lot.

## 1. Machines — carte et dénominations officielles

La chaîne fait vivre plusieurs machines de rôles très différents, et le
vocabulaire historique du projet y a semé une confusion durable : le mot
« VPS » a désigné, selon les époques et les fichiers, des machines
différentes. La correction de dénomination enregistrée au CR du 22/12/2026
fait référence, et le tableau ci-dessous fixe la carte complète, avec pour
chaque machine les identifiants techniques tels qu'ils apparaissent dans le
code — ce sont eux qui ne trompent jamais (cibles SSH, URL, adresses).

| Machine | Désignation officielle | Identifiants techniques (trouvés dans le code) | Rôle |
|---|---|---|---|
| OVH | **Serveur dédié OVH** | SSH `sebastien@azuracast.2026.airvs.fr` port 2022 (`AZURA_SSH_HOST`, `ssh_host` des config.json) ; API `https://azuracast.2026.airvs.fr` | AzuraCast #1 en Docker (stations 6, 7, 10), volume `azuracast_station_data`, générateur de planning ; instance podcasts AzuraCast #2 (`web.podcast.2026.airvs.fr`, section `azuracast2` du worker) |
| OVH | **VPS OVH 1** | SSH `ubuntu@54.37.38.117` port 22, par clé (`VPS_OVH1_SSH_HOST`) ; `programmes.airvs.fr`, `pige.airvs.fr`, `miroir.db.airvs.fr` | App « Programmes », stockage des piges, réception Shazam extérieur, miroir public, cible « chantier » de `SYNC_GRILLE_WEB` ; liquidsoap TTS v4 / stream6 (cf. `scripts_monitoring/k53sc`) |
| LAN studio | **Pige (.17)** — Ubuntu studio | Dossier repo `~/Documents/Projets_2026/Projet_AIRVS/dashboard/` ; service systemd `airvs-worker` | La repo git EST la production du worker (PROTOCOLE §1) ; le worker exécute les tâches AzuraCast (il a internet, contrairement au dashboard) |
| LAN studio | **Windows-39 (.39)** | `C:\airvs_dashboard_v2\` ; Flask port 5000 ; `http://192.168.1.39:5000` | Dashboard (RadioDJ local) — **sans internet**, choix assumé : les appels à l'API AzuraCast passent par le worker |
| LAN studio | **Debian (.30)** | MySQL `192.168.1.30:3306` (bases `airvs_dashboard`, `radiodb`) ; `http://192.168.1.30/airvs_mirror/` | MySQL central (grilles, tâches, compteurs), miroir local |

Le poste de monitoring K53SC (192.168.1.37, stream6, cf.
`scripts_monitoring/k53sc/`) complète la carte mais ne fait pas partie de la
chaîne planning ; il n'est mentionné que pour fixer le décor.

### 1.1 Règle de lecture du mot « VPS » (correction du 22/12/2026)

Le CR du 22/12/2026 a enregistré : « la machine AzuraCast de production est
un **SERVEUR DÉDIÉ OVH SPÉCIFIQUE** et non un "VPS OVH" », et précisé que le
vocabulaire « VPS » historique du code (`SYNC_VPS_*`, `automate__vps_OVH`,
libellés « Shazam (VPS) ») désigne **cette même machine**. Cette correction
n'a jamais été propagée dans le code : le présent lot l'applique comme
**règle de lecture**, sans renommage (voir §1.2). En pratique :

- un « VPS » **non qualifié** — dans les CR historiques, les libellés
  `SYNC_VPS_*`, `automate__vps_OVH`, « Shazam (VPS) » — désigne le
  **serveur dédié OVH** ;
- une référence **explicite** à `54.37.38.117`, « VPS OVH 1 »,
  `programmes.airvs.fr` ou `pige.airvs.fr` désigne le **VPS OVH 1**, qui
  est une machine distincte ;
- en particulier, « **Sur le VPS** … copier le générateur » dans le lot
  2026.12.30-C signifie : **sur le serveur dédié OVH** (c'est la seule
  machine où l'opération est physiquement possible : le générateur écrit
  dans le volume Docker `azuracast_station_data` et le `%include` s'édite
  dans l'admin AzuraCast).

### 1.2 Harmonisation du code — lot dédié restant

Les noms historiques restent tels quels dans le code tant qu'un lot dédié
n'a pas tranché leur renommage (variables `SYNC_VPS_*`, dossier
`automate__vps_OVH`, libellés de la sidebar). Le renommage n'est pas
mécanique : il faut statuer cas par cas, car certaines occurrences « VPS »
désignent réellement le VPS OVH 1 (`VPS_OVH1_SSH_HOST` et tout le canal
piges, par exemple) et d'autres le serveur dédié. Point à confirmer lors de
ce lot : le dossier `automate__vps_OVH/` est cité par la correction du
22/12 comme désignant le serveur dédié, mais son contenu (`tts_v4.liq`,
stream6 côté `k53sc`) pointe vers l'infrastructure du VPS OVH 1 — c'est à
l'exploitant de fixer la vérité de terrain avant tout renommage. En
attendant, la règle de lecture du §1.1 suffit à éviter les erreurs de
déploiement.

## 2. La chaîne planning de bout en bout

La grille d'antenne naît dans le dashboard, voyage sous forme de JSON,
devient un script Liquidsoap sur le serveur dédié OVH, puis est prise en
compte par la station visée. Six étapes, aucune copie cachée :

```
Dashboard (.39)          Exploitant              Serveur dédié OVH
─────────────────        ──────────────          ──────────────────────────────
grille (JSON versionné   export du JSON          generateur_planning.py
 dans airvs_planning,    planning_station10.json   + .env + JSON (même dossier)
 blueprints/planning.py) ──────── scp ────────►  sudo python3 generateur…
                                                   │ contrôle slug↔id (API locale)
                                                   │ vérifie les playlists requises
                                                   │ écrit <volume>/<slug>/planning_airvsN.liq
                                                   │ liquidsoap --check (conteneur)
                                                   ▼
                                                  %include (config de la station)
                                                   │ --reload : POST backend/restart
                                                   ▼
                                                  antenne (station 6 prod / 10 test)
```

1. **Édition** : la grille se saisit dans l'onglet Programmation avancée du
   dashboard (stations 6 production et 10 test). Elle est un JSON versionné
   en base (`airvs_planning`, MySQL du Debian .30) ; tant qu'aucune version
   n'est enregistrée, le brouillon `planning_station6.json` embarqué dans
   `blueprints/` est lu.
2. **Export** : le dashboard exporte la grille en JSON
   (`planning_station10.json` pour la 10) ; à cette étape **rien n'est
   envoyé au serveur** — le dashboard n'a pas d'internet et c'est voulu.
3. **Transfert** : copie manuelle (scp) du triplet `generateur_planning.py`
   + `.env` + JSON exporté, dans le **même dossier** du serveur dédié OVH
   (`~/scripts_radio` à ce jour).
4. **Génération** : `sudo python3 generateur_planning.py --grille
   planning_station10.json [--dry-run | --reload]`. Le script contrôle la
   grille (motifs stricts : valeurs insérées dans un `.liq`), vérifie que
   le slug visé porte bien l'identifiant attendu (6 = `airvs_2025`,
   10 = `airvs_2025-3`), vérifie les playlists requises via l'API locale
   (`http://127.0.0.1`, header `X-API-Key`), puis écrit le fichier dans le
   volume Docker (`docker volume inspect azuracast_station_data`), avec
   sauvegarde `.bak`.
5. **Contrôle et sécurité** : avant de considérer l'écriture comme bonne,
   le générateur lance `liquidsoap --check` **dans le conteneur** sur la
   config complète de la station ; en cas d'échec, l'ancien planning est
   restauré depuis le `.bak` et rien ne part à l'antenne.
6. **Reload** : `--reload` poste
   `/api/station/{slug}/backend/restart`. Une garde refuse le redémarrage
   du lundi au vendredi de 19h50 à 22h40 (fenêtre de l'émission : un
   redémarrage viderait sa file) pour la station en production (la 6) ;
   pour la 10 (test) il affiche un avertissement et continue. `--force`
   passe outre, en connaissance de cause.

Les stations cibles sont figées dans le générateur (`STATIONS`, v1.3) :
`airvs_2025` → identifiant 6, fichier `planning_airvs6.liq`, production ;
`airvs_2025-3` → identifiant 10, fichier `planning_airvs10.liq`, test. Le
champ `station` du JSON exporté désigne la cible : c'est lui qui décide où
le résultat est écrit.

## 3. Prérequis par machine

Avant toute installation, chaque machine doit offrir le minimum suivant.
Rien n'est exotique : Python 3 standard, une dépendance `requests`, Docker
côté AzuraCast, MySQL central joignable.

- **Serveur dédié OVH** : AzuraCast #1 en Docker (volume
  `azuracast_station_data` présent), Python 3 avec le module `requests`
  (`apt install python3-requests` ou équivalent), droits `sudo` pour
  `docker volume inspect` / `docker exec`, accès API local
  `http://127.0.0.1` (utiliser `--api-base https://azuracast.2026.airvs.fr`
  si l'accès local est fermé).
- **Pige (.17)** : git, Python 3 (stdlib + `pymysql`, `gspread`,
  `paramiko` selon modules chargés), service systemd `airvs-worker`,
  accès MySQL vers `192.168.1.30`, clés SSH en place vers le serveur
  dédié OVH (port 2022) et le VPS OVH 1 (port 22).
- **Windows-39** : Python 3 avec `flask`, `pymysql`, `python-dotenv`,
  dossier `C:\airvs_dashboard_v2\` avec son `.env`, MySQL du Debian .30
  joignable — et **pas d'internet**, conformément au choix d'architecture.
- **Debian (.30)** : MySQL actif avec les bases `airvs_dashboard` et
  `radiodb`, nginx pour le miroir local.

## 4. Installation pas à pas

### 4.1 Repo et worker (pige .17)

La repo est la production du worker : il n'existe aucun dossier
d'exécution séparé (PROTOCOLE §1, vérifié par `pgrep -af worker_ubuntu`).
La « mise en place » se résume donc à aligner la repo et redémarrer le
service. Dans l'ordre : `git checkout main && git pull` ; appliquer les
patchs du lot avec `git am` (ou `bash installe_lot_<lot>.sh` pour les lots
livrés en installateur autocontenu) ; puis `sudo systemctl restart
airvs-worker` — c'est le seul redémarrage nécessaire, aucune recopie. Le
contrôle se fait par `pgrep -af worker_ubuntu` (chemin attendu : la repo)
et par la lecture du journal du service.

### 4.2 Dashboard (Windows-39)

Le dashboard est la **seule** cible de déploiement externe de la repo :
depuis la pige, lancer `airvs_dashboard_v2/deploy_dashboard_vers_windows.sh`,
qui copie vers le montage `/mnt/win_dashboard_v2/` (→ `C:\airvs_dashboard_v2\`),
vérifie les MD5 post-copie, les cache-busters JS, nettoie les fichiers
obsolètes et garde une sauvegarde rotative (3 max). Sur Windows ensuite :
vérifier que `C:\airvs_dashboard_v2\.env` existe, relancer `python app.py`,
contrôler `http://192.168.1.39:5000` et recharger le navigateur avec
Ctrl+Shift+R. À noter : le déploiement n'écrase **jamais**
`monitoring_assignment.json` (état runtime du sélecteur « Monitoring par »).

Première installation seulement : créer `config.json` à partir de
`config.json.exemple` (sheets Google, section `azuracast`) et le `.env`
(connexion MySQL du Debian .30). Ces deux fichiers vivent localement sur
Windows et ne sont jamais commités.

### 4.3 Générateur de planning (serveur dédié OVH)

Le générateur vit dans la repo (`airvs_planning/generateur_planning.py`,
v1.3) mais s'exécute sur le serveur dédié OVH, à côté de son `.env` et du
JSON exporté (même dossier, `~/scripts_radio` à ce jour). Mise en place ou
mise à jour, dans l'ordre :

1. Copier `generateur_planning.py` depuis la repo vers ce dossier (scp).
2. Vérifier le `.env` : ligne `AZURACAST_API_KEY=identifiant:secret`,
   permissions `chmod 600`. La clé est créée dans l'admin AzuraCast #1 par
   un compte super-admin de la station visée.
3. Tester **sans toucher à l'antenne** :
   `sudo python3 generateur_planning.py --grille planning_station10.json --dry-run`
   (imprime le `.liq` produit, n'écrit rien).
4. Écriture contrôlée :
   `sudo python3 generateur_planning.py --grille planning_station10.json`
   (écrit le fichier, contrôle Liquidsoap dans le conteneur, restaure le
   `.bak` si échec).
5. Prise en compte à l'antenne : même commande avec `--reload` en plus.

Options utiles : `--skip-check` (ne pas vérifier les playlists),
`--force` (passer outre playlists manquantes et soirée en cours),
`--output` (écrire ailleurs que dans le volume),
`--api-base` / `--api-key` (surcharge ponctuelle du `.env`).

**Cas particulier du lot 2026.12.30-C** (renommage
`planning_station10.liq` → `planning_airvs10.liq`, aligné sur la 6) : sur
le serveur dédié OVH, dans cet ordre — copier le générateur ; le lancer
**sans** `--reload` ; dans la 3e case de la station 10 (admin AzuraCast),
remplacer le nom dans la ligne `%include` ; enregistrer et redémarrer la
10 ; supprimer l'ancien fichier du dossier station. Le JSON exporté garde
son nom. Dashboard et worker sont inchangés : rien à redéployer.

## 5. Fichiers de configuration

Les secrets vivent localement sur chaque machine, jamais dans la repo.
Le tableau suivant fixe ce que contient chaque fichier, où il vit, et avec quel statut git.

| Fichier | Machine | Statut git | Contenu |
|---|---|---|---|
| `.env` du générateur | Serveur dédié OVH (à côté du script) | Hors git | `AZURACAST_API_KEY=identifiant:secret` — `chmod 600` obligatoire |
| `config.json` (dashboard) | Windows-39 (`C:\airvs_dashboard_v2\`) | Hors git (gabarit `config.json.exemple`) | sheets Google, section `azuracast` (base_url, api_key `<MASQUÉ>`, ssh port 2022, sshfs), stations |
| `.env` (dashboard) | Windows-39 | Hors git | `DB_HOST/DB_USER/DB_PASSWORD/DB_NAME` (MySQL du Debian .30) |
| `config.json` (worker) | Pige .17 (à côté de `worker_ubuntu.py`) | Hors git (gabarit `airvs_worker/config.json.exemple`) | `azuracast` (#1), `azuracast2` (podcasts, `upload_taille_max_mo`), `sequences` (`station_id`, `auto_regen_actif`) |
| JSON de grille exporté | Dashboard puis serveur dédié OVH | Hors git (état) | `planning_station6.json` / `planning_station10.json` |
| `monitoring_assignment.json` | Windows-39 | État runtime, jamais écrasé par le déploiement | sélecteur « Monitoring par » du panneau |
| `planning_airvs6.liq` / `planning_airvs10.liq` | Serveur dédié OVH (volume Docker `azuracast_station_data`) | Générés | **Ne jamais éditer à la main** (régénérés par le générateur, `.bak` automatique) |

## 6. Cycle d'une modification (rappel)

Le cycle de livraison est celui du `PROTOCOLE_LIVRAISONS.md` §2, qui fait
foi ; rappel de l'ordre, jamais raccourci : patchs du lot appliqués par
`git am` (ou installateur autocontenu `bash installe_lot_<lot>.sh`) ;
redémarrage du worker sur la pige (il lit la repo en place) ;
`deploy_dashboard_vers_windows.sh` + relance Flask sur Windows-39 si le
lot touche le dashboard ; recette ; puis **push unique** — jamais de push
avant la recette, et `git reset --hard origin/main` pour annuler. Pour un
lot touchant le planning, la recette minimum est donnée au §4.3 (dry-run,
puis écriture contrôlée, puis reload hors fenêtre d'émission).

## 7. Sécurité

Trois principes structurent la chaîne, tous vérifiables dans le code.
D'abord, **aucun secret dans la repo** : `config.json` hors suivi git
(gabarits `*.exemple` uniquement), `.env` hors git, clé API AzuraCast
préférée via variable d'environnement (`AIRVS_AZURA_API_KEY`, prioritaire
sur le config.json du worker). Ensuite, **lecture avant écriture** : le
générateur contrôle le slug↔identifiant avant de toucher quoi que ce soit
(`controler_station`), vérifie les playlists requises, et le contrôle
Liquidsoap précède toute validation de l'écriture (rollback `.bak`).
Enfin, **clé à périmètre minimal** : la clé utilisée par le générateur est
créée par un compte super-admin de la station visée (constat du 30/12 : la
clé de la station 10 répond 200 sur
`/api/station/10/playlists` avec le header `X-API-Key`).

Points en attente, déjà enregistrés au CR : le mot de passe MySQL figure
en clair dans `worker_ubuntu.py` (à changer), et l'harmonisation du
vocabulaire « VPS » dans le code reste un lot dédié (§1.2).

## 8. État actuel (au 30/12/2026)

La situation de la chaîne planning au moment de ce lot, reprise du CR
courant : le lot 2026.12.30-C est poussé sur GitHub (code + CR), mais son
application côté serveur reste à faire — copie du générateur v1.3 sur le
serveur dédié OVH, bascule de la ligne `%include` de la station 10 vers
`planning_airvs10.liq`, suppression de l'ancien fichier (§4.3). La station
10 fonctionne en test avec générateur + `%include` ; la station 6, en
production, est encore sur son script `.liq` historique et ne basculera
sur le générateur qu'après validation de la 10. Le dashboard expose
l'onglet Programmation avancée pour les deux stations ; le worker et le
dashboard n'ont rien à redéployer pour le présent lot (docs seuls).

## 9. Références

- `PROTOCOLE_LIVRAISONS.md` — cycle des livraisons, architecture de
  déploiement (§1), interdits figés (§3).
- `comptes_rendus/CR_COURANT.md` — état courant, remis à jour à chaque lot.
- `airvs_planning/generateur_planning.py` (v1.3) — le générateur.
- `airvs_dashboard_v2/blueprints/planning.py` — grille côté dashboard ;
  `airvs_dashboard_v2/deploy_dashboard_vers_windows.sh` — déploiement
  Windows-39.
- `airvs_worker/worker_ubuntu.py` — worker de la pige (service systemd
  `airvs-worker`), cibles SSH et canaux piges/podcasts.
