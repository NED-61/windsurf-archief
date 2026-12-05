#!/usr/bin/env python3
"""Wedstrijddagen die al in een seizoensklassement zitten, als eigen wedstrijd (opdracht van Max, 5 december 2026; gevonden in
het bronnenonderzoek, ronde 2: docs/bronnenonderzoek.md).

- Windsurfer LT Nederland: de daguitslagen van de klassewedstrijden van 2024 (6) en 2025 (3), ZW-pdf's van windsurferclass.nl.
  Dezelfde races staan in de Windsurfer LT Jaarprijs van dat jaar (import_lt.py).
- Lowlandcup 2007 (NK Course, stop 1): Sailwave-uitslag (.mht) van formulawindsurfing.org. Dezelfde races zijn R1-R10 van
  NK Course 2007 (import_keet.py).
Elke dag staat als eigen wedstrijd in de reeks van het seizoen (series + stop_number), zoals Lowlandcup 2006 al deed. Welke races
van het seizoen een dag is, staat in data/seizoen_dagen.json (zie tools/seizoen.py): hier afgeleid uit de punten per race en door
tools/archive.py verify nagerekend. Ook de bestaande dag Lowlandcup 2006 (R1-R9 van NK Course 2006) wordt daar vastgelegd.

De ZW-pdf's bevatten bij een deel van de riders het lichaamsgewicht: de originelen gaan naar local-only/ (niet in git) en het
gewicht wordt niet overgenomen; ze staan ook op windsurferclass.nl (source.url).

Herhaalbaar: python3 tools/import_dagen.py [--dry-run]
"""
import argparse, email, json, os, re, sys
from datetime import date
from pathlib import Path
import pdfplumber
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import archive as A
import import_los as L
import import_keet as K
import import_lt as LT
import seizoen as S

SRC = "import_dagen"
L.SRC = SRC
K.SRC = SRC
RECEIVED = RETRIEVED = "2026-12-05"
rel, sha, clean, norm, cx = L.rel, L.sha, L.clean, L.norm, L.cx
WEB_NOTE = "Geraadpleegd op 5 december 2026 via een tekstweergave van de pagina (niet in de browser nagelezen)."
LT_UITSLAGEN = "https://windsurferclass.nl/uitslagen/"
WLT = "https://windsurferclass.nl/wp-content/uploads/"

# ---------------------------------------------------------------- evenementen en bronnen
# (jaar, stop, datum, plaats, bestand, url-pad, kop in de pdf of op de site)
LT_DAYS = [
    (2024, 1, "2024-04-14", "Almere", "Resultaten-Race-1-Windsurfer-LT-Nederland-2024-01-Almere-14-april-2024.pdf", "2024/05/", "LT Race 1: Almere"),
    (2024, 2, "2024-05-20", "Kinselmeer", "Resultaten-Windsurfer-LT-Nederland-2024-02-Kinselmeer-laatste-versie.pdf", "2024/05/", "LT Race 2: Kinselmeer"),
    (2024, 3, "2024-06-02", "Heeg", "Resultaten-Windsurfer-LT-Nederland-2024-03-Heeg.pdf", "2024/06/", "LT Race 3: Heeg"),
    (2024, 4, "2024-06-23", "Delft", "Resultaten-Windsurfer-LT-Nederland-2024-04-Delft.pdf", "2024/07/", "LT Race 4: Delft"),
    (2024, 5, "2024-08-25", "Kinselmeer", "Uitslagen-Windsurfer-LT05-Kinselmeer-2024.pdf", "2024/08/", "LT Race 5: Kinselmeer"),
    (2024, 6, "2024-10-27", "Giesbeek", "Uitslagen-Windsurfer-LT06-Giesbeek-2024.pdf", "2024/10/", "LT Race 6: Giesbeek"),
    (2025, 1, "2025-04-06", "Almere", "Uitslagen-LT-Jaarprijs-Race-1-2025-Almere.pdf", "2025/04/", "LT Race 1: Almere"),
    (2025, 2, "2025-05-11", "Giesbeek", "Uitslag-Giesbeek.pdf", "2025/06/", "LT Race 2: Giesbeek"),
    (2025, 3, "2025-06-09", "Paterswolde", "Einduitslag-course-race-Paterwolde.pdf", "2025/06/", "LT Race 3: Paterswolde"),
]
LT_SITE = {"name": "Windsurfer LT Nederland: Uitslagen", "url": LT_UITSLAGEN}
LOWLAND = "lowlandcup-2007"
LOWLAND_FILE = "Final Lowlandcup.mht"
LOWLAND_URL = "https://www.formulawindsurfing.org/wp-content/uploads/sites/5/old-files/news/070520/Final%20Lowlandcup.mht"

EVENTS, SOURCES = {}, {}
for y, n, d, place, fname, path, pub in LT_DAYS:
    slug = f"windsurfer-lt-jaarprijs-{y}-{d[5:7]}{d[8:]}"
    EVENTS[slug] = {"scope": "nl", "year": y, "name": f"Windsurfer LT Jaarprijs {y}, {place}", "series": "Windsurfer LT Jaarprijs",
                    "stop_number": n, "stops_known": 6 if y == 2024 else None, "date": d, "date_end": None, "location": place,
                    "discipline": "course_race", "organizer": "Windsurfer LT Nederland", "name_published": pub, "season": f"windsurfer-lt-jaarprijs-{y}",
                    "meta_sources": [{**LT_SITE, "used_for": f"datum, plaats en volgnummer: de pagina noemt '{d[8:].lstrip('0')}-{d[5:7]}-{y} {pub}' en linkt naar deze pdf. " + WEB_NOTE}],
                    "notes": [f"Daguitslag van klassewedstrijd {n} van de Windsurfer LT Jaarprijs {y} (Windsurfer LT Nederland). De races van deze dag tellen ook mee in het jaarklassement "
                              f"windsurfer-lt-jaarprijs-{y}; welke races dat zijn staat in data/seizoen_dagen.json (afgeleid uit de punten per race en nagerekend)."]}
    SOURCES[fname] = {"ev": slug, "type": "pdf", "kind": "uitslag", "status": "verwerkt", "private": True, "notes": LT.ZW_PRIV, "url": WLT + path + fname}
EVENTS[LOWLAND] = {"scope": "nl", "year": 2007, "name": "Lowlandcup 2007", "series": "NK Course", "stop_number": 1, "stops_known": None,
                   "date": "2007-05-17", "date_end": "2007-05-20", "location": "Grevelingen", "discipline": "course_race",
                   "organizer": "Nederlandse Vereniging van Wedstrijdsurfers", "name_published": "Lowlandcup", "season": "nk-course-2007",
                   "meta_sources": [{"name": "International Formula Windsurfing Class: Lowlands Cup 2007", "url": "https://www.formulawindsurfing.org/2007/05/20/2762/",
                                     "used_for": "verslag van 20 mei 2007 met de link naar deze uitslag (4 dagen, 10 races). " + WEB_NOTE},
                                    {"name": "kalender 2007 (archief Adri Keet)", "url": None,
                                     "used_for": "'NK-BK Formula/Slalom Grevelingendam 17-20 mei 2007' (planning; zie nk-course-2007)"}],
                   "notes": ["Datum en plaats volgen uit de kalender van 2007 (NK-BK Formula/Slalom Grevelingendam, 17-20 mei; een planning) en de uitslag zelf ('final as of 14:48 on May 20, 2007'): AANNAME dat dit dezelfde wedstrijd is.",
                             "De tien races zijn R1-R10 van NK Course 2007 (zie data/seizoen_dagen.json, nagerekend): de Lowlandcup was de eerste wedstrijd van het NK Formula 2007, zoals de Lowlandcup 2006 dat in 2006 was."]}
SOURCES[LOWLAND_FILE] = {"ev": LOWLAND, "type": "html", "kind": "uitslag", "status": "verwerkt",
                         "notes": "Sailwave-uitslag als .mht (opgeslagen webpagina, 20 mei 2007) van de International Formula Windsurfing Class", "url": LOWLAND_URL}


def ev_dir(slug):
    ev = EVENTS[slug]
    return ROOT / "archive" / ev["scope"] / str(ev["year"]) / slug


def dest_of(name):
    s = SOURCES[name]; ev = EVENTS[s["ev"]]
    if s.get("private"): return ROOT / "local-only" / ev["scope"] / str(ev["year"]) / s["ev"] / "bronnen" / name
    return ev_dir(s["ev"]) / "bronnen" / name


def bron(name):
    d = dest_of(name)
    return d if d.exists() else ROOT / "inbox/los" / name


def doc(slug, rid, cls, cls_pub, gender, equipment, entries, fmt, src, stype, method, checks, notes, **extra):
    ev = EVENTS[slug]
    return {"schema_version": 1, "id": rid,
            "event": {"name": ev["name"], "scope": ev["scope"], "series": ev["series"], "year": ev["year"], "stop_number": ev["stop_number"],
                      "stops_known": ev["stops_known"], "date": ev["date"], "location": ev["location"], "discipline": ev["discipline"], "gender": gender,
                      "class": cls, "class_label_published": cls_pub, "equipment": equipment},
            "format": fmt,
            "source": {"name": src.name, "url": SOURCES[src.name]["url"], "file": rel(src), "type": stype, "retrieved": RETRIEVED, "method": method,
                       "metadata_sources": ev["meta_sources"], "verified": "; ".join(checks)},
            "coverage": "complete", **extra, "notes": notes, "entries": entries, "detail": {}}


# ---------------------------------------------------------------- ZW-pdf van één wedstrijddag
def parse_zw_dag(path):
    """Als import_lt.parse_zw, maar een daguitslag kan gedeelde plaatsen hebben (twee keer 'Nr 46'): rijen in volgorde, niet op Nr.
    Een tabel staat hier steeds op volle breedte (alle races naast 'Punten'); een vervolgpagina herhaalt de kop."""
    tables, cur = [], None
    with pdfplumber.open(path) as pdf:
        for pi, pg in enumerate(pdf.pages, 1):
            lines = L.lines_of(pg, tol=2.5)
            diag = [l for l in pg.lines if abs(l["x1"] - l["x0"]) > 3 and abs(l["bottom"] - l["top"]) > 1.5]
            hi = next((i for i, ws in enumerate(lines) if ws[0]["text"] == "Nr"), None)
            assert hi is not None, f"geen kopregel op pagina {pi}"
            hdr = [" ".join(w["text"] for w in ws) for ws in lines[:hi]]
            hw = lines[hi]
            assert any(w["text"] == "Punten" for w in hw), f"pagina {pi} zonder kolom Punten (tabel over twee pagina's breed)"
            racecols = [(w["text"], w["x1"]) for w in hw if w["text"].isdigit()]
            name = next(h for h in hdr if h.startswith("Uitslag:")).split(":", 1)[1].strip()
            if cur is None or cur["table"] != name:
                cur = {"table": name, "header": hdr, "races": [r for r, _ in racecols], "rows": {}, "pages": [], "ndiag": 0}
                tables.append(cur)
            assert cur["races"] == [r for r, _ in racecols], f"andere races op pagina {pi}"
            cur["pages"].append(pi); cur["ndiag"] += len(diag)
            px = next(w for w in hw if w["text"] == "Punten")["x1"]
            nx = next(w for w in hw if w["text"] == "Naam")["x0"]
            for ws in lines[hi + 1:]:
                if not ws[0]["text"].isdigit() or len(ws) < 2 or ws[0]["x1"] > hw[0]["x1"] + 12 or ws[0]["top"] > pg.height - 70: continue
                rest = ws[1:]
                pts = [w for w in rest if abs(w["x1"] - px) < 6 and re.fullmatch(r"[\d.]+,\d", w["text"])]
                assert len(pts) == 1, f"punten niet gevonden: pagina {pi}, Nr {ws[0]['text']}"
                left = [w for w in rest if w["x1"] < pts[0]["x0"]]
                pre = [w for w in left if w["x0"] < nx - 2]
                row = {"nr": int(ws[0]["text"]), "punten": pts[0]["text"], "nat": pre[0]["text"], "sailno": " ".join(w["text"] for w in pre[1:]),
                       "naamcel": " ".join(w["text"] for w in left if w["x0"] >= nx - 2), "cells": {}, "struck": []}
                for w in rest:
                    if w["x0"] <= pts[0]["x1"]: continue
                    rc, x = min(racecols, key=lambda c: abs(c[1] - w["x1"]))
                    assert abs(x - w["x1"]) <= 9 and rc not in row["cells"], f"cel past niet: pagina {pi}, Nr {row['nr']}, '{w['text']}'"
                    assert w["text"].isdigit() or w["text"] in LT.ZW_CODES, f"onbekende cel: pagina {pi}, Nr {row['nr']}, '{w['text']}'"
                    row["cells"][rc] = w["text"]
                    mx, my = cx(w), (w["top"] + w["bottom"]) / 2
                    if any(l["x0"] - 1 <= mx <= l["x1"] + 1 and min(l["top"], l["bottom"]) - 1 <= my <= max(l["top"], l["bottom"]) + 1 for l in diag):
                        row["struck"].append(rc)
                cur["rows"][len(cur["rows"]) + 1] = row
    for t in tables:
        nrs = [r["nr"] for r in t["rows"].values()]
        assert nrs[0] == 1 and nrs == sorted(nrs) and all(n == i + 1 or n == nrs[i - 1] for i, n in enumerate(nrs)), f"{t['table']}: Nr loopt niet door: {nrs}"
        assert all(len(r["cells"]) == len(t["races"]) for r in t["rows"].values()), f"{t['table']}: onvolledige rij"
        assert sum(len(r["struck"]) for r in t["rows"].values()) == t["ndiag"], f"{t['table']}: niet elke streep hoort bij een cel"
    return tables


NAME_PLAIN = re.compile(r"^(?P<name>[^,]+)$")
NAME_WEIGHT = re.compile(r"^(?P<name>[^,]+), [\d.,]+(?: kg)?$")      # 'Naam, 71.8' of 'Naam, 96,4' (gewicht, niet overgenomen)


NAME_ZW = re.compile(r"^(?P<name>[^,]+), (?P<g>Man|Vrouw)(?:, (?P<div>[A-D]))?(?:, [\d.,]+ kg)?$")   # 'Naam, Man, A, 67,7 kg'; klasse of gewicht kan ontbreken


def name_parts(cell):
    m = NAME_ZW.match(cell) or NAME_WEIGHT.match(cell) or NAME_PLAIN.match(cell)
    assert m, f"naamcel niet herkend: {cell}"
    return m


def zw_dag_entries(t, divisions):
    out = []
    for r in t["rows"].values():
        m = name_parts(r["naamcel"]); g = m.groupdict()
        name, sail = clean(m["name"]), f"{r['nat']} {r['sailno']}"
        e = {"rank": r["nr"], "person": None, "sail": sail, "name": name, "nationality": r["nat"]}
        if g.get("g"): e["gender"] = "male" if g["g"] == "Man" else "female"
        e["division"] = g.get("div") or divisions.get((sail, name))
        e["points"] = [float(r["cells"][rc]) if r["cells"][rc].isdigit() else None for rc in t["races"]]
        e["race_remarks"] = {rc: r["cells"][rc].upper() for rc in t["races"] if not r["cells"][rc].isdigit()}
        e["discarded"] = sorted(t["races"].index(rc) + 1 for rc in r["struck"])
        e["total"] = None
        e["net"] = LT.num(r["punten"])
        out.append(e)
    return out


def dag_checks(entries, t, discards):
    """Netto nagerekend met twee mogelijke regels voor codes; de regel die alle netto-scores verklaart wordt vastgelegd."""
    n, races = len(entries), t["races"]
    starters = [sum(1 for r in t["rows"].values() if r["cells"][rc] != "dnc") for rc in races]
    rules = {"A5.2": ("elke code = aantal inschrijvingen + 1", lambda i, c: n + 1),
             "A5.3": ("DNC = aantal inschrijvingen + 1, een andere code = aantal riders dat in die race aan de start kwam + 1",
                      lambda i, c: n + 1 if c == "DNC" else starters[i] + 1)}
    ranks = [e["rank"] for e in entries]
    ties = sorted({x for x in ranks if ranks.count(x) > 1})
    out = [f"{n} riders; plaatsen oplopend vanaf 1" + (f" (gedeeld: {', '.join(map(str, ties))})" if ties else ", zonder gedeelde plaatsen"), f"{len(races)} races, elke rij compleet"]
    nets = [e["net"] for e in entries]
    out.append("rangschikking oplopend op netto" if all(a <= b + 1e-9 for a, b in zip(nets, nets[1:])) else "AFWIJKING: netto niet oplopend")
    best = None
    for key, (txt, f) in rules.items():
        bad, dev = [], []
        for e in entries:
            pts = [p if p is not None else f(i, e["race_remarks"][rc]) for i, (rc, p) in enumerate(zip(races, e["points"]))]
            if len(e["discarded"]) != discards: bad.append(f"{e['name']}: {len(e['discarded'])} weglatingen"); continue
            if discards and sorted((pts[i - 1] for i in e["discarded"]), reverse=True) != sorted(pts, reverse=True)[:discards]: bad.append(f"{e['name']}: niet de slechtste score weggelaten")
            s = sum(pts) - sum(pts[i - 1] for i in e["discarded"])
            if abs(s - e["net"]) > 0.01:
                bad.append(f"{e['name']} {s:g} != {e['net']:g}"); dev.append({"rider": e["name"], "field": "net", "published": e["net"], "recomputed": s})
        if best is None or len(bad) < len(best[2]): best = (key, txt, bad, dev)
        if not bad: break
    key, txt, bad, dev = best
    out.append(f"{discards} weglating(en) per rider, steeds de slechtste score" if discards else "geen weglatingen")
    out.append(f"netto herrekend uit de racepunten met regel {key} ({txt}): " + ("gelijk" if not bad else f"AFWIJKING bij {len(bad)} rider(s): " + "; ".join(bad[:8])))
    names = [norm(e["name"]) for e in entries]
    dup = sorted({x for x in names if names.count(x) > 1})
    out.append("geen dubbele namen" if not dup else f"DUBBELE NAMEN: {dup}")
    return out, (key, txt), dev


PARTS = [(r"^Windsurfer LT$", "overall", "Overall", None), (r"/ A\b", "a", "Gewichtsklasse A", None), (r"/ B\b", "b", "Gewichtsklasse B", None),
         (r"/ C\b", "c", "Gewichtsklasse C", None), (r"/ D\b", "d", "Gewichtsklasse D", None), (r"/ Dames", "dames", "Dames", "women"),
         (r"/ JEUGD", "jeugd", "Jeugd (U25)", None)]


def part_of(table):
    return next(p for p in PARTS if re.search(p[0], table))


def build_lt_day(y, n, d, place, fname):
    slug = f"windsurfer-lt-jaarprijs-{y}-{d[5:7]}{d[8:]}"
    src = bron(fname)
    T = parse_zw_dag(src)
    assert part_of(T[0]["table"])[1] == "overall", T[0]["table"]
    key = lambda r: (f"{r['nat']} {r['sailno']}", clean(name_parts(r["naamcel"])["name"]))
    divisions = {}
    for t in T[1:]:
        p = part_of(t["table"])
        if p[1] in "abcd":
            for r in t["rows"].values(): divisions[key(r)] = p[1].upper()
    hdr = " ".join(T[0]["header"])
    m = re.search(r"met (\d+) aftrekwedstrijd", hdr)
    discards = int(m.group(1)) if m else 0
    rrs = next((h for h in T[0]["header"] if h.startswith("RRS")), None)
    oid = f"{slug}-course-overall"
    out = []
    for t in T:
        p = part_of(t["table"])
        entries = zw_dag_entries(t, divisions)
        chk, rule, dev = dag_checks(entries, t, discards)
        fmt = {"type": "fleet_racing", "races": t["races"], "discards": discards,
               "scoring_system": (f"{rrs} (ZW)" if rrs else "lage punten (ZW)") + (f"; codes volgens regel {rule[0]}: {rule[1]}" if rule else ""),
               "code_points_published": False, "code_points_basis": "afgeleid: de regel die alle gepubliceerde netto-scores verklaart; de bron toont bij een code geen punten. Alleen voor de controle gebruikt."}
        shown = [h for h in t["header"] if not h.startswith(("Punten houden", "Regel A5.3", "RRS", "Basis config"))]
        notes = ["Gepubliceerd als '" + " - ".join(shown) + "' (ZW Zeilwedstrijden programma)." if shown else "Gepubliceerd als 'Uitslag: " + t["table"] + "' (ZW Zeilwedstrijden programma).",
                 "Codes staan in de bron in kleine letters en zonder punten: in points staat null en de code (in hoofdletters) in race_remarks."
                 + (f" Weggelaten scores zijn schuin doorgestreept ({discards} per rider)." if discards else ""),
                 "Het lichaamsgewicht dat in de bron achter een deel van de namen staat is niet overgenomen."
                 + (" De gewichtsklasse (division) staat in de naamcel." if y == 2025 else " De gewichtsklasse (division) is afgeleid uit de tabellen A-D in dezelfde pdf.")]
        extra = {}
        if p[1] != "overall":
            notes.append(f"Deelklassement van {oid}: dezelfde races, met de plaatsen per race opnieuw geteld binnen deze groep. Telt in het archief niet als extra start.")
            extra["subranking_of"] = oid
        miss = [e["name"] for e in entries if not e["division"]] if p[1] == "overall" else []
        if miss:
            chk.append(f"zonder gewichtsklasse: {', '.join(miss)}")
            notes.append(f"Zonder gewichtsklasse in de bron: {', '.join(miss)} (geen klasseletter in de naamcel en niet in een van de tabellen A-D).")
        if dev:
            for e in entries:
                if any(d["rider"] == e["name"] for d in dev): e["flag"] = "netto in de bron wijkt af van de som van de getoonde racepunten (zie notes)"
            notes.append("Afwijking in de bron, niet gecorrigeerd: bij " + ", ".join(f"{d['rider']} ({d['published']:g} gepubliceerd, {d['recomputed']:g} uit de racepunten)" for d in dev)
                         + ". Een half punt verschil hoort bij een gedeelde plaats in een race; de bron toont dan het afgeronde getal (zoals in de Jaarprijs).")
        d = doc(slug, f"{slug}-course-{p[1]}", p[2], t["table"], p[3], "LT", entries, fmt, src, "pdf",
                LT.ZW_METHOD.replace("; bij een tabel over twee pagina's zijn de rijen op 'Nr' samengevoegd", "; rijen in volgorde (gedeelde plaatsen mogelijk)"),
                chk, notes, **extra)
        if dev: d["detail"]["deviations"] = dev
        out.append(d)
    return out


# ---------------------------------------------------------------- Lowlandcup 2007 (Sailwave, .mht)
def build_lowlandcup_2007():
    src = bron(LOWLAND_FILE)
    msg = email.message_from_bytes(src.read_bytes())
    part = next(p for p in msg.walk() if p.get_content_type() == "text/html")
    soup = BeautifulSoup(part.get_payload(decode=True).decode(part.get_content_charset() or "latin-1"), "html.parser")
    h = [t.get_text(" ", strip=True) for t in soup.find_all(["h1", "h2", "h3"])]
    cap = soup.find("caption").get_text(" ", strip=True)
    m = re.search(r"Sailed:(\d+), Discards:(\d+), To count:(\d+), Entries:(\d+), Scoring system:(.+)$", " ".join(cap.split()))
    sailed, discards, count, n_pub, scoring = int(m[1]), int(m[2]), int(m[3]), int(m[4]), m[5].strip()
    rows = [[c.get_text(" ", strip=True) for c in tr.find_all(["td", "th"])] for tr in soup.find_all("table")[0].find_all("tr")]
    head, body = rows[0], rows[1:]
    races = [c for c in head if re.fullmatch(r"R\d+", c)]
    assert len(races) == sailed and head[:5] == ["Plaats", "Competitor", "Sailno", "Nat", "Division"] and head[-2:] == ["Total", "Nett"], head
    codes = {r[0]: float(r[2]) for r in ([c.get_text(" ", strip=True) for c in tr.find_all("td")] for tr in soup.find_all("table")[1].find_all("tr")) if len(r) == 3 and r[0] != "Code"}
    entries = []
    for r in body:
        rk = re.fullmatch(r"(\d+)(st|nd|rd|th)", r[0]); assert rk, r
        e = {"rank": int(rk[1]), "person": None, "sail": f"{r[3]} {r[2]}", "name": clean(r[1]), "nationality": r[3], "division": r[4],
             "points": [], "race_remarks": {}, "discarded": [], "total": float(r[-2]), "net": float(r[-1])}
        for i, c in enumerate(r[5:5 + len(races)]):
            mm = re.fullmatch(r"(\()?(?:(\d+\.\d)|([A-Z]{3}))\)?", c); assert mm, (r[1], c)
            e["points"].append(float(mm[2]) if mm[2] else None)
            if mm[3]: e["race_remarks"][races[i]] = mm[3]
            if mm[1]: e["discarded"].append(i + 1)
        entries.append(e)
    # codes zonder punten in de cel: voor de controle de punten uit de codetabel van de bron (DNC enz. 45, RDG 9)
    cp = codes.get("DNC")
    unknown = [f"{e['name']} {c} {v}" for e in entries for c, v in e["race_remarks"].items() if v not in codes]
    assert not unknown, f"code niet in de codetabel: {unknown}"
    filled = [{**e, "points": [codes[e["race_remarks"][r]] if p is None else p for r, p in zip(races, e["points"])]} for e in entries]
    chk = L.fleet_checks(filled, races, discards, n_published=n_pub)
    chk[-2] = chk[-2].replace("herrekend uit de racepunten", "herrekend uit de racepunten (code = punten uit de codetabel van de bron)")
    fmt = {"type": "fleet_racing", "races": races, "discards": discards, "races_to_count": count,
           "scoring_system": f"{scoring} (Sailwave), zoals gepubliceerd: '{' '.join(cap.split())}'", "code_points_published": True, "code_points": cp,
           "code_points_basis": "codetabel in de bron: " + ", ".join(f"{k} = {v:g}" for k, v in codes.items())}
    notes = [f"Gepubliceerd als '{h[1]} - {h[0]} - {h[2]} - {h[3]}' ({soup.title.get_text(strip=True)}; Sailwave 1.94).",
             "De bron noemt de klasse niet. Formula Windsurfing volgt uit de herkomst: de uitslag staat bij het verslag van de Lowlands Cup 2007 op de site van de internationale Formula Windsurfing-klasse, en NK Course 2007 is een Formula-klassement.",
             "Bij een code toont de bron geen punten: in points staat dan null en de code in race_remarks. Weggelaten scores staan in de bron tussen haakjes (" + str(discards) + " per rider). De kolom Division (men, youth, master, women) staat in division.",
             "Het bestand is een .mht (opgeslagen webpagina); namen en zeilnummers zoals gepubliceerd."]
    return [doc(LOWLAND, f"{LOWLAND}-course-formula-gold", "Formula, gold fleet", h[3], None, "formula", entries, fmt, src, "html",
                "BeautifulSoup: de Sailwave-tabel uit het html-deel van de .mht; cellen '(x)' = weggelaten, letters = code", chk, notes, )]


# ---------------------------------------------------------------- koppeling dag -> seizoen
UITLEG = ("Welke races van een seizoensklassement (format.season_standings) een losse wedstrijddag zijn die ook als eigen wedstrijd in het archief staat. "
          "Per koppeling: stop = id van de daguitslag, season = id van het seizoensklassement, races = {race van de dag: race van het seizoen}. "
          "Afgeleid uit de punten per race door tools/import_dagen.py (tools/seizoen.py) en nagerekend door tools/archive.py verify: voor elke rider die in "
          "allebei staat moet elke race hetzelfde zijn; elk verschil staat met toelichting in known_differences.")
KNOWN_2006 = ("In R1-R4 staat in NK Course 2006 bij 41 cellen een plaats één lager dan in de Lowlandcup-uitslag: het NK-klassement telt in die races ook "
              "Erwin Manges mee, die niet in de gold-fleet-uitslag van de Lowlandcup staat. Bij Richard Konstapel R4 staat in de Lowlandcup-uitslag (pdf-beeld) "
              "18, in het NK-bestand (Excel van Adri Keet) 10: verschil tussen de bronnen, niet opgelost.")


TOELICHTING = {
    "windsurfer-lt-jaarprijs-2025-0406-course-overall":
        "De daguitslag (pdf van april 2025) geeft Pascal Van Corbach in race 3 en Jelle de Kruijk in race 2 DNC; de jaarstand (afgedrukt op 20 december 2025) geeft "
        "hen daar een plaats (25 en 31), en de riders achter hen staan in die races één plaats lager. Kennelijk is de uitslag van Almere na de dag-pdf nog "
        "gecorrigeerd; beide bronnen staan zoals gepubliceerd in het archief.",
}


def make_links(results_new):
    """Alleen de hoofduitslag van elke dag (overall; Lowlandcup: gold fleet). De deelklassementen per gewichtsklasse worden per groep opnieuw
    geteld en de groepen van een dag en van het seizoen zijn niet altijd dezelfde, dus die worden niet gekoppeld."""
    R = S.results_by_id()
    R.update({r["id"]: r for r in results_new})
    links, report = [], []
    for r in results_new:
        if r.get("subranking_of"): continue
        ev = EVENTS[next(s for s in EVENTS if r["id"].startswith(s))]
        sid = f"{ev['season']}-course-overall" if ev["season"].startswith("windsurfer-lt") else "nk-2007-course-formula"
        found = S.find_mapping(r, R[sid], min_equal=0.9)
        if not found: sys.exit(f"{r['id']}: geen blok races in {sid} met dezelfde punten")
        mp, n, eq, tot = found
        _, _, _, diffs = S.compare(r, R[sid], mp)
        if diffs and r["id"] not in TOELICHTING: sys.exit(f"{r['id']} -> {sid}: {len(diffs)} verschillen zonder toelichting: {diffs[:6]}")
        links.append({"stop": r["id"], "season": sid, "races": mp, "riders": n, "cells_equal": eq, "cells": tot,
                      **({"known_differences": diffs, "toelichting": TOELICHTING[r["id"]]} if diffs else {})})
        report.append(f"{r['id']} = {sid} races {S.race_span(mp)}: {eq}/{tot} cellen gelijk, {n} riders")
    a, b = R["lowlandcup-2006-course-formula-gold"], R["nk-2006-course-formula"]
    mp = {x: x for x in a["format"]["races"]}
    n, eq, tot, diffs = S.compare(a, b, mp)
    links.append({"stop": a["id"], "season": b["id"], "races": mp, "riders": n, "cells_equal": eq, "cells": tot, "known_differences": diffs, "toelichting": KNOWN_2006})
    report.append(f"{a['id']} = {b['id']} races R1-R9: {eq}/{tot} cellen gelijk, {n} riders ({len(diffs)} bekende verschillen)")
    order = {r: i for i, r in enumerate(R)}
    links.sort(key=lambda l: (l["season"], list(l["races"].values())[0].zfill(4), l["stop"]))
    return links, report


# ---------------------------------------------------------------- registratie en wegschrijven (als import_lt.py)
def register_sources(dry):
    inbox = ROOT / "inbox/los"
    reg = A.load(); today = str(date.today()); moved = 0
    for name, s in SOURCES.items():
        f, dest = inbox / name, dest_of(name)
        if f.is_file():
            h = sha(f)
            print(("(dry-run) " if dry else "") + f"{rel(f)} -> {rel(dest.parent)}/" + (" (niet in git)" if rel(dest).startswith("local-only/") else ""))
            if dry: continue
            if dest.exists():
                if sha(dest) != h: sys.exit(f"{rel(dest)} bestaat al met andere inhoud; niets verplaatst")
                print(f"  LET OP: identieke kopie stond al op de bestemming; {rel(f)} blijft in de inbox staan")
            else:
                dest.parent.mkdir(parents=True, exist_ok=True)
                os.rename(f, dest)
                assert sha(dest) == h, f"hash gewijzigd: {dest}"
                moved += 1
        elif dest.is_file(): h = sha(dest)
        else: continue
        if dry: continue
        it = next((i for i in reg["items"] if i.get("sha256") == h), None)
        if it is None:
            it = {"ref": f"inbox/los/{name}", "received": RECEIVED}; reg["items"].append(it)
        it.update({"type": s["type"], "status": s["status"], "updated": today, "scope": EVENTS[s["ev"]]["scope"], "channel": "los", "kind": s["kind"],
                   "sha256": h, "archived": rel(dest), "url": s["url"], "notes": s["notes"]})
        it.pop("outputs", None)
    if not dry: A.save(reg)
    return moved


def event_doc(slug, rs):
    ev = EVENTS[slug]
    f = ev_dir(slug) / "event.json"
    old = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
    notes = [n for n in old.get("notes", []) if n not in ev["notes"]] + ev["notes"]
    d = {**old, "event_slug": slug, "scope": ev["scope"], "name": ev["name"], "series": ev["series"], "year": ev["year"],
         "stop_number": ev["stop_number"], "stops_known": ev["stops_known"], "date": ev["date"], "date_end": ev["date_end"], "location": ev["location"],
         "discipline": ev["discipline"], "classes": [r["id"] for r in rs], "metadata_sources": ev["meta_sources"], "notes": notes,
         "organizer": ev["organizer"], "name_published": ev["name_published"]}
    return d


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--dry-run", action="store_true"); a = ap.parse_args()
    moved = register_sources(a.dry_run)
    per_event = {f"windsurfer-lt-jaarprijs-{y}-{d[5:7]}{d[8:]}": build_lt_day(y, n, d, place, fname) for y, n, d, place, fname, _, _ in LT_DAYS}
    per_event[LOWLAND] = build_lowlandcup_2007()
    results = [r for rs in per_event.values() for r in rs]
    links, link_report = make_links(results)
    counts, log, pend = L.link_people(results, a.dry_run)
    if not a.dry_run:
        for slug, rs in per_event.items():
            d = ev_dir(slug)
            (d / "uitslagen").mkdir(parents=True, exist_ok=True)
            for r in rs:
                (d / "uitslagen" / f"{r['id']}.json").write_text(json.dumps(r, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
            (d / "event.json").write_text(json.dumps(event_doc(slug, rs), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        old = [l for l in S.load_links() if l["stop"] not in {x["stop"] for x in links}]
        S.save_links(sorted(old + links, key=lambda l: (l["season"], list(l["races"].values())[0].zfill(4), l["stop"])), UITLEG)
        reg = A.load()
        used = {}
        for slug, rs in per_event.items():
            for r in rs: used.setdefault(r["source"]["file"], []).append(f"{rel(ev_dir(slug))}/uitslagen/{r['id']}.json")
        for it in reg["items"]:
            if it.get("archived") in used:
                it.update(status="verwerkt", updated=str(date.today()), outputs=sorted(used[it["archived"]]))
                note = "verwerkt met tools/import_dagen.py"
                if note not in (it.get("notes") or ""): it["notes"] = "; ".join(x for x in (it.get("notes"), note) if x)
        A.save(reg)
        import counting; counting.apply(quiet=True)
    pend_extra = K.extra_proposals(results, a.dry_run)
    print(json.dumps({"dry_run": a.dry_run, "bronnen_verplaatst": moved,
                      "uitslagen": {r["id"]: {"riders": len(r["entries"]), "controle": r["source"]["verified"]} for r in results},
                      "koppeling_dag_seizoen": link_report,
                      "koppelen": counts, "gekoppeld_op": log, "open_voorstellen": pend + pend_extra}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
