#!/usr/bin/env python3
"""Results found in the search for race reports of 8 December 2026 (docs/verhalen.md):

- Ronde om Texel 2016: 'Texel Race - Open Nederlands Kampioenschap Marathon Windsurfen', Sunday 26 June 2016 (news item on windsurfing.nl).
  Only the 17 riders who finished, in order, without times. The page holds the ages of young riders: the original stays in local-only/.
- Grote Prijs van Aalsmeer 2010 (wsca.nl, Wayback Machine): ten classes, with the clock time at the finish.

The originals are copied from local-only/verhalenonderzoek-2026-12-08/ (that folder stays complete).
Repeatable: python3 tools/import_verslagen.py [--dry-run]
"""
import argparse, json, re, shutil, sys
from datetime import date
from pathlib import Path

from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import archive as A
import counting
import import_los as L
import import_keet as K

SRC = "import_verslagen"
L.SRC = SRC
K.SRC = SRC
RECEIVED = RETRIEVED = "2026-12-08"
INBOX = ROOT / "local-only/verhalenonderzoek-2026-12-08"
rel, sha, clean, norm = L.rel, L.sha, L.clean, L.norm

NEWS = "https://www.windsurfing.nl/index.php/windsurf-nieuws/"
W1363 = {"name": "windsurfing.nl: Dirk Doppenberg wint Grote Prijs van Aalsmeer (7 oktober 2010)", "url": NEWS + "1363-dirk-doppenberg-wint-grote-prijs-van-aalsmeer",
         "used_for": "17e editie, start om 12:30 uur op de Westeinderplassen, 'meer dan 80 windsurfers', Dirk Doppenberg overall-winnaar"}

EVENTS = {
    "ronde-om-texel-2016": dict(
        year=2016, name="Ronde om Texel 2016", series="Ronde om Texel", date="2016-06-26", location="Texel (start en finish bij Paal 9)", organizer="Surfclub Texel",
        file="live/web/windsurfing.nl_index.php_windsurf-nieuws_1833-amado-vrieswijk-snelste-windsurfer-rond-texel.html",
        url=NEWS + "1833-amado-vrieswijk-snelste-windsurfer-rond-texel", private="originele pagina in local-only/ (niet in git): er staan leeftijden van jonge riders op", meta=[],
        notes=["Gevaren als 'Texel Race - Open Nederlands Kampioenschap Marathon Windsurfen' op zondag 26 juni 2016. De race van zaterdag 25 juni kon niet rond het eiland; Surfclub Texel zette daarna binnen een dag deze race op als clubwedstrijd.",
               "Van de 23 gestarte windsurfers haalden er 17 de finish. De namen van de andere zes staan niet in de bron."]),
    "gpa-2010": dict(
        year=2010, name="Grote Prijs van Aalsmeer 2010", short_name="GPA 2010", series="Grote Prijs van Aalsmeer", date="2010-10-03", location="Westeinderplassen, Aalsmeer",
        organizer="Wind Surf Club Aalsmeer (WSCA)", file="wayback/20101006132942_www.wsca.nl_80_website_archives_290",
        url="https://web.archive.org/web/20101006132942/http://www.wsca.nl:80/website/archives/290", private=None, meta=[W1363],
        notes=["17e editie, zondag 3 oktober 2010: de uitslag is die dag op wsca.nl geplaatst, en windsurfing.nl schrijft op 7 oktober 'afgelopen zondag'.",
               "Op de pagina staan 73 riders in tien klassen. Windsurfing.nl noemt 'meer dan 80' deelnemers, en bij de trefwoorden van de pagina staat ook 'Open Class', maar daarvan is geen uitslag geplaatst."]),
}


# ---------------------------------------------------------------- files
def ev_dir(slug):
    return ROOT / "archive/nl" / str(EVENTS[slug]["year"]) / slug


def dest_of(slug):
    ev = EVENTS[slug]
    name = Path(ev["file"]).name
    if not name.endswith(".html"): name += ".html"                     # saved page without an extension
    base = ROOT / "local-only/nl" / str(ev["year"]) / slug if ev["private"] else ev_dir(slug)
    return base / "bronnen" / name


def bron(slug):
    d = dest_of(slug)
    return d if d.exists() else INBOX / EVENTS[slug]["file"]


def lines_of(slug):
    """The text lines of the page; a line of the source is one line here (also when it holds tabs or double spaces)."""
    s = BeautifulSoup(bron(slug).read_bytes().decode("utf-8"), "html.parser")
    for br in s.find_all("br"): br.replace_with("\n")
    return [c for x in s.get_text("\n").splitlines() if (c := clean(x.replace("\xa0", " ")))]


def named(pub, name):
    return {"name": name} if name == pub else {"name": name, "name_published": pub}


def checks(entries):
    names = [norm(e["name"]) for e in entries]
    placed = [e["rank"] for e in entries if e["rank"]]
    return [f"{len(entries)} riders ({len(placed)} gefinisht)", "volgorde zonder gaten" if placed == list(range(1, len(placed) + 1)) else f"AFWIJKING plaatsen: {placed}",
            "geen dubbele namen" if len(set(names)) == len(names) else "DUBBELE NAMEN"]


def doc(slug, rid, cls, cls_pub, equipment, gender, entries, fmt, method, chk, notes, **extra):
    ev = EVENTS[slug]
    return {"schema_version": 1, "id": rid,
            "event": {"name": ev["name"], "scope": "nl", "series": ev["series"], "organizer": ev["organizer"], "year": ev["year"], "stop_number": None, "stops_known": None, "date": ev["date"],
                      "location": ev["location"], "discipline": "long_distance", "gender": gender, "class": cls, "class_label_published": cls_pub, "equipment": equipment},
            "format": {"type": "long_distance", "laps_published": False, **fmt},
            "source": {"name": dest_of(slug).name, "url": ev["url"], "file": rel(dest_of(slug)), "type": "html", "retrieved": RETRIEVED, "method": method,
                       "metadata_sources": ev["meta"], "verified": "; ".join(chk)},
            "coverage": "complete", **extra, "notes": notes, "entries": entries, "detail": {}}


# ---------------------------------------------------------------- Ronde om Texel 2016
def build_texel_2016():
    slug = "ronde-om-texel-2016"
    lines = lines_of(slug)
    title = "Uitslag Texel Race - Open Nederlands Kampioenschap Marathon Windsurfen"
    i = lines.index(title) + 1
    entries = []
    while m := re.match(r"^(\d+) (.+)$", lines[i]):
        name, _, land = m[2].partition(" - ")
        e = L.ld_entry(int(m[1]), name)
        if land: e["country_published"] = land
        if land == "Belgie": e["nationality"] = "BEL"
        entries.append(e); i += 1
    assert len(entries) == 17 and lines[i] == "Bron: Surfclub Texel", (len(entries), lines[i])
    assert any("17 van de 23 gestarte windsurfers" in x for x in lines)
    return [doc(slug, f"{slug}-long-distance-windsurf", "Windsurf", title.removeprefix("Uitslag "), None, "open", entries,
                {"ranking": "volgorde van finishen na één ronde om het eiland", "rank_basis": "gepubliceerd", "times_published": False},
                "BeautifulSoup: de genummerde tekstregels onder het kopje van de uitslag", checks(entries) + ["17 finishers, gelijk aan het aantal in het verslag"],
                ["Gepubliceerd in het nieuwsbericht 'Amado Vrieswijk snelste windsurfer Rond Texel' op windsurfing.nl (27 juni 2016; bron volgens het bericht: Surfclub Texel).",
                 "Alleen plaatsen en namen, zonder zeilnummers en tijden. Van de winnaar noemt het bericht de tijd: 2 uur en 31 minuten.",
                 "Bij Amado Vrieswijk staat 'Bonaire' en bij Thomas Broucke 'Belgie' achter de naam (in country_published); bij de anderen staat geen land.",
                 "De leeftijden die in het bericht staan zijn niet overgenomen; de originele pagina staat daarom niet in git."],
                coverage="partial", coverage_note="De bron noemt alleen de 17 windsurfers die de finish haalden. Er zijn er 23 gestart; de namen van de andere zes staan er niet in.")]


# ---------------------------------------------------------------- Grote Prijs van Aalsmeer 2010
GPA10 = {"Rookies Jongens": ("rookies-jongens", "Rookies jongens", None, "men", 6), "Rookies Meisjes": ("rookies-meisjes", "Rookies meisjes", None, "women", 3),
         "BIC Techno Jongens": ("bic-techno-jongens", "Bic Techno jongens", "techno", "men", 7), "BIC Techno Meisjes": ("bic-techno-meisjes", "Bic Techno meisjes", "techno", "women", 3),
         "RS:X Jongens": ("rsx-jongens", "RS:X jongens", "RSX", "men", 10), "RS:X Meisjes": ("rsx-meisjes", "RS:X meisjes", "RSX", "women", 6),
         "Formula Windsurfing Heren": ("formula-heren", "Formula heren", "formula", "men", 20), "Formula Windsurfing Masters": ("formula-masters", "Formula masters", "formula", None, 10),
         "Formula Windsurfing Dames": ("formula-dames", "Formula dames", "formula", "women", 2), "Formula Windsurfing Jeugd": ("formula-jeugd", "Formula jeugd", "formula", None, 6)}
ORDER = ["Formula", "RS:X", "BIC", "Rookies"]                          # on the site: the main class first (the source starts with the rookies)
PART = {"van", "der", "den", "de", "'t", "‘t"}


def turn_name(pub):
    """'Hoff van ‘t Mathijs' -> "Mathijs van 't Hoff": surname, then the particles, then the first name."""
    w = pub.split(); k = 1
    while k < len(w) - 1 and w[k].lower() in PART: k += 1
    return " ".join([x[:1].upper() + x[1:] for x in w[k:]] + [x.lower().replace("‘", "'") for x in w[1:k]] + [w[0]])


def build_gpa_2010():
    slug, per, cur = "gpa-2010", {}, None
    for x in lines_of(slug):
        if m := re.fullmatch(r"(.+) – GPA2010", x): cur = per.setdefault(m[1], []); continue
        if cur is None or re.match(r"Naam\s+Zeilnummer", x): continue
        if x.startswith("Via deze link"): break
        # name: the words before the first one with a digit or the start of a sail number in two parts ('X III', 'XX 1', 'Ned X', 'B 52')
        m = re.fullmatch(r"(?P<rest>.+?)(?: (?P<code>DNF|dsq))? (?P<time>\d\d:\d\d(?::00)?)(?: (?P<com>PRO))?", x)
        assert m, x
        w = m["rest"].split()
        k = next(i for i, t in enumerate(w) if i >= 2 and (re.search(r"\d", t) or t in {"X", "XX", "Ned", "B"}))
        pub, code = " ".join(w[:k]), (m["code"] or "").upper() or None
        e = {"rank": None if code else sum(1 for y in cur if y["rank"]) + 1, "person": None, "sail": " ".join(w[k:]), **named(pub, turn_name(pub)), "division": None, "total": None, "net": None,
             "laps": None, "time": m["time"][:5], "remark": code}
        if len(m["time"]) > 5: e["time_published"] = m["time"]
        if m["com"]: e["comment_published"] = m["com"]
        cur.append(e)
    assert {k: len(v) for k, v in per.items()} == {k: v[4] for k, v in GPA10.items()}, {k: len(v) for k, v in per.items()}
    out = []
    for pub, entries in sorted(per.items(), key=lambda kv: ORDER.index(kv[0].split()[0])):
        cs, label, equip, gender, _ = GPA10[pub]
        for e in entries:
            if gender: e["gender"] = {"men": "male", "women": "female"}[gender]
        t = [L.secs(e["time"] + ":00") for e in entries if e["rank"]]
        chk = checks(entries) + ["volgorde klopt met de finishtijd" if t == sorted(t) else "AFWIJKING: volgorde klopt niet met de finishtijd"]
        notes = [f"Gepubliceerd als '{pub} – GPA2010' in het bericht 'Uitslag Grote Prijs van Aalsmeer 2010' op wsca.nl (3 oktober 2010), bewaard in de Wayback Machine (2010-10-06).",
                 "De bron geeft geen plaatsnummers; de plaats is de volgorde in de lijst, en die is op finishtijd.",
                 "'Finish tijd' is de kloktijd bij de finish, niet de gevaren tijd. Volgens windsurfing.nl was de start 'exact om 12:30 uur'; de club noemt een nieuw record van 1:01 uur. Met de 13:36 van winnaar Dirk Doppenberg past dat niet precies bij "
                 "elkaar, daarom is er geen gevaren tijd uitgerekend.",
                 "De bron zet de achternaam voorop ('Hoff van ‘t Mathijs'); in name staat de gewone volgorde, in name_published de tekst uit de bron. Tikfouten zijn niet verbeterd.",
                 "Een deel van de klassen staat in de bron met seconden, altijd ':00'; in time zonder, de gepubliceerde notatie staat in time_published.",
                 "Zeilnummers zoals gepubliceerd; nummers met een X zijn kennelijk nummers van de organisatie voor riders zonder eigen nummer."]
        codes = {e["remark"] for e in entries if e["remark"]}
        if "DNF" in codes: notes.append("Wie DNF heeft is gestart en telt mee als deelnemer; die regels hebben geen plaats, maar in de bron wel een tijd.")
        if "DSQ" in codes: notes.append("Vier riders zijn gediskwalificeerd ('dsq'). Volgens windsurfing.nl hielden drie riders, onder wie Dennis Littel, zich bij het eerste rondingspunt niet aan het parcours. Hun tijd staat wel in de bron, een plaats niet.")
        if any(e.get("comment_published") for e in entries): notes.append("In de kolom Comments staat bij een deel van de riders 'PRO' (in comment_published); de bron legt dat niet uit.")
        out.append(doc(slug, f"gpa-2010-long-distance-{cs}", label, pub, equip, gender, entries,
                       {"ranking": "volgorde van finishen per klasse", "rank_basis": "volgorde in de lijst per klasse", "time_basis": "kloktijd bij de finish (uu:mm), niet de gevaren tijd"},
                       "BeautifulSoup: de tekstregels per klasse (naam, zeilnummer, code, finishtijd)", chk, notes))
    return out


BUILDERS = [("ronde-om-texel-2016", build_texel_2016), ("gpa-2010", build_gpa_2010)]


# ---------------------------------------------------------------- registry, event.json
def register_sources(dry, per_event):
    if dry: return 0
    reg = A.load(); today = str(date.today()); copied = 0
    for slug, rs in per_event.items():
        ev, dest = EVENTS[slug], dest_of(slug)
        if not dest.exists():
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(INBOX / ev["file"], dest); copied += 1
            Path(str(dest) + ".txt").write_text(ev["url"] + "\n", encoding="utf-8")
        h = sha(dest)
        it = next((i for i in reg["items"] if i.get("sha256") == h), None)
        if it is None:
            it = {"ref": rel(INBOX / ev["file"]), "received": RECEIVED}; reg["items"].append(it)
        it.update({"type": "html", "status": "verwerkt", "updated": today, "scope": "nl", "channel": "los", "kind": "uitslag", "sha256": h, "archived": rel(dest), "url": ev["url"],
                   "notes": "verhalenonderzoek 8 december 2026; verwerkt met tools/import_verslagen.py" + (f"; {ev['private']}" if ev["private"] else ""),
                   "outputs": sorted(f"{rel(ev_dir(slug))}/uitslagen/{r['id']}.json" for r in rs)})
    A.save(reg)
    return copied


def event_doc(slug, rs):
    ev = EVENTS[slug]
    f = ev_dir(slug) / "event.json"
    old = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
    return {**old, "event_slug": slug, "scope": "nl", "name": ev["name"], "series": ev["series"], "year": ev["year"], "stop_number": None, "stops_known": None, "date": ev["date"], "date_end": None,
            "location": ev["location"], "discipline": "long_distance", "classes": [r["id"] for r in rs], "metadata_sources": ev["meta"],
            "notes": ["Uitslag gevonden bij het zoeken naar wedstrijdverslagen op 8 december 2026 (docs/verhalen.md)."] + ev["notes"], "organizer": ev["organizer"],
            **({"short_name": ev["short_name"]} if ev.get("short_name") else {})}


def main():
    assert L.SRC == K.SRC == SRC, (L.SRC, K.SRC)                       # otherwise link_people manages the proposals of another importer
    ap = argparse.ArgumentParser(); ap.add_argument("--dry-run", action="store_true"); a = ap.parse_args()
    per_event = {slug: fn() for slug, fn in BUILDERS}
    results = [r for rs in per_event.values() for r in rs]
    for r in results:
        for e in counting.uncounted(r): e["counted"] = False
    report = [f"LET OP {r['id']}: {r['source']['verified']}" for r in results if re.search("AFWIJKING|DUBBEL", r["source"]["verified"])]
    copied = register_sources(a.dry_run, per_event)
    counts, log, pend = L.link_people(results, a.dry_run)
    if not a.dry_run:
        for slug, rs in per_event.items():
            d = ev_dir(slug); (d / "uitslagen").mkdir(parents=True, exist_ok=True)
            for r in rs: (d / "uitslagen" / f"{r['id']}.json").write_text(json.dumps(r, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
            (d / "event.json").write_text(json.dumps(event_doc(slug, rs), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        counting.apply(quiet=True)
    extra = K.extra_proposals(results, a.dry_run)
    if a.dry_run:
        for r in results:
            print(r["id"])
            for e in r["entries"]: print("  ", e["rank"] or e["remark"], "|", e["name"], "|", e["sail"], "|", e["time"], "->", e["person"])
    print(json.dumps({"dry_run": a.dry_run, "uitslagen": {r["id"]: len(r["entries"]) for r in results}, "meldingen": report, "bronnen_gekopieerd": copied, "koppelen": counts, "gekoppeld_op": log,
                      "voorstellen": [(x["people"], x.get("reason")) for x in pend + extra]}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
