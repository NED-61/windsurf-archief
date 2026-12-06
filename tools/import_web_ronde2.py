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
}


def ev_dir(slug):
    return ROOT / "archive/nl" / str(EVENTS[slug]["year"]) / slug


def dest_of(slug, fname, url):
    return ev_dir(slug) / "bronnen" / (Path(url).name if url else fname)


def bron(slug, i=0):
    fname, url = EVENTS[slug]["files"][i]
    d = dest_of(slug, fname, url)
    return d if d.exists() else WEB / fname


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


BUILDERS = [("nk-course-2003-0421", build_2003)]


def register_sources(dry, results):
    reg = A.load(); today = str(date.today()); moved = 0
    for slug, ev in EVENTS.items():
        for fname, url in ev["files"]:
            f, dest = WEB / fname, dest_of(slug, fname, url)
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
            "metadata_sources": ev["meta"], "notes": notes, "organizer": ev["organizer"]}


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
        if "AFWIJKING" in r["source"]["verified"] or "DUBBEL" in r["source"]["verified"]: report.append(f"LET OP {r['id']}: {r['source']['verified']}")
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
