#!/usr/bin/env python3
"""Sailwave results found in the source research, round 2 (5-6 December 2026; docs/bronnenonderzoek.md), mostly from the
Wayback Machine: the Holland Windsurfing Serie 2006-2011 (race days and season standings), North Sea Cup 2009, Open NK
Techno 293 2008-2010, Open NK Jeugd 2006/2007, Grote Prijs van Aalsmeer 2007/2008, Regiocup Midden 2008 and HWS 1 2026.
Added on 7 December 2026: the Holland Windsurfing Serie 2014-2016 (final standings and eight days of 2016) from watersportverbond.nl.

Which file per event, and the event data, are in tools/import_sailwave_ronde2.json (chosen from all copies by
tools/bronnenonderzoek/: per event the file with the per-class tables, the most rows and the newest snapshot).
Per race day of the Holland Windsurfing Serie Sailwave published two pages: the results per class and an 'Overall' finish
list ('LET OP !! Dit is een finishlijst zonder uitslag berekening in de klasse'). Only the per-class results are imported.
Before writing, every result is compared with the archive (same year, >= 80% of the same riders): already there = skipped.

Repeatable: python3 tools/import_sailwave_ronde2.py [--dry-run]
"""
import argparse, glob, json, os, re, sys, unicodedata
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import archive as A
import import_los as L
import import_keet as K
import sailwave_html as SW

SRC = "import_sailwave_ronde2"
L.SRC = SRC
K.SRC = SRC
RECEIVED = RETRIEVED = "2026-12-06"
INBOX = ROOT / "inbox/los"
CFG = json.loads((ROOT / "tools/import_sailwave_ronde2.json").read_text(encoding="utf-8"))
rel, sha, clean, norm = L.rel, L.sha, L.clean, L.norm
NAME_COLS = ("naam", "helmname", "name", "competitor", "naam stuurman", "crewname", "deelnemer")
NAME_FALLBACK = ("boat", "boot")          # Regiocup Midden 2008: de riders staan in de kolom Boat; alleen als er geen naamkolom is


def slugify(s):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")


def ev_dir(c):
    return ROOT / "archive" / c["scope"] / str(c["year"]) / c["slug"]


def dest_of(c):
    d = ev_dir(c)
    if c.get("private"): d = ROOT / "local-only" / d.relative_to(ROOT / "archive")          # original with places of residence: not in git
    return d / "bronnen" / Path(c["file"]).name


def bron(c):
    d = dest_of(c)
    return d if d.exists() else INBOX / c["file"]


def col(cells, names):
    for h, v in cells.items():
        if h.lower().strip() in names: return v.strip()
    return ""


def class_label(heading):
    h = re.sub(r"\s+(Klasse|Groep|Divisie|Fleet|Class)$", "", heading.strip(), flags=re.I)
    h = re.sub(r"^WindSurfing \+ ", "", h)
    return re.sub(r"Techno293", "Techno 293", h)


def wayback_of(path):
    t = Path(str(path) + ".txt")
    if t.exists():
        m = re.search(r"https?://web\.archive\.org/web/(\d+)/(\S+)", t.read_text(encoding="utf-8", errors="ignore").splitlines()[0])
        if m: return f"https://web.archive.org/web/{m.group(1)}/{m.group(2)}", m.group(2), m.group(1)
    return None, None, None


PEOPLE = sorted({n for p in json.loads((ROOT / "data/people.json").read_text(encoding="utf-8"))["people"] for n in [p["name"], *p.get("aliases", [])]})
REPAIRED = []
NAMES = {"Colin Idres": "Colin Idzes", "Erwin Idres": "Erwin Idzes",               # HWS 2014; in 2015 'Colin Idzes' with the same Kona (2415)
         "Diede Croonenburg": "Diede Croonenberg", "M.Heusinkveld": "M. Heusinkveld"}   # final standing 2016 against the day itself (9 October)


def repair(name):
    """A name in which the source itself has a broken character (U+FFFD, '?'): the one registered name that fits, else unchanged."""
    if name in NAMES: return NAMES[name]
    if "�" not in name: return name
    pat = re.compile("^" + re.escape(name).replace("�", ".{1,2}") + "$", re.I)
    hits = sorted({n for n in PEOPLE if pat.match(n)})
    if len(hits) == 1:
        REPAIRED.append(f"{name} -> {hits[0]}"); return hits[0]
    return name


def entries_of(tab):
    out = []
    for r in tab["rows"]:
        c = r["cells"]
        nat = col(c, ("nat", "nationality", "land"))
        sail = col(c, ("zeilnummer", "zeilnr", "zeilnr.", "sailno", "sail no", "sail number"))
        raw_name = clean(col(c, NAME_COLS) or ("" if any(h.lower().strip() in NAME_COLS for h in c) else col(c, NAME_FALLBACK)))
        if not norm(raw_name): raise SystemExit(f"rij zonder naam in '{tab['heading']}': {c}")      # een kolomkop die NAME_COLS niet kent
        e = {"rank": r["rank"], "person": None, "sail": (f"{nat} {sail}" if nat and sail and not sail.upper().startswith(nat.upper()) else sail) or None,
             "name": repair(raw_name)}
        mw = re.fullmatch(r"(.+?) \(([MW])\)", e["name"])                  # HWS 2026: 'Lennart Cnossen (M)'
        if mw: e.update(name=mw[1], gender="male" if mw[2] == "M" else "female")
        if e["name"] != raw_name: e["name_published"] = raw_name
        if nat: e["nationality"] = nat
        cat = col(c, ("klasse", "class"))
        if cat and tab["heading"].lower() in ("overall", ""): e["category"] = cat
        div = " ".join(x for x in (col(c, ("groep", "group", "divisie", "division", "divison")), col(c, ("da/ma", "dame/master", "sex", "m/v"))) if x)
        e["division"] = div or None
        club = col(c, ("vereniging", "club"))
        if club: e["club"] = club
        e["points"] = r["points"]
        e["race_remarks"] = r["codes"]
        e["discarded"] = r["discarded"]
        e["total"] = r["total"]
        e["net"] = r["net"]
        if r["rank_published"] and not re.fullmatch(r"\d+", r["rank_published"]): e["rank_published"] = r["rank_published"]
        out.append(e)
    return out


def checks(entries, tab):
    out = []
    n = len(entries)
    out.append(f"{n} riders" + (f" (bron: Entries {tab['entries']})" if tab["entries"] == n else (f"; AFWIJKING: bron meldt Entries {tab['entries']}" if tab["entries"] else "")))
    ranks = [e["rank"] for e in entries]
    ok = ranks and ranks[0] == 1 and all(b is not None and a is not None and a <= b <= i + 2 for i, (a, b) in enumerate(zip(ranks, ranks[1:])))
    out.append("plaatsen oplopend vanaf 1 (gedeelde plaatsen toegestaan)" if ok else f"AFWIJKING plaatsen: {ranks[:12]}")
    bad, unknown = [], 0
    for e in entries:
        if e["net"] is None or any(p is None for p in e["points"]):
            unknown += 1; continue
        s = sum(p for i, p in enumerate(e["points"], 1) if i not in e["discarded"])
        if abs(s - e["net"]) > 0.05: bad.append(f"{e['name']} {s:g} != {e['net']:g}")
    out.append("netto herrekend uit de racepunten zonder de weglatingen: " + ("gelijk" if not bad else "AFWIJKING: " + "; ".join(bad[:6]))
               + (f" ({unknown} rider(s) met een code zonder punten niet herrekend)" if unknown else ""))
    names = [norm(e["name"]) for e in entries]
    dup = sorted({x for x in names if names.count(x) > 1})
    out.append("geen dubbele namen" if not dup else f"DUBBELE NAMEN: {dup}")
    return out, (ok and not bad and (tab["entries"] in (None, n)))


def doc(c, rid, cls, cls_pub, entries, tab, src, chk, notes, wb):
    gender = "women" if re.search(r"dame|meisje|women|girls", cls_pub, re.I) else None
    eq = next((v for k, v in (("techno", "techno"), ("formula", "formula"), ("raceboard", "raceboard"), ("rs:x", "rsx")) if k in cls_pub.lower()), None)
    fmt = {"type": "fleet_racing", "races": tab["races"]}
    if tab["discards"] and tab["discards"].strip().isdigit(): fmt["discards"] = int(tab["discards"])
    if tab["to_count"] and tab["to_count"].strip().isdigit(): fmt["races_to_count"] = int(tab["to_count"])
    if c.get("season"): fmt["season_standings"] = True
    fmt["scoring_system"] = (f"{tab['scoring'].strip()} (Sailwave)" if tab["scoring"] else "Sailwave") + (f", zoals gepubliceerd: '{tab['caption']}'" if tab["caption"] else "")
    return {"schema_version": 1, "id": rid,
            "event": {"name": c["name"], "scope": c["scope"], "series": c["series"], "year": c["year"], "stop_number": c.get("stop"), "stops_known": None,
                      "date": c["date"], "location": c["location"], "discipline": c["discipline"], "gender": gender, "class": cls,
                      "class_label_published": cls_pub, "equipment": eq},
            "format": fmt,
            "source": {"name": src.name, "url": wb[0], "file": rel(src), "type": "html", "retrieved": c.get("retrieved", RETRIEVED),
                       "method": "BeautifulSoup (tools/sailwave_html.py): de Sailwave-tabel per klasse, cel voor cel; '(x)' = weggelaten, letters = code",
                       "metadata_sources": [], "verified": "; ".join(chk)},
            "coverage": "complete", "notes": notes, "entries": entries, "detail": {}}


def archive_index(skip_slugs):
    res = []
    for f in glob.glob(str(ROOT / "archive/*/*/*/uitslagen/*.json")):
        if Path(f).parent.parent.name in skip_slugs: continue
        d = json.loads(Path(f).read_text(encoding="utf-8"))
        if d.get("subranking_of"): continue
        ids = {" ".join(norm(e["name"]).split()[:3]) for e in d["entries"] if e.get("name") and len(norm(e["name"]).split()) >= 2}
        res.append((d["event"].get("year"), d["id"], ids, d["event"].get("date"), {norm(e["name"]): e.get("net") for e in d["entries"] if e.get("name")}))
    return res


def in_archive(entries, year, arch, day=None):
    """The result in the archive with the same riders, or None. Two known, different dates: then the scores must be the same as well (the same youth riders sail every day of a series)."""
    mine = {" ".join(norm(e["name"]).split()[:3]) for e in entries if e.get("name") and len(norm(e["name"]).split()) >= 2}
    if len(mine) < 4: return None
    for y, rid, ids, *more in arch:
        d, nets = more or (None, {})                                   # import_nvw_ronde2 has an index without dates and scores
        if y == year and ids and len(mine & ids) / min(len(mine), len(ids)) >= 0.8 and abs(len(mine) - len(ids)) <= max(3, 0.3 * len(mine)):
            both = [e for e in entries if norm(e["name"]) in nets]
            if day and d and day != d and sum(nets[norm(e["name"])] == e["net"] for e in both) < 0.6 * len(both): continue
            return rid
    return None


def build(c, arch, report):
    src = bron(c)
    d = SW.tables(src)
    tabs = [t for t in d["tables"] if t["rows"]]
    if c["tables"] == "classes" and any(t["heading"].lower() not in ("overall", "") for t in tabs):
        tabs = [t for t in tabs if t["heading"].lower() not in ("overall", "")]
    wb = wayback_of(src)
    out = []
    for t in tabs:
        entries = entries_of(t)
        cls = class_label(t["heading"]) or "Overall"
        rid = f"{c['slug']}-course-{slugify(cls)}"
        if any(x["id"] == rid for x in out): rid += f"-{len(out) + 1}"
        dup = in_archive(entries, c["year"], arch, c["date"])
        if dup:
            report.append(f"OVERGESLAGEN (al in archief als {dup}): {rid}"); continue
        chk, ok = checks(entries, t)
        if c.get("race_is_overall_place"):
            chk = [x if not x.startswith("netto herrekend") else "netto niet herrekend: de racekolom is de plaats over alle klassen samen, Total de plaats in de klasse (zie notes)" for x in chk]
            ok = all("AFWIJKING" not in x for x in chk)
        if not ok: report.append(f"LET OP {rid}: " + "; ".join(x for x in chk if "AFWIJKING" in x or "DUBBEL" in x))
        notes = [f"Gepubliceerd als '{d['title']} - {d['subtitle']} - {t['heading']}' (Sailwave)." if d["subtitle"] else f"Gepubliceerd als '{d['title']} - {t['heading']}' (Sailwave).",
                 f"Bron: bewaarde pagina in de Wayback Machine ({wb[2][:4]}-{wb[2][4:6]}-{wb[2][6:8]}), oorspronkelijk {wb[1]}." if wb[0] else "Bron: bewaarde pagina, gevonden in het bronnenonderzoek van december 2026.",
                 "Weggelaten scores staan in de bron tussen haakjes; een code zonder punten staat als null in points en de code in race_remarks."]
        if c["kind"] == "hws_day":
            notes.append(f"Wedstrijddag van de Holland Windsurfing Serie {c['year']}" + (f" (stop {c['stop']})" if c.get("stop") else "") + ", georganiseerd door " + (c.get("organizer") or "een van de clubs") + ". "
                         "Sailwave publiceerde per dag ook een 'Overall'-finishlijst over alle klassen ('finishlijst zonder uitslag berekening in de klasse'); die is niet overgenomen.")
            if not c["date"]: notes.append("De datum staat niet op de pagina." + (f" Stop {c['stop']} volgt uit de volgorde van de kolommen in de stand van het seizoen." if c.get("stop") else ""))
        if c.get("season"): notes.append(c.get("season_note") or "Seizoensstand: per wedstrijddag één score (de kolommen zijn de wedstrijddagen, zoals gepubliceerd); de dagen zelf staan als eigen wedstrijden in het archief waar ze gevonden zijn.")
        if c["tables"] == "overall" and t["heading"].lower() in ("overall", ""): notes.append("Eén klassement over alle klassen (Overall); de klasse per rider staat in category.")
        if c.get("extra_note"): notes.append(c["extra_note"])
        if d["notes"]: notes.append("Tekst op de pagina: " + " | ".join(d["notes"])[:300])
        out.append(doc(c, rid, cls, t["heading"], entries, t, src, chk, notes, wb))
        if c.get("provisional_note"): out[-1].update(provisional=True, provisional_note=c["provisional_note"])
    return out


def register_sources(dry, used):
    reg = A.load(); today = str(date.today()); moved = 0
    for c in CFG:
        if c["slug"] not in used: continue
        f, dest = INBOX / c["file"], dest_of(c)
        if f.is_file():
            h = sha(f)
            if dry: print(f"(dry-run) {rel(f)} -> {rel(dest.parent)}/"); continue
            if dest.exists():
                if sha(dest) != h: sys.exit(f"{rel(dest)} bestaat al met andere inhoud")
            else:
                dest.parent.mkdir(parents=True, exist_ok=True); os.rename(f, dest); moved += 1
                assert sha(dest) == h
        elif dest.is_file(): h = sha(dest)
        else: continue
        if dry: continue
        wb = wayback_of(dest)
        it = next((i for i in reg["items"] if i.get("sha256") == h), None)
        if it is None:
            it = {"ref": f"inbox/los/{c['file']}", "received": RECEIVED}; reg["items"].append(it)
        it.update({"type": "html", "status": "verwerkt", "updated": today, "scope": c["scope"], "channel": "los", "kind": "uitslag", "sha256": h, "archived": rel(dest),
                   "url": wb[0], "notes": f"bronnenonderzoek december 2026; {len(c.get('copies', []))} kopie(en) van dezelfde pagina in inbox/los/bronnenonderzoek-2026-12-05 niet apart geregistreerd"})
        txt = Path(str(f) + ".txt")
        if txt.exists() and not Path(str(dest) + ".txt").exists(): os.rename(txt, Path(str(dest) + ".txt"))
    if not dry: A.save(reg)
    return moved


def event_doc(c, rs):
    f = ev_dir(c) / "event.json"
    old = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
    notes = [f"Uitslag gevonden in het bronnenonderzoek van december 2026 (docs/bronnenonderzoek.md); gepubliceerd als '{c['published']}'."]
    if c.get("copies"): notes.append(f"Van dezelfde pagina zijn {len(c['copies'])} andere kopieën gevonden (andere datum in de Wayback Machine of andere route); de gebruikte is de volledigste en nieuwste.")
    notes += c.get("event_notes", [])
    if c.get("private"): notes.append("De woonplaatsen in de bron zijn niet overgenomen; het origineel staat daarom in local-only/ en niet in git.")
    return {**old, "event_slug": c["slug"], "scope": c["scope"], "name": c["name"], "series": c["series"], "year": c["year"], "stop_number": c.get("stop"),
            "stops_known": None, "date": c["date"], "date_end": c.get("date_end"), "location": c["location"], "discipline": c["discipline"],
            "classes": [r["id"] for r in rs], "metadata_sources": [], "notes": notes, **({"organizer": c["organizer"]} if c.get("organizer") else {})}


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--dry-run", action="store_true"); a = ap.parse_args()
    arch = archive_index({c["slug"] for c in CFG})
    report, per_event = [], {}
    for c in CFG:
        rs = build(c, arch, report)
        if rs: per_event[c["slug"]] = (c, rs)
    results = [r for _, rs in per_event.values() for r in rs]
    moved = register_sources(a.dry_run, set(per_event))
    counts, log, pend = L.link_people(results, a.dry_run)
    if not a.dry_run:
        for slug, (c, rs) in per_event.items():
            d = ev_dir(c); (d / "uitslagen").mkdir(parents=True, exist_ok=True)
            for r in rs:
                r["source"]["file"] = rel(dest_of(c))
                (d / "uitslagen" / f"{r['id']}.json").write_text(json.dumps(r, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
            (d / "event.json").write_text(json.dumps(event_doc(c, rs), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        reg = A.load()
        used = {}
        for slug, (c, rs) in per_event.items():
            used.setdefault(rel(dest_of(c)), []).extend(f"{rel(ev_dir(c))}/uitslagen/{r['id']}.json" for r in rs)
        for it in reg["items"]:
            if it.get("archived") in used:
                it.update(status="verwerkt", outputs=sorted(used[it["archived"]]))
                if "import_sailwave_ronde2" not in (it.get("notes") or ""): it["notes"] = (it.get("notes") or "") + "; verwerkt met tools/import_sailwave_ronde2.py"
        A.save(reg)
        import counting; counting.apply(quiet=True)
    pend_extra = K.extra_proposals(results, a.dry_run)
    print(json.dumps({"dry_run": a.dry_run, "wedstrijden": len(per_event), "uitslagen": len(results), "bronnen_verplaatst": moved,
                      "meldingen": report, "namen_hersteld": REPAIRED, "namen_met_kapot_teken": sorted({e["name"] for r in results for e in r["entries"] if "�" in (e["name"] or "")}), "koppelen": counts, "open_voorstellen": len(pend) + len(pend_extra)}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
