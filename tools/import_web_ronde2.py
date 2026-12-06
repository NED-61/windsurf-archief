#!/usr/bin/env python3
"""Single results found on the web in the source research of December 2026 (docs/bronnenonderzoek.md), batch 4:

- NK Course 2003, Almere (round 1 of the Open NK Courserace 2003, 21 April 2003): Sailwave text pdf of the NVW on formulawindsurfing.org,
  fleets Formula (43), Formula Youth (13) and Longboard (3).

Repeatable: python3 tools/import_web_ronde2.py [--dry-run]
"""
import argparse, json, os, re, sys
from datetime import date
from pathlib import Path

import pdfplumber

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import archive as A
import import_los as L
import import_keet as K
import import_sailwave_ronde2 as SR          # before SRC below: this import sets L.SRC/K.SRC to its own name
import sailwave_pdftext as P

SRC = "import_web_ronde2"
L.SRC = SRC
K.SRC = SRC
RECEIVED = RETRIEVED = "2026-12-06"
WEB = ROOT / "inbox/los/bronnenonderzoek-2026-12-05/web"
rel, sha, clean = L.rel, L.sha, L.clean

EVENTS = {
    "nk-course-2003-0421": dict(year=2003, name="NK Course 2003, Almere", series="NK Course", discipline="course_race", stop_number=1,
        date="2003-04-21", date_end=None, location="Almere", organizer="Nederlandse Vereniging van Wedstrijdsurfers (NVW)",
        files=[("2003-ONK-Courserace-ronde1-Almere.pdf", "https://www.formulawindsurfing.org/wp-content/uploads/sites/5/old-files/news/030423_1/results.pdf")], meta=[],
        notes=["Eerste ronde van het Open Nederlands Kampioenschap Courserace 2003 (tweede paasdag). De bron heet 'Tussenstand ONK 21 april 2003' met onderaan 'Uitslag Almere 21-04-2003': de stand na deze ene wedstrijddag. De eindstand van het ONK 2003 en de andere rondes zijn niet gevonden.",
               "De pdf stond bij een nieuwsbericht van 23 april 2003 op de site van de Formula Windsurfing Class (map old-files/news/030423_1)."]),
    "gpa-2026": dict(year=2026, name="Grote Prijs van Aalsmeer 2026", short_name="GPA 2026", series="Grote Prijs van Aalsmeer", discipline="long_distance",
        date="2026-10-04", date_end=None, location="Westeinderplassen, Aalsmeer", organizer="Wind Surf Club Aalsmeer (WSCA)",
        files=[("2026-Grote-Prijs-van-Aalsmeer.pdf", "https://hollandwindsurfing.nl/wp-content/uploads/2026/10/Grote-prijs-van-Aalsmeer-2026-Uitslag-20261004.pdf")],
        meta=[{"name": "WSCA: Wedstrijdregels GPA 2026", "url": "https://www.wsca.nl/wp-content/uploads/2026/09/Wedstrijdregels-GPA-2026-20260823.pdf",
               "used_for": "datum (zondag 4 oktober 2026), klassen (Open windfoil, iQ Foil, Windsurfer LT/Kona One, Wing, Open windsurf, Rookies op de korte baan), wedstrijdduur 2u30 plus het rondje afmaken (geraadpleegd 6 december 2026)"}],
        notes=["GPA = Grote Prijs van Aalsmeer, jaarlijks georganiseerd door Wind Surf Club Aalsmeer.",
               "De uitslag-pdf komt van hollandwindsurfing.nl en bevat alleen de klassen Open windsurf tot max 9,5 m², Windsurfers LT/Kona One, Wing en de Rookies op de korte baan. De foilklassen uit de wedstrijdregels (Open windfoil en iQ Foil) staan er niet in en zijn niet gevonden; in het archief staan dus alleen de windsurfklassen uit deze pdf.",
               "De klasse Wing staat ook in de pdf (1 deelnemer) maar is niet opgenomen: wingen is geen windsurfen (zelfde keuze als bij de GPA 2025)."]),
    "ijspegel-trofee-2026": dict(year=2026, name="IJspegel Trofee 2026", series="IJspegel Trofee", discipline="course_race",
        date="2026-11-15", date_end=None, location="Ter Aar", organizer="Surfclub Ter Aar (SCTA)",
        files=[("2026-IJspegel-Trofee-raceboards.pdf", "https://hollandwindsurfing.nl/wp-content/uploads/2026/11/IJspegeltroffee-2026-uitslagen-Raceboards.pdf"),
               ("2026-IJspegel-Trofee-foils.pdf", "https://hollandwindsurfing.nl/wp-content/uploads/2026/11/IJspegeltroffee-2026-uitslagen-Foils-1.pdf")], meta=[],
        notes=["Twee Sailwave-uitslagen (afgedrukt als pdf): 'Raceboards' met de klassen Division II A, Division II C, Raceboard, Techno 293 en Windsurfer, en 'Foils' met één klasse Foil.",
               "Datum: beide pdf's zijn afgedrukt op zondag 15 november 2026 (rond 15 uur, volgens de pdf-gegevens); de uitslag zelf noemt geen datum. AANNAME: de wedstrijd was die dag.",
               "In de kop van de raceboard-uitslag staat 'IJSpegel Trofee 2025'. De titel in de pdf-gegevens ('Sailwave results for IJspegel at Surfclub Ter Aar 2026'), de afdrukdatum en de bestandsnaam zeggen 2026: de kop is kennelijk blijven staan uit het Sailwave-bestand van vorig jaar."]),
}


SNEEK_NOTES = ["De Sneekweek is de jaarlijkse zeilweek op het Sneekermeer (organisatie: Koninklijke Watersport Sneek, KWS), in de eerste week van augustus. De precieze data staan niet in de bron; daarom zonder datum.",
               "Uitslagpagina's per klasse op sneekweek.nl, gemaakt met ZW-Scoring (Gerhard Bouma). Er staan ook andere klassen van de Sneekweek op (zeilboten); alleen de windsurfklassen zijn opgenomen."]
for _y, _files in {
    2022: [("2022-Sneekweek-LT-tot85.html", "https://www.sneekweek.nl/uitslagen/2022/sneekweek/windsurfer-lt-tot-85-kg"),
           ("commoncrawl/nl_sneekweek/sneekweek.nl_uitslagen_2022_sneekweek_windsurfer-lt-boven-85-kg.html", "https://www.sneekweek.nl/uitslagen/2022/sneekweek/windsurfer-lt-boven-85-kg"),
           ("commoncrawl/nl_sneekweek/sneekweek.nl_uitslagen_2022_sneekweek_windsurfer-lt-tot-85-kg-lb.html", "https://www.sneekweek.nl/uitslagen/2022/sneekweek/windsurfer-lt-tot-85-kg-lb"),
           ("commoncrawl/nl_sneekweek/sneekweek.nl_uitslagen_2022_sneekweek_windsurfer-lt-boven-85-kg-lb.html", "https://www.sneekweek.nl/uitslagen/2022/sneekweek/windsurfer-lt-boven-85-kg-lb")],
    2023: [("2023-Sneekweek-LT-tot85.html", "https://www.sneekweek.nl/uitslagen/2023/sneekweek/windsurfer-lt-tot-85kg"),
           ("2023-Sneekweek-LT-vanaf85.html", "https://www.sneekweek.nl/uitslagen/2023/sneekweek/windsurfer-lt-85kg"),
           ("commoncrawl/nl_sneekweek/sneekweek.nl_uitslagen_2023_sneekweek_windfoil-iqfoil.html", "https://www.sneekweek.nl/uitslagen/2023/sneekweek/windfoil-iqfoil")],
    2024: [("2024-Sneekweek-LT-tot85.html", "https://www.sneekweek.nl/uitslagen/2024/sneekweek/windsurfer-lt-tot-85kg"),
           ("2024-Sneekweek-LT-vanaf85.html", "https://www.sneekweek.nl/uitslagen/2024/sneekweek/windsurfer-lt-vanaf-85kg")],
    2025: [("2025-Sneekweek-LT-tot80.html", "https://www.sneekweek.nl/uitslagen/2025/sneekweek/windsurfer-lt-tot-80kg"),
           ("2025-Sneekweek-LT-dames.html", "https://www.sneekweek.nl/uitslagen/2025/sneekweek/windsurfer-lt-dames")]}.items():
    EVENTS[f"sneekweek-{_y}"] = dict(year=_y, name=f"Sneekweek {_y}", series="Sneekweek", discipline="course_race", date=None, date_end=None,
                                     location="Sneekermeer, Sneek", organizer="Koninklijke Watersport Sneek (KWS)", files=_files, meta=[], notes=list(SNEEK_NOTES))


def ev_dir(slug):
    return ROOT / "archive/nl" / str(EVENTS[slug]["year"]) / slug


def in_inbox(fname):
    """A file in web/ (plain name) or elsewhere in the research folder ('commoncrawl/nl_sneekweek/...')."""
    return (WEB.parent / fname) if "/" in fname else WEB / fname


def dest_of(slug, fname, url):
    name = Path(url).name if url else Path(fname).name
    if not Path(name).suffix: name += ".html"                     # web page without extension ('.../windsurfer-lt-tot-85-kg')
    return ev_dir(slug) / "bronnen" / name


def bron(slug, i=0):
    fname, url = EVENTS[slug]["files"][i]
    d = dest_of(slug, fname, url)
    return d if d.exists() else in_inbox(fname)


def doc(slug, rid, cls, cls_pub, equipment, entries, fmt, stype, method, checks, notes, gender=None, i=0, **extra):
    ev = EVENTS[slug]
    fname, url = ev["files"][i]
    return {"schema_version": 1, "id": rid,
            "event": {"name": ev["name"], "scope": "nl", "series": ev["series"], "year": ev["year"], "stop_number": ev.get("stop_number"), "stops_known": None,
                      "date": ev["date"], "location": ev["location"], "discipline": ev["discipline"], "gender": gender,
                      "class": cls, "class_label_published": cls_pub, "equipment": equipment},
            "format": fmt,
            "source": {"name": Path(url).name if url else fname, "url": url, "file": rel(dest_of(slug, fname, url)), "type": stype, "retrieved": RETRIEVED,
                       "method": method, "metadata_sources": ev["meta"], "verified": "; ".join(checks)},
            "coverage": "complete", **extra, "notes": notes, "entries": entries, "detail": {}}


# ---------------------------------------------------------------- NK Course 2003, Almere
ROW2003 = re.compile(r"^(\d+) (Formula \(Youth\)|Formula|Longboard) (.+?) (\d+) (.+?) ([A-Z]{3}) ((?:(?:\d+|[A-Z]{3}) )+)(\d+\.\d)$")
FLEET2003 = re.compile(r"^(.+?) Fleet - Sailed: (\d+) Discards: (\d+) Ratings: (\w+)$")
FLEETS2003 = {"Formula": ("formula", "Formula", "formula"), "Formula (Youth)": ("formula-jeugd", "Formula jeugd", "formula"), "Longboard": ("longboard", "Longboard", "longboard")}


def read_2003(path):
    rows, fleets, titles = [], {}, []
    with pdfplumber.open(path) as pdf:
        for pg in pdf.pages:
            for ln in pg.extract_text().splitlines():
                m = ROW2003.match(ln)
                if m:
                    rows.append(dict(rank=int(m[1]), fleet=m[2], cls=m[3], sail=m[4], name=clean(m[5]), nat=m[6], cells=m[7].split(), pts=float(m[8]))); continue
                f = FLEET2003.match(ln)
                if f: fleets[f[1]] = dict(sailed=int(f[2]), discards=int(f[3]), ratings=f[4], line=ln); continue
                if not ln.startswith("Pos Fleet") and ln not in titles: titles.append(ln)
    return rows, fleets, titles


def fleet_points(rows, nraces):
    """Points per race = place among the finishers of this fleet (the source shows the place in the shared start); codes: DNC = entries + 1,
    another code = riders of this fleet that started in that race (no DNC) + 1. Returns per row the points (codes included) and the code points."""
    n = len(rows)
    out = {id(r): [None] * nraces for r in rows}
    for i in range(nraces):
        fin = sorted((int(r["cells"][i]), id(r)) for r in rows if r["cells"][i].isdigit())
        assert len({v for v, _ in fin}) == len(fin), f"gedeelde plaats in race {i + 1}"
        for k, (_, rid) in enumerate(fin, 1): out[rid][i] = float(k)
        starters = sum(1 for r in rows if r["cells"][i] != "DNC")
        for r in rows:
            c = r["cells"][i]
            if not c.isdigit(): out[id(r)][i] = float(n + 1) if c == "DNC" else float(starters + 1)
    return out


def build_2003():
    slug = "nk-course-2003-0421"
    src = bron(slug)
    rows, fleets, titles = read_2003(src)
    assert len(rows) == 59, len(rows)
    out = []
    for fl, (fslug, cls, equip) in FLEETS2003.items():
        rs = [r for r in rows if r["fleet"] == fl]
        info = fleets[fl]
        nr = info["sailed"]
        assert all(len(r["cells"]) == nr for r in rs), fl
        races = [f"R{i}" for i in range(1, nr + 1)]
        pts = fleet_points(rs, nr)
        entries, bad = [], []
        for r in sorted(rs, key=lambda r: (r["rank"], rs.index(r))):
            p = pts[id(r)]
            net = sum(p) - sum(sorted(p, reverse=True)[:info["discards"]])
            if abs(net - r["pts"]) > 1e-6: bad.append((r["name"], r["pts"], net))
            g = "female" if re.search(r"Women|\(W\)", r["cls"]) else "male" if re.search(r"Men|\(M\)", r["cls"]) else None
            div = re.sub(r"\s*\((M|W)\)$", "", r["cls"])
            e = {"rank": r["rank"], "person": None, "sail": r["sail"], "name": r["name"], "nationality": r["nat"], "division": div}
            if g: e["gender"] = g
            e["points"] = [None if not c.isdigit() else p[i] for i, c in enumerate(r["cells"])]
            e["race_remarks"] = {races[i]: c for i, c in enumerate(r["cells"]) if not c.isdigit()}
            e["places_published"] = r["cells"]
            e["total"] = None
            e["net"] = r["pts"]
            entries.append(e)
        ranks = [e["rank"] for e in entries]
        assert ranks == sorted(ranks) and ranks[0] == 1, ranks
        nets = [e["net"] for e in entries]
        assert nets == sorted(nets), fl
        n = len(rs)
        shared = {i + 1: sorted(set(range(1, max(int(r["cells"][i]) for r in rs if r["cells"][i].isdigit()) + 1)) - {int(r["cells"][i]) for r in rs if r["cells"][i].isdigit()})
                  for i in range(nr) if any(r["cells"][i].isdigit() for r in rs)}
        chk = [f"{n} riders", "plaatsen oplopend vanaf 1 (gedeelde plaatsen toegestaan)", "rangschikking oplopend op netto",
               f"netto herrekend met plaats binnen de vloot, DNC = {n + 1} (aantal inschrijvingen + 1) en een andere code = aantal starters van de vloot in die race + 1"
               + (f", {info['discards']} slechtste score(s) weggelaten" if info["discards"] else "") + (": gelijk bij alle riders" if not bad else f": AFWIJKING bij {bad}"),
               "geen dubbele namen" if len({e["name"].lower() for e in entries}) == n else "DUBBELE NAMEN"]
        fmt = {"type": "fleet_racing", "races": races, "discards": info["discards"], "races_to_count": nr - info["discards"], "discards_marked": False,
               "scoring_system": f"Sailwave, lage punten; zoals gepubliceerd: '{info['line']}'. Punten per race = plaats binnen de vloot; DNC = aantal inschrijvingen + 1 ({n + 1}), een andere code = aantal starters van de vloot in die race + 1 (afgeleid)",
               "code_points_published": False, "code_points": float(n + 1),
               "code_points_basis": "afgeleid uit de gepubliceerde totalen; de bron toont bij een code geen punten. Alleen voor de controle gebruikt.",
               "points_published": "per race alleen de plaats in de gezamenlijke start van alle vloten (in places_published); de punten in points zijn de plaatsen binnen de eigen vloot, afgeleid. Het gepubliceerde totaal (Pts) staat in net."}
        notes = [f"Gepubliceerd als '{titles[0]} - {titles[1]} - {titles[2]} - {fl} Fleet' (Sailwave, als pdf).",
                 "De racekolommen in de bron geven de plaats in de gezamenlijke start van alle vloten, niet de punten. De punten zijn de plaats binnen de eigen vloot; daarmee klopt het gepubliceerde totaal (Pts) bij elke rider. Overgenomen: in points de plaats binnen de vloot (afgeleid), in places_published de gepubliceerde plaats.",
                 "De kolom Class staat in division (Men, Master, Espoir, Women; Junior en Youth bij de jeugd); (M) en (W) staan in gender. Zeilnummers zonder landcode, zoals gepubliceerd."]
        gaps = {k: v for k, v in shared.items() if v}
        if fl == "Formula" and gaps:
            notes.append(" en ".join(f"in race {k} plaats {', '.join(map(str, v))}" for k, v in gaps.items()).capitalize() + ": die plaats hoort bij geen enkele Formula-rider; de riders daarachter "
                         "krijgen in die race een punt minder dan hun gepubliceerde plaats.")
        elif fl != "Formula":
            notes.append("Welke races van deze vloot samen met welke Formula-race zijn gestart, staat niet in de bron; de racenummers zijn die van deze vloot.")
        if info["discards"]: notes.append(f"{info['discards']} weglating; de bron geeft niet aan welke race is weggelaten (afgeleid: de slechtste score).")
        if any(e["net"] == entries[-1]["net"] and all(c == "DNC" for c in e["places_published"]) for e in entries):
            notes.append("Riders met alleen DNC staan in de bron op de laatste gedeelde plaats; ze tellen in het archief niet als deelnemer (zie counted).")
        out.append(doc(slug, f"nk-2003-0421-course-{fslug}", cls, f"{fl} Fleet", equip, entries, fmt, "pdf",
                       "pdfplumber: tekstregels van de Sailwave-pdf (Pos Fleet Class Sail Competitor Nat R1-R6 Pts)", chk, notes))
    return out


# ---------------------------------------------------------------- Grote Prijs van Aalsmeer 2026
GPA_CATS = {"Open Windsurf tot max 9.5m2": ("open-windsurf-max-9-5m2", "Open windsurf tot max 9,5 m²"),
            "Windsurfers LT/Kona One": ("windsurfer-lt-kona-one", "Windsurfer LT / Kona One"),
            "Korte baan : Rookies": ("rookies", "Rookies (korte baan)"), "Wing": (None, None)}
GPA_ROW = re.compile(r"^(\d+) (\d+) (.+?) (" + "|".join(re.escape(c) for c in GPA_CATS) + r") (\d+:\d\d:\d\d|DSQ|DNF|DNS|OCS)$")


def build_gpa_2026():
    slug = "gpa-2026"
    src = bron(slug)
    with pdfplumber.open(src) as pdf:
        lines = [ln for pg in pdf.pages for ln in (pg.extract_text() or "").splitlines()]
    blocks, cur, carry = [], None, ""
    for ln in lines:
        if ln.startswith("Place Bib Name"):
            if cur is None: cur = {"head": "overall", "rows": []}; blocks.append(cur)
            continue
        if ln.startswith("GPA 2026 - "):
            cur = {"head": ln[len("GPA 2026 - "):], "rows": []}; blocks.append(cur); continue
        m = GPA_ROW.match(ln)
        if m:
            name_pub = clean(f"{carry} {m[3]}") if carry else m[3]
            cur["rows"].append(dict(place=int(m[1]), bib=m[2], name_pub=name_pub, cat=m[4], time=m[5])); carry = ""; continue
        carry = ln.strip()                                         # a name that wraps over two lines: the first part stands on its own line
    assert blocks[0]["head"] == "overall" and not carry, (blocks[0]["head"], carry)
    overall = blocks[0]["rows"]
    assert [r["place"] for r in overall] == list(range(1, len(overall) + 1))
    over_by_bib = {r["bib"]: r for r in overall}
    out = []
    for b in blocks[1:]:
        cat = next(c for c in GPA_CATS if b["head"].startswith(c))
        cslug, label = GPA_CATS[cat]
        rows = b["rows"]
        assert all(r["cat"] == cat for r in rows) and [r["place"] for r in rows] == list(range(1, len(rows) + 1)), b["head"]
        if cslug is None: continue                                  # Wing: no windsurfing
        in_overall = all(r["bib"] in over_by_bib and over_by_bib[r["bib"]]["time"] == r["time"] and over_by_bib[r["bib"]]["name_pub"] == r["name_pub"] for r in rows)
        if cat != "Korte baan : Rookies": assert in_overall, cat
        entries = []
        for r in rows:
            m = re.match(r"^(.+?) \((Supported by .+)\)$", r["name_pub"])
            name = m[1] if m else r["name_pub"]
            ok = re.fullmatch(r"\d+:\d\d:\d\d", r["time"])
            e = {"rank": r["place"] if ok else None, "person": None, "sail": None, "bib": r["bib"], "name": name}
            if m: e["name_published"] = r["name_pub"]
            if not ok: e["rank_published"] = r["place"]
            if r["bib"] in over_by_bib and cat != "Korte baan : Rookies": e["overall_rank"] = over_by_bib[r["bib"]]["place"]
            e.update(total=None, net=None, laps=None, time=r["time"] if ok else None, remark=None if ok else r["time"])
            entries.append(e)
        times = [e["time"] for e in entries if e["time"]]
        n_ok = len(times)
        chk = [f"{len(entries)} riders", "plaatsen 1 tot en met " + str(len(entries)) + " zonder gaten", "tijden oplopend" if times == sorted(times, key=lambda t: [int(x) for x in t.split(':')]) else "AFWIJKING: tijden niet oplopend",
               "elke rider staat met dezelfde tijd en hetzelfde startnummer in de overall-lijst bovenaan de pdf" if cat != "Korte baan : Rookies" else "de Rookies staan niet in de overall-lijst (eigen korte baan)",
               "geen dubbele namen" if len({e["name"].lower() for e in entries}) == len(entries) else "DUBBELE NAMEN"]
        fmt = {"type": "long_distance", "ranking": "zoals gepubliceerd: per klasse, op tijd oplopend",
               "time_basis": "gepubliceerde tijd (Time). Waar die tijd vanaf loopt staat niet in de bron: de wedstrijd duurde volgens de wedstrijdregels 2u30 plus het rondje afmaken, de snelste tijd is 1:20:00. Geen aantal rondes in de bron.",
               "rank_basis": "gepubliceerd per klasse"}
        notes = [f"Gepubliceerd als 'GPA 2026 - {b['head']}' (uitslag-pdf van 4 oktober 2026 op hollandwindsurfing.nl)."]
        if cat != "Korte baan : Rookies": notes.append("Bovenaan de pdf staat een overall-lijst over de lange baan (alle klassen samen, met de Wing); de plaats daarin staat in overall_rank.")
        if any(e.get("remark") for e in entries): notes.append("DSQ staat in de bron met een plaats (" + ", ".join(f"{e['name']}: {e['rank_published']}" for e in entries if e.get("remark")) + "); in het archief zonder plaats, de gepubliceerde plaats in rank_published.")
        if any(e.get("name_published") for e in entries): notes.append("Achter een naam staat '(Supported by ...)': de naam van de begeleider is weggelaten uit name, de gepubliceerde tekst staat in name_published.")
        out.append(doc(slug, f"gpa-2026-long-distance-{cslug}", label, cat, None, entries, fmt, "pdf",
                       "pdfplumber: tekstregels van de pdf (Place Bib Name Category Time); een naam over twee regels samengevoegd", chk, notes))
    return out


# ---------------------------------------------------------------- IJspegel Trofee 2026, Ter Aar
PARTICLES = {"van", "der", "den", "de", "het", "ten", "ter", "te", "op", "in", "'t", "vd", "v"}


def title_name(n):
    """'Georges VAN WENSVEEN' -> 'Georges van Wensveen': words in capitals get normal spelling, particles in lower case."""
    out = []
    for i, w in enumerate(n.split()):
        if w.isupper() and len(w) > 1 or w.isupper() and w.isalpha():
            w = w.lower() if (i > 0 and w.lower() in PARTICLES) else "-".join(x.capitalize() for x in w.lower().split("-"))
        out.append(w)
    return " ".join(out)


def span_text(row, lo, hi):
    """Words of a row in columns lo..hi-1, in reading order (a cell that wraps over neighbouring columns)."""
    return " ".join(w["text"] for w in sorted((w for w in row["words"] if lo <= w["col"] < hi), key=lambda w: (w["line"], w["x0"])))


IJS_CLASSES = {"Division-II A (6,8m2)": ("division-ii-a", "Division II A (6,8 m²)", None), "Division-II C (9,5m2)": ("division-ii-c", "Division II C (9,5 m²)", None),
               "Raceboard (9,5m2)": ("raceboard", "Raceboard (9,5 m²)", "raceboard"), "Techno293": ("techno-293", "Techno 293", "techno"),
               "Windsurfer": ("windsurfer", "Windsurfer", None), "Foil": ("foil", "Foil", None)}


def build_ijspegel_2026():
    slug = "ijspegel-trofee-2026"
    out = []
    for i in range(2):
        src = bron(slug, i)
        d = P.tables_wrapped(src)
        for t in d["tables"]:
            h = t["header"]
            ci = next(k for k, x in enumerate(h) if x == "Class")
            si = next(k for k, x in enumerate(h) if x.startswith("Sail"))
            ei = next(k for k, x in enumerate(h) if k > si and x.split()[0] in ("Boat", "HelmName", "CrewName", "Rating"))
            pub = t["heading"][:-len(" Class")] if t["heading"].endswith(" Class") else {r["cells"]["Class"] for r in t["rows"]}.pop()
            cslug, cls, equip = IJS_CLASSES[pub]
            entries = []
            for r in t["rows"]:
                name_pub = span_text(r, 2, ci)
                club = span_text(r, si + 1, ei) or None
                sail_pub = span_text(r, si, si + 1)
                bib = re.fullmatch(r"(?i)bib(?: (\d+))?", sail_pub)
                e = {"rank": r["rank"], "person": None, "sail": None if bib else sail_pub, "name": title_name(name_pub)}
                if e["name"] != name_pub: e["name_published"] = name_pub
                if bib:
                    e["bib"] = bib[1]; e["sail_published"] = sail_pub
                if club: e["club"] = club
                e.update(points=r["points"], race_remarks=r["codes"], discarded=r["discarded"], total=r["total"], net=r["net"], rank_published=r["rank_published"])
                entries.append(e)
            chk, ok = SR.checks(entries, t)
            fmt = {"type": "fleet_racing", "races": t["races"], "discards": int(t["discards"]), "races_to_count": int(t["to_count"]),
                   "scoring_system": f"{t['scoring']} (Sailwave 2.29.0), zoals gepubliceerd: '{t['caption']}'", "code_points_published": True}
            titles = " - ".join(d["titles"])
            notes = [f"Gepubliceerd als '{titles} - {t['heading']}' (Sailwave 2.29.0, afgedrukt als pdf).",
                     "Namen staan in de bron met de achternaam in hoofdletters ('Lennart CNOSSEN'); in name in gewone schrijfwijze, de gepubliceerde naam in name_published. De vereniging staat in club."]
            if any(e.get("bib") or e.get("sail_published") for e in entries):
                notes.append("Waar in de kolom zeilnummer 'BIB nn' staat, is dat een startnummer (in bib); bij 'Bib' zonder nummer is er geen zeil- of startnummer.")
            cps = sorted({p for e in entries for p, rc in zip(e["points"], t["races"]) if rc in e["race_remarks"] and p is not None})
            if cps and cps != [float(len(entries) + 1)]:
                notes.append(f"Codes tellen in de bron {', '.join(f'{c:g}' for c in cps)} punten (bij {len(entries)} inschrijvingen); zo overgenomen, de totalen kloppen ermee.")
            if pub == "Foil": notes.append("De bron noemt alleen 'Foil' (uitslag 'IJspegeltroffee Foilers'), zonder te zeggen of het windfoils zijn.")
            if t["races"] != [f"R{k}" for k in range(1, len(t["races"]) + 1)]:
                notes.append(f"Deze klasse voer {len(t['races'])} races ({', '.join(t['races'])}); de racenummers zijn die van de hele wedstrijd.")
            out.append(doc(slug, f"ijspegel-trofee-2026-{cslug}", cls, f"{t['heading'] or pub}", equip, entries, fmt, "pdf",
                           P_METHOD_WRAPPED, chk, notes, i=i))
            if not ok: out[-1]["_report"] = True
    return out


P_METHOD_WRAPPED = ("pdfplumber: woordposities (tools/sailwave_pdftext.py, tables_wrapped; Sailwave-uitslag als pdf afgedrukt, cellen links uitgelijnd en over "
                    "meer regels): elk woord bij de kolom waarvan de kop erop of links ervan begint; een naam die over twee kolommen loopt in leesvolgorde samengevoegd")

# ---------------------------------------------------------------- Sneekweek 2022-2025 (ZW-Scoring web pages)
import import_dagen as D
SNEEK_CLASSES = [(r"(?i)Windsurfer LT (tot|<) ?85 ?kg lb$", "windsurfer-lt-tot-85-kg-lb", "Windsurfer LT tot 85 kg, lb", "LT"),
                 (r"(?i)Windsurfer LT (boven|vanaf|>) ?85 ?kg lb$", "windsurfer-lt-vanaf-85-kg-lb", "Windsurfer LT vanaf 85 kg, lb", "LT"),
                 (r"(?i)Windsurfer LT (tot|<) ?85 ?kg$", "windsurfer-lt-tot-85-kg", "Windsurfer LT tot 85 kg", "LT"),
                 (r"(?i)Windsurfer LT (boven|vanaf|>) ?85 ?kg$", "windsurfer-lt-vanaf-85-kg", "Windsurfer LT vanaf 85 kg", "LT"),
                 (r"(?i)Windsurfer LT tot ?80 ?kg$", "windsurfer-lt-tot-80-kg", "Windsurfer LT tot 80 kg", "LT"),
                 (r"(?i)Windsurfer LT - Dames$", "windsurfer-lt-dames", "Windsurfer LT dames", "LT"),
                 (r"(?i)Windfoil.*iQ ?FOiL|iQFOiL", "iqfoil", "iQFOiL", "foil")]
SNEEK_CELL = re.compile(r"^(\()?([^()]+?)(\))?$")


def read_sneek(path):
    from bs4 import BeautifulSoup
    s = BeautifulSoup(open(path, "rb").read().decode("utf-8", errors="replace"), "html.parser")
    title = s.title.get_text(strip=True)
    m = re.match(r"^Uitslag (.+?), Sneekweek (\d{4}) - Sneekweek$", title)
    if m: cls_pub = m[1]
    else:                                                              # older page layout: the class name in the intro sentence
        txt = s.get_text(" ", strip=True)
        cls_pub = re.search(r"Alle uitslagen van de klasse (.+?) voor de wedstrijd Sneekweek\.", txt)[1]
    upd = re.search(r"Bijgewerkt op: (\d\d)-(\d\d)-(\d{4}) (\d\d:\d\d)", s.get_text(" ", strip=True))
    rrs = re.search(r"(RRS \d{4}-\d{4} Appendix A - Lage punten)", s.get_text(" ", strip=True))
    rows = [[c.get_text(" ", strip=True) for c in tr.find_all(["td", "th"])] for tr in s.find("table").find_all("tr")]
    hdr, data = rows[0], [r for r in rows[1:] if r and r[0].strip()]
    assert hdr[:4] in (["Nr.", "Zeilnummer", "Naam", "Punten"], ["No", "Zeilno", "Naam", "Punten"]), hdr
    races = hdr[4:]
    assert races == [str(i) for i in range(1, len(races) + 1)], races
    return dict(title=title, cls_pub=cls_pub, updated=f"{upd[3]}-{upd[2]}-{upd[1]} {upd[4]}" if upd else None, rrs=rrs[1] if rrs else None, races=races, data=data)


def build_sneek(slug):
    ev = EVENTS[slug]
    out = []
    for i, (fname, url) in enumerate(ev["files"]):
        src = bron(slug, i)
        d = read_sneek(src)
        cls_re, cslug, cls, equip = next(c for c in SNEEK_CLASSES if re.search(c[0], d["cls_pub"]))
        cells = {k: [r[4 + j].strip() for r in d["data"]] for j, k in enumerate(d["races"])}
        dropped = [k for k in d["races"] if all(c == "-" for c in cells[k])]
        races = [k for k in d["races"] if k not in dropped]
        assert not any(c == "-" for k in races for c in cells[k]), f"{fname}: deels '-' in een race"
        entries, cities, rows = [], 0, {}
        for n, r in enumerate(d["data"], 1):
            name = r[2]
            if "," in name: name = name.split(",")[0].strip(); cities += 1
            e = {"rank": int(r[0]), "person": None, "sail": r[1] or None, "name": clean(name)}
            pts, rem, disc, zw = [], {}, [], {}
            for j, k in enumerate(races):
                c = r[4 + d["races"].index(k)]
                m = SNEEK_CELL.match(c)
                assert m and bool(m[1]) == bool(m[3]), (fname, c)
                v = m[2].strip()
                if m[1]: disc.append(j + 1)
                if re.fullmatch(r"\d+(\.\d+)?", v): pts.append(float(v)); zw[k] = v
                else: pts.append(None); rem[k] = v.upper(); zw[k] = v.lower()
            e.update(points=pts, race_remarks=rem, discarded=disc, total=None, net=float(r[3].replace(",", ".")))
            entries.append(e); rows[n] = {"cells": zw}
        discards = max(len(e["discarded"]) for e in entries)
        chk, rule, dev = D.dag_checks(entries, {"races": races, "rows": rows}, discards)
        fmt = {"type": "fleet_racing", "races": races, "discards": discards,
               "scoring_system": (f"{d['rrs']} (ZW-Scoring)" if d["rrs"] else "lage punten (ZW-Scoring)") + f"; codes volgens regel {rule[0]}: {rule[1]}",
               "code_points_published": False, "code_points_basis": "afgeleid: de regel die alle gepubliceerde netto-scores verklaart; de bron toont bij een code geen punten. Alleen voor de controle gebruikt."}
        notes = [f"Gepubliceerd als '{d['title']}'" + (f", bijgewerkt op {d['updated']}" if d["updated"] else "") + " (ZW-Scoring).",
                 "Codes staan in de bron zonder punten: in points staat null en de code in race_remarks. Weggelaten scores staan tussen haakjes."]
        if "/" in fname: notes.append("Teruggehaald uit Common Crawl (de pagina staat niet meer in deze vorm op sneekweek.nl).")
        if dropped: notes.append(f"Race {', '.join(dropped)} staat in de bron met '-' bij iedereen (niet gevaren) en is weggelaten.")
        if cities: notes.append("Achter sommige namen staat een woonplaats ('..., Zaandam'); die is niet overgenomen.")
        if cslug.endswith("-lb"): notes.append("Wat 'lb' betekent staat niet in de bron; het is een losse race naast de reguliere races van deze klasse in dezelfde Sneekweek.")
        if dev: notes.append("Afwijking in de bron, niet gecorrigeerd: " + ", ".join(f"{x['rider']} ({x['published']:g} gepubliceerd, {x['recomputed']:g} herrekend)" for x in dev) + ".")
        r_ = doc(slug, f"{slug}-{cslug}", cls, d["cls_pub"], equip, entries, fmt, "web",
                 "BeautifulSoup: de uitslagtabel van de pagina cel voor cel (ZW-Scoring); '(..)' = weggelaten", chk, notes,
                 gender="women" if cslug.endswith("dames") else None, i=i)
        if dev: r_["detail"]["deviations"] = dev; r_["_report"] = True
        out.append(r_)
    return out

BUILDERS = [("nk-course-2003-0421", build_2003), ("gpa-2026", build_gpa_2026), ("ijspegel-trofee-2026", build_ijspegel_2026)] + [(f"sneekweek-{y}", (lambda y=y: build_sneek(f"sneekweek-{y}"))) for y in (2022, 2023, 2024, 2025)]


def register_sources(dry, results):
    reg = A.load(); today = str(date.today()); moved = 0
    for slug, ev in EVENTS.items():
        for fname, url in ev["files"]:
            f, dest = in_inbox(fname), dest_of(slug, fname, url)
            if f.is_file():
                h = sha(f)
                if dry: print(f"(dry-run) {rel(f)} -> {rel(dest)}"); continue
                if dest.exists():
                    if sha(dest) != h: sys.exit(f"{rel(dest)} bestaat al met andere inhoud")
                else:
                    dest.parent.mkdir(parents=True, exist_ok=True); os.rename(f, dest); moved += 1; assert sha(dest) == h
                t = Path(str(f) + ".txt")
                if t.exists() and not Path(str(dest) + ".txt").exists(): os.rename(t, Path(str(dest) + ".txt"))
            elif dest.is_file(): h = sha(dest)
            else: continue
            if dry: continue
            it = next((i for i in reg["items"] if i.get("sha256") == h), None)
            if it is None:
                it = {"ref": rel(f), "received": RECEIVED}; reg["items"].append(it)
            it.update({"type": dest.suffix.lstrip(".") or "web", "status": "verwerkt", "updated": today, "scope": "nl", "channel": "los", "kind": "uitslag", "sha256": h,
                       "archived": rel(dest), "url": url, "notes": "bronnenonderzoek december 2026; verwerkt met tools/import_web_ronde2.py",
                       "outputs": sorted(f"{rel(ev_dir(slug))}/uitslagen/{r['id']}.json" for r in results if r["_slug"] == slug)})
    if not dry: A.save(reg)
    return moved


def event_doc(slug, rs):
    ev = EVENTS[slug]
    f = ev_dir(slug) / "event.json"
    old = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
    notes = ["Uitslag gevonden in het bronnenonderzoek van december 2026 (docs/bronnenonderzoek.md)."] + ev["notes"]
    return {**old, "event_slug": slug, "scope": "nl", "name": ev["name"], "series": ev["series"], "year": ev["year"], "stop_number": ev.get("stop_number"), "stops_known": None,
            "date": ev["date"], "date_end": ev["date_end"], "location": ev["location"], "discipline": ev["discipline"], "classes": [r["id"] for r in rs],
            "metadata_sources": ev["meta"], "notes": notes, "organizer": ev["organizer"], **({"short_name": ev["short_name"]} if ev.get("short_name") else {})}


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--dry-run", action="store_true"); a = ap.parse_args()
    import counting
    per_event, report = {}, []
    for slug, fn in BUILDERS:
        per_event[slug] = fn()
        for r in per_event[slug]: r["_slug"] = slug
    results = [r for rs in per_event.values() for r in rs]
    for r in results:
        for e in counting.uncounted(r): e["counted"] = False
        if r.pop("_report", False) or "AFWIJKING" in r["source"]["verified"] or "DUBBEL" in r["source"]["verified"]: report.append(f"LET OP {r['id']}: {r['source']['verified']}")
    moved = register_sources(a.dry_run, results)
    for r in results: del r["_slug"]
    counts, log, pend = L.link_people(results, a.dry_run)
    if not a.dry_run:
        for slug, rs in per_event.items():
            d = ev_dir(slug); (d / "uitslagen").mkdir(parents=True, exist_ok=True)
            for r in rs: (d / "uitslagen" / f"{r['id']}.json").write_text(json.dumps(r, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
            (d / "event.json").write_text(json.dumps(event_doc(slug, rs), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        counting.apply(quiet=True)
    pend_extra = K.extra_proposals(results, a.dry_run)
    print(json.dumps({"dry_run": a.dry_run, "uitslagen": {r["id"]: len(r["entries"]) for r in results}, "meldingen": report, "bronnen_verplaatst": moved,
                      "koppelen": counts, "open_voorstellen": len(pend) + len(pend_extra)}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
