#!/usr/bin/env python3
"""Newer results found in the source research of December 2026 (docs/bronnenonderzoek.md), batch 5b, second load:

- Holland Windsurfing Serie 2026: the final standing, stop 4 (Oostvoorne) and stop 5 (Leidschendam) (hollandwindsurfing.nl); Holland Windsurfing Serie 2025:
  four stops (manage2sail).
- Windsurfer LT Jaarprijs 2026: stop 4 (Oostvoorne) and the standing after four stops. NK Windsurfer LT Long Distance 2026 (manage2sail).
- Surf Safari 2026, IJspegel Trofee 2025 (manage2sail), Sneekweek 2025 (one class) and 2026, Kleine Sneekweek 2023 and 2024.
- Dutch Youth Regatta 2009, 2010 and 2014 (Techno 293) and 2015 (RS:X Youth), from the Wayback Machine.
- North Sea Cup 2012 (RS:X, Raceboard, Techno 293) and 2014 (Bic Techno), NK Slalom 2017 Lelystad, all from Common Crawl.
- Windsurfer LT Jaarprijs 2023, Giesbeek (Wayback Machine). The pdf holds the body weight: the original goes to local-only/ and the weight is not copied.
- NK Wave 2016 and 2017 and NK Freestyle 2017 (Common Crawl). 2017: places only (format type 'placings').
- NK Course 2004 Grevelingen: the list of the NVW (Formula and Formula Experience apart) replaces the mixed list of Adri Keet's homepage.

manage2sail: only the public data that the event page itself loads. Its robots.txt forbids the search and the downloads of documents: do not use those.
The raw data holds the place of residence of the riders and goes to local-only/; that value is not copied.

Repeatable: python3 tools/import_web_ronde4.py [--dry-run]
"""
import argparse, json, os, re, sys
from datetime import date
from pathlib import Path

import pdfplumber
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import archive as A
import counting
import import_los as L
import import_keet as K
import import_lt as LT
import import_dagen as D                     # before SRC below: these imports set L.SRC/K.SRC to their own name
import import_web_ronde2 as W
import import_wayback_ronde3 as R
import seizoen as S

SRC = "import_web_ronde4"
L.SRC = SRC
K.SRC = SRC
RECEIVED = RETRIEVED = "2026-12-07"
INBOX = ROOT / "inbox/los/bronnenonderzoek-2026-12-05"
rel, sha, clean, norm = L.rel, L.sha, L.clean, L.norm
named, dup_check, rank_check, net_check, sum_check = R.named, R.dup_check, R.rank_check, R.net_check, R.sum_check

WEB, CC, M2 = "web/", "commoncrawl/", "m2s/manage2sail-"
HW = "Holland Windsurfing Serie"
KWS = "Koninklijke Watersport Sneek (KWS)"
LTN = "Windsurfer LT Nederland"
NVW = R.NVW
HWS_NEWS = {"name": "hollandwindsurfing.nl: 'Wedstrijd wordt niet verplaatst' (24 oktober 2026)", "url": "https://hollandwindsurfing.nl/",
            "used_for": "de finale in Dordrecht (25 oktober) ging niet door: 'De huidige stand is daarmee ook de definitieve eindstand.'"}
M2_NOTE = "Gegevens van manage2sail.com (de openbare uitslag bij de wedstrijd). De woonplaats die daarin staat is niet overgenomen; het ruwe bestand staat daarom in local-only/ en niet in git."


def hws25(n, d, place, org, code, classes, notes=()):
    return dict(year=2025, series=HW, discipline="course_race", name=f"{HW} 2025, {place}", stop_number=n, date=d, date_end=None, location=place, organizer=org,
                files=[(f"{M2}{code}-{c}.json", True) for c in classes],
                notes=[f"Gepubliceerd als '2025 HWS {n}' op manage2sail.com. Plaats volgens de organiserende vereniging.", *notes])


def dyr(year, d, end, page, private, meta, notes):
    return dict(year=year, series="Dutch Youth Regatta", discipline="course_race", name=f"Dutch Youth Regatta {year}", date=d, date_end=end, location="Workum", organizer="Stichting Dutch Youth Regatta",
                files=[("wayback/" + page, private)], meta=meta, notes=["Internationale jeugdzeilwedstrijd op het IJsselmeer bij Workum, met zeilboten en windsurfers. Alleen de windsurfklassen zijn opgenomen.", *notes])


# files: (path in the research folder, private, address if there is no .txt beside the file). private: the original goes to local-only/
EVENTS = {
    "holland-windsurfing-serie-2026": dict(year=2026, series=HW, discipline="course_race", name=f"{HW} 2026", date=None, date_end=None, location=None, organizer="Holland Windsurfing",
        files=[(WEB + "HWS-Tussenstand-na-5-races-per-klasse.pdf", False)], meta=[HWS_NEWS],
        notes=["Eindstand van 2026. De pdf heet nog 'Tussenstand na 5 races' (21 oktober 2026), maar de zesde en laatste wedstrijd (Dordrecht, 25 oktober) ging niet door. Holland Windsurfing schreef op 24 oktober: 'De huidige stand is daarmee ook de definitieve eindstand.'",
               "Er is ook een stand met alle klassen door elkaar (80 riders); die is niet opgenomen, omdat dezelfde riders al in hun eigen klasse staan."]),
    "holland-windsurfing-serie-2026-0628": dict(year=2026, series=HW, discipline="course_race", name=f"{HW} 2026, Oostvoorne", stop_number=4, date="2026-06-28", date_end=None, location="Oostvoorne",
        organizer="Voornse Wind Surf Vereniging (VWSV)", files=[(WEB + "20260628_HWS-04.pdf", True)],
        notes=["De Windsurfer-klasse van deze dag voer samen met de Windsurfer LT Jaarprijs: dezelfde races en dezelfde uitslag. Die staat één keer in het archief, bij windsurfer-lt-jaarprijs-2026-0628.",
               "In de pdf staan ook een lijst met alle klassen door elkaar (14 riders) en een lijst 'Dames' (2 riders uit verschillende klassen); die zijn niet opgenomen.",
               "Het lichaamsgewicht dat in de pdf achter de namen van de Windsurfer LT-riders staat is niet overgenomen; het origineel staat daarom in local-only/ en niet in git."]),
    "holland-windsurfing-serie-2026-0913": dict(year=2026, series=HW, discipline="course_race", name=f"{HW} 2026, Leidschendam", stop_number=5, date="2026-09-13", date_end=None, location="Leidschendam",
        organizer="Windsurf Vereniging Vlietland (WSVV)", files=[(WEB + "20260913_HWS_Leidschendam-Vlietland.pdf", False)],
        notes=["In de eindstand is dit 'HWS 5 Leidschendam'; in een nieuwsbericht heet de wedstrijd 'HWS-6'.",
               "Op de tweede pagina staat een lijst met alle klassen door elkaar (21 riders); die is niet opgenomen. Volgens die lijst waren er ook vier iQFOiL-riders ingeschreven, met in alle races DNC."]),
    "holland-windsurfing-serie-2025-0601": hws25(4, "2025-06-01", "Delft", "Windsurfing Delft Plané (WSD Plané)", "2025HWS40", ["division-ii-a", "division-ii-c", "open-windsurf-board", "raceboard", "techno293", "windsurfer"]),
    "holland-windsurfing-serie-2025-0622": hws25(6, "2025-06-22", "Oostvoorne", "Voornse Wind Surf Vereniging (VWSV)", "2025HWS6", ["division-ii-a-max-6-8m2", "division-ii-c-max-9-5m2", "iqfoil", "raceboard", "windsurfer"]),
    "holland-windsurfing-serie-2025-0921": hws25(7, "2025-09-21", "Dordrecht", "Surf Vereniging Windkracht (SVW)", "2025HWS7", ["raceboard"], ["Op manage2sail staat alleen van de klasse Raceboard een uitslag."]),
    "holland-windsurfing-serie-2025-1026": hws25(8, "2025-10-26", "Leidschendam", "Windsurf Vereniging Vlietland (WSVV)", "2025HWS8", ["raceboard"], ["Op manage2sail staat alleen van de klasse Raceboard een uitslag."]),
    "windsurfer-lt-jaarprijs-2026": dict(year=2026, series="Windsurfer LT Jaarprijs", discipline="course_race", name="Windsurfer LT Jaarprijs 2026", date=None, date_end=None, location=None, organizer=LTN,
        files=[(WEB + "Jaarprijs-tussenstand-na-4-races.pdf", True)],
        notes=["TUSSENSTAND na vier van de zes wedstrijddagen (pdf van 1 juli 2026 op hollandwindsurfing.nl). De eindstand van 2026 is nog niet gevonden.",
               "Het lichaamsgewicht dat in de pdf achter de namen staat is niet overgenomen; het origineel staat daarom in local-only/ en niet in git."]),
    "windsurfer-lt-jaarprijs-2026-0628": dict(year=2026, series="Windsurfer LT Jaarprijs", discipline="course_race", name="Windsurfer LT Jaarprijs 2026, Oostvoorne", stop_number=4, date="2026-06-28", date_end=None,
        location="Oostvoorne", organizer=LTN, files=[(WEB + "_dl_36da3e50_Uitslag-Oostvoorne.pdf", True, "https://hollandwindsurfing.nl/wp-content/uploads/2026/07/Uitslag-Oostvoorne.pdf")],
        notes=["Vierde wedstrijddag van de Windsurfer LT Jaarprijs 2026, samen met stop 4 van de Holland Windsurfing Serie (holland-windsurfing-serie-2026-0628). De overall-uitslag telde daar voor de klasse Windsurfer.",
               "Dit is de verbeterde uitslag van 1 juli 2026. In de eerste versie (28 juni) ontbrak Jelle de Kruijk, die later is toegevoegd.",
               "De races van deze dag tellen ook mee in het jaarklassement windsurfer-lt-jaarprijs-2026; welke races dat zijn staat in data/seizoen_dagen.json.",
               "Het lichaamsgewicht dat in de pdf achter de namen staat is niet overgenomen; het origineel staat daarom in local-only/ en niet in git."]),
    "nk-windsurfer-lt-long-distance-2026": dict(year=2026, series="NK Windsurfer LT Long Distance", discipline="long_distance", name="NK Windsurfer LT Long Distance 2026", date="2026-10-17", date_end=None,
        location="Grevelingenmeer", organizer=LTN, files=[(M2 + "2026-ODCWindsurferLongDistance-windsurfer.json", True)],
        meta=[{"name": "hollandwindsurfing.nl: 'Open Nederlands Kampioenschap Windsurfer Marathon' (19 september 2026)", "url": "https://hollandwindsurfing.nl/", "used_for": "plaats: het Grevelingenmeer, 17 oktober 2026"}],
        notes=["Gepubliceerd als 'Open Dutch Championship Windsurfer Long Distance 2026' op manage2sail.com; ook aangekondigd als ONK Windsurfer Marathon.",
               "Dit is het kampioenschap van de Windsurfer-klasse. Het gewone NK Long Distance is meestal de Ronde om Texel (zie ronde-om-texel-2026)."]),
    "surf-safari-2026": dict(year=2026, series="Surf Safari", discipline="course_race", name="Surf Safari 2026", date="2026-06-07", date_end=None, location="Beekse Bergen, Hilvarenbeek",
        organizer="Windsurfclub Beekse Bergen (WSCBB)", files=[(WEB + "20260714_Surfari.pdf", False)], name_published="2026 HWS Classic - Surf Safari",
        notes=["Gepubliceerd als 'Surfari' op hollandwindsurfing.nl; op manage2sail heet de wedstrijd '2026 HWS Classic - Surf Safari' (7 juni 2026). Het is een losse wedstrijd die niet meetelt voor de Holland Windsurfing Serie.",
               "Alle klassen voeren samen. De overall-uitslag is de hoofduitslag; de klassen, de dames en de jeugd zijn deelklassementen daarvan."]),
    "ijspegel-trofee-2025": dict(year=2025, series="IJspegel Trofee", discipline="course_race", name="IJspegel Trofee 2025", date="2025-11-16", date_end=None, location="Ter Aar", organizer="Surfclub Ter Aar (STA)",
        files=[(f"{M2}2025-ijspegel-{c}.json", True) for c in ("division-ii-c-9-5m2", "foil", "raceboard-9-5m2", "techno293", "windsurfer")], name_published="2025 HWS Classic - IJSSPEGEL TROFEE",
        notes=["Gepubliceerd als '2025 HWS Classic - IJSSPEGEL TROFEE' op manage2sail.com."]),
    "sneekweek-2025": dict(year=2025, series="Sneekweek", discipline="course_race", name="Sneekweek 2025", date=None, location="Sneekermeer, Sneek", existing=True,
        files=[(WEB + "2025-Sneekweek-LT-vanaf80.html", False)], notes=[]),
    "sneekweek-2026": dict(year=2026, series="Sneekweek", discipline="course_race", name="Sneekweek 2026", date=None, date_end=None, location="Sneekermeer, Sneek", organizer=KWS,
        files=[(WEB + f"2026-Sneekweek-LT-{c}.html", False) for c in ("heavyweight", "lightweight", "dames")], notes=list(W.SNEEK_NOTES)),
    "kleine-sneekweek-2023": dict(year=2023, series="Kleine Sneekweek", discipline="course_race", name="Kleine Sneekweek 2023", date=None, date_end=None, location="Sneekermeer, Sneek", organizer=KWS,
        files=[(WEB + "2023-KleineSneekweek-LT.html", False)],
        notes=["De Kleine Sneekweek is het zeilweekend van de KWS in mei. De dag van de race staat niet in de bron; de uitslag is bijgewerkt op zondag 21 mei 2023.", "Er is één race gevaren."]),
    "kleine-sneekweek-2024": dict(year=2024, series="Kleine Sneekweek", discipline="course_race", name="Kleine Sneekweek 2024", date=None, date_end=None, location="Sneekermeer, Sneek", organizer=KWS,
        files=[(WEB + "2024-KleineSneekweek-LT-85-2.html", False)],
        notes=["De Kleine Sneekweek is het zeilweekend van de KWS in mei. De dag van de race staat niet in de bron; de uitslag is bijgewerkt op donderdag 9 mei 2024 (Hemelvaartsdag).", "Er is één race gevaren.",
               "De pagina 'Windsurfer LT < 85 kg' van 2024 toont dezelfde uitslag als die van de klasse boven 85 kg. De uitslag van de klasse tot 85 kg ontbreekt dus."]),
    "north-sea-cup-2012": dict(year=2012, series="North Sea Cup", discipline="course_race", name="North Sea Cup 2012", date="2012-04-28", location="Grevelingendam", existing=True,
        retire=("Alleen de klasse Formula Windsurfing is aangeleverd",),
        files=[(CC + "org_raceboard/raceboard.org_wp-content_uploads_sites_3_2022_02_2012_RB-NOrth-Sea-Cup-NED.pdf", True), (CC + "org_techno293/techno293.org_wp-content_uploads_sites_2_2022_02_2012_North-Sea-Cup_NED.pdf", True)],
        notes=["De klassen RS:X, Raceboard en Techno 293 komen van de sites van de internationale Raceboard- en Techno 293-klasse (tools/import_web_ronde4.py, december 2026). De geboortejaren in die bestanden zijn niet overgenomen; de originelen staan daarom in local-only/ en niet in git."]),
    "north-sea-cup-2014": dict(year=2014, series="North Sea Cup", discipline="course_race", name="North Sea Cup 2014", date="2014-04-05", location="Grevelingendam", existing=True,
        retire=("Alleen de Formula-uitslag is aangeleverd",),
        files=[(CC + "org_techno293/techno293.org_wp-content_uploads_sites_2_2022_02_2014_NOrth-Sea-Cup-NED.pdf", False)],
        notes=["De klasse Bic Techno komt van de site van de internationale Techno 293-klasse (tools/import_web_ronde4.py, december 2026)."]),
    "dutch-youth-regatta-2009": dyr(2009, "2009-05-21", "2009-05-24", "20090531021426_www.dutchyouthregatta.org_80_index.php_page_22_r_klasse_r_techno_lan_uk", False,
        [{"name": "International Windsurfing Association: 'Dutch Youth Regatta 2009' (26 mei 2009)", "url": "https://internationalwindsurfing.com/2009/05/26/dutch-youth-regatta-2009/", "used_for": "plaats, vier wedstrijddagen en de eerste dag (21 mei)"}],
        ["De uitslag is bijgewerkt op zondag 24 mei 2009, 17:45. Race 8 staat niet in de tabel. Het was de eerste keer dat de Techno 293 meedeed."]),
    "dutch-youth-regatta-2010": dyr(2010, "2010-05-13", "2010-05-16", "20100522010903_www.dutchyouthregatta.org_80_index.php_page_115_lan_du_id_14", True,
        [{"name": "wedstrijdsurfen.nl: kalender 2010 (bewaard op 6 februari 2010)", "url": "https://web.archive.org/web/20100206211850/http://www.wedstrijdsurfen.nl:80/downloads/2010/kalender/index.htm", "used_for": "datum en plaats (planning)"}],
        ["De woonplaatsen in de bron zijn niet overgenomen; het origineel staat daarom in local-only/ en niet in git."]),
    "dutch-youth-regatta-2014": dyr(2014, "2014-05-29", "2014-06-01", "20150109153608_dutchyouthregatta.org_80_index.php_page_115_lan_du_id_54", False,
        [{"name": "Techno 293-klasse: 'Strong winds at Dutch Youth Regatta 2013' (17 mei 2013)", "url": "https://techno293.org/2013/05/17/strong-winds-at-dutch-youth-regatta-2013/", "used_for": "datum en plaats van de editie van 2014 (aankondiging)"}],
        ["Er voeren ook RS:X Youth-riders; de uitslag van die klasse is niet bewaard."]),
    "dutch-youth-regatta-2015": dyr(2015, "2015-05-14", "2015-05-17", "20160420081939_www.dutchyouthregatta.org_80_Results_Results-2015_Results-2015-RSX-Youth", False,
        [{"name": "wedstrijdsurfen.nl: kalender, 'NK BIC Techno' (bewaard op 3 juni 2016)", "url": "https://web.archive.org/web/20160603194422/http://www.wedstrijdsurfen.nl/kalender/nk-bic-techno/", "used_for": "datum en plaats (14-17 mei 2015, Workum, tijdens de Dutch Youth Regatta)"}],
        ["De klasse Techno 293 was dit jaar het NK en staat bij nk-techno-293-2015."]),
    "nk-slalom-2017-0604": dict(year=2017, series="NK Slalom", discipline="slalom", name="NK Slalom 2017, Lelystad", date="2017-06-04", date_end=None, location="Lelystad", organizer=NVW,
        files=[(CC + "nl_wedstrijdsurfen/wedstrijdsurfen.nl_sacha_wp-content_uploads_2017_06_Result-Lelystad-2017.pdf", False)],
        notes=["Gepubliceerd als 'NK SLALOM - PROVESIONAL RESULTS JUNE 4TH 2017' [sic] op wedstrijdsurfen.nl; het bestand heet 'Result-Lelystad-2017'.",
               "De vier eliminaties zijn de eerste vier van het NK Slalom 2017 (nk-slalom-2017): dezelfde punten, op drie na. Mack van der Eerenbeemt, Bart Snippert en Erwin van Logchem hebben hier in eliminatie 4 plaats 28, 29 en 30 en in de eindstand geen resultaat. Een latere verbeterde uitslag van deze dag is niet gevonden."]),
    "windsurfer-lt-jaarprijs-2023-0402": dict(year=2023, series="Windsurfer LT Jaarprijs", discipline="course_race", name="Windsurfer LT Jaarprijs 2023, Giesbeek", stop_number=1, date="2023-04-02", date_end=None,
        location="Giesbeek", organizer=LTN, files=[("wayback/20240706113311_erclass.nl_wp-content_uploads_2023_04_LT01-Giesbeek-uitslagen-totaal-jaarklassement-V2.pdf", True)],
        meta=[{"name": "Windsurfer LT Nederland: Uitslagen 2023 (bewaard op 2 juni 2023)", "url": "https://web.archive.org/web/20230602113436/https://windsurferclass.nl/uitslagen/2023-2/", "used_for": "'Race 1 - 2 April 2023 - Giesbeek' met de link naar deze pdf"}],
        notes=["Eerste wedstrijddag van de Windsurfer LT Jaarprijs 2023. De andere dagen en de eindstand van 2023 zijn niet gevonden.",
               "Het lichaamsgewicht dat in de pdf staat is niet overgenomen; het origineel staat daarom in local-only/ en niet in git."]),
    "nk-wave-2016": dict(year=2016, series="NK Wave", discipline="wave", name="NK Wave 2016", date="2016-03-27", date_end=None, location="Zandvoort", organizer=NVW, name_published="ONK WAVE 2016",
        files=[(CC + "nl_wedstrijdsurfen/wedstrijdsurfen.nl_wp-content_uploads_2015_04_WAVE-result-27-03-16.pdf", False)],
        meta=[{"name": "NVW: Verslag wedstrijden 2016", "url": "https://www.wedstrijdsurfen.nl/wp-content/uploads/2016/11/2016-Verslag-wedstrijden-2016.pdf", "used_for": "plaats (Zandvoort), en dat alleen het eerste weekend gevaren kon worden; dezelfde eerste drie bij de heren en de dames"}],
        notes=["Gepubliceerd als 'ONK WAVE 2016 - RESULTS after 27-03-2016'. Volgens het jaarverslag van de NVW kon in 2016 alleen het eerste weekend gevaren worden, en zijn de eerste drie van het NK dezelfde als hier. Dit is dus ook de einduitslag."]),
    "nk-wave-2017": dict(year=2017, series="NK Wave", discipline="wave", name="NK Wave 2017", date=None, date_end=None, location="Hoek van Holland", organizer=NVW, name_published="NEDERLANDS KAMPIOENSCHAP WAVE 2017",
        files=[(CC + "nl_wedstrijdsurfen/wedstrijdsurfen.nl_wp-content_uploads_2017_11_Final-results-NK-Wave-2017.pdf", False)],
        meta=[{"name": "Continentseven: OnkWave 2017, Holland", "url": "https://www.continentseven.com/onkwave-2017-holland/", "used_for": "plaats: Hoek van Holland"}],
        notes=["De datum staat niet in de uitslag en is niet gevonden."]),
    "nk-freestyle-2017": dict(year=2017, series="NK Freestyle", discipline="freestyle", name="NK Freestyle 2017", date=None, date_end=None, location=None, organizer=NVW, name_published="UITSLAGEN NEDERLANDS KAMPIOENSCHAP FREESTYLE 2017",
        files=[(CC + "nl_wedstrijdsurfen/wedstrijdsurfen.nl_wp-content_uploads_2017_10_NK-uitslag-Freestyle-2017-.pdf", False)],
        notes=["Datum en plaats staan niet in de uitslag en zijn niet gevonden. De pdf staat op wedstrijdsurfen.nl in de map van oktober 2017."]),
    "nk-course-2004-0522": dict(year=2004, series="NK Course", discipline="course_race", name="NK Course 2004, Grevelingen", date="2004-05-22", location="Grevelingen", existing=True,
        retire=("Uitslag op de homepage van Adri Keet", "De pagina bevat ook het wedstrijdverslag van Adri Keet"),
        files=[("wayback/20050126221746_rfen.nl_80_wedstrijdsurfen_wedstrijdsurfen_FE_index.php_dx_100_ax_900_ix_42_tx_1_px_1_xx_1", False)], name_published="Uitslag Grevelingendam 22/23 mei",
        notes=["De uitslag komt van de site van de NVW ('Uitslag Grevelingendam 22/23 mei'), met Formula Windsurfing en Formula Experience apart.",
               "Eerst stond hier de lijst van de homepage van Adri Keet. Daarin stonden de twee klassen door elkaar (65 regels, Jelle Vermeulen twee keer) en waren sommige scores nog niet verbeterd. Die pagina blijft bewaard als bron, in local-only/ en niet in git, omdat er ook een wedstrijdverslag op staat."]),
}


# ---------------------------------------------------------------- files
def ev_dir(slug):
    return ROOT / "archive/nl" / str(EVENTS[slug]["year"]) / slug


def dest_of(slug, i=0):
    f = EVENTS[slug]["files"][i]
    name = Path(f[2]).name if len(f) > 2 else Path(f[0]).name
    if not re.search(r"\.(html?|pdf|json)$", name): name += ".html"           # saved page of a php site
    return (ROOT / "local-only/nl" / str(EVENTS[slug]["year"]) / slug if f[1] else ev_dir(slug)) / "bronnen" / name


def bron(slug, i=0):
    d = dest_of(slug, i)
    return d if d.exists() else INBOX / EVENTS[slug]["files"][i][0]


def url_of(slug, i=0):
    f = EVENTS[slug]["files"][i]
    if len(f) > 2: return f[2]
    line = Path(str(bron(slug, i)) + ".txt").read_text(encoding="utf-8").splitlines()[0]
    return next(w for w in line.split() if w.startswith("http"))


def origin(slug, i=0):
    f = EVENTS[slug]["files"][i]
    if f[0].startswith(M2): return f"Bron: {url_of(slug, i)} (opgehaald in december 2026)."
    if f[0].startswith(CC):
        crawl = Path(str(bron(slug, i)) + ".txt").read_text(encoding="utf-8").split()[1]
        return f"Bron: {url_of(slug, i)}, opgehaald uit Common Crawl ({crawl})."
    m = re.match(r"https://web\.archive\.org/web/(\d{4})(\d\d)(\d\d)\d+/(.+)$", url_of(slug, i))
    return f"Bron: bewaard in de Wayback Machine ({m[1]}-{m[2]}-{m[3]}), oorspronkelijk {m[4]}." if m else f"Bron: {url_of(slug, i)}."


def doc(slug, rid, cls, cls_pub, entries, fmt, method, checks, notes, equipment=None, gender=None, i=0, **extra):
    ev = EVENTS[slug]
    bad = [e["name"] for e in entries if re.search("[ÃÂ�]", e["name"])]
    assert not bad, (rid, bad)
    d = dest_of(slug, i)
    return {"schema_version": 1, "id": rid,
            "event": {"name": ev["name"], "scope": "nl", "series": ev["series"], "year": ev["year"], "stop_number": ev.get("stop_number"), "stops_known": None, "date": ev["date"],
                      "location": ev["location"], "discipline": ev["discipline"], "gender": gender, "class": cls, "class_label_published": cls_pub, "equipment": equipment},
            "format": fmt,
            "source": {"name": d.name, "url": url_of(slug, i), "file": rel(d), "type": {".pdf": "pdf", ".json": "json"}.get(d.suffix, "web"), "retrieved": RETRIEVED,
                       "method": method, "metadata_sources": ev.get("meta", []), "verified": "; ".join(checks)},
            "coverage": "complete", **extra, "notes": [origin(slug, i)] + list(notes), "entries": entries, "detail": {}}


# ---------------------------------------------------------------- names, sail numbers, checks
NAMES = {"Kunkeler Michel": "Michel Kunkeler", "Leverne van Wansum": "Leverne van Wanum", "Tim Vermaesenlutgert": "Tim Vermaesen", "Mees vd Berg": "Mees van de Berg",          # known riders, misspelled in the source
         "Jan de Keijzer": "Jari de Keijzer", "Bas van der Velde": "Bas van der Velden", "Guus Donna": "Guus Dona", "Pascale van Corbach": "Pascal van Corbach",
         "Jan Versluis": "Ian Versluis", "Wout Ringier": "Wout Lingier", "Matthijs Van't Hoff": "Matthijs van 't Hoff", "Aimee van 't Hoff": "Aimée van 't Hoff", "Aimée van't Hoff": "Aimée van 't Hoff",
         "Thibaut Joncheere": "Thibault Joncheere", "Mack van den Eerenbeemt": "Mack van der Eerenbeemt", "jan willem baan": "Jan Willem Baan"}
NO_SAIL = re.compile(r"^(?:NED 0|NON NONE|NED No number|BB XXX|- -|8 \.1|\+|[A-Z]+[a-z][A-Za-z]*)$")            # 'Ymke', 'RvdL': initials or a name, not a sail number
NO_CLUB = {"", "None", "helmond", "Oostvoorne", "Roermond", "Windsurfer"}                                       # a place of residence or a class instead of a club


def club_name(c):
    """'WSVDD, WSV DE DOORDRIJVERS' -> 'WSV de Doordrijvers'; 'De doodrijvers' is a typing error."""
    c = clean(c or "")
    if c in NO_CLUB: return None
    c = {"WSVDD, WSV DE DOORDRIJVERS": "WSV DE DOORDRIJVERS", "De doodrijvers": "De Doordrijvers", "De doordrijvers": "De Doordrijvers"}.get(c, c)
    if not c.isupper() or len(c) < 8: return c
    return " ".join(w if k == 0 and len(w) <= 3 else w.lower() if w in ("DE", "EN", "TER") else w.capitalize() for k, w in enumerate(c.split()))


def rider(pub, sail, club=None, gender=None):
    """Name in normal spelling, sail number or start number ('BIB 09', 'LYC 06' = number of the lycra), club and gender as the first fields of an entry."""
    name = W.title_name(clean(pub))
    name = " ".join(w.lower() if k and w in ("Van", "De", "Der", "Den", "Het", "Ten", "Ter") else w for k, w in enumerate(name.split()))
    name = NAMES.get(name, name)
    sail = clean(sail or "")
    e = {"rank": None, "person": None}
    m = re.match(r"^(?:BIB|LYC) (\d+|Bib)$", sail)
    if m: e.update(sail=None, sail_published=sail, **({"bib": m[1]} if m[1].isdigit() else {}))
    elif NO_SAIL.match(sail): e.update(sail=None, sail_published=sail)
    else:
        e["sail"] = sail or None
        n = re.match(r"^([A-Z]{3}) ?\d", sail)
        if n: e["nationality"] = n[1]
    e.update(named(clean(pub), name))
    if gender: e["gender"] = {"M": "male", "W": "female", "Male": "male", "Female": "female"}[gender]
    if club_name(club): e["club"] = club_name(club)
    return e


CELL = re.compile(r"^(\()?(\d+(?:\.\d+)?)(?: ([A-Z]{3}))?(\))?$")


def scored(cell):
    """'(9.0 DNC)' -> (9.0, 'DNC', True): the source gives the points of a code as well."""
    m = CELL.match(clean(cell))
    assert m and bool(m[1]) == bool(m[4]), cell
    return float(m[2]), m[3], bool(m[1])


def fill(e, rank, cells, races, total, net):
    e.update(rank=rank, points=[c[0] for c in cells], race_remarks={r: c[1] for r, c in zip(races, cells) if c[1]}, discarded=[k for k, c in enumerate(cells, 1) if c[2]], total=total, net=net)
    return e


def full_checks(entries, discards, expect=None):
    """Every cell has points: total, net and the discarded scores can be recomputed."""
    n = len(entries)
    assert expect in (None, n), (expect, n)
    bad = [e["name"] for e in entries if abs(sum(e["points"]) - e["total"]) > 0.01 or abs(sum(p for k, p in enumerate(e["points"], 1) if k not in e["discarded"]) - e["net"]) > 0.01]
    worst = [e["name"] for e in entries if len(e["discarded"]) != discards or sorted((e["points"][k - 1] for k in e["discarded"]), reverse=True) != sorted(e["points"], reverse=True)[:discards]]
    codes = sorted({p for e in entries for p, r in zip(e["points"], e["_races"]) if r in e["race_remarks"]})
    for e in entries: del e["_races"]
    return [f"{n} riders" + (f" (bron: Entries {expect})" if expect else ""), rank_check(entries), net_check(entries),
            "totaal en netto herrekend uit de racepunten: " + ("gelijk bij alle riders" if not bad else f"AFWIJKING: {bad}"),
            (f"{discards} weglating per rider, steeds de slechtste score" if discards else "geen weglatingen") if not worst else f"AFWIJKING weglatingen: {worst}",
            *([f"codes tellen {', '.join(f'{c:g}' for c in codes)} punten ({n} inschrijvingen + 1)" if codes == [n + 1.0] else f"AFWIJKING punten bij codes: {codes}"] if codes else []), dup_check(entries)]


def full_fmt(races, discards, system, **extra):
    return {"type": "fleet_racing", **extra, "races": races, "discards": discards, "races_to_count": len(races) - discards, "scoring_system": system, "code_points_published": True}


# ---------------------------------------------------------------- Holland Windsurfing: classes
HWS_CLS = [(r"Division-II A|DIV II A", "division-ii-a-max-6-8m2", "Division-II A (max. 6.8m2)", None), (r"Division-II C|DIV II C", "division-ii-c-max-9-5m2", "Division-II C (max. 9.5m2)", None),
           (r"Raceboard", "raceboard", "Raceboard", "raceboard"), (r"Techno", "techno-293", "Techno 293", "techno"), (r"iQFOiL|IQ Foil", "iqfoil", "iQFOiL", "foil"),
           (r"Open Windsurf Board", "open-windsurf-board", "Open Windsurf Board", None), (r"Windsurfer", "windsurfer", "Windsurfer", None)]


def hws_cls(pub):
    return next(c[1:] for c in HWS_CLS if re.search(c[0], pub))


def build_hws_2026():
    """Final standing per class: the place in every stop is the score."""
    slug = "holland-windsurfing-serie-2026"
    with pdfplumber.open(bron(slug)) as pdf:
        caps = re.findall(r"(Wind(?:Surfing|Foiling) \+ [^\n]+?) (?:\xef\xbb\xbf)?Class\n(Sailed: (\d+), Discards: (\d+), To count: \d+, Entries: (\d+), Scoring system: [^\n]+)", "\n".join(p.extract_text() for p in pdf.pages))
        rows = [[clean((c or "").replace("\xef\xbb\xbf", "")) for c in r] for p in pdf.pages for t in p.extract_tables() for r in t]
    head = next(r for r in rows if r[0] == "Rank")
    stops = [re.sub(r"^HWS ?\d ", "", clean(h)) for h in head[7:13]]
    assert stops == ["STA", "Reeuwijk", "WSCA", "Oostvoorne", "Leidschendam", "Dordrecht"], stops
    per = {}
    for r in rows:
        if r[0] == "Rank": continue
        per.setdefault(r[1], []).append(r)
    assert len(per) == len(caps) == 6, (list(per), caps)
    out = []
    for (pub, body), (cpub, cap, sailed, disc, n) in zip(per.items(), caps):
        assert pub == cpub, (pub, cpub)
        cols = [k for k in range(6) if any(r[7 + k] for r in body)]
        races = [stops[k] for k in cols]
        assert len(cols) == int(sailed) and len(body) == int(n) and not any(r[2] for r in body), (pub, cols, len(body))
        entries = []
        for r in body:
            e = rider(r[5], r[3], r[4], r[6])
            fill(e, int(re.match(r"\d+", r[0])[0]), [scored(r[7 + k]) for k in cols], races, float(r[13]), float(r[14]))
            e["_races"] = races; entries.append(e)
        order = [e["rank"] for e in entries]
        entries.sort(key=lambda e: e["rank"])
        cslug, cls, equip = hws_cls(pub)
        notes = [f"Gepubliceerd als 'Holland Windsurfing Serie Overall 2026 - {pub} Class' ('{cap}').",
                 "Per wedstrijddag telt de plaats in de eigen klasse. STA = Ter Aar (29 maart), WSCA = Aalsmeer. Codes tellen het aantal inschrijvingen + 1.",
                 "Namen staan in de bron met de achternaam in hoofdletters; in name in gewone schrijfwijze, de gepubliceerde naam in name_published."]
        if order != sorted(order): notes.append("De regels staan in de pdf niet precies op volgorde van plaats; hier wel.")
        if cslug == "windsurfer": notes.append("Oostvoorne: de plaats in de overall-uitslag van de Windsurfer LT Jaarprijs van die dag (windsurfer-lt-jaarprijs-2026-0628).")
        out.append(doc(slug, f"{slug}-course-{cslug}", cls, f"{pub} Class", entries, full_fmt(races, int(disc), f"Sailwave, zoals gepubliceerd: '{cap}'; punten = plaats per wedstrijddag", season_standings=True),
                       "pdfplumber: de tabellen van de Sailwave-pdf via de lijnen van de cellen; een tabel die op de volgende pagina doorloopt samengevoegd", full_checks(entries, int(disc), int(n)), notes, equipment=equip))
    return out


def build_hws_0913():
    slug = "holland-windsurfing-serie-2026-0913"
    with pdfplumber.open(bron(slug)) as pdf:
        rows = [[clean(c or "") for c in r] for t in pdf.pages[0].extract_tables() for r in t if any(clean(c or "") for c in r)]
    out, cur = [], None
    blocks = []
    for r in rows:
        if r[0].endswith(" Class"): cur = {"pub": r[0][:-6], "cap": None, "rows": []}; blocks.append(cur)
        elif r[0].startswith("Sailed:"): cur["cap"] = r[0]
        elif re.match(r"^\d+(st|nd|rd|th)$", r[0]): cur["rows"].append(r)
        else: assert r[0] == "Rank" or r[0].startswith("Results are final"), r
    for b in blocks:
        m = re.match(r"Sailed: 5, Discards: 1, To count: 4, Entries: (\d+), Scoring system: Appendix B$", b["cap"])
        races, entries = [f"R{k}" for k in range(1, 6)], []
        for r in b["rows"]:
            nm = next((c for c in r[4:6] if re.search(r" \([MW]\)$", c)), None) or r[4]
            g = re.match(r"^(.+) \(([MW])\)$", nm)
            club = next((c for c in r[4:6] if c not in (nm, "Male", "Female", "")), r[1])
            e = rider(g[1] if g else nm, r[3], club, g[2] if g else None)
            if e["name"] == "Lucien van Delst": e.update(sail=None, sail_published=r[3])                        # '1': no sail number, he sails with 67
            fill(e, int(re.match(r"\d+", r[0])[0]), [scored(c) for c in r[6:11]], races, float(r[11]), float(r[12]))
            e["_races"] = races; entries.append(e)
        cslug, cls, equip = hws_cls(b["pub"])
        out.append(doc(slug, f"{slug}-course-{cslug}", cls, f"{b['pub']} Class", entries, full_fmt(races, 1, f"Sailwave, zoals gepubliceerd: '{b['cap']}'"),
                       "pdfplumber: de tabel van de Sailwave-pdf via de lijnen van de cellen", full_checks(entries, 1, int(m[1])),
                       [f"Gepubliceerd als '{b['pub']} Class - Results are final as of 15:39 on September 13, 2026'.", "Achter de namen staat in de bron (M) of (W); dat staat hier in gender."], equipment=equip))
    assert [len(r["entries"]) for r in out] and {r["event"]["class"] for r in out} == {"Windsurfer", "Raceboard", "Division-II A (max. 6.8m2)", "Division-II C (max. 9.5m2)"}, [r["id"] for r in out]
    return out


# ---------------------------------------------------------------- ZW program: HWS Oostvoorne and the Windsurfer LT Jaarprijs
ZW_CODES = "Codes staan in de bron in kleine letters en zonder punten: in points staat null en de code (in hoofdletters) in race_remarks. Weggelaten scores zijn schuin doorgestreept."


def zw_result(slug, t, rid, cls, gender, equip, divisions, notes, i=0, season=False, names=False, **extra):
    if names:                                                          # HWS day: 'Jan Willem Baan, R' = class letter behind the name
        for r in t["rows"].values():
            m = re.match(r"^([^,]+), ([ACQR])$", r["naamcel"]); assert m, r["naamcel"]
            r["naamcel"] = m[1]
    entries = D.zw_dag_entries(t, divisions)
    for e in entries:
        x = rider(e["name"], e["sail"])
        for k in ("name", "name_published", "sail", "sail_published"):
            if k in x: e[k] = x[k]
    m = re.search(r"met (\d+) aftrekwedstrijd", " ".join(t["header"]))
    discards = int(m[1]) if m else 0
    chk, rule, dev = D.dag_checks(entries, t, discards)
    rrs = next(h for h in t["header"] if h.startswith("RRS"))
    fmt = {"type": "fleet_racing", **({"season_standings": True} if season else {}), "races": t["races"], "discards": discards, "scoring_system": f"{rrs} (ZW); codes volgens regel {rule[0]}: {rule[1]}", "code_points_published": False,
           "code_points_basis": "afgeleid: de regel die de gepubliceerde netto-scores verklaart; de bron toont bij een code geen punten. Alleen voor de controle gebruikt."}
    shown = [h for h in t["header"] if not h.startswith(("Punten houden", "RRS"))]
    notes = ["Gepubliceerd als '" + " - ".join(shown) + "' (ZW Zeilwedstrijden programma).", ZW_CODES, *notes]
    if dev:
        half = all(abs(abs(d["published"] - d["recomputed"]) % 0.5) < 0.01 for d in dev)
        for e in entries:
            if any(d["rider"] == e["name"] for d in dev): e["flag"] = "netto in de bron wijkt af van de som van de getoonde racepunten (zie notes)"
        notes.append("Afwijking in de bron, niet gecorrigeerd: bij " + ", ".join(f"{d['rider']} ({d['published']:g} gepubliceerd, {d['recomputed']:g} uit de racepunten)" for d in dev) + "."
                     + (" Een verschil van een half punt of een veelvoud daarvan hoort bij gedeelde plaatsen in een race; de bron toont dan het afgeronde getal." if half else ""))
    r = doc(slug, rid, cls, t["table"], entries, fmt, LT.ZW_METHOD.replace("; bij een tabel over twee pagina's zijn de rijen op 'Nr' samengevoegd", "; rijen in volgorde (gedeelde plaatsen mogelijk)"),
            chk, notes, equipment=equip, gender=gender, i=i, **extra)
    if dev: r["detail"]["deviations"] = dev
    return r


def build_hws_0628():
    slug = "holland-windsurfing-serie-2026-0628"
    T = {t["table"]: t for t in D.parse_zw_dag(bron(slug)) if t["table"].startswith("HWS / ")}
    out = []
    for pub, n in (("HWS / IQ Foil", 3), ("HWS / DIV II A", 4), ("HWS / DIV II C", 4), ("HWS / Raceboard", 6)):
        t = T[pub]; assert len(t["rows"]) == n
        cslug, cls, equip = hws_cls(pub)
        notes = []
        if pub == "HWS / DIV II A": notes.append("Race 2 staat niet in de tabel van deze klasse: alleen race 1, 3 en 4 tellen, zonder weglating.")
        r = zw_result(slug, t, f"{slug}-course-{cslug}", cls, None, equip, {}, notes, names=True)
        for e in r["entries"]: e["division"] = None
        out.append(r)
    for e in out[-1]["entries"]:
        if e["name"] == "Ramon van de Laar": e.update(sail=None, sail_published=e["sail"])                     # 'NED 1': no sail number ('NON NONE' in the final standing)
    return out


def zw_lt(slug, n_parts, season=False, notes=(), **extra):
    T = D.parse_zw_dag(bron(slug))
    key = lambda r: (f"{r['nat']} {r['sailno']}", clean(D.name_parts(r["naamcel"])["name"]))
    div = {key(r): D.part_of(t["table"])[1].upper() for t in T[1:] if D.part_of(t["table"])[1] in "abcd" for r in t["rows"].values()}
    oid, out = f"{slug}-course-overall", []
    for t in T:
        _, part, cls, gender = D.part_of(t["table"])
        sub = {} if part == "overall" else {"subranking_of": oid}
        nn = list(notes) + ["Het lichaamsgewicht achter de namen is niet overgenomen; de gewichtsklasse staat in division."]
        if sub: nn.append(f"Deelklassement van {oid}: dezelfde races, met de plaatsen per race opnieuw geteld binnen deze groep. Telt in het archief niet als extra start.")
        if len(t["races"]) < len(T[0]["races"]): nn.append(f"In deze tabel ontbreekt race {', '.join(r for r in T[0]['races'] if r not in t['races'])}; zo staat het in de bron.")
        out.append(zw_result(slug, t, f"{slug}-course-{part}", cls, gender, "LT", div, nn, season=season, **sub, **extra))
    assert {r["event"]["class"]: len(r["entries"]) for r in out} == n_parts, {r["event"]["class"]: len(r["entries"]) for r in out}
    return out


def build_lt_0628():
    return zw_lt("windsurfer-lt-jaarprijs-2026-0628", {"Overall": 36, "Gewichtsklasse A": 8, "Gewichtsklasse B": 12, "Gewichtsklasse C": 10, "Gewichtsklasse D": 6, "Dames": 7})


def build_lt_2026():
    return zw_lt("windsurfer-lt-jaarprijs-2026", {"Overall": 70, "Gewichtsklasse A": 15, "Gewichtsklasse B": 23, "Gewichtsklasse C": 17, "Gewichtsklasse D": 15, "Dames": 11}, season=True,
                 notes=["TUSSENSTAND na vier van de zes wedstrijddagen. Race 16 tot en met 19 zijn de races van Oostvoorne (28 juni 2026)."], provisional=True,
                 provisional_note="Stand na vier van de zes wedstrijddagen (pdf van 1 juli 2026). De eindstand is nog niet gevonden.")


# ---------------------------------------------------------------- manage2sail
def m2_entries(slug, i, res, races, keep):
    entries = []
    for x in res["EntryResults"]:
        cells = [x["EntryRaceResults"][k] for k in keep]
        e = rider(x["Name"], x.get("SailNumber"), x.get("ClubName"))
        fill(e, x["Rank"], [(float(c["Points"]), c.get("RaceStatusCode") or None, bool(c.get("PointsDiscarded"))) for c in cells], races, float(x["TotalPoints"]), float(x["NetPoints"]))
        e["_races"] = races; entries.append(e)
    return entries


def m2_load(slug, i):
    d = json.loads(bron(slug, i).read_text(encoding="utf-8"))
    names = [r["Name"] for r in d["RaceNames"]]
    keep = [k for k in range(len(names)) if any(e["EntryRaceResults"][k].get("Points") is not None for e in d["EntryResults"])]
    return d, names, keep


def build_m2(slug, classes, prefix):
    out = []
    for i in range(len(EVENTS[slug]["files"])):
        d, names, keep = m2_load(slug, i)
        pub, races = d["RegattaName"], [names[k] for k in keep]
        cslug, cls, equip = classes(pub)
        entries = m2_entries(slug, i, d, races, keep)
        disc = max(len(e["discarded"]) for e in entries)
        notes = [f"Gepubliceerd als klasse '{pub}' op manage2sail.com, bijgewerkt op {d['UpdatedDate'][:10]}" + ("." if d.get("IsOfficial") else "; daar niet als officieel gemarkeerd."), M2_NOTE,
                 "Namen staan in de bron met de achternaam in hoofdletters; in name in gewone schrijfwijze, de gepubliceerde naam in name_published."]
        if any(e.get("bib") for e in entries): notes.append("'BIB nn' of 'LYC nn' in de kolom zeilnummer is een startnummer (in bib).")
        if len(keep) < len(names): notes.append(f"Alleen {', '.join(races)} heeft punten; {', '.join(n for k, n in enumerate(names) if k not in keep)} staat leeg in de bron en is weggelaten.")
        odd = [f"{e['name_published']} is {e['name']}" for e in entries if e.get("name_published") and norm(e["name_published"]) != norm(e["name"])]
        if odd: notes.append("Schrijffout in de bron: " + "; ".join(odd) + ".")
        if pub == "Foil": notes.append("De bron noemt alleen 'Foil', zonder te zeggen of het windfoils zijn.")
        out.append(doc(slug, f"{prefix}-{cslug}", cls, pub, entries, full_fmt(races, disc, "lage punten (manage2sail)"), "json: de uitslag die de wedstrijdpagina van manage2sail zelf laadt", full_checks(entries, disc), notes, equipment=equip, i=i))
    return out


def build_long_distance():
    slug = "nk-windsurfer-lt-long-distance-2026"
    d, names, keep = m2_load(slug, 0)
    races, oid, out = ["1"], f"{slug}-overall", []
    assert keep == [0] and [s["Name"] for s in d["ScoringResults"]] == ["Overall", "Dames", "Heavy", "Light"]
    for s, n, gender in zip(d["ScoringResults"], (33, 5, 17, 16), (None, "women", None, None)):
        entries = m2_entries(slug, 0, s["Result"], races, keep)
        assert len(entries) == n, (s["Name"], len(entries))
        notes = [f"Gepubliceerd als '{s['Name']}' bij 'Open Dutch Championship Windsurfer Long Distance 2026' op manage2sail.com, bijgewerkt op {d['UpdatedDate'][:10]}.", M2_NOTE]
        extra = {}
        chk = full_checks(entries, 0) if s["Name"] == "Overall" else None
        if chk is None:
            for e in entries: del e["_races"]
            chk = [f"{n} riders", rank_check(entries), net_check(entries), dup_check(entries)]
            main = {e["name"]: e["net"] for e in out[0]["entries"]}
            assert all(main[e["name"]] == e["net"] for e in entries)
            chk.append("punten gelijk aan die in de overall-uitslag")
            notes.append(f"Deelklassement van {oid}: de punten zijn die van de overall-uitslag. Telt in het archief niet als extra start.")
            extra["subranking_of"] = oid
        out.append(doc(slug, f"{slug}-{s['Name'].lower()}", s["Name"], s["Name"], entries, full_fmt(races, 0, "lage punten (manage2sail)"), "json: de uitslag die de wedstrijdpagina van manage2sail zelf laadt", chk, notes,
                       equipment="LT", gender=gender, **extra))
    return out


# ---------------------------------------------------------------- Surf Safari 2026
SAFARI = [("Overall", "overall", "Overall", 46, None, None), ("Female Skipper Gender", "dames", "Dames", 7, None, "women"), ("Raceboard", "raceboard", "Raceboard", 7, "raceboard", None),
          ("Division", "division-ii-a", "Division II A", 6, None, None), ("Windsurfer", "windsurfer", "Windsurfer", 33, None, None), ("U18", "jeugd-u18", "Jeugd U18", 6, None, None)]


def build_safari():
    slug = "surf-safari-2026"
    blocks = []
    with pdfplumber.open(bron(slug)) as pdf:
        for pg in pdf.pages:
            lines = [clean(x) for x in pg.extract_text(x_tolerance=1.5).splitlines()]
            k = next((j for j, x in enumerate(lines) if x.startswith("Sailed:")), None)
            if k is not None: blocks.append({"title": lines[k - 1], "cap": lines[k], "rows": []})
            for t in pg.extract_tables({"text_x_tolerance": 1.5}):
                blocks[-1]["rows"] += [[clean(c or "") for c in r] for r in t if re.match(r"^\d+(st|nd|rd|th)$", clean(r[0] or ""))]
    assert len(blocks) == 6, [b["title"] for b in blocks]
    races, oid, out = [f"R{k}" for k in range(1, 6)], f"{slug}-course-overall", []
    for b in blocks:
        _, cslug, cls, n, equip, gender = next(c for c in SAFARI if b["title"].startswith(c[0]) or re.search(rf"\b{c[0]}\b", b["title"]))
        assert len(b["rows"]) == n and f"Entries: {n}," in b["cap"], (b["title"], len(b["rows"]), b["cap"])
        entries = []
        for r in b["rows"]:
            assert len(r) == 13, r
            g = r[5] if r[5] in ("Male", "Female") else None
            e = rider(r[1], None, r[3] or (r[5] if not g else ""), g)
            e["bib"] = r[2]
            if r[4]: e["division"] = r[4]
            fill(e, int(re.match(r"\d+", r[0])[0]), [scored(c) for c in r[6:11]], races, float(r[11]), float(r[12]))
            e["_races"] = races; entries.append(e)
        notes = [f"Gepubliceerd als '{b['title']}' ('{b['cap']}'), definitief op 7 juni 2026.", "De nummers in de bron zijn startnummers (bib); zeilnummers staan er niet in. U18 staat in division."]
        extra = {}
        if cslug != "overall":
            notes.append(f"Deelklassement van {oid}: dezelfde races, met de plaatsen per race opnieuw geteld binnen deze groep. Telt in het archief niet als extra start.")
            extra["subranking_of"] = oid
        out.append(doc(slug, f"{slug}-course-{cslug}", cls, b["title"], entries, full_fmt(races, 1, f"Sailwave, zoals gepubliceerd: '{b['cap']}'"), "pdfplumber: de tabellen van de Sailwave-pdf via de lijnen van de cellen",
                       full_checks(entries, 1, n), notes, equipment=equip, gender=gender, **extra))
    assert len({r["id"] for r in out}) == 6
    return out


# ---------------------------------------------------------------- Sneekweek and Kleine Sneekweek (ZW-Scoring web pages)
SNEEK = {"2025-Sneekweek-LT-vanaf80.html": ("windsurfer-lt-vanaf-80-kg", "Windsurfer LT vanaf 80 kg", None, 20), "2026-Sneekweek-LT-heavyweight.html": ("windsurfer-lt-heavyweight", "Windsurfer LT heavyweight", None, 20),
         "2026-Sneekweek-LT-lightweight.html": ("windsurfer-lt-lightweight", "Windsurfer LT lightweight", None, 20), "2026-Sneekweek-LT-dames.html": ("windsurfer-lt-dames", "Windsurfer LT dames", "women", 7),
         "2023-KleineSneekweek-LT.html": ("windsurfer-lt", "Windsurfer LT", None, 11), "2024-KleineSneekweek-LT-85-2.html": ("windsurfer-lt-boven-85-kg", "Windsurfer LT boven 85 kg", None, 5)}


def build_sneek(slug):
    out = []
    for i, f in enumerate(EVENTS[slug]["files"]):
        cslug, cls, gender, n = SNEEK[Path(f[0]).name]
        s = BeautifulSoup(bron(slug, i).read_bytes().decode("utf-8"), "html.parser")
        txt = clean(s.get_text(" ", strip=True))
        rows = [[clean(c.get_text(" ", strip=True)) for c in tr.find_all(["td", "th"])] for tr in s.find("table").find_all("tr")]
        head, data = rows[0], [r for r in rows[1:] if r and r[0]]
        names = [h for h in head if h.isdigit()]
        assert len(data) == n and all(len(r) == 4 + len(names) for r in data), (f[0], len(data), head)
        races = [k for j, k in enumerate(names) if any(r[4 + j] != "-" for r in data)]
        entries, zw = [], {}
        for k, r in enumerate(data, 1):
            e = rider(r[2].split(",")[0], r[1])
            pts, rem, disc, cells = [], {}, [], {}
            for j, rc in enumerate(races, 1):
                m = W.SNEEK_CELL.match(r[4 + names.index(rc)]); v = m[2].strip()
                assert bool(m[1]) == bool(m[3]) and re.fullmatch(r"\d+(\.\d+)?|[A-Za-z]{3}", v), r
                if m[1]: disc.append(j)
                cells[rc] = v.lower()
                if v[0].isdigit(): pts.append(float(v))
                else: pts.append(None); rem[rc] = v.upper()
            e.update(rank=int(re.match(r"\d+", r[0])[0]), points=pts, race_remarks=rem, discarded=disc, total=None, net=float(r[3].replace(",", ".")))
            entries.append(e); zw[k] = {"cells": cells}
        disc = max(len(e["discarded"]) for e in entries)
        chk, rule, dev = D.dag_checks(entries, {"races": races, "rows": zw}, disc)
        upd = re.search(r"Bijgewerkt op: (\d\d)-(\d\d)-(\d{4}) (\d\d:\d\d)", txt)
        title = clean(s.title.get_text(strip=True))
        fmt = {"type": "fleet_racing", "races": races, "discards": disc, "scoring_system": f"lage punten (ZW-Scoring); codes volgens regel {rule[0]}: {rule[1]}", "code_points_published": False,
               "code_points_basis": "afgeleid: de regel die alle gepubliceerde netto-scores verklaart; de bron toont bij een code geen punten. Alleen voor de controle gebruikt."}
        notes = [f"Gepubliceerd als '{title}'" + (f", bijgewerkt op {upd[3]}-{upd[2]}-{upd[1]} {upd[4]}" if upd else "") + " (ZW-Scoring).",
                 "Codes staan in de bron zonder punten: in points staat null en de code in race_remarks." + (" Weggelaten scores staan tussen haakjes." if disc else "")]
        if len(races) < len(names): notes.append(f"Race {', '.join(x for x in names if x not in races)} staat in de bron met '-' bij iedereen (niet gevaren) en is weggelaten.")
        pair = [(a, b) for k, (a, b) in enumerate(zip(races, races[1:])) if sum(e["points"][k] == e["points"][k + 1] for e in entries) >= 0.85 * len(entries)]
        if pair and len(races) > 2: notes.append(f"Race {pair[0][0]} en {pair[0][1]} hebben (bijna) bij iedereen dezelfde plaats. Waarschijnlijk is dat één race die twee keer telt; dat staat niet in de bron.")
        if dev: notes.append("Afwijking in de bron, niet gecorrigeerd: " + ", ".join(f"{x['rider']} ({x['published']:g} gepubliceerd, {x['recomputed']:g} herrekend)" for x in dev) + ".")
        r_ = doc(slug, f"{slug}-{cslug}", cls, title.split(",")[0].replace("Uitslag ", "").split(" | ")[0], entries, fmt, "BeautifulSoup: de uitslagtabel van de pagina cel voor cel (ZW-Scoring); '(..)' = weggelaten", chk, notes, equipment="LT", gender=gender, i=i)
        if dev: r_["detail"]["deviations"] = dev
        out.append(r_)
    return out


# ---------------------------------------------------------------- Dutch Youth Regatta, Workum: the windsurf classes (ZW-Scoring web pages)
def build_dyr(slug):
    year = EVENTS[slug]["year"]
    s = BeautifulSoup(bron(slug).read_bytes(), "html.parser")
    t = [t for t in s.find_all("table") if not t.find("table") and clean(t.find("tr").get_text(" ")).startswith("No ")]
    assert len(t) == 1, (slug, len(t))
    rows = [[clean(c.get_text(" ", strip=True)) for c in tr.find_all(["td", "th"])] for tr in t[0].find_all("tr")]
    races, data = rows[0][4:], rows[1:]
    assert all(x.isdigit() for x in races) and len(data) == {2009: 19, 2010: 19, 2014: 21, 2015: 10}[year] and all(len(r) == 4 + len(races) for r in data), slug
    entries, zw = [], {}
    for k, r in enumerate(data, 1):
        pub, *info = [clean(x) for x in r[2].split(",")]                # 2010: place of residence behind the name (not copied); 2014/2015: Male/Female and 'benjamin'
        name = " ".join(pub.split()[-1:] + pub.split()[:-1]) if year <= 2010 else pub                            # 'van Santen Marc': surname first
        name = " ".join(w[:1].upper() + w[1:] if w.islower() and w not in ("van", "de", "den", "der", "'t") else w for w in name.split())
        e = rider(name, r[1], gender=next((x for x in info if x in ("Male", "Female")), None))
        e.pop("name_published", None)
        if e["name"] != pub: e["name_published"] = pub
        pts, rem, disc, cells = [], {}, [], {}
        for j, (rc, c) in enumerate(zip(races, r[4:]), 1):
            m = W.SNEEK_CELL.match(c); v = m[2].strip()
            assert bool(m[1]) == bool(m[3]) and re.fullmatch(r"\d+|[a-z]{3}", v), r
            if m[1]: disc.append(j)
            cells[rc] = v
            if v.isdigit(): pts.append(float(v))
            else: pts.append(None); rem[rc] = v.upper()
        e.update(rank=int(r[0]), division="Benjamin" if any(x.lower() == "benjamin" for x in info) else None, points=pts, race_remarks=rem, discarded=disc, total=None, net=float(r[3].replace(",", ".")))
        entries.append(e); zw[k] = {"cells": cells}
    disc = {2009: 1, 2010: 1, 2014: 2, 2015: 2}[year]
    chk, rule, dev = D.dag_checks(entries, {"races": races, "rows": zw}, disc)
    assert not dev, (slug, dev)
    cslug, cls, equip = ("rsx-youth", "RS:X Youth", "rsx") if year == 2015 else ("techno-293", "Techno 293", "techno")
    fmt = {"type": "fleet_racing", "races": races, "discards": disc, "scoring_system": f"lage punten (ZW-Scoring); codes volgens regel {rule[0]}: {rule[1]}", "code_points_published": False,
           "code_points_basis": "afgeleid: de regel die alle gepubliceerde netto-scores verklaart; de bron toont bij een code geen punten. Alleen voor de controle gebruikt."}
    notes = ["Codes staan in de bron zonder punten: in points staat null en de code in race_remarks. Weggelaten scores staan tussen haakjes."]
    if year <= 2010: notes.append("In de bron staat de achternaam voorop; in name staat de voornaam voorop.")
    return [doc(slug, f"{slug}-course-{cslug}", cls, cls, entries, fmt, "BeautifulSoup: de uitslagtabel van de pagina cel voor cel (ZW-Scoring); '(..)' = weggelaten", chk, notes, equipment=equip)]


# ---------------------------------------------------------------- North Sea Cup 2012 and 2014
NSC_ROW = re.compile(r"^(\d+)(?:st|nd|rd|th) (.+?) ([A-Z]{3}) (\S+) (RS-X|Raceboard|Techno 293 OD) (Youth \(U20\)|Men|Women|Open|Junior)(?: (U1[57](?: (?:Boys|Girls))?))? \d{4} ((?:\S+ ){7})(\d+) (\d+)$")
NSC_CELL = re.compile(r"^(?:(-)?(\d+)|(\()?([A-Z]{3})\)?)$")
NSC_CLS = {"RS-X": ("rs-x", "RS:X", None, 8), "Raceboard": ("raceboard", "Raceboard", "raceboard", 6), "Techno 293 OD": ("techno-293", "Techno 293", "techno", 36)}


def build_nsc_2012():
    slug, out = "north-sea-cup-2012", []
    races = [f"R{k}" for k in range(1, 8)]
    for i in (0, 1):
        with pdfplumber.open(bron(slug, i)) as pdf: lines = [clean(x) for p in pdf.pages for x in (p.extract_text() or "").splitlines()]
        per = {}
        for x in lines:
            m = NSC_ROW.match(x)
            if m: per.setdefault(m[5], []).append(m)
            else: assert not re.match(r"^\d+(st|nd|rd|th) ", x), x
        for pub, ms in per.items():
            cslug, cls, equip, n = NSC_CLS[pub]
            cap = next(lines[k + 1] for k, x in enumerate(lines) if x == f"Einduitslag {pub} Class")
            assert len(ms) == n and cap.startswith(f"Sailed: 7, Discards: 1, To count: 6, Entries: {n},"), (pub, len(ms), cap)
            entries, full = [], []
            for m in ms:
                e = rider(m[2], "+" if m[4] == "+" else f"{m[3]} {m[4]}")
                e["nationality"], e["division"] = m[3], m[6]
                if m[7]: e["subdivision"] = m[7]
                g = "female" if m[6] == "Women" or "Girls" in (m[7] or "") else "male" if m[6] == "Men" or "Boys" in (m[7] or "") else None
                if g: e["gender"] = g
                cells = [NSC_CELL.match(c) for c in m[8].split()]; assert all(cells), m[0]
                e.update(rank=int(m[1]), points=[float(c[2]) if c[2] else None for c in cells], race_remarks={r: c[4] for r, c in zip(races, cells) if c[4]},
                         discarded=[k for k, c in enumerate(cells, 1) if c[1] or c[3]], total=float(m[9]), net=float(m[10]))
                assert len(e["discarded"]) == 1, m[0]
                entries.append(e); full.append([p if p is not None else n + 1.0 for p in e["points"]])
            bad = [e["name"] for e, p in zip(entries, full) if abs(e["total"] - p[e["discarded"][0] - 1] - e["net"]) > 0.01]
            chk = [f"{n} riders (bron: Entries {n})", rank_check(entries), net_check(entries), sum_check(entries, full, 1, f"elke code = {n + 1}, 1 weglating"),
                   "weglating zoals gemarkeerd: " + ("netto klopt bij alle riders" if not bad else f"AFWIJKING {bad}"), dup_check(entries)]
            fmt = {"type": "fleet_racing", "races": races, "discards": 1, "races_to_count": 6, "scoring_system": f"Sailwave 2.5, zoals gepubliceerd: '{cap}'", "code_points_published": False, "code_points": n + 1.0,
                   "code_points_basis": f"afgeleid uit de gepubliceerde totalen: elke code telt {n + 1} punten (inschrijvingen + 1); de bron toont bij een code geen punten. Alleen voor de controle gebruikt."}
            out.append(doc(slug, f"{slug}-course-{cslug}", cls, f"Einduitslag {pub} Class", entries, fmt, "pdfplumber: de tekstregels van de Sailwave-pdf, veld voor veld", chk,
                           [f"Gepubliceerd als 'North Sea Cup 2012 - WWT en Nederlandse Vereniging van Wedstrijdsurfers - Einduitslag {pub} Class'.",
                            "Een weggelaten score staat in de bron met een minteken ('-4') of tussen haakjes ('(DNF)'). Bij een code staat in points null en de code in race_remarks.",
                            "Het geboortejaar dat in de bron staat is niet overgenomen."], equipment=equip, i=i))
    assert len(out) == 3
    return out


def build_nsc_2014():
    slug, races = "north-sea-cup-2014", [f"R{k}" for k in range(1, 8)]
    with pdfplumber.open(bron(slug)) as pdf: lines = [clean(x) for p in pdf.pages for x in (p.extract_text() or "").splitlines()]
    row = re.compile(r"^(\d+)(?:st|nd|rd|th) ([A-Z]{3}) (\d+) (.+?) Bic Techno (U17|U15|Open)( G)? ((?:\(?\d+\.\d(?: [A-Z]{3})?\)? ){7})(\d+\.\d) (\d+\.\d)$")
    entries = []
    for x in lines:
        m = row.match(x)
        if not m: assert not re.match(r"^\d+(st|nd|rd|th) ", x), x; continue
        e = rider(m[4], f"{m[2]} {m[3]}")
        e["division"] = m[5]
        if m[6]: e["gender"] = "female"
        fill(e, int(m[1]), [scored(c) for c in re.findall(r"\(?\d+\.\d(?: [A-Z]{3})?\)?", m[7])], races, float(m[8]), float(m[9]))
        e["_races"] = races; entries.append(e)
    cap = lines[1]
    return [doc(slug, f"{slug}-course-bic-techno", "Bic Techno", "Bic Techno Overall", entries, full_fmt(races, 1, f"Sailwave, zoals gepubliceerd: '{cap}'"), "pdfplumber: de tekstregels van de Sailwave-pdf, veld voor veld",
                full_checks(entries, 1, 21), ["Gepubliceerd als 'North Sea Cup – NED - 2014 Bic Techno Overall'. De kolom division (U15, U17, Open) staat in division, de kolom Girls in gender."], equipment="techno")]


# ---------------------------------------------------------------- NK Slalom 2017, Lelystad
def build_lelystad():
    slug = "nk-slalom-2017-0604"
    with pdfplumber.open(bron(slug)) as pdf: lines = [clean(x) for p in pdf.pages for x in (p.extract_text() or "").splitlines()]
    row = re.compile(r"^(\d+) (.+?) ((?:Ned|Aru|Per|Ger) \d+|x57) (\d+\.\d) (\d+\.\d) (\d+\.\d) (\d+\.\d) (\d+\.\d) (\d+\.\d)$")
    entries = []
    for x in lines:
        m = row.match(x)
        if not m: assert not re.match(r"^\d+ ", x), x; continue
        p = [float(m[k]) for k in range(4, 8)]
        entries.append({"rank": int(m[1]), "person": None, "sail": m[3], "name": m[2], "division": None, "points": p, "discarded": [4 - p[::-1].index(max(p))], "total": float(m[8]), "net": float(m[9])})
    n = len(entries); assert n == 42
    season = {norm(e["name"]): e for e in json.loads((ROOT / "archive/nl/2017/nk-slalom-2017/uitslagen/nk-2017-slalom-heren.json").read_text(encoding="utf-8"))["entries"]}
    miss = [e["name"] for e in entries if norm(e["name"]) not in season]
    # 'no result' is 42 points here and 45 in the final standing (number of riders)
    diff = [f"{e['name']} el. {k + 1}: {a:g} tegen {b:g}" for e in entries if norm(e["name"]) in season for k, (a, b) in enumerate(zip(e["points"], season[norm(e["name"])]["points"])) if a != b and (a, b) != (42.0, 45.0)]
    chk = [f"{n} riders", rank_check(entries), net_check(entries), sum_check(entries, [e["points"] for e in entries], 1, "1 weglating, de slechtste score"), dup_check(entries),
           f"eliminatie 1-4 vergeleken met nk-2017-slalom-heren (geen resultaat = 42 hier, 45 daar): {len(diff)} verschillen" + (f" ({'; '.join(diff)})" if diff else "") + (f"; niet onder dezelfde naam in de eindstand: {', '.join(miss)}" if miss else "")]
    fmt = {"type": "elimination", "eliminations": 4, "discards": [1], "heats_published": False, "no_result_points": 42.0, "eliminations_without_points": [],
           "scoring_observed": "punten per eliminatie = plaats, winnaar = 0,7; 42 = geen resultaat in die eliminatie (aantal riders)"}
    return [doc(slug, "nk-2017-0604-slalom-overall", "Overall", "NK SLALOM - PROVESIONAL RESULTS JUNE 4TH 2017", entries, fmt, "pdfplumber: de tekstregels van de pdf, veld voor veld", chk,
                ["Voorlopige uitslag van 4 juni 2017 ('PROVESIONAL RESULTS'). Alleen de punten per eliminatie; geen heats en finales.",
                 "De bron geeft geen statuscodes: 42 punten (het aantal riders) is geen resultaat in die eliminatie. De weglating is niet gemarkeerd; discarded wijst de laatste eliminatie met de slechtste score aan."])]


# ---------------------------------------------------------------- Windsurfer LT Jaarprijs 2023, Giesbeek
def build_giesbeek():
    """Word positions: the place within the weight group stands in the column of that group."""
    slug, races, entries = "windsurfer-lt-jaarprijs-2023-0402", [f"R{k}" for k in range(1, 6)], []
    groups = [(220, 250, "<79,9 kg"), (250, 281, "80-87,9 kg"), (281, 312, "88-94,9 kg"), (312, 342, ">94,9 kg"), (342, 373, "Dames")]
    with pdfplumber.open(bron(slug)) as pdf: words = [w for p in pdf.pages for w in p.extract_words()]
    for top in sorted({round(w["top"]) for w in words if w["x1"] < 67 and w["text"].isdigit()}):
        ws = sorted((w for w in words if abs(w["top"] - top) < 3), key=lambda w: w["x0"])
        col = lambda lo, hi: [w["text"] for w in ws if lo <= w["x0"] and w["x1"] <= hi]
        pub = " ".join(col(67, 157))
        if not pub: continue                                           # empty numbered lines below the list
        nums = [int(x) for x in col(380, 660)]
        assert len(nums) == 8 and len(col(157, 178)) == 1, (pub, nums)
        g = [(label, col(lo, hi)[0]) for lo, hi, label in groups if col(lo, hi)]
        assert len(g) <= 1, (pub, g)
        e = {"rank": int(ws[0]["text"]), "person": None, "sail": col(157, 178)[0], **named(pub, re.sub(r"(?<= )(laarhoven|overbeek|teeuwen)$", lambda m: m[1].capitalize(), pub)), "division": g[0][0] if g else None}
        if g: e["division_rank"] = int(g[0][1])
        if g and g[0][0] == "Dames": e["gender"] = "female"
        p = [float(x) for x in nums[:5]]
        e.update(points=p, race_remarks={}, discarded=[5 - p[::-1].index(max(p))], total=float(nums[5]), net=float(nums[7]))
        assert nums[6] == max(p), (pub, nums)
        entries.append(e)
    n = len(entries); assert n == 40
    none = [e for e in entries if all(p == 40 for p in e["points"])]
    grp = [label for _, _, label in groups if sorted(e["division_rank"] for e in entries if e["division"] == label) != list(range(1, 1 + sum(1 for e in entries if e["division"] == label)))]
    chk = [f"{n} riders, van wie {len(none)} zonder resultaat", rank_check(entries), net_check(entries), sum_check(entries, [e["points"] for e in entries], 1, "1 weglating, de slechtste score"),
           "plaatsen binnen elke gewichtsgroep zonder gaten" if not grp else f"AFWIJKING plaatsen in groep {grp}", dup_check(entries)]
    fmt = {"type": "fleet_racing", "races": races, "discards": 1, "races_to_count": 4, "no_result_points": 40.0,
           "scoring_system": "lage punten, punten = plaats; 40 (aantal inschrijvingen) = geen resultaat; 32 (aantal gestarte riders + 1) = niet gefinisht, afgeleid"}
    return [doc(slug, f"{slug}-course-overall", "Overall", "LT01 Giesbeek, uitslagen totaal jaarklassement", entries, fmt, "pdfplumber: woordposities; elke kolom op vaste plaats", chk,
                ["De pdf heet 'LT01 Giesbeek uitslagen totaal jaarklassement V2': het jaarklassement na de eerste wedstrijddag, dus de uitslag van die dag.",
                 "De gewichtsgroep staat in division en de plaats binnen die groep in division_rank, zoals gepubliceerd. Dames hebben een eigen groep.",
                 "De bron geeft geen statuscodes. 40 punten in elke race betekent niet gevaren; 32 punten komt alleen voor bij riders die verder wel een plaats hebben.",
                 "De weglating is in de bron alleen als getal gegeven; discarded wijst de laatste race met de slechtste score aan."], equipment="LT")]


# ---------------------------------------------------------------- NK Wave 2016 and 2017, NK Freestyle 2017
WAVE_NAMES = {"Maike Huverman": "Maaike Huvermann", "Colin Ansink": "Collin Ansink", "Dianne Geldoff": "Diane Geldof", "Remi Kaller": "Remy Käller", "Eric de Landmeter": "Erik de Landmeter", "Jordy v/d Panne": "Jordy van der Panne",
              "Pim v/d Borgt": "Pim van der Borgt"}                    # one rider, two spellings in the lists of 2016 and 2017 (or a known rider)
SPELLING = "Riders die in de lijsten van 2016 en 2017 (of eerder in het archief) anders gespeld zijn, staan onder één naam; de gepubliceerde naam staat in name_published."


def wave_lines(slug):
    with pdfplumber.open(bron(slug)) as pdf: return [clean(x) for p in pdf.pages for x in (p.extract_text() or "").replace("K\ufffdller", "Käller").splitlines()]


def tie_check(entries, known=None):
    """Shared places: the next place follows after all riders on the shared one. known: (place in the source, place by counting) of a gap in the source itself."""
    r = [e["rank"] for e in entries]
    off = sorted({(x, r.index(x) + 1) for x in r if x != r.index(x) + 1})
    if known and off == [known]: return f"plaatsen oplopend; gedeelde plaatsen kloppen met de telling, behalve dat de bron plaats {known[0]} geeft waar plaats {known[1]} zou volgen"
    return "plaatsen oplopend, gedeelde plaatsen kloppen met de telling" if not off else f"AFWIJKING plaatsen: {off}"


def build_wave_2016():
    slug, out, cur = "nk-wave-2016", {"MALE": [], "FEMALE": []}, None
    for x in wave_lines(slug):
        if x in out: cur = x; continue
        m = re.match(r"^(\d+) (\D+?) ((?:DSQ|[\d,]+)(?: [\d,]+)*)$", x)
        if not m or not cur: continue
        v = [None if c == "DSQ" else float(c.replace(",", ".")) for c in m[3].split()]
        e = {"rank": int(m[1]), "person": None, "sail": None, **named(m[2], WAVE_NAMES.get(m[2])), "division": None}
        if cur == "MALE": assert len(v) == 1; e.update(points=v, total=v[0], net=v[0])
        else:
            assert len(v) == 4
            if v[0] is None: v[0] = 3.0; e["point_notes"] = {"1": "DSQ"}
            assert abs(sum(v[:3]) - v[3]) < 0.01, x
            e.update(points=v[:3], total=v[3], net=v[3])
        out[cur].append(e)
    men, women = out["MALE"], out["FEMALE"]
    assert (len(men), len(women)) == (20, 3)
    want = [0.7, 2, 3, 4] + [6.5] * 4 + [12.5] * 8 + [18.5] * 4
    fmt = {"type": "elimination", "discards": [], "heats_published": False, "eliminations_without_points": []}
    return [doc(slug, "nk-2016-wave-heren", "Heren", "ONK WAVE 2016, MALE", men, {**fmt, "eliminations": 1, "scoring_observed": "winnaar = 0,7; verder punten = plaats; riders die in dezelfde ronde verloren delen het gemiddelde van hun plaatsen (5-8: 6,5; 9-16: 12,5; 17-20: 18,5)"},
                "pdfplumber: de tekstregels van de pdf", ["20 riders", rank_check(men), net_check(men), "punten passen bij één eliminatie (gemiddelde van de gedeelde plaatsen)" if [e["net"] for e in men] == want else "AFWIJKING punten", dup_check(men)],
                ["De bron geeft per rider één score. Die past bij één gevaren eliminatie; riders met dezelfde score hebben in de bron toch een eigen plaats, en zo staat het ook hier.", SPELLING], gender="men"),
            doc(slug, "nk-2016-wave-dames", "Dames", "ONK WAVE 2016, FEMALE", women, {**fmt, "eliminations": 3, "scoring_observed": "winnaar = 0,7; verder punten = plaats; DSQ telt 3 (afgeleid uit het totaal)"},
                "pdfplumber: de tekstregels van de pdf", ["3 riders", rank_check(women), net_check(women), "totaal = som van de drie eliminaties bij alle riders", dup_check(women)],
                ["Maaike Huvermann heeft in de eerste eliminatie DSQ zonder punten; uit haar totaal (4,4) volgt dat die eliminatie voor 3 punten telt.", SPELLING], gender="women")]


PLACINGS = {"type": "placings", "ranking": "zoals gepubliceerd; de bron geeft alleen de plaatsen", "rank_basis": "gepubliceerd"}


def placed(slug, heads, pattern):
    """Lists with only a place and a name, below a heading per class."""
    out, cur = {h: [] for h in heads}, None
    for x in wave_lines(slug):
        if x in out: cur = x; continue
        m = re.match(pattern, x)
        if m and cur: out[cur].append({"rank": int(m[1]), "person": None, "sail": None, **named(m[2], WAVE_NAMES.get(m[2])), "division": None, "total": None, "net": None})
    return [out[h] for h in heads]


def build_wave_2017():
    slug = "nk-wave-2017"
    men, women = placed(slug, ["MEN", "WOMEN"], r"^(\d+) (\D+)$")
    assert (len(men), len(women)) == (26, 10)
    return [doc(slug, f"nk-2017-wave-{c}", c.capitalize(), f"NEDERLANDS KAMPIOENSCHAP WAVE 2017, FINAL RESULTS, {pub}", es, dict(PLACINGS), "pdfplumber: de tekstregels van de pdf", [f"{len(es)} riders", tie_check(es, (25, 24) if c == "heren" else None), dup_check(es)],
                ["Riders die in dezelfde ronde verloren delen een plaats, zoals gepubliceerd.", *(["Na de elf riders op plaats 13 volgt in de bron plaats 25, niet 24. Zo overgenomen."] if c == "heren" else []), SPELLING], gender=g) for c, pub, es, g in (("heren", "MEN", men, "men"), ("dames", "WOMEN", women, "women"))]


def build_freestyle_2017():
    slug = "nk-freestyle-2017"
    op, youth = placed(slug, ["Open klasse kampioenschap freestyle", "Jeugd klassenkampioenschap freestyle"], r"^(\d+)\. (\D+)$")
    assert (len(op), len(youth)) == (8, 8)
    return [doc(slug, "nk-2017-freestyle-open", "Open klasse", "Open klasse kampioenschap freestyle", op, dict(PLACINGS), "pdfplumber: de tekstregels van de pdf", ["8 riders", tie_check(op), dup_check(op)],
                ["Mannen en vrouwen in één klasse. Vier riders delen plaats 5, zoals gepubliceerd."]),
            doc(slug, "nk-2017-freestyle-jeugd", "Jeugd", "Jeugd klassenkampioenschap freestyle", youth, dict(PLACINGS), "pdfplumber: de tekstregels van de pdf", ["8 riders", tie_check(youth), dup_check(youth)],
                ["Sterre Meier staat in beide klassen."])]


# ---------------------------------------------------------------- NK Course 2004, Grevelingen
NAMES_04 = {"Marco Kaayenzank": "Marco Kaaijenzank", "Jan Willem Eckhart": "Jan Willem Eckhardt", "Jean Marc De Bruyn": "Jean Marc De Bruyne", "Wim Claesens": "Wim Claessens", "Piere Shutijser": "Pierre Shutijser",
            "Cristophe Waerzeggers": "Christoph Waerzeggers", "Rene Dannenburg": "René Dannenburg", "Patrick de Cawer": "Patrick de Cauwer"}      # spelling on Adri Keet's page (same race, same sail number)


def build_2004():
    slug = "nk-course-2004-0522"
    raw = bron(slug).read_bytes()
    try: html = raw.decode("utf-8")
    except UnicodeDecodeError: html = raw.decode("cp1252")
    s = BeautifulSoup(html, "html.parser")
    races, fleets, cur = [f"R{k}" for k in range(1, 10)], {}, None
    for tr in s.find_all("tr"):
        if tr.find("table"): continue
        r = [clean(c.get_text(" ", strip=True)) for c in tr.find_all(["td", "th"])]
        t = " ".join(r).strip()
        m = re.match(r"^(FW|FE) Fleet - Sailed: 9 Discards: 2 Ratings: None$", t)
        if m: cur = fleets.setdefault(m[1], []); continue
        if cur is not None and len(r) == 15 and r[0].isdigit(): cur.append(r)
    out = []
    for fl, n, rid, cls in (("FW", 59, "nk-2004-0522-course-formula", "Formula Windsurfing"), ("FE", 7, "nk-2004-0522-course-formula-experience", "Formula Experience")):
        body = fleets[fl]; assert len(body) == n and all(r[1] == fl for r in body), (fl, len(body))
        isnum = lambda c: re.fullmatch(r"\d+(\.\d)?", c)
        starters = [sum(1 for r in body if r[5 + k] != "DNC") for k in range(9)]
        entries, full = [], []
        for r in body:
            sail = r[3]
            e = {"rank": int(r[0]), "person": None, "sail": sail, **named(r[4], NAMES_04.get(r[4])), **({"nationality": "BEL"} if sail.startswith("BEL") else {}), "division": r[2]}
            if r[2] == "Female": e["gender"] = "female"
            e.update(points=[float(c) if isnum(c) else None for c in r[5:14]], race_remarks={x: c for x, c in zip(races, r[5:14]) if not isnum(c)}, total=None, net=float(r[14]))
            entries.append(e); full.append([float(c) if isnum(c) else n + 1.0 if c == "DNC" else starters[k] + 1.0 for k, c in enumerate(r[5:14])])
        chk = [f"{n} riders", rank_check(entries), net_check(entries), sum_check(entries, full, 2, f"DNC = {n + 1}, een andere code = aantal riders van de vloot zonder DNC in die race + 1; 2 slechtste scores weggelaten", with_total=False), dup_check(entries)]
        fmt = {"type": "fleet_racing", "races": races, "discards": 2, "races_to_count": 7, "discards_marked": False, "scoring_system": f"Sailwave, lage punten, punten = plaats; zoals gepubliceerd: '{fl} Fleet - Sailed: 9 Discards: 2 Ratings: None'",
               "code_points_published": False, "code_points": n + 1.0, "code_points_basis": "afgeleid uit de gepubliceerde totalen; de bron toont bij een code geen punten. Alleen voor de controle gebruikt."}
        notes = [f"Gepubliceerd als '{fl} Fleet' in 'Uitslag Grevelingendam 22/23 mei' op wedstrijdsurfen.nl (NVW).",
                 "Bij een code toont de bron geen punten: in points staat dan null en de code in race_remarks. De bron geeft alleen het netto (Pts) en markeert niet welke races zijn weggelaten.", "De kolom Groep (Male, Master, Female, Youth) staat in division."]
        if fl == "FW": notes.append("Ron Ruiter heeft in R1 5.3 punten (zo gepubliceerd; vermoedelijk toegekende punten).")
        k = sum(1 for e in entries if e.get("name_published"))
        if k: notes.append(f"Van {k} rider(s) is de schrijfwijze van de naam gebruikt die op de pagina van Adri Keet over dezelfde wedstrijd staat; de naam van de NVW-pagina staat in name_published.")
        out.append(doc(slug, rid, cls, f"{fl} Fleet", entries, fmt, "BeautifulSoup: de Sailwave-tabel, cel voor cel", chk, notes, equipment="formula" if fl == "FW" else None))
    return out


BUILDERS = [("holland-windsurfing-serie-2026", build_hws_2026), ("holland-windsurfing-serie-2026-0628", build_hws_0628), ("holland-windsurfing-serie-2026-0913", build_hws_0913)] \
    + [(s, lambda s=s: build_m2(s, hws_cls, f"{s}-course")) for s in EVENTS if s.startswith("holland-windsurfing-serie-2025")] \
    + [("ijspegel-trofee-2025", lambda: build_m2("ijspegel-trofee-2025", W.IJS_CLASSES.__getitem__, "ijspegel-trofee-2025")), ("windsurfer-lt-jaarprijs-2026-0628", build_lt_0628), ("windsurfer-lt-jaarprijs-2026", build_lt_2026),
       ("nk-windsurfer-lt-long-distance-2026", build_long_distance), ("surf-safari-2026", build_safari)] \
    + [(s, lambda s=s: build_sneek(s)) for s in EVENTS if "sneekweek" in s] \
    + [(s, lambda s=s: build_dyr(s)) for s in EVENTS if s.startswith("dutch-youth-regatta")] \
    + [("north-sea-cup-2012", build_nsc_2012), ("north-sea-cup-2014", build_nsc_2014), ("nk-slalom-2017-0604", build_lelystad), ("nk-course-2004-0522", build_2004),
       ("windsurfer-lt-jaarprijs-2023-0402", build_giesbeek), ("nk-wave-2016", build_wave_2016), ("nk-wave-2017", build_wave_2017), ("nk-freestyle-2017", build_freestyle_2017)]


# ---------------------------------------------------------------- day <-> season, sources, event.json
def season_links(results):
    have = {r["id"]: r for r in results}
    a, b = have["windsurfer-lt-jaarprijs-2026-0628-course-overall"], have["windsurfer-lt-jaarprijs-2026-course-overall"]
    m = S.find_mapping(a, b, min_equal=0.9)
    assert m and list(m[0].values()) == ["16", "17", "18", "19"], m
    n, eq, tot, diffs = S.compare(a, b, m[0])
    assert not diffs, diffs
    old = S.results_by_id()
    for r in results:                                                  # a Windsurfer class of a HWS day must not be a day of the Jaarprijs as well
        if r["id"].startswith("holland-windsurfing-serie-2025") and r["event"]["class"] == "Windsurfer": assert not S.find_mapping(r, old["windsurfer-lt-jaarprijs-2025-course-overall"], min_equal=0.6), r["id"]
    return [{"stop": a["id"], "season": b["id"], "races": m[0], "riders": n, "cells_equal": eq, "cells": tot}]


def register_sources(dry, results):
    reg = A.load(); today = str(date.today()); moved = 0
    for slug, ev in EVENTS.items():
        for k, x in enumerate(ev["files"]):
            f, dest = INBOX / x[0], dest_of(slug, k)
            if dry: print(f"(dry-run) {Path(x[0]).name[:70]} -> {rel(dest.parent)}"); continue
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
            it.update({"type": {".pdf": "pdf", ".json": "json"}.get(dest.suffix, "html"), "status": "verwerkt", "updated": today, "scope": "nl", "channel": "los", "kind": "uitslag", "sha256": h, "archived": rel(dest),
                       "url": url_of(slug, k), "notes": "bronnenonderzoek december 2026; verwerkt met tools/import_web_ronde4.py" + ("; origineel met persoonsgegevens, niet in git" if x[1] else ""),
                       "outputs": sorted(f"{rel(ev_dir(slug))}/uitslagen/{r['id']}.json" for r in results if r["_slug"] == slug and r["source"]["file"] == rel(dest))})
    if not dry: A.save(reg)
    return moved


def event_doc(slug, rs):
    ev = EVENTS[slug]
    f = ev_dir(slug) / "event.json"
    old = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
    mine = [r["id"] for r in rs]
    pub = {"name_published": ev["name_published"]} if ev.get("name_published") else {}
    if ev.get("existing"):                                             # event of another importer: only add the results and the notes
        assert old, slug
        notes = [n for n in old["notes"] if n not in ev["notes"] and not n.startswith(ev.get("retire", ("\0",)))] + ev["notes"]
        return {**old, "classes": [c for c in old.get("classes", []) if c not in mine] + mine, "notes": notes, **pub}
    return {**old, "event_slug": slug, "scope": "nl", "name": ev["name"], "series": ev["series"], "year": ev["year"], "stop_number": ev.get("stop_number"), "stops_known": None,
            "date": ev["date"], "date_end": ev["date_end"], "location": ev["location"], "discipline": ev["discipline"], "classes": mine, "metadata_sources": ev.get("meta", []),
            "notes": ["Uitslag gevonden in het bronnenonderzoek van december 2026 (docs/bronnenonderzoek.md)."] + ev["notes"], "organizer": ev["organizer"], **pub}


def main():
    assert L.SRC == K.SRC == SRC, (L.SRC, K.SRC)                       # otherwise link_people manages the proposals of another importer
    ap = argparse.ArgumentParser(); ap.add_argument("--dry-run", action="store_true"); a = ap.parse_args()
    results, report = [], []
    assert {s for s, _ in BUILDERS} == set(EVENTS), {s for s, _ in BUILDERS} ^ set(EVENTS)
    for slug, fn in BUILDERS:
        for r in fn():
            r["_slug"] = slug
            for e in counting.uncounted(r): e["counted"] = False
            if re.search("AFWIJKING|DUBBEL|niet onder dezelfde", r["source"]["verified"]): report.append(f"LET OP {r['id']}: {r['source']['verified']}")
            results.append(r)
    links = season_links(results)
    moved = register_sources(a.dry_run, results)
    per_event = {}
    for r in results: per_event.setdefault(r.pop("_slug"), []).append(r)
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
