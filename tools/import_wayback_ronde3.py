#!/usr/bin/env python3
"""Older results found in the source research of December 2026 (docs/bronnenonderzoek.md), batch 5b. All sources are saved web pages and files
(Wayback Machine and Common Crawl):

- NK Course 2002 (two weekends), NK Course 2003 (7 June and Hargen), Almere Marathon 2003, Gooimeer Funcup 2002 and 2003 (funsporttour.nl).
- NK Course 2006: the published final standing (gold) replaces the interim standing of Adri Keet's file; silver fleet added. NK Slalom 2009: the women.
- Kampioenschap Zuid-Holland Windsurfing 2002 (knwv.nl), six days of the Holland Windsurfing Serie 2006 and the 2 Uur van Alphen 2006 (hollandwindsurfing.nl).
- The Real Trip 2002, 2004 and 2008 (north-windsurf.nl), The Mission 2004 (windsurfers.nl).
- Regiocups 2004, 2007, 2008 and 2009 (wedstrijdsurfen.nl, regiocup.nl).

Repeatable: python3 tools/import_wayback_ronde3.py [--dry-run]
"""
import argparse, json, os, re, sys
from datetime import date
from pathlib import Path

import pdfplumber
import xlrd
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import archive as A
import counting
import import_los as L
import import_keet as K
import import_dagen as D                     # D and W before SRC below: these imports set L.SRC/K.SRC to their own name
import import_web_ronde2 as W
import seizoen as S

SRC = "import_wayback_ronde3"
L.SRC = SRC
K.SRC = SRC
RECEIVED = RETRIEVED = "2026-12-05"
INBOX = ROOT / "inbox/los/bronnenonderzoek-2026-12-05"
rel, sha, clean, norm = L.rel, L.sha, L.clean, L.norm
WB, LK = "wayback/", "links/"
NVW = "Nederlandse Vereniging van Wedstrijdsurfers (NVW)"
FST = WB + "2003"
HWS_FILE = LK + "{}_hollandwindsurfing.nl_uploads_results_html_{}_{}"
WS = WB + "{}_wedstrijdsurfen_wedstrijdsurfen_FE_index.php_ax_900_dx_310_ix_{}_lx_31_px_100_tx_1_xx_1"

NK = dict(series="NK Course", discipline="course_race", organizer=NVW)
HWS = dict(series="Holland Windsurfing Serie", discipline="course_race", year=2006, date_end=None)
RT = dict(series="The Real Trip", discipline=None)
GFC = dict(series="Gooimeer Funcup", discipline="course_race", location="Gooimeer, Almere-Haven", organizer=None, date_end=None)
RC_LIST = {"name": "regiocup.nl: pagina Results (bewaard op 12 mei 2010)", "url": "https://web.archive.org/web/20100512185251/http://www.regiocup.nl:80/results.asp",
           "used_for": "titel, plaats en datum bij het uitslagbestand"}
KAL_2004 = {"name": "wedstrijdsurfen.nl: kalender 2004 (bewaard op 30 april 2004)", "used_for": "datum en plaats (planning)"}

EVENTS = {
    "nk-course-2002-0629": dict(NK, year=2002, name="NK Course 2002, Grevelingen", date="2002-06-29", date_end="2002-06-30", location="Grevelingen",
        files=[FST + "0329181240_www.funsporttour.nl_80_Uitslagen_20weekend_20klassement_20Grevelingen.htm"],
        notes=["Gepubliceerd als 'Open Nederlands Kampioenschap Courserace - Weekendklassement Grevelingen' op funsporttour.nl.",
               "Datum: op de uitslag staat geen datum. De planning op funsporttour.nl en de kalender van Adri Keet noemen allebei 29-30 juni 2002 voor Grevelingen.",
               "De Aloha- en de Longboard-vloot hebben dit weekend niet gevaren ('Sailed: 0')."]),
    "nk-course-2002-1012": dict(NK, year=2002, name="NK Course 2002, Almere", date="2002-10-12", date_end="2002-10-13", location="Almere",
        files=[FST + "0504021646_funsporttour.nl_80_Uitslag_20weekend_2012-13.htm"],
        notes=["Gepubliceerd als 'Open Nederlands Kampioenschap Courserace - Weekenduitslag 12-13 oktober 2002' op funsporttour.nl.",
               "Plaats: volgens de kalender van 2002 was de finale van het NK op 12-13 oktober in Almere; de uitslag zelf noemt geen plaats."]),
    "nk-course-2003-0607": dict(NK, year=2003, name="NK Course 2003, Almere (juni)", date="2003-06-07", date_end=None, location="Almere", files=[FST + "0828082436_www.funsporttour.nl_80_uitslag7juni.asp"],
        notes=["Gepubliceerd als 'Uitslag ONK 7 juni 2003' op funsporttour.nl; het overzicht daar noemt Almere. Er is één race gevaren. De wedstrijd in Grevelingen (29 mei - 1 juni 2003) had volgens hetzelfde overzicht geen resultaat."]),
    "nk-course-2003-0705": dict(NK, year=2003, name="NK Course 2003, Hargen aan Zee", date="2003-07-05", date_end="2003-07-06", location="Hargen aan Zee", files=[FST + "0828175649_www.funsporttour.nl_80_uitslaghargen.asp"],
        notes=["Uitslag op funsporttour.nl, in het overzicht 'Uitslag Hargen (5-6 juli)'.",
               "In de jeugdvloot stonden twee riders, allebei met DNF in alle races (Robby Herman en Bjorn vd Meer). Niemand telt daar mee als deelnemer; die vloot is niet als uitslag opgenomen."]),
    "almere-marathon-2003": dict(series="Almere Marathon", discipline="long_distance", year=2003, name="Almere Marathon 2003", date="2003-06-09", date_end=None, location="Almere", organizer=None,
        files=[FST + "0828083710_www.funsporttour.nl_80_uitslagmarathon.asp"],
        notes=["Uitslag op funsporttour.nl, in het overzicht 'Uitslag Almere Marathon (9 juni)'. Gevaren op tweede pinksterdag, na het NK Course van 7 juni in Almere. Er telden twee races."]),
    "gooimeer-funcup-2002": dict(GFC, year=2002, name="Gooimeer Funcup 2002", date=None, files=[FST + "0504022812_funsporttour.nl_80_Uitslagen_20GFC_202002_20Totaal.htm"],
        notes=["Gepubliceerd als 'GOOIMEER FUNCUP 2002' (totaalstand) op funsporttour.nl: 21 races, vijf weglatingen.",
               "Twee wedstrijddagen staan apart in het archief: 15 juni (R10-R14) en 22 juni 2002 (R15-R19). De data van de andere dagen staan niet in de bron.",
               "AANNAME: dit is de eindstand; de pagina is bewaard in mei 2003 en noemt geen datum."]),
    "gooimeer-funcup-2002-0615": dict(GFC, year=2002, name="Gooimeer Funcup, 15 juni 2002", date="2002-06-15", files=[FST + "0504022330_funsporttour.nl_80_Uitslagen_20GFC_20150602.htm"],
        notes=["Gepubliceerd als 'GOOIMEER FUNCUP 15 JUNI 2002' op funsporttour.nl."]),
    "gooimeer-funcup-2002-0622": dict(GFC, year=2002, name="Gooimeer Funcup, 22 juni 2002", date="2002-06-22", files=[FST + "0504023034_funsporttour.nl_80_Uitslagen_20GFC_20220602.htm"],
        notes=["Gepubliceerd als 'GOOIMEER FUNCUP 22 juni 2002' op funsporttour.nl."]),
    "gooimeer-funcup-2003-0621": dict(GFC, year=2003, name="Gooimeer Funcup, 21 juni 2003", date="2003-06-21",
        files=[FST + "0828082443_www.funsporttour.nl_80_uitslagfuncup210603.asp", FST + "0828082634_www.funsporttour.nl_80_uitslagfuncup210603jeugd.asp"],
        notes=["Gepubliceerd als 'Uitslag Gooimeer Funcup - 21 juni -' op funsporttour.nl, voor Formula (FW) en de jeugd."]),
    "zuid-holland-windsurfing-2002": dict(series="Kampioenschap Zuid-Holland Windsurfing", discipline="course_race", year=2002, name="Kampioenschap Zuid-Holland Windsurfing 2002", date=None, date_end=None,
        location=None, organizer=None, files=[WB + "20021016043104_knwv.nl_80_surfen_windsurfen_wedstrijdsurfen_uitslagen_uitgebreid.asp"],
        notes=["Gepubliceerd als 'Kampioenschap Z-H Windsurfing 2002 - Einduitslag Jaarklassement na 7 wedstrijden (8 sept 2002)' op knwv.nl.",
               "Jaarklassement over zeven wedstrijddagen van Zuid-Hollandse windsurfverenigingen. De losse dagen zijn niet gevonden. Dezelfde verenigingen varen later de Holland Windsurfing Serie."]),
    "nk-course-2006": dict(NK, existing=True, year=2006, name="NK Course 2006", date=None, date_end=None, location=None, files=[WB + "20070615122201_0_wedstrijdsurfen_wedstrijdsurfen_FE_index.php_ax_900_dx_310_ix_316_lx_31_px_100_tx_1_xx_1"],
        name_published="Einduitslag NK Formula 2006", retire=("TUSSENSTAND:", "Stand van het NK Formula 2006 over 21 races (bestand", "R1 t/m R9 zijn de negen races van de Lowlandcup 2006"),
        notes=["Einduitslag: gepubliceerd als 'Einduitslag NK Formula 2006' op wedstrijdsurfen.nl (NVW), met een gold fleet (49 inschrijvingen, 21 races) en een silver fleet (30 inschrijvingen, 7 races). Gevonden in het bronnenonderzoek van december 2026.",
               "Tot december 2026 stond hier als tussenstand het bestand 'NKtotaal2006' uit het archief van Adri Keet (1 september 2006). Dat is cel voor cel dezelfde stand, op één tikfout na (Richard Konstapel R4: 10, moet 18 zijn). Het bestand staat nog in bronnen/.",
               "R1 t/m R9 zijn de negen races van de Lowlandcup 2006 (Grevelingen, 25-28 mei; zie lowlandcup-2006). In R1-R4 staat hier soms een plaats één lager, omdat deze stand ook Erwin Manges meetelt, die niet in de gold-fleet-uitslag van de Lowlandcup staat. "
               "Waar en wanneer R10-R18 en R19-R21 zijn gevaren staat niet in de bron."]),
    "nk-slalom-2009": dict(series="NK Slalom", discipline="slalom", existing=True, year=2009, name="NK Slalom 2009", date=None, date_end=None, location=None, organizer=NVW,
        files=[WB + "20091021213039_n.nl_80_wedstrijdsurfen07_wedstrijdsurfen_FE_index.php_dx_100_ax_900_ix_318_tx_1_px_1_xx_1"],
        notes=["De uitslag van de dames ('Overall Results NK Slalom 2009 - WOMEN, na 5 eleminaties' [sic]) is gevonden in het bronnenonderzoek van december 2026."]),
    "the-real-trip-2002": dict(RT, year=2002, name="The Real Trip 2002", date=None, date_end=None, location=None, organizer="North Sails", files=[WB + "20031224042332_www.north-windsurf.nl_80_Results2002.htm"],
        notes=["Gepubliceerd als 'Uitslag Real Trip 2002' op north-windsurf.nl. Datum, plaats en discipline staan niet op de pagina."]),
    "the-real-trip-2004": dict(RT, year=2004, name="The Real Trip 2004", date="2004-09-18", date_end="2004-09-19", location="Makkum", organizer="North Sails", files=[WB + "20041013000921_www.north-windsurf.nl_80_realtripuitslag.htm"], meta=[KAL_2004],
        notes=["Gepubliceerd als 'Real Trip 2004 - Uitslagen' op north-windsurf.nl.", "Datum en plaats komen uit de wedstrijdkalender van 2004 op wedstrijdsurfen.nl (18-19 september, Makkum); ze staan niet op de uitslag."]),
    "the-real-trip-2008": dict({**RT, "discipline": "slalom"}, year=2008, name="The Real Trip 2008", date="2008-10-11", date_end="2008-10-12", location="Makkum", organizer="North Sails", files=[LK + "20081017052805_north-windsurf.nl_page.php_9"], participants_reported=104,
        meta=[{"name": "north-windsurf.nl: nieuws en info over The Real Trip 2008", "url": "https://web.archive.org/web/20090409225233/http://www.north-windsurf.nl:80/rt2008/news.php",
               "used_for": "datum (11 en 12 oktober 2008), 104 deelnemers, plaats en de wedstrijdvorm"}],
        notes=["Gepubliceerd als 'Uitslag Real Trip 2008' op north-windsurf.nl. Er zijn twee slalomheats en een long distance gevaren.",
               "Wedstrijdvorm volgens de organisatie: downwind slalom in vier klassen (junioren t/m 18, dames, heren, masters 35+) die in verschillende groepen door elkaar varen; de punten zijn per klasse, en de overall winnaar heeft de minste punten."]),
    "the-mission-2004": dict(series="The Mission", discipline="slalom", year=2004, name="The Mission 2004", date="2004-08-21", date_end="2004-08-22", location="Brouwersdam", organizer=None, files=[WB + "20040910132905_windsurfers.nl_80_Mission_20uitslag.htm"], meta=[KAL_2004],
        notes=["Eerste editie van The Mission. Uitslag op windsurfers.nl: per groep alleen de plaats, het startnummer en de naam.",
               "Datum en plaats komen uit de wedstrijdkalender van 2004 op wedstrijdsurfen.nl (21-22 augustus, Brouwersdam); ze staan niet op de uitslag."]),
    "2-uren-van-alphen-2006": dict(series="2 Uren van Alphen", discipline="long_distance", year=2006, name="2 Uren van Alphen 2006", date="2006-04-30", date_end=None, location="Zegerplas, Alphen aan den Rijn", organizer="Windsurfvereniging Zegerplas",
        files=[HWS_FILE.format("20070710140739", "118C52E7-AEB0-4334-A926-AE0E042F67D7", ".pdf")],
        meta=[{"name": "hollandwindsurfing.nl: pagina Results (bewaard op 30 juni 2007)", "url": "https://web.archive.org/web/20070630141013/http://www.hollandwindsurfing.nl:80/results.asp", "used_for": "datum (30 april 2006), 27ste editie"}],
        notes=["De 2 Uren van Alphen (ook: 2 uur van Alphen) is de jaarlijkse long distance van Windsurfvereniging Zegerplas: zoveel mogelijk ronden in twee uur, de ronde die binnen de twee uur is begonnen mag worden afgemaakt. Alle klassen starten samen en staan in één lijst.",
               "27ste editie, zondag 30 april 2006 (hollandwindsurfing.nl en wedstrijdsurfen.nl)."]),
    "regiocup-midden-2004": dict(series="Regiocup Midden", discipline="course_race", year=2004, name="Regiocup Midden 2004 (eindklassement)", date=None, date_end=None, location=None, organizer=None, files=[WB + "20050403223953_www.regiocup.nl_80_results.asp"],
        notes=["Gepubliceerd als 'Einduitslag Regiocup Midden 2004' op regiocup.nl (geplaatst 23 oktober 2004; als plaatsen staan Aalsmeer en Almere erbij).",
               "Op dezelfde pagina staan de Einduitslag Regiocup Zuid 2004 en een uitslag van de Regiocup Noord 2004; die staan als eigen wedstrijd in het archief."]),
    "regiocup-midden-2004-0403": dict(series="Regiocup Midden", discipline="course_race", year=2004, name="Regiocup Midden, 3 april 2004", date="2004-04-03", date_end=None, location="Almere", organizer=NVW,
        files=[WB + "20050404060011_www.wedstrijdsurfen.nl_80_wedstrijdsurfen_wedstrijdsurfen_FE_index.php_dx_310_ix_8"],
        notes=["Uitslag in het nieuwsbericht 'Adri Keet wint eerste Regiocup in Almere' op wedstrijdsurfen.nl, daar 'Tussenstand (03-04-04)' genoemd: de stand na de eerste wedstrijddag, dus de uitslag van die dag.",
               "In divisie B stonden vier riders, allemaal met DNF in alle races. Niemand telt daar mee als deelnemer; die divisie is niet als uitslag opgenomen."]),
    "regiocup-noord-2004-0418": dict(series="Regiocup Noord", discipline="slalom", year=2004, name="Regiocup Noord, 18 april 2004", date="2004-04-18", date_end=None, location="Tjeukemeer", organizer=NVW, files=[WS.format("20040717012358_80", 17)],
        notes=["Uitslag in het nieuwsbericht 'Pieter Eliens wint tweede regiocup!' op wedstrijdsurfen.nl: 'REGIO CUP NOORD NEDERLAND, Formula en Slalom, 18 April 2004'. Volgens het verslag was heat 1 een formula-race en waren heat 2 tot en met 8 slalom."]),
    "regiocup-noord-2004-tjeukemeer": dict(series="Regiocup Noord", discipline="course_race", year=2004, name="Regiocup Noord 2004, Tjeukemeer", date=None, date_end=None, location="Tjeukemeer", organizer=None, files=[], shared=("regiocup-midden-2004", 0),
        notes=["Gepubliceerd als 'Results Regiocup Noord' op regiocup.nl, met de datum 10-12-2004 en als plaats Tjeukermeer. De datums op die pagina zijn (ook bij de andere uitslagen) de dag van plaatsen, niet altijd de wedstrijddag; daarom zonder datum.",
               "In de kleine vloot FE (Formula Experience) kwamen twee van de vier riders aan; de andere twee hebben alleen DNF."]),
    "regiocup-zuid-2004-0418": dict(series="Regiocup Zuid", discipline="slalom", year=2004, name="Regiocup Zuid, 18 april 2004", date="2004-04-18", date_end=None, location="Veerse Meer", organizer="Windsurfvereniging ZuidWestZeven (ZW7)", files=[WS.format("20040717111624_80", 20)],
        notes=["Uitslag in het nieuwsbericht 'Stefan Gideonse wint eerste regiocup op 't Veerse Meer' op wedstrijdsurfen.nl (20 april 2004): acht slalomraces op 18 april."]),
    "regiocup-zuid-2004": dict(series="Regiocup Zuid", discipline="slalom", year=2004, name="Regiocup Zuid 2004 (eindklassement)", date=None, date_end=None, location="Veerse Meer", organizer="Windsurfvereniging ZuidWestZeven (ZW7)", files=[], shared=("regiocup-midden-2004", 0),
        notes=["Gepubliceerd als 'Einduitslag Regiocup Zuid 2004' op regiocup.nl (geplaatst 3 januari 2005): 24 races, 6 weglatingen. De bron geeft alleen de volgorde, geen punten."]),
    "regiocup-zuid-2007": dict(series="Regiocup Zuid", discipline=None, year=2007, name="Regiocup Zuid 2007, Kamperland", date=None, date_end=None, location="Kamperland", organizer="Windsurfvereniging ZuidWestZeven (ZW7)", files=[WB + "20100512185251_www.regiocup.nl_80_results.asp"],
        notes=["Gepubliceerd op regiocup.nl onder 'Regiocupzuid 13-5-2007, Kamperland, Tussen stand', met als kop boven de tabel 'Regiocup 2007 Dagklassement 3 April'. De twee datums spreken elkaar tegen (3 april 2007 was een dinsdag); daarom zonder datum.",
               "Eén wedstrijddag met vier races; de eindstand van 2007 is niet gevonden."]),
    "regiocup-midden-2008-0427": dict(series="Regiocup Midden", discipline="course_race", year=2008, name="Regiocup Midden, 27 april 2008", date="2008-04-27", date_end=None, location="Almere-Haven", organizer=None,
        files=["commoncrawl/nl_regiocup/regiocup.nl_uploads_results_html_7B584B2F87-7799-4488-BE1D-4548B578E41F_7D.htm"], meta=[RC_LIST],
        notes=["Op regiocup.nl genoemd: 'Daguitslag RegioCup Midden, 27-4-2008, Almere Haven - De daguitslag van de RegioCup Midden wedstrijd in Almere Haven incl. de funraces'."]),
    "regiocup-noord-2009": dict(series="Regiocup Noord", discipline=None, year=2009, name="Regiocup Noord 2009 (eindklassement)", date="2009-08-30", date_end="2009-10-25", location="Rohel, Tjeukemeer", organizer=None,
        files=[WB + "20100601230759_www.regiocup.nl_80_uploads_results_html_7BE00192E7-FFCC-4678-B579-F3BB5BAFCFEA_7D.pdf"], meta=[RC_LIST],
        notes=["Op regiocup.nl genoemd: 'Jaar uitslag Volvo Regiocup Noord'. In de pdf: 'Regio Cup Tjeukemeer, Totaal klassement, zondag 25 oktober 2009', 14 races.",
               "AFGELEID: race 1-7 (twee formula, vijf slalom) zijn van 30 augustus 2009, want regiocup.nl noemt voor die dag 'Formula en Slalom'; race 8-14 (zeven slalom) van 25 oktober 2009."]),
}
_hws = [(1, "0326", "2006-03-26", "Ter Aar", "Surfclub Ter Aar", "20070710140829", "159D82AC-7FAA-4474-A0D6-017979425843", ".pdf", "Holland Windsurfing 2006 - Tussenuitslag Dagklassement na 5 manches (26 maart)"),
        (2, "0409", "2006-04-09", "Delft", "WS Delft Plané", "20070710140426", "00F443A3-47C2-4743-89D8-CD0C3A7C45B0", ".pdf", "Holland Windsurfing 2006 - Tussenuitslag Dagklassement na 7 manches (9 april)"),
        (3, "0423", "2006-04-23", "Reeuwijk", "WSC Reeuwijk", "20070710140712", "638D3672-65A3-4970-9E4A-892C2463B378", ".pdf", "Holland Windsurfing Serie - Dag-klassement na 4 Manches 23-4-6"),
        (4, "0507", "2006-05-07", "Leidschendam", "WV Leidschendam", "20070710140612", "94F083B1-FF45-4A98-9F4A-E3E3FDCC0903", ".pdf", "Holland Windsurfing Serie - Dag-klassement na 5 Manches 7-5-6"),
        (5, "0521", "2006-05-21", "Dordrecht", "WS Drechtstreek", "20070710140804", "10DF5E98-0CA2-4E0D-91BB-E7C383B52DE5", ".xls", "Holland Windsurfing Serie 2006 Dordrecht - Dagklassement na 7 wedstrijden 21-5-6"),
        (6, "0611", "2006-06-11", "Ter Aar", "Surfclub Ter Aar", "20070710140856", "1C2AB185-CA96-493D-8F81-7DB9EFF7FD14", ".xls", "Holland Windsurfing Serie 2006 - Daguitslag 11-6-06 Wedstrijd Langeraarse plassen")]
HWS_DAYS = {}
for _n, _k, _d, _loc, _org, _ts, _g, _ext, _title in _hws:
    _slug = f"holland-windsurfing-serie-2006-{_k}"; HWS_DAYS[_slug] = (_n - 1, _title)
    EVENTS[_slug] = dict(HWS, name=f"Holland Windsurfing Serie 2006, {_loc}", stop_number=_n, date=_d, location=_loc, organizer=_org, files=[HWS_FILE.format(_ts, _g, _ext)],
        notes=[f"Gepubliceerd als '{_title}' op hollandwindsurfing.nl. In hetzelfde bestand staat ook de tussenstand van het jaar tot dan toe; die is niet opgenomen (de eindstand van 2006 staat in het archief)."]
        + (["In de eindstand van 2006 heet de kolom van deze dag 'WS D P 11-4-06'; de daguitslag zelf noemt 9 april (een zondag)."] if _k == "0409" else []))


# ---------------------------------------------------------------- files
def ev_dir(slug):
    return ROOT / "archive/nl" / str(EVENTS[slug]["year"]) / slug


def owner(slug, i=0):
    """(slug, number) of the event that keeps the source: a page with results of more than one event is stored once."""
    return EVENTS[slug].get("shared") or (slug, i)


def dest_of(slug, fname):
    name = Path(fname).name
    if not re.search(r"\.(html?|pdf|xls)$", name): name += ".html"             # saved page of a php or asp site
    return ev_dir(slug) / "bronnen" / name


def src_path(slug, i=0):
    slug, i = owner(slug, i)
    return dest_of(slug, EVENTS[slug]["files"][i])


def bron(slug, i=0):
    d = src_path(slug, i)
    slug, i = owner(slug, i)
    return d if d.exists() else INBOX / EVENTS[slug]["files"][i]


def first_line(slug, i=0):
    """The address stands on the first line of the .txt beside the saved page: the Wayback address, or 'commoncrawl <crawl> <address> None'."""
    return Path(str(bron(slug, i)) + ".txt").read_text(encoding="utf-8").splitlines()[0]


def url_of(slug, i=0):
    return next(w for w in first_line(slug, i).split() if w.startswith("http"))


def origin(slug, i=0):
    m = re.match(r"https://web\.archive\.org/web/(\d{4})(\d\d)(\d\d)\d+/(.+)$", first_line(slug, i))
    if m: return f"Bron: bewaard in de Wayback Machine ({m[1]}-{m[2]}-{m[3]}), oorspronkelijk {m[4]}."
    return f"Bron: {url_of(slug, i)}, opgehaald uit Common Crawl ({first_line(slug, i).split()[1]})."


def soup(slug, i=0):
    raw = bron(slug, i).read_bytes()
    try: html = raw.decode("utf-8")
    except UnicodeDecodeError: html = raw.decode("cp1252")
    s = BeautifulSoup(html, "html.parser")
    for x in s.find_all(["script", "style"]): x.extract()
    return s


def rows_of(slug, i=0):
    """All rows of the innermost tables, as cleaned cell texts."""
    for tr in soup(slug, i).find_all("tr"):
        if tr.find("table"): continue
        r = [clean(c.get_text(" ", strip=True)) for c in tr.find_all(["td", "th"])]
        if any(r): yield r


def text_of(slug, i=0):
    return clean(soup(slug, i).get_text(" ", strip=True))


def pdf_lines(slug, i=0):
    with pdfplumber.open(bron(slug, i)) as pdf:
        return [clean(ln) for pg in pdf.pages for ln in (pg.extract_text() or "").splitlines()]


def doc(slug, rid, cls, cls_pub, entries, fmt, method, checks, notes, equipment=None, gender=None, i=0, coverage="complete", **event):
    ev = EVENTS[slug]
    bad = [e["name"] for e in entries if re.search("[ÃÂ�]", e["name"])]
    assert not bad, (rid, bad)
    return {"schema_version": 1, "id": rid,
            "event": {"name": ev["name"], "scope": "nl", "series": ev["series"], "year": ev["year"], "stop_number": ev.get("stop_number"), "stops_known": None, "date": ev["date"],
                      "location": ev["location"], "discipline": ev["discipline"], "gender": gender, "class": cls, "class_label_published": cls_pub, "equipment": equipment, **event},
            "format": fmt,
            "source": {"name": src_path(slug, i).name, "url": url_of(slug, i), "file": rel(src_path(slug, i)), "type": {".pdf": "pdf", ".xls": "xls"}.get(src_path(slug, i).suffix, "html"), "retrieved": RETRIEVED,
                       "method": method, "metadata_sources": ev.get("meta", []), "verified": "; ".join(checks)},
            "coverage": coverage, "notes": [origin(slug, i)] + notes, "entries": entries, "detail": {}}


# ---------------------------------------------------------------- names and checks
PART = {"van", "der", "den", "de", "ten", "ter", "te", "vd", "v", "v/d", "v.", "v.d.", "vd.", "van't", "'t", "op", "het", "la"}


def tidy(n):
    """'Robert-Jan Velzen, van' -> 'Robert-Jan van Velzen'; 'Willem Jaap De Vries' -> 'Willem Jaap de Vries'; 'jan willem eckhardt' -> 'Jan Willem Eckhardt'."""
    m = re.match(r"^(.+?) (\S+), (.+)$", n)
    if m: n = f"{m[1]} {m[3]} {m[2]}"
    w = n.split()
    return " ".join(x.lower() if k and x.lower() in PART else x.capitalize() if x.islower() and x.isalpha() and (k == 0 or x not in PART) else x for k, x in enumerate(w))


def named(pub, name=None):
    name = name or pub
    return {"name": name} if name == pub else {"name": name, "name_published": pub}


def sail_of(s):
    """Sail number, or None with the published text if there is no number in it ('Gun')."""
    return {"sail": s} if re.search(r"[1-9]", s or "") else {"sail": None, **({"sail_published": s} if s else {})}


def dup_check(entries):
    names = [norm(e["name"]) for e in entries]
    dup = sorted({x for x in names if names.count(x) > 1})
    return "geen dubbele namen" if not dup else f"DUBBELE NAMEN: {dup}"


def rank_check(entries):
    r = [e["rank"] for e in entries if e["rank"] is not None]
    if r == list(range(1, len(r) + 1)): return f"plaatsen 1 tot en met {len(r)} zonder gaten"
    ok = r and r[0] == 1 and all(b == a or b == k + 2 for k, (a, b) in enumerate(zip(r, r[1:])))
    return "plaatsen oplopend vanaf 1, met gedeelde plaatsen" if ok else f"AFWIJKING plaatsen: {r}"


def net_check(entries):
    n = [e["net"] for e in entries if e["net"] is not None]
    return "netto oplopend" if n == sorted(n) else "AFWIJKING: netto niet oplopend"


def num(t):
    return float(t.replace(",", "."))


def sum_check(entries, full, discards, label, with_total=True):
    """full: per entry the list of points with the value of a code filled in. Compares the published total and net."""
    bad = []
    for e, p in zip(entries, full):
        tot, net = sum(p), sum(sorted(p)[:len(p) - discards])
        if with_total and e["total"] is not None and abs(tot - e["total"]) > 0.051: bad.append(f"{e['name']} totaal {tot:g} tegen {e['total']:g}")
        if e["net"] is not None and abs(net - e["net"]) > 0.051: bad.append(f"{e['name']} netto {net:g} tegen {e['net']:g}")
    return f"{'totaal en netto' if with_total else 'netto'} herrekend ({label}): " + ("gelijk bij alle riders" if not bad else f"AFWIJKING: {'; '.join(bad)}")


# ---------------------------------------------------------------- Sailwave lists of the NVW and the Regiocups (2002-2007)
def sailwave(slug, rid, cls, cls_pub, rows, races, discards, notes, pub_line, equipment=None, gender=None, i=0, method="BeautifulSoup: de Sailwave-tabel, cel voor cel", shared=False, **event):
    """rows: dicts with rank, sail, name, cells (place or code), pts and optionally nat, division, gender. Points = place within the fleet; DNC = entries + 1,
    another code = riders of the fleet without DNC in that race + 1 (tools/import_web_ronde2.py)."""
    n, entries, full, moved = len(rows), [], [], False
    # shared: the source has a shared place; then the published place is the score and every code counts entries + 1
    pts = {id(r): [float(c) if c.isdigit() else n + 1.0 for c in r["cells"]] for r in rows} if shared else W.fleet_points(rows, len(races))
    for r in rows:
        p = pts[id(r)]
        e = {"rank": r["rank"], "person": None, **sail_of(r["sail"]), **named(r["name"], r.get("tidy"))}
        for k in ("nationality", "division", "gender", "unlinked"):
            if r.get(k): e[k] = r[k]
        e.setdefault("division", None)
        e["points"] = [p[k] if c.isdigit() else None for k, c in enumerate(r["cells"])]
        e["race_remarks"] = {races[k]: c for k, c in enumerate(r["cells"]) if not c.isdigit()}
        if any(c.isdigit() and float(c) != p[k] for k, c in enumerate(r["cells"])): moved = True
        e["total"], e["net"] = None, r["pts"]
        entries.append(e); full.append(p)
    if moved:
        for e, r in zip(entries, rows): e["places_published"] = r["cells"]
    chk = [f"{n} riders", rank_check(entries), net_check(entries),
           sum_check(entries, full, discards, (f"elke code = {n + 1}" if shared else f"DNC = {n + 1}, een andere code = aantal riders van de vloot zonder DNC in die race + 1") + (f"; {discards} slechtste score(s) weggelaten" if discards else ""), with_total=False), dup_check(entries)]
    fmt = {"type": "fleet_racing", "races": races, "discards": discards, "races_to_count": len(races) - discards, "discards_marked": False,
           "scoring_system": f"Sailwave, lage punten, punten = plaats{'; zoals gepubliceerd: ' + repr(pub_line) if pub_line else ''}", "code_points_published": False, "code_points": float(n + 1),
           "code_points_basis": "afgeleid uit de gepubliceerde totalen; de bron toont bij een code geen punten. Alleen voor de controle gebruikt."}
    notes = list(notes) + ["Bij een code toont de bron geen punten: in points staat dan null en de code in race_remarks. De bron geeft alleen het netto (Pts)"
                           + (" en markeert niet welke races zijn weggelaten." if discards else ".")]
    if moved: notes.append("De racekolommen geven de plaats in de gezamenlijke start; in points staat de plaats binnen de eigen vloot (afgeleid, daarmee klopt het gepubliceerde totaal), in places_published de gepubliceerde plaats.")
    return doc(slug, rid, cls, cls_pub, entries, fmt, method, chk, notes, equipment=equipment, gender=gender, i=i, **event)


FLEET = re.compile(r"^(.+?) Fleet - Sailed: (\d+) Discards: (\d+) Ratings: (\w+)$")
ALIAS = {"Pos": "rank", "Fleet": "fleet", "Class": "cls", "Sail": "sail", "Sail No": "sail", "Competitor": "name", "Nat": "nat", "Pts": "pts"}


def nvw_fleets(slug, i=0):
    """{fleet: (published line, race names, discards, rows)} of a Sailwave page with one table for all fleets. A column that is empty for the whole fleet was not sailed by it."""
    head, cur, out = None, None, {}
    for r in rows_of(slug, i):
        if r[0] == "Pos": head = r; continue
        m = FLEET.match(r[0])
        if m: cur = out[m[1]] = [r[0], None, int(m[3]), [], int(m[2])]; continue
        if not head or len(r) != len(head) or not re.match(r"^\d+(st|nd|rd|th)?$", r[0]): continue
        if cur is None: cur = out[""] = ["", None, None, [], None]
        d = {ALIAS[h]: v for h, v in zip(head, r) if h in ALIAS}
        d["all"] = {h: v for h, v in zip(head, r) if re.fullmatch(r"R\d+", h)}
        cur[3].append(d)
    for f, v in out.items():
        races = [h for h in head if re.fullmatch(r"R\d+", h) and any(d["all"][h] for d in v[3])]
        assert v[4] in (None, len(races)), (slug, f, v[4], races)
        v[1] = races
        for d in v[3]:
            d["rank"] = int(re.match(r"\d+", d["rank"])[0]); d["pts"] = float(d["pts"]); d["cells"] = [d["all"][h] for h in races]
            assert all(d["cells"]), d
            if d.get("nat"): d["nationality"] = d["nat"]
            c = d.get("cls") or ""
            d["division"] = re.sub(r"\s*\((M|W)\)$", "", c) or None
            d["gender"] = "female" if re.search(r"^Female$|Women|\(W\)", c) else "male" if re.search(r"^Male$|^Men$|\(M\)", c) else None
    return out


NVW_CLS = {"Formula (M)": ("formula-heren", "Formula heren", "men"), "Formula (F)": ("formula-dames", "Formula dames", "women"), "Aloha": ("aloha", "Aloha", None), "Techno": ("techno", "Techno", None),
           "Longboard": ("longboard", "Longboard", None), "Formula": ("formula", "Formula", None), "Formula (Youth)": ("formula-jeugd", "Formula jeugd", None)}
NVW_EQ = {"formula": "formula", "techno": "techno", "aloha": "aloha", "longboard": "longboard"}


def build_nvw(slug, prefix, title, expect, skip=()):
    fl, out = nvw_fleets(slug), []
    assert {f: len(v[3]) for f, v in fl.items() if v[3]} == expect, {f: len(v[3]) for f, v in fl.items()}
    for f, (line, races, disc, rows, _) in fl.items():
        if not rows or f in skip: continue
        cs, cls, gender = NVW_CLS[f]
        notes = [f"Gepubliceerd als '{title}', '{line}' (Sailwave).", "De kolom Class (Male/Men, Female/Women, Espoir, Master, Youth, Junior) staat in division. Zeilnummers zonder landcode, zoals gepubliceerd."]
        if any(d["sail"] == "0" for d in rows): notes.append("Zeilnummer 0 in de bron is overgenomen als 'geen zeilnummer'.")
        if f == "Techno" and any(d["name"] == "Ilse Hoogeveen" and d["cls"] == "Male" for d in rows): notes.append("Ilse Hoogeveen staat in de bron als 'Male'; niet overgenomen in gender.")
        for d in rows:
            if d["name"] == "Ilse Hoogeveen" and d["cls"] == "Male": d["gender"] = None
        out.append(sailwave(slug, f"{prefix}-course-{cs}", cls, f"{f} Fleet", rows, races, disc, notes, line, equipment=NVW_EQ[cs.split("-")[0]], gender=gender))
    return out


def build_marathon():
    slug = "almere-marathon-2003"
    (line, races, disc, rows, _), = nvw_fleets(slug).values()
    assert len(rows) == 28
    return [sailwave(slug, "almere-marathon-2003-formula", "Formula", "Formula Fleet", rows, races, disc, [f"Gepubliceerd als '{line}' (Sailwave).", "De kolom Class staat in division."], line, equipment="formula")]


# ---------------------------------------------------------------- Gooimeer Funcup
GROUP = {"a": "A", "b": "B", "jeugd": "Jeugd", "dames": "Dames", "mistral": "Mistral", "aloha": "Aloha", "": None}
GFC_SYS = "punten = plaats; geen statuscodes in de bron. Geen resultaat op een dag = aantal riders van die dag + 1"


def gfc_rows(slug):
    for r in rows_of(slug):
        if len(r) > 10 and r[1].isdigit() and r[0] and r[0] != "naam": yield r


def build_gfc_2002():
    slug, races = "gooimeer-funcup-2002", [f"R{i}" for i in range(1, 22)]
    entries = []
    for r in gfc_rows(slug):
        p = [float(x) for x in r[5:26]]
        tot, aft, net = (float(x) for x in r[27:30])
        assert tot - aft == net, r
        e = {"rank": int(r[1]), "person": None, **sail_of(r[2]), **named(r[0], tidy(r[0])), "division": GROUP[r[3].lower()], "points": p, "race_remarks": {}, "total": tot, "net": net}
        if r[3] == "Dames": e["gender"] = "female"
        entries.append(e)
    assert len(entries) == 39, len(entries)
    nores = [[32.0, 35.0]] * 4 + [[20.0, 35.0]] * 5 + [[20.0, 39.0]] * 5 + [[18.0, 40.0]] * 5 + [[15.0, 40.0]] * 2
    fmt = {"type": "fleet_racing", "season_standings": True, "races": races, "discards": 5, "races_to_count": 16, "discards_marked": False, "scoring_system": GFC_SYS, "no_result_points": nores}
    chk = ["39 riders", rank_check(entries), net_check(entries), sum_check(entries, [e["points"] for e in entries], 5, "vijf slechtste scores weggelaten"), dup_check(entries)]
    out = [doc(slug, "gooimeer-funcup-2002-course-overall", "Overall", "GOOIMEER FUNCUP 2002", entries, fmt, "BeautifulSoup: de Excel-tabel, cel voor cel", chk,
               ["Gepubliceerd als 'GOOIMEER FUNCUP 2002' (naam, plaats, zeilnummer, groep, race 1-21, Totaal, Aftrek, Na aftrek). De kolom groep (a, b, jeugd, Dames, Mistral, Aloha) staat in division.",
                "De bron geeft geen statuscodes. Wie op een dag geen resultaat had, kreeg per dag een vaste score (32 of 35, 20 of 35, 20 of 39, 18 of 40, 15 of 40); afgeleid uit de herhaling van die scores en uit de twee daguitslagen.",
                "De bron noemt de aftrek als één getal en markeert niet welke races zijn weggelaten.",
                "Bij Maarten Hak is de gepubliceerde aftrek drie punten te laag (netto 220, herrekend 217); overgenomen zoals gepubliceerd. Voor zijn plaats maakt dat niet uit."])]
    for k, (day, n, cap) in {"0615": ("gooimeer-funcup-2002-0615", 19, "GOOIMEER FUNCUP 15 JUNI 2002"), "0622": ("gooimeer-funcup-2002-0622", 17, "GOOIMEER FUNCUP 22 juni 2002")}.items():
        es = []
        for r in gfc_rows(day):
            es.append({"rank": int(r[1]), "person": None, **sail_of(r[2]), **named(r[0], tidy(r[0])), "division": None, "points": [float(x) for x in r[4:9]], "race_remarks": {}, "total": float(r[10]), "net": float(r[12])})
        assert len(es) == n, (day, len(es))
        rc = [f"R{i}" for i in range(1, 6)]
        out.append(doc(day, f"{day}-course-overall", "Overall", cap, es, {"type": "fleet_racing", "races": rc, "discards": 1, "races_to_count": 4, "discards_marked": False, "scoring_system": GFC_SYS, "no_result_points": float(n + 1)},
                       "BeautifulSoup: de Excel-tabel, cel voor cel", [f"{n} riders", rank_check(es), net_check(es), sum_check(es, [e["points"] for e in es], 1, "slechtste score weggelaten"), dup_check(es)],
                       [f"Gepubliceerd als '{cap}' (naam, plaats, zeilnummer, race 1-5, Totaal, Na aftrek).", f"{n + 1} punten = geen resultaat in die race ({n} riders + 1); de bron geeft geen statuscodes."]))
    return out


def build_gfc_2003():
    slug, out = "gooimeer-funcup-2003-0621", []
    for i, (cs, cls, pub, n, disc, eq) in enumerate([("formula", "Formula", "FW", 13, 1, "formula"), ("jeugd", "Jeugd", "Jeugd", 4, 0, None)]):
        (_, races, _, rows, _), = nvw_fleets(slug, i).values()
        assert len(rows) == n and all(d["cls"] == pub for d in rows), (cs, len(rows))
        for d in rows: d["division"] = None
        out.append(sailwave(slug, f"gooimeer-funcup-2003-0621-course-{cs}", cls, pub, rows, races, disc, [f"Gepubliceerd als 'Uitslag Gooimeer Funcup - 21 juni -', klasse {pub}.",
                   f"{'Eén weglating' if disc else 'Geen weglating'} (afgeleid uit de gepubliceerde punten)."], "", equipment=eq, i=i))
    return out


# ---------------------------------------------------------------- Kampioenschap Zuid-Holland Windsurfing 2002
def build_zhw():
    slug, entries, full = "zuid-holland-windsurfing-2002", [], []
    races = ["WSD Plané", "WSV L'dam", "Zegerplas 1", "Reeuwijk", "SC Ter Aar", "Drechtstreek", "Zegerplas 2"]
    for r in rows_of(slug):
        if len(r) != 20 or not r[0].isdigit(): continue
        places, pts = r[4:18:2], [float(x) for x in r[5:18:2]]
        assert all((c == "DNC" and p == 43) or (c.isdigit() and p == (0.7 if c == "1" else float(c))) for c, p in zip(places, pts)), r
        e = {"rank": int(r[0]), "person": None, "sail": r[1], **named(r[3], r[3].replace("v/d", "v.d.")), "division": r[2][0].upper() + r[2][1:], **({"gender": "female"} if r[2] == "dame" else {}),
             "points": [None if c == "DNC" else p for c, p in zip(places, pts)], "race_remarks": {races[k]: c for k, c in enumerate(places) if c == "DNC"}, "total": float(r[18]), "net": float(r[19])}
        entries.append(e); full.append(pts)
    assert len(entries) == 42, len(entries)
    fmt = {"type": "fleet_racing", "season_standings": True, "races": races, "discards": 2, "races_to_count": 5, "discards_marked": False, "code_points": 43.0, "code_points_published": True,
           "scoring_system": "per wedstrijddag één score: punten = plaats in de daguitslag, winnaar 0,7, DNC = 43 (42 riders + 1)"}
    return [doc(slug, "zuid-holland-windsurfing-2002-course-overall", "Overall", "Einduitslag Jaarklassement na 7 wedstrijden (8 sept 2002)", entries, fmt, "BeautifulSoup: de tabel, cel voor cel",
                ["42 riders", rank_check(entries), net_check(entries), sum_check(entries, full, 2, "DNC = 43, twee slechtste dagen weggelaten"), dup_check(entries)],
                ["Gepubliceerd als 'Kampioenschap Z-H Windsurfing 2002 - Einduitslag Jaarklassement na 7 wedstrijden (8 sept 2002)'. Per wedstrijddag staan de plaats en de punten; de kolommen zijn de organiserende verenigingen. Zegerplas staat er twee keer (hier 1 en 2).",
                 "De kolom Groep (senior, Master, dame, jeugd, junior/Aloha, club) staat in division. 'v/d' in een naam staat in name als 'v.d.'.",
                 "Bij WSV L'dam staat bij tien riders plaats 13; kennelijk kwamen er twaalf aan. De bron geeft geen code, dus overgenomen als plaats 13."])]


# ---------------------------------------------------------------- NK Course 2006, final standing
def cell06(t):
    disc = t.startswith("("); t = t.strip("()")
    m = re.fullmatch(r"(?:(\d+\.\d))? ?([A-Z]{3})?", t)
    return (float(m[1]) if m[1] else None), m[2], disc


def build_nk_2006():
    slug = "nk-course-2006"
    rows = [r for r in rows_of(slug) if len(r) == 28 or r[0].startswith("Einduitslag for Fleet")]
    cut = [k for k, r in enumerate(rows) if r[0].startswith("Einduitslag for Fleet")]
    assert len(cut) == 2 and "Gold" in rows[cut[0]][0] and "Silver" in rows[cut[1]][0], cut
    out = []
    for rid, cls, fleet, block, n, disc in [("nk-2006-course-formula", "Formula", "gold", rows[cut[0]:cut[1]], 49, 5), ("nk-2006-course-formula-silver", "Formula, silver fleet", "silver", rows[cut[1]:], 30, 2)]:
        cap, head, body = block[0][0], block[1], block[2:]
        cols = [k for k in range(5, 26) if any(r[k] for r in body)]
        races = [head[k] for k in cols]
        assert len(body) == n and f"Entries:{n}" in cap and f"Discards:{disc}" in cap and f"Sailed:{len(races)}" in cap, (cap, len(body), races)
        entries, full, prev = [], [], None
        for k, r in enumerate(body, 1):
            cells = [cell06(r[c]) for c in cols]
            tot, net = (float(x.replace(",", "")) for x in r[26:28])
            rank = prev["rank"] if prev and fleet == "gold" and all(c[1] == "DNC" for c in cells) and prev["net"] == net else prev["rank"] if prev and all(c[1] == "DNC" for c in cells) and prev["net"] == net else k
            e = {"rank": rank, "person": None, "sail": f"{r[2]} {r[1]}", **named(r[0], tidy(r[0])), "nationality": r[2], "division": r[3] or None, **({"gender": "female"} if r[4] == "v" else {}),
                 "points": [c[0] for c in cells], "race_remarks": {rc: c[1] for rc, c in zip(races, cells) if c[1]}, "discarded": [j for j, c in enumerate(cells, 1) if c[2]], "total": tot, "net": net}
            if len(norm(r[0]).split()) < 2 or r[0] == "Van Hoof": e["unlinked"] = "alleen een achternaam in de bron"
            assert len(e["discarded"]) == disc and all(c[0] is not None or c[1] == "DNC" for c in cells), r
            entries.append(e); full.append([c[0] if c[0] is not None else n + 1.0 for c in cells]); prev = e
        bad = [e["name"] for e, p in zip(entries, full) if abs(sum(v for j, v in enumerate(p, 1) if j not in e["discarded"]) - e["net"]) > 0.01]
        chk = [f"{n} riders (bron: Entries {n})", "plaats = volgorde in de bron (geen plaatskolom)", net_check(entries), sum_check(entries, full, disc, f"DNC = {n + 1}, {disc} weglatingen"),
               "weglatingen zoals gemarkeerd: " + ("netto klopt bij alle riders" if not bad else f"AFWIJKING {bad}"), dup_check(entries)]
        fmt = {"type": "fleet_racing", "season_standings": True, "races": races, "discards": disc, "races_to_count": len(races) - disc, "scoring_system": f"Sailwave, zoals gepubliceerd: '{cap}'; lage punten, punten = plaats",
               "code_points_published": False, "code_points": n + 1.0, "code_points_basis": f"afgeleid uit de gepubliceerde totalen: DNC telt {n + 1} punten (inschrijvingen + 1). Bij de andere codes staan de punten in de bron."}
        notes = [f"Gepubliceerd in 'Einduitslag NK Formula 2006' op wedstrijdsurfen.nl (NVW): '{cap}'. De tabel heeft geen plaatskolom: de plaats is de volgorde in de bron; riders met alleen DNC staan op een gedeelde laatste plaats.",
                 "Weggelaten scores staan in de bron tussen haakjes. Bij DNC toont de bron geen punten: in points staat dan null."]
        if fleet == "gold":
            old = json.loads((ev_dir(slug) / "uitslagen/nk-2006-course-formula.json").read_text(encoding="utf-8"))
            notes += ["Vergeleken met het bestand 'NKtotaal2006' van Adri Keet (1 september 2006), dat hier eerst als tussenstand stond: dezelfde riders, plaatsen, punten, weglatingen en totalen. Alleen Richard Konstapel R4 was daar 10 in plaats van 18, en drie riders met alleen DNC ontbraken.",
                      "R1 t/m R9 zijn de races van de Lowlandcup 2006 (25-28 mei, Grevelingen; zie lowlandcup-2006)."]
            o = {e["name"]: e for e in old["entries"]}
            for e in entries:
                x = o.get(e.get("name_published") or e["name"]) or o.get(e["name"])
                if not x: assert all(c == "DNC" for c in e["race_remarks"].values()) and len(e["race_remarks"]) == 21, e["name"]; continue
                d = [j for j, (a, b) in enumerate(zip(x["points"], e["points"]), 1) if a != b]
                assert x["rank"] == e["rank"] or x.get("counted") is False, (e["name"], x["rank"], e["rank"])
                assert x["net"] == e["net"] and x["total"] == e["total"] and (not d or (e["name"], d) == ("Richard Konstapel", [4])), (e["name"], d)
            chk.append("cel voor cel vergeleken met NKtotaal2006.htm (archief Adri Keet): gelijk, op Richard Konstapel R4 na")
        else:
            notes.append("De silver fleet voer R6-R9 en R19-R21; de andere kolommen zijn in de bron leeg. 'Van Hoof' staat zonder voornaam in de bron en is niet aan een rider gekoppeld.")
        r = doc(slug, rid, cls, "Einduitslag for Fleet = " + fleet.capitalize(), entries, fmt, "BeautifulSoup: de Sailwave-tabel in het bericht, cel voor cel", chk, notes, equipment="formula", fleet=fleet)
        if fleet == "gold": r["source"]["files"] = [r["source"]["file"], "archive/nl/2006/nk-course-2006/bronnen/NKtotaal2006.htm"]
        out.append(r)
    return out


# ---------------------------------------------------------------- NK Slalom 2009, women
def build_slalom_2009():
    slug, entries, bad = "nk-slalom-2009", [], []
    for r in rows_of(slug):
        if len(r) != 12 or not r[0].isdigit(): continue
        p = [float(x) for x in r[4:9]]
        tot, aft, net = (float(x) for x in r[9:])
        if sum(p) != tot or tot - aft != net or aft != max(p): bad.append(r[1])
        entries.append({"rank": int(r[0]), "person": None, "sail": f"{r[2].upper()} {r[3]}", "name": r[1], "nationality": r[2], "division": "women", "gender": "female", "points": p,
                        "discarded": [max(k for k, x in enumerate(p, 1) if x == aft)], "discard_points": [aft], "total": tot, "net": net})
    assert len(entries) == 10
    fmt = {"type": "elimination", "eliminations": 5, "discards": [1], "heats_published": False, "no_result_points": 11.0, "eliminations_without_points": [],
           "scoring_observed": "punten per eliminatie = plaats, winnaar = 1; 11 = geen resultaat in die eliminatie (aantal riders + 1)"}
    return [doc(slug, "nk-2009-slalom-dames", "Dames", "Overall Results NK Slalom 2009 - WOMEN", entries, fmt, "BeautifulSoup: de uitslagtabel, cel voor cel",
                ["10 riders", rank_check(entries), net_check(entries), "totaal = som van de vijf eliminaties, eindtotaal = totaal - aftrek, aftrek = de hoogste score: " + ("gelijk bij alle riders" if not bad else f"AFWIJKING {bad}"), dup_check(entries)],
                ["Gepubliceerd als 'Overall Results NK Slalom 2009 - WOMEN, na 5 eleminaties' [sic] op wedstrijdsurfen.nl (NVW, oktober 2009). De kolommen heten D0 tot en met D4; de heren hebben vier eliminaties.",
                 "Alleen de totaaluitslag; geen heats en finales. De bron geeft de aftrek als getal; discarded wijst de laatste eliminatie met die score aan."], gender="women")]


# ---------------------------------------------------------------- The Real Trip
RT_CLASS = "Per heat varen de riders in groepen; de bron geeft per heat alleen de punten (winnaar 0,7) en geen statuscodes. Hoe de groepen waren ingedeeld staat niet in de bron."


RT02_NAMES = {"Christiaan Snouck": "Christiaan Snouck Hurgronje"}                     # cut off in the source; the full name stands in gooimeer-funcup-2002


def build_rt_2002():
    slug, races, entries = "the-real-trip-2002", [f"H{i}" for i in range(1, 8)], []
    for r in rows_of(slug):
        if len(r) != 12 or not r[0].isdigit(): continue
        pub, cls = clean(re.sub("“.*”", " ", r[2])), {"D": "dames"}.get(r[3], r[3].lower())   # a (rude) nickname between quotes is not copied
        e = {"rank": int(r[0]), "person": None, "sail": None, "bib": r[1], **named(pub, RT02_NAMES.get(pub) or tidy(pub)), "division": cls, **({"gender": "female"} if cls == "dames" else {}),
             "points": [num(x) for x in r[5:12]], "race_remarks": {}, "total": None, "net": num(r[4])}
        if pub == "Dorian v.": e["unlinked"] = "naam in de bron afgekapt"
        if len(pub) == 1: e["unlinked"] = "geen naam in de bron"
        entries.append(e)
    assert len(entries) == 104, len(entries)
    nores = [27.0] * 3 + [53.0] * 2 + [105.0] * 2
    fmt = {"type": "fleet_racing", "races": races, "discards": 2, "races_to_count": 5, "discards_marked": False, "no_result_points": nores, "heat_assignment_published": False,
           "scoring_system": "punten per heat = plaats in de eigen groep (winnaar 0,7); geen resultaat = 27 (heat 1-3), 53 (heat 4-5) of 105 (heat 6-7) punten, zoals waargenomen"}
    return [doc(slug, "the-real-trip-2002-overall", "Overall", "Uitslag Real Trip 2002", entries, fmt, "BeautifulSoup: de tabel, cel voor cel",
                ["104 riders", rank_check(entries), net_check(entries), sum_check(entries, [e["points"] for e in entries], 2, "twee slechtste heats weggelaten", with_total=False), dup_check(entries)],
                ["Gepubliceerd als 'Uitslag Real Trip 2002' (Plaats, Hesje NR, Naam, Groep, Totaal, Heat 1-7). Het nummer van het hesje staat in bib, de groep (heren, dames, Jeugd, masters) in division.", RT_CLASS,
                 "De score voor 'geen resultaat' is het aantal plaatsen in een groep + 1; 27, 53 en 105 passen bij vier groepen, twee groepen en één groep van de 104 riders.",
                 "De bron zet het tussenvoegsel soms achteraan ('Robert-Jan Velzen, van'); in name staat de gewone volgorde, in name_published de tekst uit de bron.",
                 "'Dorian v.' (jeugd, plaats 16) staat afgekapt in de bron en is niet aan een rider gekoppeld. Bij vier hesjes staat alleen een cijfer of letter in plaats van een naam (5, B, C, D).",
                 "Bij R. Bakker staat in heat 2 105 punten, de score voor 'geen resultaat' van heat 6-7; zo overgenomen. Die heat is bij hem weggelaten.",
                 "43 van de 104 riders hebben in alle zeven heats de score voor 'geen resultaat'. Ze staan in de uitslag zoals gepubliceerd, maar tellen volgens de regel van dit archief niet mee als deelnemer."])]


RT04_NAMES = {"Doeker Ulrich": "Ulrich Doeker", "Bol Erwin": "Erwin Bol", "Grzybowski David": "David Grzybowski", "Jesper v/d Meer": "Jesper v.d. Meer"}


def build_rt_2004():
    slug, races, entries = "the-real-trip-2004", [f"H{i}" for i in range(1, 8)], []
    for r in rows_of(slug):
        if len(r) != 13 or not r[0].isdigit(): continue
        pub = r[2]
        e = {"rank": int(r[0]), "person": None, "sail": None, "bib": r[1], **named(pub, RT04_NAMES.get(pub) or tidy(pub)), "division": r[12], **({"gender": "female"} if r[12] == "dames" else {}),
             "division_rank": int(r[11]), "points": [num(x) for x in r[4:11]], "race_remarks": {}, "total": None, "net": num(r[3])}
        if re.search(r"(?i) van( den)?$", pub): e["unlinked"] = "naam in de bron afgekapt"
        entries.append(e)
    assert len(entries) == 89, len(entries)
    per = {}
    for e in entries: per.setdefault(e["division"], []).append(e["division_rank"])
    off = [f"{d}: {[x for k, x in enumerate(v, 1) if x != k][:4]}" for d, v in per.items() if v != list(range(1, len(v) + 1))]
    fmt = {"type": "fleet_racing", "races": races, "discards": 2, "races_to_count": 5, "discards_marked": False, "no_result_points": [[30.0, 31.0]] * 5 + [[45.0, 46.0]] * 2, "heat_assignment_published": False,
           "scoring_system": "punten per heat = plaats in de eigen groep (winnaar 0,7); geen resultaat = 30 of 31 (heat 1-5), 45 of 46 (heat 6-7) punten, zoals waargenomen"}
    return [doc(slug, "the-real-trip-2004-overall", "Overall", "Real Trip 2004 - Uitslagen", entries, fmt, "BeautifulSoup: de tabel, cel voor cel",
                ["89 riders", rank_check(entries), net_check(entries), sum_check(entries, [e["points"] for e in entries], 2, "twee slechtste heats weggelaten", with_total=False),
                 "plaats per klasse doorlopend in elke klasse" + (f", behalve {'; '.join(off)} (zo gepubliceerd)" if off else ""), dup_check(entries)],
                ["Gepubliceerd als 'Real Trip 2004 - Uitslagen' (nr., zeilnr., naam, score, heat 1-7, uitslag, klasse). De kolom 'zeilnr.' bevat de nummers van het evenement: die staan in bib. De klasse (heren, dames, junioren, masters) staat in division en de plaats binnen de klasse in division_rank.", RT_CLASS,
                 "Geen resultaat = 30 of 31 punten in heat 1-5 en 45 of 46 in heat 6-7 (drie en twee groepen van de 89 riders).",
                 "Bij Robbert-Jan van (nummer 29, plaats 5), Christiaan van den en Manfred Van den is de achternaam in de bron afgekapt; niet aan een rider gekoppeld.",
                 "Drie namen staan in de bron met de achternaam voorop (Doeker Ulrich, Bol Erwin, Grzybowski David); in name staat de gewone volgorde.",
                 "Rens van der Wel staat twee keer in de lijst: nummer 58 (plaats 65) en nummer 107 (plaats 84, zonder resultaat in een heat).",
                 "22 van de 89 riders hebben in alle zeven heats de score voor 'geen resultaat'; die tellen volgens de regel van dit archief niet mee als deelnemer."])]


RT08_NAMES = {"Dorian v. Rijsselbrgle": "Dorian van Rijsselberghe", "Adriaan v. Rijssebrgle": "Adriaan van Rijsselberghe", "Steve Bodher": "Steven Bodher"}


def build_rt_2008():
    slug, races, entries = "the-real-trip-2008", ["Heat 1", "Heat 2", "Long distance"], []
    div = {"H": "heren", "D": "dames", "J": "junioren", "M": "masters"}
    for r in rows_of(slug):
        if len(r) != 9 or not r[0].isdigit(): continue
        pub = clean(f"{r[2]} {r[3]}")
        e = {"rank": int(r[0]), "person": None, "sail": None, "bib": r[1], **named(pub, RT08_NAMES.get(pub)), "division": div[r[4]], **({"gender": "female"} if r[4] == "D" else {}),
             "points": [num(x) for x in r[5:8]], "race_remarks": {}, "total": num(r[8]), "net": num(r[8])}
        if not r[3]: e["unlinked"] = "alleen een voornaam in de bron"
        entries.append(e)
    assert sorted(e["rank"] for e in entries) == list(range(1, 105))
    moved = [e for a, e in zip(entries, entries[1:]) if e["rank"] < a["rank"]]
    entries.sort(key=lambda e: e["rank"])
    nets = [(e["name"], e["net"]) for e in entries]
    low = [f"{b[0]} ({b[1]:g})" for a, b in zip(nets, nets[1:]) if b[1] < a[1]]
    fmt = {"type": "fleet_racing", "races": races, "discards": 0, "races_to_count": 3, "heat_assignment_published": False,
           "scoring_system": "punten per heat = plaats binnen de eigen klasse in de groep (winnaar 0,7); long distance: 16 = niet bij de eerste 15, zoals waargenomen"}
    return [doc(slug, "the-real-trip-2008-overall", "Overall", "Uitslag Real Trip 2008", entries, fmt, "BeautifulSoup: de tabel, cel voor cel; gesorteerd op de kolom Plaats",
                ["104 riders (organisatie: 104 deelnemers)", "plaatsen 1 tot en met 104, elk één keer", "totaal oplopend, behalve bij " + ", ".join(low) + " (zo gepubliceerd)" if low else "totaal oplopend",
                 sum_check(entries, [e["points"] for e in entries], 0, "som van de drie onderdelen"), dup_check(entries)],
                ["Gepubliceerd als 'Uitslag Real Trip 2008' (Plaats, Deelnemer, Voornaam, Achternaam, Groep, heat 1, heat 2, Long Dis, totaal). Het deelnemersnummer staat in bib; groep H, D, J en M zijn heren, dames, junioren en masters.", RT_CLASS,
                 f"De tabel in de bron staat op volgorde van totaal, maar de kolom Plaats loopt niet overal gelijk op. Overgenomen is de kolom Plaats. Nikki van Riel staat op plaats 39 met 26 punten, terwijl de plaatsen eromheen 31 punten hebben; de bron geeft geen uitleg.",
                 "Deelnemer 17 ('Niels', plaats 102) staat zonder achternaam in de bron en is niet aan een rider gekoppeld.",
                 "Drie namen zijn in de bron verschreven; in name staat de juiste naam, in name_published de tekst uit de bron (Dorian en Adriaan van Rijsselberghe, Steven Bodher)."])]


# ---------------------------------------------------------------- The Mission 2004
MISSION = {"Boys": ("men", 20), "Guys": ("men", 20), "Men": ("men", 28), "Girls": ("women", 2), "Chicks": ("women", 7), "Ladies": ("women", 9)}


def build_mission():
    slug, per, cur = "the-mission-2004", {}, None
    for r in rows_of(slug):
        if r[0] in MISSION: cur = r[0]; continue
        if cur and len(r) == 3 and re.fullmatch(r"\d+|DSQ", r[0]) and r[1].isdigit(): per.setdefault(cur, []).append(r)
    assert {k: len(v) for k, v in per.items()} == {k: n for k, (_, n) in MISSION.items()}, {k: len(v) for k, v in per.items()}
    out = []
    for cls, rows in per.items():
        es = [{"rank": int(r[0]) if r[0].isdigit() else None, "person": None, "sail": None, "bib": r[1], **named(r[2], {"Thijs Ben": "Ben Thijs"}.get(r[2])), "gender": {"men": "male", "women": "female"}[MISSION[cls][0]], "total": None, "net": None,
               **({"remark": r[0]} if not r[0].isdigit() else {})} for r in rows]
        notes = [f"Uitslag op windsurfers.nl, groep '{cls}': alleen plaats, startnummer en naam. Geen heats of punten gepubliceerd.",
                 "De groepen zijn leeftijdsgroepen (Boys, Guys, Men en Girls, Chicks, Ladies); de grenzen staan niet in de bron."]
        if cls == "Boys": notes.append("'Thijs Ben' in de bron is overgenomen als Ben Thijs: zo staat hij in de uitslag van The Real Trip 2004, een maand later.")
        if any(e.get("remark") for e in es): notes.append("Dorian van Rijsselberghe staat onderaan met DSQ in plaats van een plaats. Wie DSQ heeft telt mee als deelnemer.")
        out.append(doc(slug, f"the-mission-2004-slalom-{cls.lower()}", cls, cls, es, {"type": "fleet_racing", "races": [], "discards": None, "races_to_count": None, "scoring_system": "niet gepubliceerd", "points_per_race_published": False, "ranking_only": True},
                       "BeautifulSoup: de tabel per groep", [f"{len(es)} riders", rank_check(es), dup_check(es)], notes, gender=MISSION[cls][0]))
    return out


# ---------------------------------------------------------------- 2 Uren van Alphen 2006
def build_uva_2006():
    slug, entries = "2-uren-van-alphen-2006", []
    pat = re.compile(r"^(\d+|DNF) (\S+-\d+) (.+?) (pzv de wielen|sta|zegerplas|sv drechtstreek|drechtstreek) (\d+)$", re.I)
    club = {"sta": "SC Ter Aar", "zegerplas": "WSV Zegerplas", "pzv de wielen": "PZV De Wielen", "sv drechtstreek": "SV Drechtstreek", "drechtstreek": "SV Drechtstreek"}
    for ln in pdf_lines(slug):
        m = pat.match(ln)
        if m: entries.append({"rank": int(m[1]) if m[1].isdigit() else None, "person": None, "sail": m[2], "name": m[3], "division": None, "club": club[m[4].lower()], "total": None, "net": None,
                              "laps": int(m[5]), "time": None, "remark": None if m[1].isdigit() else m[1]})
    assert len(entries) == 22, len(entries)
    laps = [e["laps"] for e in entries]
    return [doc(slug, f"{slug}-overall", "Overall", "2 UUR VAN ALPHEN 2006 - Definitieve finishlijst", entries,
                {"type": "long_distance", "ranking": "rondes aflopend, daarna volgorde van finishen (één lijst over alle klassen)", "rank_basis": "gepubliceerd", "laps_published": True},
                "pdfplumber: tekstregels van de pdf (Pl, Zeil nr, Naam, Vereniging, Ronden)", ["22 inschrijvingen", rank_check(entries), "rondes aflopend" if laps == sorted(laps, reverse=True) else "AFWIJKING: rondes niet aflopend", dup_check(entries)],
                ["Gepubliceerd als '2 UUR VAN ALPHEN 2006 - Definitieve finishlijst WSV Zegerplas'. De bron geeft geen klasse.", "De namen van de verenigingen zijn voluit geschreven (in de bron bijvoorbeeld 'sta' voor Surfclub Ter Aar).",
                 "Kevin Cats staat met DNF en 0 ronden in de lijst. Wie DNF heeft is gestart en telt mee als deelnemer."])]


# ---------------------------------------------------------------- Holland Windsurfing Serie 2006, six days
CLUBS = ["SC Ter Aar", "Ter Aar", "STA", "Plané", "Plane", "plane", "Zegerplas", "Zegerolas", "Drechtstreek", "L'dam", "A'dam WS"]
CLUB_FULL = {"STA": "SC Ter Aar", "Ter Aar": "SC Ter Aar", "SC Ter Aar": "SC Ter Aar", "Plané": "WS Delft Plané", "Plane": "WS Delft Plané", "plane": "WS Delft Plané", "Zegerplas": "WSV Zegerplas", "Zegerolas": "WSV Zegerplas",
             "Drechtstreek": "WS Drechtstreek", "L'dam": "WV Leidschendam", "A'dam WS": "A'dam WS"}
HWS_HEAD = re.compile(r"^(\d+) ([A-Z]+-\d+) (7,8 m2|9,5 m2|junior BIC|junior Aloha|Master|club|Rookie) (.+)$")
HWS_TAIL = re.compile(r"^(.+?)(?: (" + "|".join(map(re.escape, CLUBS)) + r"))?(?: ((?:dame|jun|BIC|master|<15).*))?$", re.I)


def age_group(t):
    """'Dame-Jun <17' -> 'Dame, junior'; the age limit is not copied."""
    t = re.sub(r"<\s*\d+|hotm|BIC", "", t or "").strip().lower()
    out = [w for k, w in (("dame", "Dame"), ("jun", "Junior"), ("mas", "Master")) if k in t]
    return ", ".join(out) or None


def hws_rows(slug):
    """dicts with rank, sail, category, name, club, age, cells (place or code), total, net."""
    p = bron(slug)
    if p.suffix == ".xls":
        sh = xlrd.open_workbook(str(p)).sheet_by_index(0)
        rows = [[str(int(c)) if isinstance(c, float) and c == int(c) else clean(str(c)) for c in sh.row_values(k)] for k in range(sh.nrows)]
        h = next(k for k, r in enumerate(rows) if r[0] == "Pl"); age = "Leeft.cat." in rows[h]
        for r in rows[h + 1:]:
            if r[0].startswith("Holland"): return
            if not r[0].isdigit(): continue
            a = 6 if age else 5
            yield dict(rank=int(r[0]), sail=r[1], cat=r[2], name=r[3], club=r[4], age=r[5] if age else "", cells=r[a:a + 7], total=float(r[a + 7]), net=float(r[a + 8]))
        return
    pairs, seen = None, 0
    for ln in pdf_lines(slug):
        if ln.startswith("Pl Zeil nr"):
            seen += 1
            if seen > 1: return                                        # second table: standing of the year so far
            continue
        m = HWS_HEAD.match(ln)
        if not m or not seen: continue
        w = m[4].split(); k = len(w)
        while re.fullmatch(r"\d+(,\d)?|DN[FCS]", w[k - 1]): k -= 1
        cells, (tot, net) = w[k:-2], w[-2:]
        if any("," in c for c in cells):                               # place and points side by side: '2 2,0', 'DNF 29,0'
            assert len(cells) % 2 == 0, ln
            for c, v in zip(cells[::2], cells[1::2]): assert c.startswith("DN") or num(v) == (0.7 if c == "1" else float(c)), ln
            pairs = {c: num(v) for c, v in zip(cells[::2], cells[1::2]) if c.startswith("DN")}; cells = cells[::2]
        t = HWS_TAIL.match(" ".join(w[:k]))
        yield dict(rank=int(m[1]), sail=m[2], cat=m[3], name=t[1], club=t[2] or "", age=t[3] or "", cells=cells, total=num(tot), net=num(net))


HWS_SET = {  # number of rows, discards, value of a code per race (number, or {race number: value})
    "0326": (31, 1, {1: 31.0, "": 32.0}), "0409": (25, 2, {"": 26.0}), "0423": (20, 1, {"": 21.0}), "0507": (28, 1, {"": 29.0}), "0521": (18, 2, {"": 19.0}), "0611": (18, 2, {"": 19.0})}


def build_hws(slug):
    col, title = HWS_DAYS[slug]
    n, disc, val = HWS_SET[slug[-4:]]
    entries, full = [], []
    for r in hws_rows(slug):
        races = [f"R{k}" for k in range(1, len(r["cells"]) + 1)]
        age = age_group(r["age"])
        e = {"rank": r["rank"], "person": None, "sail": r["sail"], **named(r["name"], r["name"].replace("v/d", "v.d.")), "category": "Club" if r["cat"] == "club" else r["cat"], "division": age, **({"gender": "female"} if age and "Dame" in age else {})}
        if r["club"]: e["club"] = CLUB_FULL[r["club"]]
        p = [(0.7 if c == "1" else float(c)) if c.isdigit() else None for c in r["cells"]]
        e.update(points=p, race_remarks={races[k]: c for k, c in enumerate(r["cells"]) if not c.isdigit()}, total=r["total"], net=r["net"])
        entries.append(e)
        full.append([v if v is not None else 32.0 if r["cells"][k - 1] == "DNC" and slug.endswith("0326") else val.get(k, val[""]) for k, v in enumerate(p, 1)])
    assert len(entries) == n, (slug, len(entries))
    season = json.loads((ROOT / "archive/nl/2006/holland-windsurfing-serie-2006/uitslagen/holland-windsurfing-serie-2006-course-overall.json").read_text(encoding="utf-8"))
    key = lambda s: re.sub(r"[^a-z]", "", re.sub(r"\b(v\.?d\.?|v/d|van der|van den|van de|van|v)\b", "", norm(s)))
    by = {key(e["name"]): e for e in season["entries"]}
    same, other, lost = 0, [], []
    for e in entries:
        if all(e["race_remarks"].get(c) in ("DNF", "DNC", "DNS") for c in races): continue
        x = by.get(key(e["name"]))
        if not x: lost.append(e["name"]); continue
        v = x["points"][col]
        if v is not None and int(round(v if v != 0.7 else 1)) == e["rank"]: same += 1
        else: other.append(f"{e['name']} {e['rank']} tegen {x['race_remarks'].get(season['format']['races'][col]) or v}")
    chk = [f"{len(entries)} riders", rank_check(entries), net_check(entries), sum_check(entries, full, disc, f"winnaar 0,7; code = {'/'.join(f'{v:g}' for v in dict.fromkeys(val.values()))} punten; {disc} slechtste weggelaten"),
           f"plaats vergeleken met de kolom '{season['format']['races'][col]}' van de eindstand 2006: {same} gelijk" + (f"; anders: {', '.join(other)}" if other else "") + (f"; niet onder dezelfde naam in de eindstand: {', '.join(lost)}" if lost else ""), dup_check(entries)]
    fmt = {"type": "fleet_racing", "races": races, "discards": disc, "races_to_count": len(races) - disc, "discards_marked": False, "scoring_system": "lage punten, punten = plaats, winnaar 0,7",
           "code_points": val[""], "code_points_published": slug[-4:] in ("0423", "0507"), "code_points_basis": "in de bron gepubliceerd" if slug[-4:] in ("0423", "0507") else "afgeleid uit de gepubliceerde totalen"}
    notes = [f"Gepubliceerd als '{title}'. Eén lijst over alle klassen; de kolom Groep (7,8 m2, 9,5 m2, junior BIC, junior Aloha, Master, club, Rookie) staat in category.",
             "Van de kolom met de leeftijdscategorie is alleen dame, junior of master overgenomen (in division), geen leeftijdsgrenzen. De namen van de verenigingen zijn voluit geschreven.",
             "Bij een code staat in points null en de code in race_remarks. De bron markeert niet welke races zijn weggelaten."]
    return [doc(slug, f"{slug}-course-overall", "Overall", title, entries, fmt, "xlrd: het werkblad, cel voor cel" if bron(slug).suffix == ".xls" else "pdfplumber: tekstregels van de pdf; naam, vereniging en categorie gesplitst op de bekende verenigingen", chk, notes)]


# ---------------------------------------------------------------- Regiocups
CODE = r"(?:\d+|DN[FSC]|OCS|DSQ)"


def build_rc_midden_2004():
    slug, t = "regiocup-midden-2004", text_of("regiocup-midden-2004")
    t = t[t.index("Einduitslag Regiocup Midden 2004"):]
    es = [{"rank": int(m[1]), "person": None, "sail": m[3].replace("-", " "), "name": m[4], "division": m[2], **({"gender": "female"} if m[2] == "dames" else {}), "total": None, "net": float(m[5])}
          for m in re.finditer(r"(\d\d)\. \((heren|jeugd|dames)\) ([A-Z]{3}-\d+) \.+ (.+?) \.+ (\d+\.\d\d)", t)]
    assert len(es) == 27, len(es)
    return [doc(slug, "regiocup-midden-2004-course-overall", "Overall", "Einduitslag Regiocup Midden 2004", es, {"type": "series_standings", "season_standings": True, "points_published": "alleen eindpunten (Pts) per rider", "stops": [], "scoring_observed": "lage punten"},
                "BeautifulSoup: de tekst van de pagina, regel voor regel", ["27 riders in de eindstand", rank_check(es), net_check(es), dup_check(es), "alleen de eindpunten zijn gepubliceerd: niet te herrekenen"],
                ["Gepubliceerd als 'Einduitslag Regiocup Midden 2004' (Pos, divisie, Zeilnr, Deelnemer, Pts). Het aantal races, de weglatingen en de punten per race staan niet in de bron."])]


def build_rc_midden_0403():
    slug, t = "regiocup-midden-2004-0403", text_of("regiocup-midden-2004-0403")
    pat = re.compile(r"(\d+) Divisie ([AB]) (Heren|Dames|Jeugd|Masters?) (\d+) (.+?) ((?:" + CODE + r" ){4})(\d+\.\d\d)")
    rows = [dict(rank=int(m[1]), div=m[2], sail=m[4], name=m[5], division=m[3], cells=m[6].split(), pts=float(m[7])) for m in pat.finditer(t)]
    a, b = [r for r in rows if r["div"] == "A"], [r for r in rows if r["div"] == "B"]
    assert len(a) == 16 and len(b) == 4 and all(c == "DNF" for r in b for c in r["cells"]), (len(a), len(b))
    line = re.search(r"Divisie A Fleet - Sailed: 4 Discards: 1 Ratings: None", t)[0]
    return [sailwave(slug, "regiocup-midden-2004-0403-course-divisie-a", "Divisie A", "Divisie A Fleet", a, [f"R{i}" for i in range(1, 5)], 1, ["Gepubliceerd als 'Regiocup midden Nederland 2004 - Tussenstand (03-04-04)', divisie A. De kolom Class (Heren, Jeugd) staat in division."],
                     line, equipment="formula", method="BeautifulSoup: de tekst van het bericht, regel voor regel")]


def build_rc_noord_0418():
    slug, t = "regiocup-noord-2004-0418", text_of("regiocup-noord-2004-0418")
    t = t[t.index("REGIO CUP NOORD NEDERLAND"):]
    pat = re.compile(r"(?<![\d,])(\d) ([A-Z][^\d]+?) ([AB]) ((?:(?:0,7|\d+) ){8})(\d+,\d) (\d+,\d|X)")
    races, out = [f"H{i}" for i in range(1, 9)], []
    rows = [m.groups() for m in pat.finditer(t)]
    assert [r[2] for r in rows].count("A") == 9 and [r[2] for r in rows].count("B") == 7, len(rows)
    for d in "AB":
        es = [{"rank": int(r[0]), "person": None, "sail": None, "name": r[1], "division": None, "points": [num(x) for x in r[3].split()], "race_remarks": {}, "total": num(r[4]), "net": None if r[5] == "X" else num(r[5])} for r in rows if r[2] == d]
        fmt = {"type": "fleet_racing", "races": races, "discards": 2, "races_to_count": 6, "discards_marked": False, "no_result_points": 17.0,
               "scoring_system": "punten = plaats in de gezamenlijke start van beide divisies (winnaar 0,7); geen resultaat = 17 punten (16 inschrijvingen + 1), zoals waargenomen"}
        notes = [f"Gepubliceerd als 'REGIO CUP NOORD NEDERLAND - Formula en Slalom 18 April 2004', divisie {d}. De divisies A en B voeren samen; de punten zijn de plaats in het hele veld, de rangschikking is per divisie.",
                 "De bron geeft geen zeilnummers en geen statuscodes; 17 punten = geen resultaat in die heat. In heat 1 (formula) voer divisie B één ronde en divisie A twee; daar heeft elke divisie een eigen winnaar."]
        if d == "B": notes.append("Johannes vd Schaar heeft in alle heats 17 punten en een X als eindscore: niet gevaren.")
        out.append(doc(slug, f"regiocup-noord-2004-0418-divisie-{d.lower()}", f"Divisie {d}", f"Div {d}", es, fmt, "BeautifulSoup: de tekst van het bericht, regel voor regel",
                       [f"{len(es)} riders", rank_check(es), net_check(es), sum_check(es, [e["points"] for e in es], 2, "twee slechtste heats weggelaten"), dup_check(es)], notes))
    return out


def build_rc_noord_2004():
    slug, t = "regiocup-noord-2004-tjeukemeer", text_of("regiocup-noord-2004-tjeukemeer")
    t = t[t.index("Results Regiocup Noord"):t.index("Einduitslag Regiocup Midden 2004")]
    pat = re.compile(r"(\d+) (FW|FE) (Male|Master|Female|Youth \((?:FW|FE)\)) (?:([A-Z]{3}) )?(\d+) (?:\? )?(.+?) ((?:" + CODE + r" ){5})(\d+\.\d)")
    rows = [dict(rank=int(m[1]), fl=m[2], division=m[3], nationality=m[4], sail=f"{m[4]} {m[5]}" if m[4] else m[5], name=m[6], tidy=tidy(m[6]), cells=m[7].split(), pts=float(m[8]), gender="female" if m[3] == "Female" else None) for m in pat.finditer(t)]
    out = []
    for f, n, cls, cs in (("FW", 25, "Formula", "formula"), ("FE", 4, "Formula Experience", "formula-experience")):
        rs = [r for r in rows if r["fl"] == f]
        assert len(rs) == n, (f, len(rs))
        line = re.search(f + r" Fleet - Sailed: 5 Discards: 1 Ratings: None", t)[0]
        out.append(sailwave(slug, f"regiocup-noord-2004-tjeukemeer-course-{cs}", cls, f"{f} Fleet", rs, [f"R{i}" for i in range(1, 6)], 1,
                            [f"Gepubliceerd als 'Results Regiocup Noord', vloot {f}. De kolom Groep (Male, Female, Master, Youth) staat in division."], line, equipment="formula" if f == "FW" else None, method="BeautifulSoup: de tekst van de pagina, regel voor regel"))
    return out


def build_rc_zuid_0418():
    slug, t = "regiocup-zuid-2004-0418", text_of("regiocup-zuid-2004-0418")
    pat = re.compile(r"(?<!\d)(\d) ([AB]) (?:([A-Z]{3}) )?(\d+) (.+?) ((?:" + CODE + r" ){8})(\d+\.\d\d)")
    rows = [dict(rank=int(m[1]), div=m[2], nationality=m[3], sail=f"{m[3]} {m[4]}" if m[3] else m[4], name=m[5], cells=m[6].split(), pts=float(m[7])) for m in pat.finditer(t)]
    out = []
    for d in "AB":
        rs = [r for r in rows if r["div"] == d]
        assert len(rs) == 6, (d, len(rs))
        out.append(sailwave(slug, f"regiocup-zuid-2004-0418-slalom-divisie-{d.lower()}", f"Divisie {d}", f"Divisie {d} Fleet", rs, [f"R{i}" for i in range(1, 9)], 2, [f"Gepubliceerd in het nieuwsbericht, divisie {d}."] + (["In race 2 staat plaats 5 in de bron bij twee riders (Jurgen Piessens en Ko de Visser); zo overgenomen, de gepubliceerde totalen kloppen ermee."] if d == "A" else []),
                            re.search(rf"Divisie {d} Fleet - Sailed: 8 Discards: 2 Ratings: None", t)[0], method="BeautifulSoup: de tekst van het bericht, regel voor regel", shared=d == "A"))
    return out


def build_rc_zuid_2004():
    slug, t = "regiocup-zuid-2004", text_of("regiocup-zuid-2004")
    t = t[t.index("Einduitslag Regiocup Zuid 2004"):t.index("Results Regiocup Noord")]
    out = []
    for d, n in (("A", 7), ("B", 10)):
        rs = re.findall(rf"(\d+)(?:st|nd|rd|th) Divisie {d} ((?:NED|BEL|GER|zw| )+\d+) (.+?)(?= \d+(?:st|nd|rd|th) Divisie| Divisie B Fleet|\s*$)", t)
        es = [{"rank": int(a), "person": None, "sail": clean(b), **named(c, tidy(c)), "total": None, "net": None} for a, b, c in rs]
        assert len(es) == n, (d, [e["name"] for e in es])
        out.append(doc(slug, f"regiocup-zuid-2004-slalom-divisie-{d.lower()}", f"Divisie {d}", f"Divisie {d} Fleet", es, {"type": "fleet_racing", "season_standings": True, "races": [], "discards": 6, "races_to_count": 18,
                       "scoring_system": "niet gepubliceerd (24 races, 6 weglatingen)", "points_per_race_published": False, "ranking_only": True}, "BeautifulSoup: de tekst van de pagina", [f"{n} riders", rank_check(es), dup_check(es)],
                       [f"Gepubliceerd als 'Regiocup Zuid 2004 - Eind stand 2004', 'Divisie {d} Fleet - Sailed: 24 Discards: 6': alleen plaats, zeilnummer en naam.", "Zeilnummers met 'zw' zijn kennelijk nummers van de vereniging (ZuidWestZeven)."]))
    return out


def build_rc_zuid_2007():
    slug, t = "regiocup-zuid-2007", text_of("regiocup-zuid-2007")
    t = t[t.index("Regiocup 2007 Dagklassement 3 April"):t.index("Einduitslag Regiocup Midden 2006")]
    pat = re.compile(r"(\d+) (golden|silver) (NED|GER|BEL|zw) (H?\d+) (.+?) ((?:" + CODE + r" ){4})(\d+\.\d\d)")
    rows = [dict(rank=int(m[1]), fl=m[2], nationality=None if m[3] == "zw" else m[3], sail=f"{m[3]} {m[4]}", name=m[5], tidy=tidy(m[5]), cells=m[6].split(), pts=float(m[7])) for m in pat.finditer(t)]
    for r in rows:
        if not re.search(r"[A-Za-z]", r["name"]): r["tidy"] = f"Onbekend (zeilnummer {r['sail']})"; r["unlinked"] = "geen naam in de bron"
    out = []
    for f, n, cls, cs in (("golden", 10, "Gold fleet", "gold"), ("silver", 6, "Silver fleet", "zilver")):
        rs = [r for r in rows if r["fl"] == f]
        assert len(rs) == n, (f, len(rs))
        notes = [f"Gepubliceerd als 'Regiocup 2007 Dagklassement 3 April', '{f} Fleet'. De discipline staat niet in de bron.", "Zeilnummers met 'zw' zijn kennelijk nummers van de vereniging (ZuidWestZeven)."]
        if f == "golden": notes.append("Bij GER 99 (plaats 5) staan in de bron vraagtekens in plaats van een naam; niet aan een rider gekoppeld.")
        out.append(sailwave(slug, f"regiocup-zuid-2007-{cs}", cls, f"{f} Fleet", rs, [f"R{i}" for i in range(1, 5)], 1, notes, re.search(f + r" Fleet - Sailed: 4 Discards: 1 Ratings: None", t)[0],
                            method="BeautifulSoup: de tekst van de pagina, regel voor regel", fleet="gold" if f == "golden" else "silver"))
    return out


def build_rc_midden_2008():
    slug, entries, full = "regiocup-midden-2008-0427", [], []
    races = ["R2", "R3", "R4", "R5", "R6"]
    for r in rows_of(slug):
        if len(r) != 13 or not re.match(r"^\d+(st|nd|rd|th)$", r[0]): continue
        cells = [(c.strip("()"), c.startswith("(")) for c in r[6:11]]
        p = [None if c.isalpha() else float(c) for c, _ in cells]
        e = {"rank": int(re.match(r"\d+", r[0])[0]), "person": None, "sail": f"{r[3]} {r[4]}", "name": r[2], "nationality": r[3], "category": r[1], "division": None, **({"club": r[5]} if r[5] else {}),
             "points": p, "race_remarks": {rc: c for rc, (c, _) in zip(races, cells) if c.isalpha()}, "discarded": [k for k, (_, d) in enumerate(cells, 1) if d], "total": float(r[11]), "net": float(r[12])}
        entries.append(e); full.append([31.0 if v is None else v for v in p])
    assert len(entries) == 30
    return [doc(slug, "regiocup-midden-2008-0427-course-overall", "Overall", "RegioCup Midden - Overall", entries,
                {"type": "fleet_racing", "races": races, "discards": 1, "races_to_count": 4, "code_points": 31.0, "code_points_published": False, "code_points_basis": "afgeleid uit de gepubliceerde totalen (30 inschrijvingen + 1)",
                 "scoring_system": "RRS 2004 - 2008 incl. B8.8 (Sailwave), zoals gepubliceerd: 'Sailed:5, Discards:1, To count:4, Entries:30'"}, "BeautifulSoup: de Sailwave-tabel, cel voor cel; '(x)' = weggelaten, letters = code",
                ["30 riders (bron: Entries 30)", rank_check(entries), net_check(entries), sum_check(entries, full, 1, "elke code = 31 punten, één weglating"), dup_check(entries)],
                ["Gepubliceerd als 'Sailwave results for RegioCup Midden - Overall'. De namen staan in de kolom Boat. De races heten in de bron R2 tot en met R6.", "Eén klassement over alle klassen; de klasse (Formula, Formula Youth, Techno293) staat in category."])]


def build_rc_noord_2009():
    slug, per = "regiocup-noord-2009", {}
    pat = re.compile(r"^(\d+) ?(Goldfleet|dame|jeugd|Silverfleet) ((?:(?:Ned|Ger|H) )?\d+(?: / X\d+)?|X\d+|a) (.+?) (\d+) (\d+) (\d+) ((?:\d+ ?){14})$")
    for ln in pdf_lines(slug):
        m = pat.match(ln)
        if not m: continue
        p = [float(x) for x in m[8].split()]
        assert len(p) == 14 and int(m[5]) + int(m[6]) == int(m[7]), ln
        s = re.sub(r"^(Ned|Ger) ", lambda k: k[1].upper() + " ", m[3])
        per.setdefault(m[2], []).append({"rank": int(m[1]), "person": None, **sail_of(s), **named(m[4], tidy(m[4])), "division": None, **({"gender": "female"} if m[2] == "dame" else {}), "points": p, "race_remarks": {}, "total": float(m[7]), "net": float(m[5])})
    assert {k: len(v) for k, v in per.items()} == {"Goldfleet": 19, "dame": 3, "jeugd": 4, "Silverfleet": 12}, {k: len(v) for k, v in per.items()}
    races, out = [f"R{i}" for i in range(1, 15)], []
    for k, (cs, cls, fleet) in {"Goldfleet": ("gold", "Gold fleet", "gold"), "Silverfleet": ("zilver", "Silver fleet", "silver"), "dame": ("dames", "Dames", None), "jeugd": ("jeugd", "Jeugd", None)}.items():
        es, gold = per[k], k == "Goldfleet"
        nores = [[18.0, 19.0]] * 7 + [19.0] * 7 if gold else [[11.0, 20.0]] * 7 + [20.0] * 7
        notes = [f"Gepubliceerd als 'Regio Cup Tjeukemeer, Totaal klassement', fleet '{k}' (plaats, fleet, zeilnummer, naam, totaal, aftrek, punten, race 1-14). In net staat de kolom 'totaal', in total de kolom 'punten' (voor de aftrek). Race 1 en 2 waren formula, race 3 tot en met 14 slalom.",
                 "De bron geeft geen statuscodes. " + ("18 = geen resultaat op de eerste dag, 19 = geen resultaat op de andere dag of niet aanwezig (afgeleid)." if gold else "11 = geen resultaat op de eerste dag, 20 = niet aanwezig of geen resultaat op de tweede dag (afgeleid).")]
        if not gold: notes.append("De silver fleet, de dames en de jeugd startten samen; de punten zijn de plaats in dat gezamenlijke veld, de rangschikking is per groep.")
        out.append(doc(slug, f"regiocup-noord-2009-{cs}", cls, k, es, {"type": "fleet_racing", "season_standings": True, "races": races, "discards": 3, "races_to_count": 11, "discards_marked": False, "no_result_points": nores, "scoring_system": "lage punten, punten = plaats"},
                       "pdfplumber: tekstregels van de pdf", [f"{len(es)} riders", rank_check(es), net_check(es), sum_check(es, [e["points"] for e in es], 3, "drie slechtste races weggelaten"), dup_check(es)], notes, gender="women" if k == "dame" else None, **({"fleet": fleet} if fleet else {})))
    return out


BUILDERS = [("nk-course-2002-0629", lambda: build_nvw("nk-course-2002-0629", "nk-2002-0629", "Weekendklassement Grevelingen", {"Formula (M)": 37, "Formula (F)": 3, "Techno": 9})),
            ("nk-course-2002-1012", lambda: build_nvw("nk-course-2002-1012", "nk-2002-1012", "Weekenduitslag 12-13 oktober 2002", {"Formula (M)": 36, "Formula (F)": 3, "Aloha": 1, "Techno": 9, "Longboard": 8})),
            ("nk-course-2003-0607", lambda: build_nvw("nk-course-2003-0607", "nk-2003-0607", "Uitslag ONK 7 juni 2003", {"Formula": 37, "Formula (Youth)": 8, "Longboard": 2})),
            ("nk-course-2003-0705", lambda: build_nvw("nk-course-2003-0705", "nk-2003-0705", "Uitslag Hargen (5-6 juli)", {"Formula": 29, "Formula (Youth)": 2}, skip=("Formula (Youth)",))),
            ("almere-marathon-2003", build_marathon), ("gooimeer-funcup-2002", build_gfc_2002), ("gooimeer-funcup-2003-0621", build_gfc_2003), ("zuid-holland-windsurfing-2002", build_zhw), ("nk-course-2006", build_nk_2006),
            ("nk-slalom-2009", build_slalom_2009), ("the-real-trip-2002", build_rt_2002), ("the-real-trip-2004", build_rt_2004), ("the-real-trip-2008", build_rt_2008), ("the-mission-2004", build_mission),
            ("2-uren-van-alphen-2006", build_uva_2006), ("regiocup-midden-2004", build_rc_midden_2004), ("regiocup-midden-2004-0403", build_rc_midden_0403), ("regiocup-noord-2004-0418", build_rc_noord_0418),
            ("regiocup-noord-2004-tjeukemeer", build_rc_noord_2004), ("regiocup-zuid-2004-0418", build_rc_zuid_0418), ("regiocup-zuid-2004", build_rc_zuid_2004), ("regiocup-zuid-2007", build_rc_zuid_2007),
            ("regiocup-midden-2008-0427", build_rc_midden_2008), ("regiocup-noord-2009", build_rc_noord_2009)] + [(s, lambda s=s: build_hws(s)) for s in HWS_DAYS]


# ---------------------------------------------------------------- day <-> season, sources, event.json
SEASON = {"gooimeer-funcup-2002-0615-course-overall": ("gooimeer-funcup-2002-course-overall", None), "gooimeer-funcup-2002-0622-course-overall": ("gooimeer-funcup-2002-course-overall", "Michel Bouwman heeft in de daguitslag in race 5 geen resultaat (18 punten) en in de totaalstand plaats 9; kennelijk is hij later toegevoegd.")}


def season_links(results):
    have = {**S.results_by_id(), **{r["id"]: r for r in results}}
    out = []
    for stop, (sid, why) in SEASON.items():
        m = S.find_mapping(have[stop], have[sid], min_equal=0.9)
        assert m, f"geen koppeling gevonden voor {stop}"
        n, eq, tot, diffs = S.compare(have[stop], have[sid], m[0])
        assert not diffs or why, (stop, diffs)
        out.append({"stop": stop, "season": sid, "races": m[0], "riders": n, "cells_equal": eq, "cells": tot, **({"known_differences": diffs, "toelichting": why} if diffs else {})})
    a, b, mp = have["regiocup-midden-2008-0427-course-overall"], have["regiocup-midden-2008-course-overall"], {"R4": "R2", "R5": "R3", "R6": "R4"}      # R2 and R3 of the day do not count
    n, eq, tot, diffs = S.compare(a, b, mp)
    assert not diffs, diffs
    out.append({"stop": a["id"], "season": b["id"], "races": mp, "riders": n, "cells_equal": eq, "cells": tot})
    a, b = have["lowlandcup-2006-course-formula-gold"], have["nk-2006-course-formula"]
    mp = {x: x for x in a["format"]["races"]}
    n, eq, tot, diffs = S.compare(a, b, mp)
    assert eq / tot > 0.85 and not any("Konstapel" in d for d in diffs), (eq, tot, diffs)
    out.append({"stop": a["id"], "season": b["id"], "races": mp, "riders": n, "cells_equal": eq, "cells": tot, "known_differences": diffs, "toelichting": D.KNOWN_2006})
    return out


def register_sources(dry, results):
    reg = A.load(); today = str(date.today()); moved = 0
    for slug, ev in EVENTS.items():
        for k, fname in enumerate(ev["files"]):
            f, dest = INBOX / fname, dest_of(slug, fname)
            if dry: print(f"(dry-run) {Path(fname).name[:70]} -> {rel(dest.parent)}"); continue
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
            it.update({"type": {".pdf": "pdf", ".xls": "xls"}.get(dest.suffix, "html"), "status": "verwerkt", "updated": today, "scope": "nl", "channel": "los", "kind": "uitslag", "sha256": h, "archived": rel(dest),
                       "url": url_of(slug, k), "notes": "bronnenonderzoek december 2026; verwerkt met tools/import_wayback_ronde3.py",
                       "outputs": sorted(f"{rel(ev_dir(r['_slug']))}/uitslagen/{r['id']}.json" for r in results if owner(r["_slug"])[0] == slug)})
    if not dry: A.save(reg)
    return moved


def event_doc(slug, rs):
    ev = EVENTS[slug]
    f = ev_dir(slug) / "event.json"
    old = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
    mine = [r["id"] for r in rs]
    if ev.get("existing"):                                             # event of another importer: only add the result and the notes
        assert old, slug
        notes = [n for n in old["notes"] if n not in ev["notes"] and not n.startswith(ev.get("retire", ("\0",)))] + ev["notes"]
        return {**old, "classes": [c for c in old.get("classes", []) if c not in mine] + mine, "notes": notes, **({"name_published": ev["name_published"]} if ev.get("name_published") else {})}
    return {**old, "event_slug": slug, "scope": "nl", "name": ev["name"], "series": ev["series"], "year": ev["year"], "stop_number": ev.get("stop_number"), "stops_known": None,
            "date": ev["date"], "date_end": ev["date_end"], "location": ev["location"], "discipline": ev["discipline"], "classes": mine, "metadata_sources": ev.get("meta", []),
            "notes": ["Uitslag gevonden in het bronnenonderzoek van december 2026 (docs/bronnenonderzoek.md)."] + ev["notes"], **({"organizer": ev["organizer"]} if ev.get("organizer") else {}),
            **({"participants_reported": ev["participants_reported"]} if ev.get("participants_reported") else {})}


def main():
    assert L.SRC == K.SRC == SRC, (L.SRC, K.SRC)                       # otherwise link_people manages the proposals of another importer
    ap = argparse.ArgumentParser(); ap.add_argument("--dry-run", action="store_true"); a = ap.parse_args()
    results, report = [], []
    for slug, fn in BUILDERS:
        for r in fn():
            r["_slug"] = next(s for s in EVENTS if (EVENTS[s]["name"], EVENTS[s]["date"]) == (r["event"]["name"], r["event"]["date"]))
            for e in counting.uncounted(r): e["counted"] = False
            if re.search("AFWIJKING|DUBBEL|anders:|niet onder dezelfde|behalve", r["source"]["verified"]): report.append(f"LET OP {r['id']}: {r['source']['verified']}")
            results.append(r)
    per_event = {}
    for r in results: per_event.setdefault(r["_slug"], []).append(r)
    assert set(per_event) == set(EVENTS), set(EVENTS) ^ set(per_event)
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
                      "meldingen": report, "bronnen_verplaatst": moved, "koppeling_dag_seizoen": [{k: v for k, v in l.items() if k != "known_differences"} for l in links], "koppelen": counts, "gekoppeld_op": log,
                      "voorstellen": [(x["people"], x.get("reason")) for x in pend + extra]}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
