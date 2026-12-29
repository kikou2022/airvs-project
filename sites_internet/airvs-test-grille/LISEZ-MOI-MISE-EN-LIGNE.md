# AIRVS — Mise en ligne de la version 2 de airvs.fr

Package livré le 29/12/2026 — version **2.00** du site public.

---

## 1. Ce que contient ce package

| Fichier | Rôle | Corrections v2 |
|---|---|---|
| `index.html` | Le Direct | **Lecteur du direct + historique des titres réactivés** (section commentée en v1.01 — le script « now-playing/partage » tournait dans le vide) ; navigation interne sans `target="_blank"` ; meta description, favicon, Open Graph |
| `programme.html` | La Grille | Badge **EN DIRECT mobile corrigé** (n'apparaît plus sur les autres jours consultés) ; **échappement HTML des données de grille.json** (protection XSS) ; **notice « grille en construction »** quand la version active est vide ; meta timeRange de secours aligné (06:00→01:00) ; favicon + Open Graph |
| `contact.html` | Le Contact | **Fichier d'origine tronqué réparé** (coupé à 28044 octets en plein script : plus aucune validation ni envooi ne fonctionnaient, la soumission naviguait vers send-email.php brut) ; **envoi réel via fetch** (la v1 *simulait* l'envoi avec `Math.random()`) ; honeypot anti-spam |
| `send-email.php` | Traitement contact | **NOUVEAU** — validation serveur, assainissement anti-injection d'en-têtes, honeypot, réponse JSON |
| `404.html` | Erreurs | **NOUVEAU** — page 404 aux couleurs AIRVS |
| `.htaccess` | Apache OVH | **NOUVEAU** — charset UTF-8, ErrorDocument 404, cache navigateur, compression |
| `robots.txt` | SEO | **NOUVEAU** — autorise l'indexation, protège send-email.php |
| `favicon.png` (+ 32/256) | Identité | **NOUVEAU** — dérivé du bandeau visuel_site_trimestre.png |
| `grille.json` | Grille active | Export du dashboard (2 blocs mercredi — « Rentrée Octobre 2026 »). **Sera écrasé automatiquement** par chaque publication depuis le dashboard |
| `visuel_site_trimestre.png`, `AIRVS-partenaires_650x450.png`, `partenariat.html` | Visuels | Inchangés |

---

## 2. Architecture de publication (chaîne existante, à débloquer vers la prod)

La chaîne dashboard → site est déjà codée dans le dépôt `airvs-project` :

```
Dashboard (Grille éditoriale)                  airvs.fr (OVH mutualisé)
      │  « Publier » (bouton)                        ▲
      ▼                                     SFTP/FTPS push grille.json
taches_planifiees (SYNC_GRILLE_WEB) ──► worker_ubuntu.py
```

1. Le bouton **Publier** du dashboard (`blueprints/grille.py → /api/grille_editoriale/publier`) insère une tâche `SYNC_GRILLE_WEB` et écrit une copie locale de `grille.json` (PUBLISH_PATH).
2. Le worker (`worker_ubuntu.py → executer_sync_grille_web`) tire le JSON via `/api/grille_editoriale/grille.json` (token Bearer) et le pousse sur la cible.
3. Aujourd'hui seule la cible **`chantier`** est activée : `testprod.comlelievre.com/airvs-test-grille` (SFTP via la clé SSH du canal piges, VPS OVH 54.37.38.117).
4. La cible **`prod` (airvs.fr)** est déjà prévue dans le code, en commentaire — il suffit de la débloquer.

## 3. Étapes de mise en ligne recommandées

### Étape A — Téléverser la version 2 sur l'hébergement airvs.fr

Via le gestionnaire de fichiers OVH ou FileZilla (FTP-TLS), téléverser **tout le contenu de ce dossier** dans le dossier racine du domaine (`/www` ou `/public_html` selon l'offre) :

- Les 4 pages HTML, `grille.json`, les 2 PNG, `favicon*.png`
- `send-email.php`, `404.html`, `.htaccess`, `robots.txt`, `partenariat.html`

⚠️ Le `.htaccess` et le fichier existant sur le serveur : si un `.htaccess` est déjà présent, fusionner plutôt qu'écraser.

### Étape B — Créer les adresses e-mail OVH (2 minutes)

`send-email.php` a besoin de deux éléments dans le manager OVH (Outils → Emails) :

1. **`no-reply@airvs.fr`** (expéditeur technique) — OVH exige un expéditeur du domaine hébergé.
2. **`contact@airvs.fr`** (ou toute autre adresse) — destinataire des messages.

Puis ouvrir `send-email.php` et ajuster si besoin :
```php
$DESTINATAIRE = 'contact@airvs.fr';   // ← adresse de réception
$EXPEDITEUR   = 'no-reply@airvs.fr';  // ← compte/alias OVH
```

### Étape C — Débloquer la cible `prod` dans la chaîne de publication

C'est le seul développement à réaliser pour que le bouton « Publier » du dashboard mette à jour **airvs.fr** automatiquement. Trois petits changements :

**1. `airvs_worker/worker_ubuntu.py`** — décommenter et renseigner la cible prod :
```python
CIBLES_GRILLE_WEB = {
    "chantier": { ... },          # inchangé
    "prod": {
        "transport": "ftps",
        "host": "ftp.airvs.fr",           # hôte FTP OVH (voir manager OVH)
        "port": 21,
        "user": "<user_ftp_ovh>",        # identifiant FTP du domaine
        "password": "<mdp_ftp>",          # ou mieux : clé/vault du worker
        "remote_dir": "/www",            # racine du domaine
        "file_name": "grille.json",
    },
}
```

**2. `airvs_dashboard_v2/blueprints/grille.py`** — autoriser la cible :
```python
CIBLES_PUBLICATION_GRILLE = ('chantier', 'prod')   # au lieu de ('chantier',)
```
(en option : `GRILLE_PUBLISH_TARGET=prod` dans le `.env` du dashboard pour en faire la cible par défaut du bouton)

**3. Frontend dashboard (`static/js/modules/grille-editoriale.js`)** — le sélecteur de cible de publication : ajouter « prod » à l'interface si vous voulez choisir chantier/prod au clic.

> Conformément au protocole du dépôt : livrer ces changements via le canal habituel (patch git / installateur autocontenu, recette sur le chantier, puis push). Voir `PROTOCOLE_LIVRAISONS.md` du dépôt.

### Étape D — Recette et vérifications finales

- [ ] `airvs.fr` s'affiche — les 4 pages, favicon vert dans l'onglet
- [ ] Le lecteur du direct joue (testez le son) et l'historique des titres se remplit
- [ ] `airvs.fr/programme.html` affiche « Source : grille.json » en bas de page (badge vert)
- [ ] `airvs.fr/contact` : envoyer un message réel → reçu dans la boîte `contact@` (vérifier aussi le dossier spam)
- [ ] Page inexistante (ex: `airvs.fr/nimportequoi`) → page 404 AIRVS
- [ ] Depuis le dashboard : créer un bloc test sur un jour vide → **Publier (cible prod)** → vérifier qu'il apparaît sur `airvs.fr/programme.html` après rechargement
- [ ] Retirer le bloc test → republier → la grille est propre

## 4. Points d'attention

- **Contenu de la grille** : la version active « Rentrée Octobre 2026 » ne contient que 2 blocs (mercredi). Le site affichera la notice « grille en construction » tant qu'elle est vide — c'est voulu : renseignez la grille dans le dashboard puis publiez. La grille complète de secours intégrée (Focus Chanson Francophone, etc.) reste disponible dans `programme.html` si grille.json devient inaccessible.
- **Mise à jour du bandeau** : `visuel_site_trimestre.png` (2,4 Mo) est le bandeau toutes pages — le remplacer par trimestre suffira ; pensez à vider le cache navigateur (l'.htaccess met 1 semaine de cache sur les images).
- **PHP** : `send-email.php` n'a pas pu être exécuté dans l'environnement de préparation (pas de PHP) — sa syntaxe est vérifiée structurellement ; les fonctions utilisées (`mail()`, `filter_var`, `mb_substr`) sont standard OVH. Faites un test réel à l'étape D.
- **Le canal `chantier`** reste valable pour vos tests avant publication prod.
- **Pensez à l'HTTPS** : OVH fournit le SSL gratuit (Let's Encrypt) dans le manager — activez-le sur airvs.fr si ce n'est pas déjà fait.

## 5. Récapitulatif des tests effectués sur cette version

| Test | Résultat |
|---|---|
| Grille chargée depuis grille.json (fetch + fallback XHR) | ✔ console navigateur |
| Rendu desktop de la grille (7 jours, ligne nuit, légende) | ✔ capture |
| Vue mobile : onglets jours + timeline (blocs mercredi) | ✔ 2 blocs affichés |
| Badge EN DIRECT limité au jour réel (corrigé v2) | ✔ aucun badge erroné sur jour consulté ≠ aujourd'hui |
| Notice « grille en construction » si grille vide | ✔ affichée |
| Échappement XSS (titre `<img onerror>` injecté) | ✔ rendu en texte, 0 exécution |
| Lecteur direct + historique présents sur index.html | ✔ 2 iframes |
| Formulaire contact : validation, compteur, fetch (sans navigation) | ✔ message UI affiché, URL inchangée |
| Syntaxe des 4 pages + équilibrage balises script/body/html | ✔ Node + DOM |
| Réponses HTTP 200 des 12 fichiers servis | ✔ |
