#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Générateur de grille de visualisation des séquences — AIRVS 2025-2 (AzuraCast)
==============================================================================

Analyse un script Liquidsoap de séquences OU l'EXPORT COMPLET de la station
(liquidsoap_airvs_2025-2.liq exporté par AzuraCast — détection automatique)
et produit une page HTML AUTONOME (aucune dépendance, aucun accès réseau,
aucun CDN — sous-ensemble de styles Bootstrap 5 sombre INTÉGRÉ, calqué sur le
chrome sombre du dashboard AIRVS : fond slate-900, cartes slate-800, texte
slate-200) qui visualise :

  - l'HORLOGE   : le jour en cadran 24 h en tranches (une tranche = la fenêtre
                  du prédicat thread.when, pictogramme par famille), ANNEAUX par
                  type (un anneau par famille) et LIGNES horaires — trois modes
                  de lecture du même jour ;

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
Les fenêtres affichées (arcs, rectangles, blocs) sont celles des prédicats
thread.when : le déclencheur tire au DÉBUT de chaque fenêtre (predicate.activates
se déclenche sur la transition faux → vrai), puis la séquence joue en continu
jusqu'à épuisement de sa file. Les points et cloches de l'horloge sont des
instants : le prédicat ne devient vrai qu'à cette minute précise.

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

VERSION_GENERATEUR = "2026.12.26-A"   # ergonomie : séparation des lignes + détourage des cadrans + fenêtre doublée

JOURS = {1: "Lundi", 2: "Mardi", 3: "Mercredi", 4: "Jeudi",
         5: "Vendredi", 6: "Samedi", 7: "Dimanche"}
JOURS_COURT = {1: "LUN", 2: "MAR", 3: "MER", 4: "JEU",
               5: "VEN", 6: "SAM", 7: "DIM"}

# ------------------------------------------------------------------ familles
# code : sigle affiché sur les tranches / lanes · picto : symbole SVG embarqué
# groupe : regroupement de la légende (horloge) · desc : panneau de détail
FAMILLES = {
    "id_musique": {"label": "ID MUSIQUE / TOP 20", "couleur": "#0077BB",
        "code": "ID20", "picto": "note", "groupe": "Musique",
        "desc": "Jingles d'identité et lancements du TOP 20 — ponctuels réguliers dans la journée."},
    "music_bag": {"label": "MUSIC BAG", "couleur": "#33BBEE",
        "code": "BAG", "picto": "sac", "groupe": "Musique",
        "desc": "Bloc musical continu tiré du sac MUSIC BAG."},
    "special": {"label": "PROMO SPECIAL", "couleur": "#EE7733",
        "code": "PRO", "picto": "mega", "groupe": "Promo",
        "desc": "Promotion spéciale planifiée : fenêtre horaire et déclenchements réguliers."},
    "live_event": {"label": "LIVE CONCERT / EVENT", "couleur": "#009988",
        "code": "LIVE", "picto": "micro", "groupe": "Événement",
        "desc": "Concert ou évènement en direct : bloc long, plutôt en soirée."},
    "event_hebdo": {"label": "EVENT HEBDO", "couleur": "#CC3311",
        "code": "HEB", "picto": "micro", "groupe": "Événement",
        "desc": "Rendez-vous hebdomadaire fixe."},
    "annee": {"label": "PROMO ANNEE", "couleur": "#EE3377",
        "code": "ANN", "picto": "mega", "groupe": "Promo",
        "desc": "Promotion annuelle thématique (année musicale mise en avant)."},
    "special_2": {"label": "PROMO SPECIAL 2", "couleur": "#AA3377",
        "code": "PRO2", "picto": "mega", "groupe": "Promo",
        "desc": "Seconde promotion spéciale de la journée."},
    "toth": {"label": "TOP HORAIRE (TOTH)", "couleur": "#D97706",
        "code": "TOTH", "picto": "cloche", "groupe": "Signal",
        "desc": "Jingle du sommet horaire : superposé au flux (smooth_add) à chaque heure pile."},
    "relais": {"label": "RELAIS MERCREDI (flux distant)", "couleur": "#7C3AED",
        "code": "REL", "picto": "sat", "groupe": "Technique",
        "desc": "Relais du flux distant le mercredi — remplace toute la radio interne."},
    "rotation": {"label": "Rotation générale (AutoDJ)", "couleur": "#94A3B8",
        "code": "ADJ", "picto": "engr", "groupe": "Technique",
        "desc": "Rotation générale AutoDJ : fond sonore en continu (source nextsong, API AzuraCast)."},
    "autre": {"label": "AUTRE", "couleur": "#6B7280",
        "code": "AUT", "picto": "note", "groupe": "Autre",
        "desc": "Déclencheur hors familles connues du script."},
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
        base = dict(cle=fam, label=meta["label"], couleur=meta["couleur"],
                    code=meta["code"], picto=meta["picto"], groupe=meta["groupe"],
                    desc=meta["desc"], ordre=ORDRE_FAMILLES.index(fam))
        if fam == "rotation":
            entree = dict(base, prio=priorites.get(fam, 8), file="radio",
                          file_lib=FILE_LIB_HORS_ECHELLE["rotation"],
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
            entree = dict(base, prio=prio, file=file, file_lib=file_lib,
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
            "generateur": VERSION_GENERATEUR,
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
    print("Générateur : %s" % VERSION_GENERATEUR)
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
<meta name="color-scheme" content="dark">
<title>Grille des séquences</title>
<style>
/* ================================================================
   Thème sombre intégré — sous-ensemble Bootstrap 5 (AUCUN CDN, page autonome).
   Palette calquée sur le chrome sombre du dashboard AIRVS :
   fond slate-900 #0F172A · cartes slate-800 #1E293B · bordures slate-700
   texte slate-200 #E2E8F0 · accent sky-400 #38BDF8 (topbar dashboard).
   Classes Bootstrap réelles fournies : card / card-body / btn / btn-sm /
   btn-primary / btn-outline-light / form-control / form-select / badge.
   ================================================================ */
:root{
  --bg:#0F172A; --panneau:#1E293B; --panneau2:#0B1424; --surface:#24324A;
  --encre:#E2E8F0; --encre2:#B6C2D6; --muet:#94A3B8;
  --ligne:#334155; --ligne2:#46587A; --accent:#38BDF8;
  --rouge:#F87171; --orange:#FBBF24; --vert:#34D399;
}
*{box-sizing:border-box}
html,body{margin:0;padding:0}
body{background:var(--bg);color:var(--encre);
  font:14px/1.55 "Segoe UI",system-ui,-apple-system,Roboto,"Helvetica Neue",Arial,sans-serif;
  font-variant-numeric:tabular-nums}
/* ---- sous-ensemble Bootstrap 5 (sombre) ---- */
.card{background:var(--panneau);border:1px solid var(--ligne);border-radius:12px;
  box-shadow:0 1px 2px rgba(2,6,23,.5)}
.card-body{padding:14px 18px;flex:1 1 auto}
.btn{display:inline-block;border:1px solid var(--ligne2);background:var(--panneau2);
  color:var(--encre2);border-radius:8px;padding:6px 12px;font-size:12.5px;cursor:pointer;
  font-family:inherit;line-height:1.4;text-align:center}
.btn:hover{background:var(--surface);color:var(--encre)}
.btn-sm{padding:4px 10px;font-size:12px}
.btn-primary{background:var(--accent);border-color:var(--accent);color:#04283F;font-weight:600}
.btn-primary:hover{background:#0EA5E9;border-color:#0EA5E9;color:#04283F}
.btn-outline-light{background:transparent;border-color:var(--ligne2);color:var(--encre2)}
.btn-outline-light:hover{background:var(--surface);color:var(--encre)}
.form-control{width:100%;border:1px solid var(--ligne2);border-radius:8px;padding:6px 11px;
  font-size:13px;font-family:inherit;color:var(--encre);background:var(--panneau2)}
.form-control::placeholder{color:var(--muet)}
.form-select{border:1px solid var(--ligne2);border-radius:8px;padding:4px 8px;
  font-size:12.5px;font-family:inherit;color:var(--encre);background:var(--panneau2)}
/* ---- structure ---- */
.page{max-width:1280px;margin:0 auto;padding:18px 20px 46px}
h1{font-size:21px;margin:0;letter-spacing:-.2px}
.entete{display:flex;flex-wrap:wrap;gap:8px 14px;align-items:baseline}
.sous-titre{color:var(--muet);font-size:12.5px}
.chips{display:flex;flex-wrap:wrap;gap:6px;margin-top:10px}
.chip{display:inline-flex;align-items:center;gap:6px;background:var(--surface);
  border:1px solid var(--ligne);border-radius:16px;padding:3px 11px;font-size:11.5px;color:var(--encre2)}
.chip .pt{width:8px;height:8px;border-radius:50%}
.chip.ok{border-color:rgba(52,211,153,.4);background:rgba(52,211,153,.12);color:var(--vert);font-weight:600}
.chip.ko{border-color:rgba(248,113,113,.4);background:rgba(248,113,113,.12);color:var(--rouge);font-weight:600}
.onglets{display:flex;gap:6px;flex-wrap:wrap;margin-top:16px}
.onglet{border:1px solid var(--ligne2);background:var(--panneau2);border-radius:999px;
  padding:6px 14px;cursor:pointer;font-size:13px;color:var(--encre2);font-family:inherit}
.onglet .n{font-size:10.5px;color:var(--muet);margin-left:5px}
.onglet:hover{background:var(--surface);color:var(--encre)}
.onglet.actif{background:var(--accent);border-color:var(--accent);color:#04283F;font-weight:600}
.onglet.actif .n{color:#065F79}
.barre{display:flex;gap:12px;align-items:center;flex-wrap:wrap;margin-top:14px}
.barre #recherche{flex:0 1 320px}
.filtres{display:flex;gap:6px;flex-wrap:wrap}
.filtre{display:flex;align-items:center;gap:6px;border:1px solid var(--ligne2);border-radius:20px;
  padding:3px 10px;font-size:11.5px;cursor:pointer;user-select:none;color:var(--encre2);background:var(--panneau2)}
.filtre .pt{width:9px;height:9px;border-radius:50%}
.filtre:hover{background:var(--surface)}
.filtre.off{opacity:.38;border-style:dashed}
.actions{margin-left:auto;display:flex;gap:8px}
.btn-fonce{background:var(--accent);color:#04283F;border-color:var(--accent);font-weight:600}
.btn-fonce:hover{background:#0EA5E9;color:#04283F}
.cadre{background:var(--panneau);border:1px solid var(--ligne);border-radius:12px;
  padding:16px 18px;margin-top:14px;box-shadow:0 1px 2px rgba(2,6,23,.5)}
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
.lane{display:flex;align-items:stretch;border-top:1px solid var(--ligne2);padding:4px 0}
.lane:nth-child(even){background:rgba(148,163,184,.14)}
.lane:last-child{border-bottom:1px solid var(--ligne2)}
.lane-lib{flex:0 0 196px;padding:5px 10px 5px 2px;display:flex;flex-direction:column;justify-content:center;gap:1px}
.lane-lib b{color:var(--encre);font-size:12px}
.lane-lib .cnt{font-size:10.5px;color:var(--muet)}
.lane-piste{position:relative;flex:1;height:38px}
.lane-piste .grid{position:absolute;top:0;bottom:0;width:1px;background:rgba(148,163,184,.18)}
.bloc{position:absolute;top:7px;height:24px;border-radius:5px;border:1.5px solid;cursor:pointer;min-width:3px}
.instant{position:absolute;top:14px;width:11px;height:11px;transform:translateX(-5.5px) rotate(45deg);
  border-radius:2.5px;cursor:pointer}
.bloc:hover,.instant:hover{filter:brightness(1.2);z-index:6}
.attenu{opacity:.22}
.vide-jour{padding:26px 10px;text-align:center;color:var(--encre2)}
.vide-jour .gros{font-size:15px;font-weight:600;color:var(--encre)}
.vide-jour .note{font-size:12.5px;color:var(--muet);margin-top:6px;max-width:640px;margin-left:auto;margin-right:auto}
/* ---- semaine ---- */
.sem-grid{display:grid;grid-template-columns:108px repeat(24,1fr) 46px;gap:2px;
  background:var(--ligne2);border:1px solid var(--ligne2);border-radius:9px;overflow:hidden;margin-top:12px}
.sem-head{background:var(--surface);font-size:9px;color:var(--muet);text-align:center;padding:4px 0}
.sem-jour{background:var(--surface);font-size:11.5px;color:var(--encre2);
  padding:5px 7px;display:flex;flex-direction:column;justify-content:center;line-height:1.25}
.sem-jour b{color:var(--encre);font-size:12px}
.sem-cell{background:var(--panneau2);min-height:36px;padding:3px 2px;display:flex;flex-wrap:wrap;
  gap:2px;align-content:center;justify-content:center;cursor:pointer}
.sem-cell:hover{outline:2px solid #94A3B8;outline-offset:-2px;z-index:2;position:relative}
.sem-cell.creux{background:#0B1220}
.sem-cell.attenu{opacity:.25}
.sem-total{background:var(--panneau);font-size:11px;color:var(--muet);display:flex;align-items:center;justify-content:center}
.sem-pt{width:7px;height:7px;border-radius:50%;display:inline-block}
/* ---- heure ---- */
.selecteurs{display:flex;flex-wrap:wrap;gap:10px;align-items:center;margin-top:12px}
.sel-jours{display:flex;gap:4px;flex-wrap:wrap}
.sel-j{border:1px solid var(--ligne2);background:var(--panneau2);border-radius:6px;padding:4px 9px;
  font-size:11.5px;cursor:pointer;color:var(--encre2);font-family:inherit}
.sel-j.actif{background:var(--accent);color:#04283F;border-color:var(--accent);font-weight:600}
.patron-ligne{display:flex;align-items:center;border-top:1px solid var(--ligne2);padding:3px 0}
.patron-ligne:nth-child(even){background:rgba(148,163,184,.14)}
.patron-lib{flex:0 0 196px;padding:2px 10px 2px 2px;font-size:11px;color:var(--encre2);line-height:1.3}
.patron-lib b{color:var(--encre);font-size:11.5px;display:block}
.patron-cases{flex:1;display:grid;grid-template-columns:repeat(60,1fr);height:26px}
.case{position:relative;border-left:1px solid rgba(148,163,184,.14)}
.marque{position:absolute;left:1px;right:1px;top:5px;bottom:5px;border-radius:3px;cursor:pointer}
.pointe{position:absolute;left:50%;top:50%;width:9px;height:9px;transform:translate(-50%,-50%) rotate(45deg);border-radius:2px;cursor:pointer}
.bande-fond{position:relative;flex:1;height:66px;background:var(--panneau2);
  border:1px solid var(--ligne);border-radius:9px;overflow:hidden}
.rotation-fond{position:absolute;inset:0;display:flex;align-items:center;justify-content:center;
  color:#94A3B8;font-size:11px;letter-spacing:.6px;text-transform:uppercase}
.bloc-heure{position:absolute;top:10px;height:30px;border-radius:6px;border:1.5px solid;
  cursor:pointer;display:flex;align-items:center;justify-content:center;overflow:hidden;
  font-size:9.5px;font-weight:700;letter-spacing:.3px;white-space:nowrap}
.instant-heure{position:absolute;top:22px;width:13px;height:13px;transform:translateX(-6.5px) rotate(45deg);
  border-radius:3px;cursor:pointer}
.grad-min{position:absolute;bottom:0;height:16px;width:1px;background:rgba(148,163,184,.25)}
.lbl-min{position:absolute;bottom:0;font-size:9.5px;color:var(--muet);transform:translateX(-50%)}
.rapport-min{display:flex;margin-top:2px}
.rapport-min .lib{flex:0 0 196px;font-size:10px;color:var(--muet)}
.rapport-min .grad{position:relative;flex:1;height:14px}
.evt{border:1px solid var(--ligne);border-radius:10px;padding:10px 13px;margin-top:10px;background:var(--panneau2)}
.evt.attenu{opacity:.3}
.evt-titre{display:flex;align-items:center;gap:9px;flex-wrap:wrap;font-size:13px}
.pastille{width:11px;height:11px;border-radius:3.5px;flex:0 0 auto}
.badge-n{font-size:10.5px;color:var(--encre2);background:var(--surface);
  border:1px solid var(--ligne);border-radius:10px;padding:1px 8px}
.evt-note{font-size:11px;color:var(--muet);width:100%;margin-top:1px;max-width:920px}
.chaine{display:flex;flex-wrap:wrap;gap:5px;align-items:stretch;margin-top:9px}
.segment{display:flex;align-items:center;gap:8px;border:1px solid var(--ligne2);
  border-left:3px solid var(--c,#94A3B8);border-radius:8px;padding:5px 10px;background:var(--panneau2)}
.segment .badge{font-size:9px;font-weight:700;color:#fff;border-radius:4px;padding:1px 5px;flex:0 0 auto}
.segment[data-prio="haute"] .badge{background:#0F766E}
.segment[data-prio="basse"] .badge{background:#64748B}
.seg-nom{font-weight:600;font-size:12.5px;color:var(--encre)}
.seg-role{font-size:9.5px;color:var(--muet);text-transform:uppercase;letter-spacing:.5px}
.seg-titres{font-size:10.5px;color:var(--encre2)}
.seg-titres.vide{color:var(--orange);font-weight:700}
.seg-titres.absent{color:var(--rouge);font-weight:700}
.fleche{color:#94A3B8;font-size:12px;align-self:center}
.echelle{display:flex;flex-wrap:wrap;gap:5px;align-items:center;margin-top:10px}
.ech{display:flex;align-items:center;gap:6px;border:1px solid var(--ligne2);border-radius:6px;
  padding:3px 8px;font-size:11px;background:var(--surface);color:var(--encre2)}
.ech .num{font-weight:700;font-size:11.5px}
.sous-cadre{margin-top:18px}
/* ---- tableau ---- */
.contour-tabl{overflow:auto;border:1px solid var(--ligne);border-radius:9px;margin-top:12px}
table.tabl{width:100%;border-collapse:collapse;font-size:12px;background:var(--panneau)}
.tabl th{position:sticky;top:0;background:var(--surface);text-align:left;font-size:10.5px;
  letter-spacing:.4px;color:var(--muet);padding:8px 10px;border-bottom:1px solid var(--ligne2);white-space:nowrap}
.tabl td{padding:8px 10px;border-bottom:1px solid var(--ligne2);vertical-align:top}
.tabl tbody tr:nth-child(even) td{background:#101A2E}
.tabl tr:hover td{background:var(--surface)}
.col-ligne{color:var(--muet);font-size:11px;white-space:nowrap}
.mono{font-family:ui-monospace,Consolas,"Courier New",monospace;font-size:11px;color:var(--encre2)}
.mini-chip{display:inline-flex;align-items:center;gap:4px;border:1px solid var(--ligne2);
  border-radius:4px;padding:0 5px;font-size:10.5px;margin:1px 2px 1px 0;background:var(--panneau2);color:var(--encre2)}
.mini-chip .pt{width:6px;height:6px;border-radius:2px}
.tabl-note{font-size:10.5px;color:var(--muet);margin-top:2px;max-width:420px}
/* ---- chaîne audio ---- */
.chaine-col{display:flex;flex-direction:column;margin-top:12px}
.maillon{border:1px solid var(--ligne);border-left:4px solid var(--mc,#94A3B8);
  border-radius:10px;background:var(--panneau2);padding:10px 14px}
.maillon-tete{display:flex;align-items:center;gap:10px;flex-wrap:wrap}
.maillon-num{font-weight:700;font-size:11px;color:#fff;background:var(--mc,#94A3B8);
  border-radius:50%;min-width:20px;height:20px;display:inline-flex;align-items:center;
  justify-content:center;flex:0 0 auto}
.maillon-tete b{font-size:13.5px;color:var(--encre)}
.maillon-tag{font-size:10.5px;color:var(--encre2);background:var(--surface);
  border:1px solid var(--ligne);border-radius:10px;padding:1px 8px}
.maillon-code{font-family:ui-monospace,Consolas,"Courier New",monospace;font-size:10.5px;
  color:var(--encre2);background:var(--surface);border:1px dashed var(--ligne2);
  border-radius:6px;padding:4px 8px;margin-top:6px;overflow-wrap:anywhere}
.maillon-note{font-size:11.5px;color:var(--encre2);margin-top:5px;line-height:1.5}
.maillon-fleche{align-self:center;color:#94A3B8;font-size:11px;margin:2px 0;
  display:flex;align-items:center;gap:8px}
.maillon-fleche::before{content:"";width:1px;height:10px;background:var(--ligne2);margin-left:11px}
.reglages{display:flex;flex-wrap:wrap;gap:6px;margin-top:10px}
.regl{border:1px solid var(--ligne2);border-radius:8px;background:var(--surface);
  padding:4px 10px;font-size:11.5px;color:var(--encre2)}
.regl b{color:var(--encre)}
/* ---- playlists ---- */
.pl-barre{display:flex;gap:10px;flex-wrap:wrap;align-items:center;margin-top:12px}
.pl-filtre{border:1px solid var(--ligne2);background:var(--panneau2);border-radius:20px;
  padding:4px 12px;font-size:11.5px;cursor:pointer;font-family:inherit;color:var(--encre2)}
.pl-filtre.actif{background:var(--accent);color:#04283F;border-color:var(--accent);font-weight:600}
.barre #pl-recherche{flex:0 1 280px}
.role-chip{display:inline-flex;align-items:center;gap:5px;border-radius:5px;
  padding:1px 7px;font-size:10.5px;font-weight:600;border:1px solid transparent}
.role-seq{background:rgba(56,189,248,.14);color:#7DD3FC;border-color:rgba(56,189,248,.4)}
.role-toth{background:rgba(217,119,6,.18);color:var(--orange);border-color:rgba(217,119,6,.45)}
.role-libre{background:var(--surface);color:var(--encre2);border-color:var(--ligne)}
.role-rot{background:rgba(52,211,153,.14);color:var(--vert);border-color:rgba(52,211,153,.4)}
.pl-note{font-size:10.5px;color:var(--muet);margin-top:1px;max-width:520px}
/* ---- lane rotation ---- */
.bloc.fond-rotation{border:1.5px dashed #94A3B8;background:rgba(148,163,184,.13);
  display:flex;align-items:center;justify-content:center;font-size:9px;color:var(--muet);
  letter-spacing:.6px;font-weight:700;overflow:hidden;white-space:nowrap}
/* ---- horloge (cadran / anneaux / lignes) ---- */
.h-jours{display:flex;flex-wrap:wrap;gap:8px;margin-top:12px}
.h-jour{display:inline-flex;align-items:center;gap:8px;border:1px solid var(--ligne2);
  background:var(--panneau2);color:var(--encre);border-radius:10px;padding:6px 13px;
  font-size:13px;cursor:pointer;font-family:inherit;font-weight:600}
.h-jour span{color:var(--muet);font-weight:400;font-size:11.5px}
.h-jour:hover{background:var(--surface)}
.h-jour.actif{background:var(--accent);border-color:var(--accent);color:#04283F}
.h-jour.actif span{color:#065F79}
.h-jour.vide{border-color:#8A5A0B;background:#2E2110;color:var(--orange)}
.h-jour.vide span{color:var(--orange)}
.h-vues{display:flex;gap:8px;flex-wrap:wrap;margin-top:10px}
.h-vue{border:1px solid var(--ligne2);background:var(--panneau2);border-radius:999px;
  padding:5px 15px;font-size:12.5px;cursor:pointer;font-family:inherit;color:var(--encre2)}
.h-vue:hover{background:var(--surface);color:var(--encre)}
.h-vue.actif{background:var(--accent);color:#04283F;border-color:var(--accent);font-weight:600}
.alerte-mer{background:#33270E;border:1px solid #8A5A0B;color:var(--orange);
  border-radius:10px;padding:10px 14px;margin-top:12px;font-size:12.5px}
.h-flex{display:flex;gap:22px;flex-wrap:wrap;align-items:flex-start;margin-top:14px}
.h-cadran-box{flex:0 0 auto;text-align:center}
.h-legende{flex:1 1 320px;min-width:300px}
.h-leg-titre{font-size:11px;letter-spacing:1px;text-transform:uppercase;
  color:var(--muet);margin:10px 0 5px;font-weight:700}
.h-leg-grille{display:grid;grid-template-columns:1fr 1fr;gap:4px 18px}
.h-leg-item{display:flex;align-items:center;gap:8px;font-size:12.5px;padding:3px 6px;
  border-radius:8px;cursor:pointer;border:1px solid transparent}
.h-leg-item:hover{background:var(--surface);border-color:var(--ligne)}
.h-leg-item .pu{width:17px;height:17px;flex:0 0 auto;border-radius:5px;
  display:flex;align-items:center;justify-content:center;color:#fff}
.h-leg-item .code{font-weight:700;font-size:11px;margin-right:2px}
.h-leg-item .nb{margin-left:auto;color:var(--muet);font-variant-numeric:tabular-nums;
  font-size:11px;padding-left:10px}
.panneau-h{margin-top:14px;border-top:1px dashed var(--ligne);padding-top:12px;
  display:flex;gap:12px;align-items:flex-start;min-height:54px}
.panneau-h .picto-big{width:42px;height:42px;border-radius:10px;display:flex;
  align-items:center;justify-content:center;color:#fff;flex:0 0 auto}
.panneau-h h3{margin:0 0 3px;font-size:14.5px;color:var(--encre)}
.panneau-h p{margin:0;font-size:12.5px;color:var(--muet)}
.panneau-h .tags{margin-top:6px;display:flex;gap:6px;flex-wrap:wrap}
.panneau-h .tag{background:var(--surface);border:1px solid var(--ligne);border-radius:999px;
  padding:2px 9px;font-size:11px;color:var(--encre2)}
.panneau-h .tag.ok{background:rgba(52,211,153,.14);border-color:rgba(52,211,153,.4);color:var(--vert)}
.h-liste{flex:1 1 320px;min-width:280px}
.h-lt{display:flex;align-items:center;gap:9px;padding:5px 8px;border-radius:8px;
  font-size:12.5px;cursor:pointer;border:1px solid transparent}
.h-lt:hover{background:var(--surface);border-color:var(--ligne)}
.h-lt .pu{width:18px;height:18px;border-radius:5px;display:flex;align-items:center;
  justify-content:center;color:#fff;flex:0 0 auto}
.h-lt .code{font-weight:700;font-size:11px}
.h-lt .fam{margin-left:auto;font-size:11px;color:var(--muet)}
.h-entetes{display:flex;margin-left:210px;color:var(--muet);font-size:10.5px}
.h-entetes div{flex:1;text-align:center;white-space:nowrap}
.h-lane{display:flex;align-items:stretch;margin-bottom:6px;padding:6px 0 10px;
  border-bottom:1px solid var(--ligne2)}
.h-lane:nth-child(odd){background:rgba(148,163,184,.14)}
.h-lane:nth-child(odd) .h-piste:not(.h-fond-rot){background:#132038}
.h-lane .lab{width:210px;flex:0 0 auto;display:flex;align-items:center;gap:8px;
  font-size:12px;padding-right:8px;color:var(--encre)}
.h-lane .lab .pu{width:24px;height:24px;border-radius:6px;display:flex;align-items:center;
  justify-content:center;color:#fff;flex:0 0 auto}
.h-lane .lab .code{font-weight:700;font-size:10.5px;color:#fff;border-radius:5px;padding:2px 5px}
.h-piste{flex:1;position:relative;height:44px;border:1px solid var(--ligne);
  border-radius:9px;background:var(--panneau2);overflow:hidden}
.h-piste .hh{position:absolute;top:0;bottom:0;width:1px;background:var(--ligne)}
.h-fen{position:absolute;top:6px;bottom:6px;border-radius:6px;opacity:.92;
  display:flex;align-items:center;justify-content:center;color:#fff;
  font-size:10.5px;font-weight:700;letter-spacing:.3px;cursor:pointer}
.h-pt{position:absolute;top:50%;width:9px;height:9px;margin:-4.5px 0 0 -4.5px;
  border-radius:50%;border:1.5px solid #0F172A;box-shadow:0 0 0 1px rgba(226,232,240,.35);cursor:pointer}
.h-cloche{position:absolute;top:50%;width:13px;height:13px;margin:-7px 0 0 -6.5px;
  cursor:pointer;display:flex;align-items:center;justify-content:center}
.h-now{position:absolute;top:0;bottom:0;width:2px;background:#EF4444;z-index:3}
.h-fond-rot{background:repeating-linear-gradient(45deg,rgba(148,163,184,.16) 0 6px,rgba(148,163,184,.05) 6px 14px)}
.it{cursor:pointer}
svg text{font-family:"Segoe UI",system-ui,Arial,sans-serif}
.svg-muet{fill:var(--muet)}
.svg-fort{fill:var(--encre)}
/* ---- pied / infobulle ---- */
.pied{margin-top:20px;color:var(--muet);font-size:11.8px;line-height:1.65}
.pied .legende{display:flex;flex-wrap:wrap;gap:7px;margin-bottom:9px}
.leg-chip{display:inline-flex;align-items:center;gap:6px;background:var(--panneau2);
  border:1px solid var(--ligne);border-radius:14px;padding:2px 10px;font-size:11px;color:var(--encre2)}
.leg-chip .pt{width:9px;height:9px;border-radius:3px}
.infobulle{position:fixed;z-index:60;max-width:380px;background:#020617;color:#E2E8F0;
  border:1px solid var(--ligne2);border-radius:9px;padding:10px 13px;font-size:11.8px;line-height:1.55;
  box-shadow:0 10px 28px rgba(0,0,0,.6);pointer-events:none}
.infobulle h4{margin:0 0 4px;font-size:12.5px;color:#fff}
.infobulle .tt-champ{color:#94A3B8}
.infobulle .tt-chemin{color:#CBD5E1;word-break:break-all}
@media print{
  :root{--bg:#FFFFFF;--panneau:#FFFFFF;--panneau2:#FFFFFF;--surface:#F1F5F9;
    --encre:#1E293B;--encre2:#334155;--muet:#64748B;--ligne:#E2E8F0;--ligne2:#CBD5E1;
    --rouge:#B91C1C;--orange:#B45309;--vert:#047857}
  body{background:#fff}
  .onglets,.barre,.actions,.h-jours,.h-vues{display:none!important}
  .cadre{box-shadow:none;break-inside:avoid}
  .page{padding:0}
}
@media (max-width:920px){
  .lane-lib,.patron-lib,.axe .lib,.rapport-min .lib{flex-basis:118px}
  .lane-lib b{font-size:11px}
  .h-lane .lab{width:130px}
  .h-entetes{margin-left:130px}
}
</style>
</head>
<body>
<svg width="0" height="0" style="position:absolute" aria-hidden="true">
  <defs>
    <symbol id="p-note" viewBox="0 0 24 24"><path d="M9.4 16.8V6.2l7.2-1.8v3.1l-5.8 1.5v7.8" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"/><circle cx="7.3" cy="17" r="2.2" fill="currentColor"/><circle cx="14.7" cy="7.7" r="1.9" fill="currentColor"/></symbol>
    <symbol id="p-sac" viewBox="0 0 24 24"><path d="M6.3 8.6h11.4l1.2 10.9H5.1z" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linejoin="round"/><path d="M9 8.6V7.2a3 3 0 0 1 6 0v1.4" fill="none" stroke="currentColor" stroke-width="1.7"/></symbol>
    <symbol id="p-mega" viewBox="0 0 24 24"><path d="M3.5 10.3v3.4l10 4.6V5.7z" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linejoin="round"/><path d="M13.5 9.2a4.6 4.6 0 0 1 0 5.6" fill="none" stroke="currentColor" stroke-width="1.7"/><path d="M6.2 14.9v4.3h3v-3.4" fill="none" stroke="currentColor" stroke-width="1.7"/></symbol>
    <symbol id="p-micro" viewBox="0 0 24 24"><rect x="9.2" y="3.4" width="5.6" height="10.2" rx="2.8" fill="none" stroke="currentColor" stroke-width="1.7"/><path d="M6.1 11.6a5.9 5.9 0 0 0 11.8 0" fill="none" stroke="currentColor" stroke-width="1.7"/><path d="M12 17.5v3M9.2 20.5h5.6" fill="none" stroke="currentColor" stroke-width="1.7"/></symbol>
    <symbol id="p-cloche" viewBox="0 0 24 24"><path d="M12 3.8a6 6 0 0 1 6 6v4.1l1.8 2.6H4.2L6 13.9V9.8a6 6 0 0 1 6-6z" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linejoin="round"/><circle cx="12" cy="19.3" r="1.5" fill="currentColor"/></symbol>
    <symbol id="p-sat" viewBox="0 0 24 24"><path d="M12 9.5v10.7M8.8 20.2h6.4" fill="none" stroke="currentColor" stroke-width="1.7"/><path d="M8.6 8.3a4.8 4.8 0 0 1 6.8 0" fill="none" stroke="currentColor" stroke-width="1.5"/><path d="M6.4 5.9a8 8 0 0 1 11.2 0" fill="none" stroke="currentColor" stroke-width="1.5"/><circle cx="12" cy="9" r="1.6" fill="currentColor"/></symbol>
    <symbol id="p-engr" viewBox="0 0 24 24"><g fill="none" stroke="currentColor" stroke-width="1.6"><circle cx="12" cy="12" r="4.2"/><path d="M12 3v3M12 18v3M3 12h3M18 12h3M5.6 5.6l2.1 2.1M16.3 16.3l2.1 2.1M18.4 5.6l-2.1 2.1M7.7 16.3l-2.1 2.1"/></g><circle cx="12" cy="12" r="1.3" fill="currentColor"/></symbol>
  </defs>
</svg>
<div class="page">
  <header>
    <div class="entete"><h1 id="titre"></h1><span class="sous-titre" id="sousTitre"></span></div>
    <div class="chips" id="chips"></div>
  </header>
  <nav class="onglets" id="onglets"></nav>
  <div class="barre">
    <input id="recherche" class="form-control" type="search" placeholder="Rechercher : playlist, séquence, prédicat…">
    <div class="filtres" id="filtres"></div>
    <div class="actions">
      <button id="btnCsv" class="btn btn-sm btn-outline-light" title="Occurrences du jour affiché">Exporter CSV (jour)</button>
      <button id="btnImprimer" class="btn btn-sm btn-primary">Imprimer</button>
    </div>
  </div>
  <main>
    <section id="vue-horloge" class="vue"></section>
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
var FAM={}; D.familles.forEach(function(f){FAM[f.cle]=f;});

var etat={vue:"horloge",jour:1,heure:9,q:""};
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

/* sémantique des horaires affichés (info-bulles — valable dans les trois
   modes de l'horloge ET dans les vues journée / heure / tableau) :
   - fenêtre du prédicat  : thread.when est vrai de HHhMM à HHhMM ; le
     déclencheur tire au DÉBUT de la fenêtre (transition faux → vrai),
     la séquence joue ensuite en continu jusqu'à épuisement de sa file ;
   - instant              : le prédicat ne devient vrai qu'à cette minute ;
   - sommet horaire (TOTH): fenêtre d'une heure, piste poussée en tête,
     superposée au flux (smooth_add) ;
   - relais               : fenêtre du schedule_switch, flux distant. */
function blocTemps(o){
  var t=o.t;
  if(t.famille==="toth")
    return "<div><b>sommet horaire : "+fmt(o.s)+"</b></div>"
      +"<div class='tt-chemin'>fenêtre du prédicat "+fmt(o.s)+" → "+fmt(o.e)
      +" — la piste du TOP HORAIRE est poussée en tête de fenêtre et diffusée "
      +"PAR-DESSUS le flux (smooth_add)</div>";
  if(t.famille==="relais")
    return "<div><b>relais : "+fmt(o.s)+" → "+fmt(o.e)+"</b></div>"
      +"<div class='tt-chemin'>fenêtre du schedule_switch : le flux distant "
      +"REMPLACE la radio interne (rotation et séquences)</div>";
  if(o.s===o.e)
    return "<div><b>instant : "+fmt(o.s)+"</b></div>"
      +"<div class='tt-chemin'>le prédicat ne devient vrai qu'à cette minute — "
      +"déclenchement ponctuel à ce moment précis</div>";
  return "<div><b>fenêtre du prédicat : "+fmt(o.s)+" → "+fmt(o.e)+"</b></div>"
    +"<div class='tt-chemin'>déclenchement au DÉBUT de la fenêtre ("+fmt(o.s)
    +") — la séquence joue ensuite en continu jusqu'à épuisement de sa file</div>";
}
/* infobulle d'une occurrence */
function infoOcc(o){
  var t=o.t,f=FAM[t.famille];
  var ch=t.chaine.map(function(c){return c.court;}).join(" → ");
  var h="<h4>"+esc(t.label)+"</h4>"
    +"<div><span class='tt-champ'>"+esc(f.label)+"</span></div>"+blocTemps(o);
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
    ? "horloge 24 h du jour, semaine et heure — séquences, TOTH, relais et rotation AutoDJ"
    : "séquences programmées du script Liquidsoap — horloge du jour, vues heure et journée";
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
  aj("HORLOGE",etat.vue==="horloge","",function(){etat.vue="horloge";render();});
  aj("SEMAINE",etat.vue==="semaine","",function(){etat.vue="semaine";render();});
  if(D.station) aj("CHAÎNE",etat.vue==="chaine","",function(){etat.vue="chaine";render();});
  for(var j=1;j<=7;j++){
    (function(j){
      aj(JJ[j],etat.vue==="jour"&&etat.jour===j,D.meta.total_par_jour[String(j)],function(){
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


/* ---------------- vue HORLOGE : cadran / anneaux / lignes ---------------- */
var NS="http://www.w3.org/2000/svg";
var HL={mode:"cadran",panneau:null};
function sv(tag,attrs){var e=document.createElementNS(NS,tag);
  if(attrs)for(var k in attrs)e.setAttribute(k,attrs[k]);return e;}
function polar(r,t){var a=((t/1440)*360-90)*Math.PI/180;
  return [280+r*Math.cos(a),280+r*Math.sin(a)];}
function pathArc(r,t0,t1){var p=polar(r,t0),q=polar(r,t1),large=(t1-t0)>720?1:0;
  return "M"+p[0].toFixed(2)+" "+p[1].toFixed(2)+" A"+r+" "+r+" 0 "+large
    +" 1 "+q[0].toFixed(2)+" "+q[1].toFixed(2);}
function pictoSvg(fam,r,t,ech,coul){
  var f=FAM[fam],p=polar(r,t),s=ech||1;
  var u=sv("use",{href:"#p-"+f.picto,x:-12*s,y:-12*s,width:24*s,height:24*s});
  u.setAttribute("transform","translate("+p[0].toFixed(1)+","+p[1].toFixed(1)+")");
  u.setAttribute("color",coul||"#fff");
  u.classList.add("it");u.dataset.famille=fam;
  return u;
}
function rotationSegments(j){
  if(D.station&&D.station.relais&&j===3)return [[0,359],[1410,1439]];
  return [[0,1439]];
}
function tipRotation(j){
  return "<h4>Rotation générale — AutoDJ</h4><div class='tt-champ'>fond sonore : "
    +"source next_song (API « nextsong » AzuraCast), en continu</div>"
    +((D.station&&D.station.relais&&j===3)
      ?"<div class='tt-chemin'>mercredi : active seulement hors relais "
       +"(00h00–06h00 et 23h30–24h00) — de 06h00 à 23h30 le flux distant remplace tout</div>"
      :"");
}
function renderHorloge(){
  var sec=document.getElementById("vue-horloge"),j=etat.jour;
  var occs=parJour[j].filter(function(o){return visible(o.t);});
  var h="<div class='cadre'><div class='cadre-titre'>Horloge 24 h — "+JJ[j]
    +"<span class='sous'>trois lectures du même jour · arcs et rectangles = fenêtres des prédicats "
    +"(déclenchement au début) · points = instants · cloches = sommets horaires TOTH</span></div>"
    +"<div class='h-jours' id='hJours'></div>"
    +"<div class='h-vues' id='hVues'>"
    +"<button class='h-vue"+(HL.mode==="cadran"?" actif":"")+"' data-m='cadran'>Cadran en tranches</button>"
    +"<button class='h-vue"+(HL.mode==="anneaux"?" actif":"")+"' data-m='anneaux'>Anneaux par type</button>"
    +"<button class='h-vue"+(HL.mode==="lignes"?" actif":"")+"' data-m='lignes'>Lignes horaires</button>"
    +"</div>";
  if(j===3&&D.meta.note_mercredi) h+="<div class='alerte-mer'>"+esc(D.meta.note_mercredi)+"</div>";
  h+="<div id='hZone'></div><div class='panneau-h' id='hPanneau'></div></div>";
  sec.innerHTML=h;
  var jb=document.getElementById("hJours");
  for(var j2=1;j2<=7;j2++)(function(j2){
    var n=D.meta.total_par_jour[String(j2)];
    var b=el("button","h-jour"+(j2===j?" actif":"")+(n===0?" vide":""),jb);
    b.innerHTML="<b>"+JJ[j2]+"</b><span>"+n+" décl.</span>";
    b.onclick=function(){etat.jour=j2;render();};
  })(j2);
  Array.prototype.forEach.call(sec.querySelectorAll(".h-vue"),function(b){
    b.onclick=function(){HL.mode=b.getAttribute("data-m");render();};
  });
  var zone=document.getElementById("hZone");
  if(HL.mode==="cadran")dessCadran(zone,j,occs);
  else if(HL.mode==="anneaux")dessAnneaux(zone,j,occs);
  else dessLignesH(zone,j,occs);
  if(!HL.panneau||!FAM[HL.panneau])
    HL.panneau=occs.length?occs[0].t.famille:"rotation";
  affPanneauH(HL.panneau,j);
}
/* ---- mode CADRAN : le jour en tranches autour d'un cadran 24 h ---- */
function dessCadran(zone,j,occs){
  zone.innerHTML="";
  var box=el("div","h-flex",zone);
  var svg=sv("svg",{width:560,height:560,viewBox:"0 0 560 560"});
  box.appendChild(svg);
  var leg=el("div","h-legende",box);
  /* fond rotation AutoDJ (anneau pointillé) */
  rotationSegments(j).forEach(function(sg){
    var p=sv("path",{d:pathArc(218,sg[0],sg[1]+1),fill:"none",stroke:"#64748B",
      "stroke-width":26,"stroke-dasharray":"3 8",opacity:.5});
    tip(p,tipRotation(j));
    svg.appendChild(p);
  });
  /* graduations horaires */
  for(var t=0;t<1440;t+=60){
    var a1=polar(244,t),b1=polar(252,t);
    svg.appendChild(sv("line",{x1:a1[0],y1:a1[1],x2:b1[0],y2:b1[1],
      stroke:"#64748B","stroke-width":(t%180===0)?1.6:1}));
    if(t%180===0){
      var lp=polar(262,t);
      var tx=sv("text",{x:lp[0],y:lp[1]+4,"text-anchor":"middle","font-size":12,"class":"svg-muet"});
      tx.textContent=fmt(t);svg.appendChild(tx);
    }
  }
  /* détourage du cadran : cercle extérieur bien marqué + cercle du moyeu */
  svg.appendChild(sv("circle",{cx:280,cy:280,r:237,fill:"none",
    stroke:"#94A3B8","stroke-width":2.5}));
  svg.appendChild(sv("circle",{cx:280,cy:280,r:120,fill:"none",
    stroke:"#334155","stroke-width":1.5}));
  /* tranches par famille (fenêtres) + points (instants) + cloches (TOTH) */
  var pose=[];
  occs.forEach(function(o){
    var f=FAM[o.t.famille];
    if(o.t.famille==="rotation")return;
    if(o.t.famille==="toth"){
      var u=pictoSvg("toth",138,o.s,0.8,FAM.toth.couleur);
      tip(u,infoOcc(o));
      svg.appendChild(u);
      return;
    }
    if(o.t.famille==="relais"){
      var pr=sv("path",{d:pathArc(201,o.s,o.e+1),fill:"none",stroke:f.couleur,
        "stroke-width":30,"stroke-linecap":"butt",opacity:.9});
      pr.classList.add("it");pr.dataset.famille="relais";
      tip(pr,infoOcc(o));
      svg.appendChild(pr);
      svg.appendChild(pictoSvg("relais",201,(o.s+o.e)/2,0.72,"#fff"));
      return;
    }
    if(o.s===o.e){
      var q=polar(160,o.s);
      var c=sv("circle",{cx:q[0],cy:q[1],r:3.6,fill:f.couleur,stroke:"#0F172A","stroke-width":1.2});
      c.classList.add("it");c.dataset.famille=o.t.famille;
      tip(c,infoOcc(o));
      svg.appendChild(c);
      return;
    }
    var longFen=(o.e-o.s+1)>=180;
    var r=longFen?160:201;
    if(!longFen){pose.forEach(function(g){if(o.s<=g[1]&&g[0]<=o.e)r=172;});}
    var p=sv("path",{d:pathArc(r,o.s,o.e+1),fill:"none",stroke:f.couleur,
      "stroke-width":(longFen?9:30),"stroke-linecap":"butt",opacity:.95});
    p.classList.add("it");p.dataset.famille=o.t.famille;
    tip(p,infoOcc(o));
    svg.appendChild(p);
    if(!longFen)svg.appendChild(pictoSvg(o.t.famille,r,(o.s+o.e)/2,0.72,"#fff"));
    else pose.push([o.s,o.e]);
  });
  /* aiguille « maintenant » */
  var d=new Date(),tm=d.getHours()*60+d.getMinutes();
  var n1=polar(60,tm),n2=polar(250,tm);
  svg.appendChild(sv("line",{x1:n1[0],y1:n1[1],x2:n2[0],y2:n2[1],stroke:"#EF4444",
    "stroke-width":2,opacity:.85}));
  svg.appendChild(sv("circle",{cx:n2[0],cy:n2[1],r:4,fill:"#EF4444"}));
  /* centre : jour + total */
  var c1=sv("text",{x:280,y:266,"text-anchor":"middle","font-size":15,"class":"svg-muet","font-weight":"600"});
  c1.textContent=JJ[j];svg.appendChild(c1);
  var c2=sv("text",{x:280,y:298,"text-anchor":"middle","font-size":34,"class":"svg-fort","font-weight":"700"});
  c2.textContent=D.meta.total_par_jour[String(j)];svg.appendChild(c2);
  var c3=sv("text",{x:280,y:318,"text-anchor":"middle","font-size":11,"class":"svg-muet"});
  c3.textContent="déclenchements séquences";svg.appendChild(c3);
  dessLegendeH(leg,j,occs);
}
/* ---- légende par groupes de familles ---- */
function dessLegendeH(leg,j,occs){
  leg.innerHTML="";
  var groupes={};
  D.familles.forEach(function(f){(groupes[f.groupe]=groupes[f.groupe]||[]).push(f);});
  ["Musique","Promo","Événement","Signal","Technique","Autre"].forEach(function(g){
    if(!groupes[g])return;
    var t=el("div","h-leg-titre",leg);t.textContent=g;
    var gr=el("div","h-leg-grille",leg);
    groupes[g].forEach(function(f){
      var occ=parJour[j].filter(function(o){return o.t.famille===f.cle&&visible(o.t);});
      var nb;
      if(f.cle==="rotation")nb="24 h continu";
      else if(f.cle==="relais")nb=(j===3?"1 fenêtre (flux distant)":"absent ce jour");
      else if(f.cle==="toth")nb=occ.length+" sommets";
      else nb=occ.length+" décl.";
      var item=el("div","h-leg-item",gr);
      item.innerHTML="<span class='pu' style='background:"+f.couleur+"'>"
        +"<svg width='13' height='13'><use href='#p-"+f.picto+"' width='24' height='24' transform='scale(0.55)'/></svg>"
        +"</span><span class='code' style='color:"+f.couleur+"'>"+f.code+"</span>"
        +"<span>"+esc(f.label)+"</span><span class='nb'>"+nb+"</span>";
      item.onclick=function(){affPanneauH(f.cle,etat.jour);};
    });
  });
}
/* ---- mode ANNEAUX : un anneau par famille ---- */
function dessAnneaux(zone,j,occs){
  zone.innerHTML="";
  var box=el("div","h-flex",zone);
  var svg=sv("svg",{width:560,height:560,viewBox:"0 0 560 560"});
  box.appendChild(svg);
  var liste=el("div","h-liste",box);
  D.familles.forEach(function(f,i){
    var r=100+i*13;
    if(f.cle==="rotation"){
      rotationSegments(j).forEach(function(sg){
        var p=sv("path",{d:pathArc(r,sg[0],sg[1]+1),fill:"none",stroke:f.couleur,
          "stroke-width":9,"stroke-dasharray":"3 8",opacity:.6});
        tip(p,tipRotation(j));
        svg.appendChild(p);
      });
      return;
    }
    var g=sv("g",{"data-fam":f.cle});
    occs.forEach(function(o){
      if(o.t.famille!==f.cle)return;
      if(o.s===o.e){
        var q=polar(r,o.s);
        var c=sv("circle",{cx:q[0],cy:q[1],r:3.2,fill:f.couleur,stroke:"#0F172A","stroke-width":1});
        c.classList.add("it");c.dataset.famille=f.cle;
        tip(c,infoOcc(o));g.appendChild(c);
      }else if(f.cle==="toth"){
        var u=pictoSvg("toth",r,o.s,0.7,FAM.toth.couleur);
        tip(u,infoOcc(o));g.appendChild(u);
      }else{
        var p=sv("path",{d:pathArc(r,o.s,o.e+1),fill:"none",stroke:f.couleur,
          "stroke-width":10,"stroke-linecap":"butt",opacity:.95});
        p.classList.add("it");p.dataset.famille=f.cle;
        tip(p,infoOcc(o));g.appendChild(p);
      }
    });
    svg.appendChild(g);
  });
  /* détourage : cercle extérieur bien marqué + cercle du moyeu */
  svg.appendChild(sv("circle",{cx:280,cy:280,r:242,fill:"none",
    stroke:"#94A3B8","stroke-width":2.5}));
  svg.appendChild(sv("circle",{cx:280,cy:280,r:88,fill:"none",
    stroke:"#334155","stroke-width":1.5}));
  /* aiguille + graduations 3 h */
  var d=new Date(),tm=d.getHours()*60+d.getMinutes();
  var n1=polar(60,tm),n2=polar(250,tm);
  svg.appendChild(sv("line",{x1:n1[0],y1:n1[1],x2:n2[0],y2:n2[1],stroke:"#EF4444",
    "stroke-width":2,opacity:.8}));
  for(var t=0;t<1440;t+=180){
    var lp=polar(254,t),tx=sv("text",{x:lp[0],y:lp[1]+4,"text-anchor":"middle",
      "font-size":12,"class":"svg-muet"});
    tx.textContent=fmt(t);svg.appendChild(tx);
  }
  /* liste des types : survol = éclaircir l'anneau, clic = panneau */
  D.familles.forEach(function(f){
    var occ=parJour[j].filter(function(o){return o.t.famille===f.cle&&visible(o.t);});
    var nb=(f.cle==="rotation")?"continu":(occ.length+" décl.");
    var li=el("div","h-lt",liste);
    li.innerHTML="<span class='pu' style='background:"+f.couleur+"'>"
      +"<svg width='14' height='14'><use href='#p-"+f.picto+"' width='24' height='24' transform='scale(0.58)'/></svg>"
      +"</span><span class='code' style='color:"+f.couleur+"'>"+f.code+"</span>"
      +"<span>"+esc(f.label)+"</span><span class='fam'>"+esc(f.groupe)+" · "+nb+"</span>";
    li.onmouseenter=function(){hlAnneau(f.cle,true);};
    li.onmouseleave=function(){hlAnneau(f.cle,false);};
    li.onclick=function(){affPanneauH(f.cle,etat.jour);};
  });
}
function hlAnneau(cle,on){
  Array.prototype.forEach.call(document.querySelectorAll("#hZone g[data-fam='"+cle+"'] path"),
    function(p){p.setAttribute("stroke-width",on?16:10);
      p.setAttribute("opacity",on?1:.95);});
}
/* ---- mode LIGNES : une lane horaire par famille ---- */
function dessLignesH(zone,j,occs){
  zone.innerHTML="";
  var cont=el("div","h-lignes",zone);
  var ent=el("div","h-entetes",cont);
  for(var hh=0;hh<24;hh++){var d=el("div",null,ent);d.textContent=(hh<10?"0":"")+hh+"h";}
  D.familles.forEach(function(f){
    var fo=occs.filter(function(o){return o.t.famille===f.cle;});
    var lane=el("div","h-lane",cont);
    var lab=el("div","lab",lane);
    lab.innerHTML="<span class='pu' style='background:"+f.couleur+"'>"
      +"<svg width='15' height='15'><use href='#p-"+f.picto+"' width='24' height='24' transform='scale(0.62)'/></svg>"
      +"</span><span class='code' style='background:"+f.couleur+"'>"+f.code+"</span>"
      +"<span>"+esc(f.label)+"</span>";
    var piste=el("div","h-piste",lane);
    if(f.cle==="rotation")piste.classList.add("h-fond-rot");
    for(var g=1;g<24;g++){var hdiv=el("div","hh",piste);hdiv.style.left=(g/24*100)+"%";}
    var now=el("div","h-now",piste);
    var d2=new Date(),tm2=d2.getHours()*60+d2.getMinutes();
    now.style.left=(tm2/1440*100)+"%";
    if(f.cle==="rotation"){tip(piste,tipRotation(j));return;}
    fo.forEach(function(o){
      if(o.s===o.e){
        var pt=el("div","h-pt",piste);
        pt.style.left=(o.s/1440*100)+"%";
        pt.style.background=f.couleur;
        pt.classList.add("it");pt.dataset.famille=f.cle;
        tip(pt,infoOcc(o));
      }else if(f.cle==="toth"){
        var cd=el("div","h-cloche",piste);
        cd.style.left=(o.s/1440*100)+"%";
        cd.style.color=f.couleur;
        cd.innerHTML="<svg width='12' height='12'><use href='#p-cloche' width='24' height='24' transform='scale(0.5)'/></svg>";
        cd.classList.add("it");cd.dataset.famille=f.cle;
        tip(cd,infoOcc(o));
      }else{
        var fe=el("div","h-fen",piste);
        fe.style.left=(o.s/1440*100)+"%";
        fe.style.width=((o.e-o.s+1)/1440*100)+"%";
        fe.style.background=f.couleur;
        fe.classList.add("it");fe.dataset.famille=f.cle;
        if((o.e-o.s+1)>=30)fe.textContent=f.code;
        tip(fe,infoOcc(o));
      }
    });
  });
}
/* ---- panneau de détail d'une famille ---- */
function affPanneauH(cle,j){
  var f=FAM[cle];if(!f)return;
  var box=document.getElementById("hPanneau");if(!box)return;
  HL.panneau=cle;
  var occ=parJour[j].filter(function(o){return o.t.famille===cle&&visible(o.t);});
  var fens=occ.filter(function(o){return o.s!==o.e;});
  var plages,nb;
  if(cle==="rotation"){plages="00h00 → 24h00 (continu)";nb="fond sonore continu";}
  else if(!occ.length){plages="absent ce jour";nb="aucun déclenchement";}
  else{
    plages=fens.length?fens.map(function(o){return fmt(o.s)+" → "+fmt(o.e);}).join(" · "):"—";
    nb=occ.length+" déclenchement(s) ce jour";
  }
  if(cle==="relais"&&occ.length)nb="1 fenêtre — flux distant, 0 déclenchement local";
  box.innerHTML="<div class='picto-big' style='background:"+f.couleur+"'>"
    +"<svg width='24' height='24'><use href='#p-"+f.picto+"' width='24' height='24'/></svg></div>"
    +"<div><h3>"+esc(f.label)+"</h3><p>"+esc(f.desc)+"</p>"
    +"<div class='tags'><span class='tag'>"+esc(f.groupe)+"</span>"
    +(f.file_lib?"<span class='tag'>"+esc(f.file_lib)+"</span>":"")
    +"<span class='tag'>"+esc(JJ[j])+" · "+esc(plages)+"</span>"
    +"<span class='tag ok'>"+esc(nb)+"</span></div></div>";
}
/* clic sur un symbole -> panneau ; aiguille rafraîchie toutes les 30 s */
(function(){
  var sec=document.getElementById("vue-horloge");
  sec.addEventListener("click",function(e){
    var cible=e.target;
    while(cible&&cible!==sec&&!(cible.classList&&cible.classList.contains("it")))cible=cible.parentNode;
    if(cible&&cible.dataset&&cible.dataset.famille)affPanneauH(cible.dataset.famille,etat.jour);
  });
})();
setInterval(function(){if(etat.vue==="horloge")renderHorloge();},30000);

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
      +"<div class='tt-chemin'>"+esc(noms)+"</div>"
      +"<div class='tt-champ'>familles dont un prédicat est vrai dans cette heure "
      +"— chaque fenêtre tire au début (voir l'horloge du jour)</div>");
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
    +"<div class='aide'>▭ fenêtre du prédicat (le déclencheur tire au DÉBUT de la fenêtre) "
    +"· ◆ instant (le prédicat ne devient vrai qu'à cette minute)"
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
  for(var j2=1;j2<=7;j2++) h2+="<button class='sel-j"+(j2===j?" actif":"")+"' data-j='"+j2+"'>"+JJ[j2]+"</button>";
  h2+="</div><select id='selHeure' class='form-select'>";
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
      var html="<h4>"+esc(f.label)+"</h4><div class='tt-champ'>minute "
        +fmtMin(m)+(e.inst?" — instant récurrent":" — fenêtre récurrente")+"</div>"
        +"<div class='tt-chemin'>le prédicat porte sur la MINUTE (valable aux heures "
        +"listées) : tirage à cette minute de chaque heure concernée</div>"
        +"<div class='tt-chemin'>heures : "+heures+"</div>";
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
        if(o.length){jours.push(JJ[j]);occ+=o.length;}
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
    +"<input id='pl-recherche' class='form-control' type='search' placeholder='Filtrer par nom…'>";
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
    +(D.meta.generateur?" · générateur "+esc(D.meta.generateur):"")
    +" · granularité : la minute.</div>";
  h+="<div>Horloge : tranche / arc / rectangle = fenêtre du prédicat "
    +"thread.when (le déclencheur tire au DÉBUT de la fenêtre, la séquence joue ensuite "
    +"en continu) · point = instant (le prédicat ne devient vrai qu'à cette minute) · "
    +"cloche = sommet horaire TOTH · anneau pointillé = rotation AutoDJ.</div>";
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
  a.download="grille_sequences_"+JJ[j].toLowerCase()+".csv";
  document.body.appendChild(a);a.click();a.remove();
};

function render(){
  renderOnglets();
  ["horloge","semaine","jour","heure","tableau","chaine","playlists"].forEach(function(v){
    document.getElementById("vue-"+v).style.display=(etat.vue===v)?"":"none";
  });
  if(etat.vue==="horloge")renderHorloge();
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
