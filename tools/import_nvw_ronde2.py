#!/usr/bin/env python3
"""Results of the NVW (Nederlandse Vereniging van Wedstrijdsurfers, wedstrijdsurfen.nl) 2015-2018 that are no longer on the
NVW site and were recovered from Common Crawl in the source research of December 2026 (docs/bronnenonderzoek.md):
NK Course and NK Slalom 2015, NK RS:X 2015, NK Techno 293 2015 (Dutch Youth Regatta), the NK Tour 2016 (slalom and
formula: season standings and the weekends), the OKK Course Race 2017 and NK Course 2018 (raceboard standing, the final
standings per class and the race days).

Most files are Sailwave pages printed to pdf (tools/sailwave_pdftext.py); RS:X and Techno 2015 are plain lists
(read here). Not imported, and why, is in SKIPPED (also in docs/bronnenonderzoek.md).
The originals are in inbox/los/bronnenonderzoek-2026-12-05/nvw-commoncrawl/ (each with a .txt that names the Common Crawl
crawl and the original address); they move to bronnen/ of the event.

Repeatable: python3 tools/import_nvw_ronde2.py [--dry-run]
"""
import argparse, glob, json, os, re, sys
from datetime import date
from pathlib import Path

import pdfplumber

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import archive as A
import import_los as L
import import_keet as K
import seizoen as S
import sailwave_pdftext as P
import import_sailwave_ronde2 as SR

SRC = "import_nvw_ronde2"
L.SRC = SRC
K.SRC = SRC
RECEIVED = RETRIEVED = "2026-12-06"
INBOX_DIR = "bronnenonderzoek-2026-12-05/nvw-commoncrawl"
INBOX = ROOT / "inbox/los" / INBOX_DIR
rel, sha, clean, norm = L.rel, L.sha, L.clean, L.norm

NVW_2016 = {"name": "NVW: Wedstrijden 2016 (verslag, november 2016)", "url": "https://www.wedstrijdsurfen.nl/wp-content/uploads/2016/11/2016-Verslag-wedstrijden-2016.pdf",
            "used_for": "NK slalom 2016 in Aalsmeer en Stavoren, NK Formula Windsurfing in Aalsmeer en Grevelingen; de laatste wedstrijd (Almere) ging niet door; 12 deelnemers Formula"}
NOR_2018 = {"name": "NVW: Notice of Race Open Dutch Class Championships 2018 Shortboard and Raceboard", "url": "https://www.wedstrijdsurfen.nl/wp-content/uploads/2018/02/NOR-ONK-Race-and-shortboard-FINAL.pdf",
            "used_for": "wedstrijddagen 6 mei Gooimeer (Almere Centraal), 3 juni en 2 september Westeinderplassen (Windsurfclub Aalsmeer), 30 september Medemblik (Bestevaer), 28 oktober Gooimeer"}
KAMP_2014 = {"name": "NVW: Kampioenen in 2014", "url": "https://www.wedstrijdsurfen.nl/wp-content/uploads/2018/05/Kampioenen-2014.pdf",
             "used_for": "het NK Techno wordt al jaren gevaren tijdens de Dutch Youth Regatta"}

EVENTS = {
    "nk-course-2015": dict(year=2015, name="NK Course 2015", series="NK Course", discipline="course_race", date=None, date_end=None, location=None, stop=None,
                           published="NK Tour 2015 - FINAL resuls NK courserace 2015", meta=[],
                           notes=["Data en locaties van de wedstrijddagen staan niet in de bron."]),
    "nk-slalom-2015": dict(year=2015, name="NK Slalom 2015", series="NK Slalom", discipline="slalom", date=None, date_end=None, location=None, stop=None,
                           published="NK Tour 2015 - Final results NK Slalom 2015", meta=[], notes=["Data en locaties van de wedstrijddagen staan niet in de bron."]),
    "nk-rsx-2015": dict(year=2015, name="NK RS:X 2015", series="NK RS:X", discipline="course_race", date=None, date_end=None, location=None, stop=None,
                        published="RS:X 8.5 - FINAL RESULTS", meta=[],
                        notes=["Door de NVW gepubliceerd als NK-RSX-FINAL-results-2015.pdf; alleen de RS:X 8.5 (jeugdzeil). Datum en locatie staan niet in de bron."]),
    "nk-techno-293-2015": dict(year=2015, name="NK Techno 293 2015", series="NK Techno 293", discipline="course_race", date="2015-05-14", date_end="2015-05-17", location="Workum", stop=None,
                               published="results Dutch Youth Regatta 2015 - Techno 293", meta=[KAMP_2014],
                               notes=["Door de NVW gepubliceerd als NK-Techno-FINAL-results-2015.pdf: de uitslag Techno 293 van de Dutch Youth Regatta 2015, waarin het NK Techno werd gevaren.",
                                      "Datum en plaats: kalender van de NVW ('NK BIC Techno', 14-17 mei 2015, Workum, tijdens de Dutch Youth Regatta). De uitslag op dutchyouthregatta.org is gelijk."]),
    "nk-slalom-2016": dict(year=2016, name="NK Slalom 2016", series="NK Slalom", discipline="slalom", date="2016-05-14", date_end="2016-08-21", location="Aalsmeer en Stavoren",
                           stop=None, published="NK Tour 2016 - Results are final as of 17:00 on 21-8-2016 - Overall", meta=[NVW_2016], season=True,
                           notes=["Eindstand over de twee weekenden: Aalsmeer (14 mei, races R1-R2) en Stavoren (20-21 augustus, R3-R6). Beide weekenden staan als eigen wedstrijd in het archief.",
                                  "Data: 14 mei en 21 augustus 2016 staan op de uitslagen; dat het eerste weekend in Aalsmeer was, volgt uit het verslag van de NVW (slalom in Aalsmeer en Stavoren)."]),
    "nk-slalom-2016-stop1": dict(year=2016, name="NK Slalom 2016 Aalsmeer", series="NK Slalom", discipline="slalom", date="2016-05-14", date_end=None, location="Aalsmeer",
                                 stop=1, published="NK Tour 2016 - Results as on 14-5-2016", meta=[NVW_2016],
                                 notes=["Eerste weekend van het NK Slalom 2016. Gepubliceerd als 'Tussenstand' na 14 mei: na dit weekend is de tussenstand gelijk aan de uitslag van het weekend.",
                                        "Daarnaast voer een silver fleet een eigen reeks van zes races (aparte uitslag 'Tussenstand Slalom Silverfleet')."]),
    "nk-slalom-2016-stop2": dict(year=2016, name="NK Slalom 2016 Stavoren", series="NK Slalom", discipline="slalom", date="2016-08-20", date_end="2016-08-21", location="Stavoren",
                                 stop=2, published="NK Tour 2016 - Weekendresult Slalom Stavoren", meta=[NVW_2016],
                                 notes=["Tweede en laatste weekend van het NK Slalom 2016 (uitslag van het weekend; de eindstand staat bij NK Slalom 2016). Datum: 'Results are final as of 17:00 on 21-8-2016'; dat het weekend op 20-21 augustus was is een AANNAME."]),
    "nk-course-2016": dict(year=2016, name="NK Course 2016", series="NK Course", discipline="course_race", date="2016-05-14", date_end="2016-06-19", location="Aalsmeer en Grevelingen",
                           stop=None, published="NK Tour 2016 - Results on 19-06-2016 - Formula Windsurfing Class", meta=[NVW_2016], season=True,
                           notes=["Stand na de Grevelingen (19 juni 2016) over races R8-R15: Aalsmeer (R8-R11) en Grevelingen (R12-R15). Volgens het verslag van de NVW ging de laatste wedstrijd (Almere) niet door; deze stand is daarom als eindstand opgenomen. AANNAME: een andere eindstand is niet gevonden.",
                                  "De racenummers R8-R15 zijn zoals gepubliceerd (één Sailwave-bestand voor alle klassen van de NK Tour; R1-R7 waren races van de Techno 293 in Aalsmeer)."]),
    "nk-course-2016-stop1": dict(year=2016, name="NK Course 2016 Aalsmeer", series="NK Course", discipline="course_race", date="2016-05-14", date_end="2016-05-15", location="Aalsmeer",
                                 stop=1, published="NK Tour 2016 - Results as on 15-5-2016", meta=[NVW_2016],
                                 notes=["Eerste weekend van de NK Tour 2016 voor de course-klassen. Gepubliceerd als 'Tussenstand' per klasse na 15 mei: na dit weekend gelijk aan de uitslag van het weekend.",
                                        "Locatie volgt uit het verslag van de NVW (Formula in Aalsmeer en Grevelingen) en de racenummering (R8-R11 sluit aan op de stand na de Grevelingen). AANNAME: de Techno 293 voer R1-R11 (ook op 14 mei)."]),
    "nk-course-2016-stop2": dict(year=2016, name="NK Course 2016 Grevelingen", series="NK Course", discipline="course_race", date="2016-06-18", date_end="2016-06-19", location="Grevelingen",
                                 stop=2, published="NK Tour 2016 - weekendresults on 19-06-2016 - Formula Windsurfing Class", meta=[NVW_2016],
                                 notes=["Weekenduitslag Formula Windsurfing op de Grevelingen (gepubliceerd 19 juni 2016; dat het weekend op 18-19 juni was is een AANNAME). De races heten hier R1-R4; in de stand na de Grevelingen zijn het R12-R15."]),
    "nk-course-2017": dict(year=2017, name="OKK Course Race 2017", series="NK Course", discipline="course_race", date=None, date_end="2017-10-22", location=None, stop=None,
                           published="OKK Course Race 2017 - Results are final as of 16:30 on October 22, 2017", meta=[],
                           notes=["Open Klassekampioenschap Course Race 2017 van de NVW (FOIL, Formula Windsurfing, Raceboard). De racenummers zijn die van het hele kampioenschap: FOIL voer R5-R8, Raceboard alle races behalve R4.",
                                  "Data en locaties van de wedstrijddagen staan niet in de bron; de uitslag werd definitief op 22 oktober 2017 (die dag was ook de ALV van de NVW bij Windsurfvereniging Almere Centraal)."]),
    "nk-course-2018": dict(existing=True, year=2018, meta=[NOR_2018], season=True,
                           notes=["Wedstrijddagen volgens de Notice of Race: 6 mei Gooimeer (Almere), 3 juni en 2 september Westeinderplassen (Aalsmeer), 30 september Medemblik, 28 oktober Gooimeer. De dagen waarvan een uitslag gevonden is staan als eigen wedstrijd in het archief (bronnenonderzoek december 2026)."]),
    "nk-course-2018-stop1": dict(year=2018, name="NK Course 2018 Almere", series="NK Course", discipline="course_race", date="2018-05-06", date_end=None, location="Almere (Gooimeer)",
                                 stop=1, published="Dutch Championships Course 2018 - Results are provisional as of 20:24 on May 6, 2018", meta=[NOR_2018],
                                 notes=["Eerste wedstrijddag van het NK Course 2018 (Windsurfvereniging Almere Centraal). Gepubliceerd als voorlopige uitslag ('provisional'); een definitieve daguitslag is niet gevonden.",
                                        "Alleen Raceboard voer (twee races); de Shortboard-tabel in dezelfde pdf heeft geen races (alle riders 0 punten) en is niet overgenomen."]),
    "nk-course-2018-stop2": dict(year=2018, name="NK Course 2018 Aalsmeer juni", series="NK Course", discipline="course_race", date="2018-06-03", date_end=None, location="Aalsmeer (Westeinderplassen)",
                                 stop=2, published="Dutch Championships Course 2018 - Results are provisional as of 17:17 on June 3, 2018 - Raceboard Class", meta=[NOR_2018],
                                 notes=["Tweede wedstrijddag van het NK Course 2018 (Windsurfclub Aalsmeer). Gepubliceerd als voorlopige uitslag ('provisional'). Alleen de Raceboard-uitslag is gevonden."]),
    "nk-course-2018-stop3": dict(year=2018, name="NK Course 2018 Aalsmeer september", series="NK Course", discipline="course_race", date="2018-09-02", date_end=None, location="Aalsmeer (Westeinderplassen)",
                                 stop=3, published="NEDERLANDSKAMPIOENSHAP WINDSURFEN 2018 - DAGKLASSEMENT 2 SEPTEMBER 2018", meta=[NOR_2018],
                                 notes=["Derde wedstrijddag van het NK Course 2018 (Windsurfclub Aalsmeer). Alleen het dagklassement Shortboard is overgenomen: het 'dagklassement' Raceboard van deze dag heeft als plaats en totaal de stand van het seizoen (zie docs/bronnenonderzoek.md)."]),
    "nk-course-2018-stop4": dict(year=2018, name="NK Course 2018 Medemblik", series="NK Course", discipline="course_race", date="2018-09-30", date_end=None, location="Medemblik",
                                 stop=4, published="NEDERLANDSKAMPIOENSHAP RACEBOARD EN SHORTBOARD 2018 - Uitslag Medemblik 30 sept 2018", meta=[NOR_2018],
                                 notes=["Vierde wedstrijddag van het NK Course 2018 (Watersportvereniging Bestevaer)."]),
}

# file -> parts: (event slug, result id, class, table heading (None = the only table / all), extra)
PARTS = [
    ("NK-Courserace-FINAL-results-2015.pdf", "nk-course-2015", "nk-2015-course-formula", "Formula Windsurfing", "Formula Windsurfing Class", {}),
    ("NK-Slalom-FINAL-results-2015.pdf", "nk-slalom-2015", "nk-2015-slalom-overall", "Overall", "Overall", {}),
    ("NK-RSX-FINAL-results-2015.pdf", "nk-rsx-2015", "nk-2015-rsx-rsx-8-5", "RS:X 8.5", "list", {"equipment": "rsx"}),
    ("NK-Techno-FINAL-results-2015.pdf", "nk-techno-293-2015", "nk-2015-techno-293", "Techno 293", "list", {"equipment": "techno"}),
    ("Resultaat-slalom-na-Stavoren.pdf", "nk-slalom-2016", "nk-2016-slalom-overall", "Overall", "Overall", {}),
    ("Tussenstand-Salom-14-mei-2016.pdf", "nk-slalom-2016-stop1", "nk-2016-stop1-slalom-overall", "Overall", "Overall", {}),
    ("Tussenstand-Salom-Silverrfleet-14-mei-2016.pdf", "nk-slalom-2016-stop1", "nk-2016-stop1-slalom-silver-fleet", "Silver fleet", "Overall",
     {"label": "Tussenstand Slalom Silverfleet 14 mei 2016 - Overall"}),
    ("weekendresultaat-Stavoren.pdf", "nk-slalom-2016-stop2", "nk-2016-stop2-slalom-overall", "Overall", "Weekendresult Slalom Stavoren", {}),
    ("Overall-na-Grevelingen.pdf", "nk-course-2016", "nk-2016-course-formula", "Formula Windsurfing", "Formula Windsurfing Class", {}),
    ("Tussenstand-Formual-Windsurfing-15-mei-2016.pdf", "nk-course-2016-stop1", "nk-2016-stop1-course-formula", "Formula Windsurfing", "Formula Windsurfing Class", {}),
    ("Tussenstand-Raceboard-15-mei-2016.pdf", "nk-course-2016-stop1", "nk-2016-stop1-course-raceboard", "Raceboard", "Raceboard Class", {}),
    ("Tussenstand-Techno-15-mei-2016.pdf", "nk-course-2016-stop1", "nk-2016-stop1-course-techno-293", "Techno 293", "TECHNO 293", {}),
    ("weekendresults-Greveingen.pdf", "nk-course-2016-stop2", "nk-2016-stop2-course-formula", "Formula Windsurfing", "Formula Windsurfing Class", {}),
    ("Final-results-KK-Race-2017.pdf", "nk-course-2017", "nk-2017-course-foil", "Foil", "FOIL Class", {}),
    ("Final-results-KK-Race-2017.pdf", "nk-course-2017", "nk-2017-course-formula", "Formula Windsurfing", "Formula Windsurfing Class", {}),
    ("Final-results-KK-Race-2017.pdf", "nk-course-2017", "nk-2017-course-raceboard", "Raceboard", "Raceboard Class", {}),
    ("Overall-Klassement-Raceboard.pdf", "nk-course-2018", "nk-2018-course-raceboard", "Raceboard", "Overall Klassement", {}),
    ("Einduitslag-Raceboard-2018.pdf", "nk-course-2018", "nk-2018-course-raceboard-men", "Raceboard Men", "Men Class", {"subranking_of": "nk-2018-course-raceboard"}),
    ("Einduitslag-Raceboard-2018.pdf", "nk-course-2018", "nk-2018-course-raceboard-youth", "Raceboard Youth (U20)", "Youth (U20) Class", {"subranking_of": "nk-2018-course-raceboard"}),
    ("Einduitslag-Shortoard-2018.pdf", "nk-course-2018", "nk-2018-course-shortboard-men", "Shortboard Men", "Men Class", {"subranking_of": "nk-2018-course-shortboard"}),
    ("Einduitslag-Shortoard-2018.pdf", "nk-course-2018", "nk-2018-course-shortboard-youth", "Shortboard Youth (U20)", "Youth (U20) Class", {"subranking_of": "nk-2018-course-shortboard"}),
    ("result-Almere-6-5-18.pdf", "nk-course-2018-stop1", "nk-2018-stop1-course-raceboard", "Raceboard", "Raceboard Class", {}),
    ("Uitslag-Raceboard-Aalsmeer-3-juni-2018.pdf", "nk-course-2018-stop2", "nk-2018-stop2-course-raceboard", "Raceboard", "Raceboard Class", {}),
    ("Dagklassement-Shortboard-2-september-2018.pdf", "nk-course-2018-stop3", "nk-2018-stop3-course-shortboard", "Shortboard", "Shortboard Fleet", {}),
    ("Uitslag-Medemblk-Raceboard.pdf", "nk-course-2018-stop4", "nk-2018-stop4-course-raceboard", "Raceboard", "Raceboard Fleet", {}),
    ("Uitslag-Medemblk-Shortboard.pdf", "nk-course-2018-stop4", "nk-2018-stop4-course-shortboard", "Shortboard", "Shortboard Fleet", {}),
]
INFO_SOURCES = {"2016-Verslag-wedstrijden-2016.pdf": "nk-slalom-2016", "NOR-ONK-Race-and-shortboard-FINAL.pdf": "nk-course-2018",
                "Kampioenen-2014.pdf": "nk-techno-293-2015"}

SKIPPED = {
    "Overall-Klassement-Shortboard.pdf": "al in het archief (nk-2018-course-shortboard, uit de bulklevering)",
    "ONK-raceboard-16-juni.pdf": "al in het archief (nk-2019-course-raceboard, tussenstand)",
    "ONK-shortboard-16-juni.pdf": "al in het archief (nk-2019-course-shortboard, tussenstand)",
    "Overall-results-NK-slalom-2017.pdf": "NK Slalom 2017 staat al in het archief (Windtulip)",
    "Results-dames-Slalom-2017.pdf": "NK Slalom 2017 staat al in het archief (Windtulip)",
    "Slalom-Men-Total-results-2018.pdf": "NK Slalom 2018 staat al in het archief",
    "Slalom-Women-Total-results-2018.pdf": "NK Slalom 2018 staat al in het archief",
    "Dagklassement-Raceboard-2-september-2018.pdf": "niet betrouwbaar: plaats, totaal en netto zijn die van de seizoensstand (bijv. Rick Roering 3-1-2-1 met totaal 18, Jan de Muyer 5-2-1-2 op plaats 11), de race-uitslagen van de dag staan er wel in",
    "WAVE-result-2015-final.pdf": "niet betrouwbaar: bij de mannen staan Colin Ansinh en Sander Van Baaren twee keer (plaats 3 en 5, 4 en 6), bij de vrouwen Josine Schmity en Jolien Berg (3 en 5, 4 en 6)",
    "NK-Speed-FINAL-result-2015.pdf": "de pdf heeft geen leesbare tekst (alleen de titel); de tabel is een plaatje",
    "Kampioenen-2013.pdf": "overzicht van kampioenen, geen uitslag",
    "Kampioenen-2014.pdf": "overzicht van kampioenen, geen uitslag (gebruikt als metadata)",
}


def ev_dir(slug):
    y = EVENTS[slug]["year"]
    return ROOT / "archive/nl" / str(y) / slug


def dest_of(name, slug):
    return ev_dir(slug) / "bronnen" / name


def bron(name, slug):
    d = dest_of(name, slug)
    return d if d.exists() else INBOX / name


def cc_of(path):
    t = Path(str(path) + ".txt")
    if t.exists():
        m = re.match(r"commoncrawl (\S+) (\S+)", t.read_text(encoding="utf-8", errors="ignore").splitlines()[0])
        if m: return m.group(2), m.group(1)
    return None, None


# ---------------------------------------------------------------- Sailwave tables -> entries
def col(cells, names):
    for h, v in cells.items():
        if h.lower().strip() in names: return v.strip()
    return ""


# naam met een onleesbaar teken in de tekstlaag van de pdf's van 2018 (zeilnummer NED 138, in andere uitslagen Jurgen van Laarhoven)
LEESFOUT = {"Jurgen van (cid:129)Laarhoven": "Jurgen van Laarhoven", "Jurgen vana a(cid:129) rhoven": "Jurgen van Laarhoven"}


def entries_sailwave(tab):
    hdr = [h.lower() for h in tab["header"]]
    style_2018 = "class" in hdr and "division" in hdr
    out = []
    for r in tab["rows"]:
        c = r["cells"]
        nat, sailno = col(c, ("nat",)), col(c, ("sailno",))
        name = clean(col(c, P.NAME_HEADS))
        name = LEESFOUT.get(name, name)
        e = {"rank": r["rank"], "person": None}
        if re.fullmatch(r"[A-Z]{3}", nat):
            e["sail"] = f"{nat} {sailno}" if sailno else None
        else:
            e["sail"] = " ".join(x for x in (nat, sailno) if x) or None        # 'R 87' (rookie), 'X 2', 'NB 20': as published, no country code
        e["name"] = SR.repair(name)
        if e["name"] != name: e["name_published"] = name
        if re.fullmatch(r"[A-Z]{3}", nat): e["nationality"] = nat
        if style_2018:
            div, sub = col(c, ("class",)), col(c, ("division",))
        else:
            div, sub = col(c, ("division", "divison")), col(c, ("subdivison", "subdivision", "subdiv", "sub div"))
        e["division"] = div or None
        if sub: e["subdivision"] = sub
        g = col(c, ("gender",)).lower()
        if g in ("male", "female"): e["gender"] = g
        board = col(c, ("board",))
        if board: e["equipment"] = board
        e["points"] = r["points"]
        e["race_remarks"] = r["codes"]
        e["discarded"] = r["discarded"]
        e["total"] = r["total"]
        e["net"] = r["net"]
        if r["rank_published"] and not re.fullmatch(r"\d+", r["rank_published"]): e["rank_published"] = r["rank_published"]
        out.append(e)
    return out


# ---------------------------------------------------------------- plain lists (RS:X and Techno 2015)
def parse_list(path):
    """'No Zeilno Naam Punten 1 2 ... n' with rows '1 NED 25 Sil Hoekstra 10 2 1 1 1 2 -3 1 2'; '-3' and '(dnf)' = discarded."""
    with pdfplumber.open(path) as pdf:
        lines = [l for p in pdf.pages for l in (p.extract_text() or "").splitlines() if l.strip()]
    head = next(i for i, l in enumerate(lines) if l.startswith("No Zeilno Naam"))
    races = [t for t in lines[head].split()[4:]]
    out = []
    for l in lines[head + 1:]:
        t = l.split()
        if not t or not t[0].isdigit() or len(t) < len(races) + 5: continue
        cells, net = t[-len(races):], t[-len(races) - 1]
        name = " ".join(t[3:-len(races) - 1])
        g = None
        m = re.match(r"^(.*), (Male|Female)$", name)
        if m: name, g = m.group(1), m.group(2).lower()
        e = {"rank": int(t[0]), "person": None, "sail": f"{t[1]} {t[2]}", "name": clean(name), "nationality": t[1], "division": None}
        if g: e["gender"] = g
        e["points"], e["race_remarks"], e["discarded"] = [], {}, []
        for i, x in enumerate(cells, 1):
            disc = x.startswith("-") or x.startswith("(")
            x = x.strip("()").lstrip("-")
            if x.isdigit(): e["points"].append(float(x))
            else: e["points"].append(None); e["race_remarks"][f"R{i}"] = x.upper()
            if disc: e["discarded"].append(i)
        e["total"] = None
        e["net"] = float(net)
        out.append(e)
    return lines[:head], [f"R{x}" for x in races], out


def list_checks(entries, discards):
    n = len(entries)
    ranks = [e["rank"] for e in entries]
    ok = ranks[0] == 1 and all(a <= b <= i + 2 for i, (a, b) in enumerate(zip(ranks, ranks[1:])))
    cp = n + 1
    bad, used = [], False
    for e in entries:
        used = used or any(p is None and i not in e["discarded"] for i, p in enumerate(e["points"], 1))
        pts = [cp if p is None else p for p in e["points"]]
        s = sum(p for i, p in enumerate(pts, 1) if i not in e["discarded"])
        if abs(s - e["net"]) > 0.05: bad.append(f"{e['name']} {s:g} != {e['net']:g}")
        if len(e["discarded"]) != discards: bad.append(f"{e['name']}: {len(e['discarded'])} weglatingen")
    chk = [f"{n} riders", "plaatsen oplopend vanaf 1 (gedeelde plaatsen toegestaan)" if ok else f"AFWIJKING plaatsen: {ranks}",
           "netto herrekend uit de racepunten zonder de weglatingen" + (f" (code = {cp} punten, aantal riders + 1)" if used else "") + ": " + ("gelijk" if not bad else "AFWIJKING: " + "; ".join(bad[:6]))]
    return chk, ok and not bad, used


# ---------------------------------------------------------------- archive overlap (as import_sailwave_ronde2, but per result id)
def archive_index(own_ids):
    res = []
    for f in glob.glob(str(ROOT / "archive/*/*/*/uitslagen/*.json")):
        d = json.loads(Path(f).read_text(encoding="utf-8"))
        if d.get("subranking_of") or d["id"] in own_ids: continue
        ids = {" ".join(norm(e["name"]).split()[:3]) for e in d["entries"] if e.get("name") and len(norm(e["name"]).split()) >= 2}
        res.append((d["event"].get("year"), d["id"], ids))
    return res


# ---------------------------------------------------------------- documents
def doc(slug, rid, cls, cls_pub, entries, fmt, src, method, chk, notes, extra):
    ev = EVENTS[slug] if not EVENTS[slug].get("existing") else existing_event(slug)
    url, crawl = cc_of(src)
    gender = "women" if re.search(r"women|dames", cls_pub, re.I) else None
    eq = extra.get("equipment") or next((v for k, v in (("techno", "techno"), ("formula", "formula"), ("raceboard", "raceboard"), ("rs:x", "rsx"), ("foil", "foil")) if k in cls.lower()), None)
    d = {"schema_version": 1, "id": rid,
         "event": {"name": ev["name"], "scope": "nl", "series": ev["series"], "year": ev["year"], "stop_number": ev.get("stop"), "stops_known": None,
                   "date": ev["date"], "location": ev["location"], "discipline": ev["discipline"], "gender": gender, "class": cls,
                   "class_label_published": cls_pub, "equipment": eq},
         "format": fmt,
         "source": {"name": src.name, "url": url, "file": rel(src), "type": "pdf", "retrieved": RETRIEVED, "method": method,
                    "metadata_sources": EVENTS[slug]["meta"], "verified": "; ".join(chk)},
         "coverage": "complete"}
    if extra.get("subranking_of"): d["subranking_of"] = extra["subranking_of"]
    d.update({"notes": notes + [f"Bron: pdf van de NVW-site ({url}), niet meer online; teruggehaald uit Common Crawl ({crawl}) in het bronnenonderzoek van december 2026."],
              "entries": entries, "detail": {}})
    return d


_EXIST = {}


def existing_event(slug):
    if slug not in _EXIST:
        _EXIST[slug] = json.loads((ev_dir(slug) / "event.json").read_text(encoding="utf-8"))
    e = _EXIST[slug]
    return {"name": e["name"], "series": e["series"], "year": e["year"], "stop": e.get("stop_number"), "date": e.get("date"), "location": e.get("location"),
            "discipline": e["discipline"]}


SW_METHOD = ("pdfplumber: woordposities (tools/sailwave_pdftext.py; Sailwave-uitslag als pdf afgedrukt); elk woord bij de kolom met het dichtstbijzijnde kopmidden; "
             "racekolommen die voor de hele klasse leeg zijn, zijn niet gevaren door die klasse")


def build_part(file, slug, rid, cls, heading, extra, arch, report, cache):
    src = bron(file, slug)
    if heading == "list":
        titles, races, entries = parse_list(src)
        m = re.search(r"(\d+) aftrekwedstrijd|(\d+) discards", " ".join(titles))
        disc = int(m.group(1) or m.group(2)) if m else None
        chk, ok, used = list_checks(entries, disc)
        cp = len(entries) + 1
        fmt = {"type": "fleet_racing", "races": races, "discards": disc, "races_to_count": len(races) - disc,
               "scoring_system": f"lage punten; zoals gepubliceerd: '{titles[-1]}'" + (f"; een code (dns) telt {cp} punten (aantal riders + 1), afgeleid uit de punten" if used else "")}
        notes = [f"Gepubliceerd als '{' - '.join(titles)}'.",
                 "Racekolommen heten in de bron 1, 2, 3, ...; hier R1, R2, R3, .... Weggelaten scores staan in de bron met een minteken of tussen haakjes; codes zonder punten staan als null in points en de code in race_remarks.",
                 "Alleen het netto totaal ('Punten'/'TOT') is gepubliceerd; total is daarom leeg."]
        method = "pdfplumber: tekstregels (lijst 'No Zeilno Naam Punten 1 2 ...'), van rechts naar links gelezen"
        cls_pub = titles[0]
    else:
        if file not in cache: cache[file] = P.tables(src)
        d = cache[file]
        tabs = [t for t in d["tables"] if t["heading"] == heading]
        assert len(tabs) == 1, (file, heading, [t["heading"] for t in d["tables"]])
        t = tabs[0]
        entries = entries_sailwave(t)
        chk, ok = SR.checks(entries, t)
        fmt = {"type": "fleet_racing", "races": t["races"]}
        if t["discards"]: fmt["discards"] = int(t["discards"])
        if t["to_count"]: fmt["races_to_count"] = int(t["to_count"])
        if EVENTS[slug].get("season"): fmt["season_standings"] = True
        fmt["scoring_system"] = f"{t['scoring']} (Sailwave), zoals gepubliceerd: '{t['caption']}'"
        heads = {x["heading"] for x in d["tables"]}
        titles = [x for x in d["titles"] if x not in heads][:3]
        label = extra.get("label") or " - ".join(titles + [t["heading"]])
        notes = [f"Gepubliceerd als '{label}' (Sailwave, afgedrukt als pdf).",
                 "Weggelaten scores staan in de bron tussen haakjes" + (" of met een minteken" if t.get("minus_discards") else "") + "; een code zonder punten staat als null in points en de code in race_remarks."]
        if [h for h in t["header"] if re.fullmatch(r"R\d+", h)] != t["races"]:
            notes.append(f"De pdf heeft racekolommen {', '.join(h for h in t['header'] if re.fullmatch(r'R[0-9]+', h))}; deze klasse voer alleen {', '.join(t['races'])} (de andere kolommen zijn leeg).")
        odd = [e for e in entries if e["sail"] and not e.get("nationality")]
        if odd:
            notes.append(f"Bij {len(odd)} rider(s) staat in de kolom Nat geen landcode; het zeilnummer staat zoals gepubliceerd in sail, zonder nationality: "
                         + ", ".join(f"'{e['sail']}'" for e in odd) + (" ('R' in de kolom Nat bij de rookies)." if any(e["sail"].startswith("R ") for e in odd) else "."))
        if t["loose_lines"] and set(t["loose_lines"]) - {x["heading"] for x in d["tables"]}:
            notes.append("Losse tekst onder de tabel: " + " | ".join(x for x in t["loose_lines"] if x not in {y["heading"] for y in d["tables"]})[:300])
        method = SW_METHOD
        cls_pub = label
    if extra.get("subranking_of"):
        chk = [x for x in chk]
    else:
        dup = SR.in_archive(entries, EVENTS[slug]["year"], arch)
        if dup and not (ev_dir(slug) / "uitslagen" / f"{rid}.json").exists():      # bij opnieuw draaien blijft een eerder overgenomen uitslag staan
            report.append(f"OVERGESLAGEN (al in archief als {dup}): {rid}"); return None
    if not ok: report.append(f"LET OP {rid}: " + "; ".join(x for x in chk if "AFWIJKING" in x or "DUBBEL" in x))
    return doc(slug, rid, cls, cls_pub, entries, fmt, src, method, chk, notes, extra)


def subranking_notes(results, R):
    """Per class standing of NK Course 2018: same race points as the overall standing (only the riders of the class), or rescored?"""
    for r in results:
        p = r.get("subranking_of")
        if not p: continue
        par = R.get(p)
        if not par: continue
        by = {norm(e["name"]): e for e in par["entries"]}
        same = sum(1 for e in r["entries"] if norm(e["name"]) in by and by[norm(e["name"])]["points"] == e["points"])
        miss = [e["name"] for e in r["entries"] if norm(e["name"]) not in by]
        if same == len(r["entries"]):
            r["notes"].append(f"Klassement van alleen de {r['event']['class'].split(' ', 1)[1]}-riders uit {p}, met dezelfde racepunten; daarom een deelklassement (telt niet als extra start).")
        else:
            r["notes"].append(f"Klassement per klasse bij {p}: {same} van {len(r['entries'])} riders hebben dezelfde racepunten als in het totaalklassement; "
                              "de punten zijn binnen de klasse opnieuw geteld. Deelklassement (telt niet als extra start)." + (f" Niet in het totaalklassement: {', '.join(miss)}." if miss else ""))


# ---------------------------------------------------------------- day -> season links (tools/seizoen.py)
LINK_PAIRS = [("nk-2016-stop1-slalom-overall", "nk-2016-slalom-overall"), ("nk-2016-stop2-slalom-overall", "nk-2016-slalom-overall"),
              ("nk-2016-stop1-course-formula", "nk-2016-course-formula"), ("nk-2016-stop2-course-formula", "nk-2016-course-formula"),
              ("nk-2018-stop1-course-raceboard", "nk-2018-course-raceboard"), ("nk-2018-stop2-course-raceboard", "nk-2018-course-raceboard"),
              ("nk-2018-stop4-course-raceboard", "nk-2018-course-raceboard"),
              ("nk-2018-stop3-course-shortboard", "nk-2018-course-shortboard"), ("nk-2018-stop4-course-shortboard", "nk-2018-course-shortboard")]


def make_links(results):
    R = S.results_by_id(); R.update({r["id"]: r for r in results})
    links, report = [], []
    for a, b in LINK_PAIRS:
        if a not in R or b not in R: continue
        found = S.find_mapping(R[a], R[b], min_equal=0.9)
        if not found:
            report.append(f"geen koppeling {a} -> {b}"); continue
        mp, n, eq, tot = found
        _, _, _, diffs = S.compare(R[a], R[b], mp)
        if diffs:
            report.append(f"koppeling {a} -> {b} races {S.race_span(mp)}: {len(diffs)} verschil(len), niet vastgelegd: {diffs[:4]}"); continue
        links.append({"stop": a, "season": b, "races": mp, "riders": n, "cells_equal": eq, "cells": tot})
        report.append(f"{a} = {b} races {S.race_span(mp)}: {eq}/{tot} cellen gelijk, {n} riders")
    return links, report


# ---------------------------------------------------------------- sources and writing
def register_sources(dry, used_parts):
    reg = A.load(); today = str(date.today()); moved = 0
    todo = {}
    for file, slug, rid in used_parts: todo.setdefault(file, (slug, []))[1].append(rid)
    for file, slug in INFO_SOURCES.items(): todo.setdefault(file, (slug, []))
    for file, (slug, rids) in todo.items():
        f, dest = INBOX / file, dest_of(file, slug)
        if f.is_file():
            h = sha(f)
            if dry: print(f"(dry-run) {rel(f)} -> {rel(dest.parent)}/"); continue
            if dest.exists():
                if sha(dest) != h: sys.exit(f"{rel(dest)} bestaat al met andere inhoud")
            else:
                dest.parent.mkdir(parents=True, exist_ok=True); os.rename(f, dest); moved += 1
                assert sha(dest) == h
            txt = Path(str(f) + ".txt")
            if txt.exists() and not Path(str(dest) + ".txt").exists(): os.rename(txt, Path(str(dest) + ".txt"))
        elif dest.is_file(): h = sha(dest)
        else: continue
        if dry: continue
        url, crawl = cc_of(dest)
        it = next((i for i in reg["items"] if i.get("sha256") == h), None)
        if it is None:
            it = {"ref": f"inbox/los/{INBOX_DIR}/{file}", "received": RECEIVED}; reg["items"].append(it)
        it.update({"type": "pdf", "status": "verwerkt", "updated": today, "scope": "nl", "channel": "los", "kind": "uitslag" if rids else "info",
                   "sha256": h, "archived": rel(dest), "url": url,
                   "notes": f"bronnenonderzoek december 2026: NVW-pdf teruggehaald uit Common Crawl ({crawl}); verwerkt met tools/import_nvw_ronde2.py" + ("" if rids else " (alleen als metadata gebruikt)")})
        if rids: it["outputs"] = sorted(f"{rel(ev_dir(slug))}/uitslagen/{r}.json" for r in rids)
    if not dry: A.save(reg)
    return moved


def event_doc(slug, rs):
    ev = EVENTS[slug]
    f = ev_dir(slug) / "event.json"
    old = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
    if ev.get("existing"):
        mine = [r["id"] for r in rs]
        notes = old.get("notes", []) + [n for n in ev["notes"] if n not in old.get("notes", [])]
        meta = old.get("metadata_sources", []) + [m for m in ev["meta"] if m not in old.get("metadata_sources", [])]
        return {**old, "classes": old.get("classes", []) + [x for x in mine if x not in old.get("classes", [])], "notes": notes, "metadata_sources": meta}
    notes = [f"Uitslag gevonden in het bronnenonderzoek van december 2026 (docs/bronnenonderzoek.md): pdf van de NVW-site, teruggehaald uit Common Crawl; gepubliceerd als '{ev['published']}'."] + ev["notes"]
    return {**old, "event_slug": slug, "scope": "nl", "name": ev["name"], "series": ev["series"], "year": ev["year"], "stop_number": ev.get("stop"),
            "stops_known": None, "date": ev["date"], "date_end": ev.get("date_end"), "location": ev["location"], "discipline": ev["discipline"],
            "classes": [r["id"] for r in rs], "metadata_sources": ev["meta"], "notes": notes, "organizer": "Nederlandse Vereniging van Wedstrijdsurfers (NVW)"}


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--dry-run", action="store_true"); a = ap.parse_args()
    arch = archive_index({p[2] for p in PARTS})
    report, per_event, used, cache = [], {}, [], {}
    for file, slug, rid, cls, heading, extra in PARTS:
        r = build_part(file, slug, rid, cls, heading, extra, arch, report, cache)
        if r:
            per_event.setdefault(slug, []).append(r); used.append((file, slug, rid))
    results = [r for rs in per_event.values() for r in rs]
    R = S.results_by_id(); R.update({r["id"]: r for r in results})
    subranking_notes(results, R)
    links, link_report = make_links(results)
    moved = register_sources(a.dry_run, used)
    counts, log, pend = L.link_people(results, a.dry_run)
    if not a.dry_run:
        for slug, rs in per_event.items():
            d = ev_dir(slug); (d / "uitslagen").mkdir(parents=True, exist_ok=True)
            for r in rs:
                file = next(p[0] for p in PARTS if p[2] == r["id"])
                r["source"]["file"] = rel(dest_of(file, slug))
                (d / "uitslagen" / f"{r['id']}.json").write_text(json.dumps(r, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
            (d / "event.json").write_text(json.dumps(event_doc(slug, rs), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        old = [l for l in S.load_links() if l["stop"] not in {x["stop"] for x in links}]
        S.save_links(sorted(old + links, key=lambda l: (l["season"], list(l["races"].values())[0].zfill(4), l["stop"])),
                     json.loads(S.LINKS.read_text(encoding="utf-8"))["uitleg"])
        import counting; counting.apply(quiet=True)
    pend_extra = K.extra_proposals(results, a.dry_run)
    print(json.dumps({"dry_run": a.dry_run, "wedstrijden": len(per_event), "uitslagen": len(results), "bronnen_verplaatst": moved,
                      "meldingen": report, "koppelingen_dag_seizoen": link_report, "namen_hersteld": SR.REPAIRED,
                      "per_uitslag": {r["id"]: len(r["entries"]) for r in results}, "koppelen": counts, "open_voorstellen": len(pend) + len(pend_extra)},
                     ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
