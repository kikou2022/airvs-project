#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Générateur de grille de visualisation des séquences — AIRVS 2025-2 (AzuraCast)
==============================================================================

Analyse un script Liquidsoap de séquences OU l'EXPORT COMPLET de la station
(liquidsoap_airvs_2025-2.liq exporté par AzuraCast — détection automatique)
et produit une page HTML AUTONOME (aucune dépendance, aucun accès réseau,
aucun CDN) qui visualise :

  - la SEMAINE  : matrice jours x heures de présence des séquences ;
  - la JOURNÉE  : timeline 24 h, une lane par séquence (fenêtres et instants) ;
  - l'HEURE     : « patron de l'heure » (créneaux récurrents :07 / :15 / :30 /
                  :37 / :43 / :50...), heure concrète sélectionnée, et CHAÎNE de
                  pistes de chaque séquence (ordre réel d'enfilement
                  pick_random_and_push, priorité haute/basse, playlist, rôle
                  jingle/sélection/virgule, nombre de pistes si --m3u-dir) ;
  - le TABLEAU  : inventaire complet des déclencheurs (prédicat, jours, chaîne).

SUR UN EXPORT COMPLET (.liq de la station), la page ajoute :

  - la CHAÎNE AUDIO complète, de la sortie Icecast vers les sources : DJ live,
    TOP HORAIRE (superposition smooth_add), relais du mercredi (flux distant),
    requêtes, échelle des 7 files de séquences, et ROTATION GÉNÉRALE AutoDJ
    (source next_song servie par l'API interne « nextsong » d'AzuraCast :
    playlists planifiées côté interface — poids et plannifications en base,
    hors du fichier .liq — la liste des playlists non consommées, dont
    musique_globale / musique_nuit, est mise en évidence) ;
  - la lane ROTATION en fond de journée + les déclencheurs TOTH (19 pushs
    horaires 06h→00h, override mercredi 21h/22h) et le RELAIS mercredi
    (schedule_switch 06h00–23h30) dans toutes les vues ;
  - l'INVENTAIRE des 200+ sources playlist_* : mode, consommation par les
    séquences / le TOTH / libres (candidates rotation, réserve mercredi).

Utilisation :
    python3 generateur_grille_sequences.py sequence_HORAIRE_v1.9.14.liq
    python3 generateur_grille_sequences.py liquidsoap_airvs_2025-2.liq
    python3 generateur_grille_sequences.py script.liq -o grille.html \
        --m3u-dir /var/azuracast/stations/airvs_2025-2/playlists
    python3 generateur_grille_sequences.py script.liq --verifier
    python3 generateur_grille_sequences.py script.liq --json donnees.json

Options :
    fichier.liq            script Liquidsoap à analyser (argument principal)
    -o, --output           fichier HTML produit (défaut : grille_sequences_airvs.html)
    --m3u-dir DIR          répertoire playlists/ de la station (OPTIONNEL : comptage
                           des pistes de chaque playlist_*.m3u -> badges
                           « N titres » / « 0 » / « absent » dans les chaînes).
                           Utile exécuté sur le VPS ou avec une copie locale.
    --titre TITRE          titre de la page (défaut : Grille des séquences — AIRVS 2025-2)
    --verifier            n'écrit rien : contrôle le parsage et affiche le rapport
    --json FICHIER         exporte aussi les données brutes en JSON (débogage)

Méthode :
    0. Détecte l'export complet (blocs # startcustomconfig(...)) : les séquences
       sont lues dans custom_config_pre_fade, le TOP HORAIRE dans
       custom_config_pre_live, le relais/sortie/réglages dans le corps exporté.
    1. Extrait les déclencheurs thread.when(predicate.activates({P}, fun() -> F(args))).
    2. Évalue chaque prédicat minute par minute sur les 7 jours. Sous-ensemble
       Liquidsoap couvert : jours Nw (0w/7w = dimanche), plages de timecode
       HHhMM[-HHhMM[...mSSs]], plages de minutes MMm-MMm, instants HHhMMm,
       and / or / not, parenthèses. Tout prédicat non couvert est signalé
       « non analysé » (jamais silencieusement ignoré).
    3. Extrait les chaînes d'enfilement : ordre des pick_random_and_push /
       pick_random_and_push_low dans le corps de chaque fonction play_*,
       avec correspondance positionnelle paramètre -> playlist de l'appel.
       (L'ordre des push est l'ordre réel de diffusion, pas l'ordre des arguments.)
    4. Extrait la carte des playlists (variable -> playlist_<short>.m3u), la chaîne
       de fallback (priorités des files) et les commentaires du script.
    5. Assemble la page HTML avec les données embarquées en JSON.

Granularité de la visualisation : LA MINUTE (celle des prédicats du script).
Les fenêtres affichées sont celles des prédicats thread.when ; la durée réelle
de diffusion d'une séquence dépend des pistes tirées (séquences continues).

Le case 2 (anti-doublons) n'est pas représenté : il agit au moment des push,
pas sur des créneaux horaires.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime
from pathlib import Path

JOURS = {1: "Lundi", 2: "Mardi", 3: "Mercredi", 4: "Jeudi",
         5: "Vendredi", 6: "Samedi", 7: "Dimanche"}
JOURS_COURT = {1: "LUN", 2: "MAR", 3: "MER", 4: "JEU",
               5: "VEN", 6: "SAM", 7: "DIM"}

# ------------------------------------------------------------------ familles
FAMILLES = {
    "id_musique": {"label": "ID MUSIQUE / TOP 20", "couleur": "#0077BB"},
    "music_bag": {"label": "MUSIC BAG", "couleur": "#33BBEE"},
    "special": {"label": "PROMO SPECIAL", "couleur": "#EE7733"},
    "live_event": {"label": "LIVE CONCERT / EVENT", "couleur": "#009988"},
    "event_hebdo": {"label": "EVENT HEBDO", "couleur": "#CC3311"},
    "annee": {"label": "PROMO ANNEE", "couleur": "#EE3377"},
    "special_2": {"label": "PROMO SPECIAL 2", "couleur": "#AA3377"},
    "toth": {"label": "TOP HORAIRE (TOTH)", "couleur": "#D97706"},
    "relais": {"label": "RELAIS MERCREDI (flux distant)", "couleur": "#7C3AED"},
    "rotation": {"label": "Rotation générale (AutoDJ)", "couleur": "#94A3B8"},
    "autre": {"label": "AUTRE", "couleur": "#6B7280"},
}
# familles présentes dans la chaîne fallback du script (priorité 1..7) ;
# toth/relais/rotation : hors échelle (superposition / switch / fond sonore)
ORDRE_FAMILLES = ["id_musique", "music_bag", "special", "live_event", "event_hebdo",
                  "annee", "special_2", "toth", "relais", "rotation", "autre"]
FONCTION_VERS_FAMILLE = {
    "play_id_musique_queue": "id_musique",
    "play_music_bag_queue": "music_bag",
    "play_special_queue": "special",
    "play_live_concert_queue": "live_event",
    "play_event_hebdo_queue": "event_hebdo",
    "play_special_2_queue": "special_2",
    "play_annee_queue": "annee",
    "play_standard_queue": "toth",
    "play_standard_queue_wed": "toth",
}
FILE_VERS_FAMILLE = {
    "id_musique_queue": "id_musique",
    "music_bag_queue": "music_bag",
    "special_queue": "special",
    "live_concert_queue": "live_event",
    "event_hebdo_queue": "event_hebdo",
    "annee_queue": "annee",
    "special_2_queue": "special_2",
    "standard_queue": "toth",
    "radio": "rotation",
}
# libellé de file affiché dans les lanes (hors échelle de priorité)
FILE_LIB_HORS_ECHELLE = {
    "toth": "file standard_queue · superposition smooth_add",
    "relais": "schedule_switch · priorité absolue (remplace tout)",
    "rotation": "source next_song · API AzuraCast « nextsong »",
}

# ================================================================== prédicats
class PredError(Exception):
    """Erreur de lecture d'un prédicat (construct non couvert, etc.)."""


RE_TOKEN = re.compile(
    r"""(?P<jour>[0-7]w)
      | (?P<temps>\d{1,2}h(?:\d{1,2}m?)?(?:\d{1,2}s)?|\d{1,2}m(?:\d{1,2}s)?|\d{1,2}s)
      | (?P<op>and|or|not)
      | (?P<paren>[()])
      | (?P<tiret>-)
    """, re.X)


def _tokenize(txt: str):
    """Découpe un prédicat en jetons. Lève PredError sur tout le reste."""
    jetons = []
    pos = 0
    for m in RE_TOKEN.finditer(txt):
        if txt[pos:m.start()].strip():
            raise PredError("caractère inattendu : %r" % txt[pos:m.start()].strip())
        genre = m.lastgroup
        jetons.append((genre, m.group()))
        pos = m.end()
    if txt[pos:].strip():
        raise PredError("caractère inattendu : %r" % txt[pos:].strip())
    if not jetons:
        raise PredError("prédicat vide")
    return jetons


def _temps(s: str):
    """'06h02m' / '06h00' -> ('tod', secondes du jour) ; '37m' -> ('min', 37) ; '5s' -> ('sec', 5).
    Le script mélange les formes avec et sans suffixe (06h02m, 06h00, 17h15m00s)."""
    m = re.fullmatch(r"(\d{1,2})h(?:(\d{1,2})m?)?(?:(\d{1,2})s?)?", s)
    if m:
        h, mi, se = (int(x) if x else 0 for x in m.groups())
        if h > 23 or mi > 59 or se > 59:
            raise PredError("timecode invalide : %s" % s)
        return ("tod", h * 3600 + mi * 60 + se)
    m = re.fullmatch(r"(\d{1,2})m(?:(\d{1,2})s)?", s)
    if m:
        mi, se = (int(x) if x else 0 for x in m.groups())
        if mi > 59 or se > 59:
            raise PredError("timecode invalide : %s" % s)
        if se:
            raise PredError("secondes sur un atome minute non prises en charge : %s" % s)
        return ("min", mi)
    m = re.fullmatch(r"(\d{1,2})s", s)
    if m:
        return ("sec", int(m.group(1)))
    raise PredError("temps non reconnu : %s" % s)


class _Parseur:
    """Analyseur descendant du sous-ensemble de prédicats utilisé par le script.
    Précédence conforme à Liquidsoap 2.3+ : 'not' > 'or' > 'and' ; les
    prédicats mixtes du script sont intégralement parenthésés, le résultat
    est donc identique sur toute version."""

    def __init__(self, jetons):
        self.t = jetons
        self.i = 0

    def _prochain(self):
        return self.t[self.i] if self.i < len(self.t) else None

    def analyse(self):
        n = self._expr_et()
        if self.i != len(self.t):
            raise PredError("fin de prédicat inattendue (jeton %r)" % (self._prochain(),))
        return n

    def _expr_et(self):
        items = [self._expr_ou()]
        while self._prochain() == ("op", "and"):
            self.i += 1
            items.append(self._expr_ou())
        return items[0] if len(items) == 1 else ("et", items)

    def _expr_ou(self):
        items = [self._facteur()]
        while self._prochain() == ("op", "or"):
            self.i += 1
            items.append(self._facteur())
        return items[0] if len(items) == 1 else ("ou", items)

    def _facteur(self):
        tok = self._prochain()
        if tok == ("op", "not"):
            self.i += 1
            return ("non", self._facteur())
        if tok == ("paren", "("):
            self.i += 1
            n = self._expr_et()
            if self._prochain() != ("paren", ")"):
                raise PredError("parenthèse fermante manquante")
            self.i += 1
            return n
        return self._atome()

    def _atome(self):
        tok = self._prochain()
        if tok is None:
            raise PredError("prédicat incomplet")
        genre, val = tok
        if genre == "jour":
            self.i += 1
            return ("jour", 7 if int(val[:-1]) == 0 else int(val[:-1]))
        if genre == "temps":
            self.i += 1
            g1, v1 = _temps(val)
            if self._prochain() == ("tiret", "-"):
                self.i += 1
                t2 = self._prochain()
                if not t2 or t2[0] != "temps":
                    raise PredError("borne de plage manquante après '-'")
                self.i += 1
                g2, v2 = _temps(t2[1])
                if g1 != g2:
                    raise PredError("plage mixte non prise en charge : %s-%s" % (val, t2[1]))
                if g1 == "sec":
                    raise PredError("plage en secondes non prise en charge (granularité minute)")
                if v1 > v2:
                    raise PredError("plage à l'envers : %s-%s" % (val, t2[1]))
                return ("plage_tod" if g1 == "tod" else "plage_min", v1, v2)
            if g1 == "sec":
                raise PredError("atome en secondes non pris en charge (granularité minute)")
            return ("instant_tod" if g1 == "tod" else "instant_min", v1)
        raise PredError("jeton inattendu : %r" % (tok,))


def analyser_predicat(txt: str):
    return _Parseur(_tokenize(txt)).analyse()


def _eval(n, jour: int, tod: int) -> bool:
    t = n[0]
    if t == "jour":
        return jour == n[1]
    if t == "et":
        return all(_eval(x, jour, tod) for x in n[1])
    if t == "ou":
        return any(_eval(x, jour, tod) for x in n[1])
    if t == "non":
        return not _eval(n[1], jour, tod)
    mo = (tod // 60) % 60
    if t == "plage_tod":
        return n[1] <= tod <= n[2]
    if t == "instant_tod":
        return n[1] // 60 == tod // 60
    if t == "plage_min":
        return n[1] <= mo <= n[2]
    if t == "instant_min":
        return n[1] == mo
    raise PredError("nœud inconnu : %r" % (t,))


def occurrences_predicat(ast) -> dict:
    """Évalue le prédicat minute par minute sur les 7 jours.
    Retourne {jour: [(minute_debut, minute_fin), ...]} (bornes inclusives)."""
    res = {}
    for j in range(1, 8):
        bits = [_eval(ast, j, m * 60) for m in range(1440)]
        plages = []
        m = 0
        while m < 1440:
            if bits[m]:
                d = m
                while m < 1440 and bits[m]:
                    m += 1
                plages.append((d, m - 1))
            else:
                m += 1
        res[j] = plages
    return res


# ============================================================ lecture du .liq
def _equilibre_paren(txt: str, i: int) -> int:
    """Index de la parenthèse fermante correspondant à celle en position i."""
    prof = 0
    for k in range(i, len(txt)):
        if txt[k] == "(":
            prof += 1
        elif txt[k] == ")":
            prof -= 1
            if prof == 0:
                return k
    raise PredError("parenthèse non refermée")


def _decouper_args(txt: str):
    """Découpe aux virgules de niveau 0 (parenthèses + accolades équilibrées)."""
    args, cur, prof = [], "", 0
    for ch in txt:
        if ch in "([{":
            prof += 1
        elif ch in ")]}":
            prof -= 1
        if ch == "," and prof == 0:
            args.append(cur.strip())
            cur = ""
        else:
            cur += ch
    if cur.strip():
        args.append(cur.strip())
    return [a for a in args if a]


def extraire_declencheurs(texte: str):
    """Liste des (instruction, commentaires_ci-dessus, ligne_début).
    Les lignes commentées (#thread.when...) sont ignorées."""
    lignes = texte.splitlines()
    declencheurs, commentaires = [], []
    i = 0
    while i < len(lignes):
        brute = lignes[i]
        s = brute.strip()
        if s.startswith("#"):
            commentaires.append(s)
            i += 1
            continue
        if not s:
            i += 1
            continue
        if "thread.when(" in s:
            ligne_debut = i + 1
            stmt = brute
            prof = stmt.count("(") - stmt.count(")")
            while prof > 0:
                i += 1
                if i >= len(lignes):
                    raise PredError("thread.when non refermé (ligne %d)" % ligne_debut)
                stmt += " " + lignes[i].strip()
                prof += lignes[i].count("(") - lignes[i].count(")")
            declencheurs.append((stmt, commentaires[-6:], ligne_debut))
            commentaires = []
            i += 1
            continue
        commentaires = []
        i += 1
    return declencheurs


def parse_declencheur(stmt: str):
    """'thread.when(predicate.activates({P}, fun() -> F(a,b)))' -> (P, F, [a, b])."""
    p = stmt.find("predicate.activates(")
    if p < 0:
        raise PredError("predicate.activates introuvable")
    j = stmt.find("{", p)
    k = stmt.find("}", j)
    if j < 0 or k < 0:
        raise PredError("accolades de prédicat introuvables")
    pred = stmt[j + 1:k].strip()
    reste = stmt[k + 1:]
    m = re.match(r"\s*\)\s*,\s*fun\s*\(\s*\)\s*->\s*", reste)
    if not m:
        raise PredError("« fun() -> » attendu après le prédicat")
    corps = reste[m.end():]
    m2 = re.match(r"([A-Za-z_]\w*)\s*\(", corps)
    if not m2:
        raise PredError("fonction d'action introuvable")
    fonction = m2.group(1)
    o = m2.end() - 1
    c = _equilibre_paren(corps, o)
    args = _decouper_args(corps[o + 1:c])
    return pred, fonction, args


def extraire_fonctions(texte: str):
    """Fonctions play_* : {nom: {params: [...], pushes: [(param, priorité), ...]}}.
    L'ordre des pushes est l'ordre réel d'enfilement dans la file."""
    fonctions = {}
    for m in re.finditer(r"^def\s+([A-Za-z_]\w*)\s*\(", texte, re.M):
        nom = m.group(1)
        try:
            o = m.end() - 1
            c = _equilibre_paren(texte, o)
        except PredError:
            continue
        params = _decouper_args(texte[o + 1:c])
        # corps : jusqu'au prochain def / thread.when / affectation en colonne 0
        fin = re.search(r"\n(?=def\s|thread\.when\(|[A-Za-z_]\w*\s*=\s*\")", texte[c:])
        corps = texte[c + 1:c + fin.start()] if fin else texte[c + 1:]
        pushes = []
        for pm in re.finditer(
                r"pick_random_and_push(_low)?\s*\(\s*\w+\s*,\s*([A-Za-z_]\w*)\s*\)", corps):
            prio = "basse" if pm.group(1) else "haute"
            if pm.group(2) in params:
                pushes.append((pm.group(2), prio))
        fonctions[nom] = {"params": params, "pushes": pushes}
    return fonctions


def extraire_playlists(texte: str):
    """{variable: {chemin, court}} — les affectations commentées sont ignorées."""
    playlists = {}
    for m in re.finditer(r'^([A-Za-z_]\w*)\s*=\s*"([^"]+\.m3u)"', texte, re.M):
        var, chemin = m.group(1), m.group(2)
        base = Path(chemin).name
        court = base[len("playlist_"):-4] if base.startswith("playlist_") else base[:-4]
        playlists[var] = {"chemin": chemin, "court": court, "titres": None}
    return playlists


def extraire_fallback(texte: str):
    """Ordre des sources de la chaîne fallback finale (priorité 1, 2, 3...)."""
    m = re.search(r"radio\s*=\s*fallback\s*\(", texte)
    if not m:
        return []
    o = texte.find("[", m.end())
    if o < 0:
        return []
    prof = 0
    for k in range(o, len(texte)):
        if texte[k] == "[":
            prof += 1
        elif texte[k] == "]":
            prof -= 1
            if prof == 0:
                return [x.strip() for x in texte[o + 1:k].split(",") if x.strip()]
    return []


# ============================================== export complet de la station
def est_export_station(texte: str) -> bool:
    """True si le fichier est l'export .liq complet généré par AzuraCast
    (blocs # startcustomconfig(...)), et non le seul script de séquences."""
    return "# startcustomconfig(custom_config_pre_fade)" in texte


def extraire_section_custom(texte: str, marqueur: str) -> str:
    """Contenu du bloc # startcustomconfig(<marqueur>) ... # endcustomconfig(<marqueur>).
    L'export duplique parfois la ligne start : la 1re occurrence l'emporte."""
    m = re.search(r"#\s*startcustomconfig\(%s\)\n(.*?)#\s*endcustomconfig\(%s\)"
                  % (marqueur, marqueur), texte, re.S)
    return m.group(1) if m else ""


def _decalage_section(texte: str, marqueur: str) -> int:
    """Ligne (1-based) du début du contenu du bloc <marqueur> dans le fichier."""
    m = re.search(r"#\s*startcustomconfig\(%s\)\n" % marqueur, texte)
    return texte[:m.end()].count("\n") + 1 if m else 1


RE_SOURCE_PLAYLIST = re.compile(
    r'^(playlist_\w+) = playlist\(id=\{str_\w+\|([^|]+)\|str_\w+\},'
    r'mime_type="[^"]+",mode="(\w+)",reload_mode="(\w+)","([^"]+)"\)', re.M)


def extraire_sources_playlists(texte: str):
    """Sources playlist_* du bloc auto-généré par AzuraCast :
    {source: {id, mode, chemin, drop_meta, ligne}}."""
    sources, lignes = {}, texte.splitlines()
    for m in RE_SOURCE_PLAYLIST.finditer(texte):
        source, sid, mode, _reload, chemin = m.groups()
        num = texte[:m.start()].count("\n")
        drop = (num + 1 < len(lignes)
                and re.match(r"^%s = azuracast\.utilities\.drop_metadata\("
                            % re.escape(source), lignes[num + 1]) is not None)
        sources[source] = {"id": sid, "mode": mode, "chemin": chemin,
                           "drop_meta": drop, "ligne": num + 1}
    return sources


def _valeur_setting(v: str) -> str:
    """'\"...\"' ou '{str_x|...|str_x}' -> valeur nue."""
    v = v.strip().rstrip(",")
    m = re.fullmatch(r"\{str_\w+\|(.+)\|str_\w+\}", v)
    if m:
        v = m.group(1)
    return v.strip().strip('"')


def extraire_reglages(texte: str):
    """Réglages et faits d'architecture lus dans l'export (jamais la clé API)."""
    reg = {}

    def setting(cle):
        m = re.search(r"settings\.azuracast\.%s\s*:=\s*(.+)$" % cle, texte, re.M)
        return _valeur_setting(m.group(1)) if m else None

    reg["media_path"] = setting("media_path")
    reg["api_url"] = setting("api_url")
    reg["api_port"] = setting("liquidsoap_api_port")
    reg["fade"] = setting("default_fade")
    reg["crossfade"] = setting("enable_crossfade")

    m = re.search(r'environment\.set\("TZ", \{str_\w+\|([^|]+)\|str_\w+\}\)', texte)
    reg["tz"] = m.group(1) if m else None

    m = re.search(r"# Exported (\S+)", texte)
    reg["export_le"] = m.group(1) if m else None
    m = re.search(r"# AzuraCast (\S+ \S+)", texte)
    reg["azuracast"] = m.group(1) if m else None
    m = re.search(r"# Liquidsoap (\d[\w.]*)", texte)
    reg["liquidsoap"] = m.group(1) if m else None

    # sortie Icecast locale
    m = re.search(r"^output\.icecast\((.*)$", texte, re.M)
    if m:
        ligne = m.group(1)

        def champ(nom):
            mm = re.search(nom + r"\s*=\s*(?:\{str_\w+\|([^|]+)\|str_\w+\}|([^,)]+))",
                           ligne)
            if not mm:
                return None
            return _valeur_setting(mm.group(1) or mm.group(2) or "")
        mc = re.search(r'%ffmpeg\(format="(\w+)", %audio\(codec="[\w"]+", ac=(\d+), '
                       r'ar=(\d+), b="(\d+k)"', ligne)
        reg["sortie"] = {
            "id": champ("id"), "host": champ("host"), "port": champ("port"),
            "mount": champ("mount"), "nom": champ("name"),
            "description": champ("description"),
            "format": ("%s %s kb/s · %s canaux · %s Hz"
                       % (mc.group(1).upper(), mc.group(4)[:-1], mc.group(2),
                          mc.group(3))) if mc else None,
        }
    # DJ live (harbor)
    m = re.search(r'live = input\.harbor\(\{str_\w+\|([^|]*)\|str_\w+\}, '
                  r'id = "input_streamer", port = (\d+)', texte)
    if m:
        reg["live"] = {"montage": m.group(1), "port": m.group(2)}
    # chaînon AutoDJ : standard_playlists vide + enable_autodj + requêtes
    reg["standard_playlists_vide"] = bool(
        re.search(r'radio = random\(id="standard_playlists", weights=\[\], \[\]\)',
                  texte))
    reg["enable_autodj"] = "radio = azuracast.enable_autodj(radio)" in texte
    reg["requetes"] = bool(re.search(
        r'requests = request\.queue\(id="requests"', texte))
    reg["interrupting"] = bool(re.search(
        r'interrupting_queue = request\.queue\(id="interrupting_requests"', texte))
    return reg


def extraire_relais(texte: str):
    """(faits du relais distant, prédicat du schedule_switch) ou (None, '')."""
    m = re.search(r'(\w+) = mksafe\(buffer\(buffer=([\d.]+),\s*'
                  r'input\.http\(\{str_\w+\|([^|]+)\|str_\w+\}\)\)\)', texte)
    relais = {"source": m.group(1), "buffer": float(m.group(2)),
              "url": m.group(3)} if m else None
    sw = re.search(r'radio = switch\(id="schedule_switch",\s*'
                   r'track_sensitive=false,\s*\[\s*\(\{\s*([^}]+?)\s*\}\s*,\s*(\w+)\),'
                   r'\s*\(\{true\},\s*radio\)\s*\]\)', texte)
    predicat, cible = (sw.group(1).strip(), sw.group(2)) if sw else ("", "")
    if relais and cible and cible != relais["source"]:
        predicat = ""
    return relais, predicat


def extraire_smooth_add(texte: str):
    """Superposition TOTH : {duree, p, active} depuis smooth_add(...)."""
    m = re.search(r"smooth_add\(duration=([\d.]+),\s*p=([\d.]+),", texte)
    if not m:
        return None
    a = re.search(r"predicate\.once\(\{\s*00m(\d+)s", texte)
    return {"duree": float(m.group(1)), "p": float(m.group(2)),
            "active": "à :00m%ss chaque heure" % a.group(1) if a else "à :00m10s"}


def _etages_chaine(reg, relais, predicat_relais, smooth_add, fallback, nb_seq, nb_toth):
    """Étages de la chaîne audio, du haut (sortie) vers le bas (sources).
    Chaque étage PREND LA MAIN sur celui du dessous."""
    s = reg.get("sortie") or {}
    etages = [
        {"titre": "Sortie Icecast", "tag": "flux final",
         "code": 'output.icecast(%%ffmpeg(%s), id="%s", host=%s, port=%s, mount=%s)'
                 % (s.get("format") or "?", s.get("id"), s.get("host"),
                    s.get("port"), s.get("mount")),
         "notes": ["Station de PRÉ-PRODUCTION : ce flux local alimente le serveur "
                   "de diffusion Liquidsoap/Icecast (description : « %s »)."
                   % (s.get("description") or "")]},
        {"titre": "DJ en direct (live)", "tag": "priorité sur tout",
         "code": 'live = input.harbor(montage, id="input_streamer", port=%s, '
                 'auth=azuracast.dj_auth)' % (reg.get("live") or {}).get("port", "?"),
         "notes": ["Un DJ connecté (auth par API AzuraCast) prend la main "
                   "immédiatement — la piste en cours est skippée (check_live).",
                   "Retour automatique à la programmation à la déconnexion."]},
        {"titre": "TOP HORAIRE — superposition", "tag": smooth_add["active"] if smooth_add else "",
         "code": "radio = smooth_add(duration=%ss, p=%s, normal=radio, "
                 "special=switch([predicate.once({00m10s}), standard_queue]))"
                 % (smooth_add["duree"], smooth_add["p"]) if smooth_add else "smooth_add(...)",
         "notes": ["Le TOTH joue PAR-DESSUS la radio, atténuée à 10 % (fondu 2 s) : "
                   "il passe aussi au-dessus du relais du mercredi.",
                   "%s déclencheurs poussent 1 piste à :00m07 (playlists top_horaire_06 → 24, "
                   "override mercredi 21h/22h : top_horaire_21_mer / 22_mer)."
                   % (nb_toth if nb_toth else "19")]},
    ]
    if relais:
        etages.append({
            "titre": "RELAIS MERCREDI (programmation Mary)", "tag": "mercredi 06h00–23h30",
            "code": 'radio = switch(id="schedule_switch", track_sensitive=false, '
                    '[ ({ %s }, %s), ({true}, radio) ])'
                    % (predicat_relais or "3w and 6h0m-23h30m", relais["source"]),
            "notes": ["Le mercredi de 06h00 à 23h30, la radio interne (rotation, "
                      "séquences, requêtes) est REMPLACÉE par le flux distant :",
                      "‣ %s (buffer %.0f s) — aucune séquence du script ne "
                      "comporte 3w dans ses prédicats." % (relais["url"], relais["buffer"]),
                      "Le TOTH (au-dessus) et le DJ live restent superposés au relais. "
                      "Hors créneau (00h00–06h00, 23h30–24h00) : rotation AutoDJ."]})
    etages += [
        {"titre": "Requêtes d'auditeurs", "tag": "AzuraCast",
         "code": 'interrupting_fallback([interrupting_requests, requests_fallback([requests, radio])])',
         "notes": ["interrupting_requests : insertion IMMÉDIATE (track_sensitive=false) ;",
                   "requests : insertion en fin de piste (track_sensitive=true)."]},
        {"titre": "SÉQUENCES — custom config pre_fade", "tag": "%d déclencheurs" % nb_seq,
         "code": "radio = fallback(track_sensitive=true, [%s, radio])"
                 % (", ".join(fallback[:-1]) if fallback else "…"),
         "notes": ["Chaîne des files (priorité décroissante) : " +
                   " → ".join("%d. %s" % (i, FAMILLES.get(FILE_VERS_FAMILLE.get(f, ""),
                                                          {"label": f})["label"])
                              for i, f in enumerate(fallback[:-1], 1)),
                   "track_sensitive=true : bascule en fin de piste — les files "
                   "attendent que la piste en cours se termine, la priorité la plus "
                   "haute passe d'abord (voir l'échelle dans la vue HEURE)."]},
        {"titre": "ROTATION GÉNÉRALE — AutoDJ", "tag": "fond sonore",
         "code": 'radio = azuracast.enable_autodj(radio)  #  next_song = request.dynamic(azuracast.autodj_next_song)',
         "notes": ["La source next_song interroge l'API interne « nextsong » "
                   "d'AzuraCast : le planificateur (playlists de rotation, poids et "
                   "plannifications — jour/nuit, fréquences — configurés dans "
                   "l'INTERFACE AzuraCast, en base) renvoie le titre suivant.",
                   "standard_playlists (random) est VIDE dans cet export : aucune "
                   "playlist n'est exposée en source Liquidsoap standard, toute la "
                   "rotation passe par nextsong.",
                   "Playlists NON consommées par les séquences ni le TOTH (candidates "
                   "rotation / réserve) : voir l'onglet PLAYLISTS — notamment "
                   "musique_globale et musique_nuit.",
                   "Au démarrage : 120 s de silence (autodj_startup_blank) en "
                   "attente du premier titre."]},
        {"titre": "Sources", "tag": "playlists + flux",
         "code": "playlist_<nom>.m3u (mode randomize/normal, reload watch) · flux distant",
         "notes": ["Chaque playlist AzuraCast est exportée en source playlist_<nom> "
                   "— les séquences et le TOTH lisent les .m3u directement "
                   "(pick_random_and_push → queue.push.uri), pas ces sources.",
                   "Médias servis depuis : %s" % reg.get("media_path")]},
    ]
    return etages


def _nettoyer_commentaires(commentaires):
    """Nettoie les lignes # ci-dessus d'un déclencheur (murs ### retirés, 4 max)."""
    propres = []
    for c in commentaires:
        t = c.lstrip("#").strip()
        if not t or set(t) <= {"#", "=", "-", "_", "*"}:
            continue
        propres.append(t)
    propres = propres[-4:]
    return " — ".join(propres)[:400] if propres else ""


def _role_param(p: str) -> str:
    if p.startswith("virgule"):
        return "virgule"
    if p.startswith("id_") or "jingle" in p:
        return "jingle"
    if p.startswith(("top_", "selection", "pl_special", "annee")) or p in ("id_annee",):
        return "sélection"
    return p


def _role_nom(nom: str):
    """Rôle déduit du NOM DE LA PLAYLIST (prioritaire sur le nom de paramètre :
    les paramètres de play_special_queue sont historiquement décalés depuis le
    déplacement de la virgule en v1.9.9-2 — le nom du fichier est la vérité)."""
    if nom.startswith("virgule"):
        return "virgule"
    if nom.startswith("id_") or "jingle" in nom:
        return "jingle"
    if nom.startswith(("top_", "selection", "annee")):
        return "sélection"
    return None


def _libelle(famille, fonction, args):
    a = args
    if famille == "special":
        m = re.match(r"selection_special_[13]_(.+)", a[1] if len(a) > 1 else "")
        return "PROMO SPECIAL — %s" % ((m.group(1) or "?").upper().replace("_", " "))
    if famille == "special_2":
        m = re.match(r"selection_special_2(.*)", a[1] if len(a) > 1 else "")
        suf = (m.group(1) or "").strip("_").upper() if m else "?"
        if suf.startswith("SAM"):
            return "PROMO SPECIAL 2 — %s" % suf.replace("_", " ")
        if suf.startswith("DIM"):
            return "PROMO SPECIAL 2 — DIM"
        return "PROMO SPECIAL 2 — %s" % (suf if suf else "MAR/JEU/VEN")
    if famille == "live_event":
        m = re.match(r"selection_(.+)", a[1] if len(a) > 1 else "")
        genre = "EVENT" if "event" in a[0].lower() else "LIVE"
        return "%s — %s" % (genre, m.group(1) if m else "?")
    if famille == "id_musique":
        m = re.match(r"top_20_(.+)", a[1] if len(a) > 1 else "")
        return "ID MUSIQUE — TOP 20 %s" % ((m.group(1) or "?").upper().replace("_", " "))
    if famille == "music_bag":
        m = re.match(r"jingle_music_bag_in(.*)", a[0])
        suf = (m.group(1) or "").strip("_").upper() if m else ""
        if any("top5" in x for x in a):
            return "MUSIC BAG — TOP 5 (samedi)"
        return "MUSIC BAG — %s" % suf if suf else "MUSIC BAG"
    if famille == "annee":
        m = re.match(r"id_(\d+s?)", a[0])
        return "PROMO ANNEE — %s" % (m.group(1) if m else "?")
    if famille == "event_hebdo":
        return "EVENT HEBDO — thème de semaine"
    if famille == "toth":
        m = re.match(r"time_(\d+)", a[0] if a else "")
        mer = any(x.endswith("_mer") for x in a)
        if not m:
            return "TOP HORAIRE"
        return "TOP HORAIRE — %02dh%s" % (int(m.group(1)) % 24,
                                          " · mercredi dédié" if mer else "")
    return fonction


# ============================================================== comptage m3u
def compter_m3u(rep, playlists):
    """Si --m3u-dir : compte les pistes de chaque playlist_<court>.m3u.
    titres = N (non vide), 0 (vide), -1 (fichier absent) ; sinon None."""
    if not rep:
        return
    base = Path(rep)
    for v in playlists.values():
        f = base / ("playlist_%s.m3u" % v["court"])
        if not f.is_file():
            v["titres"] = -1
            continue
        try:
            n = sum(1 for l in f.read_text(encoding="utf-8", errors="replace").splitlines()
                    if l.strip() and not l.startswith("#"))
            v["titres"] = n
        except OSError:
            v["titres"] = -1


# =========================================================== données + HTML
def _analyser_declencheurs(texte, fonctions, playlists, decalage_ligne=0):
    """Boucle générique : thread.when -> déclencheurs (prédicat, chaîne, occurrences).
    decalage_ligne : recale les numéros de ligne sur le fichier complet (export)."""
    declencheurs, non_analyses = [], []
    for stmt, commentaires, ligne in extraire_declencheurs(texte):
        try:
            pred, fonction, args = parse_declencheur(stmt)
        except PredError as e:
            non_analyses.append({"ligne": ligne + decalage_ligne, "erreur": str(e),
                                 "extrait": stmt[:120]})
            continue
        fam = FONCTION_VERS_FAMILLE.get(fonction, "autre")
        note = _nettoyer_commentaires(commentaires)

        chaine = []
        fn = fonctions.get(fonction)
        if fn:
            for param, prio in fn["pushes"]:
                try:
                    k = fn["params"].index(param)
                except ValueError:
                    continue
                if k >= len(args):
                    continue
                var = args[k]
                pl = playlists.get(var)
                court = pl["court"] if pl else var
                chaine.append({
                    "var": var,
                    "court": court,
                    "est_playlist": bool(pl),
                    "prio": prio,
                    "role": _role_nom(court) or _role_param(param),
                    "titres": pl["titres"] if pl else None,
                })

        try:
            occ = occurrences_predicat(analyser_predicat(pred))
        except PredError as e:
            occ = {j: [] for j in range(1, 8)}
            non_analyses.append({"ligne": ligne + decalage_ligne, "erreur": str(e),
                                 "extrait": pred})

        declencheurs.append({
            "id": len(declencheurs),
            "ligne": ligne + decalage_ligne,
            "famille": fam,
            "label": _libelle(fam, fonction, args),
            "predicat": pred,
            "note": note,
            "chaine": chaine,
            "pistes": len(chaine),
            "occ": {str(j): occ[j] for j in range(1, 8) if occ[j]},
        })
    return declencheurs, non_analyses


def construire_donnees(chemin_liq, m3u_dir=None, titre=None):
    texte = Path(chemin_liq).read_text(encoding="utf-8", errors="replace")
    export = est_export_station(texte)

    if export:
        texte_seq = extraire_section_custom(texte, "custom_config_pre_fade")
        texte_toth = extraire_section_custom(texte, "custom_config_pre_live")
        dec_seq = _decalage_section(texte, "custom_config_pre_fade")
        dec_toth = _decalage_section(texte, "custom_config_pre_live")
    else:
        texte_seq, texte_toth = texte, ""
        dec_seq = dec_toth = 0

    fonctions = extraire_fonctions(texte_seq)
    playlists = extraire_playlists(texte_seq)
    fallback = extraire_fallback(texte_seq)
    compter_m3u(m3u_dir, playlists)

    priorites = {}
    for idx, file_var in enumerate(fallback, 1):
        fam = FILE_VERS_FAMILLE.get(file_var)
        if fam:
            priorites[fam] = idx

    declencheurs, non_analyses = _analyser_declencheurs(
        texte_seq, fonctions, playlists, dec_seq)

    # marqueur TEST (ex. déclencheur « C4 test » de la config déployée)
    for t in declencheurs:
        if re.search(r"\btest\b", t["note"], re.I):
            t["label"] += " — TEST"

    # ---- TOP HORAIRE (custom_config_pre_live, export uniquement) ----
    declencheurs_toth, triggers_relais = [], []
    relais, predicat_relais = None, ""
    if export and texte_toth:
        fonctions_toth = extraire_fonctions(texte_toth)
        playlists_toth = extraire_playlists(texte_toth)
        compter_m3u(m3u_dir, playlists_toth)
        declencheurs_toth, na_toth = _analyser_declencheurs(
            texte_toth, fonctions_toth, playlists_toth, dec_toth)
        non_analyses += na_toth
        for t in declencheurs_toth:
            t["pistes"] = 1
            if len(t["chaine"]) >= 2:
                # play_standard_queue_wed : 2 fichiers possibles, 1 seul joué
                t["chaine"][0]["role"] = "sélection — le mercredi"
                t["chaine"][1]["role"] = "sélection — hors mercredi"
                t["note"] = (t["note"] + " — " if t["note"] else "") + \
                    "choix du fichier selon le jour (override mercredi)"
            elif t["chaine"]:
                t["chaine"][0]["role"] = "top horaire"

    # ---- RELAIS mercredi (schedule_switch, export uniquement) ----
    if export:
        relais, predicat_relais = extraire_relais(texte)
        if relais and predicat_relais:
            try:
                occ = occurrences_predicat(analyser_predicat(predicat_relais))
                triggers_relais.append({
                    "id": 0, "ligne": 0, "famille": "relais",
                    "label": "RELAIS MERCREDI — flux distant (Mary)",
                    "predicat": predicat_relais,
                    "note": "%s (buffer %.0f s) — remplace toute la radio interne "
                            "y compris la rotation AutoDJ" % (relais["url"], relais["buffer"]),
                    "chaine": [], "pistes": 0,
                    "occ": {str(j): occ[j] for j in range(1, 8) if occ[j]},
                })
            except PredError as e:
                non_analyses.append({"ligne": 0, "erreur": str(e),
                                     "extrait": predicat_relais})

    triggers = declencheurs + declencheurs_toth + triggers_relais
    for i, t in enumerate(triggers):
        t["id"] = i

    # ---- contrôles internes : la « GRILLE DU VENDREDI » du script ----
    sequences = [t for t in triggers if t["famille"] not in ("toth", "relais")]
    total_par_jour = {str(j): sum(len(t["occ"].get(str(j), [])) for t in sequences)
                      for j in range(1, 8)}
    m = re.search(r"Total vendredi\s*:\s*(\d+)\s*d[ée]clenchements", texte_seq, re.I)
    controle = None
    if m:
        attendu = int(m.group(1))
        calcule = total_par_jour["5"]
        controle = {"libelle": "GRILLE DU VENDREDI (commentaire du script)",
                    "attendu": attendu, "calcule": calcule, "ok": attendu == calcule}

    note_mercredi = ""
    if total_par_jour["3"] == 0 and re.search(r"[Mm]ary", texte):
        note_mercredi = ("Mercredi : journée intégralement réservée à la programmation "
                         "de Mary — aucune séquence de ce script ne s'y déclenche "
                         "(aucune occurrence de 3w dans les prédicats).")
        if export and relais:
            note_mercredi += (" De 06h00 à 23h30, la station relaie le flux distant "
                              "%s ; hors créneau (00h00–06h00, 23h30–24h00) : rotation "
                              "AutoDJ. Le TOP HORAIRE se superpose au relais chaque "
                              "heure." % relais["url"])

    familles_presentes = {}
    for t in triggers:
        f = t["famille"]
        d = familles_presentes.setdefault(f, {"nb_triggers": 0, "nb_occ": 0})
        d["nb_triggers"] += 1
        d["nb_occ"] += sum(len(v) for v in t["occ"].values())
    familles_json = []
    for fam, meta in FAMILLES.items():
        if fam == "rotation":
            entree = dict(cle=fam, label=meta["label"], couleur=meta["couleur"],
                          prio=priorites.get(fam, 8), file="radio",
                          file_lib=FILE_LIB_HORS_ECHELLE["rotation"],
                          ordre=ORDRE_FAMILLES.index(fam),
                          nb_triggers=0, nb_occ=0)
        elif fam in familles_presentes:
            if fam in FILE_LIB_HORS_ECHELLE:
                prio = None
                file_lib = FILE_LIB_HORS_ECHELLE[fam]
                file = "standard_queue" if fam == "toth" else "schedule_switch"
            else:
                prio = priorites.get(fam, 99)
                file_lib = "file priorité n°%d" % prio
                file = next((k for k, v in FILE_VERS_FAMILLE.items() if v == fam), "")
            entree = dict(cle=fam, label=meta["label"], couleur=meta["couleur"],
                          prio=prio, file=file, file_lib=file_lib,
                          ordre=ORDRE_FAMILLES.index(fam),
                          **familles_presentes[fam])
        else:
            continue
        familles_json.append(entree)
    familles_json.sort(key=lambda f: f["ordre"])

    # ---- inventaire des sources playlist_* (export) ----
    playlists_station = []
    if export:
        sources = extraire_sources_playlists(texte)
        par_court = {}
        for t in declencheurs:
            for c in t["chaine"]:
                if c["est_playlist"]:
                    par_court.setdefault(c["court"], set()).add(t["famille"])
        for t in declencheurs_toth:
            for c in t["chaine"]:
                if c["est_playlist"]:
                    par_court.setdefault(c["court"], set()).add("toth")
        # affectations (actives et commentées) du script de séquences
        affectees, en_commentaire = set(), set()
        for m in re.finditer(r"^([A-Za-z_]\w*)\s*=\s*\"([^\"]+\.m3u)\"",
                             texte_seq, re.M):
            affectees.add(Path(m.group(2)).name)
        for m in re.finditer(r"^#\s*[A-Za-z_]\w*\s*=\s*\"([^\"]+\.m3u)\"",
                             texte_seq, re.M):
            en_commentaire.add(Path(m.group(1)).name)
        for source, s in sorted(sources.items()):
            base = Path(s["chemin"]).name
            court = base[len("playlist_"):-4] if base.startswith("playlist_") else base[:-4]
            fams = par_court.get(court)
            role = ("toth" if fams and "toth" in fams
                    else "sequence" if fams else "libre")
            note_pl = ""
            if role == "libre":
                if base in affectees:
                    note_pl = ("affectée à une variable du script mais utilisée par "
                               "aucun déclencheur actif")
                elif base in en_commentaire:
                    note_pl = ("déclaration en commentaire dans le script "
                               "(réserve — réactivable en décommentant)")
            playlists_station.append({
                "court": court, "source": source, "mode": s["mode"],
                "drop_meta": s["drop_meta"], "chemin": s["chemin"], "role": role,
                "familles": sorted(fams) if fams else [],
                "rotation_candidate": role == "libre" and "musique" in court,
                "note": note_pl, "titres": None,
            })
        if m3u_dir:
            base_dir = Path(m3u_dir)
            for p in playlists_station:
                f = base_dir / Path(p["chemin"]).name
                if not f.is_file():
                    p["titres"] = -1
                else:
                    try:
                        p["titres"] = sum(
                            1 for l in f.read_text(encoding="utf-8",
                                                   errors="replace").splitlines()
                            if l.strip() and not l.startswith("#"))
                    except OSError:
                        p["titres"] = -1

    # ---- faits de la station + chaîne audio (export) ----
    station = None
    if export:
        reglages = extraire_reglages(texte)
        smooth_add = extraire_smooth_add(texte)
        station = {
            "azuracast": reglages.get("azuracast"),
            "liquidsoap": reglages.get("liquidsoap"),
            "export_le": reglages.get("export_le"),
            "tz": reglages.get("tz"),
            "api_port": reglages.get("api_port"),
            "media_path": reglages.get("media_path"),
            "fade": reglages.get("fade"),
            "crossfade": reglages.get("crossfade"),
            "sortie": reglages.get("sortie"),
            "live": reglages.get("live"),
            "relais": relais,
            "toth_smooth": smooth_add,
            "standard_playlists_vide": reglages.get("standard_playlists_vide"),
            "chaine": _etages_chaine(reglages, relais, predicat_relais, smooth_add,
                                     fallback, len(declencheurs), len(declencheurs_toth)),
        }

    entete = "\n".join((texte_seq.splitlines() or [""])[:14])
    mv = re.search(r"v(\d+(?:\.\d+)*(?:-\d+)?)", entete)
    md = re.search(r"du\s+(\d{2}/\d{2}/\d{4})", entete)

    return {
        "meta": {
            "titre": titre or ("Grille de la station — AIRVS 2025-2" if export
                               else "Grille des séquences — AIRVS 2025-2"),
            "fichier": Path(chemin_liq).name,
            "version": ("v" + mv.group(1)) if mv else "",
            "date_script": md.group(1) if md else "",
            "genere": datetime.now().strftime("%d/%m/%Y %H:%M"),
            "mode_export": export,
            "nb_triggers": len(declencheurs),
            "totaux": ({"sequences": len(declencheurs), "toth": len(declencheurs_toth),
                        "relais": len(triggers_relais)} if export else None),
            "total_par_jour": total_par_jour,
            "controle": controle,
            "note_mercredi": note_mercredi,
            "note_case2": ("Le case 2 (anti-doublons%s) agit au moment des push "
                           "(tirage, filtrage, logs), pas sur des créneaux horaires : "
                           "il n'est pas représenté sur la grille."
                           % (", v1.6 dans cet export" if export else "")),
            "m3u_dir": str(m3u_dir) if m3u_dir else None,
            "non_analyses": non_analyses,
        },
        "station": station,
        "familles": familles_json,
        "triggers": triggers,
        "playlists_station": playlists_station,
    }


# ============================================================== vérification
def rapport_verification(donnees):
    meta = donnees["meta"]
    print("=" * 72)
    mode = "EXPORT COMPLET STATION" if meta.get("mode_export") else "script de séquences"
    print("RAPPORT DE VÉRIFICATION — %s (%s) — mode %s"
          % (meta["fichier"], meta["version"] or "version non lue", mode))
    print("=" * 72)
    tot = meta.get("totaux") or {}
    if tot:
        print("Déclencheurs séquences (pre_fade) : %d" % tot["sequences"])
        print("Déclencheurs TOTH (pre_live)      : %d" % tot["toth"])
        print("Relais schedule_switch (switch)   : %d" % tot["relais"])
        print("Total thread.when représentés     : %d"
              % (tot["sequences"] + tot["toth"] + tot["relais"]))
    else:
        print("Déclencheurs thread.when analysés : %d" % meta["nb_triggers"])
    if meta["non_analyses"]:
        print("NON ANALYSÉS (%d) :" % len(meta["non_analyses"]))
        for na in meta["non_analyses"]:
            print("  - ligne %s : %s | %s" % (na["ligne"], na["erreur"], na["extrait"][:80]))
    else:
        print("Prédicats non analysés : aucun (sous-ensemble Liquidsoap couvert à 100 %)")
    print()
    st = donnees.get("station") or {}
    if st:
        print("Station : AzuraCast %s · Liquidsoap %s · TZ %s · export du %s"
              % (st.get("azuracast"), st.get("liquidsoap"), st.get("tz"),
                 st.get("export_le")))
        if st.get("relais"):
            print("Relais mercredi : %s (buffer %.0f s)" % (st["relais"]["url"],
                                                          st["relais"]["buffer"]))
        if st.get("toth_smooth"):
            print("TOTH : smooth_add(duration=%ss, p=%s) — active %s"
                  % (st["toth_smooth"]["duree"], st["toth_smooth"]["p"],
                     st["toth_smooth"]["active"]))
        print("standard_playlists vide : %s — rotation servie par nextsong (backend)"
              % ("oui" if st.get("standard_playlists_vide") else "non"))
        pl = donnees.get("playlists_station") or []
        if pl:
            n_seq = sum(1 for p in pl if p["role"] == "sequence")
            n_toth = sum(1 for p in pl if p["role"] == "toth")
            n_libre = sum(1 for p in pl if p["role"] == "libre")
            n_rot = sum(1 for p in pl if p.get("rotation_candidate"))
            print("Sources playlist_* : %d (séquences %d · TOTH %d · libres %d, "
                  "dont candidates rotation %d)" % (len(pl), n_seq, n_toth, n_libre, n_rot))
        print()
    print("Occurrences par jour (minute par minute, 7 jours — séquences) :")
    for j in range(1, 8):
        print("  %s (%s) : %d déclenchements"
              % (JOURS[j].ljust(9), JOURS_COURT[j], meta["total_par_jour"][str(j)]))
    print()
    print("Par famille (triggers / occurrences semaine) :")
    for f in donnees["familles"]:
        if f["cle"] != "rotation":
            print("  %-28s %-12s %3d déclencheurs  %4d occurrences"
                  % (f["label"], ("prio %s" % f["prio"]) if f["prio"] is not None
                     else "hors échelle", f["nb_triggers"], f["nb_occ"]))
    print()
    c = meta["controle"]
    if c:
        etat = "OK" if c["ok"] else "ÉCART"
        print("Contrôle %s : attendu %d, calculé %d -> %s"
              % (c["libelle"], c["attendu"], c["calcule"], etat))
    vides = [t for t in donnees["triggers"] if not t["occ"]]
    if vides:
        print("ATTENTION : %d déclencheur(s) sans aucune occurrence (jours exclus) :"
              % len(vides))
        for t in vides[:10]:
            print("  - ligne %d : %s | %s" % (t["ligne"], t["label"], t["predicat"][:60]))
    return not meta["non_analyses"] and (not meta["controle"] or meta["controle"]["ok"])


# ================================================================== HTML
MODELE_HTML = r"""<!doctype html>
<html lang="fr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="light">
<title>Grille des séquences</title>
<style>
:root{
  --bg:#F1F5F9; --panneau:#FFFFFF; --encre:#1E293B; --encre2:#475569;
  --muet:#64748B; --ligne:#E2E8F0; --ligne2:#CBD5E1; --accent:#0F172A;
  --rouge:#B91C1C; --orange:#B45309; --vert:#047857; --fond-clair:#F8FAFC;
}
*{box-sizing:border-box}
html,body{margin:0;padding:0}
body{background:var(--bg);color:var(--encre);
  font:14px/1.55 "Segoe UI",system-ui,-apple-system,Roboto,"Helvetica Neue",Arial,sans-serif;
  font-variant-numeric:tabular-nums}
.page{max-width:1280px;margin:0 auto;padding:18px 20px 46px}
h1{font-size:21px;margin:0;letter-spacing:-.2px}
.entete{display:flex;flex-wrap:wrap;gap:8px 14px;align-items:baseline}
.sous-titre{color:var(--muet);font-size:12.5px}
.chips{display:flex;flex-wrap:wrap;gap:6px;margin-top:10px}
.chip{display:inline-flex;align-items:center;gap:6px;background:var(--panneau);
  border:1px solid var(--ligne);border-radius:16px;padding:3px 11px;font-size:11.5px;color:var(--encre2)}
.chip .pt{width:8px;height:8px;border-radius:50%}
.chip.ok{border-color:#A7F3D0;background:#ECFDF5;color:var(--vert);font-weight:600}
.chip.ko{border-color:#FECACA;background:#FEF2F2;color:var(--rouge);font-weight:600}
.onglets{display:flex;gap:6px;flex-wrap:wrap;margin-top:16px}
.onglet{border:1px solid var(--ligne2);background:var(--panneau);border-radius:8px;
  padding:7px 13px;cursor:pointer;font-size:13px;color:var(--encre2);font-family:inherit}
.onglet .n{font-size:10.5px;color:var(--muet);margin-left:5px}
.onglet.actif{background:var(--accent);border-color:var(--accent);color:#fff}
.onglet.actif .n{color:#CBD5E1}
.barre{display:flex;gap:12px;align-items:center;flex-wrap:wrap;margin-top:14px}
#recherche{flex:0 1 320px;border:1px solid var(--ligne2);border-radius:8px;
  padding:7px 11px;font-size:13px;font-family:inherit;color:var(--encre);background:#fff}
.filtres{display:flex;gap:6px;flex-wrap:wrap}
.filtre{display:flex;align-items:center;gap:6px;border:1px solid var(--ligne2);border-radius:20px;
  padding:3px 10px;font-size:11.5px;cursor:pointer;user-select:none;color:var(--encre2);background:#fff}
.filtre .pt{width:9px;height:9px;border-radius:50%}
.filtre.off{opacity:.38;border-style:dashed}
.actions{margin-left:auto;display:flex;gap:8px}
.btn{border:1px solid var(--ligne2);background:#fff;border-radius:8px;padding:7px 12px;
  font-size:12.5px;cursor:pointer;color:var(--encre2);font-family:inherit}
.btn-fonce{background:var(--accent);color:#fff;border-color:var(--accent)}
.btn:hover,.onglet:hover{filter:brightness(.96)}
.cadre{background:var(--panneau);border:1px solid var(--ligne);border-radius:12px;
  padding:16px 18px;margin-top:14px;box-shadow:0 1px 2px rgba(15,23,42,.04)}
.cadre-titre{font-size:14.5px;font-weight:600;display:flex;flex-wrap:wrap;gap:4px 12px;align-items:baseline}
.cadre-titre .sous{font-weight:400;font-size:12px;color:var(--muet)}
.aide{font-size:11.5px;color:var(--muet);margin-top:4px}
/* ---- journée ---- */
.axe{display:flex;height:26px;margin-top:12px}
.axe .lib{flex:0 0 196px;font-size:10.5px;color:var(--muet);display:flex;align-items:flex-end;padding:0 0 2px 2px}
.axe .grad{position:relative;flex:1}
.tick{position:absolute;bottom:12px;height:9px;width:1px;background:var(--ligne2)}
.tick.majeur{bottom:8px;height:13px;background:#94A3B8}
.tick-lbl{position:absolute;bottom:-2px;font-size:10px;color:var(--muet);transform:translateX(-50%)}
.lane{display:flex;align-items:stretch;border-top:1px solid var(--ligne)}
.lane:last-child{border-bottom:1px solid var(--ligne)}
.lane-lib{flex:0 0 196px;padding:5px 10px 5px 2px;display:flex;flex-direction:column;justify-content:center;gap:1px}
.lane-lib b{color:var(--encre);font-size:12px}
.lane-lib .cnt{font-size:10.5px;color:var(--muet)}
.lane-piste{position:relative;flex:1;height:38px}
.lane-piste .grid{position:absolute;top:0;bottom:0;width:1px;background:rgba(148,163,184,.22)}
.bloc{position:absolute;top:7px;height:24px;border-radius:5px;border:1.5px solid;cursor:pointer;min-width:3px}
.instant{position:absolute;top:14px;width:11px;height:11px;transform:translateX(-5.5px) rotate(45deg);
  border-radius:2.5px;cursor:pointer}
.bloc:hover,.instant:hover{filter:brightness(.85);z-index:6}
.attenu{opacity:.22}
.vide-jour{padding:26px 10px;text-align:center;color:var(--encre2)}
.vide-jour .gros{font-size:15px;font-weight:600;color:var(--encre)}
.vide-jour .note{font-size:12.5px;color:var(--muet);margin-top:6px;max-width:640px;margin-left:auto;margin-right:auto}
/* ---- semaine ---- */
.sem-grid{display:grid;grid-template-columns:108px repeat(24,1fr) 46px;gap:1px;
  background:var(--ligne);border:1px solid var(--ligne);border-radius:9px;overflow:hidden;margin-top:12px}
.sem-head{background:var(--fond-clair);font-size:9px;color:var(--muet);text-align:center;padding:4px 0}
.sem-jour{background:var(--fond-clair);font-size:11.5px;color:var(--encre2);
  padding:5px 7px;display:flex;flex-direction:column;justify-content:center;line-height:1.25}
.sem-jour b{color:var(--encre);font-size:12px}
.sem-cell{background:#fff;min-height:36px;padding:3px 2px;display:flex;flex-wrap:wrap;
  gap:2px;align-content:center;justify-content:center;cursor:pointer}
.sem-cell:hover{outline:2px solid #94A3B8;outline-offset:-2px;z-index:2;position:relative}
.sem-cell.creux{background:#FBFCFD}
.sem-cell.attenu{opacity:.25}
.sem-total{background:#fff;font-size:11px;color:var(--muet);display:flex;align-items:center;justify-content:center}
.sem-pt{width:7px;height:7px;border-radius:50%;display:inline-block}
/* ---- heure ---- */
.selecteurs{display:flex;flex-wrap:wrap;gap:10px;align-items:center;margin-top:12px}
.sel-jours{display:flex;gap:4px;flex-wrap:wrap}
.sel-j{border:1px solid var(--ligne2);background:#fff;border-radius:6px;padding:4px 9px;
  font-size:11.5px;cursor:pointer;color:var(--encre2);font-family:inherit}
.sel-j.actif{background:var(--accent);color:#fff;border-color:var(--accent)}
select{border:1px solid var(--ligne2);border-radius:6px;padding:4px 8px;font-size:12.5px;font-family:inherit;color:var(--encre);background:#fff}
.patron-ligne{display:flex;align-items:center;border-top:1px dashed var(--ligne)}
.patron-lib{flex:0 0 196px;padding:2px 10px 2px 2px;font-size:11px;color:var(--encre2);line-height:1.3}
.patron-lib b{color:var(--encre);font-size:11.5px;display:block}
.patron-cases{flex:1;display:grid;grid-template-columns:repeat(60,1fr);height:26px}
.case{position:relative;border-left:1px solid rgba(148,163,184,.16)}
.marque{position:absolute;left:1px;right:1px;top:5px;bottom:5px;border-radius:3px;cursor:pointer}
.pointe{position:absolute;left:50%;top:50%;width:9px;height:9px;transform:translate(-50%,-50%) rotate(45deg);border-radius:2px;cursor:pointer}
.bande-fond{position:relative;flex:1;height:66px;background:var(--fond-clair);
  border:1px solid var(--ligne);border-radius:9px;overflow:hidden}
.rotation-fond{position:absolute;inset:0;display:flex;align-items:center;justify-content:center;
  color:#94A3B8;font-size:11px;letter-spacing:.6px;text-transform:uppercase}
.bloc-heure{position:absolute;top:10px;height:30px;border-radius:6px;border:1.5px solid;
  cursor:pointer;display:flex;align-items:center;justify-content:center;overflow:hidden;
  font-size:9.5px;font-weight:700;letter-spacing:.3px;white-space:nowrap}
.instant-heure{position:absolute;top:22px;width:13px;height:13px;transform:translateX(-6.5px) rotate(45deg);
  border-radius:3px;cursor:pointer}
.grad-min{position:absolute;bottom:0;height:16px;width:1px;background:rgba(148,163,184,.28)}
.lbl-min{position:absolute;bottom:0;font-size:9.5px;color:var(--muet);transform:translateX(-50%)}
.rapport-min{display:flex;margin-top:2px}
.rapport-min .lib{flex:0 0 196px;font-size:10px;color:var(--muet)}
.rapport-min .grad{position:relative;flex:1;height:14px}
.evt{border:1px solid var(--ligne);border-radius:10px;padding:10px 13px;margin-top:10px;background:#fff}
.evt.attenu{opacity:.3}
.evt-titre{display:flex;align-items:center;gap:9px;flex-wrap:wrap;font-size:13px}
.pastille{width:11px;height:11px;border-radius:3.5px;flex:0 0 auto}
.badge-n{font-size:10.5px;color:var(--encre2);background:var(--fond-clair);
  border:1px solid var(--ligne);border-radius:10px;padding:1px 8px}
.evt-note{font-size:11px;color:var(--muet);width:100%;margin-top:1px;max-width:920px}
.chaine{display:flex;flex-wrap:wrap;gap:5px;align-items:stretch;margin-top:9px}
.segment{display:flex;align-items:center;gap:8px;border:1px solid var(--ligne2);
  border-left:3px solid var(--c,#94A3B8);border-radius:8px;padding:5px 10px;background:#fff}
.segment .badge{font-size:9px;font-weight:700;color:#fff;border-radius:4px;padding:1px 5px;flex:0 0 auto}
.segment[data-prio="haute"] .badge{background:#0F766E}
.segment[data-prio="basse"] .badge{background:#94A3B8}
.seg-nom{font-weight:600;font-size:12.5px}
.seg-role{font-size:9.5px;color:var(--muet);text-transform:uppercase;letter-spacing:.5px}
.seg-titres{font-size:10.5px;color:var(--encre2)}
.seg-titres.vide{color:var(--orange);font-weight:700}
.seg-titres.absent{color:var(--rouge);font-weight:700}
.fleche{color:#94A3B8;font-size:12px;align-self:center}
.echelle{display:flex;flex-wrap:wrap;gap:5px;align-items:center;margin-top:10px}
.ech{display:flex;align-items:center;gap:6px;border:1px solid var(--ligne2);border-radius:6px;
  padding:3px 8px;font-size:11px;background:var(--fond-clair);color:var(--encre2)}
.ech .num{font-weight:700;font-size:11.5px}
.sous-cadre{margin-top:18px}
/* ---- tableau ---- */
.contour-tabl{overflow:auto;border:1px solid var(--ligne);border-radius:9px;margin-top:12px}
table.tabl{width:100%;border-collapse:collapse;font-size:12px;background:#fff}
.tabl th{position:sticky;top:0;background:var(--fond-clair);text-align:left;font-size:10.5px;
  letter-spacing:.4px;color:var(--muet);padding:8px 10px;border-bottom:1px solid var(--ligne2);white-space:nowrap}
.tabl td{padding:7px 10px;border-bottom:1px solid var(--ligne);vertical-align:top}
.tabl tr:hover td{background:#FAFBFC}
.col-ligne{color:var(--muet);font-size:11px;white-space:nowrap}
.mono{font-family:ui-monospace,Consolas,"Courier New",monospace;font-size:11px;color:var(--encre2)}
.mini-chip{display:inline-flex;align-items:center;gap:4px;border:1px solid var(--ligne2);
  border-radius:4px;padding:0 5px;font-size:10.5px;margin:1px 2px 1px 0;background:#fff;color:var(--encre2)}
.mini-chip .pt{width:6px;height:6px;border-radius:2px}
.tabl-note{font-size:10.5px;color:var(--muet);margin-top:2px;max-width:420px}
/* ---- chaîne audio ---- */
.chaine-col{display:flex;flex-direction:column;margin-top:12px}
.maillon{border:1px solid var(--ligne);border-left:4px solid var(--mc,#94A3B8);
  border-radius:10px;background:#fff;padding:10px 14px}
.maillon-tete{display:flex;align-items:center;gap:10px;flex-wrap:wrap}
.maillon-num{font-weight:700;font-size:11px;color:#fff;background:var(--mc,#94A3B8);
  border-radius:50%;min-width:20px;height:20px;display:inline-flex;align-items:center;
  justify-content:center;flex:0 0 auto}
.maillon-tete b{font-size:13.5px}
.maillon-tag{font-size:10.5px;color:var(--encre2);background:var(--fond-clair);
  border:1px solid var(--ligne);border-radius:10px;padding:1px 8px}
.maillon-code{font-family:ui-monospace,Consolas,"Courier New",monospace;font-size:10.5px;
  color:var(--encre2);background:var(--fond-clair);border:1px dashed var(--ligne2);
  border-radius:6px;padding:4px 8px;margin-top:6px;overflow-wrap:anywhere}
.maillon-note{font-size:11.5px;color:var(--encre2);margin-top:5px;line-height:1.5}
.maillon-fleche{align-self:center;color:#94A3B8;font-size:11px;margin:2px 0;
  display:flex;align-items:center;gap:8px}
.maillon-fleche::before{content:"";width:1px;height:10px;background:#CBD5E1;margin-left:11px}
.reglages{display:flex;flex-wrap:wrap;gap:6px;margin-top:10px}
.regl{border:1px solid var(--ligne2);border-radius:8px;background:var(--fond-clair);
  padding:4px 10px;font-size:11.5px;color:var(--encre2)}
.regl b{color:var(--encre)}
/* ---- playlists ---- */
.pl-barre{display:flex;gap:10px;flex-wrap:wrap;align-items:center;margin-top:12px}
.pl-filtre{border:1px solid var(--ligne2);background:#fff;border-radius:20px;
  padding:4px 12px;font-size:11.5px;cursor:pointer;font-family:inherit;color:var(--encre2)}
.pl-filtre.actif{background:var(--accent);color:#fff;border-color:var(--accent)}
#pl-recherche{flex:0 1 280px;border:1px solid var(--ligne2);border-radius:8px;
  padding:6px 10px;font-size:12.5px;font-family:inherit;color:var(--encre)}
.role-chip{display:inline-flex;align-items:center;gap:5px;border-radius:5px;
  padding:1px 7px;font-size:10.5px;font-weight:600;border:1px solid transparent}
.role-seq{background:#E0F2FE;color:#075985;border-color:#BAE6FD}
.role-toth{background:#FEF3C7;color:#92400E;border-color:#FDE68A}
.role-libre{background:#F1F5F9;color:#475569;border-color:#E2E8F0}
.role-rot{background:#DCFCE7;color:#166534;border-color:#BBF7D0}
.pl-note{font-size:10.5px;color:var(--muet);margin-top:1px;max-width:520px}
/* ---- lane rotation ---- */
.bloc.fond-rotation{border:1.5px dashed #94A3B8;background:rgba(148,163,184,.13);
  display:flex;align-items:center;justify-content:center;font-size:9px;color:#64748B;
  letter-spacing:.6px;font-weight:700;overflow:hidden;white-space:nowrap}
/* ---- pied / infobulle ---- */
.pied{margin-top:20px;color:var(--muet);font-size:11.8px;line-height:1.65}
.pied .legende{display:flex;flex-wrap:wrap;gap:7px;margin-bottom:9px}
.leg-chip{display:inline-flex;align-items:center;gap:6px;background:#fff;border:1px solid var(--ligne);
  border-radius:14px;padding:2px 10px;font-size:11px;color:var(--encre2)}
.leg-chip .pt{width:9px;height:9px;border-radius:3px}
.infobulle{position:fixed;z-index:60;max-width:380px;background:#0F172A;color:#E2E8F0;
  border-radius:9px;padding:10px 13px;font-size:11.8px;line-height:1.55;
  box-shadow:0 10px 28px rgba(2,6,23,.4);pointer-events:none}
.infobulle h4{margin:0 0 4px;font-size:12.5px;color:#fff}
.infobulle .tt-champ{color:#94A3B8}
.infobulle .tt-chemin{color:#CBD5E1;word-break:break-all}
@media print{
  body{background:#fff}
  .onglets,.barre,.actions{display:none!important}
  .cadre{box-shadow:none;break-inside:avoid}
  .page{padding:0}
}
@media (max-width:920px){
  .lane-lib,.patron-lib,.axe .lib,.rapport-min .lib{flex-basis:118px}
  .lane-lib b{font-size:11px}
}
</style>
</head>
<body>
<div class="page">
  <header>
    <div class="entete"><h1 id="titre"></h1><span class="sous-titre" id="sousTitre"></span></div>
    <div class="chips" id="chips"></div>
  </header>
  <nav class="onglets" id="onglets"></nav>
  <div class="barre">
    <input id="recherche" type="search" placeholder="Rechercher : playlist, séquence, prédicat…">
    <div class="filtres" id="filtres"></div>
    <div class="actions">
      <button id="btnCsv" class="btn" title="Occurrences du jour affiché">Exporter CSV (jour)</button>
      <button id="btnImprimer" class="btn btn-fonce">Imprimer</button>
    </div>
  </div>
  <main>
    <section id="vue-semaine" class="vue"></section>
    <section id="vue-jour" class="vue"></section>
    <section id="vue-heure" class="vue"></section>
    <section id="vue-tableau" class="vue"></section>
    <section id="vue-chaine" class="vue"></section>
    <section id="vue-playlists" class="vue"></section>
  </main>
  <footer class="pied" id="pied"></footer>
</div>
<div id="infobulle" class="infobulle" hidden></div>
<script id="donnees" type="application/json">__DONNEES__</script>
<script>
(function(){
"use strict";
var D=JSON.parse(document.getElementById("donnees").textContent);
var JJ=[null,"Lundi","Mardi","Mercredi","Jeudi","Vendredi","Samedi","Dimanche"];
var JC=[null,"LUN","MAR","MER","JEU","VEN","SAM","DIM"];
var FAM={}; D.familles.forEach(function(f){FAM[f.cle]=f;});

var etat={vue:"jour",jour:1,heure:9,q:""};
etat.filtres={}; D.familles.forEach(function(f){etat.filtres[f.cle]=true;});
(function(){var d=new Date().getDay(); if(d>=1&&d<=7) etat.jour=d;})();
if(!D.meta.total_par_jour[String(etat.jour)]){
  for(var jj=1;jj<=7;jj++){ if(D.meta.total_par_jour[String(jj)]){etat.jour=jj;break;} }
}

/* index : toutes les occurrences par jour (les filtres s'appliquent au rendu) */
var parJour={};
(function(){
  for(var j=1;j<=7;j++){
    var arr=[];
    D.triggers.forEach(function(t){
      (t.occ[String(j)]||[]).forEach(function(p){ arr.push({t:t,s:p[0],e:p[1]}); });
    });
    arr.sort(function(a,b){ return (a.s-b.s)||(FAM[a.t.famille].prio-FAM[b.t.famille].prio); });
    parJour[j]=arr;
  }
})();

/* ---------------- utilitaires ---------------- */
function fmt(m){var h=Math.floor(m/60),mm=m%60;return (h<10?"0":"")+h+"h"+(mm<10?"0":"")+mm;}
function fmtMin(m){return (m<10?"0":"")+m;}
function esc(s){return String(s==null?"":s).replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;").replace(/"/g,"&quot;");}
function rgba(hex,a){var n=parseInt(hex.slice(1),16);return "rgba("+(n>>16&255)+","+(n>>8&255)+","+(n&255)+","+a+")";}
function visible(t){return !!etat.filtres[t.famille];}
function courtFamille(t){var x=t.label.split(" — ");return x[0];}
function correspond(t){
  if(!etat.q) return true;
  var q=etat.q.toLowerCase();
  if(t.label.toLowerCase().indexOf(q)>=0) return true;
  if((t.note||"").toLowerCase().indexOf(q)>=0) return true;
  if(t.predicat.toLowerCase().indexOf(q)>=0) return true;
  for(var i=0;i<t.chaine.length;i++){
    if(t.chaine[i].court.toLowerCase().indexOf(q)>=0) return true;
    if(t.chaine[i].var.toLowerCase().indexOf(q)>=0) return true;
  }
  return false;
}
var bulle=document.getElementById("infobulle");
function montrer(e,html){bulle.innerHTML=html;bulle.hidden=false;deplacer(e);}
function deplacer(e){
  var x=e.clientX+14,y=e.clientY+16,r=bulle.getBoundingClientRect();
  if(x+r.width>innerWidth-8) x=Math.max(8,innerWidth-r.width-8);
  if(y+r.height>innerHeight-8) y=Math.max(8,e.clientY-r.height-12);
  bulle.style.left=x+"px";bulle.style.top=y+"px";
}
function cacher(){bulle.hidden=true;}
function tip(el,html){
  el.addEventListener("mouseenter",function(e){montrer(e,html);});
  el.addEventListener("mousemove",deplacer);
  el.addEventListener("mouseleave",cacher);
}
function el(tag,cls,parent){var d=document.createElement(tag);if(cls)d.className=cls;if(parent)parent.appendChild(d);return d;}

/* infobulle d'une occurrence */
function infoOcc(o){
  var t=o.t,f=FAM[t.famille];
  var fen=(o.s===o.e)?("déclenchement ponctuel à "+fmt(o.s))
                     :(fmt(o.s)+" → "+fmt(o.e)+" (fenêtre du prédicat)");
  var ch=t.chaine.map(function(c){return c.court;}).join(" → ");
  var h="<h4>"+esc(t.label)+"</h4>"
    +"<div><span class='tt-champ'>"+esc(f.label)+" · "+esc(fen)+"</span></div>";
  if(ch) h+="<div class='tt-chemin'>"+esc(ch)+"</div>";
  if(t.pistes) h+="<div><span class='tt-champ'>"+t.pistes+" piste(s) enfilée(s) — ordre réel des push</span></div>";
  if(t.note) h+="<div class='tt-chemin'>note : "+esc(t.note)+"</div>";
  h+="<div class='tt-champ'>ligne "+t.ligne+" · prédicat : "+esc(t.predicat)+"</div>";
  return h;
}

/* ---------------- en-tête / barre / onglets ---------------- */
(function(){
  document.title=D.meta.titre;
  document.getElementById("titre").textContent=D.meta.titre;
  var st=D.meta.total_par_jour,total=0;
  for(var j=1;j<=7;j++) total+=st[String(j)];
  document.getElementById("sousTitre").textContent=
    D.meta.mode_export
    ? "grille de la station — séquences dans l'heure et sur la journée, rotation AutoDJ, TOTH et relais"
    : "séquences programmées du script Liquidsoap — vue heure et journée";
  var c=document.getElementById("chips"),h="";
  h+="<span class='chip'>"+esc(D.meta.fichier)+(D.meta.version?" · "+esc(D.meta.version):"")
    +(D.meta.date_script?" (du "+esc(D.meta.date_script)+")":"")+"</span>";
  if(D.meta.mode_export&&D.station){
    h+="<span class='chip'>export station : AzuraCast "+esc(D.station.azuracast||"?")
      +" · Liquidsoap "+esc(D.station.liquidsoap||"?")+" · TZ "+esc(D.station.tz||"?")+"</span>";
  }
  if(D.meta.totaux){
    h+="<span class='chip'>"+D.meta.totaux.sequences+" déclencheurs séquences · "
      +D.meta.totaux.toth+" TOTH · "+D.meta.totaux.relais+" relais</span>";
    h+="<span class='chip'>"+total+" déclenchements séquences / semaine"
      +" (+ "+D.meta.totaux.toth*7+" TOTH)</span>";
  }else{
    h+="<span class='chip'>"+D.meta.nb_triggers+" déclencheurs thread.when</span>";
    h+="<span class='chip'>"+total+" déclenchements / semaine</span>";
  }
  if(D.meta.controle){
    h+="<span class='chip "+(D.meta.controle.ok?"ok":"ko")+"'>contrôle "+esc(D.meta.controle.libelle)
      +" : "+D.meta.controle.calcule+" / "+D.meta.controle.attendu+(D.meta.controle.ok?" ✓":" ÉCART")+"</span>";
  }
  if(D.meta.non_analyses&&D.meta.non_analyses.length){
    h+="<span class='chip ko'>"+D.meta.non_analyses.length+" prédicat(s) non analysé(s)</span>";
  }
  if(D.meta.m3u_dir) h+="<span class='chip'>comptage des pistes : "+esc(D.meta.m3u_dir)+"</span>";
  c.innerHTML=h;
})();

function renderOnglets(){
  var o=document.getElementById("onglets");o.innerHTML="";
  function aj(nom,cle,badge,fn){
    var b=el("button","onglet"+(cle?" actif":""),o);
    b.innerHTML=esc(nom)+(badge!=null&&badge!==""?' <span class="n">'+badge+"</span>":"");
    b.onclick=fn;
  }
  if(D.station) aj("CHAÎNE",etat.vue==="chaine","",function(){etat.vue="chaine";render();});
  aj("SEMAINE",etat.vue==="semaine","",function(){etat.vue="semaine";render();});
  for(var j=1;j<=7;j++){
    (function(j){
      aj(JC[j],etat.vue==="jour"&&etat.jour===j,D.meta.total_par_jour[String(j)],function(){
        etat.vue="jour";etat.jour=j;render();});
    })(j);
  }
  aj("HEURE",etat.vue==="heure","",function(){etat.vue="heure";render();});
  aj("TABLEAU",etat.vue==="tableau",D.triggers.length,function(){etat.vue="tableau";render();});
  if(D.playlists_station&&D.playlists_station.length)
    aj("PLAYLISTS",etat.vue==="playlists",D.playlists_station.length,
       function(){etat.vue="playlists";render();});
}
function renderFiltres(){
  var o=document.getElementById("filtres");o.innerHTML="";
  D.familles.forEach(function(f){
    var b=el("button","filtre"+(etat.filtres[f.cle]?"":" off"),o);
    b.innerHTML="<span class='pt' style='background:"+f.couleur+"'></span>"+esc(f.label);
    b.onclick=function(){etat.filtres[f.cle]=!etat.filtres[f.cle];renderFiltres();render();};
  });
}

/* ---------------- vue SEMAINE ---------------- */
function renderSemaine(){
  var sec=document.getElementById("vue-semaine");
  var famsParHeure={};
  for(var j=1;j<=7;j++){
    famsParHeure[j]={};
    parJour[j].forEach(function(o){
      if(!visible(o.t))return;
      var h=Math.floor(o.s/60);
      famsParHeure[j][h]=famsParHeure[j][h]||{};
      famsParHeure[j][h][o.t.famille]=true;
    });
  }
  var h="<div class='cadre'><div class='cadre-titre'>La semaine"
    +"<span class='sous'>présence des séquences par heure — cliquez une case pour ouvrir le jour et l'heure</span></div>"
    +"<div class='sem-grid'>";
  h+="<div class='sem-head'></div>";
  for(var hh=0;hh<24;hh++) h+="<div class='sem-head'>"+(hh<10?"0":"")+hh+"</div>";
  h+="<div class='sem-head'>tot.</div>";
  for(var j2=1;j2<=7;j2++){
    h+="<div class='sem-jour'><b>"+JJ[j2]+"</b><span>"
      +D.meta.total_par_jour[String(j2)]+" décl.</span></div>";
    for(var hh2=0;hh2<24;hh2++){
      var fams=famsParHeure[j2][hh2]||{};
      var n=Object.keys(fams).length;
      var classe="sem-cell"+(n?"":" creux");
      var pts="";
      D.familles.forEach(function(f){
        if(f.cle==="rotation"||!fams[f.cle])return;
        var tx=false;
        for(var k=0;k<D.triggers.length;k++){
          var t=D.triggers[k];
          if(t.famille===f.cle&&!correspond(t)){continue;}
          if(t.famille===f.cle&&correspond(t)){tx=true;break;}
        }
        if(!tx)return;
        pts+="<span class='sem-pt' style='background:"+f.couleur+"'></span>";
      });
      if(n&&!pts) classe+=" attenu";
      h+="<div class='"+classe+"' data-j='"+j2+"' data-h='"+hh2+"'>"+pts+"</div>";
    }
    h+="<div class='sem-total'>"+D.meta.total_par_jour[String(j2)]+"</div>";
  }
  h+="</div>";
  if(D.meta.mode_export)
    h+="<div class='aide'>Fond sonore : rotation générale AutoDJ (nextsong) chaque heure hors séquences — le mercredi 06h00–23h30 est un relais distant (TOTH superposé chaque heure).</div>";
  if(D.meta.note_mercredi)
    h+="<div class='aide'>"+esc(D.meta.note_mercredi)+"</div>";
  h+="</div>";
  sec.innerHTML=h;
  Array.prototype.forEach.call(sec.querySelectorAll(".sem-cell"),function(cell){
    var j=+cell.getAttribute("data-j"),hh=+cell.getAttribute("data-h");
    var fams=famsParHeure[j][hh]||{};
    var noms=D.familles.filter(function(f){return fams[f.cle];})
      .map(function(f){return f.label;}).join(", ");
    if(noms) tip(cell,"<h4>"+JJ[j]+" "+fmt(hh*60)+" → "+fmt((hh+1)*60)+"</h4>"
      +"<div class='tt-chemin'>"+esc(noms)+"</div>");
    cell.onclick=function(){etat.vue="jour";etat.jour=j;etat.heure=hh;render();};
  });
}

/* ---------------- vue JOURNÉE ---------------- */
function renderJour(){
  var sec=document.getElementById("vue-jour"),j=etat.jour;
  var occs=parJour[j].filter(function(o){return visible(o.t);});
  var parFam={};
  occs.forEach(function(o){
    parFam[o.t.famille]=parFam[o.t.famille]||[];
    parFam[o.t.famille].push(o);
  });
  var famsAffichees=D.familles.filter(function(f){return f.cle!=="rotation"&&parFam[f.cle];});
  var h="<div class='cadre'><div class='cadre-titre'>La journée — "+JJ[j]
    +"<span class='sous'>timeline 24 h, une lane par séquence — cliquez un bloc pour ouvrir son heure</span></div>"
    +"<div class='aide'>▭ fenêtre du prédicat (plage horaire) · ◆ déclenchement ponctuel (instant)"
    +(D.station?" · bande grise pointillée = rotation AutoDJ (fond sonore)":"")+"</div>";
  if(!parJour[j].length){
    h+="<div class='vide-jour'><div class='gros'>Aucune séquence de ce script ne se déclenche le "+JJ[j].toLowerCase()+".</div>";
    if(j===3&&D.meta.note_mercredi) h+="<div class='note'>"+esc(D.meta.note_mercredi)+"</div>";
    h+="</div>";
  }else{
    h+="<div class='axe'><div class='lib'>heures</div><div class='grad' id='axe24'></div></div>";
    famsAffichees.forEach(function(f){
      h+="<div class='lane'><div class='lane-lib'><b>"+esc(f.label)+"</b>"
        +"<span class='cnt'>"+esc(f.file_lib||("file priorité n°"+f.prio))+" · "+parFam[f.cle].length+" déclench.</span></div>"
        +"<div class='lane-piste' id='piste-"+f.cle+"'></div></div>";
    });
    if(D.station){
      h+="<div class='lane'><div class='lane-lib'><b>Rotation générale</b>"
        +"<span class='cnt'>AutoDJ nextsong · fond sonore</span></div>"
        +"<div class='lane-piste' id='piste-rotation'></div></div>";
    }
  }
  h+="</div>";
  sec.innerHTML=h;
  if(!parJour[j].length)return;

  var axe=document.getElementById("axe24");
  for(var g=0;g<=24;g++){
    var t=el("div","tick"+(g%3===0?" majeur":""),axe);
    t.style.left=(g/24*100)+"%";
    if(g<24){
      var l=el("div","tick-lbl",axe);
      l.style.left=((g+0.5)/24*100)+"%";
      l.textContent=(g<10?"0":"")+g+"h";
    }
  }
  famsAffichees.forEach(function(f){
    var piste=document.getElementById("piste-"+f.cle);
    for(var g=0;g<=24;g++){
      var d=el("div","grid",piste);d.style.left=(g/24*100)+"%";
    }
    parFam[f.cle].forEach(function(o){
      var d;
      if(o.s===o.e){
        d=el("div","instant",piste);
        d.style.left=(o.s/1440*100)+"%";
        d.style.background=f.couleur;
      }else{
        d=el("div","bloc",piste);
        d.style.left=(o.s/1440*100)+"%";
        d.style.width=Math.max(0.22,(o.e-o.s+1)/1440*100)+"%";
        d.style.borderColor=f.couleur;
        d.style.background=rgba(f.couleur,0.15);
      }
      if(!correspond(o.t)) d.classList.add("attenu");
      tip(d,infoOcc(o));
      d.addEventListener("click",function(){
        etat.vue="heure";etat.heure=Math.floor(o.s/60);render();
      });
    });
  });
  /* lane rotation : fond sonore AutoDJ (export) */
  var pr=document.getElementById("piste-rotation");
  if(pr){
    for(var gr=0;gr<=24;gr++){
      var dg=el("div","grid",pr);dg.style.left=(gr/24*100)+"%";
    }
    var relaisOnMer=!!(D.station&&D.station.relais);
    var segments=(j===3&&relaisOnMer)?[[0,359],[1410,1439]]:[[0,1439]];
    segments.forEach(function(seg){
      var b=el("div","bloc fond-rotation",pr);
      b.style.left=(seg[0]/1440*100)+"%";
      b.style.width=((seg[1]-seg[0]+1)/1440*100)+"%";
      if(seg[1]-seg[0]+1>=1400) b.textContent="ROTATION AUTO-DJ (NEXTSONG)";
      else if(seg[1]-seg[0]+1>=300) b.textContent="ROTATION";
      tip(b,"<h4>Rotation générale — AutoDJ</h4>"
        +"<div class='tt-champ'>fond sonore : la radio est alimentée par la source "
        +"next_song (API « nextsong » AzuraCast) tant qu'aucune file de séquence "
        +"n'a de piste en attente.</div>"
        +(j===3&&relaisOnMer?"<div class='tt-champ'>mercredi : active seulement hors relais "
          +"(00h00–06h00 et 23h30–24h00) — de 06h00 à 23h30 le flux distant remplace tout.</div>":""));
    });
  }
}

/* patron de l'heure du jour sélectionné : familles -> minute -> {inst, heures} */
function patronJour(j){
  var p={};
  parJour[j].forEach(function(o){
    if(!visible(o.t))return;
    if(o.t.famille==="relais")return; /* fenêtre journée, pas un patron d'heure */
    var fam=o.t.famille;
    p[fam]=p[fam]||{};
    var hh=Math.floor(o.s/60);
    function marquer(m,inst){
      p[fam][m]=p[fam][m]||{inst:false,heures:{}};
      p[fam][m].inst=p[fam][m].inst||inst;
      p[fam][m].heures[hh]=true;
    }
    if(o.s===o.e){ marquer(o.s%60,true); }
    else{
      var a=o.s%60,b=o.e%60;
      if(b>=a){ for(var m=a;m<=b;m++) marquer(m,false); }
      else{ for(var m2=a;m2<60;m2++) marquer(m2,false); for(var m3=0;m3<=b;m3++) marquer(m3,false); }
    }
  });
  return p;
}

/* ---------------- vue HEURE ---------------- */
function renderHeure(){
  var sec=document.getElementById("vue-heure"),j=etat.jour,h=etat.heure;
  var occs=parJour[j].filter(function(o){return visible(o.t)
    &&o.s<(h+1)*60&&o.e>=h*60;});
  var pat=patronJour(j);
  var famsPatron=D.familles.filter(function(f){return f.cle!=="rotation"&&pat[f.cle];});

  var h2="<div class='cadre'><div class='cadre-titre'>L'heure — "+JJ[j]+" "+fmt(h*60)+" → "+fmt((h+1)*60)
    +"<span class='sous'>"+occs.length+" déclenchement(s) dans cette heure</span></div>"
    +"<div class='selecteurs'><div class='sel-jours'>";
  for(var j2=1;j2<=7;j2++) h2+="<button class='sel-j"+(j2===j?" actif":"")+"' data-j='"+j2+"'>"+JC[j2]+"</button>";
  h2+="</div><select id='selHeure'>";
  for(var hh=0;hh<24;hh++) h2+="<option value='"+hh+"'"+(hh===h?" selected":"")+">"+fmt(hh*60)+" – "+fmt((hh+1)*60)+"</option>";
  h2+="</select></div>";

  /* patron */
  h2+="<div class='sous-cadre'><div class='cadre-titre'>Patron de l'heure — "+JJ[j]
    +"<span class='sous'>positions récurrentes dans l'heure (toutes heures du jour confondues) — ▭ fenêtre · ◆ instant</span></div></div>";
  famsPatron.forEach(function(f){
    h2+="<div class='patron-ligne'><div class='patron-lib'><b>"+esc(f.label)+"</b>"+esc(f.file_lib||("file n°"+f.prio))+"</div>"
      +"<div class='patron-cases' id='pat-"+f.cle+"'></div></div>";
  });

  /* bande de l'heure concrète */
  var noteMer=(j===3&&D.station&&D.station.relais)
    ?" · mercredi : relais Mary de 06h00 à 23h30 (le TOTH passe au-dessus)":"";
  h2+="<div class='sous-cadre'><div class='cadre-titre'>Cette heure : "+fmt(h*60)+" → "+fmt((h+1)*60)
    +"<span class='sous'>le reste de l'heure est assuré par la rotation générale"+esc(noteMer)+"</span></div>"
    +"<div style='display:flex'><div class='patron-lib' style='height:66px'><b>rotation générale</b><br>AutoDJ<br><span style='font-weight:400'>le reste de l'heure</span></div>"
    +"<div class='bande-fond' id='bande'></div></div>"
    +"<div class='rapport-min'><div class='lib'>minutes</div><div class='grad' id='gradMin'></div></div>"
    +"<div class='aide'>durées réelles variables : chaque séquence s'enchaîne de façon continue jusqu'à épuisement de sa file</div></div>";

  /* chaînes */
  h2+="<div class='sous-cadre'><div class='cadre-titre'>Chaînes enfilées dans cette heure"
    +"<span class='sous'>ordre réel des push · H = priorité haute · B = priorité basse</span></div></div>";
  if(!occs.length) h2+="<div class='aide' style='padding:6px 2px'>Aucune séquence dans cette heure.</div>";
  occs.forEach(function(o,idx){
    var f=FAM[o.t.famille];
    var fen=(o.s===o.e)?fmt(o.s)+" (instant)":fmt(o.s)+" → "+fmt(o.e);
    h2+="<div class='evt' id='evt-"+idx+"'><div class='evt-titre'>"
      +"<span class='pastille' style='background:"+f.couleur+"'></span>"
      +"<b>"+esc(fen)+"</b> · "+esc(o.t.label)
      +"<span class='badge-n'>"+o.t.pistes+" piste"+(o.t.pistes>1?"s":"")+"</span>"
      +(o.t.note?"<span class='evt-note'>"+esc(o.t.note)+"</span>":"")
      +"</div><div class='chaine' id='ch-"+idx+"'></div></div>";
  });

  /* échelle des priorités */
  var famsEchelle=D.familles.filter(function(f){return f.prio!=null;});
  var famsHorsEchelle=D.familles.filter(function(f){return f.prio==null;});
  h2+="<div class='sous-cadre'><div class='cadre-titre'>Priorités des files (chaîne fallback du script)"
    +"<span class='sous'>en cas de simultanéité ou de chevauchement, la file au numéro le plus petit passe d'abord</span></div>"
    +"<div class='echelle'>";
  famsEchelle.forEach(function(f,idx){
    if(idx) h2+="<span class='fleche'>→</span>";
    h2+="<span class='ech'><span class='num' style='color:"+f.couleur+"'>"+f.prio+"</span> "+esc(f.label)+"</span>";
  });
  h2+="</div>";
  if(famsHorsEchelle.length){
    h2+="<div class='aide' style='margin-top:7px'>Hors échelle : "+famsHorsEchelle.map(function(f){
      return "<b style='color:"+f.couleur+"'>"+esc(f.label)+"</b> — "+esc(f.file_lib||"");
    }).join(" · ")+"</div>";
  }
  h2+="</div></div>";
  sec.innerHTML=h2;

  /* écouteurs sélecteurs */
  Array.prototype.forEach.call(sec.querySelectorAll(".sel-j"),function(b){
    b.onclick=function(){etat.jour=+b.getAttribute("data-j");render();};
  });
  document.getElementById("selHeure").onchange=function(){etat.heure=+this.value;render();};

  /* patron : remplissage */
  famsPatron.forEach(function(f){
    var cases=document.getElementById("pat-"+f.cle),data=pat[f.cle];
    for(var m=0;m<60;m++){
      var c=el("div","case",cases);
      var e=data[m];
      if(!e) continue;
      var heures=Object.keys(e.heures).map(function(x){return (x<10?"0":"")+x;}).join(", ");
      var html="<h4>"+esc(f.label)+"</h4><div class='tt-champ'>minute :"+fmtMin(m)
        +(e.inst?" (instant)":" (fenêtre)")+"</div><div class='tt-chemin'>heures : "+heures+"</div>";
      if(e.inst){
        var p=el("div","pointe",c);
        p.style.background=f.couleur;
        tip(p,html);
      }else{
        var p2=el("div","marque",c);
        p2.style.background=rgba(f.couleur,0.4);
        p2.style.borderBottom="2px solid "+f.couleur;
        tip(p2,html);
      }
    }
  });

  /* bande : fond rotation + grille + occurrences */
  var bande=document.getElementById("bande");
  for(var g=0;g<=60;g+=1){
    var d=el("div","grad-min",bande);
    d.style.left=(g/60*100)+"%";
    if(g%5===0) d.style.height="22px";
  }
  occs.forEach(function(o){
    var f=FAM[o.t.famille];
    var a=Math.max(o.s,h*60),b=Math.min(o.e,(h+1)*60-1);
    if(b<a) return;
    if(o.s===o.e){
      var d=el("div","instant-heure",bande);
      d.style.left=((a%60)/60*100)+"%";
      d.style.background=f.couleur;
      if(!correspond(o.t)) d.classList.add("attenu");
      tip(d,infoOcc(o));
    }else{
      var d2=el("div","bloc-heure",bande);
      d2.style.left=((a%60)/60*100)+"%";
      d2.style.width=((b-a+1)/60*100)+"%";
      d2.style.borderColor=f.couleur;
      d2.style.background=rgba(f.couleur,0.16);
      d2.style.color=f.couleur;
      if((b-a+1)>=10) d2.textContent=courtFamille(o.t);
      if(!correspond(o.t)) d2.classList.add("attenu");
      tip(d2,infoOcc(o));
    }
  });
  var grad=document.getElementById("gradMin");
  for(var g2=0;g2<60;g2+=5){
    var l=el("div","lbl-min",grad);
    l.style.left=((g2+0.5)/60*100)+"%";
    l.textContent=fmtMin(g2);
  }

  /* chaînes */
  occs.forEach(function(o,idx){
    var cont=document.getElementById("ch-"+idx);
    var f=FAM[o.t.famille];
    o.t.chaine.forEach(function(c,i){
      if(i) el("span","fleche",cont).textContent="→";
      var s=el("div","segment",cont);
      s.setAttribute("data-prio",c.prio);
      s.style.setProperty("--c",f.couleur);
      var gauche=el("span","badge",s);
      gauche.textContent=(c.prio==="haute"?"H":"B");
      var corps=el("div",null,s);
      var role=el("div","seg-role",corps); role.textContent=c.role;
      var nom=el("div","seg-nom",corps); nom.textContent=c.court;
      if(c.titres!=null){
        var st=el("div","seg-titres"+(c.titres<0?" absent":(c.titres===0?" vide":"")),corps);
        st.textContent=(c.titres<0?"fichier .m3u absent":(c.titres===0?"0 piste — fichier vide":c.titres+" piste"+(c.titres>1?"s":"")));
      }
    });
    if(!correspond(o.t)) document.getElementById("evt-"+idx).classList.add("attenu");
  });
}

/* ---------------- vue TABLEAU ---------------- */
function renderTableau(){
  var sec=document.getElementById("vue-tableau");
  var h="<div class='cadre'><div class='cadre-titre'>Inventaire des déclencheurs"
    +"<span class='sous'>"+D.meta.nb_triggers+" thread.when — filtré par séquence et recherche</span></div>"
    +"<div class='contour-tabl'><table class='tabl'><thead><tr>"
    +"<th>Ligne</th><th>Séquence</th><th>Libellé</th><th>Jours</th><th>Prédicat</th><th>Décl./sem.</th><th>Pistes</th><th>Chaîne enfilée (ordre des push)</th>"
    +"</tr></thead><tbody>";
  D.familles.forEach(function(f){
    if(f.cle==="rotation")return;
    D.triggers.forEach(function(t){
      if(t.famille!==f.cle)return;
      if(!visible(t)||!correspond(t))return;
      var jours=[],occ=0;
      for(var j=1;j<=7;j++){
        var o=t.occ[String(j)]||[];
        if(o.length){jours.push(JC[j]);occ+=o.length;}
      }
      var chaine=t.chaine.map(function(c){
        return "<span class='mini-chip"+(c.titres!=null&&c.titres<0?" absent":"")+"'>"
          +"<span class='pt' style='background:"+(c.prio==="haute"?"#0F766E":"#94A3B8")+"'></span>"
          +esc(c.court)+(c.prio==="haute"?"":" · B")+"</span>";
      }).join("");
      h+="<tr><td class='col-ligne'>l."+t.ligne+"</td>"
        +"<td><span class='mini-chip'><span class='pt' style='background:"+f.couleur+"'></span>"+esc(f.label)+"</span></td>"
        +"<td><b>"+esc(t.label)+"</b>"+(t.note?"<div class='tabl-note'>"+esc(t.note)+"</div>":"")+"</td>"
        +"<td>"+jours.join(" ")+"</td>"
        +"<td class='mono'>"+esc(t.predicat)+"</td>"
        +"<td>"+occ+"</td><td>"+t.pistes+"</td><td>"+chaine+"</td></tr>";
    });
  });
  h+="</tbody></table></div>";
  if(D.meta.non_analyses&&D.meta.non_analyses.length){
    h+="<div class='aide' style='color:var(--rouge)'>Prédicats non analysés : "
      +D.meta.non_analyses.map(function(na){return "l."+na.ligne+" ("+esc(na.erreur)+")";}).join(" · ")+"</div>";
  }
  h+="</div>";
  sec.innerHTML=h;
}

/* ---------------- vue CHAÎNE AUDIO (export) ---------------- */
function renderChaine(){
  var sec=document.getElementById("vue-chaine");
  if(!D.station){sec.innerHTML="";return;}
  var s=D.station;
  var couleurs={"Sortie Icecast":"#0F172A","DJ en direct (live)":"#0F766E",
    "TOP HORAIRE — superposition":"#D97706","RELAIS MERCREDI (programmation Mary)":"#7C3AED",
    "Requêtes d'auditeurs":"#0369A1","SÉQUENCES — custom config pre_fade":"#EE7733",
    "ROTATION GÉNÉRALE — AutoDJ":"#94A3B8","Sources":"#64748B"};
  var h="<div class='cadre'><div class='cadre-titre'>Chaîne audio complète — de la sortie vers les sources"
    +"<span class='sous'>chaque étage PREND LA MAIN sur celui du dessous · lecture du .liq exporté</span></div>"
    +"<div class='chaine-col'>";
  s.chaine.forEach(function(m,idx){
    if(idx) h+="<div class='maillon-fleche'>▼ prend la main sur</div>";
    var coul=m.couleur||couleurs[m.titre]||"#94A3B8";
    h+="<div class='maillon' style='--mc:"+coul+"'>"
      +"<div class='maillon-tete'><span class='maillon-num'>"+(idx+1)+"</span><b>"+esc(m.titre)+"</b>"
      +(m.tag?"<span class='maillon-tag'>"+esc(m.tag)+"</span>":"")+"</div>"
      +"<div class='maillon-code'>"+esc(m.code)+"</div>"
      +m.notes.map(function(n){return "<div class='maillon-note'>· "+esc(n)+"</div>";}).join("")
      +"</div>";
  });
  h+="</div>";
  /* réglages */
  h+="<div class='sous-cadre'><div class='cadre-titre'>Réglages & repères de l'export"
    +"<span class='sous'>clé API volontairement absente de cette page</span></div>"
    +"<div class='reglages'>";
  if(s.azuracast) h+="<span class='regl'><b>AzuraCast</b> "+esc(s.azuracast)+"</span>";
  if(s.liquidsoap) h+="<span class='regl'><b>Liquidsoap</b> "+esc(s.liquidsoap)+"</span>";
  if(s.tz) h+="<span class='regl'><b>Fuseau</b> "+esc(s.tz)+"</span>";
  if(s.api_port) h+="<span class='regl'><b>API HTTP Liquidsoap</b> port "+esc(s.api_port)+"</span>";
  if(s.live) h+="<span class='regl'><b>Entrée DJ</b> harbor port "+esc(s.live.port)+"</span>";
  if(s.sortie&&s.sortie.host) h+="<span class='regl'><b>Sortie</b> "+esc(s.sortie.host)+":"+esc(s.sortie.port)+esc(s.sortie.mount||"")+"</span>";
  if(s.sortie&&s.sortie.format) h+="<span class='regl'><b>Format</b> "+esc(s.sortie.format)+"</span>";
  if(s.fade) h+="<span class='regl'><b>Fondu</b> "+esc(s.fade)+" s · crossfade "+esc(s.crossfade||"false")+"</span>";
  if(s.media_path) h+="<span class='regl'><b>Médias</b> "+esc(s.media_path)+"</span>";
  if(s.export_le) h+="<span class='regl'><b>Export</b> "+esc(s.export_le)+"</span>";
  h+="</div>";
  if(s.media_path&&s.media_path.indexOf("airvs_2025-2")<0)
    h+="<div class='aide' style='margin-top:7px'>Note : le chemin médias pointe hors du répertoire propre de la station (médias partagés avec l'ancienne station — point ouvert du dossier incident).</div>";
  h+="</div></div>";
  sec.innerHTML=h;
}

/* ---------------- vue PLAYLISTS (export) ---------------- */
var etatPl={role:"tous",q:""};
function renderPlaylists(){
  var sec=document.getElementById("vue-playlists");
  var P=D.playlists_station||[];
  if(!P.length){sec.innerHTML="";return;}
  var comptes={sequence:0,toth:0,libre:0,rotation_candidate:0};
  P.forEach(function(p){
    comptes[p.role]=(comptes[p.role]||0)+1;
    if(p.rotation_candidate)comptes.rotation_candidate++;
  });
  var h="<div class='cadre'><div class='cadre-titre'>Inventaire des sources playlist_* de l'export"
    +"<span class='sous'>"+P.length+" sources · rôles croisés avec les déclencheurs actifs (séquences, TOTH) et les affectations du script</span></div>"
    +"<div class='pl-barre'>"
    +"<input id='pl-recherche' type='search' placeholder='Filtrer par nom…'>";
  [["tous","Toutes ("+P.length+")"],["sequence","Séquences ("+comptes.sequence+")"],
   ["toth","TOTH ("+comptes.toth+")"],["libre","Libres ("+comptes.libre+")"],
   ["rotation_candidate","Candidates rotation ("+comptes.rotation_candidate+")"]]
   .forEach(function(x){
    h+="<button class='pl-filtre"+(etatPl.role===x[0]?" actif":"")+"' data-r='"+x[0]+"'>"+x[1]+"</button>";
  });
  h+="</div><div class='contour-tabl'><table class='tabl'><thead><tr>"
    +"<th>Playlist</th><th>Source Liquidsoap</th><th>Mode</th><th>Rôle</th><th>Consommée par</th><th>Fichier .m3u</th>"
    +"</tr></thead><tbody id='pl-corps'></tbody></table></div>"
    +"<div class='aide' style='margin-top:8px'>« Libre » = non référencée par les déclencheurs actifs. "
    +"La composition réelle de la rotation AutoDJ (poids, plannifications jour/nuit) est configurée "
    +"dans l'interface AzuraCast (base de données) : elle n'apparaît pas dans le fichier .liq — "
    +"les candidates ci-dessus sont mises en évidence par leur nom.</div>"
    +"</div>";
  sec.innerHTML=h;
  var corps=document.getElementById("pl-corps");
  function remplir(){
    var q=etatPl.q.toLowerCase();
    var rows=P.filter(function(p){
      if(etatPl.role==="rotation_candidate"&&!p.rotation_candidate)return false;
      if(etatPl.role!=="tous"&&etatPl.role!=="rotation_candidate"&&p.role!==etatPl.role)return false;
      if(q&&(p.court+" "+p.source).toLowerCase().indexOf(q)<0)return false;
      return true;
    });
    corps.innerHTML=rows.map(function(p){
      var roleTxt={sequence:"séquence",toth:"TOTH",libre:"libre"}[p.role];
      var cls="role-"+(p.rotation_candidate?"rot":p.role);
      if(p.rotation_candidate)roleTxt="candidate rotation";
      var fams=p.familles.map(function(fc){
        var f=FAM[fc];return "<span class='mini-chip'>"
          +(f?"<span class='pt' style='background:"+f.couleur+"'></span>":"")
          +esc(f?f.label:fc)+"</span>";
      }).join("");
      return "<tr><td><b>"+esc(p.court)+"</b>"+(p.note?"<div class='tabl-note'>"+esc(p.note)+"</div>":"")+"</td>"
        +"<td class='mono'>"+esc(p.source)+"</td>"
        +"<td>"+esc(p.mode)+(p.drop_meta?" · sans métadonnées":"")+"</td>"
        +"<td><span class='role-chip "+cls+"'>"+roleTxt+"</span></td>"
        +"<td>"+(fams||"—")+"</td>"
        +"<td class='mono'>"+esc(p.chemin.split("/").pop())
        +(p.titres!=null?(p.titres<0?" · absent":(p.titres===0?" · vide":" · "+p.titres+" piste(s)")):"")+"</td></tr>";
    }).join("")||"<tr><td colspan='6' style='color:var(--muet);padding:14px'>Aucune playlist pour ce filtre.</td></tr>";
  }
  remplir();
  document.getElementById("pl-recherche").addEventListener("input",function(){
    etatPl.q=this.value.trim();remplir();
  });
  Array.prototype.forEach.call(sec.querySelectorAll(".pl-filtre"),function(b){
    b.onclick=function(){etatPl.role=b.getAttribute("data-r");renderPlaylists();};
  });
}

/* ---------------- pied ---------------- */
(function(){
  var p=document.getElementById("pied");
  var h="<div class='legende'>";
  D.familles.forEach(function(f){
    h+="<span class='leg-chip'><span class='pt' style='background:"+f.couleur+"'></span>"
      +esc(f.label)+(f.cle==="rotation"?" · fond sonore de la journée"
      :(" · "+f.nb_occ+" décl./sem."))+"</span>";
  });
  h+="</div>";
  h+="<div>Généré le "+esc(D.meta.genere)+" depuis "+esc(D.meta.fichier)
    +(D.meta.version?" ("+esc(D.meta.version)+(D.meta.date_script?" du "+esc(D.meta.date_script):"")+")":"")
    +" · granularité : la minute.</div>";
  h+="<div>Les fenêtres affichées sont celles des prédicats "+ "thread.when"
    +" ; la durée réelle de diffusion d'une séquence dépend des pistes tirées (enchaînement continu jusqu'à épuisement de la file). "
    +"Chaîne = ordre réel d'enfilement des push · H = priorité haute (pick_random_and_push) · B = priorité basse (pick_random_and_push_low).</div>";
  if(D.meta.mode_export){
    h+="<div>Rotation générale = fond sonore AutoDJ : la source next_song interroge l'API « nextsong » "
      +"d'AzuraCast (playlists de rotation planifiées côté interface — poids et créneaux en base, hors du .liq). "
      +"TOTH = top horaire superposé (smooth_add) chaque heure 06h→00h.</div>";
  }
  if(D.meta.note_case2) h+="<div>"+esc(D.meta.note_case2)+"</div>";
  if(D.meta.note_mercredi) h+="<div>"+esc(D.meta.note_mercredi)+"</div>";
  if(D.meta.m3u_dir) h+="<div>Comptage des pistes réalisé depuis : "+esc(D.meta.m3u_dir)+".</div>";
  p.innerHTML=h;
})();

/* ---------------- actions globales ---------------- */
document.getElementById("recherche").addEventListener("input",function(){
  etat.q=this.value.trim();render();
});
document.getElementById("btnImprimer").onclick=function(){window.print();};
document.getElementById("btnCsv").onclick=function(){
  var j=etat.jour,lignes=["Jour;Heure;Fin;Séquence;Libellé;Pistes"];
  parJour[j].filter(visible).forEach(function(o){
    lignes.push([JJ[j],fmt(o.s),(o.s===o.e?"instant":fmt(o.e)),
      FAM[o.t.famille].label,o.t.label,o.t.pistes].join(";"));
  });
  var blob=new Blob(["\ufeff"+lignes.join("\n")],{type:"text/csv;charset=utf-8"});
  var a=document.createElement("a");
  a.href=URL.createObjectURL(blob);
  a.download="grille_sequences_"+JC[j].toLowerCase()+".csv";
  document.body.appendChild(a);a.click();a.remove();
};

function render(){
  renderOnglets();
  ["semaine","jour","heure","tableau","chaine","playlists"].forEach(function(v){
    document.getElementById("vue-"+v).style.display=(etat.vue===v)?"":"none";
  });
  if(etat.vue==="semaine")renderSemaine();
  if(etat.vue==="jour")renderJour();
  if(etat.vue==="heure")renderHeure();
  if(etat.vue==="tableau")renderTableau();
  if(etat.vue==="chaine")renderChaine();
  if(etat.vue==="playlists")renderPlaylists();
}
renderFiltres();
render();
})();
</script>
</body>
</html>
"""


def construire_html(donnees):
    json_txt = json.dumps(donnees, ensure_ascii=False, separators=(",", ":"))
    json_txt = json_txt.replace("</", "<\\/")
    html = MODELE_HTML.replace("__DONNEES__", json_txt)
    return html


# ==================================================================== main
def main():
    parseur = argparse.ArgumentParser(
        description="Génère la page HTML de visualisation des séquences "
                    "d'un script Liquidsoap AzuraCast (AIRVS 2025-2) ou de "
                    "l'export .liq complet de la station (détection automatique : "
                    "chaîne audio + AutoDJ/rotation + TOTH + relais + playlists).")
    parseur.add_argument("liq", help="script de séquences (ex. sequence_HORAIRE_v1.9.14.liq) "
                                      "OU export complet de la station (ex. liquidsoap_airvs_2025-2.liq)")
    parseur.add_argument("-o", "--output", default=None,
                         help="fichier HTML produit (défaut : grille_sequences_airvs.html)")
    parseur.add_argument("--m3u-dir", default=None,
                         help="répertoire playlists/ de la station (comptage des pistes par .m3u)")
    parseur.add_argument("--titre", default=None, help="titre de la page")
    parseur.add_argument("--verifier", action="store_true",
                         help="contrôle le parsage et affiche le rapport, sans écrire le HTML")
    parseur.add_argument("--json", default=None, metavar="FICHIER",
                         help="exporte aussi les données brutes en JSON")
    args = parseur.parse_args()

    chemin = Path(args.liq)
    if not chemin.is_file():
        sys.exit("Fichier introuvable : %s" % chemin)

    donnees = construire_donnees(chemin, m3u_dir=args.m3u_dir, titre=args.titre)

    if args.json:
        Path(args.json).write_text(
            json.dumps(donnees, ensure_ascii=False, indent=1), encoding="utf-8")
        print("Données JSON exportées : %s" % args.json)

    if args.verifier:
        ok = rapport_verification(donnees)
        sys.exit(0 if ok else 1)
        return

    sortie = Path(args.output) if args.output else Path("grille_sequences_airvs.html")
    sortie.write_text(construire_html(donnees), encoding="utf-8")
    mode = ("export complet station" if donnees["meta"].get("mode_export")
            else "script de séquences")
    print("Page générée : %s (mode %s)" % (sortie, mode))
    tot = donnees["meta"].get("totaux")
    if tot:
        print("  %d déclencheurs séquences + %d TOTH + %d relais ; "
              "%d occurrences séquences/semaine"
              % (tot["sequences"], tot["toth"], tot["relais"],
                 sum(donnees["meta"]["total_par_jour"].values())))
        pl = donnees.get("playlists_station") or []
        if pl:
            print("  sources playlist_* : %d (séquences %d · TOTH %d · libres %d)"
                  % (len(pl), sum(1 for p in pl if p["role"] == "sequence"),
                     sum(1 for p in pl if p["role"] == "toth"),
                     sum(1 for p in pl if p["role"] == "libre")))
    else:
        print("  %d déclencheurs, %d occurrences/semaine"
              % (donnees["meta"]["nb_triggers"],
                 sum(donnees["meta"]["total_par_jour"].values())))
    if donnees["meta"]["controle"]:
        c = donnees["meta"]["controle"]
        print("  Contrôle GRILLE DU VENDREDI : attendu %d, calculé %d -> %s"
              % (c["attendu"], c["calcule"], "OK" if c["ok"] else "ÉCART"))


if __name__ == "__main__":
    main()
