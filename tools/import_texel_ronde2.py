#!/usr/bin/env python3
"""Ronde om Texel, windsurfers, 2014, 2015 and 2023: found in the source research of December 2026 (docs/bronnenonderzoek.md).

- 2014: 'Results Open Dutch Championship Long Distance Windsurfing Round Texel 2014' (pdf of the IWA site, from Common Crawl).
- 2015: 'Results Round Texel Race 2015 Windsurfing' (page of roundtexel.com, from Common Crawl); the same list as pdf on the
  IWA site is compared and kept as second source.
- 2023: '2023-Windsurf.pdf' (roundtexel.com, uploaded in October 2026): places only, no times.

The results are built with the Texel helpers of tools/import_los.py (same format as the other years).
Repeatable: python3 tools/import_texel_ronde2.py [--dry-run]
"""
import argparse, json, os, re, sys
from datetime import date
from pathlib import Path

import pdfplumber
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import archive as A
import import_los as L
import import_keet as K

SRC = "import_texel_ronde2"
L.SRC = SRC
K.SRC = SRC
L.RETRIEVED = RETRIEVED = RECEIVED = "2026-12-06"
BO = ROOT / "inbox/los/bronnenonderzoek-2026-12-05"
rel, sha, clean, norm = L.rel, L.sha, L.clean, L.norm

IWA_2014_NOR = {"name": "IWA: Notice of Race Texel Dutch Open Championship Long Distance Windsurfing 2014", "url": "http://www.internationalwindsurfing.com/userfiles/documents/2014_Texel_NOR.pdf",
                "used_for": "'Qualification June 27 - Final June 28' (2014); de pdf (Common Crawl) staat niet in het archief: er staan telefoonnummers en een bankrekening van de organisatie in"}
IWA_2014_NEWS = {"name": "IWA: Round Texel Windsurfing Exciting Battle (9 juli 2014)", "url": "https://internationalwindsurfing.com/2014/07/09/round-texel-windsurfing-exciting-battle/",
                 "used_for": "Dennis Littel eerste windsurfer en Nederlands kampioen marathon; 'In total, 34 of the best windsurfers took part' (= 34 regels in de uitslag)"}
RT_2015 = {"name": "roundtexel.com: Results 2015 (Common Crawl CC-MAIN-2019-51)", "url": "https://roundtexel.com/results-2015/",
           "used_for": "38e Ronde om Texel, start zaterdagochtend 6 juni 2015 vanaf het strand bij Paal 17"}
CSN_2015 = {"name": "Catamaran Racing News: Round Texel 2015: Official Statement (9 juni 2015)", "url": "https://www.catsailingnews.com/?p=2037",
            "used_for": "in de 38e Round Texel streden Dorian van Rijsselberghe en Kiran Badloe om de Round Texel Windsurfing-titel en het Dutch Open Marathon Windsurfing Championship"}
NHN_2023 = {"name": "NH Nieuws: Heerlijke temperaturen zorgen voor ontspannen zeilronde om Texel (10 juni 2023)", "url": "https://www.nhnieuws.nl/nieuws/320238/heerlijke-temperaturen-zorgen-voor-ontspannen-zeilronde-om-texel",
            "used_for": "datum 10 juni 2023; windsurfers en wingfoilers voor de tweede keer mee; 'de snelste windsurfer was Max Castelijn in een tijd van 2 uur 1 minuut en 42 seconden'"}
WTV_2023 = {"name": "watersport-tv: Wingfoilen debuteert tijdens 44e Ronde om Texel", "url": "https://watersport-tv.nl/nw-31400-7-4198131/nieuws/wingfoilen_debuteert_tijdens_44e_ronde_om_texel.html",
            "used_for": "44e editie; start bij strandpaviljoen Paal 17 voor catamarans, windsurfers en wingfoilers"}

EVENTS = {
    "ronde-om-texel-2014": {"year": 2014, "name": "Ronde om Texel 2014", "series": "Ronde om Texel", "date": "2014-06-28", "location": "Texel",
                            "meta_sources": [IWA_2014_NOR, IWA_2014_NEWS],
                            "notes": ["Eerste editie met windsurfers in de Ronde om Texel (37e Ronde om Texel), als Open Nederlands Kampioenschap Long Distance. Volgens de Notice of Race kwalificatie op 27 juni en finale op 28 juni 2014; de uitslag is die van de finale (ronde om het eiland)."]},
    "ronde-om-texel-2015": {"year": 2015, "name": "Ronde om Texel 2015", "series": "Ronde om Texel", "date": "2015-06-06", "location": "Texel (start bij Paal 17)",
                            "meta_sources": [RT_2015, CSN_2015],
                            "notes": ["38e Ronde om Texel; de windsurfers voeren om de Round Texel Windsurfing-titel en het Open Nederlands Kampioenschap Marathon."]},
    "ronde-om-texel-2023": {"year": 2023, "name": "Ronde om Texel 2023", "series": "Ronde om Texel", "date": "2023-06-10", "location": "Texel (start bij Paal 17)",
                            "meta_sources": [NHN_2023, WTV_2023],
                            "notes": ["44e Ronde om Texel; windsurfers en wingfoilers voeren voor de tweede keer mee."]},
}
# inbox file -> (event, name in bronnen/, original address or None (then from the .txt), role)
FILES = {
    "commoncrawl/com_internationalwindsurfing/internationalwindsurfing.com_userfiles_documents_Open_Dutch_Championship_Long_Distance_Round_Texel_Results_2014.pdf":
        ("ronde-om-texel-2014", "Open_Dutch_Championship_Long_Distance_Round_Texel_Results_2014.pdf", None, "uitslag"),
    "commoncrawl/com_roundtexel/roundtexel.com_results-2015_results-round-texel-race-2015-windsurfing_.html":
        ("ronde-om-texel-2015", "results-round-texel-race-2015-windsurfing.html", None, "uitslag"),
    "commoncrawl/com_internationalwindsurfing/internationalwindsurfing.com_userfiles_documents_Results_Round_Texel_Race_2015_Windsurfing.pdf":
        ("ronde-om-texel-2015", "Results_Round_Texel_Race_2015_Windsurfing.pdf", None, "tweede bron"),
    "web/2023-Ronde-om-Texel-windsurf.pdf":
        ("ronde-om-texel-2023", "2023-Windsurf.pdf", "https://roundtexel.com/wp-content/uploads/2026/10/2023-Windsurf.pdf", "uitslag"),
}
DUPLICATES = {"web/_dl_7a855ff3_2023-Windsurf.pdf": "web/2023-Ronde-om-Texel-windsurf.pdf"}


def ev_dir(slug):
    return ROOT / "archive/nl" / str(EVENTS[slug]["year"]) / slug


def path_of(inbox_name):
    slug, name, _, _ = FILES[inbox_name]
    d = ev_dir(slug) / "bronnen" / name
    return d if d.exists() else BO / inbox_name


def url_of(inbox_name):
    slug, name, url, _ = FILES[inbox_name]
    if url: return url, None
    t = Path(str(path_of(inbox_name)) + ".txt")
    m = re.match(r"commoncrawl (\S+) (\S+)", t.read_text(encoding="utf-8", errors="ignore").splitlines()[0])
    return m.group(2), m.group(1)


def pdf_lines(p):
    with pdfplumber.open(p) as pdf:
        return [l for pg in pdf.pages for l in (pg.extract_text() or "").splitlines() if l.strip()]


PARTICLES = {"van", "der", "den", "de", "het", "ter", "ten", "te", "'t", "op", "in", "vd", "v/d"}
PEOPLE = {p["id"]: (p["name"], [n for n in [p["name"], *p.get("aliases", [])] if n]) for p in json.loads((ROOT / "data/people.json").read_text(encoding="utf-8"))["people"]}


def title_name(s):
    out = []
    for i, w in enumerate(s.lower().split()):
        out.append(w if (i and w in PARTICLES) else "-".join(x[:1].upper() + x[1:] for x in w.split("-")))
    return " ".join(out)


def complete(name):
    """A name cut off at 20 characters in the source: the one registered name that starts with it, else unchanged."""
    hits = [disp for disp, names in PEOPLE.values() if any(norm(n).startswith(norm(name)) and norm(n) != norm(name) for n in names)]
    return hits[0] if len(hits) == 1 else None         # exactly one rider (with all his spellings) starts like this


# ---------------------------------------------------------------- 2014
def build_2014():
    slug, f = "ronde-om-texel-2014", FILES_BY_SLUG["ronde-om-texel-2014"][0]
    src = path_of(f); url, crawl = url_of(f)
    lines = pdf_lines(src)
    assert lines[1].split() == ["handnummer", "zeilnummer", "naam", "finishtijd"], lines[1]
    entries = []
    for l in lines[2:]:
        t = l.split()
        assert t[0].isdigit() and t[1].isdigit(), l
        last = t[-1]
        timed = re.fullmatch(r"\d:\d\d:\d\d", last)
        e = L.ld_entry(int(t[0]) if timed else None, clean(" ".join(t[3:-1])), sail=t[2], bib=t[1], time=last if timed else None, remark=None if timed else last)
        if not timed: e["rank_published"] = int(t[0])
        entries.append(e)
    notes = ["Gepubliceerd als '" + lines[0] + "'. Kolommen: plaats (zonder kop), handnummer (in bib), zeilnummer, naam, finishtijd.",
             "De finishtijd (u:mm:ss) is de gevaren tijd (2:50:00 tot 4:42:15), geen kloktijd. Riders zonder tijd (DNF, DNS) hebben in de bron ook een volgnummer (20-34); dat staat in rank_published.",
             "Namen en zeilnummers zoals gepubliceerd, ook kennelijke typefouten ('Dennis Little', 'Maurits franken'). Zeilnummers deels zonder landcode ('8', '1119', '131'); een land is niet gepubliceerd.",
             f"Bron: pdf op de site van de International Windsurfing Association ({url}), teruggehaald uit Common Crawl ({crawl}) in het bronnenonderzoek van december 2026."]
    return [L.texel_doc(slug, entries, src, url, "pdfplumber: tekstregels van rechts naar links (plaats, handnummer, zeilnummer, naam, tijd of code)",
                        {"time_basis": "gevaren tijd ('finishtijd', u:mm:ss), zoals gepubliceerd"}, notes,
                        class_pub="Open Dutch Championship Long Distance Windsurfing Round Texel 2014")]


# ---------------------------------------------------------------- 2015
LAND = {"NL": "NED", "Aruba": "ARU"}


def build_2015():
    slug = "ronde-om-texel-2015"
    f_html, f_pdf = FILES_BY_SLUG[slug]
    src = path_of(f_html); url, crawl = url_of(f_html)
    rows = L.result_table(src.read_text(encoding="utf-8", errors="replace"))
    assert rows[0] == ["Startnr.", "Zeilnr.", "Voornaam", "Tussenvoeg", "Achternaam", "Land", "Tijd", "Ranking"], rows[0]
    entries, lands = [], set()
    for bib, sail, first, mid, last, land, tm, rk in rows[1:]:
        timed = re.fullmatch(r"\d\.\d\d\.\d\d", tm)
        if not timed:                                   # 'DNF' stands in the Ranking column, Tijd is empty
            assert tm == "" and rk in ("DNF", "DNS"), (tm, rk)
            tm = rk
        assert (rk.isdigit()) == bool(timed), (rk, tm)
        ok_sail = bool(re.search(r"\d", sail))
        e = L.ld_entry(int(rk) if timed else None, clean(" ".join(x for x in (first, mid, last) if x)), sail=sail if ok_sail else None, bib=bib or None,
                       time=tm.replace(".", ":") if timed else None, remark=None if timed else tm)
        if not ok_sail: e["sail_published"] = sail
        if timed: e["time_published"] = tm
        if land in LAND: e["nationality"] = LAND[land]
        else: lands.add(land)
        entries.append(e)
    # second source: the same list as pdf on the IWA site
    p_src = path_of(f_pdf); p_url, p_crawl = url_of(f_pdf)
    plines = pdf_lines(p_src)
    pdf_rows = {}
    for l in plines[2:]:
        m = re.match(r"^(\d+)\s+.*?\s(\d\.\d\d\.\d\d\s+\d+|DNF|DNS)$", l)
        if m: pdf_rows[int(m.group(1))] = (re.sub(r"\s+", " ", l), m.group(2).split()[0])
    diffs = []
    for e in entries:
        pr = pdf_rows.get(int(e["bib"]))
        if not pr: diffs.append(f"startnr {e['bib']} ontbreekt in de pdf"); continue
        if pr[1] != (e.get("time_published") or e["remark"]): diffs.append(f"startnr {e['bib']}: {pr[1]} tegen {e.get('time_published') or e['remark']}")
        if norm(e["name"]).split()[-1] not in norm(pr[0]): diffs.append(f"startnr {e['bib']}: naam {e['name']!r} niet in {pr[0]!r}")
    if len(pdf_rows) != len(entries): diffs.append(f"pdf {len(pdf_rows)} regels, pagina {len(entries)}")
    notes = ["Gepubliceerd als 'Results Round Texel Race 2015 Windsurfing'. Kolommen: Startnr. (in bib), Zeilnr., Voornaam, Tussenvoeg, Achternaam, Land, Tijd, Ranking; de drie naamkolommen zijn samengevoegd.",
             "Tijden staan in de bron als '2.08.00' (u.mm.ss); in time met dubbele punten, de gepubliceerde notatie in time_published. Niets omgerekend.",
             "Land: NL = NED en Aruba = ARU in nationality; " + ", ".join(f"'{x}'" for x in sorted(lands)) + " zoals gepubliceerd, zonder nationality (zeilnummers 'NB 9' en 'NB 20').",
             "Zeilnummers zoals gepubliceerd, deels met spatie ('NED 8'). Bij Martijn van Geemen staat '>>>>>' en bij Jan Reyer van de Griendt 'GEEN!' als zeilnummer (in sail_published, sail leeg).",
             f"Bron: pagina van roundtexel.com ({url}), teruggehaald uit Common Crawl ({crawl}) in het bronnenonderzoek van december 2026.",
             f"Tweede bron: dezelfde lijst als pdf op de site van de IWA ({p_url}, Common Crawl {p_crawl}): " + ("alle riders gelijk (startnummer, naam, tijd of code)." if not diffs else "verschillen: " + "; ".join(diffs) + ".")]
    d = L.texel_doc(slug, entries, src, url, "BeautifulSoup: de tabel van de pagina, cel voor cel",
                    {"time_basis": "gevaren tijd ('Tijd', u.mm.ss), zoals gepubliceerd"}, notes,
                    ["tweede bron (pdf IWA): " + ("gelijk" if not diffs else f"AFWIJKING: {len(diffs)} verschil(len)")], class_pub="Results Round Texel Race 2015 Windsurfing")
    d["source"]["other_sources"] = [{"name": FILES[f_pdf][1], "url": p_url, "file": rel(p_src), "retrieved": RETRIEVED,
                                     "compared": "alle riders gelijk (startnummer, naam, tijd of code)" if not diffs else "; ".join(diffs)}]
    return [d]


# ---------------------------------------------------------------- 2023
def build_2023():
    slug, f = "ronde-om-texel-2023", FILES_BY_SLUG["ronde-om-texel-2023"][0]
    src = path_of(f); url, _ = url_of(f)
    lines = pdf_lines(src)
    assert lines[0] == "Windsurfing" and lines[1].split() == ["Pos", "Name", "Short", "Country"], lines[:2]
    entries, completed, partial = [], [], []
    for l in lines[2:]:
        t = l.split()
        pos, nat = t[0], t[-1]
        assert re.fullmatch(r"\d+|DNF|DNS|DSQ", pos) and re.fullmatch(r"[A-Z]{3}", nat), l
        rest = t[1:-1]
        if len(rest) > 2 and re.fullmatch(r"[A-Z]{3}", rest[0]) and re.fullmatch(r"\d+", rest[1]): sail, name_t = f"{rest[0]} {rest[1]}", rest[2:]
        else: sail, name_t = rest[0], rest[1:]
        pub = " ".join(name_t)
        name = title_name(pub)
        e = L.ld_entry(int(pos) if pos.isdigit() else None, name, sail=sail, remark=None if pos.isdigit() else pos, nationality=nat)
        if re.fullmatch(r"(.+) NED ?\d+", pub):                     # 'DENNIS NED13': sail number in the name column
            e["name"] = title_name(re.sub(r" NED ?\d+$", "", pub)); partial.append(pub)
        elif len(pub) >= 20 and complete(name):
            e["name"] = complete(name); completed.append(f"'{pub}' -> {e['name']}")
        if e["name"] != pub: e["name_published"] = pub
        if sail == "XXX": e["sail"] = None; e["sail_published"] = sail
        entries.append(e)
    notes = ["Gepubliceerd als 'Windsurfing' (pdf van roundtexel.com, geplaatst in oktober 2026). Kolommen: Pos, Name (zeilnummer en naam), Short, Country. Alleen plaatsen, geen tijden; riders zonder plaats staan als DNF.",
             "Namen staan in de bron in hoofdletters en zijn afgekapt op 20 tekens. Hier met hoofdletters en kleine letters; de gepubliceerde schrijfwijze staat in name_published. "
             + ("Afgekapte namen aangevuld met de enige bekende rider die zo begint: " + "; ".join(completed) + "." if completed else ""),
             "In de naamkolom staat 'DENNIS NED13' (voornaam en zeilnummer, zonder achternaam); hier 'Dennis'." if partial else "",
             "Zoals gepubliceerd: 'MATT DE JONG' met NED 100 en 'MARC DE JONG' met NED 10; bij Richard Chardet 'XXX' als zeilnummer (in sail_published).",
             "Uit NH Nieuws (10 juni 2023): 'de snelste windsurfer was Max Castelijn in een tijd van 2 uur 1 minuut en 42 seconden' (= plaats 1, Max Castelein); die tijd staat niet in de uitslag en is niet overgenomen.",
             f"Bron: {url} (gevonden in het bronnenonderzoek van december 2026)."]
    # texel_doc checks the order on time; without times: run it on placeholder times, then restore the entries and that check
    tmp = [dict(e, time="0:00") if e["rank"] is not None else e for e in entries]
    d = L.texel_doc(slug, tmp, src, url, "pdfplumber: tekstregels (plaats, zeilnummer, naam, land)", {"time_basis": "geen tijden gepubliceerd; plaatsen zoals gepubliceerd"},
                    [n for n in notes if n], class_pub="Windsurfing")
    d["entries"] = entries
    d["source"]["verified"] = d["source"]["verified"].replace("volgorde klopt met de tijd (oplopend)", "alleen plaatsen gepubliceerd: volgorde op tijd niet na te gaan")
    return [d]


FILES_BY_SLUG = {}
for _f, (_s, _n, _u, _r) in FILES.items(): FILES_BY_SLUG.setdefault(_s, []).append(_f)


def register_sources(dry, results):
    reg = A.load(); today = str(date.today()); moved = 0
    for f, (slug, name, _, role) in FILES.items():
        src, dest = BO / f, ev_dir(slug) / "bronnen" / name
        if src.is_file():
            h = sha(src)
            if dry: print(f"(dry-run) {rel(src)} -> {rel(dest)}"); continue
            if dest.exists():
                if sha(dest) != h: sys.exit(f"{rel(dest)} bestaat al met andere inhoud")
            else:
                dest.parent.mkdir(parents=True, exist_ok=True); os.rename(src, dest); moved += 1; assert sha(dest) == h
            t = Path(str(src) + ".txt")
            if t.exists() and not Path(str(dest) + ".txt").exists(): os.rename(t, Path(str(dest) + ".txt"))
        elif dest.is_file(): h = sha(dest)
        else: continue
        if dry: continue
        url, crawl = url_of(f)
        it = next((i for i in reg["items"] if i.get("sha256") == h), None)
        if it is None:
            it = {"ref": rel(BO / f), "received": RECEIVED}; reg["items"].append(it)
        it.update({"type": "web" if name.endswith(".html") else "pdf", "status": "verwerkt", "updated": today, "scope": "nl", "channel": "los",
                   "kind": "uitslag", "sha256": h, "archived": rel(dest), "url": url,
                   "notes": "bronnenonderzoek december 2026" + (f"; teruggehaald uit Common Crawl ({crawl})" if crawl else "") + ("; tweede bron van dezelfde uitslag" if role != "uitslag" else "")
                            + "; verwerkt met tools/import_texel_ronde2.py",
                   "outputs": [f"{rel(ev_dir(slug))}/uitslagen/{r['id']}.json" for r in results if r["id"].startswith(slug)]})
    for dup, orig in DUPLICATES.items():
        if (BO / dup).is_file() and not dry:
            h = sha(BO / dup)
            if not any(i.get("sha256") == h and i.get("archived") for i in reg["items"]): print(f"let op: {dup} niet gelijk aan {orig}")
    if not dry: A.save(reg)
    return moved


def event_doc(slug, rs):
    ev = EVENTS[slug]
    f = ev_dir(slug) / "event.json"
    old = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
    notes = ["Uitslag van de windsurfers gevonden in het bronnenonderzoek van december 2026 (docs/bronnenonderzoek.md)."] + ev["notes"]
    return {**old, "event_slug": slug, "scope": "nl", "name": ev["name"], "series": ev["series"], "year": ev["year"], "stop_number": None, "stops_known": None,
            "date": ev["date"], "date_end": None, "location": ev["location"], "discipline": "long_distance", "classes": [r["id"] for r in rs],
            "metadata_sources": ev["meta_sources"], "notes": notes, "organizer": "Stichting Ronde om Texel"}


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--dry-run", action="store_true"); a = ap.parse_args()
    for slug, ev in EVENTS.items(): L.EVENTS[slug] = ev
    per_event = {"ronde-om-texel-2014": build_2014(), "ronde-om-texel-2015": build_2015(), "ronde-om-texel-2023": build_2023()}
    results = [r for rs in per_event.values() for r in rs]
    import counting
    for r in results:
        for e in counting.uncounted(r): e["counted"] = False
    moved = register_sources(a.dry_run, results)
    for r in results:          # file path after the move
        f = next(f for f, v in FILES.items() if v[0] == r["id"].rsplit("-long-distance", 1)[0] and v[3] == "uitslag")
        r["source"]["file"] = rel(ev_dir(FILES[f][0]) / "bronnen" / FILES[f][1])
        r["source"]["name"] = FILES[f][1]
        if r["source"].get("other_sources"):
            for o in r["source"]["other_sources"]:
                g = next(g for g, v in FILES.items() if v[1] == o["name"])
                o["file"] = rel(ev_dir(FILES[g][0]) / "bronnen" / FILES[g][1])
    counts, log, pend = L.link_people(results, a.dry_run)
    if not a.dry_run:
        for slug, rs in per_event.items():
            d = ev_dir(slug); (d / "uitslagen").mkdir(parents=True, exist_ok=True)
            for r in rs: (d / "uitslagen" / f"{r['id']}.json").write_text(json.dumps(r, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
            (d / "event.json").write_text(json.dumps(event_doc(slug, rs), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        counting.apply(quiet=True)
    pend_extra = K.extra_proposals(results, a.dry_run)
    print(json.dumps({"dry_run": a.dry_run, "uitslagen": {r["id"]: r["source"]["verified"] for r in results}, "bronnen_verplaatst": moved,
                      "koppelen": counts, "open_voorstellen": len(pend) + len(pend_extra)}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
