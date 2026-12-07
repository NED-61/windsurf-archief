#!/usr/bin/env python3
"""Windsurfer LT championships found in the source research of December 2026 (docs/bronnenonderzoek.md):

- NK Windsurfer LT 2021, Medemblik, 11-12 September: course races and long distance (two Sailwave pdfs, windsurferclass.nl)
- NK Windsurfer LT Long Distance 2024, Almere (ZW pdf, windsurferclass.nl)
- Open NK Windsurfer LT 2024, Workum, 6-8 September (ZW pdf, windsurferclass.nl)
- NK Windsurfer LT 2026, Medemblik, 21-23 August (ZW pdf, hollandwindsurfing.nl). The pdf holds two printouts: pages 1-3 after
  the first day (21 August, 3 races) and pages 4-16 with the final result (24 August, 7 races); only the final one is used.
  The names there carry the body weight: the original goes to local-only/ (not in git) and the weight is not copied.

Per event the overall result plus the sub-standings in the same pdf (weight classes, women, youth; subranking_of the overall).
The ZW pdfs are read with the ZW reader of tools/import_dagen.py (here also with '*' as discard mark).
Repeatable: python3 tools/import_lt_ronde2.py [--dry-run]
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
import import_lt as LT
import import_dagen as D
import sailwave_pdftext as P
import import_sailwave_ronde2 as SR          # before SRC below: this import sets L.SRC/K.SRC to its own name

SRC = "import_lt_ronde2"
L.SRC = SRC
K.SRC = SRC
RECEIVED = RETRIEVED = "2026-12-06"
WEB = ROOT / "inbox/los/bronnenonderzoek-2026-12-05/web"
rel, sha, clean, norm, cx = L.rel, L.sha, L.clean, L.norm, L.cx
NEWS_2021 = {"name": "Windsurfer LT Nederland: Einduitslag Windsurfer Dutch Open 2021 (bericht van 13 september 2021, Wayback Machine)",
             "url": "https://web.archive.org/web/20210927170359/https://www.windsurferclass.nl/2021/09/13/einduitslag-windsurfer-dutch-open-2021/",
             "used_for": "11-12 september 2021 in Medemblik; 45 deelnemers, zeven course races en een long distance"}
WLT_PAGE = {"name": "Windsurfer LT Nederland: Uitslagen", "url": "https://windsurferclass.nl/uitslagen/"}

EVENTS = {
    "nk-windsurfer-lt-long-distance-2021": dict(year=2021, name="NK Windsurfer LT Long Distance 2021", series="NK Windsurfer LT Long Distance", discipline="long_distance",
        date="2021-09-11", date_end="2021-09-12", location="Medemblik", organizer="Windsurfer LT Nederland", file="2021-NK-LT-longdistance.pdf",
        url="https://windsurferclass.nl/wp-content/uploads/2021/09/Einduitslag-NK-Windsurfer-2021-Long-Distance.pdf", private=False, meta=[NEWS_2021],
        notes=["Gevaren in het weekend van het NK Windsurfer LT 2021 (nk-windsurfer-lt-2021); op welke van de twee dagen staat niet in de bronnen.",
               "De pdf heet 'Einduitslag NK Windsurfer 2021 Long Distance'. In de pdf zelf staat 'Tussenstand ONK Windsurfer LT' boven de uitslag van de ene race."]),
    "nk-windsurfer-lt-2021": dict(year=2021, name="NK Windsurfer LT 2021", series="NK Windsurfer LT", discipline="course_race",
        date="2021-09-11", date_end="2021-09-12", location="Medemblik", organizer="Windsurfer LT Nederland", retrieved="2026-12-07",
        file="../wayback/20240701082612_dsurferclass.nl_wp-content_uploads_2021_09_Einduitslag-NK-Windsurfer-2021-Course-Races.pdf",
        url="https://windsurferclass.nl/wp-content/uploads/2021/09/Einduitslag-NK-Windsurfer-2021-Course-Races.pdf", private=False, meta=[NEWS_2021],
        notes=["Ook aangekondigd als 'Windsurfer Dutch Open 2021'. In hetzelfde weekend was het NK Long Distance van deze klasse (nk-windsurfer-lt-long-distance-2021)."]),
    "nk-windsurfer-lt-long-distance-2024": dict(year=2024, name="NK Windsurfer LT Long Distance 2024", series="NK Windsurfer LT Long Distance", discipline="long_distance",
        date="2024-05-26", date_end=None, location="Almere", organizer="Windsurfer LT Nederland", file="2024-NK-LT-longdistance-Almere.pdf",
        url="https://windsurferclass.nl/wp-content/uploads/2024/05/Resultaten-Windsurfer-LT-NK-Longdistance-2024-Almere-26-mei-2024-1.pdf", private=False,
        meta=[{**WLT_PAGE, "used_for": "'23 mei 2024 LT NK Long Distance: Almere' met de link naar deze pdf (geraadpleegd 6 december 2026)"}],
        notes=["Datum: de bestandsnaam noemt 26 mei 2024 (een zondag; de pdf is afgedrukt op 28 mei 2024), de uitslagenpagina van Windsurfer LT Nederland 23 mei 2024. Aangehouden: 26 mei. AANNAME."]),
    "onk-windsurfer-lt-2024": dict(year=2024, name="Open NK Windsurfer LT 2024", series="NK Windsurfer LT", discipline="course_race",
        date="2024-09-06", date_end="2024-09-08", location="Workum", organizer="Windsurfer LT Nederland", file="2024-ONK-LT-Workum.pdf",
        url="https://windsurferclass.nl/wp-content/uploads/2024/09/Windsurfer-LT-Nederland-2024-ONK-Workum-Uitslagen-final.pdf", private=False,
        meta=[{**WLT_PAGE, "used_for": "'6-8 september 2024 Open Dutch Championship Workum - Overall Results' met de link naar deze pdf (geraadpleegd 6 december 2026)"}],
        notes=["Op de uitslagenpagina staan ook aparte pdf's met de uitslag per gewichtsklasse A-D (afgeleid uit het totaalklassement) en per gewichtsgroep Light/Medium/Heavy; die zijn niet apart opgehaald. De groepen Light, Medium en Heavy staan ook in deze pdf."]),
    "nk-windsurfer-lt-2026": dict(year=2026, name="NK Windsurfer LT 2026", series="NK Windsurfer LT", discipline="course_race",
        date="2026-08-21", date_end="2026-08-23", location="Medemblik", organizer="Windsurfer LT Nederland", file="2026-NK-Windsurfer-LT-Medemblik.pdf",
        url="https://hollandwindsurfing.nl/wp-content/uploads/2026/08/Results-NK2026.pdf", private=True, pages=range(4, 17), meta=[],
        notes=["Gepubliceerd als 'Medemblik Dutch Nationals'. Data 21-23 augustus 2026 volgens de aankondiging bij de uitslag (bronnenonderzoek); de pdf van de einduitslag is afgedrukt op 24 augustus 2026.",
               "De pdf bevat ook een tussenstand na de eerste dag (pagina's 1-3, afgedrukt 21 augustus, drie races, alleen de groepen A, B en Dames); die is niet overgenomen."]),
}

PARTS = [(r"^Windsurfer LT$", "overall", "Overall", None), (r"/ A\b", "a", "Gewichtsklasse A", None), (r"/ B\b", "b", "Gewichtsklasse B", None),
         (r"/ C\b", "c", "Gewichtsklasse C", None), (r"/ D\b", "d", "Gewichtsklasse D", None), (r"/ Dames", "dames", "Dames", "women"),
         (r"/ JEUGD", "jeugd", "Jeugd (U25)", None), (r"/ Woman light", "dames-light", "Dames light", "women"), (r"/ Woman medium", "dames-medium", "Dames medium", "women"),
         (r"/ Heavy", "heavy", "Heavy", None), (r"/ Light", "light", "Light", None), (r"/ Medium", "medium", "Medium", None)]


def part_of(table):
    return next(p for p in PARTS if re.search(p[0], table, re.I))


def ev_dir(slug):
    return ROOT / "archive/nl" / str(EVENTS[slug]["year"]) / slug


def dest_of(slug):
    ev = EVENTS[slug]
    base = ROOT / "local-only/nl" if ev["private"] else ROOT / "archive/nl"
    return base / str(ev["year"]) / slug / "bronnen" / Path(ev["url"]).name


def saved(slug):
    return Path(os.path.normpath(WEB / EVENTS[slug]["file"]))


def bron(slug):
    d = dest_of(slug)
    return d if d.exists() else saved(slug)


# ---------------------------------------------------------------- ZW reader (as import_dagen.parse_zw_dag, plus '*' = discarded and a page range)
def parse_zw(path, pages=None):
    tables, cur = [], None
    with pdfplumber.open(path) as pdf:
        for pi, pg in enumerate(pdf.pages, 1):
            if pages and pi not in pages: continue
            lines = L.lines_of(pg, tol=2.5)
            diag = [l for l in pg.lines if abs(l["x1"] - l["x0"]) > 3 and abs(l["bottom"] - l["top"]) > 1.5]
            hi = next((i for i, ws in enumerate(lines) if ws[0]["text"] == "Nr"), None)
            assert hi is not None, f"geen kopregel op pagina {pi}"
            hdr = [" ".join(w["text"] for w in ws) for ws in lines[:hi]]
            hw = lines[hi]
            racecols = [(w["text"], w["x1"]) for w in hw if w["text"].isdigit()]
            name = next(h for h in hdr if h.startswith("Uitslag:")).split(":", 1)[1].strip()
            if cur is None or cur["table"] != name:
                cur = {"table": name, "header": hdr, "races": [r for r, _ in racecols], "rows": {}, "pages": [], "ndiag": 0, "stars": 0}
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
                    txt = w["text"]
                    if txt.endswith("*"):
                        txt = txt[:-1]; row["struck"].append(rc); cur["stars"] += 1
                    assert txt.isdigit() or txt in LT.ZW_CODES, f"onbekende cel: pagina {pi}, Nr {row['nr']}, '{w['text']}'"
                    row["cells"][rc] = txt
                    mx, my = cx(w), (w["top"] + w["bottom"]) / 2
                    if any(l["x0"] - 1 <= mx <= l["x1"] + 1 and min(l["top"], l["bottom"]) - 1 <= my <= max(l["top"], l["bottom"]) + 1 for l in diag):
                        if rc not in row["struck"]: row["struck"].append(rc)
                cur["rows"][len(cur["rows"]) + 1] = row
    for t in tables:
        nrs = [r["nr"] for r in t["rows"].values()]
        assert nrs[0] == 1 and nrs == sorted(nrs) and all(n == i + 1 or n == nrs[i - 1] for i, n in enumerate(nrs)), f"{t['table']}: Nr loopt niet door: {nrs}"
        assert all(len(r["cells"]) == len(t["races"]) for r in t["rows"].values()), f"{t['table']}: onvolledige rij"
    return tables


NAME_LMH = re.compile(r"^(?P<name>[^,]+), (?P<lmh>[LMH])$")          # 'Naam, M' (Workum 2024: gewichtsgroep Light/Medium/Heavy)
LMH = {"L": "Light", "M": "Medium", "H": "Heavy"}


def entries_zw(t, divisions):
    out = []
    for r in t["rows"].values():
        m = NAME_LMH.match(r["naamcel"]) or D.name_parts(r["naamcel"])
        g = m.groupdict()
        name, sail = clean(m["name"]), f"{r['nat']} {r['sailno']}"
        e = {"rank": r["nr"], "person": None, "sail": sail, "name": name, "nationality": r["nat"]}
        if g.get("g"): e["gender"] = "male" if g["g"] == "Man" else "female"
        e["division"] = LMH.get(g.get("lmh")) or g.get("div") or divisions.get((sail, name))
        e["points"] = [float(r["cells"][rc]) if r["cells"][rc].isdigit() else None for rc in t["races"]]
        e["race_remarks"] = {rc: r["cells"][rc].upper() for rc in t["races"] if not r["cells"][rc].isdigit()}
        e["discarded"] = sorted(t["races"].index(rc) + 1 for rc in r["struck"])
        e["total"] = None
        e["net"] = LT.num(r["punten"])
        out.append(e)
    return out


def doc(slug, rid, cls, cls_pub, gender, entries, fmt, src, stype, method, checks, notes, **extra):
    ev = EVENTS[slug]
    return {"schema_version": 1, "id": rid,
            "event": {"name": ev["name"], "scope": "nl", "series": ev["series"], "year": ev["year"], "stop_number": None, "stops_known": None,
                      "date": ev["date"], "location": ev["location"], "discipline": ev["discipline"], "gender": gender,
                      "class": cls, "class_label_published": cls_pub, "equipment": "LT"},
            "format": fmt,
            "source": {"name": Path(ev["url"]).name, "url": ev["url"], "file": rel(dest_of(slug)), "type": stype, "retrieved": ev.get("retrieved", RETRIEVED), "method": method,
                       "metadata_sources": ev["meta"], "verified": "; ".join(checks)},
            "coverage": "complete", **extra, "notes": notes, "entries": entries, "detail": {}}


def build_zw(slug):
    ev = EVENTS[slug]
    src = bron(slug)
    T = parse_zw(src, ev.get("pages"))
    assert part_of(T[0]["table"])[1] == "overall", T[0]["table"]
    key = lambda r: (f"{r['nat']} {r['sailno']}", clean((NAME_LMH.match(r["naamcel"]) or D.name_parts(r["naamcel"]))["name"]))
    divisions = {}
    for t in T[1:]:
        p = part_of(t["table"])
        if p[1] in ("a", "b", "c", "d"):
            for r in t["rows"].values(): divisions[key(r)] = p[1].upper()
    hdr = " ".join(T[0]["header"])
    m = re.search(r"met (\d+) aftrekwedstrijd", hdr)
    discards = int(m.group(1)) if m else 0
    rrs = next((h for h in T[0]["header"] if h.startswith("RRS")), None)
    oid = f"{slug}-overall"
    weight = any(re.search(r"\d kg$", r["naamcel"]) for t in T for r in t["rows"].values())
    assert weight == ev["private"], f"{slug}: gewicht in de namen = {weight}, private = {ev['private']}"
    out = []
    for t in T:
        p = part_of(t["table"])
        entries = entries_zw(t, divisions)
        chk, rule, dev = D.dag_checks(entries, t, discards)
        fmt = {"type": "fleet_racing", "races": t["races"], "discards": discards,
               "scoring_system": (f"{rrs} (ZW)" if rrs else "lage punten (ZW)") + (f"; codes volgens regel {rule[0]}: {rule[1]}" if rule else ""),
               "code_points_published": False, "code_points_basis": "afgeleid: de regel die alle gepubliceerde netto-scores verklaart; de bron toont bij een code geen punten. Alleen voor de controle gebruikt."}
        shown = [h for h in t["header"] if not h.startswith(("Punten houden", "Regel A5.3", "RRS", "Basis config"))]
        notes = ["Gepubliceerd als '" + " - ".join(shown) + "' (ZW Zeilwedstrijden programma).",
                 "Codes staan in de bron in kleine letters en zonder punten: in points staat null en de code (in hoofdletters) in race_remarks."
                 + (f" Weggelaten scores zijn {'met een sterretje gemarkeerd' if t['stars'] else 'schuin doorgestreept'} ({discards} per rider)." if discards else "")]
        if ev["private"]: notes.append("Het lichaamsgewicht dat in de bron achter de namen staat is niet overgenomen; het origineel staat daarom niet in de openbare repository (local-only/).")
        if any(NAME_LMH.match(r["naamcel"]) for r in t["rows"].values()): notes.append("De letter achter de naam (L, M, H) is de gewichtsgroep Light, Medium of Heavy; die staat in division.")
        elif p[1] == "overall" and divisions: notes.append("De gewichtsklasse (division) is afgeleid uit de tabellen A-D in dezelfde pdf.")
        missing = [rc for rc in T[0]["races"] if rc not in t["races"]]
        if missing:
            over = {key(r): r for r in T[0]["rows"].values()}
            assert all(not over[key(r)]["cells"][rc].isdigit() for r in t["rows"].values() for rc in missing), f"{t['table']}: ontbrekende race met finish"
            notes.append(f"Race {', '.join(missing)} ontbreekt in deze tabel: geen enkele rider uit deze groep is daarin gefinisht (in het totaalklassement staat bij allemaal een code); het ZW-programma laat zo'n kolom weg. De punten zijn binnen deze groep over de overige {len(t['races'])} races geteld.")
        extra = {}
        if p[1] != "overall":
            notes.append(f"Deelklassement van {oid}: dezelfde races, met de plaatsen per race opnieuw geteld binnen deze groep. Telt in het archief niet als extra start.")
            extra["subranking_of"] = oid
        if dev:
            for e in entries:
                if any(d["rider"] == e["name"] for d in dev): e["flag"] = "netto in de bron wijkt af van de som van de getoonde racepunten (zie notes)"
            notes.append("Afwijking in de bron, niet gecorrigeerd: bij " + ", ".join(f"{d['rider']} ({d['published']:g} gepubliceerd, {d['recomputed']:g} uit de racepunten)" for d in dev)
                         + ". Een half punt verschil hoort bij een gedeelde plaats in een race; de bron toont dan het afgeronde getal.")
        d = doc(slug, f"{slug}-{p[1]}", p[2], t["table"], p[3], entries, fmt, src, "pdf",
                LT.ZW_METHOD.replace("; bij een tabel over twee pagina's zijn de rijen op 'Nr' samengevoegd", "; rijen in volgorde (gedeelde plaatsen mogelijk)")
                + ("; '*' achter een score = weggelaten" if t["stars"] else ""), chk, notes, **extra)
        if dev: d["detail"]["deviations"] = dev
        out.append(d)
    return out


def build_2021(slug):
    ld = EVENTS[slug]["discipline"] == "long_distance"
    src = bron(slug)
    d = P.tables(src)
    t = d["tables"][0]
    entries = []
    for r in t["rows"]:
        c = r["cells"]
        e = {"rank": r["rank"], "person": None, "sail": f"{c['Nat']} {c['Zeil']}", "name": clean(f"{c['Voornaam']} {c['Achternaam']}"), "nationality": c["Nat"],
             "division": c["Gewicht"] if c["Gewicht"] in "ABCD" else None}
        if c["Division"] in ("men", "women"): e["gender"] = "male" if c["Division"] == "men" else "female"
        if c["Division"] == "youth": e["subdivision"] = "youth"
        e.update(points=r["points"], race_remarks=r["codes"], discarded=r["discarded"], total=r["total"], net=r["net"])
        if r["rank_published"]: e["rank_published"] = r["rank_published"]
        entries.append(e)
    chk, ok = SR.checks(entries, t)
    fmt = {"type": "fleet_racing", "races": t["races"], "discards": int(t["discards"]), "races_to_count": int(t["to_count"]),
           "scoring_system": f"{t['scoring']} (Sailwave), zoals gepubliceerd: '{t['caption']}'; DNC = 46 punten (aantal inschrijvingen + 1)"}
    notes = ["Gepubliceerd als '" + " - ".join(d["titles"]) + "' (Sailwave, afgedrukt als pdf)." + (" Eén race over de lange afstand." if ld else ""),
             "De kolom 'Gewicht' bevat de gewichtsklasse (A-D, F bij de vrouwen), geen lichaamsgewicht: A-D staat in division. De kolom Division (men, women, youth) staat in gender en, voor youth, in subdivision.",
             "Riders met DNC staan in de bron met plaats 37 en 46 punten; ze tellen in het archief niet als deelnemer (zie counted)." if ld else
             "Bij een code staan de punten zoals gepubliceerd in points en de code in race_remarks."]
    return [doc(slug, f"{slug}-overall", "Overall", "Overall", None, entries, fmt, src, "pdf", P_METHOD, chk, notes)], ok


P_METHOD = "pdfplumber: woordposities (tools/sailwave_pdftext.py; Sailwave-uitslag als pdf afgedrukt); elk woord bij de kolom met het dichtstbijzijnde kopmidden"


def register_sources(dry, results):
    reg = A.load(); today = str(date.today()); moved = 0
    for slug, ev in EVENTS.items():
        f, dest = saved(slug), dest_of(slug)
        if f.is_file():
            h = sha(f)
            if dry: print(f"(dry-run) {rel(f)} -> {rel(dest)}" + (" (niet in git)" if ev["private"] else "")); continue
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
        it.update({"type": "pdf", "status": "verwerkt", "updated": today, "scope": "nl", "channel": "los", "kind": "uitslag", "sha256": h, "archived": rel(dest),
                   "url": ev["url"], "notes": "bronnenonderzoek december 2026; verwerkt met tools/import_lt_ronde2.py" + ("; " + LT.ZW_PRIV if ev["private"] else ""),
                   "outputs": sorted(f"{rel(ev_dir(slug))}/uitslagen/{r['id']}.json" for r in results if r["id"].startswith(slug + "-"))})
    if not dry: A.save(reg)
    return moved


def event_doc(slug, rs):
    ev = EVENTS[slug]
    f = ev_dir(slug) / "event.json"
    old = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
    notes = ["Uitslag gevonden in het bronnenonderzoek van december 2026 (docs/bronnenonderzoek.md)."] + ev["notes"]
    return {**old, "event_slug": slug, "scope": "nl", "name": ev["name"], "series": ev["series"], "year": ev["year"], "stop_number": None, "stops_known": None,
            "date": ev["date"], "date_end": ev["date_end"], "location": ev["location"], "discipline": ev["discipline"], "classes": [r["id"] for r in rs],
            "metadata_sources": ev["meta"], "notes": notes, "organizer": ev["organizer"]}


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--dry-run", action="store_true"); a = ap.parse_args()
    per_event, report = {}, []
    for slug in ("nk-windsurfer-lt-long-distance-2021", "nk-windsurfer-lt-2021"):
        rs, ok = build_2021(slug); per_event[slug] = rs
        if not ok: report.append(f"LET OP {slug}: " + rs[0]["source"]["verified"])
    for slug in ("nk-windsurfer-lt-long-distance-2024", "onk-windsurfer-lt-2024", "nk-windsurfer-lt-2026"):
        per_event[slug] = build_zw(slug)
    results = [r for rs in per_event.values() for r in rs]
    import counting
    for r in results:
        for e in counting.uncounted(r): e["counted"] = False
    for r in results:
        if "AFWIJKING" in r["source"]["verified"] or "DUBBEL" in r["source"]["verified"]: report.append(f"LET OP {r['id']}: {r['source']['verified']}")
    moved = register_sources(a.dry_run, results)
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
