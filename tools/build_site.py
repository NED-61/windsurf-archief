#!/usr/bin/env python3
"""Bouwt de statische site van het windsurf-wedstrijdarchief.

  python3 tools/build_site.py [--out site]

Leest alleen archive/**/uitslagen/*.json, archive/**/event.json en data/people.json (nooit bronnen/, local-only/ of de
registry) en schrijft losse HTML-pagina's met relatieve links, zodat de map overal gehost kan worden (domein-root of submap).
Opmaak: stijl C "Rustig" (systeemletter, dunne lijnen, één linkkleur). Het enige verzoek naar een ander domein is het ophalen
van foto's bij de fotodienst (FOTO_URL, repo windsurf-foto op de NAS; zie docs/fotoplan.md): is die niet bereikbaar, dan
blijft het fotoblok verborgen en werkt de rest gewoon. assets/wedstrijden.json en assets/riders.json zijn voor die dienst.
"""
import argparse, subprocess, datetime, hashlib, html, json, re, shutil, unicodedata
from urllib.parse import quote, urlsplit
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ASSETS = Path(__file__).resolve().parent / "site_assets"
SITE_NAME = "Windsurf Wedstrijdarchief"
SITE_SHORT = "Windsurfarchief"   # korte naam achter elke titel, in og:site_name en als naam van de site voor Google (eigen domein windsurfarchief.nl, keuze van Max, 15 november 2026)
REPO_URL = "https://github.com/NED-61/windsurf-archief"
VERHALEN = json.loads((ROOT / "data/verhalen.json").read_text(encoding="utf-8"))["verhalen"]        # slug -> story on the event page
FOTO_URL = "https://homelab257.tailc2d973.ts.net:10000"   # de fotodienst (windsurf-foto op de NAS, via Tailscale Funnel op poort 10000; 443 is de Unraid-webinterface, 8443 fvjl); zonder slash aan het eind
# Het eigen domein (bereikplan keuze 1). Op False tot https://windsurfarchief.nl/ echt de site toont; dan op True zetten en pushen
# (stappen in docs/bereikplan.md, "Domeindag"). Daarmee verandert alles mee: canonical, sitemap, Open Graph, .htaccess (het oude adres
# stuurt dan door), het deelplaatje en IndexNow (tools/indexnow.py meldt alleen op het eigen domein).
# 16 november 2026: Max heeft windsurfarchief.nl met een eigen website en Git-uitrol in hPanel; check_domein.py --klaar was OK, en aan
# (Max: "everything needs to be windsurfarchief.nl"). Het oude adres stuurt sindsdien alles door.
EIGEN_DOMEIN = True
OUD_URL = "https://ned-61.com/windsurf-archief/"   # zonder www (keuze van Max, 3 november 2026)
NIEUW_URL = "https://windsurfarchief.nl/"
SITE_URL = NIEUW_URL if EIGEN_DOMEIN else OUD_URL   # hoofdadres: canonical, sitemap en Open Graph (main() kan het voor een proefbouw vervangen: --site-url)
GOOGLE_VERIFICATIE = ""   # Search Console, eigenschap URL-voorvoegsel https://windsurfarchief.nl/, methode HTML-tag: de code uit content="..."; komt alleen in index.html
INDEXNOW_SLEUTEL = "9216e24db75eeb189806573cb645d972"   # IndexNow (bereikplan B0.3): staat als <sleutel>.txt in de hoofdmap van de site; geen geheim
NOINDEX = {"zoeken.html", "fototest.html", "404.html"}   # niet in Google en niet in de sitemap: zonder javascript leeg, een meetpagina, of de foutpagina
RIDER_VEEL = 8   # vanaf zoveel starts krijgt de riderpagina het overzicht per reeks en het filter op discipline
DISCIPLINE_NL = {"slalom": "slalom", "course_race": "course race", "long_distance": "long distance", "short_course": "short course", "funboard": "funboard",
                 "speed": "speed", "wave": "wave", "freestyle": "freestyle"}
MONTHS = ["januari", "februari", "maart", "april", "mei", "juni", "juli", "augustus", "september", "oktober", "november", "december"]
PARTICLES = {"van", "de", "der", "den", "het", "t", "ter", "ten", "te", "vd", "v", "d", "in", "op", "la", "le", "du", "da", "di", "dal", "del", "von"}
REMARKS = {"DNF": "niet gefinisht", "DNS": "niet gestart", "DNC": "niet aan de start", "DSQ": "gediskwalificeerd",
           "OCS": "valse start", "RDG": "verhaal toegekend", "BFD": "valse start (zwarte vlag)", "UFD": "valse start (U-vlag)",
           "RET": "teruggetrokken"}


def esc(s):
    return "" if s is None else html.escape(str(s), quote=True)


def norm(s):
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9 ]", " ", s)).strip()


def surname_key(name):
    """Nederlandse sortering: op achternaam zonder tussenvoegsels ('Jelle van der Veen' -> 'veen jelle')."""
    w = norm(name).split()
    if len(w) < 2: return " ".join(w)
    rest = [x for x in w[1:] if x not in PARTICLES] or w[1:]
    return " ".join(rest + [w[0]])


def fmt_date(d, end=None):
    if not d: return None
    y, m, dd = map(int, d.split("-"))
    if end:
        y2, m2, d2 = map(int, end.split("-"))
        if (y2, m2) == (y, m): return f"{dd}–{d2} {MONTHS[m - 1]} {y}"
        return f"{dd} {MONTHS[m - 1]} – {d2} {MONTHS[m2 - 1]} {y2}"
    return f"{dd} {MONTHS[m - 1]} {y}"


def fmt_pts(v):
    """Punten zonder overbodige decimalen: 9, 10,7 of 0,75 (Cool Shoe Crossing 2005)."""
    if v is None: return "–"
    return (f"{v:.2f}" if abs(round(v, 1) - v) > 1e-9 else f"{v:.1f}").removesuffix(".0").replace(".", ",")


def sail_html(sail, cls="sail"):
    """Zeilnummer zoals op een zeil: landcode klein, nummer groot."""
    if not sail: return ""
    s = str(sail).strip()
    m = re.match(r"^([A-Za-z]{2,3})[\s\-]*0*(\d+)$", s)
    if m:
        return f'<span class="{cls}" title="Zeilnummer {esc(s)}"><span class="cc">{esc(m.group(1).upper())}</span>{esc(m.group(2))}</span>'
    return f'<span class="{cls}" title="Zeilnummer {esc(s)}">{esc(s)}</span>'


# ---------------------------------------------------------------- data
def load():
    people = json.loads((ROOT / "data/people.json").read_text(encoding="utf-8"))["people"]
    P = {p["id"]: p for p in people}
    events, results = {}, {}
    for f in sorted(ROOT.glob("archive/*/*/*/uitslagen/*.json")):
        d = json.loads(f.read_text(encoding="utf-8"))
        ev_dir = f.parent.parent
        slug = ev_dir.name
        if slug not in events:
            ef = ev_dir / "event.json"
            em = json.loads(ef.read_text(encoding="utf-8")) if ef.exists() else {}
            events[slug] = {"slug": slug, "scope": ev_dir.parent.parent.name, "year": int(ev_dir.parent.name),
                            "name": em.get("name") or d["event"]["name"], "series": em.get("series") or d["event"].get("series"),
                            "date": em.get("date") or d["event"].get("date"), "date_end": em.get("date_end"),
                            "location": em.get("location") or d["event"].get("location"), "organizer": em.get("organizer"),
                            "stop": em.get("stop_number"), "stops_known": em.get("stops_known"),
                            "notes": em.get("notes", []), "meta_sources": em.get("metadata_sources", []),
                            "order": em.get("classes", []), "awards": em.get("awards", []), "results": []}
        d["_event"] = slug
        events[slug]["results"].append(d)
        results[d["id"]] = d
    for e in events.values():
        e["results"].sort(key=lambda r: (e["order"].index(r["id"]) if r["id"] in e["order"] else 99, r["id"]))
        e["sortdate"] = e["date"] or f"{e['year']}-12-31"
        e["participants"] = len({x["person"] for r in e["results"] for x in r["entries"] if x.get("person")})
    # wedstrijddag <-> seizoensklassement (data/seizoen_dagen.json, zie tools/seizoen.py; keuze van Max, 5 december 2026)
    lf = ROOT / "data/seizoen_dagen.json"
    for l in (json.loads(lf.read_text(encoding="utf-8"))["links"] if lf.exists() else []):
        if l["stop"] not in results or l["season"] not in results: continue
        sev, dev = events[results[l["stop"]]["_event"]], events[results[l["season"]]["_event"]]
        v = list(l["races"].values())
        l = {**l, "_span": v[0] if len(v) == 1 else f"{v[0]}-{v[-1]}", "_stop_ev": sev, "_season_ev": dev, "_stop_r": results[l["stop"]], "_season_r": results[l["season"]],
             "_label": " ".join(x for x in (sev["location"], f"{int(sev['date'][8:])}-{int(sev['date'][5:7])}" if sev["date"] else "") if x) or sev["name"]}
        results[l["stop"]]["_season_link"] = l
        results[l["season"]].setdefault("_stop_links", []).append(l)
    for r in results.values():
        if r.get("_stop_links"): r["_stop_links"].sort(key=lambda l: r["format"]["races"].index(next(iter(l["races"].values()))))
    zet_stops(events)
    return P, events, results


SLALOM_CLASSES = {"heren": "Heren", "dames": "Dames", "jeugd": "Jeugd", "heren-jeugd": "Heren jeugd",
                  "fun-foil-heren": "Fun Foil Heren", "fun-foil-dames": "Fun Foil Dames", "fun-foil-jeugd": "Fun Foil Jeugd",
                  "fun-heren-oktober": "Fun Heren (oktober)", "fun-dames-oktober": "Fun Dames (oktober)"}


def class_label(r):
    """Korte klassenaam voor de site; de gepubliceerde naam staat bij de uitslag."""
    m = re.search(r"-slalom-(.+)$", r["id"])
    if m and m.group(1) in SLALOM_CLASSES: return SLALOM_CLASSES[m.group(1)]
    return r["event"].get("class") or r["id"]


YOUTH_RE = re.compile(r"jeugd|youth|junior|kids|boys|girls|jongens|meisjes|t/m 1[0-9]|up to 1[0-9]|\(-1[0-9]\)|-1[0-9] years|under 20|u1[0-9]\b|u20\b", re.I)
MIXED_RE = re.compile(r"open|ladies|dames|masters|adults|overall", re.I)   # 'Fin (Open & Youth)', 'Chicks/Girls/Ladies': gemengd, dus geen jeugdklasse


def is_youth_class(r):
    """Jeugd- of kidsklasse volgens de korte klassenaam (voor de jeugdregel van de fotodienst: een tag op zo'n rider wacht op
    goedkeuring). Alleen de korte naam: de gepubliceerde naam noemt soms divisies ('Heren (divisies Heren, Jeugd, Master)')."""
    lab = class_label(r)
    return bool(YOUTH_RE.search(lab)) and not MIXED_RE.search(lab)


def published_class(r):
    pub = r["event"].get("class_label_published") or r["event"].get("class")
    return pub if pub and norm(pub) != norm(class_label(r)) else None


def counted(x):
    """False voor een regel die niet meetelt (alleen DNC, DNF of DNS: niet meegevaren). Zo'n regel staat niet in de tabel op de site."""
    return x.get("counted") is not False


def extra_ranking(r):
    """True voor een klassement dat niet als extra start telt: over categorieën heen ("aggregate") of een deelklassement
    van een andere uitslag met dezelfde races ("subranking_of", bijv. een gewichtsklasse binnen de Windsurfer LT Jaarprijs)."""
    return bool(r.get("aggregate") or r.get("subranking_of"))


def n_counted(r):
    return sum(1 for x in r["entries"] if counted(x))


# Regel van Max (6 december 2026): een uitslag met 5 of minder deelnemers telt niet mee in de resultaatstatistieken van statistieken.html (overwinningen,
# podiumplaatsen, winnaars, de stand bij Onderling). Zo'n uitslag staat wel gewoon in het archief en telt wel als start.
STAT_MIN = 6

# Max's rule (7 December 2026): a series with several stops in a year is one event per year: the final standing, with the stops below it (Holland
# Windsurfing Serie, and "voor nk's moet dat ook ja met jaren met meerdere stops", "ook lt"). For wins and podiums only the final standing counts; every
# stop still counts as a start. The stops keep their own pages.
BUNDEL = {"Holland Windsurfing Serie", "NK Course", "NK Slalom", "Windsurfer LT Jaarprijs", "Gooimeer Funcup", "Regiocup Midden", "Regiocup Noord", "Regiocup Zuid"}
ALLEEN_EINDSTAND = {"Holland Windsurfing Serie"}      # many small days: a stop never counts for wins, also when the final standing of that year is missing
GEEN_STOPS = {("NK Course", 1999)}                     # NK Race and NK Formula: two championships in one year, not two stops
EINDSTAND = {"nk-slalom-2017",                          # final standing over the whole year, per elimination
             "nk-slalom-2026"}                          # last stop and final standing in one (foil: 27 rounds over both stops)


def zet_stops(events):
    """Sets e["_is_stop"] and e["_eind"] (event with the final standing of that year, or None) for the years of BUNDEL with stops."""
    per = defaultdict(list)
    for e in events.values():
        e["_is_stop"], e["_eind"] = False, None
        if e["series"] in BUNDEL and (e["series"], e["year"]) not in GEEN_STOPS: per[(e["series"], e["year"])].append(e)
    for (series, _), es in per.items():
        eind = [e for e in es if e["slug"] in EINDSTAND or any(r["format"].get("season_standings") for r in e["results"])]
        stops = [e for e in es if e not in eind]
        assert len(eind) <= 1, [e["slug"] for e in eind]
        if not stops or (not eind and len(stops) < 2 and series not in ALLEEN_EINDSTAND): continue
        for e in es: e["_eind"] = eind[0] if eind else None
        for e in stops: e["_is_stop"] = True


def is_stop(e):
    return e["_is_stop"]


def telt_niet(r, e):
    """True for a result of a stop that does not count for wins and podiums, because the final standing of that year does (same class, not an interim standing)."""
    if not is_stop(e): return False
    if e["series"] in ALLEEN_EINDSTAND: return True
    if not e["_eind"]: return False
    if r.get("_season_link"): return not r["_season_link"]["_season_r"].get("provisional")
    k = lambda x: (x["event"].get("discipline"), x["event"].get("equipment"))
    return any(k(x) == k(r) and not x.get("provisional") for x in e["_eind"]["results"])


def jaargang(e):
    """(slug, name) of the year page: the page of the final standing, or a page of its own (year_only_page) if there is no final standing."""
    return e["_eind"]["slug"] if e["_eind"] else f"{slugify(e['series'])}-{e['year']}", f"{e['series']} {e['year']}"


def n_stops(n):
    return f"{n} stop" if n == 1 else f"{n} stops"


def bundel(es):
    """Events in the given order as [(event, [])], but a year with stops as one (final standing or None, [stops by date])."""
    per = defaultdict(list)
    for e in es:
        if is_stop(e): per[(e["series"], e["year"])].append(e)
    out, done = [], set()
    for e in es:
        k = (e["series"], e["year"])
        if k not in per or not (is_stop(e) or e["_eind"] is e): out.append((e, [])); continue
        if k in done: continue
        done.add(k)
        out.append((per[k][0]["_eind"], sorted(per[k], key=lambda x: (x["sortdate"], x["stop"] or 99, x["name"]))))
    return out


def entry_status(x):
    rem = (x.get("remark") or "").upper()
    return rem if rem else None


def build_appearances(P, events, results, aggregate=False):
    """Optredens per rider. Klassementen over categorieën heen ("aggregate": true) en deelklassementen ("subranking_of") tellen niet als extra start;
    met aggregate=True komen alleen die klassementen terug (voor de rider-pagina)."""
    apps = defaultdict(list)
    for r in results.values():
        if extra_ranking(r) != aggregate: continue
        ev = events[r["_event"]]
        n = n_counted(r)
        done = set()
        for x in r["entries"]:
            pid = x.get("person")
            if not pid or pid in done or not counted(x): continue      # dubbele inschrijving in de bron telt als één start
            done.add(pid)
            apps[pid].append({"rid": r["id"], "ev": ev, "r": r, "rank": x.get("rank"), "n": n, "sail": x.get("sail"),
                              "division": x.get("division"), "name": x.get("name"), "remark": entry_status(x),
                              "net": x.get("net"), "laps": x.get("laps"), "time": x.get("time"), "agg": extra_ranking(r),
                              "prov": bool(r.get("provisional"))})
    for pid in apps:
        apps[pid].sort(key=lambda a: (a["ev"]["sortdate"], a["ev"]["name"], a["rid"]))
    return apps


# ---------------------------------------------------------------- layout
CSS_VERSION = "5"      # wordt in main() vervangen door een hash van de inhoud (zie asset_version): browsers bewaren .js en .css een week


def page(title, body, depth, active=None, description=None, extra_js="", full_title=None):
    pre = "../" * depth
    nav = [("wedstrijden.html", "Wedstrijden", "wedstrijden"), ("riders.html", "Riders", "riders"), ("fotos.html", "Foto's", "fotos"),
           ("statistieken.html", "Statistieken", "statistieken"), ("over.html", "Over", "over")]
    cur = ' aria-current="page"'
    navhtml = "".join(f'<a href="{pre}{h}"{cur if k == active else ""}>{t}</a>' for h, t, k in nav)
    full_title = full_title or f"{title} | {SITE_SHORT}"
    desc = description or "Uitslagen van Nederlandse windsurfwedstrijden, met elke heat en elke rider."
    return f"""<!doctype html>
<html lang="nl">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>{esc(full_title)}</title>
<meta name="description" content="{esc(desc)}">
<meta property="og:type" content="website">
<meta property="og:site_name" content="{SITE_SHORT}">
<meta property="og:locale" content="nl_NL">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:image" content="{SITE_URL}assets/og.png">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta name="twitter:card" content="summary_large_image">
<link rel="icon" href="{pre}favicon.ico" sizes="48x48">
<link rel="icon" href="{pre}favicon.svg" type="image/svg+xml">
<link rel="apple-touch-icon" href="{pre}apple-touch-icon.png">
<link rel="alternate" type="application/atom+xml" href="{pre}nieuw.xml" title="Nieuw in het {SITE_SHORT}">
<link rel="stylesheet" href="{pre}assets/site.css?v={CSS_VERSION}">
<script defer src="{pre}assets/search-index.js?v={CSS_VERSION}"></script>{extra_js}
<script defer src="{pre}assets/site.js?v={CSS_VERSION}"></script>
</head>
<body data-root="{pre}" data-foto="{FOTO_URL}">
<a class="skip" href="#main">Naar de inhoud</a>
<header class="top">
  <div class="wrap top-in">
    <a class="brand" href="{pre}index.html">Windsurf<span>Wedstrijdarchief</span></a>
    <nav class="nav" aria-label="Hoofdmenu">{navhtml}</nav>
    <form class="qs" role="search" action="{pre}zoeken.html" method="get">
      <label class="vh" for="qs-input">Zoek rider, zeilnummer of wedstrijd</label>
      <input id="qs-input" name="q" type="search" autocomplete="off" placeholder="Naam of zeilnummer" spellcheck="false">
      <div class="qs-pop" hidden></div>
    </form>
  </div>
</header>
<main id="main" class="wrap">
{body}
</main>
<footer class="foot">
  <div class="wrap">
    <p>Uitslagen uit openbare bronnen, zoals gepubliceerd. Bijgewerkt op {fmt_date(datetime.date.today().isoformat())}. <a href="{pre}over.html">Over dit archief</a></p>
    <p>Klopt er iets niet, of heb je nog oude uitslagen? <a href="{pre}over.html#contact">Neem contact op</a></p>
  </div>
</footer>
</body>
</html>
"""


def crumbs(items, depth):
    """Kruimelpad; items = (pad vanaf de hoofdmap of None voor deze pagina, tekst). Met hetzelfde pad als BreadcrumbList voor Google."""
    pre = "../" * depth
    parts = [f'<a href="{pre}{h}">{esc(t)}</a>' if h else f"<span>{esc(t)}</span>" for h, t in items]
    ld = {"@context": "https://schema.org", "@type": "BreadcrumbList",
          "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": t, **({"item": SITE_URL + h} if h is not None else {})}
                              for i, (h, t) in enumerate([("", SITE_NAME)] + list(items))]}
    return '<nav class="crumbs" aria-label="Kruimelpad">' + '<span aria-hidden="true">/</span>'.join(parts) + "</nav>" + json_ld(ld)


def json_ld(d):
    return '<script type="application/ld+json">' + json.dumps(d, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/") + "</script>"


def winner_name(P, r, rank=1):
    x = next((x for x in r["entries"] if x.get("rank") == rank and counted(x)), None)
    if not x: return None
    return P[x["person"]]["name"] if x.get("person") in P else x.get("name")


def names_at(P, r, rank, pre):
    """Alle riders op een plaats (bij een gedeelde plaats meer dan één), als links met de naam uit het register (niet de schrijfwijze van
    die ene uitslag, zoals 'Max baaijen'); '–' als niemand. Voor overzichten over meer uitslagen heen (reeks, jaar)."""
    xs = [x for x in r["entries"] if x.get("rank") == rank and counted(x)]
    return " en ".join(rider_link(P, x.get("person"), None if x.get("person") in P else x.get("name"), pre) for x in xs) or "–"


def slugify(s):
    return re.sub(r"[^a-z0-9]+", "-", norm(s)).strip("-")


REEKS_MIN = 2   # een reekspagina vanaf zoveel edities in het archief; een reeks met één editie heeft alleen de wedstrijdpagina (bereikplan B1.1)


# Reeksen met een tweede naam (Max, 7 december 2026: "onk longdistance is ook wel rondje texel"): zin op de reekspagina, en woorden waarop de edities ook te vinden zijn.
REEKS_OOK = {"Ronde om Texel": ("Voor de windsurfers is dit ook het open NK (ONK) Long Distance, soms ONK Marathon genoemd. De klasse Windsurfer LT heeft een eigen wedstrijd: "
                                '<a href="nk-windsurfer-lt-long-distance.html">NK Windsurfer LT Long Distance</a>.', "Rondje Texel Round Texel ONK NK Long Distance Longdistance Marathon")}


def reeksen(events):
    """Wedstrijdreeksen met een eigen pagina, op slug: naam en edities op datum. Zet ook ev["reeks"] (de slug) bij elke editie, voor de links."""
    per = defaultdict(list)
    for e in events.values():
        if e["series"]: per[e["series"]].append(e)
    out = {}
    for name, es in sorted(per.items()):
        if len(es) < REEKS_MIN: continue
        slug = slugify(name)
        out[slug] = {"slug": slug, "name": name, "events": sorted(es, key=lambda e: (e["sortdate"], e["name"]))}
        for e in es: e["reeks"] = slug
    return out


def waarde(r, x):
    """De uitslag van één rider als tekst: netto punten, punten, of rondes en tijd (x = regel uit de uitslag of een optreden)."""
    ft = r["format"]["type"]
    if ft in ("elimination", "fleet_racing", "series_standings"):
        return "–" if x.get("net") is None else f'{fmt_pts(x["net"])} {"punten" if ft == "series_standings" else "netto"}'
    if ft == "long_distance":
        return f'{x["laps"]} rondes, {x["time"]}' if x.get("laps") is not None else (x.get("time") or "")
    if ft == "speed":
        return speed_text(r, x.get("speed"))
    return ""


def speed_text(r, v):
    """Snelheid met eenheid ('56.5 km/u'); de bron geeft km/h."""
    if v is None: return ""
    unit = r["format"].get("unit")
    return f'{v:.1f} {"km/u" if unit == "km/h" else (unit or "")}'.strip()


def event_desc(P, ev):
    """Beschrijving voor Google: naam, datum en plaats, aantal riders en de winnaars."""
    main = [r for r in ev["results"] if not extra_ranking(r) and not r.get("provisional")]
    s = "".join([f"Uitslag {ev['name']}"] + [f", {b}" for b in (fmt_date(ev["date"], ev.get("date_end")), ev["location"]) if b]) + f": {ev['participants']} riders."
    if len(main) == 1:
        w = [winner_name(P, main[0], k) for k in (1, 2, 3)]
        if w[0]: s += f" Winnaar {w[0]}" + (f", voor {w[1]}" + (f" en {w[2]}" if w[2] else "") if w[1] else "") + "."
    elif main:
        ws = [f"{class_label(r)}: {winner_name(P, r)}" for r in main if winner_name(P, r)]
        if ws: s += " Winnaars: " + "; ".join(ws[:4]) + ("; …" if len(ws) > 4 else "") + "."
    return s


def result_desc(P, r, ev):
    n = n_counted(r)
    kind = "tussenstand" if r.get("provisional") else "volledige uitslag"
    s = f"{ev['name']}, {class_label(r)}: {kind} met {n} riders" + (", met alle heats" if r.get("eliminations") else "") + "."
    top = [f"{k} {winner_name(P, r, k)}" for k in (1, 2, 3) if winner_name(P, r, k)]
    return s + (" " + ", ".join(top) + "." if top else "")


def other_spellings(p):
    """Andere schrijfwijzen van een rider voor de beschrijving: alleen volledige namen, geen hoofdletter- of spatievarianten."""
    base = re.sub(r"\s", "", norm(p["name"]))
    seen, out = {base}, []
    for x in p.get("aliases", []):
        k = re.sub(r"\s", "", norm(x))
        if len(x.split()) < 2 or k in seen: continue
        seen.add(k); out.append(x)
    return out


def rider_desc(p, a):
    years = sorted({x["ev"]["year"] for x in a})
    starts = len(a); wins = sum(1 for x in a if x["rank"] == 1 and not x["prov"]); pods = sum(1 for x in a if x["rank"] and x["rank"] <= 3 and not x["prov"])
    disc = []
    for x in a:
        d = DISCIPLINE_NL.get(x["r"]["event"].get("discipline"))
        if d and d not in disc: disc.append(d)
    s = f"{p['name']}: alle windsurfuitslagen in het archief, {starts} {'start' if starts == 1 else 'starts'}"
    s += f" van {years[0]} tot en met {years[-1]}" if years[-1] != years[0] else f" in {years[0]}"
    if wins: s += f", {wins}× winnaar"
    if pods: s += f", {pods}× podium"
    if disc: s += f" ({', '.join(disc)})"
    s += "."
    aka = other_spellings(p)[:3]
    return s + (f" Ook gepubliceerd als {', '.join(aka)}." if aka else "")


def rider_link(P, pid, name=None, pre="../"):
    if not pid or pid not in P: return esc(name or "")
    return f'<a href="{pre}rider/{esc(pid)}.html">{esc(name or P[pid]["name"])}</a>'


def rank_cell(rank, remark=None, marker=True):
    if rank is None:
        return f'<td class="rk rk-none">{esc(remark or "–")}</td>'
    cls = " rk-1" if rank == 1 and marker else (" rk-pod" if rank <= 3 else "")
    return f'<td class="rk{cls}"><span>{rank}</span></td>'


def remark_html(rem):
    if not rem: return ""
    code = re.match(r"[A-Z]+", rem)
    t = REMARKS.get(code.group(0)) if code else None
    return f'<abbr title="{esc(t)}">{esc(rem)}</abbr>' if t else esc(rem)


def event_meta_line(ev):
    if ev["series"] in BUNDEL and (any(r["format"].get("season_standings") for r in ev["results"]) or (ev["slug"] in EINDSTAND and not ev["date"])):        # no 'Datum onbekend, locatie onbekend'
        kop = "Tussenstand van het jaar" if all(r.get("provisional") for r in ev["results"]) else "Einduitslag over het hele jaar"
        return kop + (f", organisatie {esc(ev['organizer'])}" if ev.get("organizer") else "")
    bits = []
    d = fmt_date(ev["date"], ev.get("date_end"))
    bits.append(d or "Datum onbekend")
    bits.append(ev["location"] or "locatie onbekend")
    if ev.get("organizer"): bits.append(f"organisatie {ev['organizer']}")
    return ", ".join(esc(b) for b in bits)


# ---------------------------------------------------------------- pagina's
def result_table_elim(P, r, pre):
    n_el = max((len(x.get("points") or []) for x in r["entries"]), default=0)
    has_disc = any("discarded" in x for x in r["entries"])
    has_sail = any(x.get("sail") for x in r["entries"]); has_div = any(x.get("division") for x in r["entries"])
    head = "".join(f'<th scope="col" class="num" title="Eliminatie {i}">{i}</th>' for i in range(1, n_el + 1))
    rows = []
    for x in r["entries"]:
        if not counted(x): continue
        disc = set(x.get("discarded") or [])
        notes = x.get("point_notes") or {}
        cells = []
        for i, v in enumerate(x.get("points") or [], 1):
            t = fmt_pts(v)
            if i in disc: t = f'<span class="disc" title="Weggelaten">({t})</span>'
            if str(i) in notes: t += f' <small>{remark_html(notes[str(i)])}</small>'
            cells.append(f'<td class="num">{t}</td>')
        win = ' class="win"' if x.get("rank") == 1 else (' class="nc"' if not counted(x) else "")
        rows.append(f'<tr{win}>{rank_cell(x.get("rank"))}'
                    f'<th scope="row" class="nm">{rider_link(P, x.get("person"), x.get("name"), pre)}</th>'
                    + (f'<td>{sail_html(x.get("sail"))}</td>' if has_sail else "") + (f'<td class="div">{esc(x.get("division") or "")}</td>' if has_div else "")
                    + "".join(cells) + f'<td class="num">{fmt_pts(x.get("total"))}</td><td class="num tot">{fmt_pts(x.get("net"))}</td></tr>')
    cap = "Punten per eliminatie; weggelaten scores tussen haakjes. Laagste netto wint." if has_disc else \
          "Punten per eliminatie; laagste netto wint. Weglatingen zijn in deze bron niet gemarkeerd."
    if r["format"].get("discards") == []: cap = "Punten per eliminatie; laagste totaal wint. Deze uitslag heeft geen weglatingen."
    nc = len(r["entries"]) - n_counted(r)
    if nc: cap += f" Niet in de tabel: {nc} ingeschreven {'rider' if nc == 1 else 'riders'} {nc_basis(r)} ({'heeft' if nc == 1 else 'hebben'} niet meegevaren)."
    if r["format"].get("heats_published") is False: cap += " De heats en finales staan niet in de bron."
    return f"""<div class="tbl-wrap"><table class="res">
<caption>{cap}</caption>
<thead><tr><th scope="col" class="rk">Pl.</th><th scope="col">Naam</th>{'<th scope="col">Zeilnr.</th>' if has_sail else ''}{'<th scope="col">Divisie</th>' if has_div else ''}{head}<th scope="col" class="num">Totaal</th><th scope="col" class="num">Netto</th></tr></thead>
<tbody>{''.join(rows)}</tbody></table></div>"""


EQUIP = {"foil": "foil", "fin": "vin"}


def division_text(x):
    """Divisie zoals gepubliceerd; M/V valt weg als er al een M/V-kolom is."""
    d = x.get("division")
    if d in ("Male", "Female") and x.get("gender"): d = None
    return " · ".join(t for t in (d, x.get("subdivision")) if t)


def nc_basis(r):
    f = r["format"]
    if f["type"] == "series_standings": return "zonder resultaat in een tellende race"
    if f["type"] == "elimination" and f.get("no_result_points") is not None and not r.get("eliminations"): return "zonder resultaat in alle eliminaties"
    if f["type"] == "long_distance": return "die niet gestart zijn (DNS)"
    if r.get("aggregate"): return "zonder gevaren race in hun eigen categorie"
    if f["type"] == "fleet_racing" and f.get("no_result_points") is not None: return "met in elke race de score voor 'geen resultaat'"
    return "met alleen DNC, DNF of DNS"


def result_table_speed(P, r, pre):
    """Snelheidswedstrijd: gerangschikt op de hoogste gemeten snelheid (format.type 'speed')."""
    ents = r["entries"]
    f = r["format"]
    unit = "km/u" if f.get("unit") == "km/h" else (f.get("unit") or "")
    nsp = max((len(x.get("speeds") or []) for x in ents), default=0)
    has_sail = any(x.get("sail") for x in ents)
    has_bib = any(x.get("bib") for x in ents)
    has_div = any(division_text(x) for x in ents)
    has_heats = any(x.get("heats") is not None for x in ents)
    has_yr = any(x.get("year_rank") is not None for x in ents)
    has_rem = any(x.get("remark") or x.get("speed_published") or x.get("prize_published") for x in ents)
    rows = []
    for x in ents:
        if not counted(x): continue
        flag = f' <span class="flag" title="{esc(x["flag"])}">*</span>' if x.get("flag") else ""
        win = ' class="win"' if x.get("rank") == 1 else ""
        sp = x.get("speeds") or []
        cells = "".join(f'<td class="num{" tot" if i == 0 else ""}">{f"{sp[i]:.1f}" if i < len(sp) else ""}</td>' for i in range(nsp))
        rem = " ".join(t for t in (esc(x.get("speed_published") or ""), remark_html(x.get("remark")), esc(x.get("prize_published") or "")) if t)
        rows.append(f'<tr{win}>{rank_cell(x.get("rank"), x.get("rank_published"))}'
                    f'<th scope="row" class="nm">{rider_link(P, x.get("person"), x.get("name"), pre)}{flag}</th>'
                    + (f'<td>{sail_html(x.get("sail"))}</td>' if has_sail else "")
                    + (f'<td class="num">{esc(x.get("bib") or "")}</td>' if has_bib else "")
                    + (f'<td class="div">{esc(division_text(x))}</td>' if has_div else "")
                    + cells
                    + (f'<td class="num">{esc(x.get("heats") if x.get("heats") is not None else "")}</td>' if has_heats else "")
                    + (f'<td class="num">{esc(x.get("year_rank") if x.get("year_rank") is not None else "")}</td>' if has_yr else "")
                    + (f'<td>{rem}</td>' if has_rem else "") + "</tr>")
    heads = [f"Snelheid ({unit})"] if nsp == 1 else [f"Hoogste ({unit})", "2e", "3e", "4e", "5e"][:nsp]
    cap = f"Gerangschikt op de hoogste gemeten snelheid in {unit}."
    if nsp > 1: cap += " Per rider de hoogste snelheden zoals gepubliceerd, hoogste eerst."
    if has_heats: cap += " Heats: aantal gevaren heats."
    if has_yr: cap += " Jaar: plaats in de jaarranking."
    return f"""<div class="tbl-wrap"><table class="res">
<caption>{esc(cap)}</caption>
<thead><tr><th scope="col" class="rk">Pl.</th><th scope="col">Naam</th>{'<th scope="col">Zeilnr.</th>' if has_sail else ''}{'<th scope="col" class="num">Startnr.</th>' if has_bib else ''}{'<th scope="col">Divisie</th>' if has_div else ''}{''.join(f'<th scope="col" class="num">{esc(h)}</th>' for h in heads)}{'<th scope="col" class="num">Heats</th>' if has_heats else ''}{'<th scope="col" class="num">Jaar</th>' if has_yr else ''}{'<th scope="col">Opmerking</th>' if has_rem else ''}</tr></thead>
<tbody>{''.join(rows)}</tbody></table></div>"""


def result_table_ld(P, r, pre):
    ents = r["entries"]
    has_bib = any(x.get("bib") for x in ents)
    has_ov = any(x.get("overall_rank") for x in ents)
    has_g = any(x.get("gender") for x in ents)
    has_sail = any(x.get("sail") for x in ents)
    has_div = any(division_text(x) for x in ents)
    has_eq = any(x.get("equipment") and EQUIP.get(x["equipment"], x["equipment"]).lower() != (x.get("division") or "").lower() for x in ents)
    has_laps = any(x.get("laps") is not None for x in ents)
    has_time = any(x.get("time") for x in ents)
    has_fc = any(x.get("finish_clock") for x in ents)
    rows = []
    for x in ents:
        if not counted(x): continue
        flag = f' <span class="flag" title="{esc(x["flag"])}">*</span>' if x.get("flag") else ""
        win = ' class="win"' if x.get("rank") == 1 else ""
        rows.append(f'<tr{win}>{rank_cell(x.get("rank"), x.get("remark"))}'
                    f'<th scope="row" class="nm">{rider_link(P, x.get("person"), x.get("name"), pre)}{flag}</th>'
                    + (f'<td>{sail_html(x.get("sail"))}</td>' if has_sail else "")
                    + (f'<td class="num">{esc(x.get("bib") or "")}</td>' if has_bib else "")
                    + (f'<td>{"V" if x.get("gender") == "female" else ("M" if x.get("gender") == "male" else "")}</td>' if has_g else "")
                    + (f'<td class="div">{esc(division_text(x))}</td>' if has_div else "")
                    + (f'<td class="div">{esc(EQUIP.get(x.get("equipment"), x.get("equipment") or ""))}</td>' if has_eq else "")
                    + (f'<td class="num">{esc(x.get("laps") if x.get("laps") is not None else "–")}</td>' if has_laps else "")
                    + (f'<td class="num">{esc(x.get("time") or "–")}</td>' if has_time else "")
                    + (f'<td class="num">{esc(x.get("finish_clock") or "")}</td>' if has_fc else "")
                    + (f'<td class="num">{esc(x.get("overall_rank") or "")}</td>' if has_ov else "")
                    + f'<td>{" ".join(t for t in (remark_html(x.get("remark")), esc(x.get("prize_published") or "")) if t)}</td></tr>')
    tb = r["format"].get("time_basis")
    rk = "Gerangschikt op aantal rondes, daarna op tijd." if has_laps else f'Rangschikking: {esc(r["format"].get("ranking") or "op tijd")}.'
    nc = len(ents) - n_counted(r)
    if nc: rk += f" Niet in de tabel: {nc} ingeschreven {'rider' if nc == 1 else 'riders'} die niet gestart {'is' if nc == 1 else 'zijn'} (DNS)."
    return f"""<div class="tbl-wrap"><table class="res">
<caption>{rk}{(' Tijd: ' + esc(tb) + '.') if tb else ''}</caption>
<thead><tr><th scope="col" class="rk">Pl.</th><th scope="col">Naam</th>{'<th scope="col">Zeilnr.</th>' if has_sail else ''}{'<th scope="col" class="num">Startnr.</th>' if has_bib else ''}{'<th scope="col">M/V</th>' if has_g else ''}{'<th scope="col">Divisie</th>' if has_div else ''}{'<th scope="col">Materiaal</th>' if has_eq else ''}{'<th scope="col" class="num">Rondes</th>' if has_laps else ''}{'<th scope="col" class="num">Tijd</th>' if has_time else ''}{'<th scope="col" class="num">Finish</th>' if has_fc else ''}{'<th scope="col" class="num">Overall</th>' if has_ov else ''}<th scope="col">Opmerking</th></tr></thead>
<tbody>{''.join(rows)}</tbody></table></div>"""


def result_table_series(P, r, pre):
    """Reeksklassement met alleen eindpunten per rider."""
    ents = r["entries"]
    f = r["format"]
    has_tot = any(x.get("total") is not None for x in ents)
    rows = []
    for x in ents:
        if not counted(x): continue
        win = ' class="win"' if x.get("rank") == 1 else (' class="nc"' if not counted(x) else "")
        rows.append(f'<tr{win}>{rank_cell(x.get("rank"))}'
                    f'<th scope="row" class="nm">{rider_link(P, x.get("person"), x.get("name"), pre)}</th>'
                    f'<td>{sail_html(x.get("sail"))}</td><td class="div">{esc(division_text(x))}</td>'
                    + (f'<td class="num">{fmt_pts(x.get("total"))}</td>' if has_tot else "") + f'<td class="num tot">{fmt_pts(x.get("net"))}</td></tr>')
    cap = "Eindstand over het seizoen; laagste score wint."
    if f.get("races_sailed") is not None:
        cap += f' {f["races_sailed"]} races gevaren, {f.get("discards", 0)} weglatingen. De punten per race staan niet in de bron.'
    nc = len(ents) - n_counted(r)
    if nc: cap += f" Niet in de tabel: {nc} ingeschreven {'rider' if nc == 1 else 'riders'} {nc_basis(r)} ({'heeft' if nc == 1 else 'hebben'} niet meegevaren)."
    return f"""<div class="tbl-wrap"><table class="res">
<caption>{cap}</caption>
<thead><tr><th scope="col" class="rk">Pl.</th><th scope="col">Naam</th><th scope="col">Zeilnr.</th><th scope="col">Divisie</th>{'<th scope="col" class="num">Totaal</th>' if has_tot else ''}<th scope="col" class="num">Punten</th></tr></thead>
<tbody>{''.join(rows)}</tbody></table></div>"""


def result_table_fleet(P, r, pre):
    ents = r["entries"]
    races = r["format"].get("races") or []
    has_sail = any(x.get("sail") for x in ents)
    has_bib = any(x.get("bib") for x in ents)
    has_cat = any(x.get("category") for x in ents)
    has_div = any(division_text(x) for x in ents)
    has_eq = any(x.get("equipment") for x in ents)
    has_dp = any(x.get("discard_points") for x in ents) and not any(x.get("discarded") for x in ents)
    has_pts = any(x.get("points") for x in ents)
    has_tot = any(x.get("total") is not None for x in ents)
    has_prize = any(x.get("prize_published") for x in ents)
    head = "".join(f'<th scope="col" class="num" title="Race {esc(c)}">{esc(c)}</th>' for c in races) if has_pts else ""
    rows = []
    for x in ents:
        if not counted(x): continue
        disc = set(x.get("discarded") or [])
        rem = x.get("race_remarks") or {}
        cells = []
        if has_pts:
            pts = x.get("points") or [None] * len(races)
            for i, (c, v) in enumerate(zip(races, pts), 1):
                t = fmt_pts(v)
                if i in disc: t = f'<span class="disc" title="Weggelaten">({t})</span>'
                if c in rem: t += f'<small>{remark_html(rem[c])}</small>'
                cells.append(f'<td class="num rc">{t}</td>')
        flag = f' <span class="flag" title="{esc(x["flag"])}">*</span>' if x.get("flag") else ""
        rc = rank_cell(x.get("rank"), x.get("remark"))
        if "*" in str(x.get("rank_published") or "") and x.get("rank") is not None:
            rc = rc.replace(f'<span>{x["rank"]}</span>', f'<span>{x["rank"]}*</span>')
        win = ' class="win"' if x.get("rank") == 1 else (' class="nc"' if not counted(x) else "")
        rows.append(f'<tr{win}>{rc}'
                    f'<th scope="row" class="nm">{rider_link(P, x.get("person"), x.get("name"), pre)}{flag}</th>'
                    + (f'<td>{sail_html(x.get("sail"))}</td>' if has_sail else "")
                    + (f'<td class="num">{esc(x.get("bib") or "")}</td>' if has_bib else "")
                    + (f'<td class="div">{esc(x.get("category") or "")}</td>' if has_cat else "")
                    + (f'<td class="div">{esc(division_text(x))}</td>' if has_div else "")
                    + (f'<td class="div">{esc(x.get("equipment") or "")}</td>' if has_eq else "")
                    + "".join(cells)
                    + (f'<td class="num">{esc(", ".join(fmt_pts(v) for v in (x.get("discard_points") or [])))}</td>' if has_dp else "")
                    + (f'<td class="num">{fmt_pts(x.get("total"))}</td>' if has_tot else "") + f'<td class="num tot stick">{fmt_pts(x.get("net"))}</td>'
                    + (f'<td>{esc(x.get("prize_published") or "")}</td>' if has_prize else "") + '</tr>')
    # seizoensklassement: boven de racekolommen de wedstrijddagen die als eigen wedstrijd in het archief staan (data/seizoen_dagen.json)
    stoprow = ""
    if r.get("_stop_links") and has_pts:
        owner = {sr: l for l in r["_stop_links"] for sr in l["races"].values()}
        cells, i = [], 0
        while i < len(races):
            l, j = owner.get(races[i]), i
            while j + 1 < len(races) and owner.get(races[j + 1]) is l: j += 1
            lab = (f'<a href="{esc(l["stop"])}.html" title="{esc(l["_stop_ev"]["name"])}">{esc(l["_label"])}</a>') if l else ""
            cells.append(f'<th scope="colgroup" colspan="{j - i + 1}" class="stop-h">{lab}</th>')
            i = j + 1
        left = 2 + sum(map(bool, (has_sail, has_bib, has_cat, has_div, has_eq)))
        right = 1 + sum(map(bool, (has_dp, has_tot, has_prize)))
        stoprow = f'<tr class="stops"><th colspan="{left}" class="stop-l">Wedstrijddag</th>{"".join(cells)}<th colspan="{right}"></th></tr>'
    sc = r["format"].get("scoring_system")
    cap = ("Punten per race; laagste netto wint." if has_pts else "Punten per race zijn voor dit klassement niet gepubliceerd; laagste netto wint.") + (" Weggelaten scores tussen haakjes." if any(x.get("discarded") for x in ents) else "")           + (f" Puntentelling: {esc(sc)}." if sc else "") + (" Een * achter de plaats is zo gepubliceerd." if any("*" in str(x.get("rank_published") or "") for x in ents) else "")
    if r["format"].get("code_points") is not None: cap += f' Bij een code zonder punten telt de bron {fmt_pts(r["format"]["code_points"])} punten.'
    nc = len(ents) - n_counted(r)
    if nc: cap += f" Niet in de tabel: {nc} ingeschreven {'rider' if nc == 1 else 'riders'} {nc_basis(r)} ({'heeft' if nc == 1 else 'hebben'} niet meegevaren)."
    return f"""<div class="tbl-wrap"><table class="res fleet">
<thead>{stoprow}<tr><th scope="col" class="rk">Pl.</th><th scope="col">Naam</th>{'<th scope="col">Zeilnr.</th>' if has_sail else ''}{'<th scope="col" class="num">Startnr.</th>' if has_bib else ''}{'<th scope="col">Categorie</th>' if has_cat else ''}{'<th scope="col">Divisie</th>' if has_div else ''}{'<th scope="col">Materiaal</th>' if has_eq else ''}{head}{'<th scope="col" class="num">Weggelaten</th>' if has_dp else ''}{'<th scope="col" class="num">Totaal</th>' if has_tot else ''}<th scope="col" class="num stick">Netto</th>{'<th scope="col">Prijs</th>' if has_prize else ''}</tr></thead>
<tbody>{''.join(rows)}</tbody></table></div>
<p class="tbl-cap">{cap}</p>"""


def fleet_line(r):
    e = r["event"]
    bits = []
    if e.get("fleet"): bits.append(f'fleet {e["fleet"]}')
    if e.get("equipment") and (e["equipment"].lower() not in (e.get("fleet") or "").lower()): bits.append(e["equipment"])
    return (", ".join(bits)).capitalize() + "." if bits else ""


GROUP_NAMES = {"A Final": "A-finale", "B Final": "B-finale", "C Final": "C-finale", "D Final": "D-finale"}
STATUS_NL = {"racing": "niet afgerond", "unstarted": "niet gestart"}


def eliminations_html(P, r, pre):
    els = r.get("eliminations") or []
    if not els: return ""
    pid2name = {x["person"]: x.get("name") for x in r["entries"] if x.get("person")}
    no_pts = set(r["format"].get("eliminations_without_points") or [])
    out = []
    for e in els:
        groups = e["groups"]
        finals = [g for g in groups if g["type"] == "final"] or groups
        winner = next((x for x in (finals[0]["results"] if finals else []) if x.get("rank") == 1), None)
        state = [g for g in groups if g.get("status") and g["status"] != "complete"]
        tag = ""
        if e["n"] in no_pts: tag = '<span class="tag">zonder punten</span>'
        elif state: tag = '<span class="tag">deels niet afgerond</span>'
        win = f'<span class="el-win">{esc(winner.get("name") or pid2name.get(winner.get("person"), ""))}</span>' if winner and e["n"] not in no_pts else ""
        gh = []
        first_final = finals[0] if finals and finals[0]["type"] == "final" else (groups[0] if len(groups) == 1 else None)
        for g in groups:
            st = STATUS_NL.get(g.get("status") or "", "")
            st_html = f' <span class="tag">{st}</span>' if st else ""
            rows = "".join(
                f'<tr>{rank_cell(x.get("rank"), x.get("rank_published") or "–", g is first_final)}'
                f'<td class="nm">{rider_link(P, x.get("person"), x.get("name") or pid2name.get(x.get("person")), pre)}</td>'
                f'<td class="rem">{remark_html(x.get("remark"))}</td></tr>' for x in g["results"])
            gh.append(f'<section class="heat{" final" if g["type"] == "final" else ""}"><h4>{esc(GROUP_NAMES.get(g["name"], g["name"]))}'
                      f'{st_html}</h4>'
                      f'<table class="heat-t"><tbody>{rows or "<tr><td>geen deelnemers</td></tr>"}</tbody></table></section>')
        out.append(f'<details class="elim" id="eliminatie-{e["n"]}"><summary><span class="el-n">Eliminatie {e["n"]}</span>{win}{tag}</summary>'
                   f'<div class="heats">{"".join(gh)}</div></details>')
    return (f'<section class="block"><div class="block-h"><h2>Heats en finales</h2>'
            f'<button type="button" class="linkbtn" data-toggle-all>Alles openklappen</button></div>{"".join(out)}</section>')


def source_html(r, ev):
    s = r.get("source") or {}
    items = []
    if s.get("url"):
        items.append(f'<a href="{esc(s["url"])}" rel="noopener">{esc(s.get("name") or s["url"])}</a>')
    elif s.get("name"):
        items.append(esc(s.get("name")))
    for m in (s.get("metadata_sources") or []) + ev.get("meta_sources", []):
        if m.get("url") and m["url"] not in "".join(items):
            items.append(f'<a href="{esc(m["url"])}" rel="noopener">{esc(m["name"])}</a>')
    return "<p class='src'>Bron: " + "; ".join(dict.fromkeys(items)) + "</p>" if items else ""


def named(ev, r):
    """Naam van de wedstrijd, met de klasse erachter als de wedstrijd meer dan één klasse heeft ('NK Course 2018, Raceboard')."""
    return ev["name"] + (f", {class_label(r)}" if sum(1 for x in ev["results"] if not extra_ranking(x)) > 1 else "")


def seizoen_html(r, pre="", cls=False):
    """Verwijzing tussen een wedstrijddag en het seizoensklassement waar die dag in zit (data/seizoen_dagen.json). Met cls (wedstrijdpagina met
    meerdere klassen) staat de klasse van deze uitslag ervoor, zodat te zien is welke zin bij welke klasse hoort."""
    out = ""
    lead = f"<strong>{esc(class_label(r))}</strong>: " if cls else ""
    l = r.get("_season_link")
    if l:
        verschil = f" In {len(l['known_differences'])} racecellen wijken de twee bronnen af (zie de toelichting onderaan)." if l.get("known_differences") else ""
        out += (f"<p class='sibs'>{lead}Deze wedstrijddag telt mee voor het seizoensklassement <a href=\"{pre}{esc(l['season'])}.html\">{esc(named(l['_season_ev'], l['_season_r']))}</a>: "
                f"races {esc(l['_span'])} van dat klassement.{verschil}</p>")
    ls = r.get("_stop_links") or []
    if ls:
        days = ", ".join(f'<a href="{pre}{esc(x["stop"])}.html">{esc(named(x["_stop_ev"], x["_stop_r"]))}</a> (races {esc(x["_span"])})' for x in ls)
        covered = {sr for x in ls for sr in x["races"].values()}
        rest = [c for c in r["format"].get("races") or [] if c not in covered]
        out += (f"<p class='sibs'>{lead}Seizoensklassement over meerdere wedstrijddagen. Als eigen wedstrijd in het archief: {days}."
                + (f" Van de andere {len(rest)} races staat de daguitslag niet in het archief." if rest else "") + "</p>")
    return out


def result_page(P, r, ev):
    pre = "../"
    notes = [n for n in r.get("notes", []) if "dubbele spaties" not in n]
    cov = r.get("coverage")
    warn = f'<p class="note warn">{esc(r.get("coverage_note") or "Deze uitslag is niet compleet: de bron bevat niet alle deelnemers.")}</p>' if cov == "partial" else ""
    if r.get("provisional"):
        warn = f'<p class="note warn">{esc(r.get("provisional_note") or "Dit is een tussenstand, niet de einduitslag.")}</p>'
    ft = r["format"]["type"]
    table = result_table_elim(P, r, pre) if ft == "elimination" else (
        result_table_ld(P, r, pre) if ft in ("long_distance", "placings") else (
        result_table_fleet(P, r, pre) if ft == "fleet_racing" else (
        result_table_series(P, r, pre) if ft == "series_standings" else (
        result_table_speed(P, r, pre) if ft == "speed" else "<p>Dit formaat wordt nog niet getoond.</p>"))))
    siblings = [x for x in ev["results"] if x["id"] != r["id"]]
    sib = ("<p class='sibs'>Andere klassen: " + ", ".join(f'<a href="{esc(x["id"])}.html">{esc(class_label(x))}</a>' for x in siblings) + "</p>") if siblings else ""
    sib += seizoen_html(r)
    for l in ([r["_season_link"]] if r.get("_season_link") else []) + (r.get("_stop_links") or []):
        if l.get("toelichting") and l["toelichting"] not in notes: notes.append(l["toelichting"])
    body = f"""{crumbs([("wedstrijden.html", "Wedstrijden")] + reeks_crumb(ev) + [(f"wedstrijd/{ev['slug']}.html", ev["name"]), (None, class_label(r))], 1)}
<header class="ph">
  <h1>{esc(class_label(r))}{' (tussenstand)' if r.get('provisional') else ''}</h1>
  <p class="lede"><a href="../wedstrijd/{esc(ev['slug'])}.html">{esc(ev['name'])}</a>. {event_meta_line(ev)}. {n_counted(r)} deelnemers. {fleet_line(r)}</p>
{('<p class="aka">Gepubliceerd als: ' + esc(published_class(r)) + '</p>') if published_class(r) else ''}
</header>
{warn}{sib}
{table}
{eliminations_html(P, r, pre)}
<section class="block small">
{source_html(r, ev)}
{('<ul class="notes">' + ''.join(f'<li>{esc(n)}</li>' for n in notes) + '</ul>') if notes else ''}
</section>"""
    return page(f"{ev['name']}, {class_label(r)}: {'tussenstand' if r.get('provisional') else 'uitslag'}", body, 1, "wedstrijden", result_desc(P, r, ev))


def reeks_crumb(ev):
    """Stap in het kruimelpad naar de reekspagina, als de reeks er een heeft."""
    return [(f"reeks/{ev['reeks']}.html", ev["series"])] if ev.get("reeks") else []


def podium_html(P, r, pre, n=3):
    rows = []
    for x in [x for x in r["entries"] if counted(x)][:n]:
        if x.get("rank") is None: continue
        val = fmt_pts(x.get("net")) + " netto" if r["format"]["type"] in ("elimination", "fleet_racing") else (
            fmt_pts(x.get("net")) + " punten" if r["format"]["type"] == "series_standings" else
            speed_text(r, x.get("speed")) if r["format"]["type"] == "speed" else
            (f'{x.get("laps")} rondes' if x.get("laps") is not None else (x.get("time") or "")))
        rows.append(f'<li><span class="pos{" p1" if x["rank"] == 1 else ""}">{x["rank"]}</span>'
                    f'<span class="who">{rider_link(P, x.get("person"), x.get("name"), pre)}</span><span class="val">{esc(val)}</span></li>')
    return "<ol class='podium'>" + "".join(rows) + "</ol>"


def facts_html(ev, stops):
    """The facts of an event in one row under the title: when, where, how many."""
    races = {len(r["format"].get("races") or []) for r in ev["results"]} if len(ev["results"]) == 1 else set()
    season = event_meta_line(ev).startswith(("Einduitslag", "Tussenstand"))
    f = [] if season else [("Datum", fmt_date(ev["date"], ev.get("date_end")) or "Onbekend"), ("Plaats", ev["location"] or "Onbekend")]
    if stops: f.append(("Stops", len(stops)))
    if len(ev["results"]) > 1: f.append(("Klassen", len(ev["results"])))
    if races and max(races): f.append(("Races", max(races)))
    f.append(("Riders", ev["participants"]))
    if ev.get("organizer"):
        kort = re.search("[(](NVW|WSCA|KNWV)[)]$", ev["organizer"])
        f.append(("Organisatie", kort[1] if kort else ev["organizer"]))
    return '<dl class="feiten">' + "".join(f"<div><dt>{esc(k)}</dt><dd>{'<a href="#stops">' + str(v) + '</a>' if k == 'Stops' else esc(str(v))}</dd></div>" for k, v in f) + "</dl>"


def top_table(P, r, stops, n=10):
    """The first n of a single class, with the place at each stop (like the season tables of other archives)."""
    per = []
    for s in stops if len(stops) <= 5 else []:
        ids = {x["person"] for x in r["entries"] if x.get("person") and counted(x)}
        q = max([q for q in s["results"] if not extra_ranking(q)] or s["results"], key=lambda q: sum(x.get("person") in ids for x in q["entries"]))
        per.append((s, {x["person"]: x.get("rank") for x in reversed(q["entries"]) if x.get("person") and counted(x)}))
    head = "".join(f'<th scope="col" class="num"><a href="{esc(s["slug"])}.html" title="{esc(s["location"] or s["name"])}">Stop {s["stop"] or i}</a></th>' for i, (s, _) in enumerate(per, 1))
    sail = not per and any(x.get("sail") for x in r["entries"])
    rows = []
    for x in [x for x in r["entries"] if counted(x)][:n]:
        cells = "".join(f'<td class="num pl">{d.get(x.get("person")) or "–"}</td>' for _, d in per)
        rows.append(f'<tr>{rank_cell(x.get("rank"), x.get("remark"))}<th scope="row" class="nm">{rider_link(P, x.get("person"), x.get("name"), "../")}</th>'
                    + (f'<td>{sail_html(x.get("sail"))}</td>' if sail else "") + cells + f'<td class="num tot">{esc(value_text(r, x))}</td></tr>')
    kop = {"speed": "Snelheid", "long_distance": "Tijd", "placings": ""}.get(r["format"]["type"], "Punten")
    if not any(value_text(r, x) for x in r["entries"]): kop = ""          # only places published
    return f"""<div class="tbl-wrap"><table class="res top"><thead><tr><th scope="col" class="rk">Pl.</th><th scope="col">Naam</th>{'<th scope="col">Zeilnr.</th>' if sail else ''}{head}<th scope="col" class="num">{kop}</th></tr></thead>
<tbody>{''.join(rows)}</tbody></table></div>"""


def value_text(r, x):
    """Points, time, laps or speed of an entry, without words."""
    ft = r["format"]["type"]
    if ft in ("elimination", "fleet_racing", "series_standings"): return fmt_pts(x.get("net"))
    if ft == "speed": return speed_text(r, x.get("speed"))
    return f'{x.get("laps")} rondes' if x.get("laps") is not None else (x.get("time") or "")


def editions_html(ev, events, year_page=False):
    """All editions of the series as a row of years under the title. On the page of a stop the year itself stays a link."""
    es = [(jaargang(st[0]) if st else (e["slug"], e["name"]), (st[0] if st else e)) for e, st in bundel(sorted([e for e in events.values() if ev["series"] and e["series"] == ev["series"]], key=lambda e: e["sortdate"]))]
    here = jaargang(ev)[0] if is_stop(ev) or ev["_eind"] is ev else ev["slug"]
    if len(es) < 2 or here not in [k[0] for k, _ in es]: return ""
    n = Counter(e["year"] for _, e in es)

    def lab(k, e):
        if n[e["year"]] == 1: return str(e["year"])
        short = k[1].replace(ev["series"], "").replace(str(e["year"]), "").strip(" ,")
        if e["date"] and not e["_eind"] and k[1].startswith(ev["series"]): short = fmt_date(e["date"]).rsplit(" ", 1)[0]
        return f'{e["year"]} ({short})' if short else str(e["year"])

    def item(k, e):
        if k[0] == here and (year_page or not is_stop(ev)): return f'<b aria-current="page">{esc(lab(k, e))}</b>'
        return f'<a href="{esc(k[0])}.html" title="{esc(k[1])}"{' class="hier"' if k[0] == here else ""}>{esc(lab(k, e))}</a>'
    return f'<nav class="jaar-rij" aria-label="{esc(ev["series"])} in andere jaren">{"".join(item(k, e) for k, e in es)}</nav>'


def stops_table(P, stops, label=False):
    """The stops of a year as one table: number, place, date, riders and the winner of each class."""
    rows = []
    for i, e in enumerate(stops, 1):
        main = [r for r in e["results"] if not extra_ranking(r)] or e["results"]
        win = "".join("<div>" + (f'<span class="muted">{esc(class_label(r))}:</span> ' if label or len(main) > 1 else "") + names_at(P, r, 1, "../") + (" (tussenstand)" if r.get("provisional") else "") + "</div>" for r in main)
        d = fmt_date(e["date"], e.get("date_end"))
        own = "" if not e["location"] or e["name"].startswith(e["series"]) else e["name"] + ", "
        rows.append(f'<tr><td class="rk">{e["stop"] or i}</td><th scope="row"><a href="{esc(e["slug"])}.html">{esc(e["location"] or e["name"])}</a><small>{esc(own + (d.rsplit(" ", 1)[0] if d else "datum onbekend"))}<span class="smal">, {e["participants"]}&nbsp;riders</span></small></th><td class="num">{e["participants"]}</td><td class="wn">{win}</td></tr>')
    return f"""<section class="block" id="stops"><h2>{"De stop" if len(stops) == 1 else "De stops"}</h2><div class="tbl-wrap"><table class="res stoptab">
<thead><tr><th scope="col" class="rk">Nr.</th><th scope="col">Plaats</th><th scope="col" class="num">Riders</th><th scope="col">Winnaar</th></tr></thead><tbody>{''.join(rows)}</tbody></table></div></section>"""


def year_only_page(P, stops, events):
    """Year page of a bundled series without a final standing in the archive: only the stops."""
    s0 = stops[0]; slug, name = jaargang(s0)
    riders = len({x["person"] for e in stops for r in e["results"] for x in r["entries"] if x.get("person")})
    body = f"""{crumbs([("wedstrijden.html", "Wedstrijden")] + reeks_crumb(s0) + [(None, name)], 1)}
<header class="ph">
  <h1>{esc(name)}</h1>
  {editions_html(s0, events, True)}
  <dl class="feiten"><div><dt>Stops</dt><dd>{len(stops)}</dd></div><div><dt>Riders</dt><dd>{riders}</dd></div></dl>
</header>
<div class="twee">{stops_table(P, stops, len({class_label(r) for e in stops for r in e["results"]}) > 1)}
{verhaal_html(P, slug, events) or f'<section class="block"><h2>Einduitslag</h2><p class="muted">De einduitslag van {s0["year"]} is nog niet gevonden.</p></section>'}</div>"""
    return page(f"Uitslag {name}", body, 1, "wedstrijden", f"{name}: {n_stops(len(stops))} met de winnaar van elke klasse.")


def verhaal_html(P, slug, events):
    """Short story about the event with a few figures (data/verhalen.json, written by hand from the results and the sources listed with it)."""
    v = VERHALEN.get(slug)
    if not v: return ""
    paginas = {"rider": P, "wedstrijd": set(events) | {jaargang(e)[0] for e in events.values() if is_stop(e)}}

    def link(m):
        text, to = m.groups(); kind, _, key = to.partition(":")
        if kind in ("rider", "wedstrijd"):
            if key not in paginas[kind]: raise SystemExit(f"data/verhalen.json, {slug}: {to} bestaat niet")
            to = f"../{kind}/{key}.html"
        return f'<a href="{to}">{text}</a>'
    tekst = "".join("<p>" + re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", link, esc(p)) + "</p>" for p in v["tekst"])
    cijfers = "".join(f"<li><strong>{esc(a)}</strong> <span>{esc(b)}</span></li>" for a, b in v.get("cijfers", []))
    src = "; ".join(f'<a href="{esc(u)}" rel="noopener">{esc(n)}</a>' if u else esc(n) for n, u in v["bronnen"])
    return f"""<section class="block verhaal" id="verhaal"><h2>{esc(v['kop'])}</h2>
{f'<ul class="cijfers">{cijfers}</ul>' if cijfers else ''}
{tekst}
<p class="src small">Geschreven op basis van de uitslagen in dit archief en deze bronnen: {src}.</p>
</section>"""


def event_page(P, ev, events):
    pre = "../"
    stops = next((st for e, st in bundel(list(events.values())) if e is ev), []) if ev["_eind"] is ev else []
    cls = []
    fleets = [r["event"].get("fleet") for r in ev["results"]]
    grouped = any(fleets) and len(set(fleets)) > 1
    single = len(ev["results"]) == 1
    n = 5 if len(ev["results"]) == 2 else 3
    cur = object(); main = rest = []

    def card(r, single=single):
        nr = n_counted(r); k = 10 if single else n
        more = (f'Alle {nr} riders' if nr > k else 'Uitgebreide uitslag') + (', met de punten per race' if any(x.get("points") for x in r["entries"]) else '')
        label = class_label(r) + (" (tussenstand)" if r.get("provisional") else "")
        if single: h = f'<h2>{"Tussenstand" if r.get("provisional") else "Einduitslag" if stops else "Uitslag"} <small class="muted">{esc(class_label(r))}</small></h2>'
        else: h = f'<h3><a href="../uitslag/{esc(r["id"])}.html">{esc(label)}</a></h3>'
        return f"""<section class="cls">
  {h}
  {top_table(P, r, stops) if single else podium_html(P, r, pre, n)}
  <p class="more"><a href="../uitslag/{esc(r['id'])}.html">{more}</a>{' (onvolledig)' if r.get('coverage') == 'partial' and not r.get('provisional') else ''}</p>
</section>"""
    if grouped:
        for r in sorted(ev["results"], key=lambda r: (fleets.index(r["event"].get("fleet")), not r.get("aggregate"))):
            if r["event"].get("fleet") != cur:
                cur = r["event"].get("fleet")
                cls.append(f'<h2 class="fleet-h">Fleet: {esc(cur or "overig")}</h2>')
            cls.append(card(r))
    else:
        main = [r for r in ev["results"] if not extra_ranking(r)] or ev["results"]
        cls = [card(r) for r in main]
        rest = [r for r in ev["results"] if r not in main]
        if rest: cls.append('<h2 class="fleet-h">Deelklassementen</h2>' + "".join(card(r) for r in rest))
    oth = (f'<p class="sibs">{"Stop " + str(ev["stop"]) if ev.get("stop") else "Stop"} van <a href="{esc(jaargang(ev)[0])}.html">{esc(jaargang(ev)[1])}</a>, met de einduitslag en alle stops.</p>') if is_stop(ev) else ""
    srcs = "".join(f'<li><a href="{esc(m["url"])}" rel="noopener">{esc(m["name"])}</a></li>' for m in ev.get("meta_sources", []) if m.get("url"))
    up = [(f"wedstrijd/{jaargang(ev)[0]}.html", jaargang(ev)[1])] if is_stop(ev) else []
    verhaal = verhaal_html(P, ev["slug"], events)
    naast = verhaal and not single and not grouped and rest  # story beside (or right after) the main result, sub rankings below it
    grid = f'<div class="cls-grid">{"".join(cls)}</div>'
    kop = f"<h2>{'Tussenstand' if all(r.get('provisional') for r in ev['results']) else 'Einduitslag' if stops else 'Uitslag'}</h2>" if not single and not grouped else ""
    stab = stops_table(P, stops, not single) if stops else ""
    if single: lay = f'<div class="twee"><div class="kol">{"".join(cls)}{stab}</div>{verhaal}</div>' if verhaal else (f'<div class="twee">{"".join(cls)}{stab}</div>' if stab else f'<div class="een">{"".join(cls)}</div>')
    elif naast:
        sub = f'<section class="block"><h2>Deelklassementen</h2><div class="cls-grid">{"".join(card(r) for r in rest)}</div></section>'
        if len(main) == 1: lay = f'<div class="twee"><div class="kol">{card(main[0], True)}{stab}</div>{verhaal}</div>{sub}'
        else: lay = f'<section class="block">{kop}<div class="cls-grid">{"".join(card(r) for r in main)}</div></section>' + (f'<div class="twee">{stab}{verhaal}</div>' if stab else verhaal) + sub
    else: lay = f'<section class="block">{kop}{grid}</section>' + (f'<div class="twee">{stab}{verhaal}</div>' if stab and verhaal else stab + verhaal)
    body = f"""{crumbs([("wedstrijden.html", "Wedstrijden")] + reeks_crumb(ev) + up + [(None, ev["name"])], 1)}
<header class="ph">
  <h1>{esc(ev['name'])}</h1>
  {oth}
  {editions_html(ev, events)}
  {facts_html(ev, stops)}
</header>
{lay}
{'' if stops else ''.join(seizoen_html(r, "../uitslag/", sum(1 for x in ev["results"] if not extra_ranking(x)) > 1) for r in ev["results"] if not extra_ranking(r))}
{('<p class="awards">Prijzen: ' + '; '.join(f'{esc(x["award"])}: {esc(x["name"])}' for x in ev["awards"]) + '.</p>') if ev.get("awards") else ''}
{('<p class="small">Fleet = groep die samen dezelfde races vaart (bijvoorbeeld long course of short course). Per categorie is er een eigen klassement; een overall-klassement telt de categorieën samen.</p>') if grouped else ''}
<section class="block fotos" id="fotos" data-wedstrijd="{esc(ev['slug'])}" hidden>
  <div class="block-h"><h2>Foto's <small class="muted fotos-n"></small></h2><a class="fotos-upload" href="{FOTO_URL}/upload?wedstrijd={esc(ev['slug'])}" rel="noopener">Foto's toevoegen</a></div>
  <p class="fotos-leeg muted" hidden>Nog geen foto's van deze wedstrijd. Heb jij er? Voeg ze toe.</p>
  <div class="fotos-grid"></div>
</section>
{('<section class="block small"><h3>Bronnen voor datum en locatie</h3><ul class="notes">' + srcs + '</ul></section>') if srcs else ''}
{event_ld(P, ev)}"""
    return page(f"Uitslag {ev['name']}", body, 1, "wedstrijden", event_desc(P, ev))


def event_ld(P, ev):
    """SportsEvent (JSON-LD): wat, wanneer en waar, voor zoekmachines en AI-assistenten (bereikplan B0.9). Alleen als datum én locatie bekend
    zijn: Google eist bij een evenement allebei, en zonder locatie komt de pagina als fout in het rapport Evenementen van Search Console.
    De locatie 'Naam (adres)' wordt Place met naam en adres; zonder haakjes is de hele tekst beide."""
    if not ev.get("date") or not ev.get("location"): return ""
    d = {"@context": "https://schema.org", "@type": "SportsEvent", "name": ev["name"], "url": f"{SITE_URL}wedstrijd/{ev['slug']}.html",
         "startDate": ev["date"], "endDate": ev.get("date_end") or ev["date"], "sport": "Windsurfen",
         "eventAttendanceMode": "https://schema.org/OfflineEventAttendanceMode", "description": event_desc(P, ev)}
    m = re.match(r"^(.*?)\s*\((.*)\)\s*$", ev["location"])
    d["location"] = {"@type": "Place", "name": m.group(1) if m else ev["location"], "address": m.group(2) if m else ev["location"]}
    if ev.get("organizer"): d["organizer"] = {"@type": "Organization", "name": ev["organizer"]}
    if ev.get("series"): d["superEvent"] = {"@type": "EventSeries", "name": ev["series"]}
    return json_ld(d)


def event_item(e, pre=""):
    """Een wedstrijd in een lijst: naam, datum en plaats, en een link per klasse."""
    chips = "".join(f'<a class="chip" href="{pre}uitslag/{esc(r["id"])}.html">{esc(class_label(r))}</a>' for r in e["results"])
    return f"""<li class="ev">
  <div class="ev-h"><a class="ev-name" href="{pre}wedstrijd/{esc(e['slug'])}.html">{esc(e['name'])}</a><span class="ev-meta">{event_meta_line(e)}</span></div>
  <div class="chips">{chips}</div>
</li>"""


def event_items(es, pre=""):
    """List of events; the stops of a bundled series fold out under the year."""
    out = []
    for e, stops in bundel(es):
        if not stops: out.append(event_item(e, pre)); continue
        slug, name = jaargang(stops[0])
        inner = f'<details class="stops"><summary>{n_stops(len(stops))}</summary><ul class="evs">{"".join(event_item(x, pre) for x in stops)}</ul></details>'
        head = event_item(e, pre) if e else (f'<li class="ev"><div class="ev-h"><a class="ev-name" href="{pre}wedstrijd/{esc(slug)}.html">{esc(name)}</a><span class="ev-meta">Einduitslag nog niet gevonden</span></div></li>')
        out.append(head[:head.rindex("</li>")] + inner + "</li>")
    return "".join(out)


def events_page(events, R):
    by_year = defaultdict(list)
    for e in events.values(): by_year[e["year"]].append(e)
    secs = []
    for y in sorted(by_year, reverse=True):
        items = event_items(sorted(by_year[y], key=lambda e: e["sortdate"], reverse=True))
        secs.append(f'<section class="year" id="jaar-{y}"><h2 class="yr"><a href="jaar/{y}.html">{y}</a></h2><ul class="evs">{items}</ul></section>')
    reeks_links = "".join(f'<a href="reeks/{esc(s)}.html">{esc(x["name"])} <span class="muted">{len(bundel(x["events"]))}</span></a>'
                          for s, x in sorted(R.items(), key=lambda kv: (-len(bundel(kv[1]["events"])), kv[1]["name"])))
    jaar_links = "".join(f'<a href="jaar/{y}.html">{y}</a>' for y in sorted(by_year, reverse=True))
    body = f"""<header class="ph"><h1>Wedstrijden</h1>
<p class="lede">Alle wedstrijden in het archief, nieuwste eerst. Klik op een klasse voor de volledige uitslag.</p></header>
<section class="block idx" id="reeksen"><h2>Per reeks</h2><p class="small">Alle edities van een reeks, met de winnaars per jaar. Het getal is het aantal edities in het archief.</p>
<nav class="chips" aria-label="Reeksen">{reeks_links}</nav></section>
<section class="block idx"><h2>Per jaar</h2><nav class="az" aria-label="Jaren">{jaar_links}</nav></section>
{''.join(secs)}"""
    ys = sorted(e["year"] for e in events.values())
    return page("Alle windsurfwedstrijden en uitslagen", body, 0, "wedstrijden",
                f"Alle {len(events)} windsurfwedstrijden in het archief, van {ys[0]} tot en met {ys[-1]}, nieuwste eerst: "
                f"NK's, regiocups, rondjes en cups, met de uitslag van elke klasse.")


def top_list(P, apps, key, n, pre="", cap=None):
    """Ranglijst (meeste starts, overwinningen ...): de eerste n, aangevuld met wie gelijk staat met de laatste; wie het maar één keer deed telt
    niet. Met cap: worden het er door gelijke standen meer, dan valt de groep op de laatste plaats weg (als er dan nog iemand overblijft)."""
    ranked = [(pid, v) for pid, v in Counter({pid: key(a) for pid, a in apps.items()}).most_common() if v > 0]
    if not ranked: return ""
    cut = max(ranked[:n][-1][1], 2)
    rows = [(pid, v) for pid, v in ranked if v >= cut]
    if cap and len(rows) > cap and any(v > cut for _, v in rows): rows = [(pid, v) for pid, v in rows if v > cut]
    if not rows: return "<p class='muted'>Nog niemand vaker dan één keer.</p>"
    return ("<ol class='rank'>" + "".join(f'<li><a href="{pre}rider/{esc(pid)}.html">{esc(P[pid]["name"])}</a><span class="num">{v}</span></li>'
                                         for pid, v in rows) + "</ol>")


def tellende(apps):
    """Per rider the starts that count for wins and podiums: enough participants, and not a stop of a year with a final standing."""
    return {pid: [x for x in a if x["n"] >= STAT_MIN and not telt_niet(x["r"], x["ev"])] for pid, a in apps.items()}


def n_wins(a): return sum(1 for x in a if x["rank"] == 1 and not x["prov"])
def n_pods(a): return sum(1 for x in a if x["rank"] and x["rank"] <= 3 and not x["prov"])


def apps_in(P, apps, slugs):
    """De optredens van elke rider, beperkt tot een set wedstrijden (voor reeks- en jaarpagina's); riders zonder optreden vallen weg."""
    sub = {pid: [x for x in a if x["ev"]["slug"] in slugs] for pid, a in apps.items() if pid in P}
    return {pid: a for pid, a in sub.items() if a}


def reeks_page(P, R, apps):
    """Pagina per wedstrijdreeks (bereikplan B1.1): de winnaars per editie en klasse, wie het vaakst won of op het podium stond, riders per jaar
    en alle edities. Geen titels: wat als Nederlandse titel telt, beslist Max (B1.2); hier staat alleen wie elke uitslag won."""
    pre = "../"
    es, name = R["events"], R["name"]
    ys = sorted({e["year"] for e in es})
    span = f"{ys[0]}–{ys[-1]}" if ys[0] != ys[-1] else str(ys[0])
    sub = apps_in(P, apps, {e["slug"] for e in es})
    starts_n = sum(len(a) for a in sub.values())
    einde = {pid: [x for x in a if not telt_niet(x["r"], x["ev"])] for pid, a in sub.items()}        # wins and podiums: the final standing, not the stops in it
    groups, any_prov = [], False
    for e in reversed(es):
        main = [r for r in e["results"] if not extra_ranking(r)] or e["results"]
        rows = []
        for i, r in enumerate(main):
            any_prov |= bool(r.get("provisional"))
            ev_cell = (f'<th scope="rowgroup" rowspan="{len(main)}" class="ed"><a href="../wedstrijd/{esc(e["slug"])}.html">{esc(e["name"])}</a>'
                       f'<small class="sub">{esc(fmt_date(e["date"], e.get("date_end")) or e["year"])}</small></th>') if i == 0 else ""
            prov = ' <small class="muted">tussenstand</small>' if r.get("provisional") else ""
            rows.append(f'<tr>{ev_cell}<td><a href="../uitslag/{esc(r["id"])}.html">{esc(class_label(r))}</a>{prov}</td>'
                        + "".join(f'<td class="nm">{names_at(P, r, k, pre)}</td>' for k in (1, 2, 3)) + "</tr>")
        groups.append(f'<tbody>{"".join(rows)}</tbody>')
    uitleg = "De winnaar van elke uitslag in het archief."
    if name.upper().startswith(("NK", "ONK")):
        uitleg += " Of dat ook de Nederlandse titel was, hangt af van de reglementen van dat jaar, bijvoorbeeld bij meerdere stops."
    if any_prov: uitleg += " Een tussenstand is de stand na een deel van de wedstrijd: daar staat wie op dat moment voor lag."
    per_year = defaultdict(set)
    for pid, a in sub.items():
        for x in a: per_year[x["ev"]["year"]].add(pid)
    series = [(y, len(per_year[y])) for y in sorted(per_year)]
    chart = ""
    if len(series) >= 3:
        tbl = "".join(f'<tr><th scope="row">{y}</th><td class="num">{v}</td></tr>' for y, v in series)
        chart = f"""<section class="block">
  <h2>Riders per jaar</h2>
  <p class="muted">Aantal verschillende riders met minstens één start in {esc(name)} in dat jaar.</p>
  {chart_svg(series, "riders")}
  <details class="tbl-view"><summary>Als tabel</summary><table class="list"><thead><tr><th scope="col">Jaar</th><th scope="col" class="num">Riders</th></tr></thead><tbody>{tbl}</tbody></table></details>
</section>"""
    last = es[-1]
    ook = f"<p>{REEKS_OOK[name][0]}</p>" if name in REEKS_OOK else ""
    body = f"""{crumbs([("wedstrijden.html", "Wedstrijden"), (None, name)], 1)}
<header class="ph">
  <h1>{esc(name)}</h1>
  <p class="lede">{f"{len(ys)} jaren en {n_stops(sum(map(is_stop, es)))}" if any(map(is_stop, es)) else f"{len(es)} edities"} in het archief, van {ys[0]} tot en met {ys[-1]}, met {len(sub)} riders en {starts_n} starts. Laatste editie: <a href="../wedstrijd/{esc(last['slug'])}.html">{esc(last['name'])}</a>.</p>{ook}
</header>
<section class="block">
  <h2>Winnaars per editie</h2>
  <p class="small">{uitleg}</p>
  <div class="tbl-wrap"><table class="list reeks-w">
  <thead><tr><th scope="col">Editie</th><th scope="col">Klasse</th><th scope="col">Winnaar</th><th scope="col">2e</th><th scope="col">3e</th></tr></thead>
  {"".join(groups)}</table></div>
</section>
<section class="block tops">
  <div><h2>Meeste overwinningen</h2>{top_list(P, einde, n_wins, 8, pre, cap=15)}</div>
  <div><h2>Meeste podiumplaatsen</h2>{top_list(P, einde, n_pods, 8, pre, cap=15)}</div>
  <div><h2>Meeste starts</h2>{top_list(P, sub, len, 10, pre, cap=15)}</div>
</section>
{chart}
<section class="block">
  <div class="block-h"><h2>Alle edities</h2><span class="small">nieuwste eerst</span></div>
  <ul class="evs">{event_items(list(reversed(es)), pre)}</ul>
</section>"""
    top = Counter({pid: n_wins(a) for pid, a in einde.items()}).most_common(1)
    desc = f"Alle {len(bundel(es))} edities van {name} in het archief ({span}): de winnaars per klasse, riders per jaar en wie het vaakst won."
    if top and top[0][1] >= 2: desc += f" Meeste overwinningen: {P[top[0][0]]['name']} ({top[0][1]}×)."
    title = f"{name}{'' if 'windsurf' in name.lower() else ' windsurfen'}: uitslagen en winnaars {span}"
    return page(title, body, 1, "wedstrijden", desc)


def jaar_page(P, y, es, apps, years):
    """Pagina per jaar (bereikplan B1.3): de wedstrijden van dat jaar op datum met de winnaar van elke klasse, en wie het vaakst startte."""
    pre = "../"
    es = sorted(es, key=lambda e: (e["sortdate"], e["name"]))
    sub = apps_in(P, apps, {e["slug"] for e in es})
    cards = []
    for e, stops in bundel(es):
        uitklap = (f'<details class="stops"><summary>{n_stops(len(stops))}</summary><ul class="winners">'
                   + "".join(f'<li><a href="../wedstrijd/{esc(x["slug"])}.html">{esc(x["name"])}</a><span>{esc(fmt_date(x["date"], x.get("date_end")) or "")}</span></li>' for x in stops)
                   + "</ul></details>") if stops else ""
        if e is None:
            cards.append(f"""<article class="ev-card">
  <h3><a href="../wedstrijd/{esc(jaargang(stops[0])[0])}.html">{esc(jaargang(stops[0])[1])}</a></h3>
  <p class="ev-meta">Einduitslag nog niet gevonden.</p>
  {uitklap}
</article>""")
            continue
        lis = "".join(f'<li><a href="../uitslag/{esc(r["id"])}.html">{esc(class_label(r))}</a>'
                      f'<span>{names_at(P, r, 1, pre)}{" (tussenstand)" if r.get("provisional") else ""}</span></li>' for r in e["results"])
        reeks = f'<p class="small">Reeks: <a href="../reeks/{esc(e["reeks"])}.html">{esc(e["series"])}</a>, alle edities en winnaars</p>' if e.get("reeks") else ""
        cards.append(f"""<article class="ev-card">
  <h3><a href="../wedstrijd/{esc(e['slug'])}.html">{esc(e['name'])}</a></h3>
  <p class="ev-meta">{event_meta_line(e)}. {e['participants']} riders.</p>
  <ul class="winners">{lis}</ul>{uitklap}{reeks}
</article>""")
    i = years.index(y)
    nav = [f'<a href="{years[i - 1]}.html">← {years[i - 1]}</a>'] if i > 0 else []
    nav.append(f'<a href="../wedstrijden.html#jaar-{y}">Alle jaren</a>')
    if i < len(years) - 1: nav.append(f'<a href="{years[i + 1]}.html">{years[i + 1]} →</a>')
    n = len(es)
    tops = ""
    if n >= 2:
        tops = f'<section class="block tops"><div><h2>Meeste starts in {y}</h2>{top_list(P, sub, len, 10, pre, cap=15)}</div></section>'
    body = f"""{crumbs([("wedstrijden.html", "Wedstrijden"), (None, str(y))], 1)}
<header class="ph">
  <h1>Windsurfwedstrijden {y}</h1>
  <p class="lede">{n} {'wedstrijd' if n == 1 else 'wedstrijden'} uit {y} in het archief, met {len(sub)} riders en {sum(len(a) for a in sub.values())} starts. Op datum, met de winnaar van elke klasse.</p>
  <p class="more">{" · ".join(nav)}</p>
</header>
<section class="block">
  <h2>{'De wedstrijd' if n == 1 else 'De wedstrijden'}</h2>
  <div class="ev-cards">{''.join(cards)}</div>
</section>
{tops}"""
    names = [e["name"] for e in es]
    if n == 1: desc = f"De windsurfwedstrijd uit {y} in het archief: {names[0]}, met de winnaar van elke klasse."
    else: desc = f"Alle {n} windsurfwedstrijden uit {y} in het archief, met de winnaar van elke klasse: " + ", ".join(names[:3]) + (f" en {n - 3} meer." if n > 3 else ".")
    return page(f"Windsurfwedstrijden {y}: alle uitslagen", body, 1, "wedstrijden", desc)


def best_of(apps):
    ranked = [a for a in apps if a["rank"] and not a.get("prov")]
    if not ranked: return None
    return min(ranked, key=lambda a: (a["rank"], a["n"]))


def riders_page(P, apps):
    groups = defaultdict(list)
    for pid, a in apps.items():
        p = P.get(pid)
        if not p: continue
        k = surname_key(p["name"])
        groups[(k[:1] or "#").upper()].append((k, pid, p, a))
    letters = sorted(groups)
    idx = "".join(f'<a href="#letter-{l}">{l}</a>' for l in letters)
    secs = []
    for l in letters:
        rows = []
        for k, pid, p, a in sorted(groups[l]):
            years = sorted({x["ev"]["year"] for x in a})
            yr = f"{years[0]}–{years[-1]}" if len(years) > 1 and years[0] != years[-1] else str(years[0])
            b = best_of(a)
            best = f'{b["rank"]}e, {esc(b["ev"]["name"])}' if b else "–"
            rows.append(f'<tr><th scope="row" class="nm"><a href="rider/{esc(pid)}.html">{esc(p["name"])}</a></th>'
                        f'<td class="num">{len(a)}</td><td class="num">{yr}</td><td class="best">{best}</td></tr>')
        secs.append(f'<section class="letter" id="letter-{l}"><h2>{l}</h2><div class="tbl-wrap"><table class="list">'
                    f'<thead><tr><th scope="col">Naam</th><th scope="col" class="num">Starts</th><th scope="col" class="num">Jaren</th><th scope="col">Beste resultaat</th></tr></thead>'
                    f'<tbody>{"".join(rows)}</tbody></table></div></section>')
    body = f"""<header class="ph"><h1>Riders</h1>
<p class="lede">{len(apps)} riders, gesorteerd op achternaam zonder tussenvoegsel (Van der Veen staat bij de V).</p></header>
<nav class="az" aria-label="Letters">{idx}</nav>
{''.join(secs)}"""
    return page("Alle riders", body, 0, "riders",
                f"Alle {len(apps)} riders in het archief van Nederlandse windsurfwedstrijden, op achternaam, met hun aantal starts, jaren en beste resultaat.")


RIDER_WEINIG = 3   # tot en met zoveel starts krijgt de riderpagina per start de uitslag rond de rider (bereikplan B1.5)


def buren_html(P, pid, x):
    """Voor een riderpagina met weinig starts: de uitslag rond deze rider (twee plaatsen ervoor en erna, en de winnaar) met datum, plaats,
    aantal deelnemers en de reeks. Echte gegevens in plaats van vultekst, en links naar de riders eromheen (bereikplan B1.5)."""
    r, ev = x["r"], x["ev"]
    ents = [e for e in r["entries"] if counted(e)]
    i = next((k for k, e in enumerate(ents) if e.get("person") == pid), None)
    if i is None: return ""
    gap = '<tr class="gap"><td colspan="3">…</td></tr>'
    rows, prev = [], -1
    for k in sorted({0} | set(range(max(0, i - 2), min(len(ents), i + 3)))):
        if k > prev + 1: rows.append(gap)
        e, zelf = ents[k], ' class="zelf"' if k == i else ""
        rows.append(f'<tr{zelf}>{rank_cell(e.get("rank"), e.get("remark"))}'
                    f'<th scope="row" class="nm">{rider_link(P, e.get("person"), None if e.get("person") in P else e.get("name"))}</th><td class="num">{esc(waarde(r, e))}</td></tr>')
        prev = k
    if prev < len(ents) - 1: rows.append(gap)
    w = winner_name(P, r)
    zin = ", ".join(esc(b) for b in (fmt_date(ev["date"], ev.get("date_end")) or str(ev["year"]), ev["location"]) if b) + f". {len(ents)} deelnemers"
    if w: zin += f", {'voorop in de tussenstand' if r.get('provisional') else 'gewonnen door'} {esc(w)}"
    zin += "."
    if ev.get("reeks"): zin += f' Onderdeel van <a href="../reeks/{esc(ev["reeks"])}.html">{esc(ev["series"])}</a>, met alle edities en winnaars.'
    return f"""<section class="block buren">
  <div class="block-h"><h2>{esc(ev['name'])}, {esc(class_label(r))}{' (tussenstand)' if r.get('provisional') else ''}</h2><a href="../uitslag/{esc(r['id'])}.html">Volledige uitslag</a></div>
  <p class="small">{zin}</p>
  <div class="tbl-wrap"><table class="res buren-t"><tbody>{''.join(rows)}</tbody></table></div>
</section>"""


def rider_page(P, pid, a, results, agg=()):
    """Riderpagina: kop met de samenvatting, een fotostrook (5 willekurige, uit te klappen; gevuld door site.js vanaf de fotodienst),
    bij veel starts een overzicht per wedstrijdreeks, en alle starts per jaar met een filter op discipline (keuze van Max, 3 november 2026)."""
    p = P[pid]
    pre = "../"
    starts = len(a); wins = sum(1 for x in a if x["rank"] == 1 and not x["prov"]); pods = sum(1 for x in a if x["rank"] and x["rank"] <= 3 and not x["prov"])
    years = sorted({x["ev"]["year"] for x in a})
    sails = defaultdict(set)
    for x in a:
        if x["sail"]: sails[re.sub(r"\D", "", x["sail"]) or x["sail"]].add((x["sail"], x["ev"]["year"]))
    sail_bits = []
    for k, v in sails.items():
        ys = sorted({y for _, y in v}); s0 = sorted(v)[-1][0]
        sail_bits.append(f'<li>{sail_html(s0, "sail sail-lg")}<span class="yrs">{ys[0]}{"–" + str(ys[-1]) if ys[-1] != ys[0] else ""}</span></li>')
    aliases = [x for x in p.get("aliases", []) if norm(x) != norm(p["name"])]
    disc_of = lambda x: x["r"]["event"].get("discipline") or "overig"
    disc_nl = lambda d: DISCIPLINE_NL.get(d, d).capitalize()
    veel = starts >= RIDER_VEEL
    sail_key = lambda s: re.sub(r"\D", "", s or "") or (s or "")
    hoofd = Counter(sail_key(x["sail"]) for x in a if x["sail"]).most_common(1)
    hoofd_zeil = hoofd[0][0] if hoofd else None      # het zeilnummer uit de kop; per start staat alleen een afwijkend nummer

    # ---- alle starts, per jaar
    allrows = sorted(list(a) + list(agg), key=lambda x: (x["ev"]["sortdate"], x["ev"]["name"], x["agg"], x["rid"]))
    by_year = defaultdict(list)
    for x in reversed(allrows): by_year[x["ev"]["year"]].append(x)
    year_secs = []
    for y in sorted(by_year, reverse=True):
        rows = []
        for x in by_year[y]:
            r = x["r"]
            val = waarde(r, x)
            pl =f'<span class="pl{" p1" if x["rank"] == 1 else ""}">{x["rank"]}</span> <span class="of">van {x["n"]}</span>' if x["rank"] else \
                 f'<span class="pl">{remark_html(x["remark"]) or "–"}</span>'
            sub = [f'<a href="../uitslag/{esc(r["id"])}.html">{esc(class_label(r))}</a>']
            if r["format"].get("season_standings"): sub.append("seizoensklassement")
            if x["agg"]: sub.append("telt niet als extra start")
            if x["prov"]: sub.append("tussenstand")
            if x["division"] and norm(x["division"]) not in norm(class_label(r)): sub.append(esc(x["division"]))   # niet 'Heren · heren'
            if x["sail"] and sail_key(x["sail"]) != hoofd_zeil: sub.append(sail_html(x["sail"]))
            rows.append(f'<tr data-d="{esc(disc_of(x))}"><th scope="row"><a class="ev-l" href="../wedstrijd/{esc(x["ev"]["slug"])}.html">{esc(x["ev"]["name"])}</a>'
                        f'<small class="sub">{" · ".join(sub)}</small></th><td class="plc">{pl}</td><td class="num val">{esc(val)}</td></tr>')
        year_secs.append(f'<section class="year rider-yr"><h3 class="yr">{y}</h3><table class="res rider-t"><tbody>{"".join(rows)}</tbody></table></section>')

    # ---- filter op discipline (alleen bij veel starts in meer disciplines)
    discs = Counter(disc_of(x) for x in a)
    dfilter = ""
    if veel and len(discs) > 1:
        knoppen = [f'<button type="button" data-d="" aria-pressed="true">Alle <span>{starts}</span></button>']
        knoppen += [f'<button type="button" data-d="{esc(d)}" aria-pressed="false">{esc(disc_nl(d))} <span>{n}</span></button>' for d, n in discs.most_common()]
        dfilter = f'<div class="dfilter" role="group" aria-label="Toon alleen een discipline">{"".join(knoppen)}</div>'

    # ---- per wedstrijdreeks (alleen bij veel starts)
    reeksen = ""
    if veel:
        per = defaultdict(list)
        for x in a: per[x["ev"]["series"] or x["ev"]["name"]].append(x)
        if len(per) > 1:
            rr = []
            for s, xs in sorted(per.items(), key=lambda kv: (-len(kv[1]), kv[0])):
                ys = sorted({x["ev"]["year"] for x in xs}); b = best_of(xs)
                yr = f"{ys[0]}–{ys[-1]}" if ys[-1] != ys[0] else str(ys[0])
                best = f'{b["rank"]}e, <a href="../uitslag/{esc(b["rid"])}.html">{esc(b["ev"]["name"])}</a>' if b else "–"
                rk = xs[0]["ev"].get("reeks")
                sn = f'<a href="../reeks/{esc(rk)}.html">{esc(s)}</a>' if rk else esc(s)
                rr.append(f'<tr><th scope="row">{sn}</th><td class="num">{len(xs)}</td><td class="num">{yr}</td><td class="best">{best}</td></tr>')
            reeksen = f"""<section class="block">
  <div class="block-h"><h2>Per wedstrijdreeks</h2></div>
  <div class="tbl-wrap"><table class="list reeks-t">
  <thead><tr><th scope="col">Reeks</th><th scope="col" class="num">Starts</th><th scope="col" class="num">Jaren</th><th scope="col">Beste resultaat</th></tr></thead>
  <tbody>{"".join(rr)}</tbody></table></div>
</section>"""

    # ---- bij weinig starts: de uitslag rond deze rider, met de context van de wedstrijd, en een vraag om foto's (bereikplan B1.5)
    buren = ""
    if starts <= RIDER_WEINIG:
        buren = "".join(buren_html(P, pid, x) for x in reversed(a))
        ev = a[-1]["ev"]
        buren += (f'<p class="small">Heb je een foto van {esc(p["name"])} bij {esc(ev["name"])}? <a href="{FOTO_URL}/upload?wedstrijd={esc(ev["slug"])}" rel="noopener">'
                  f"Voeg hem toe bij de wedstrijd</a>; dan staat hij ook op deze pagina.</p>")

    summary = f'{starts} {"start" if starts == 1 else "starts"} van {years[0]}{" tot en met " + str(years[-1]) if years[-1] != years[0] else ""}'
    if wins: summary += f', {wins}× winnaar'
    if pods: summary += f', {pods}× podium'
    body = f"""{crumbs([("riders.html", "Riders"), (None, p["name"])], 1)}
<header class="ph rider-h">
  <h1>{esc(p['name'])}</h1>
  <p class="lede">{summary}.</p>
  {('<p class="aka">Ook gepubliceerd als ' + ', '.join(esc(x) for x in aliases) + '.</p>') if aliases else ''}
  {('<ul class="sails" aria-label="Zeilnummers">' + ''.join(sail_bits) + '</ul>') if sail_bits else ''}
</header>
<section class="block fotos-rider" data-rider="{esc(pid)}" data-naam="{esc(p['name'])}" hidden>
  <div class="block-h"><h2>Foto's <small class="muted fotos-n"></small></h2><button type="button" class="linkbtn fotos-meer" hidden>Alle foto's tonen</button></div>
  <div class="fotos-grid fotos-strook"></div>
  <div class="fotos-alles" hidden></div>
  <p class="small fotos-uitleg"></p>
</section>
{reeksen}{buren}
<section class="block rider-starts">
  <div class="block-h"><h2>Alle starts</h2><span class="small">nieuwste eerst</span></div>
  {dfilter}
  {''.join(year_secs)}
</section>
<p class="more"><a href="../statistieken.html#{esc(pid)}">Vergelijk {esc(p['name'])} met een andere rider</a></p>
{json_ld({"@context": "https://schema.org", "@type": "Person", "name": p["name"], "url": f"{SITE_URL}rider/{pid}.html",
          **({"alternateName": other_spellings(p)} if other_spellings(p) else {})})}"""
    ys = sorted({x["ev"]["year"] for x in a})
    span = f"{ys[0]}–{ys[-1]}" if ys[0] != ys[-1] else str(ys[0])
    return page(f"{p['name']}: {'windsurfuitslag' if len(a) == 1 else 'windsurfuitslagen'} {span}", body, 1, "riders", rider_desc(p, a))


def chart_svg(series, label):
    """Kolomgrafiek, één reeks: kolommen <= 24px, afgeronde top, haarlijn-raster, waarde op max en laatste kolom."""
    W, H, L, R, T, B = 640, 260, 40, 12, 24, 34
    vmax = max(v for _, v in series)
    step = 25 if vmax <= 150 else 50
    top = ((vmax // step) + 1) * step
    n = len(series)
    band = (W - L - R) / n
    bw = min(24, band * 0.6)
    y = lambda v: T + (H - T - B) * (1 - v / top)
    grid = "".join(f'<line x1="{L}" x2="{W - R}" y1="{y(t):.1f}" y2="{y(t):.1f}" class="g"/><text x="{L - 8}" y="{y(t) + 4:.1f}" class="ax" text-anchor="end">{t}</text>'
                   for t in range(0, top + 1, step))
    hi = {max(range(n), key=lambda i: series[i][1]), n - 1}
    bars = []
    for i, (k, v) in enumerate(series):
        cx = L + band * i + band / 2; x0 = cx - bw / 2; y0 = y(v); yb = y(0); r = min(4, (yb - y0) / 2)
        path = f"M{x0:.1f},{yb:.1f} V{y0 + r:.1f} Q{x0:.1f},{y0:.1f} {x0 + r:.1f},{y0:.1f} H{x0 + bw - r:.1f} Q{x0 + bw:.1f},{y0:.1f} {x0 + bw:.1f},{y0 + r:.1f} V{yb:.1f} Z"
        bars.append(f'<g class="bar" tabindex="0" data-tip="{k}: {v} {label}"><rect x="{cx - band / 2:.1f}" y="{T}" width="{band:.1f}" height="{H - T - B}" class="hit"/>'
                    f'<path d="{path}" class="m"/>'
                    + (f'<text x="{cx:.1f}" y="{y0 - 6:.1f}" text-anchor="middle" class="vl">{v}</text>' if i in hi else "")
                    + f'<text x="{cx:.1f}" y="{H - B + 18}" text-anchor="middle" class="ax">{k}</text></g>')
    return (f'<figure class="chart"><svg viewBox="0 0 {W} {H}" role="img" aria-label="{esc(label)} per jaar">{grid}'
            f'<line x1="{L}" x2="{W - R}" y1="{y(0):.1f}" y2="{y(0):.1f}" class="base"/>{"".join(bars)}</svg>'
            f'<div class="tip" hidden></div></figure>')


def stats_page(P, events, results, apps):
    # riders per jaar
    per_year = defaultdict(set)
    for pid, a in apps.items():
        for x in a: per_year[x["ev"]["year"]].add(pid)
    series = [(y, len(per_year[y])) for y in sorted(per_year)]
    tbl = "".join(f'<tr><th scope="row">{y}</th><td class="num">{v}</td></tr>' for y, v in series)
    # winnaars per jaar
    win_rows = []
    for e in sorted(events.values(), key=lambda e: e["sortdate"], reverse=True):
        for r in e["results"]:
            if telt_niet(r, e): continue               # stop: de eindstand van het jaar telt
            if r.get("provisional"): continue          # een tussenstand heeft geen winnaar
            if n_counted(r) < STAT_MIN: continue       # te weinig deelnemers voor de statistieken
            w = [x for x in r["entries"] if x.get("rank") == 1]
            names = " en ".join(rider_link(P, x.get("person"), x.get("name"), "") for x in w) or "–"
            win_rows.append(f'<tr><td class="num">{e["year"]}</td><td><a href="wedstrijd/{esc(e["slug"])}.html">{esc(e["name"])}</a></td>'
                            f'<td><a href="uitslag/{esc(r["id"])}.html">{esc(class_label(r))}</a></td><td class="nm">{names}</td></tr>')

    starts = top_list(P, apps, len, 10)
    big = tellende(apps)
    wins = top_list(P, big, n_wins, 8)
    pods = top_list(P, big, n_pods, 8)
    body = f"""<header class="ph"><h1>Statistieken</h1>
<p class="lede">Telt alleen wat in het archief staat: {len(results)} uitslagen van {len(events)} wedstrijden, {len(apps)} riders. Oudere en ontbrekende uitslagen komen er nog bij.</p></header>

<section class="block" id="duel">
  <h2>Onderling</h2>
  <p>Kies twee riders en zie in welke uitslagen ze allebei stonden en wie er voor eindigde. Tussenstanden tellen mee en staan er als tussenstand bij. Uitslagen met minder dan {STAT_MIN} deelnemers staan in de lijst, maar tellen niet mee in de stand.</p>
  <div class="duel-form">
    <div><label for="duel-a">Rider 1</label><input id="duel-a" list="duel-list" autocomplete="off" placeholder="Typ een naam"></div>
    <div><label for="duel-b">Rider 2</label><input id="duel-b" list="duel-list" autocomplete="off" placeholder="Typ een naam"></div>
    <datalist id="duel-list"></datalist>
  </div>
  <div id="duel-out" class="duel-out" aria-live="polite"><p class="muted">Nog geen riders gekozen.</p></div>
</section>

<section class="block">
  <h2>Riders per jaar</h2>
  <p class="muted">Aantal verschillende riders met minstens één start in dat jaar.</p>
  {chart_svg(series, "riders")}
  <details class="tbl-view"><summary>Als tabel</summary><table class="list"><thead><tr><th scope="col">Jaar</th><th scope="col" class="num">Riders</th></tr></thead><tbody>{tbl}</tbody></table></details>
</section>

<section class="block tops">
  <div><h2>Meeste starts</h2>{starts}</div>
  <div><h2>Meeste overwinningen</h2>{wins}</div>
  <div><h2>Meeste podiumplaatsen</h2>{pods}</div>
</section>
<p class="muted">Bij starts telt elke uitslag mee. Bij overwinningen en podiumplaatsen tellen alleen uitslagen met minstens {STAT_MIN} deelnemers. Bij een NK, de Windsurfer LT Jaarprijs en de Holland Windsurfing Serie met meer stops in een jaar telt daarbij de einduitslag, niet de losse stops. Is van een NK geen einduitslag bekend, dan tellen de stops.</p>

<section class="block">
  <h2>Winnaars</h2>
  <p class="muted">Winnaar van elke uitslag met minstens {STAT_MIN} deelnemers; kleinere uitslagen staan bij de wedstrijd zelf. Of dat ook de Nederlandse titel was, hangt af van de reglementen van dat jaar (bijvoorbeeld bij meerdere stops).</p>
  <div class="tbl-wrap"><table class="list"><thead><tr><th scope="col" class="num">Jaar</th><th scope="col">Wedstrijd</th><th scope="col">Klasse</th><th scope="col">Winnaar</th></tr></thead>
  <tbody>{''.join(win_rows)}</tbody></table></div>
</section>"""
    return page("Statistieken: meeste starts, overwinningen en podiums", body, 0, "statistieken",
                f"Wie heeft de meeste starts, overwinningen en podiumplaatsen in Nederlandse windsurfwedstrijden? Ranglijsten, winnaars en riders per jaar uit {len(results)} uitslagen.",
                extra_js='\n<script defer src="assets/duel-data.js?v=' + CSS_VERSION + '"></script>')


def search_page():
    body = """<header class="ph"><h1>Zoeken</h1><p class="lede">Zoek op naam, zeilnummer of wedstrijd.</p></header>
<form class="big-search" role="search" data-niet-versturen="1">
  <label class="vh" for="q-big">Zoekterm</label>
  <input id="q-big" type="search" autocomplete="off" placeholder="Bijvoorbeeld NED 61, Kooij of Aalsmeer" spellcheck="false">
</form>
<div id="q-out" class="q-out" aria-live="polite"></div>"""
    return page("Zoeken", body, 0, None)


MAIL = "administratie@windsurfarchief.nl"      # mailbox van het archief (Hostinger); staat op over.html


def mailto(subject, text=None):
    """Link to the mailbox of the archive with a subject. Written as character codes: a small hurdle for programs that collect addresses."""
    code = lambda s: "".join(f"&#{ord(c)};" for c in s)
    return f'<a href="{code("mailto:" + MAIL)}?subject={quote(subject)}">{esc(text) if text else code(MAIL)}</a>'


# Over-pagina, 'Wat we nog zoeken': gevaren volgens een verslag of een andere bron, maar zonder (goede) uitslag (docs/verhalen.md en
# docs/bronnenonderzoek.md). Een jaar valt vanzelf weg zodra er een wedstrijd van die reeks en dat jaar in het archief staat.
GEZOCHT = [("NK Course", [2011, 2013, 2014]), ("NK Wave", [2006, 2007, 2015]), ("NK Freestyle", [2009, 2010, 2012]), ("Holland Windsurfing Serie", [2017, 2018, 2019]),
           ("Grote Prijs van Aalsmeer", [2006, 2011, 2012, 2016, 2018, 2019]), ("The Real Trip", [2005, 2009, 2010, 2012, 2014, 2015, 2016, 2017, 2018]), ("Ronde om Texel", [2004]),
           ("The Mission", [2005, 2008]), ("North Sea Cup", [2010])]

# Over-pagina: naam en adres bij de sites waar de uitslagen vandaan komen (host zonder www). Zonder adres: de site bestaat niet meer of is van iemand anders.
BRONSITES = {"hollandwindsurfing.nl": ("Holland Windsurfing", "https://hollandwindsurfing.nl/"), "watersportverbond.nl": ("Watersportverbond", "https://www.watersportverbond.nl/"),
             "knwv.nl": ("Watersportverbond", "https://www.watersportverbond.nl/"), "windsurferclass.nl": ("Windsurfer LT Nederland", "https://windsurferclass.nl/"),
             "wedstrijdsurfen.nl": ("Nederlandse Vereniging van Wedstrijdsurfers", "https://www.wedstrijdsurfen.nl/"), "scoring.winterwave.nl": ("Winterwave", "https://scoring.winterwave.nl/"),
             "wsca.nl": ("Wind Surf Club Aalsmeer", "https://www.wsca.nl/"), "windsurfing.rdeleeuw.nl": ("Uitslagenlijst van Robert de Leeuw", "https://windsurfing.rdeleeuw.nl/"),
             "surfclubteraar.nl": ("Surfclub Ter Aar", "https://surfclubteraar.nl/"), "windtulip.nl": ("Windtulip", "https://windtulip.nl/"), "manage2sail.com": ("manage2sail", "https://www.manage2sail.com/"),
             "funsporttour.nl": ("Funsporttour", None), "sneekweek.nl": ("Sneekweek", "https://www.sneekweek.nl/"), "kws-sneek.nl": ("Sneekweek", "https://www.sneekweek.nl/")}
BRONNEN_OVER = 10


def jaren_kort(ys):
    """[2012, 2014, 2015, 2016] -> '2012, 2014–2016'."""
    runs = []
    for y in sorted(ys):
        if runs and y == runs[-1][-1] + 1: runs[-1].append(y)
        else: runs.append([y])
    return ", ".join(f"{r[0]}–{r[-1]}" if len(r) > 2 else ", ".join(map(str, r)) for r in runs)


def about_page(events, results, apps):
    per, los, oud = Counter(), 0, 0
    for r in results.values():
        u = r["source"].get("url") or ""
        if "web.archive.org/" in u: oud += 1
        host = re.sub(r"^https?://(?:web\.archive\.org/web/\w+/)?(?:https?://)?(?:www\.)?", "", u).split("/")[0].split(":")[0]
        if host: per[BRONSITES.get(host, (host, None))] += 1
        else: los += 1
    top = per.most_common(BRONNEN_OVER)
    bronnen = "".join(f'<li>{f"""<a href="{esc(u)}" rel="noopener">{esc(n)}</a>""" if u else f"<span>{esc(n)}</span>"}<span class="muted">{k}</span></li>' for (n, u), k in top)
    er_is = {(e["series"], e["year"]) for e in events.values()}
    reeks = {e["series"]: e["reeks"] for e in events.values() if e.get("reeks")}
    gezocht = "".join(f'<li>{f"""<a href="reeks/{esc(reeks[s])}.html">{esc(s)}</a>""" if s in reeks else f"<span>{esc(s)}</span>"}<span class="muted">{jaren_kort(ys)}</span></li>'
                      for s, ys in ((s, [y for y in ys if (s, y) not in er_is]) for s, ys in GEZOCHT) if ys)
    y0 = min(e["year"] for e in events.values())
    body = f"""<header class="ph"><h1>Over dit archief</h1>
<p class="lede">Een archief van Nederlandse windsurfwedstrijden sinds {y0}. Je vindt er uitslagen, heats en finales, foto's en verhalen, en van elke rider alle starts bij elkaar.</p>
{cijfers_html(events, results, apps)}</header>

<section class="block" id="contact"><h2>Contact</h2>
<p class="mail-groot">{mailto("Windsurfarchief")}</p>
<p>Voor vragen, verbeteringen, oude uitslagen en al het andere.</p></section>

<section class="block" id="help-mee"><h2>Help mee</h2>
<div class="help">
<div><h3>Heb je oude uitslagen?</h3><p>Een map op zolder, een programmaboekje, een pdf of een Excel-bestand: alles is welkom. Een duidelijke foto van het papier is genoeg. Zet erbij welke wedstrijd het is en uit welk jaar, als je dat weet.</p><p>{mailto("Uitslag voor het archief", "Mail je uitslag")}</p></div>
<div><h3>Heb je foto's?</h3><p>Die kun je zelf toevoegen. Maak een account, kies de wedstrijd en zet je foto's erbij. Daarna kun je aangeven wie erop staat.</p><p><a href="{FOTO_URL}/upload" rel="noopener">Foto's toevoegen</a></p></div>
<div><h3>Klopt er iets niet?</h3><p>Een verkeerde naam, een rider die er dubbel in staat of een fout in een verhaal: geef het door. Stuur de link van de pagina mee, dan is het snel gevonden.</p><p>{mailto("Fout in het archief", "Geef een fout door")}</p></div>
</div></section>

<div class="twee">
<section class="block" id="gezocht"><h2>Wat we nog zoeken</h2>
<p>Deze wedstrijden zijn gevaren, maar een complete en betrouwbare uitslag ontbreekt nog. Ook alles van vóór 2000 is welkom: uit die tijd staan er pas {sum(e["year"] < 2000 for e in events.values())} wedstrijden in.</p>
<ul class="winners">{gezocht}</ul></section>
<section class="block" id="bronnen"><h2>Waar de uitslagen vandaan komen</h2>
<p>Van sites van clubs, klassen en organisaties, en uit oude bestanden en papieren uitslagen. {oud} uitslagen zijn teruggehaald uit de Wayback Machine, een archief van oude webpagina's. De bron staat bij elke uitslag.</p>
<ul class="winners">{bronnen}</ul>
<p class="small">Het getal is het aantal uitslagen. Verder nog {len(per) - len(top)} andere sites, en {los} uitslagen uit losse bestanden.</p></section>
</div>

<section class="block" id="hoe"><h2>Hoe het werkt</h2>
<div class="help">
<div><h3>Uitslagen</h3><p>Namen, zeilnummers, punten en tijden staan er zoals ze gepubliceerd zijn, ook als er een tikfout in zit. Is er iets aangepast of afgeleid, dan staat dat bij de uitslag.</p></div>
<div><h3>Riders</h3><p>Dezelfde volledige naam geldt als dezelfde persoon. Een andere schrijfwijze met hetzelfde zeilnummer ook. Bij twijfel blijven het twee riders, tot het is nagegaan.</p></div>
<div><h3>Verhalen</h3><p>Bij {len(VERHALEN)} wedstrijden staat een kort verhaal, geschreven op basis van de uitslag en oude verslagen. De bronnen staan eronder.</p></div>
<div><h3>Statistieken</h3><p>Voor overwinningen en podiumplaatsen tellen alleen uitslagen met minstens {STAT_MIN} deelnemers. Kleinere uitslagen tellen wel mee als start.</p></div>
<div><h3>Foto's</h3><p>Die komen van riders en fotografen en staan op <a href="{FOTO_URL}/" rel="noopener">de fotodienst van het archief</a>. Staat er een foto van jou die je liever niet online ziet? Meld het bij de foto.</p></div>
<div><h3>Open gegevens</h3><p>Alle uitslagen zijn vrij te bekijken en te downloaden <a href="{REPO_URL}" rel="noopener">op GitHub</a>. Nieuwe uitslagen kun je volgen <a href="nieuw.xml">via de feed</a>.</p></div>
</div></section>

<section class="block prose" id="privacy"><h2>Privacy</h2>
<p>Van riders nemen we over wat in de uitslagen staat, zoals je naam, je zeilnummer en je resultaat. Geboortedata, adressen, telefoonnummers en mailadressen niet. Heb je een vraag over je gegevens, of wil je iets laten aanpassen? {mailto("Mijn gegevens in het archief", "Stuur een mail")}.</p>
<p>We tellen hoeveel mensen het archief bekijken en welke pagina's, zonder cookies en zonder je te volgen. Er wordt niets op je apparaat bewaard en geen IP-adres opgeslagen. Per bezoek gaan alleen de pagina, de site waar je vandaan kwam en de breedte van je scherm naar de eigen server van het archief. Die gegevens worden met niemand gedeeld.</p></section>

<section class="block prose" id="english" lang="en"><h2>In English</h2>
<p>This is an archive of windsurfing competitions in the Netherlands since {y0}, with results, photos and stories. Did you race here, or do you have old results? You are welcome to write in English: {mailto("Windsurfarchief")}.</p></section>"""
    return page("Over dit archief en contact", body, 0, "over", "Contact met het Windsurfarchief, oude uitslagen en foto's aanleveren, een fout doorgeven, en hoe het archief werkt: bronnen, riders, statistieken en privacy.")


NIEUW_THUIS = 6   # zoveel nieuwste toevoegingen op de startpagina; de feed heeft er NIEUW_FEED
LAATSTE_THUIS = 6   # zoveel laatst gevaren wedstrijden op de startpagina
# Startpagina: deze verhalen staan om de beurt bovenaan (site.js: elke dag een ander), met de kop van de drie volgende eronder.
VERHALEN_THUIS = ["ronde-om-texel-2015", "gpa-2007", "onk-windsurfer-lt-2024", "the-mission-2004", "ronde-om-texel-2019", "nk-course-2010-0501", "dam-x-2024", "nk-funboard-1998",
                  "ronde-om-texel-2018", "slalom-xl-2010-1023", "dutch-youth-regatta-2010", "gpa-2010", "nk-course-2015", "north-sea-cup-2016", "ronde-om-texel-2016"]
# Startpagina: de reeksen in drie groepen; wat niet met NK begint en hier niet staat, komt bij 'Series en cups' (daar de grootste REEKSEN_THUIS).
LANGE_AFSTAND = {"Grote Prijs van Aalsmeer", "Ronde om Texel", "2 Uren van Alphen", "The Real Trip", "Cool Shoe Crossing", "Island Race Almere"}
REEKSEN_THUIS = 8


def nieuwste(events, added, n):
    """De wedstrijden die het laatst in het archief kwamen (eerste commit van hun uitslagen), niet de laatst gevarene: een oude uitslag
    die vorige week boven water kwam, is ook nieuw (bereikplan B1.6)."""
    return sorted(events.values(), key=lambda e: (added[e["slug"]][0], e["sortdate"], e["slug"]), reverse=True)[:n]


def cijfers_html(events, results, apps):
    """The size of the archive in four large figures (home page and about page)."""
    f = [(len(events), "wedstrijden", "wedstrijden.html"), (len(results), "uitslagen", "wedstrijden.html"), (len(apps), "riders", "riders.html"), (len(VERHALEN), "verhalen", "index.html#verhalen")]
    return '<ul class="cijfers thuis">' + "".join(f'<li><a href="{u}"><strong>{n}</strong> <span>{t}</span></a></li>' for n, t, u in f) + "</ul>"


def home_latest(P, events):
    """The events sailed last (not the standings of a year), with the winner of the two largest classes."""
    rows = []
    for e in sorted((e for e in events.values() if e["date"]), key=lambda e: e["sortdate"], reverse=True)[:LAATSTE_THUIS]:
        main = sorted([r for r in e["results"] if not extra_ranking(r)] or e["results"], key=n_counted, reverse=True)
        win = "".join("<div>" + (f'<span class="muted">{esc(class_label(r))}:</span> ' if len(main) > 1 else "") + names_at(P, r, 1, "") + "</div>" for r in main[:2])
        rest = len(main) - 2
        if rest > 0: win += f'<div class="muted">en nog {rest} {"klasse" if rest == 1 else "klassen"}</div>'
        waar = (e["location"] or "").split(" (")[0]
        if any(len(w) > 4 and w in e["name"] for w in re.findall(r"[\w-]+", waar)): waar = ""            # 'Grote Prijs van Aalsmeer': the place is already in the name
        wanneer = fmt_date(e["date"], e.get("date_end"))
        if str(e["year"]) in e["name"]: wanneer = wanneer.rsplit(" ", 1)[0]
        rows.append(f'<tr><th scope="row"><a href="wedstrijd/{esc(e["slug"])}.html">{esc(e["name"])}</a><small>{esc(", ".join(x for x in (wanneer, waar) if x))}</small></th>'
                    f'<td class="wn">{win}</td></tr>')
    return f"""<div class="tbl-wrap"><table class="res stoptab laatst"><thead><tr><th scope="col">Wedstrijd</th><th scope="col">Winnaar</th></tr></thead><tbody>{''.join(rows)}</tbody></table></div>"""


def home_stories(events):
    """The stories of VERHALEN_THUIS: the first one open, three as a headline, the rest hidden until it is their day (site.js)."""
    out = []
    for slug in [s for s in VERHALEN_THUIS if s in VERHALEN and s in events]:
        v, i = VERHALEN[slug], len(out)
        cijfers = "".join(f"<li><strong>{esc(a)}</strong> <span>{esc(b)}</span></li>" for a, b in v.get("cijfers", []))
        tekst = re.sub(r"\[([^\]]+)\]\([^)\s]+\)", r"\1", v["tekst"][0])
        url = f"wedstrijd/{esc(slug)}.html#verhaal"
        out.append(f"""<article{' class="kort"' if i else ''}{' hidden' if i > 3 else ''}><h3><a href="{url}">{esc(v['kop'])}</a></h3><p class="ev-meta">{esc(events[slug]['name'])}</p>
<div class="vol">{f'<ul class="cijfers">{cijfers}</ul>' if cijfers else ''}<p>{esc(tekst)}</p><p class="more"><a href="{url}">Lees verder</a></p></div></article>""")
    return "".join(out)


def home_series(R):
    """The series with a page of their own in three groups, the ones with the most editions first."""
    groups = {"Nederlandse kampioenschappen": [], "Lange afstand": [], "Series en cups": []}
    for x in sorted(R.values(), key=lambda x: (-len(bundel(x["events"])), x["name"])):
        groups["Nederlandse kampioenschappen" if x["name"].startswith("NK ") else "Lange afstand" if x["name"] in LANGE_AFSTAND else "Series en cups"].append(x)

    def item(x):
        ys = [e["year"] for e in x["events"]]
        return f'<li><a href="reeks/{esc(x["slug"])}.html">{esc(x["name"])}</a><span class="muted">{min(ys)}{f"–{max(ys)}" if max(ys) > min(ys) else ""}</span></li>'
    return "".join(f'<div><h3>{g}</h3><ul class="winners">{"".join(item(x) for x in (xs[:REEKSEN_THUIS] if g == "Series en cups" else xs))}</ul></div>' for g, xs in groups.items())


def home_page(P, events, results, apps, added, R):
    years = sorted({e["year"] for e in events.values()})
    jaren = "".join(f'<a href="jaar/{y}.html">{y}</a>' for y in years)
    nieuw = "".join(f'<li><a href="wedstrijd/{esc(e["slug"])}.html">{esc(e["name"])}</a><span class="muted"><time datetime="{added[e["slug"]][0][:10]}">'
                    f'{fmt_date(added[e["slug"]][0][:10])}</time></span></li>' for e in nieuwste(events, added, NIEUW_THUIS))
    body = f"""<section class="hero">
  <h1>Elke heat, elke rider.</h1>
  <p class="lede">Het archief van Nederlandse windsurfwedstrijden sinds {years[0]}, met uitslagen, verhalen en foto's. Zoek jezelf op, of een wedstrijd van vroeger.</p>
  <form class="big-search" role="search" action="zoeken.html" method="get">
    <label class="vh" for="q-home">Zoek rider, zeilnummer of wedstrijd</label>
    <input id="q-home" name="q" type="search" autocomplete="off" placeholder="Naam, zeilnummer of wedstrijd" spellcheck="false">
    <div class="qs-pop" hidden></div>
  </form>
  <nav class="jaar-rij" aria-label="Wedstrijden per jaar">{jaren}</nav>
  {cijfers_html(events, results, apps)}
</section>
<section class="block fotos-nieuw" hidden>
  <div class="block-h"><h2>Nieuwste foto's</h2><a href="fotos.html">Alle foto's</a></div>
  <div class="fotos-grid fotos-strook"></div>
</section>
<div class="twee">
<section class="block">
  <div class="block-h"><h2>Laatste wedstrijden</h2><a href="jaar/{years[-1]}.html">Alles van {years[-1]}</a></div>
  {home_latest(P, events)}
</section>
<section class="block" id="verhalen">
  <h2>Uit het archief</h2>
  <div class="uitgelicht">{home_stories(events)}</div>
</section>
</div>
<section class="block">
  <div class="block-h"><h2>Wedstrijdreeksen</h2><a href="wedstrijden.html#reeksen">Alle reeksen</a></div>
  <div class="groepen">{home_series(R)}</div>
</section>
<div class="twee">
<section class="block">
  <div class="block-h"><h2>Nieuw in het archief</h2><a href="nieuw.xml" title="Atom-feed: nieuwe uitslagen in je feedlezer">Volg via de feed</a></div>
  <ul class="winners">{nieuw}</ul>
</section>
<section class="block">
  <div class="block-h"><h2>Meeste overwinningen</h2><a href="statistieken.html">Alle statistieken</a></div>
  {top_list(P, tellende(apps), n_wins, 6)}
</section>
</div>"""
    site_ld = json_ld({"@context": "https://schema.org", "@type": "WebSite", "name": SITE_SHORT, "alternateName": [SITE_NAME, "windsurfarchief.nl"], "url": SITE_URL,
                       "inLanguage": "nl"})
    return page(SITE_NAME, body + "\n" + site_ld, 0, None, f"Uitslagen van Nederlandse windsurfwedstrijden van {years[0]} tot en met {years[-1]}, met elke heat en elke rider: "
                                                        f"{len(results)} uitslagen en {len(apps)} riders.",
                full_title=f"{SITE_SHORT}: uitslagen van Nederlandse windsurfwedstrijden sinds {years[0]}")


def notfound_page():
    """Foutpagina (404.html): de server toont hem op elk adres dat niet bestaat, op welke diepte ook. Daarom een <base> naar het hoofdadres,
    zodat de gewone relatieve links en assets kloppen. Zoekvak en links naar de overzichten (bereikplan B0.5)."""
    body = """<header class="ph"><h1>Pagina niet gevonden</h1>
<p class="lede">Deze pagina bestaat niet (meer). Zoek een rider, zeilnummer of wedstrijd, of kies een overzicht.</p></header>
<form class="big-search" role="search" action="zoeken.html" method="get">
  <label class="vh" for="q-404">Zoek rider, zeilnummer of wedstrijd</label>
  <input id="q-404" name="q" type="search" autocomplete="off" placeholder="Zoek op naam of zeilnummer" spellcheck="false">
  <div class="qs-pop" hidden></div>
</form>
<p class="more"><a href="wedstrijden.html">Alle wedstrijden</a> · <a href="riders.html">Alle riders</a> · <a href="index.html">Naar de startpagina</a></p>"""
    return page("Pagina niet gevonden", body, 0, None, "Deze pagina bestaat niet.").replace("<head>\n", f'<head>\n<base href="{SITE_URL}">\n', 1)


def fotos_page():
    """Overzicht van de foto's op de site zelf: nieuwste foto's en alle wedstrijden met foto's (gevuld door site.js vanaf de fotodienst).
    Alleen uploaden, inloggen en het bewerken of taggen van een foto gebeuren op de fotodienst."""
    body = f"""<header class="ph"><h1>Foto's</h1>
<p class="lede">Foto's bij de wedstrijden, geplaatst door riders en fotografen. Klik op een foto om hem groot te zien; bij de wedstrijd staan ze allemaal.</p>
<p><a class="btn-link" href="{FOTO_URL}/upload" rel="noopener">Foto's toevoegen</a> <span class="small">Heb jij foto's van een wedstrijd uit het archief? Maak een account bij de fotodienst en zet ze erbij.</span></p>
</header>
<p class="fotos-uit muted" hidden>De fotodienst is op dit moment niet bereikbaar. Probeer het later nog eens.</p>
<section class="block fotos-alle" hidden>
  <div class="block-h"><h2>Nieuwste foto's</h2></div>
  <div class="fotos-grid"></div>
</section>
<section class="block fotos-wedstrijden" hidden>
  <div class="block-h"><h2>Wedstrijden met foto's</h2></div>
  <ul class="evs"></ul>
</section>"""
    return page("Foto's", body, 0, "fotos", "Foto's bij de wedstrijden in het archief.")


def fototest_page():
    """Meetpagina voor fase F0 van het fotoplan: laadt 60 testthumbnails van de fotodienst en toont hoe lang dat duurde.
    Niet gelinkt vanuit het menu. Een ander adres testen: fototest.html?foto=https://..."""
    body = f"""<header class="ph"><h1>Fototest</h1>
<p class="lede">Meet hoe snel de foto's van de NAS laden (fase F0 van het fotoplan). Open deze pagina buiten huis, op 4G, en druk op Start; doe het ook met drie apparaten tegelijk.</p></header>
<form class="form fototest-form" data-niet-versturen="1">
  <label>Adres van de fotodienst <input id="ft-base" value="{FOTO_URL}" spellcheck="false"></label>
  <p><button type="button" id="ft-start">Start</button> <button type="button" id="ft-nocache">Opnieuw, zonder browsercache</button> <button type="button" id="ft-groot">Eén foto groot</button></p>
</form>
<ol id="ft-uit" class="fototest-uit"></ol>
<div id="ft-grid" class="fotos-grid"></div>"""
    js = '\n<script defer src="assets/fototest.js?v=' + CSS_VERSION + '"></script>'   # eigen bestand, geen script in de pagina (zie htaccess, CSP)
    return page("Fototest", body, 0, None, "Meetpagina voor de foto's van de NAS.", extra_js=js)


# ---------------------------------------------------------------- data voor de browser
def write_js_data(out, P, events, results, apps):
    riders, sails_by, youth_by = [], {}, {}
    for pid, a in apps.items():
        p = P.get(pid)
        if not p: continue
        sails = sorted({x["sail"] for x in a if x["sail"]})
        sails_by[pid] = sails
        youth_by[pid] = all(is_youth_class(x["r"]) for x in a)   # alleen in jeugdklassen gevaren
        years = sorted({x["ev"]["year"] for x in a})
        riders.append([pid, p["name"], " ".join(p.get("aliases", [])), " ".join(sails), len(a), f"{years[0]}–{years[-1]}" if years[0] != years[-1] else str(years[0])])
    evs = [[e["slug"], e["name"], e["year"], " ".join([class_label(r) for r in e["results"]] + [REEKS_OOK.get(e["series"], ("", ""))[1]]).strip()] for e in events.values()]
    evs += [[*jaargang(stops[0]), stops[0]["year"], ""] for e, stops in bundel(list(events.values())) if e is None]
    (out / "assets/search-index.js").write_text("window.ARCHIEF=" + json.dumps({"r": riders, "e": evs}, ensure_ascii=False, separators=(",", ":")) + ";", encoding="utf-8")
    duel = {"p": {pid: P[pid]["name"] for pid in apps if pid in P},
            "u": {r["id"]: {"t": f'{events[r["_event"]]["name"]}, {class_label(r)}', "y": events[r["_event"]]["year"], "d": events[r["_event"]]["sortdate"],
                            "n": n_counted(r),
                            "e": {x["person"]: x.get("rank") for x in r["entries"] if x.get("person")},
                            **({"k": 1} if n_counted(r) < STAT_MIN else {}),             # k = te weinig deelnemers: wel in de lijst, niet in de stand
                            **({"v": 1} if r.get("provisional") else {})} for r in results.values() if not extra_ranking(r)}}      # v = tussenstand: telt mee, met een aanduiding
    (out / "assets/duel-data.js").write_text("window.DUEL=" + json.dumps(duel, ensure_ascii=False, separators=(",", ":")) + ";", encoding="utf-8")
    # voor de fotodienst (windsurf-foto): de enige lijst van wedstrijden en riders, zodat people.json het enige ridersregister blijft
    wedstrijden = [{"slug": e["slug"], "name": e["name"], "year": e["year"], "date": e["date"], "date_end": e["date_end"], "location": e["location"],
                    "series": e["series"], "scope": e["scope"], "classes": [class_label(r) for r in e["results"]],
                    "youth_classes": [class_label(r) for r in e["results"] if is_youth_class(r)],
                    "riders": sorted({x["person"] for r in e["results"] for x in r["entries"] if x.get("person") and counted(x)})}
                   for e in sorted(events.values(), key=lambda e: e["sortdate"], reverse=True)]
    (out / "assets/wedstrijden.json").write_text(json.dumps(wedstrijden, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    riders_json = [{"id": r[0], "name": r[1], "aliases": P[r[0]].get("aliases", []), "sails": sails_by[r[0]], "n": r[4], "years": r[5], "youth": youth_by[r[0]]} for r in riders]
    (out / "assets/riders.json").write_text(json.dumps(riders_json, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


def canonical(rel):
    return SITE_URL + ("" if rel == "index.html" else rel)


def seo_head(rel):
    """Wat er per pagina bij komt in de kop: het hoofdadres (canonical en og:url), noindex voor NOINDEX en de Search Console-code op de startpagina."""
    if rel == "404.html": return '<meta name="robots" content="noindex">'
    url = canonical(rel)
    bits = [f'<link rel="canonical" href="{url}">', f'<meta property="og:url" content="{url}">']
    if rel in NOINDEX: bits.append('<meta name="robots" content="noindex">')
    if rel == "index.html" and GOOGLE_VERIFICATIE: bits.append(f'<meta name="google-site-verification" content="{esc(GOOGLE_VERIFICATIE)}">')
    return "\n".join(bits)


def git_dates():
    """Per bestand onder archive/ het tijdstip (ISO 8601) van de laatste en de eerste commit, met één git-aanroep: de laatste geeft lastmod
    in de sitemap, de eerste wanneer een uitslag in het archief kwam (startpagina en feed). Leeg als git of de geschiedenis er niet is;
    dan krijgt de sitemap geen datums. Op GitHub haalt de workflow daarvoor de hele geschiedenis op (fetch-depth: 0)."""
    try:
        log = subprocess.run(["git", "log", "--format=%x00%ct", "--name-only", "--", "archive"], cwd=ROOT, capture_output=True,
                             encoding="utf-8", errors="replace", timeout=120, check=True).stdout
    except Exception:  # noqa: BLE001
        return {}
    last, first, cur = {}, {}, None
    for line in log.splitlines():
        if line.startswith("\x00"):      # in UTC, zodat tijden als tekst te vergelijken zijn
            cur = datetime.datetime.fromtimestamp(int(line[1:]), datetime.timezone.utc).isoformat().replace("+00:00", "Z"); continue
        if line and cur:
            f = line.strip('"')
            last.setdefault(f, cur); first[f] = cur       # nieuwste commit eerst: de eerste keer is de laatste wijziging, de laatste keer de eerste
    return {f: (last[f], first[f]) for f in last}


def event_files(e):
    base = f"archive/{e['scope']}/{e['year']}/{e['slug']}/"
    return [f"{base}uitslagen/{r['id']}.json" for r in e["results"]], f"{base}event.json"


def toegevoegd(events, dates):
    """Per wedstrijd (slug): (eerste, laatste) commit-tijd van zijn uitslagen, de laatste ook van event.json. Zonder git: de wedstrijddatum."""
    out = {}
    for slug, e in events.items():
        res, ej = event_files(e)
        fs = [dates[f] for f in res if f in dates]
        if fs: out[slug] = (min(f[1] for f in fs), max([f[0] for f in fs] + ([dates[ej][0]] if ej in dates else [])))
        else: out[slug] = (e["sortdate"] + "T00:00:00Z",) * 2
    return out


def lastmods(events, results, apps, agg_apps, R, dates):
    """lastmod per pagina: een uitslag = zijn eigen bestand, een wedstrijd = zijn uitslagen en event.json, een rider = de uitslagen waarin hij staat,
    een reeks of een jaar = de wedstrijden erin, de andere overzichtspagina's = de laatste wijziging in het hele archief."""
    g = {f: v[0][:10] for f, v in dates.items()}
    if not g: return {}
    res = {}
    for e in events.values():
        for r, f in zip(e["results"], event_files(e)[0]): res[r["id"]] = g.get(f)
    out = {f"uitslag/{rid}.html": d for rid, d in res.items() if d}
    for slug, e in events.items():
        ds = [res[r["id"]] for r in e["results"] if res.get(r["id"])] + [g.get(event_files(e)[1])]
        if any(ds): out[f"wedstrijd/{slug}.html"] = max(d for d in ds if d)
    for pid, a in apps.items():
        ds = [res.get(x["rid"]) for x in list(a) + list(agg_apps.get(pid, []))]
        if any(ds): out[f"rider/{pid}.html"] = max(d for d in ds if d)
    groups = {f"reeks/{s}.html": x["events"] for s, x in R.items()}
    for e in events.values(): groups.setdefault(f"jaar/{e['year']}.html", []).append(e)
    for rel, es in groups.items():
        ds = [out.get(f"wedstrijd/{e['slug']}.html") for e in es]
        if any(ds): out[rel] = max(d for d in ds if d)
    newest = max(g.values())
    for rel in ("index.html", "wedstrijden.html", "riders.html", "statistieken.html", "over.html", "fotos.html"): out[rel] = newest
    return out


NIEUW_FEED = 50


def write_feed(out, P, events, added):
    """nieuw.xml (Atom): de wedstrijden die het laatst in het archief kwamen, nieuwste eerst (bereikplan B1.6). Voor feedlezers, clubs en de NVW,
    en Google en Bing lezen hem als extra sitemap (staat in robots.txt). De id's zijn tag-URI's, zodat ze bij de verhuizing naar het eigen
    domein niet veranderen."""
    evs = nieuwste(events, added, NIEUW_FEED)
    ent = []
    for e in evs:
        first, last = added[e["slug"]]
        ent.append(f"""<entry>
<title>Uitslag {esc(e['name'])}</title>
<link rel="alternate" type="text/html" href="{SITE_URL}wedstrijd/{esc(e['slug'])}.html"/>
<id>tag:windsurfarchief.nl,2026:wedstrijd/{esc(e['slug'])}</id>
<published>{first}</published>
<updated>{max(first, last)}</updated>
<summary>{esc(event_desc(P, e))}</summary>
</entry>""")
    upd = max(max(added[e["slug"]]) for e in evs)
    (out / "nieuw.xml").write_text(f"""<?xml version="1.0" encoding="utf-8"?>
<feed xmlns="http://www.w3.org/2005/Atom" xml:lang="nl">
<title>Nieuw in het {SITE_SHORT}</title>
<subtitle>Nieuwe uitslagen van Nederlandse windsurfwedstrijden</subtitle>
<link rel="self" type="application/atom+xml" href="{SITE_URL}nieuw.xml"/>
<link rel="alternate" type="text/html" href="{SITE_URL}"/>
<id>tag:windsurfarchief.nl,2026:nieuw</id>
<updated>{upd}</updated>
<author><name>{SITE_SHORT}</name><uri>{SITE_URL}</uri></author>
<icon>{SITE_URL}icon-192.png</icon>
{chr(10).join(ent)}
</feed>
""", encoding="utf-8")


SITEMAP_DELEN = [("riders", "rider/"), ("wedstrijden", "wedstrijd/"), ("uitslagen", "uitslag/"), ("overzicht", "")]


def write_sitemap(out, rels, mods):
    """sitemap.xml is een index met een deelsitemap per soort pagina (riders, wedstrijden, uitslagen, overzicht), zodat Search Console
    per soort laat zien hoeveel pagina's in Google staan (bereikplan B0.4). Geeft het aantal adressen."""
    delen = {naam: [] for naam, _ in SITEMAP_DELEN}
    for rel in rels:
        if rel in NOINDEX: continue
        naam = next(n for n, pre in SITEMAP_DELEN if rel.startswith(pre))
        delen[naam].append(rel)
    head = '<?xml version="1.0" encoding="UTF-8"?>\n'
    idx = []
    for naam, rs in delen.items():
        if not rs: continue
        rows = [f"<url><loc>{esc(canonical(rel))}</loc>" + (f"<lastmod>{mods[rel]}</lastmod>" if mods.get(rel) else "") + "</url>" for rel in rs]
        (out / f"sitemap-{naam}.xml").write_text(head + '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + "\n".join(rows) + "\n</urlset>\n", encoding="utf-8")
        lm = max((mods[rel] for rel in rs if mods.get(rel)), default=None)
        idx.append(f"<sitemap><loc>{esc(SITE_URL)}sitemap-{naam}.xml</loc>" + (f"<lastmod>{lm}</lastmod>" if lm else "") + "</sitemap>")
    (out / "sitemap.xml").write_text(head + '<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + "\n".join(idx) + "\n</sitemapindex>\n", encoding="utf-8")
    return sum(len(rs) for rs in delen.values())


def csp():
    """Content-Security-Policy van de site (17 november 2026). Scripts alleen uit eigen bestanden (assets/), geen scripts in de pagina's
    of in attributen: komt er via een bron of de fotodienst toch html in een pagina, dan voert die niets uit. Foto's en de api komen van
    de fotodienst (FOTO_URL); https: in img-src en connect-src zodat fototest.html ook een ander adres kan meten. Stijlen in de pagina
    (style="...") mogen wel. controleer_csp() stopt het bouwen als een pagina toch een script of on...= in de html heeft."""
    return "; ".join([
        "default-src 'self'",
        "script-src 'self'",
        "style-src 'self' 'unsafe-inline'",
        "img-src 'self' data: https:",
        "connect-src 'self' https:",
        "font-src 'self'",
        "frame-ancestors 'self'",
        "base-uri 'self'",
        "form-action 'self'",
        "object-src 'none'",
    ])


_SCRIPT_RE = re.compile(r"<script\b([^>]*)>(.*?)</script>", re.S | re.I)
_HANDLER_RE = re.compile(r"<[a-z][^>]*\son[a-z]+\s*=", re.I)


def controleer_csp(out):
    """Stopt het bouwen als een pagina iets heeft wat de Content-Security-Policy (csp()) tegenhoudt: een script in de pagina (behalve
    application/ld+json, dat zijn alleen gegevens), een on...= attribuut of een javascript:-link. Anders zou die pagina online stil
    kapotgaan. Oplossing: de code in een bestand in tools/site_assets/ zetten (zie fototest.js) en een data-attribuut gebruiken."""
    fouten = []
    for f in sorted(out.rglob("*.html")):
        s = f.read_text(encoding="utf-8")
        for attrs, inhoud in _SCRIPT_RE.findall(s):
            if "src=" not in attrs and "application/ld+json" not in attrs and inhoud.strip():
                fouten.append(f"{f.relative_to(out).as_posix()}: script in de pagina")
        if _HANDLER_RE.search(s): fouten.append(f"{f.relative_to(out).as_posix()}: on...= attribuut")
        if re.search(r"""(href|src|action)\s*=\s*["']?\s*javascript:""", s, re.I): fouten.append(f"{f.relative_to(out).as_posix()}: javascript:-link")
    if fouten:
        raise SystemExit("Deze pagina's werken niet met de Content-Security-Policy (zie csp() en controleer_csp() in tools/build_site.py):\n  "
                         + "\n  ".join(fouten[:20]) + (f"\n  ... en nog {len(fouten) - 20}" if len(fouten) > 20 else ""))


def beveiligingskoppen():
    """Koppen die de browser vertellen hoe streng hij moet zijn (17 november 2026). HSTS: altijd https, ook als iemand http typt (de CDN
    stuurt http al door, dit onthoudt de browser een jaar). Zonder includeSubDomains en preload: andere subdomeinen blijven vrij."""
    return [
        "<IfModule mod_headers.c>",
        '  Header always set Strict-Transport-Security "max-age=31536000"',
        '  Header always set X-Content-Type-Options "nosniff"',
        '  Header always set Referrer-Policy "strict-origin-when-cross-origin"',
        '  Header always set X-Frame-Options "SAMEORIGIN"',
        '  Header always set Permissions-Policy "camera=(), microphone=(), geolocation=(), payment=()"',
        f'  Header always set Content-Security-Policy "{csp()}"',
        "</IfModule>",
    ]


def htaccess():
    """De .htaccess van de site (bereikplan B0.5). Dezelfde branch staat in de map op ned-61.com en straks ook op windsurfarchief.nl; daarom
    kijkt de doorverwijzing naar de hostnaam: wat niet op de host van SITE_URL binnenkomt (www, of na de verhuizing het oude adres), gaat met
    een 301 naar dezelfde pagina op het hoofdadres. In een map ziet RewriteRule het pad zonder die map, dus 'windsurf-archief/x.html' op
    ned-61.com wordt 'x.html' op het hoofdadres, en de zoekvraag (?q=) gaat vanzelf mee. Http naar https doet de CDN van Hostinger al
    (gemeten 15 november 2026); %{HTTPS} gebruiken we niet, want achter de CDN kan dat een lus geven. versie.txt komt nooit door: daarmee
    controleren tools/check_domein.py en tools/indexnow.py welke versie op elk adres staat."""
    u = urlsplit(SITE_URL)
    return "\n".join([
        "# Gemaakt door tools/build_site.py (docs/bereikplan.md, B0.5). Geldt alleen voor deze map en wat eronder staat.",
        f"ErrorDocument 404 {u.path or '/'}404.html",
        *beveiligingskoppen(),
        "RewriteEngine On",
        r"RewriteRule ^versie\.txt$ - [L]",
        "# Alles wat niet op het hoofdadres binnenkomt: 301 naar dezelfde pagina op het hoofdadres.",
        f"RewriteCond %{{HTTP_HOST}} !^{re.escape(u.hostname)}(:[0-9]+)?$ [NC]",
        f"RewriteRule ^(.*)$ {SITE_URL}$1 [R=301,L]",
        "# Een map zonder pagina: naar het overzicht in plaats van een 403.",
        f"RewriteRule ^rider/?$ {SITE_URL}riders.html [R=301,L]",
        f"RewriteRule ^(wedstrijd|uitslag|reeks|jaar)/?$ {SITE_URL}wedstrijden.html [R=301,L]",
        ""])


def write_server_files(out):
    """robots.txt (alles mag, ook AI-zoekrobots: keuze 6 van het bereikplan) met de sitemap en de feed, .htaccess (zie htaccess()), versie.txt
    en het sleutelbestand van IndexNow. robots.txt en de sleutel gelden pas echt in de hoofdmap van een domein (windsurfarchief.nl); in de
    submap op ned-61.com negeren zoekmachines robots.txt. De hoofdmap van ned-61.com raken deze bestanden nooit."""
    (out / "robots.txt").write_text(f"# Windsurfarchief: alles mag gelezen worden.\nUser-agent: *\nAllow: /\n\nSitemap: {SITE_URL}sitemap.xml\nSitemap: {SITE_URL}nieuw.xml\n", encoding="utf-8")
    (out / ".htaccess").write_text(htaccess(), encoding="utf-8")
    (out / "versie.txt").write_text(CSS_VERSION + "\n", encoding="utf-8")
    (out / f"{INDEXNOW_SLEUTEL}.txt").write_text(INDEXNOW_SLEUTEL, encoding="utf-8")


def asset_version():
    """Korte hash van alles waar de site uit gebouwd wordt (uitslagen, evenementen, people.json, css en js). Staat als ?v=... achter
    elke verwijzing naar assets/: de server laat browsers .js en .css een week bewaren, dus zonder een nieuwe versie bij nieuwe
    data blijven zoeken en de onderlinge vergelijking de oude gegevens tonen."""
    h = hashlib.sha256()
    rel = lambda f: f.relative_to(ROOT).as_posix()     # met / en hoofdlettergevoelig gesorteerd: op Windows en op GitHub dezelfde versie
    files = sorted((ROOT / "archive").glob("*/*/*/uitslagen/*.json"), key=rel) + sorted((ROOT / "archive").glob("*/*/*/event.json"), key=rel)
    for f in files + [ROOT / "data/people.json", ASSETS / "site.css", ASSETS / "site.js", ASSETS / "fototest.js", Path(__file__).resolve()]:
        h.update(rel(f).encode()); h.update(f.read_bytes().replace(b"\r\n", b"\n"))   # ook zonder CRLF
    return h.hexdigest()[:10]


def main():
    global CSS_VERSION, SITE_URL
    CSS_VERSION = asset_version()
    ap = argparse.ArgumentParser(); ap.add_argument("--out", default="site")
    ap.add_argument("--site-url", help="proefbouw met een ander hoofdadres, bijvoorbeeld https://windsurfarchief.nl/ (niet publiceren)")
    a = ap.parse_args()
    if a.site_url: SITE_URL = a.site_url.rstrip("/") + "/"
    out = (ROOT / a.out).resolve()
    if out.exists(): shutil.rmtree(out)
    for d in ("assets", "wedstrijd", "uitslag", "rider", "reeks", "jaar"): (out / d).mkdir(parents=True, exist_ok=True)
    for f in ("site.css", "site.js", "fototest.js"): shutil.copy2(ASSETS / f, out / "assets" / f)
    eigen = urlsplit(SITE_URL).hostname == urlsplit(NIEUW_URL).hostname
    shutil.copy2(ASSETS / ("og-eigen-domein.png" if eigen else "og.png"), out / "assets/og.png")   # deelplaatje met het adres van de site erop
    for f in ("favicon.ico", "favicon.svg", "apple-touch-icon.png", "icon-192.png"): shutil.copy2(ASSETS / f, out / f)   # in de hoofdmap: daar zoekt Google het icoontje
    P, events, results = load()
    apps = build_appearances(P, events, results)
    agg_apps = build_appearances(P, events, results, aggregate=True)
    R = reeksen(events)
    years = sorted({e["year"] for e in events.values()})
    dates = git_dates()
    added = toegevoegd(events, dates)
    rels = []

    def w(rel, s):
        rels.append(rel)
        (out / rel).write_text(s.replace("</head>", seo_head(rel) + "\n</head>", 1), encoding="utf-8")
    w("index.html", home_page(P, events, results, apps, added, R))
    w("wedstrijden.html", events_page(events, R))
    for s, x in R.items(): w(f"reeks/{s}.html", reeks_page(P, x, apps))
    for y in years: w(f"jaar/{y}.html", jaar_page(P, y, [e for e in events.values() if e["year"] == y], apps, years))
    w("riders.html", riders_page(P, apps))
    w("statistieken.html", stats_page(P, events, results, apps))
    w("zoeken.html", search_page())
    w("over.html", about_page(events, results, apps))
    w("fototest.html", fototest_page())
    w("fotos.html", fotos_page())
    w("404.html", notfound_page())
    for ev in events.values():
        w(f"wedstrijd/{ev['slug']}.html", event_page(P, ev, events))
    for e, stops in bundel(sorted(events.values(), key=lambda e: e["sortdate"])):
        if e is None:
            assert jaargang(stops[0])[0] not in events
            w(f"wedstrijd/{jaargang(stops[0])[0]}.html", year_only_page(P, stops, events))
    for r in results.values(): w(f"uitslag/{r['id']}.html", result_page(P, r, events[r['_event']]))
    for pid, a in apps.items():
        if pid in P: w(f"rider/{pid}.html", rider_page(P, pid, a, results, agg_apps.get(pid, [])))
    write_js_data(out, P, events, results, apps)
    n_map = write_sitemap(out, rels, lastmods(events, results, apps, agg_apps, R, dates))
    write_feed(out, P, events, added)
    write_server_files(out)
    controleer_csp(out)
    n = sum(1 for _ in out.rglob("*.html"))
    missing = sorted({x.get("person") for r in results.values() for x in r["entries"] if x.get("person") and x["person"] not in P})
    print(f"site gebouwd in {out.relative_to(ROOT) if out.is_relative_to(ROOT) else out}: {n} pagina's, {len(events)} wedstrijden, {len(results)} uitslagen, "
          f"{len(R)} reeksen, {len(years)} jaren, {len(apps)} riders, sitemap {n_map} adressen, hoofdadres {SITE_URL}"
          + (f"; LET OP: {len(missing)} person-id's ontbreken in people.json: {missing[:5]}" if missing else ""))


if __name__ == "__main__":
    main()
