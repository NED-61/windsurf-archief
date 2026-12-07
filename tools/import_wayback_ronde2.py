#!/usr/bin/env python3
"""Older results found in the source research of December 2026 (docs/bronnenonderzoek.md), batch 5. All sources are saved web pages
(Wayback Machine and Common Crawl):

- Grote Prijs van Aalsmeer 2000, 2001 and 2002 (wsca.nl), one result per class.
- 2 Uren van Alphen 2004, 2010, 2016, 2021, 2022, 2023, 2024 and 2026 (wedstrijdsurfen.nl, hollandwindsurfing.nl, watersportverbond.nl, wsvzegerplas.nl), one joint list per year (2023: one list per class).
- NK Course 2010, Grevelingendam, 1-2 May 2010 (wedstrijdsurfen.nl): fills the existing event nk-course-2010-0501.
- Lowland Funsporttour, 5-8 May 2005 (formulawindsurfing.org): races R3-R11 of nk-2005-course-formula-gold (data/seizoen_dagen.json).
- Slalom of 28 May 2006 at Grevelingen (wedstrijdsurfen.nl): added to the existing event lowlandcup-2006.

Repeatable: python3 tools/import_wayback_ronde2.py [--dry-run]
"""
import argparse, json, os, re, sys
from datetime import date
from pathlib import Path

from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import archive as A
import counting
import import_los as L
import import_keet as K
import import_dagen as D                     # before SRC below: this import sets L.SRC/K.SRC to its own name
import seizoen as S

SRC = "import_wayback_ronde2"
L.SRC = SRC
K.SRC = SRC
RECEIVED = RETRIEVED = "2026-12-05"
INBOX = ROOT / "inbox/los/bronnenonderzoek-2026-12-05"
rel, sha, clean, norm = L.rel, L.sha, L.clean, L.norm
WB = "wayback/"
ZP = "commoncrawl/nl_wsvzegerplas/wsvzegerplas.nl_"
NVW = "Nederlandse Vereniging van Wedstrijdsurfers (NVW)"

GPA = dict(series="Grote Prijs van Aalsmeer", discipline="long_distance", date_end=None, location="Westeinderplassen, Aalsmeer", organizer="Wind Surf Club Aalsmeer (WSCA)")
UVA = dict(series="2 Uren van Alphen", discipline="long_distance", date_end=None, location="Zegerplas, Alphen aan den Rijn", organizer="Windsurfvereniging Zegerplas")
UVA_NOTE = ("De 2 Uren van Alphen (ook: 2 uur van Alphen) is de jaarlijkse long distance van Windsurfvereniging Zegerplas: zoveel mogelijk ronden in twee uur, "
            "de ronde die binnen de twee uur is begonnen mag worden afgemaakt. Alle klassen starten samen en staan in één lijst.")

EVENTS = {
    "gpa-2000": dict(GPA, year=2000, name="Grote Prijs van Aalsmeer 2000", short_name="GPA 2000", date=None, files=[WB + "20010803120811_www.wsca.nl_80_uitslagen.htm"],
        notes=["De datum staat niet op de pagina. De GPA is volgens de club altijd op de eerste zondag van oktober; dat zou 1 oktober 2000 zijn. Niet bevestigd, daarom zonder datum."]),
    "gpa-2001": dict(GPA, year=2001, name="Grote Prijs van Aalsmeer 2001", short_name="GPA 2001", date="2001-10-07",
        files=[WB + "20020204113612_www.wsca.nl_80_pages_groteprijs2k1_uitslagen2001.htm"], notes=["Datum op de pagina: '7 october 2001'."]),
    "gpa-2002": dict(GPA, year=2002, name="Grote Prijs van Aalsmeer 2002", short_name="GPA 2002", date="2002-10-06",
        files=[WB + "20021212041430_www.wsca.nl_80_gpa2002_results_gpa2002.htm"], notes=["Datum op de pagina: 'zondag 6 oktober 2002'."]),
    "2-uren-van-alphen-2004": dict(UVA, year=2004, name="2 Uren van Alphen 2004", date="2004-04-30",
        files=[WB + "20040719133126_80_wedstrijdsurfen_wedstrijdsurfen_FE_index.php_ax_900_dx_310_ix_30_lx_31_px_100_tx_1_xx_1"],
        notes=[UVA_NOTE, "Datum: volgens het nieuwsbericht op wedstrijdsurfen.nl 'gevaren op Koninginnedag' (30 april)."]),
    "2-uren-van-alphen-2010": dict(UVA, year=2010, name="2 Uren van Alphen 2010", date="2010-05-23",
        files=[WB + "20100818144628_ollandwindsurfing.nl_80_uploads_results_html_7B1149D5BA-D430-4F4B-959B-EDF46DB87AEA_7D.htm"],
        notes=[UVA_NOTE, "31ste editie volgens de uitslag.", "Datum: in de uitslag staat alleen 'Laatste wijziging 14:58 23-5-10' (eerste pinksterdag). AANNAME: de wedstrijd was die dag."]),
    "2-uren-van-alphen-2016": dict(UVA, year=2016, name="2 Uren van Alphen 2016", date="2016-04-17", retrieved="2026-12-07", files=["hws-watersportverbond/20170302041545_zplas2uva2016fin2.htm"],
        notes=[UVA_NOTE, "37ste editie, 17 april 2016 (staat in de uitslag). Telde ook als derde wedstrijd van de Holland Windsurfing Serie 2016."]),
    "2-uren-van-alphen-2021": dict(UVA, year=2021, name="2 Uren van Alphen 2021", date="2021-06-27", files=[ZP + "uitslag-en-fotos-2-uur-van-alphen-2021_.html"],
        notes=[UVA_NOTE, "Datum in het verslag op wsvzegerplas.nl: zondag 27 juni 2021."]),
    "2-uren-van-alphen-2022": dict(UVA, year=2022, name="2 Uren van Alphen 2022", date="2022-05-15", files=[ZP + "clubwedstrijd-2-2022-2-uur-van-alphen-uitslag-en-fotos_.html"],
        notes=[UVA_NOTE, "42e editie, zondag 15 mei 2022 (verslag op wsvzegerplas.nl). Telde ook als tweede clubwedstrijd 2022 van de vereniging."]),
    "2-uren-van-alphen-2024": dict(UVA, year=2024, name="2 Uren van Alphen 2024", date="2024-04-21", files=[ZP + "2-uur-van-alphen-2024-uitslag-en-fotos_.html"],
        notes=[UVA_NOTE, "44e editie. Datum: de aankondiging op wsvzegerplas.nl heet '2 uur van Alphen - 21 april 2024'; de uitslag is van 22 april 2024."]),
    "2-uren-van-alphen-2023": dict(UVA, year=2023, name="2 Uren van Alphen 2023", date="2023-04-30", retrieved="2026-12-07", files=["wsvzegerplas.nl_2-uur-van-alphen-verslag-en-fotos_.html"],
        notes=[UVA_NOTE, "43e editie, 30 april 2023 (verslag op wsvzegerplas.nl). De uitslag is in deze editie per klasse gepubliceerd, zonder gezamenlijke lijst."]),
    "2-uren-van-alphen-2026": dict(UVA, year=2026, name="2 Uren van Alphen 2026", date="2026-05-17", retrieved="2026-12-07", files=["wsvzegerplas.nl_2-uur-van-alphen-2026_.html"],
        notes=[UVA_NOTE, "46e editie. Datum: het verslag op wsvzegerplas.nl is van zondag 17 mei 2026 en gaat over 'vandaag'."]),
    "nk-course-2010-0501": dict(existing=True, year=2010, name="NK Course 2010, Grevelingen", series="NK Course", discipline="course_race", date="2010-05-01", location="Grevelingen",
        files=[WB + "20100512082955_n.nl_80_wedstrijdsurfen07_wedstrijdsurfen_FE_index.php_dx_100_ax_900_ix_321_tx_1_px_1_xx_1"],
        notes=["Uitslag gevonden in het bronnenonderzoek van december 2026: 'Uitslagen NK Formula Grevelingendam 1-2 mei 2010, Overall na 6 races' op wedstrijdsurfen.nl (NVW), bewaard in de Wayback Machine. Daarmee is de datum bevestigd."]),
    "lowland-funsporttour-2005": dict(year=2005, name="Lowland Funsporttour 2005", series="NK Course", discipline="course_race", date="2005-05-05", date_end="2005-05-08",
        location="Grevelingen", organizer=NVW, private="originele pagina in local-only/ (niet in git): er staan geboortedatums op",
        files=[WB + "20060306145102_w.formulawindsurfing.org_80_filez_news_050509_Final_20results_20Lowland_20Funsporttour.htm"],
        notes=["Gepubliceerd als 'Lowland Funsporttour - 05-08 May '05 Netherlands, Grevelingen - Final results' (Sailwave 1.58, NVW), bij een nieuwsbericht van 9 mei 2005 op de site van de internationale Formula Windsurfing-klasse.",
               "De negen races zijn R3 t/m R11 van de stand van het NK Formula 2005 (nk-course-2005). Nagerekend: 493 van de 513 scores zijn gelijk; de andere 20 zijn later in de stand aangepast (toelichting in data/seizoen_dagen.json).",
               "Op de pagina staan geboortedatums. Die zijn niet overgenomen en de originele pagina staat daarom niet in git."]),
    "lowlandcup-2006": dict(existing=True, year=2006, name="Lowlandcup 2006", series="NK Course", discipline="slalom", date="2006-05-28", location="Grevelingen",
        files=[WB + "20060717214708_fen.nl_80_wedstrijdsurfen_wedstrijdsurfen_FE_index.php_dx_100_ax_900_ix_129_tx_1_px_1_xx_1",
               WB + "20060625234118_fen.nl_80_wedstrijdsurfen_wedstrijdsurfen_FE_index.php_dx_100_ax_900_ix_128_tx_1_px_1_xx_1"],
        notes=["Op zondag 28 mei 2006 is er ook een slalom gevaren (uitslag '2006 - Grevelingen - Slalom Eindstand' op wedstrijdsurfen.nl, gevonden in het bronnenonderzoek van december 2026). "
               "AANNAME: die hoorde bij het Lowlandcup-weekend; plaats, datum en een groot deel van de riders zijn hetzelfde, maar de slalompagina noemt de naam Lowlandcup niet."]),
}


# ---------------------------------------------------------------- files
def ev_dir(slug):
    return ROOT / "archive/nl" / str(EVENTS[slug]["year"]) / slug


def dest_of(slug, fname):
    name = Path(fname).name
    if not re.search(r"\.html?$", name): name += ".html"             # saved page of a php site: no extension
    base = ROOT / "local-only/nl" / str(EVENTS[slug]["year"]) / slug if EVENTS[slug].get("private") else ev_dir(slug)
    return base / "bronnen" / name


def bron(slug, i=0):
    d = dest_of(slug, EVENTS[slug]["files"][i])
    return d if d.exists() else INBOX / EVENTS[slug]["files"][i]


def url_of(slug, i=0):
    """The address stands on the first line of the .txt beside the saved page: the Wayback address, or 'commoncrawl <crawl> <address> None'."""
    first = Path(str(bron(slug, i)) + ".txt").read_text(encoding="utf-8").splitlines()[0]
    return next(w for w in first.split() if w.startswith("http"))


def origin(slug, i=0):
    first = Path(str(bron(slug, i)) + ".txt").read_text(encoding="utf-8").splitlines()[0]
    m = re.match(r"https://web\.archive\.org/web/(\d{4})(\d\d)(\d\d)\d+/(.+)$", first)
    if m: return f"Bron: bewaarde pagina in de Wayback Machine ({m[1]}-{m[2]}-{m[3]}), oorspronkelijk {m[4]}."
    if first.startswith("http"): return f"Bron: pagina op {first}, opgehaald op {EVENTS[slug].get('retrieved', RETRIEVED)}."
    return f"Bron: pagina op {url_of(slug, i)}, opgehaald uit Common Crawl ({first.split()[1]})."


def soup(slug, i=0):
    raw = bron(slug, i).read_bytes()
    try: html = raw.decode("utf-8")
    except UnicodeDecodeError: html = raw.decode("cp1252")
    return BeautifulSoup(html, "html.parser")


def rows_of(s):
    """All rows of the innermost tables, as cleaned cell texts."""
    for tr in s.find_all("tr"):
        if tr.find("table"): continue
        r = [clean(c.get_text(" ", strip=True)) for c in tr.find_all(["td", "th"])]
        if any(r): yield r


def doc(slug, rid, cls, cls_pub, equipment, entries, fmt, method, checks, notes, gender=None, i=0, **event):
    ev = EVENTS[slug]
    bad = [e["name"] for e in entries if re.search("[ÃÂ�]", e["name"])]
    assert not bad, (rid, bad)
    return {"schema_version": 1, "id": rid,
            "event": {"name": ev["name"], "scope": "nl", "series": ev["series"], "year": ev["year"], "stop_number": ev.get("stop_number"), "stops_known": None, "date": ev["date"],
                      "location": ev["location"], "discipline": ev["discipline"], "gender": gender, "class": cls, "class_label_published": cls_pub, "equipment": equipment, **event},
            "format": fmt,
            "source": {"name": Path(dest_of(slug, ev["files"][i])).name, "url": url_of(slug, i), "file": rel(dest_of(slug, ev["files"][i])), "type": "html", "retrieved": ev.get("retrieved", RETRIEVED),
                       "method": method, "metadata_sources": [], "verified": "; ".join(checks)},
            "coverage": "complete", "notes": [origin(slug, i)] + notes, "entries": entries, "detail": {}}


# ---------------------------------------------------------------- names
PART = {"van", "der", "den", "de", "ten", "ter", "te", "vd", "v"}
NAMES_2001 = {"johan vanderlippe": "Johan van der Lippe", "marco vanderlippe": "Marco van der Lippe", "marjan deron": "Marjan de Ron", "wim vanriel": "Wim van Riel",
              "robbertjan van velsen": "Robbertjan van Velsen", "T faber": "T Faber"}


def turn_name(n):
    """'Joeri Dijk van' -> 'Joeri van Dijk': the GPA 2000 list puts the particle at the end."""
    w = n.split(); k = len(w)
    while k > 2 and w[k - 1] in PART: k -= 1
    return n if k == len(w) else " ".join(w[:k - 1] + w[k:] + [w[k - 1]])


def cap_name(n):
    """'bob vander scheur' -> 'Bob van der Scheur': the GPA 2001 list is in lower case."""
    if n in NAMES_2001: return NAMES_2001[n]
    w = re.sub(r"\bvander\b", "van der", n).split()
    return " ".join(x if (i and x in PART) or not x.islower() else x.capitalize() for i, x in enumerate(w))


def named(pub, name):
    return {"name": name} if name == pub else {"name": name, "name_published": pub}


def dup_check(entries):
    names = [norm(e["name"]) for e in entries]
    dup = sorted({x for x in names if names.count(x) > 1})
    return "geen dubbele namen" if not dup else f"DUBBELE NAMEN: {dup}"


def place_check(entries):
    placed = [e["rank"] for e in entries if e["rank"]]
    return (f"plaatsen 1 tot en met {len(placed)} zonder gaten" if placed else "geen rider met een plaats") if placed == list(range(1, len(placed) + 1)) else f"AFWIJKING plaatsen: {placed}"


# ---------------------------------------------------------------- Grote Prijs van Aalsmeer 2000-2002
def bonus_points(place):
    """The old Olympic scoring system: 0, 3, 5.7, 8, 10, 11.7, then place + 6."""
    return [0.0, 3.0, 5.7, 8.0, 10.0, 11.7][place - 1] if place <= 6 else place + 6.0


GPA_FMT = {"type": "long_distance", "ranking": "zoals gepubliceerd: per klasse de volgorde van finishen in één race", "rank_basis": "gepubliceerd per klasse", "laps_published": False}
GPA_CODE = "DNF staat zonder plaats; de plaats die de bron ervoor geeft (gedeeld, na de laatste finisher) staat in rank_published. Wie DNF heeft is gestart en telt mee als deelnemer."


def gpa_entry(place, sail, pub, name, race, points, gender=None):
    e = {"rank": place if race.isdigit() else None, "person": None, "sail": sail, **named(pub, name), "total": points, "net": points, "laps": None, "time": None,
         "remark": None if race.isdigit() else race.upper()}
    if not race.isdigit(): e["rank_published"] = place
    else: assert int(race) == place, (pub, race, place)
    if gender: e["gender"] = gender
    return e


def gpa_points_check(entries):
    bad = [e["name"] for e in entries if e["rank"] and abs(bonus_points(e["rank"]) - e["net"]) > 0.01]
    codes = sorted({e["net"] for e in entries if not e["rank"]})
    return ["punten volgens het oude olympische systeem (0 - 3 - 5,7 - 8 - 10 - 11,7, daarna plaats + 6): " + ("gelijk" if not bad else f"AFWIJKING {bad}")] + \
           ([f"alle riders zonder finish hebben dezelfde score ({codes[0]:g})" if len(codes) == 1 else f"AFWIJKING: scores zonder finish {codes}"] if codes else [])


GPA00 = {"Aloha": ("aloha", "Aloha", "aloha", None), "Jeugd": ("jeugd", "Jeugd", None, None), "Dames Aloha/Jeugd": ("dames-aloha-jeugd", "Dames Aloha/Jeugd", None, "women"),
         "Master": ("master", "Master", None, None), "Mistral": ("mistral", "Mistral", "mistral", None), "RACE": ("race", "Race", None, None), "Formula": ("formula", "Formula", "formula", None)}


def build_gpa_2000():
    slug, per = "gpa-2000", {}
    for r in rows_of(soup(slug)):
        if len(r) < 8 or not r[0].isdigit(): continue
        place, sail, cls, group, pub, race, tot, net = r[:8]
        assert tot == net and cls in GPA00, r
        per.setdefault(cls, []).append(gpa_entry(int(place), sail, pub, turn_name(pub), race, float(tot), {"heren": "male", "dames": "female", "": None}[group.lower()]))
    assert {k: len(v) for k, v in per.items()} == {"Aloha": 6, "Jeugd": 1, "Dames Aloha/Jeugd": 5, "Master": 10, "Mistral": 8, "RACE": 12, "Formula": 26}
    out = []
    for cls, entries in per.items():
        cs, label, equip, gender = GPA00[cls]
        notes = [f"Gepubliceerd als 'Grote Prijs Aalsmeer 2000 Westeinder Plassen - results after 1 races', klasse '{cls}'.",
                 "In total en net de gepubliceerde punten (oude olympische puntentelling, winnaar 0)."]
        if any(e.get("name_published") for e in entries): notes.append("De bron zet het tussenvoegsel achteraan ('Joeri Dijk van'); in name staat de gewone volgorde, in name_published de tekst uit de bron.")
        if any(e["remark"] for e in entries): notes.append(GPA_CODE)
        if any(e["remark"] == "DNS" for e in entries): notes.append("DNS = niet gestart: telt niet mee als deelnemer.")
        out.append(doc(slug, f"gpa-2000-long-distance-{cs}", label, cls, equip, entries, dict(GPA_FMT), "BeautifulSoup: de tabel per klasse, cel voor cel",
                       [f"{len(entries)} riders", place_check(entries), *gpa_points_check(entries), dup_check(entries)], notes, gender=gender))
    return out


GPA01 = {"MISTRAL": ("mistral", "Mistral", "mistral"), "ALOHA": ("aloha", "Aloha", "aloha"), "FORMULA WINDSURFING": ("formula", "Formula", "formula"), "MASTERS": ("masters", "Masters", None)}


def build_gpa_2001():
    slug, per, cur = "gpa-2001", {}, None
    for r in rows_of(soup(slug)):
        m = re.match(r"^(.+?) - Official results after 1 races$", r[0])
        if m: cur = m[1]; continue
        if not r[0].isdigit(): continue
        place, sail, pub, race, tot, d1, d2 = r[:7]
        assert tot == d1 == d2, r
        per.setdefault(cur, []).append(gpa_entry(int(place), sail, pub, cap_name(pub), race, float(tot)))
    assert {k: len(v) for k, v in per.items()} == {"MISTRAL": 18, "ALOHA": 10, "FORMULA WINDSURFING": 35, "MASTERS": 10}, {k: len(v) for k, v in per.items()}
    out = []
    for cls, entries in per.items():
        cs, label, equip = GPA01[cls]
        notes = [f"Gepubliceerd als 'Grote prijs van Aalsmeer Westeinderplassen 2001 - 7 october 2001', '{cls} - Official results after 1 races'.",
                 "In total en net de gepubliceerde punten (oude olympische puntentelling, winnaar 0).",
                 "De bron schrijft namen in kleine letters en soms aan elkaar ('johan vanderlippe'); in name staat de gewone schrijfwijze met hoofdletters en losse tussenvoegsels, in name_published de tekst uit de bron. Tikfouten in de bron zijn niet verbeterd.",
                 "Zeilnummers die met HES of MAS beginnen zijn kennelijk nummers van de organisatie voor riders zonder eigen nummer."]
        if any(e["remark"] for e in entries): notes.append(GPA_CODE)
        out.append(doc(slug, f"gpa-2001-long-distance-{cs}", label, cls, equip, entries, dict(GPA_FMT), "BeautifulSoup: de tabel per klasse, cel voor cel",
                       [f"{len(entries)} riders", place_check(entries), *gpa_points_check(entries), dup_check(entries)], notes))
    return out


GPA02 = {("raceboard", "dames"): ("raceboard-dames", "Raceboard dames", "raceboard"), ("raceboard", "heren"): ("raceboard-heren", "Raceboard heren", "raceboard"),
         ("formula", "heren"): ("formula-heren", "Formula heren", "formula"), ("formula", "dames"): ("formula-dames", "Formula dames", "formula"),
         ("bic techno", "heren"): ("bic-techno-heren", "Bic Techno heren", "techno"), ("bic techno", "dames"): ("bic-techno-dames", "Bic Techno dames", "techno"),
         ("aloha", "heren"): ("aloha-heren", "Aloha heren", "aloha"), ("masters", "heren"): ("masters-heren", "Masters heren", None)}


def build_gpa_2002():
    slug, per, total = "gpa-2002", {}, 0
    for r in rows_of(soup(slug)):
        if len(r) < 5 or not re.fullmatch(r"\d+|dnf|dns", r[4], re.I): continue
        pub, sail, cls, sex, res = r[:5]; total += 1
        name = clean(re.sub(r"\bv/d/?(?= )", "v.d.", pub))
        e = {"rank": int(res) if res.isdigit() else None, "person": None, "sail": sail if re.search(r"\d", sail) else None, **named(pub, name), "total": None, "net": None,
             "laps": None, "time": None, "remark": None if res.isdigit() else res.upper(), "gender": {"heren": "male", "dames": "female"}[sex.lower()]}
        if "…" in pub: e["unlinked"] = "naam in de bron afgekapt"
        per.setdefault((cls.lower(), sex.lower()), []).append(e)
    assert total == 57 and set(per) == set(GPA02), (total, set(per) ^ set(GPA02))
    out = []
    for key, entries in per.items():
        cs, label, equip = GPA02[key]
        notes = [f"Gepubliceerd als 'Official results - WindSurf Club Aalsmeer - GPA 2002 - zondag 6 oktober 2002': één tabel met naam, zeilnummer, klasse, dames/heren en uitslag; hier klasse '{key[0]}', {key[1]}.",
                 "De bron geeft per rider alleen de plaats of dnf/dns; geen rondes, tijden of punten."]
        if any(e["remark"] == "DNF" for e in entries): notes.append("DNF staat zonder plaats. Wie DNF heeft is gestart en telt mee als deelnemer.")
        if any(e["remark"] == "DNS" for e in entries): notes.append("DNS = niet gestart: telt niet mee als deelnemer.")
        if any(e.get("unlinked") for e in entries): notes.append("Eén naam is in de bron afgekapt ('Menno Bar….', zeilnummer 3); die regel is niet aan een rider gekoppeld.")
        if any(e.get("name_published") for e in entries): notes.append("'v/d' in een naam staat in name als 'v.d.'; de tekst uit de bron staat in name_published.")
        out.append(doc(slug, f"gpa-2002-long-distance-{cs}", label, f"{key[0]} - {key[1]}", equip, entries, dict(GPA_FMT), "BeautifulSoup: de tabel, cel voor cel; gesplitst op klasse en dames/heren",
                       [f"{len(entries)} riders", place_check(entries), dup_check(entries)], notes, gender={"heren": "men", "dames": "women"}[key[1]]))
    return out


# ---------------------------------------------------------------- 2 Uren van Alphen
def uva(slug, lines, cls_pub, laps, method, notes, n_expected, cls=None):
    """lines: dicts with place (int or None), sail, pub, division, subdivision, club, laps, gender, remark."""
    entries, tandem = [], []
    for x in lines:
        e = {"rank": x["place"], "person": None, "sail": x.get("sail") or None, "name": x["pub"], "division": x["division"]}
        for k in ("subdivision", "club", "gender"):
            if x.get(k): e[k] = x[k]
        e.update(total=None, net=None, laps=x.get("laps"), time=None, remark=x.get("remark"))
        if "tandem" in (x["division"] or "").lower():
            e["unlinked"] = "tandem (twee personen op één plank)"; tandem.append(e["name"])
        entries.append(e)
    assert len(entries) == n_expected, (slug, len(entries))
    chk = [f"{len(entries)} inschrijvingen", place_check(entries)]
    if laps:
        ll = [e["laps"] for e in entries if e["rank"]]
        chk.append("rondes aflopend" if all(a >= b for a, b in zip(ll, ll[1:])) else "AFWIJKING: rondes niet aflopend")
    if tandem: notes = notes + [f"Een tandem ({', '.join(tandem)}) heeft een plaats in de lijst en telt mee in de volgorde. De twee personen delen één regel; die is niet aan een rider gekoppeld."]
    fmt = {"type": "long_distance", "ranking": "rondes aflopend, daarna volgorde van finishen (één lijst over alle klassen)" if laps else f"zoals gepubliceerd: één lijst {'per klasse' if cls else 'over alle klassen'}, zonder rondes of tijden",
           "rank_basis": "gepubliceerd", "laps_published": laps}
    return [doc(slug, f"{slug}-{cls[0] if cls else 'overall'}", cls[1] if cls else "Overall", cls_pub, None, entries, fmt, method, chk + [dup_check(entries)], notes)]


def build_uva_2004():
    slug = "2-uren-van-alphen-2004"
    lines = [dict(place=int(r[0]), sail=r[1], pub=r[3], division=r[4], subdivision=r[2], laps=int(r[5]), gender="female" if r[2] == "Dames" else "male" if r[2] == "Heren" else None)
             for r in rows_of(soup(slug)) if len(r) == 6 and r[0].isdigit() and r[5].isdigit()]
    return uva(slug, lines, "uitslag van de Twee uren van Alphen", True, "BeautifulSoup: de tabel in het nieuwsbericht (Pl, Zeilnr, Groep, Naam, Klasse, Ronden)",
               ["Gepubliceerd in het nieuwsbericht 'Dick Hoekstra wint twee uren van Alphen' op wedstrijdsurfen.nl (NVW; bron volgens het bericht: Zegerplas).",
                "De klasse (Open, Raceboard, Aloha) staat in division, de groep (Heren, Dames, Masters, Junior) in subdivision. Zeilnummers met Z zijn nummers van de vereniging."], 23)


def build_uva_2010():
    slug = "2-uren-van-alphen-2010"
    lines = []
    for r in rows_of(soup(slug)):
        if len(r) < 8 or not r[0].isdigit() or not r[7].isdigit(): continue
        place, sail, cls, pub, clubcls, club, dm, laps = r[:8]
        lines.append(dict(place=int(place), sail=sail, pub=pub, division=cls, subdivision=" / ".join(x for x in (dm, clubcls) if x) or None, club=club, laps=int(laps), gender="female" if dm.startswith("Dame") else None))
    return uva(slug, lines, "De 2 Uren van Alphen 2010 - uitslag 31ste editie", True, "BeautifulSoup: de Excel-tabel (Plaats, Zeil nr, Klasse, Naam, Club A/B/C, Vereniging, D/M, Ronden)",
               ["Gepubliceerd als 'De 2 Uren van Alphen 2010, Alphen aan den Rijn - Uitslag 31ste editie' op hollandwindsurfing.nl.",
                "De klasse staat in division; in subdivision de kolommen D/M (Master, Dame O, Dame T) en Club A/B/C (indeling van de clubcompetitie van WSV Zegerplas)."], 20)


def build_uva_2016():
    slug, lines = "2-uren-van-alphen-2016", []
    for r in rows_of(soup(slug)):
        if len(r) != 8 or not r[0].isdigit(): continue
        place, sail, pub, cls, _, dm, club, laps = r
        lines.append(dict(place=int(place), sail=sail, pub=re.sub(r"^([A-Z])\.(?=[A-Z])", r"\1. ", pub), division=cls, subdivision=dm or None, club=club, laps=int(laps), gender="female" if dm.startswith("Dame") else None))
    return uva(slug, lines, "De 2 Uren van Alphen, 17 april 2016 - uitslag 37ste editie met afgelegde ronden", True,
               "BeautifulSoup: de Sailwave-tabel (Plaats, Zeilnr, Naam, Klasse, Groep, Dame/Master, Vereniging, Ronden)",
               ["Gepubliceerd als 'De 2 Uren van Alphen, 17 april 2016 - Uitslag 37ste editie met afgelegde ronden' op watersportverbond.nl, bij de uitslagen van de Holland Windsurfing Serie 2016.",
                "De klasse staat in division, de kolom Dame/Master in subdivision. Zeilnummers met een letter (Z, A, L, T) zijn nummers van de vereniging."], 43)


def build_uva_2021():
    slug = "2-uren-van-alphen-2021"
    lines = [dict(place=int(r[0]), pub=r[2], division=r[1], club=r[3] if len(r) > 3 else None) for r in rows_of(soup(slug)) if len(r) in (3, 4) and r[0].isdigit()]
    return uva(slug, lines, "2 uur van Alphen 2021", False, "BeautifulSoup: de tabel in het bericht (Plaats, Klasse, Naam, Vereniging)",
               ["Gepubliceerd in het bericht 'Uitslag en foto's 2 uur van Alphen 2021' op wsvzegerplas.nl. De klasse staat in division.",
                "De bron geeft geen rondes per rider; volgens het verslag voeren de winnaars 7 ronden."], 26)


def build_uva_2022():
    slug = "2-uren-van-alphen-2022"
    lines = []
    for ln in soup(slug).get_text("\n", strip=True).splitlines():
        m = re.match(r"^(\d\d|DNS)\. (.+?) \((.+)\)$", clean(ln))
        if not m: continue
        cls, _, club = m[3].partition(" - ")
        if m[2] == "Tandem": cls, club = "Tandem", m[3]
        lines.append(dict(place=int(m[1]) if m[1].isdigit() else None, pub=m[2], division=cls[0].upper() + cls[1:], club=club, remark=None if m[1].isdigit() else m[1]))
    return uva(slug, lines, "2 uur van Alphen 2022 (42e editie)", False, "BeautifulSoup: de genummerde tekstregels in het bericht: 'plaats. naam (klasse - vereniging)'",
               ["Gepubliceerd in het bericht 'Clubwedstrijd 2 2022 (2 uur van Alphen) - uitslag en foto's' op wsvzegerplas.nl. De klasse staat in division.",
                "De bron geeft geen rondes of tijden, en bij de tandem geen namen. DNS = niet gestart: telt niet mee als deelnemer."], 27)


def build_uva_2023():
    slug, out = "2-uren-van-alphen-2023", []
    lines = [clean(x) for x in soup(slug).get_text("\n", strip=True).splitlines()]
    for pub, cid, cls, n in (("Uitslag open 9.5 m2", "open-9-5-m2", "Open 9.5 m2", 6), ("Uitslag open 7.8 m2", "open-7-8-m2", "Open 7.8 m2", 8), ("Uitslag windsurfer LT", "windsurfer-lt", "Windsurfer LT", 4)):
        i = lines.index(pub) + 1
        assert lines[i + n].startswith(("Uitslag ", "This article", "Deel", "#")), lines[i:i + n + 2]
        out += uva(slug, [dict(place=k, pub=name, division=cls) for k, name in enumerate(lines[i:i + n], 1)], pub, False, "BeautifulSoup: de namenlijst onder het kopje van de klasse, in de volgorde van de bron",
                   ["Gepubliceerd in het bericht '2 uur van Alphen - verslag en foto's' op wsvzegerplas.nl. Alleen namen op volgorde, zonder rondes, tijden of zeilnummers."], n, (cid, cls))
    return out


def build_uva_2026():
    slug = "2-uren-van-alphen-2026"
    lines = [dict(place=int(r[0]), pub=r[1], division=r[4], club=r[2] or None, laps=int(r[3])) for r in rows_of(soup(slug)) if len(r) == 5 and r[0].isdigit()]
    return uva(slug, lines, "2 uur van Alphen 2026 (46e editie)", True, "BeautifulSoup: de tabel in het bericht (#, Naam, Vereniging, Rondes, Klasse)",
               ["Gepubliceerd in het bericht '2 uur van Alphen 2026' op wsvzegerplas.nl. De klasse staat in division. De bron geeft geen zeilnummers."], 29)


def build_uva_2024():
    slug = "2-uren-van-alphen-2024"
    lines = [dict(place=int(r[0]), sail=r[1], pub=re.sub(r" zwanenburg$", " Zwanenburg", r[2]), division=r[5], club=r[3], laps=int(r[4])) for r in rows_of(soup(slug)) if len(r) == 6 and r[0].isdigit()]
    return uva(slug, lines, "2 uur van Alphen 2024 (44e editie)", True, "BeautifulSoup: de tabel in het bericht (Plaats, Zeilnummer, Naam, Vereniging, Ronden, Klasse)",
               ["Gepubliceerd in het bericht '2 uur van Alphen 2024 - uitslag en foto's' op wsvzegerplas.nl. De klasse staat in division.",
                "De laatste rider staat in de bron met een plaats en 0 ronden; zo overgenomen."], 7)


# ---------------------------------------------------------------- NK Course 2010, Grevelingendam
def race_cell(t):
    """'(5.0)', 'DNF', '(DNC)', 'RDG(13)' -> points, code, discarded."""
    m = re.fullmatch(r"([A-Z]{3})\((\d+(?:\.\d+)?)\)", t)
    if m: return float(m[2]), m[1], False
    disc = t.startswith("("); t = t.strip("()")
    return (None, t, disc) if re.fullmatch(r"[A-Z]{3}", t) else (float(t), None, disc)


def build_nk_2010():
    slug, races = "nk-course-2010-0501", [f"R{i}" for i in range(1, 7)]
    entries, bad = [], []
    for r in rows_of(soup(slug)):
        m = re.match(r"^(\d+)(st|nd|rd|th)$", r[0])
        if not m: continue
        assert len(r) == 15, r
        cells = [race_cell(c) for c in r[7:13]]
        e = {"rank": int(m[1]), "person": None, "sail": f"{r[3]} {r[2]}", "name": r[1], "nationality": r[3], "division": r[6], "subdivision": f"{r[4]} fleet",
             **({"gender": "female"} if r[6] == "women" else {}), "points": [c[0] for c in cells], "race_remarks": {rc: c[1] for rc, c in zip(races, cells) if c[1]},
             "discarded": [i for i, c in enumerate(cells, 1) if c[2]], "total": float(r[13]), "net": float(r[14])}
        entries.append(e)
    assert len(entries) == 35
    start = [sum(1 for e in entries if e["race_remarks"].get(rc) != "DNC") for rc in races]
    for e in entries:
        full = [p if p is not None else (36.0 if e["race_remarks"][rc] == "DNC" else start[i] + 1.0) for i, (rc, p) in enumerate(zip(races, e["points"]))]
        if len(e["discarded"]) != 1 or abs(sum(full) - e["total"]) > 0.01 or abs(sum(full) - full[e["discarded"][0] - 1] - e["net"]) > 0.01: bad.append(e["name"])
    nets = [e["net"] for e in entries]
    chk = ["35 riders", place_check(entries), "netto oplopend" if nets == sorted(nets) else "AFWIJKING: netto niet oplopend", "precies één weglating per rider",
           "totaal en netto herrekend (DNC = 36; DNF en BFD = aantal riders zonder DNC in die race + 1): " + ("gelijk bij alle riders" if not bad else f"AFWIJKING {bad}"), dup_check(entries)]
    fmt = {"type": "fleet_racing", "races": races, "discards": 1, "races_to_count": 5, "scoring_system": "Sailwave; lage punten, punten = plaats. Codetabel in de bron: BFD 35, DNC 36, DNF 'Varies'",
           "code_points_published": False, "code_points_basis": "BFD = 35 en DNC = 36 staan in de codetabel van de bron; DNF is afgeleid uit de gepubliceerde totalen: aantal riders zonder DNC in die race + 1 (32 in R1 en R2, 35 in R3-R6). Alleen voor de controle gebruikt."}
    return [doc(slug, "nk-2010-0501-course-formula", "Formula", "Uitslagen NK Formula Grevelingendam 1-2 mei 2010, Overall na 6 races", "formula", entries, fmt,
                "BeautifulSoup: de Sailwave-tabel in het nieuwsbericht, cel voor cel; '(x)' = weggelaten, letters = code", chk,
                ["Gepubliceerd als 'Uitslagen NK Formula Grevelingendam 1-2 mei 2010 - Overall na 6 races' op wedstrijdsurfen.nl (NVW, 3 mei 2010).",
                 "De kolom Subdivision (men, women, master, youth U20, junior U17) staat in division; de kolom Fleet (Gold/Silver) in subdivision. Er is één gezamenlijke rangschikking.",
                 "Bij een code toont de bron geen punten: in points staat dan null en de code in race_remarks."])]


# ---------------------------------------------------------------- Lowland Funsporttour 2005
def build_lowland_2005():
    slug, races = "lowland-funsporttour-2005", [f"R{i}" for i in range(1, 10)]
    entries, caption = [], None
    for r in rows_of(soup(slug)):
        if r[0].startswith("Final results"): caption = r[0]
        if len(r) < 15 or not r[0].isdigit(): continue
        rank, fleet, cls, sail, name = r[:5]
        assert fleet == "Formula", r
        cells = [race_cell(c) for c in r[5:14]]
        entries.append({"rank": int(rank), "person": None, "sail": sail, "name": name, "nationality": sail.split()[0], "division": cls, "points": [c[0] for c in cells],
                        "race_remarks": {rc: c[1] for rc, c in zip(races, cells) if c[1]}, "discarded": [], "total": None, "net": float(r[14])})      # r[15] = date of birth: not copied
    assert len(entries) == 57 and "Entries:57" in caption and "Discards:2" in caption, (len(entries), caption)
    n = len(entries)
    start = [sum(1 for e in entries if e["race_remarks"].get(rc) != "DNC") for rc in races]
    value = lambda e, i: e["points"][i] if e["points"][i] is not None else (n + 1 if e["race_remarks"][races[i]] == "DNC" else start[i] + 1)
    bad = []
    for e in entries:
        full = [value(e, i) for i in range(9)]
        s = sum(sorted(full)[:7])
        if abs(s - e["net"]) > 0.01: bad.append(f"{e['name']} {s:g} != {e['net']:g}")
        del e["discarded"]                                             # the source does not mark the discards
    ranks = [e["rank"] for e in entries]; nets = [e["net"] for e in entries]
    chk = ["57 riders (bron: Entries 57)", "plaatsen 1 tot en met 53, daarna vier riders gedeeld 54" if ranks == list(range(1, 54)) + [54] * 4 else f"AFWIJKING plaatsen: {ranks}",
           "netto oplopend" if nets == sorted(nets) else "AFWIJKING: netto niet oplopend",
           "netto herrekend (beste 7 van 9; DNC = 58, een andere code = aantal riders zonder DNC in die race + 1): " + ("gelijk" if not bad else f"AFWIJKING bij {len(bad)}: " + "; ".join(bad[:6])), dup_check(entries)]
    fmt = {"type": "fleet_racing", "races": races, "discards": 2, "races_to_count": 7, "discards_marked": False, "scoring_system": f"Sailwave 1.58, zoals gepubliceerd: '{caption}'; lage punten, punten = plaats",
           "code_points_published": False, "code_points_basis": "afgeleid uit de gepubliceerde netto-scores: DNC telt 58 punten (aantal inschrijvingen + 1), een andere code het aantal riders zonder DNC in die race + 1. Alleen voor de controle gebruikt."}
    return [doc(slug, "lowland-funsporttour-2005-course-formula", "Formula", "Lowland Funsporttour - Final results", "formula", entries, fmt,
                "BeautifulSoup: de Sailwave-tabel, cel voor cel; letters = code", chk,
                ["De bron geeft alleen het netto (kolom 'Nett'), geen totaal, en markeert niet welke twee races zijn weggelaten.",
                 "Bij een code toont de bron geen punten: in points staat dan null en de code in race_remarks. 'RDG(13)' is overgenomen als 13 punten met code RDG.",
                 "De kolom Class (male, youth) staat in division. De kolom 'birth' (geboortedatum) is niet overgenomen."])]


# ---------------------------------------------------------------- slalom Grevelingen, 28 May 2006
def build_slalom_2006():
    slug = "lowlandcup-2006"
    entries, bad = [], []
    for r in rows_of(soup(slug)):
        if r[0] == "BIC TECHNO": break
        if len(r) != 15 or not r[0].isdigit(): continue
        s1, s2, tot = int(r[4]), int(r[5]), int(r[14])
        if s1 + s2 != tot: bad.append(r[1])
        num = r[3] if re.fullmatch(r"\d+", r[3]) else None
        e = {"rank": int(r[0]), "person": None, "sail": f"{r[2]} {num}".strip() if num else None, "name": r[1] or f"Onbekend (zeilnummer {num})", "nationality": r[2] or None, "division": None,
             "points": [float(s1), float(s2)], "race_remarks": {}, "discarded": [], "total": float(tot), "net": float(tot)}
        if not num: e["sail_published"] = r[3]
        if not r[1]: e["unlinked"] = "geen naam in de bron"
        entries.append(e)
    assert len(entries) == 54, len(entries)
    second = {}                                                       # separate page with only the second series: its places must be column 'R2' of the final standing
    for r in rows_of(soup(slug, 1)):
        if len(r) == 12 and r[0].isdigit(): second.setdefault((r[2], r[3]), int(r[0]))
    diff = [f"{e['name']} {second[k]} tegen {e['points'][1]:g}" for e in entries if e["sail"] and (k := tuple(e["sail"].split())) in second and e["points"][1] != 55 and second[k] != e["points"][1]]
    same = sum(1 for e in entries if e["sail"] and (k := tuple(e["sail"].split())) in second and e["points"][1] == second[k])
    nets = [e["net"] for e in entries]
    chk = ["54 riders", place_check(entries), "totaal oplopend" if nets == sorted(nets) else "AFWIJKING: totaal niet oplopend",
           "totaal = serie 1 + serie 2: " + ("gelijk bij alle riders" if not bad else f"AFWIJKING {bad}"),
           f"serie 2 vergeleken met de aparte pagina van die serie: {same} riders gelijk" + (f", {len(diff)} verschil(len): {'; '.join(diff)}" if diff else ""), dup_check(entries)]
    fmt = {"type": "fleet_racing", "races": ["Serie 1", "Serie 2"], "discards": 0, "races_to_count": 2, "no_result_points": 55.0,
           "scoring_system": "punten = plaats in de serie; geen resultaat = 55 punten (54 riders + 1), zoals waargenomen; de bron geeft geen statuscodes"}
    return [doc(slug, "lowlandcup-2006-slalom-overall", "Slalom", "UITSLAG SLALOM 28-05-06 (Eindstand)", None, entries, fmt,
                "BeautifulSoup: de tabel in het bericht, cel voor cel", chk,
                ["Gepubliceerd als '2006 - Grevelingen - Slalom Eindstand' op wedstrijdsurfen.nl (NVW). De eindstand is de plaats in serie 1 plus de plaats in serie 2 (kolommen 'R 1' en 'R2').",
                 "Serie 2 bestond uit vijf heats met een aftrek; die punten per heat staan ook op de pagina maar zijn niet overgenomen. Van serie 1 zijn de heats niet gevonden.",
                 "Alex Haenel staat op de aparte pagina van serie 2 op plaats 20 met 27 punten na aftrek; in de eindstand is 27 bij hem opgeteld, kennelijk de punten in plaats van de plaats. Overgenomen zoals gepubliceerd.",
                 "55 punten = geen resultaat in die serie. Wie in beide series 55 heeft, telt niet mee als deelnemer.",
                 "Sommige riders staan in de bron alleen met een voornaam, en één alleen met een zeilnummer (550); die laatste is niet aan een rider gekoppeld.",
                 "Onder de slalom staat een lijstje Bic Techno met zes regels: alleen voornamen, en bij de laatste ontbreken naam en plaats. Dat is niet volledig en daarom niet opgenomen."], gender=None)]


BUILDERS = [("gpa-2000", build_gpa_2000), ("gpa-2001", build_gpa_2001), ("gpa-2002", build_gpa_2002), ("2-uren-van-alphen-2004", build_uva_2004), ("2-uren-van-alphen-2010", build_uva_2010),
            ("2-uren-van-alphen-2016", build_uva_2016), ("2-uren-van-alphen-2021", build_uva_2021), ("2-uren-van-alphen-2022", build_uva_2022), ("2-uren-van-alphen-2023", build_uva_2023),
            ("2-uren-van-alphen-2024", build_uva_2024), ("2-uren-van-alphen-2026", build_uva_2026), ("nk-course-2010-0501", build_nk_2010),
            ("lowland-funsporttour-2005", build_lowland_2005), ("lowlandcup-2006", build_slalom_2006)]
SEASON = {"lowland-funsporttour-2005-course-formula": ("nk-2005-course-formula-gold",
    "De uitslag van de Lowland Funsporttour (mei 2005) is later in de stand van het NK nog aangepast. Race 5: Marc de Jong heeft in de daguitslag RDG (13 punten), in de stand de 13e plaats, "
    "en de twee riders daarachter staan één plaats lager. Race 8: Alexander Verhage (DSQ) had kennelijk plaats 19; in de stand zijn de riders daarachter één plaats opgeschoven. "
    "Race 6: Pieter Bartlema heeft in de daguitslag DNC, in de stand plaats 44. Beide bronnen staan zoals gepubliceerd in het archief.")}


# ---------------------------------------------------------------- day <-> season, sources, event.json
def season_links(results):
    have, out = S.results_by_id(), []
    for r in results:
        if r["id"] not in SEASON: continue
        season = have[SEASON[r["id"]][0]]
        m = S.find_mapping(r, season, min_equal=0.9)
        assert m, f"geen koppeling gevonden voor {r['id']}"
        assert list(m[0].values()) == [f"R{i}" for i in range(3, 12)], m[0]
        n, eq, tot, diffs = S.compare(r, season, m[0])
        out.append({"stop": r["id"], "season": season["id"], "races": m[0], "riders": n, "cells_equal": eq, "cells": tot, **({"known_differences": diffs, "toelichting": SEASON[r["id"]][1]} if diffs else {})})
    return out


def register_sources(dry, results):
    reg = A.load(); today = str(date.today()); moved = 0
    for slug, ev in EVENTS.items():
        for fname in ev["files"]:
            f, dest = INBOX / fname, dest_of(slug, fname)
            if dry:
                print(f"(dry-run) {Path(fname).name[:70]} -> {rel(dest.parent)}" + (" (niet in git)" if ev.get("private") else "")); continue
            if f.is_file():
                h = sha(f)
                if dest.exists():
                    if sha(dest) != h: sys.exit(f"{rel(dest)} bestaat al met andere inhoud")
                else:
                    dest.parent.mkdir(parents=True, exist_ok=True); os.rename(f, dest); moved += 1; assert sha(dest) == h
                t = Path(str(f) + ".txt")
                if t.exists() and not Path(str(dest) + ".txt").exists(): os.rename(t, Path(str(dest) + ".txt"))
            h = sha(dest)
            it = next((i for i in reg["items"] if i.get("sha256") == h), None)
            if it is None:
                it = {"ref": rel(f), "received": RECEIVED}; reg["items"].append(it)
            it.update({"type": "html", "status": "verwerkt", "updated": today, "scope": "nl", "channel": "los", "kind": "uitslag", "sha256": h, "archived": rel(dest),
                       "url": url_of(slug, ev["files"].index(fname)), "notes": "bronnenonderzoek december 2026; verwerkt met tools/import_wayback_ronde2.py" + (f"; {ev['private']}" if ev.get("private") else ""),
                       "outputs": sorted(f"{rel(ev_dir(slug))}/uitslagen/{r['id']}.json" for r in results if r["_slug"] == slug)})
    if not dry: A.save(reg)
    return moved


def event_doc(slug, rs):
    ev = EVENTS[slug]
    f = ev_dir(slug) / "event.json"
    old = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
    mine = [r["id"] for r in rs]
    if ev.get("existing"):                                             # event of another importer: only add the result and the notes
        assert old, slug
        notes = [n.replace("Geen uitslag in het archief. Alleen een verslag van Adri Keet (", "Van Adri Keet alleen een verslag (") for n in old["notes"] if n not in ev["notes"]] + ev["notes"]
        return {**old, "classes": [c for c in old.get("classes", []) if c not in mine] + mine, "notes": notes}
    return {**old, "event_slug": slug, "scope": "nl", "name": ev["name"], "series": ev["series"], "year": ev["year"], "stop_number": ev.get("stop_number"), "stops_known": None,
            "date": ev["date"], "date_end": ev["date_end"], "location": ev["location"], "discipline": ev["discipline"], "classes": mine, "metadata_sources": [],
            "notes": ["Uitslag gevonden in het bronnenonderzoek van december 2026 (docs/bronnenonderzoek.md)."] + ev["notes"], "organizer": ev["organizer"],
            **({"short_name": ev["short_name"]} if ev.get("short_name") else {})}


def main():
    assert L.SRC == K.SRC == SRC, (L.SRC, K.SRC)                       # otherwise link_people manages the proposals of another importer
    ap = argparse.ArgumentParser(); ap.add_argument("--dry-run", action="store_true"); a = ap.parse_args()
    per_event = {slug: fn() for slug, fn in BUILDERS}
    results = [r for rs in per_event.values() for r in rs]
    report = []
    for slug, rs in per_event.items():
        for r in rs:
            r["_slug"] = slug
            for e in counting.uncounted(r): e["counted"] = False
            if re.search("AFWIJKING|DUBBEL|verschil", r["source"]["verified"]): report.append(f"LET OP {r['id']}: {r['source']['verified']}")
    links = season_links(results)
    moved = register_sources(a.dry_run, results)
    for r in results: del r["_slug"]
    counts, log, pend = L.link_people(results, a.dry_run)
    if not a.dry_run:
        for slug, rs in per_event.items():
            d = ev_dir(slug); (d / "uitslagen").mkdir(parents=True, exist_ok=True)
            for r in rs: (d / "uitslagen" / f"{r['id']}.json").write_text(json.dumps(r, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
            (d / "event.json").write_text(json.dumps(event_doc(slug, rs), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        old = [l for l in S.load_links() if l["stop"] not in {x["stop"] for x in links}]
        S.save_links(sorted(old + links, key=lambda l: (l["season"], list(l["races"].values())[0].zfill(4), l["stop"])), D.UITLEG)
        counting.apply(quiet=True)
    extra = K.extra_proposals(results, a.dry_run)
    print(json.dumps({"dry_run": a.dry_run, "uitslagen": {r["id"]: f"{len(r['entries'])} ({sum(1 for e in r['entries'] if e.get('counted') is False)} niet geteld)" for r in results},
                      "meldingen": report, "bronnen_verplaatst": moved, "koppeling_dag_seizoen": links, "koppelen": counts, "gekoppeld_op": log,
                      "voorstellen": [(x["people"], x.get("reason")) for x in pend + extra]}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
