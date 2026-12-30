#!/usr/bin/env python3
"""
generateur_planning.py v1.4 — stations airvs_2025 (6, production) et airvs_2025-3 (10, test)
La grille est lue dans le JSON exporté par le dashboard ; son champ "station" désigne la cible.
Clé API : fichier .env à côté du script (chmod 600), ligne AZURACAST_API_KEY=identifiant:secret

    sudo python3 generateur_planning.py --grille planning_station10.json --dry-run
    sudo python3 generateur_planning.py --grille planning_station10.json --reload
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import date, datetime
from html.entities import codepoint2name
from urllib.parse import quote
from zoneinfo import ZoneInfo

# slug : (identifiant AzuraCast, fichier chargé par le %include, production)
STATIONS = {
    "airvs_2025": (6, "planning_airvs6.liq", True),
    "airvs_2025-3": (10, "planning_airvs10.liq", False),
}
STATION = STATION_ID = FICHIER = PRODUCTION = None  # fixés par la grille
FUSEAU = ZoneInfo("Europe/Paris")

def charger_grille(chemin):
    """Lit et contrôle la grille JSON : ces valeurs sont insérées dans un script .liq."""
    global JOURS_FERIES, JOURS_EMISSION, SOURCES_AZURACAST, TOUJOURS, HORS_FERIE
    global EMISSION_PLAYLIST, EMISSION_DEBUT, EMISSION_FIN, EMISSION_JINGLE_FIN
    global EMISSION_ALIMENTATION, EMISSION_PLAGE, EMISSION_PLAGE_NUIT
    with open(chemin, encoding="utf-8") as f:
        g = json.load(f)
    if g.get("station") not in STATIONS:
        sys.exit(f"Station inconnue dans la grille : {g.get('station')!r}")
    global STATION, STATION_ID, FICHIER, PRODUCTION
    STATION = g["station"]
    STATION_ID, FICHIER, PRODUCTION = STATIONS[STATION]

    def texte(v, motif):
        if not isinstance(v, str) or not re.fullmatch(motif, v):
            sys.exit(f"Grille invalide, valeur refusée : {v!r}")
        return v

    nom = lambda v: texte(v, r"[a-z0-9_]{1,120}")
    jours = lambda l: [texte(j, r"[1-7]w") for j in l]
    heure = lambda v: texte(v, r"([01]\d|2[0-3]):[0-5]\d").replace(":", "h") + "m00s"

    def entrees(liste_):
        return [(jours(x["jours"]), [texte(c, r"[0-9hms\- ]|[0-9hms\- ]+(and [0-9hms\-]+)?")
                                     for c in x["creneaux"]],
                 texte(x["file"], r"live_concert|special"),
                 [(nom(n), bool(b) and g["filtrer_selections"]) for n, b in x["pistes"]])
                for x in liste_]

    e = g["emission"]
    JOURS_FERIES = [texte(d, r"\d{4}-\d\d-\d\d") for d in g["jours_feries"]]
    JOURS_EMISSION = jours(e["jours"])
    SOURCES_AZURACAST = [nom(n) for n in g["sources_azuracast"]]
    TOUJOURS, HORS_FERIE = entrees(g["toujours"]), entrees(g["hors_ferie"])
    EMISSION_PLAYLIST, EMISSION_JINGLE_FIN = nom(e["playlist"]), nom(e["jingle_fin"])
    EMISSION_DEBUT, EMISSION_FIN = (texte(e[k], r"\d{4}-\d\d-\d\d") for k in ("debut", "fin"))
    EMISSION_ALIMENTATION = heure(e["alimentation"])
    EMISSION_PLAGE = f"{heure(e['debut_diffusion'])}-{heure(e['fin_diffusion'])}"
    EMISSION_PLAGE_NUIT = f"{heure(e['nuit'])}-{heure(e['fin_diffusion'])}"

def liste(valeurs):
    return "[" + ", ".join(f'"{v}"' for v in valeurs) + "]"

def bloc_planning(nom, entrees):
    lignes = [f"{nom} = ["]
    blocs = []
    for jours, creneaux, file, pistes in entrees:
        items = ",\n".join(f'        ("{n}", {str(b).lower()})' for n, b in pistes)
        blocs.append(f'    ({liste(jours)},\n     {liste(creneaux)},\n     "{file}",\n     [\n{items}\n     ])')
    return "\n".join(lignes + [",\n".join(blocs), "]"])

def generer():
    valeurs = [
        ("emission_mary_playlist", EMISSION_PLAYLIST),
        ("emission_mary_date_start", EMISSION_DEBUT),
        ("emission_mary_date_end", EMISSION_FIN),
        ("emission_mary_jingle_fin", EMISSION_JINGLE_FIN),
        ("emission_mary_alimentation", EMISSION_ALIMENTATION),
        ("emission_mary_plage", EMISSION_PLAGE),
        ("emission_mary_plage_nuit", EMISSION_PLAGE_NUIT),
    ]
    return "\n".join(
        [f"# {FICHIER} — GÉNÉRÉ par generateur_planning.py, ne pas éditer à la main",
         "", f"blackout_dates = {liste(JOURS_FERIES)}", "",
         f"emission_mary_jours = {liste(JOURS_EMISSION)}"]
        + [f'{k} = "{v}"' for k, v in valeurs]
        + ["", bloc_planning("planning_toujours", TOUJOURS), "",
           bloc_planning("planning_hors_ferie", HORS_FERIE), ""])

def playlists_requises():
    noms = {n for e in TOUJOURS + HORS_FERIE for n, _ in e[3]}
    return sorted(noms | {EMISSION_PLAYLIST, EMISSION_JINGLE_FIN, *SOURCES_AZURACAST})

def controler_saisie():
    for d in JOURS_FERIES + [EMISSION_DEBUT, EMISSION_FIN]:
        date.fromisoformat(d)  # ValueError si la date est mal écrite
    if EMISSION_DEBUT > EMISSION_FIN:
        sys.exit("Émission : la date de début est après la date de fin.")
    if EMISSION_FIN < datetime.now(FUSEAU).date().isoformat():
        print("ATTENTION : la période de l'émission est terminée.", file=sys.stderr)

def nom_m3u(court):
    """Reproduit le nom de fichier d'AzuraCast (cleanUpVarName) à partir du short_name."""
    s = ""
    for c in f"playlist_{court}".lower():
        entite = codepoint2name.get(ord(c), "")
        # é -> e, ç -> c, œ -> o : AzuraCast garde la 1re lettre de l'entité HTML
        s += entite[0] if ord(c) > 127 and re.fullmatch("[A-Za-z]{2,}", entite) else c
    return quote(s, safe="").replace("%", "").replace("-", "_").replace(".", "_")

def controler_station(base, cle):
    """Le slug visé doit correspondre à l'identifiant attendu, sinon on ne touche à rien."""
    import requests
    r = requests.get(f"{base.rstrip('/')}/api/station/{STATION}",
                     headers={"X-API-Key": cle}, timeout=30)
    r.raise_for_status()
    trouve = r.json().get("id")
    if trouve != STATION_ID:
        sys.exit(f"{STATION} porte l'identifiant {trouve} et non {STATION_ID} : arrêt.")

def verifier_playlists(base, cle):
    import requests
    r = requests.get(f"{base.rstrip('/')}/api/station/{STATION}/playlists",
                     headers={"X-API-Key": cle}, timeout=30)
    r.raise_for_status()
    existantes = {}
    for p in r.json():
        if not p.get("is_enabled", True):
            continue  # pas de .m3u pour une playlist désactivée
        court = p.get("short_name") or p.get("name", "")
        existantes[nom_m3u(court)] = p.get("num_songs") or 0
    return [f"{n} : {'vide' if f'playlist_{n}' in existantes else 'absente ou désactivée'}"
            for n in playlists_requises() if not existantes.get(f"playlist_{n}")]

def chemin_volume():
    try:
        racine = subprocess.run(
            ["docker", "volume", "inspect", "azuracast_station_data", "-f", "{{.Mountpoint}}"],
            capture_output=True, text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        sys.exit("Volume 'azuracast_station_data' introuvable : lancez avec sudo ou précisez --output.")
    return os.path.join(racine, STATION, FICHIER)

def controle_liquidsoap():
    try:
        r = subprocess.run(
            ["docker", "exec", "-u", "azuracast", "azuracast", "liquidsoap", "--check",
             f"/var/azuracast/stations/{STATION}/config/liquidsoap.liq"],
            capture_output=True, text=True, timeout=600)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return False, str(exc)
    return r.returncode == 0, r.stdout + r.stderr

def soiree_en_cours():
    """Un redémarrage entre l'alimentation et la fin de l'émission viderait sa file."""
    t = datetime.now(FUSEAU)
    return t.isoweekday() <= 5 and "19:50" <= t.strftime("%H:%M") <= "22:40"

def charger_env():
    """Lit le .env placé à côté du script ; une variable déjà définie reste prioritaire."""
    chemin = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")
    if not os.path.exists(chemin):
        return
    with open(chemin, encoding="utf-8") as f:
        for ligne in f:
            ligne = ligne.strip()
            if ligne and not ligne.startswith("#") and "=" in ligne:
                nom, valeur = ligne.split("=", 1)
                os.environ.setdefault(nom.strip(), valeur.strip())

def lire_publication(args):
    """Mode publication (worker) : {"action": ..., "grille": {...}} sur l'entrée standard."""
    brut = sys.stdin.read(1_000_001)
    if len(brut) > 1_000_000:
        sys.exit("Demande trop volumineuse.")
    d = json.loads(brut)
    if d.get("action") not in ("verifier", "publier", "redemarrer"):
        sys.exit("Action inconnue.")
    t = tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8")
    with t:
        json.dump(d.get("grille"), t)
    args.grille = t.name
    args.dry_run = args.force = args.skip_check = args.reload = False
    args.output = None
    return d["action"]

def redemarrer(args):
    import requests
    requests.post(f"{args.api_base.rstrip('/')}/api/station/{STATION_ID}/backend/restart",
                  headers={"X-API-Key": args.api_key}, timeout=60).raise_for_status()
    print("Diffuseur redémarré.")

def main():
    charger_env()
    ap = argparse.ArgumentParser()
    ap.add_argument("--api-base", default=os.environ.get("AZURACAST_API_BASE", "http://127.0.0.1"), help="utiliser https://domaine si HTTPS forcé")
    ap.add_argument("--api-key", default=os.environ.get("AZURACAST_API_KEY"))
    ap.add_argument("--output", help="défaut : volume Docker des stations")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--skip-check", action="store_true", help="ne pas vérifier les playlists")
    ap.add_argument("--force", action="store_true", help="passer outre playlists manquantes et soirée en cours")
    ap.add_argument("--reload", action="store_true")
    ap.add_argument("--grille", help="JSON exporté par le dashboard")
    ap.add_argument("--publication", action="store_true", help="réservé au worker")
    args = ap.parse_args()
    action = None
    if args.publication:
        action = lire_publication(args)
    if not args.grille:
        sys.exit("--grille est obligatoire.")
    try:
        charger_grille(args.grille)
    finally:
        if action:
            os.unlink(args.grille)

    controler_saisie()
    contenu = generer()
    if args.dry_run:
        print(contenu)
        return
    if (not args.skip_check or args.reload) and not args.api_key:
        sys.exit("Clé API manquante (AZURACAST_API_KEY ou --api-key).")
    if args.api_key:
        controler_station(args.api_base, args.api_key)
    if args.reload and soiree_en_cours():
        if PRODUCTION and not args.force:
            sys.exit("Soirée d'émission en cours (19h50-22h40) : redémarrage refusé.")
        print("Attention : ce redémarrage vide la file de l'émission.")
    if not args.skip_check:
        problemes = verifier_playlists(args.api_base, args.api_key)
        for p in problemes:
            print("PROBLÈME :", p)
        if problemes and not args.force:
            sys.exit("Rien n'a été écrit.")

    if action == "verifier":
        print(f"Vérification réussie : {STATION} ({FICHIER}). Rien n'a été écrit.")
        return
    if action == "redemarrer":
        if PRODUCTION and soiree_en_cours():
            sys.exit("Soirée d'émission en cours (19h50-22h40) : redémarrage refusé.")
        redemarrer(args)
        return

    sortie = args.output or chemin_volume()
    existait = os.path.exists(sortie)
    if existait:
        shutil.copy2(sortie, sortie + ".bak")
    with open(sortie, "w", encoding="utf-8") as f:
        f.write(contenu)
    os.chmod(sortie, 0o644)
    ok, journal = controle_liquidsoap()
    if not ok:
        if existait:
            shutil.copy2(sortie + ".bak", sortie)
        sys.exit(f"Contrôle Liquidsoap en échec (ancien planning restauré s'il existait) :\n{journal}")
    print(f"Écrit et contrôlé : {sortie}")

    if args.reload:
        redemarrer(args)

if __name__ == "__main__":
    main()
