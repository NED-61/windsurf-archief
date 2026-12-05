#!/usr/bin/env python3
"""Koppeling tussen een losse wedstrijddag en het seizoensklassement waar die dag in zit (opdracht van Max, 5 december 2026).

Een seizoensklassement (format.season_standings, bijv. de Windsurfer LT Jaarprijs of het NK Course over een heel jaar) telt de races
van een aantal wedstrijddagen samen. Staat zo'n dag ook als eigen wedstrijd in het archief (bijv. Lowlandcup 2006 = races R1-R9 van
NK Course 2006), dan legt data/seizoen_dagen.json vast welke races van het seizoen die dag zijn:

  {"stop": <id van de daguitslag>, "season": <id van het seizoensklassement>, "races": {<race van de dag>: <race van het seizoen>}, ...}

De koppeling wordt afgeleid uit de punten per race (find_mapping) en nagerekend door tools/archive.py verify (check_links): voor elke
rider die in allebei staat moet elke race hetzelfde zijn (zelfde plaats, of in allebei een code). De site gebruikt de koppeling
voor een kopregel met de wedstrijddagen boven de racekolommen van het seizoen en een verwijzing op de pagina van de dag.
"""
import json
import re
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LINKS = ROOT / "data/seizoen_dagen.json"
MIN_EQUAL = 0.98       # aandeel gelijke cellen dat nodig is om een dag aan een reeks seizoensraces te koppelen


def load_links():
    return json.loads(LINKS.read_text(encoding="utf-8"))["links"] if LINKS.exists() else []


def save_links(links, uitleg):
    LINKS.write_text(json.dumps({"schema_version": 1, "uitleg": uitleg, "links": links}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def results_by_id():
    out = {}
    for f in sorted(ROOT.glob("archive/*/*/*/uitslagen/*.json")):
        d = json.loads(f.read_text(encoding="utf-8"))
        out[d["id"]] = d
    return out


def _norm(s):
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    s = re.sub(r"\bvd\b", "van der", s)
    return " ".join(re.sub(r"[^a-z ]+", " ", s).split())


def _sail(s):
    return re.sub(r"\D", "", s or "")


def pair_riders(stop, season):
    """Riders die in allebei staan: eerst op naam, daarna op zeilnummer als dat in allebei maar één keer voorkomt."""
    se = [e for e in season["entries"]]
    by_name = {}
    for e in se: by_name.setdefault(_norm(e.get("name")), []).append(e)
    sails = {}
    for e in se: sails.setdefault(_sail(e.get("sail")), []).append(e)
    stop_sails = {}
    for e in stop["entries"]: stop_sails.setdefault(_sail(e.get("sail")), []).append(e)
    pairs = []
    for e in stop["entries"]:
        m = by_name.get(_norm(e.get("name")))
        if m and len(m) == 1: pairs.append((e, m[0])); continue
        s = _sail(e.get("sail"))
        if s and len(sails.get(s, [])) == 1 and len(stop_sails[s]) == 1: pairs.append((e, sails[s][0]))
    return pairs


def _cell(doc, e, i):
    """("n", plaats) of ("c", code). Een code telt als code, ook als de bron er punten bij geeft (NK Course 2006: DNC = 37)."""
    races = doc["format"]["races"]
    code = (e.get("race_remarks") or {}).get(races[i])
    p = (e.get("points") or [None] * len(races))[i]
    if code or p is None: return ("c", code or "")
    return ("n", float(p))


def compare(stop, season, mapping):
    """-> (aantal riders, gelijke cellen, cellen, verschillen). mapping: {race van de dag: race van het seizoen}."""
    pairs = pair_riders(stop, season)
    sr, tr = stop["format"]["races"], season["format"]["races"]
    eq = tot = 0
    diffs = []
    for a, b in pairs:
        for dr, srace in mapping.items():
            x, y = _cell(stop, a, sr.index(dr)), _cell(season, b, tr.index(srace))
            tot += 1
            if x == y or (x[0] == "c" and y[0] == "c"): eq += 1
            else: diffs.append(f"{a.get('name')} race {dr}/{srace}: {x[1] or '-'} tegen {y[1] or '-'}")
    return len(pairs), eq, tot, diffs


def find_mapping(stop, season, min_equal=MIN_EQUAL):
    """Het aaneengesloten blok seizoensraces dat het best overeenkomt met de races van de dag, of None."""
    sr, tr = stop["format"].get("races") or [], season["format"].get("races") or []
    best = None
    for o in range(len(tr) - len(sr) + 1):
        mp = {d: tr[o + j] for j, d in enumerate(sr)}
        n, eq, tot, _ = compare(stop, season, mp)
        if tot and (best is None or eq / tot > best[0]): best = (eq / tot, mp, n, eq, tot)
    if best and best[0] >= min_equal and best[2] >= 3: return best[1], best[2], best[3], best[4]
    return None


def race_span(mapping):
    v = list(mapping.values())
    return v[0] if len(v) == 1 else f"{v[0]}-{v[-1]}"


def check_links(results=None):
    """Voor tools/archive.py verify: -> lijst met problemen (leeg = alles klopt). Elk verschil tussen dag en seizoen moet als
    known_differences (met toelichting) in de koppeling staan; een nieuw of verdwenen verschil is een probleem."""
    results = results or results_by_id()
    bad = []
    for l in load_links():
        a, b = results.get(l["stop"]), results.get(l["season"])
        if not a or not b: bad.append(f"seizoen_dagen: uitslag ontbreekt: {l['stop'] if not a else l['season']}"); continue
        n, eq, tot, diffs = compare(a, b, l["races"])
        known = l.get("known_differences") or []
        new, gone = [d for d in diffs if d not in known], [d for d in known if d not in diffs]
        if n < 3 or new or gone:
            bad.append(f"seizoen_dagen: {l['stop']} -> {l['season']} races {race_span(l['races'])}: {eq} van {tot} cellen gelijk ({n} riders)"
                       + (f"; nieuw verschil: {'; '.join(new[:4])}" if new else "") + (f"; verschil verdwenen: {'; '.join(gone[:4])}" if gone else ""))
    return bad
