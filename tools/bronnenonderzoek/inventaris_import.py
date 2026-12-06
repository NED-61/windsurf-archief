"""Thorough inventory of all found result files, deduplicated and assessed, as input for later importers.

Walks the inbox folder (web, wayback, nvw-*, commoncrawl/*, links), keeps files with a real result table
(>= 5 numbered rows) and windsurf words, extracts per file: title, year, date, classes, places, Entries,
rider fingerprint; clusters duplicates (same year + >= 80% of the same riders + similar size); compares
with the archive; assigns a verdict. Writes importlijst.md + importlijst.tsv in research_notes.
"""
import collections, glob, json, os, re, sys, unicodedata
import warnings; warnings.filterwarnings("ignore")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fetchdoc import to_text  # noqa: E402

REPO = r"C:\source\windsurf-archief"
INBOX = REPO + r"\inbox\los\bronnenonderzoek-2026-12-05"
DL = r"C:\Users\maxba\AppData\Local\Temp\claude\s\073238910021\scratchpad\ronde2\dl"
N = r"C:\source\research_notes\Ontbrekende Nederlandse windsurfuitslagen 2"
RANK = re.compile(r"^\s*(\d{1,3})(?:st|nd|rd|th|e|\.)?\s*(?:\||\s)\s*(.*)$")
WIND = re.compile(r"windsurf|surfer|plank|formula|raceboard|division ?ii|techno|mistral|rs:?x|iqfoil|windsurfer|funboard|slalom|kona|lechner|\bm2\b|m²|freestyle|wave|speed|wsv|surfclub", re.I)
SAIL = re.compile(r"\b(29er|cadet|rs feva|splash|optimist|laser|ilca|valk|regenboog|draak|420|470|finn|nacra|tornado|hobie|prindle|f18|dart|sharpie|pampus|vrijheid|schakel|centaur|kielboot|ims)\b", re.I)
TUSSEN = re.compile(r"tussenstand|tussenuitslag|stand na|after \d+|na \d+ (races|manches|wedstrijden)|provisional|voorlopig|results after", re.I)
ABROAD = re.compile(r"hong kong|asian|miami|orange bowl|balaton|hungary|riga|baltic|sicily|sopot|cork|canada|bayerische|españa|espana|lacanau|czech|estonia|lithuania|poland|australian|new zealand|silvaplana|portugal|lagos|sylt|torbole|fuerteventura|brazil|france|wimereux|oostende|ostende|herne bay|belgium|belgian|bel\.pdf|fra\.pdf|gbr\.pdf|-bel|-fra|-gbr|uk-north", re.I)
NLWORD = re.compile(r"\.nl/|\bned\b|dutch|holland|nederland|almere|brouwersdam|grevelingen|workum|medemblik|scheveningen|zandvoort|texel|aalsmeer|stavoren|lelystad|hargen|alphen|zegerplas|ter aar|delft|reeuwijk|leidschendam|dordrecht|gooimeer|knwv|nvw|kinselmeer|heeg|giesbeek|paterswolde|sneek|oostvoorne|makkum|wijk aan zee", re.I)
MONTHS = "januari februari maart april mei juni juli augustus september oktober november december january february march april may june july august september october november december".split()


def norm(s):
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    return " ".join(re.sub(r"[^a-z ]+", " ", re.sub(r"\bvd\b", "van der", s)).split())


def origin(path):
    t = path + ".txt"
    if not os.path.exists(t) and os.path.basename(path).startswith("_dl_"):
        t = os.path.join(DL, os.path.basename(path)[4:] + ".txt")
    if not os.path.exists(t): return "", ""
    first = open(t, encoding="utf-8", errors="ignore").readline().strip()
    m = re.search(r"https?://web\.archive\.org/web/(\d+)/(\S+)", first)
    if m: return m.group(2), m.group(1)[:8]
    m = re.search(r"commoncrawl (\S+) (\S+) (\d+|None)", first)
    if m: return m.group(2), (m.group(3) or "")[:8]
    return (first if first.startswith("http") else ""), ""


def files():
    for dp, dn, fn in os.walk(INBOX):
        if "zipnum" in dp: continue
        for f in fn:
            if f.endswith((".txt", ".tsv", ".md", ".log", ".zip", ".gz", ".json")) or f.startswith("_") and not f.startswith("_dl_"): continue
            if re.search(r"\.(jpg|jpeg|png|gif|css|js|ico|svg|wmv|mp4)$", f, re.I): continue
            yield os.path.join(dp, f)


def meta(path):
    raw = open(path, "rb").read()
    try:
        kind, pages, text = to_text(raw)
    except Exception:
        return None
    lines = [l for l in text.splitlines() if l.strip()]
    tables, cur = [], []
    for l in lines:
        m = RANK.match(l)
        if not m: continue
        n = int(m.group(1))
        if cur and n == 1 and cur[-1][0] > 1: tables.append(cur); cur = []
        cur.append((n, m.group(2)))
    if cur: tables.append(cur)
    tables = [t for t in tables if len(t) >= 3]
    places = sum(len(t) for t in tables)
    if places < 5 or not WIND.search(text[:50000] + path): return None
    title = ""
    if kind in ("html", "mht"):
        from bs4 import BeautifulSoup
        s = BeautifulSoup(raw.decode("latin-1", "ignore"), "html.parser")
        hs = [h.get_text(" ", strip=True) for h in s.find_all(["title", "h1", "h2", "h3"])][:4]
        title = " / ".join(dict.fromkeys(h for h in hs if h))
    if not title: title = " / ".join(lines[:2])
    title = re.sub(r"\s+", " ", title.replace("Sailwave results for ", ""))[:150]
    url, ts = origin(path)
    blob = title + " " + url + " " + text[:3000]
    years = [int(y) for y in re.findall(r"\b(19[89]\d|20[0-2]\d)\b", title + " " + url)] or [int(y) for y in re.findall(r"\b(19[89]\d|20[0-2]\d)\b", text[:3000])]
    year = collections.Counter(years).most_common(1)[0][0] if years else (int(ts[:4]) if ts else None)
    d = re.search(r"\b(\d{1,2})[-/ ](\d{1,2}|" + "|".join(MONTHS) + r")[-/ ,]+(19[89]\d|20[0-2]\d)\b", blob, re.I)
    date = d.group(0) if d else ""
    caps = re.findall(r"(?:Fleet|Klasse|Class|Divisie|Division)\s*=?\s*:?\s*([A-Za-z0-9 .+/()-]{2,30})", text[:20000])
    ent = [int(x) for x in re.findall(r"Entries:\s*(\d+)", text)]
    names = set()
    for t in tables:
        for n, rest in t:
            w = [x for x in norm(rest).split() if len(x) > 1][:3]
            if len(w) >= 2: names.add(" ".join(w))
    complete = all(t[0][0] == 1 and all(b[0] >= a[0] and b[0] <= len(t) + 1 for a, b in zip(t, t[1:])) for t in tables)
    if ent and not any(abs(e - len(t)) <= 1 for e in ent for t in tables) and abs(sum(ent) - places) > max(1, 0.1 * sum(ent)): complete = False
    return {"path": path, "kind": kind, "title": title, "url": url, "ts": ts, "year": year, "date": date,
            "classes": ", ".join(dict.fromkeys(c.strip() for c in caps))[:80], "places": places, "tables": len(tables),
            "entries": sum(ent) if ent else None, "names": names, "complete": complete,
            "tussen": bool(TUSSEN.search(title + " " + text[:600])), "sail": bool(SAIL.search(title)) and not WIND.search(title),
            "abroad": bool(ABROAD.search(title + " " + url)) and not NLWORD.search(title), "nl": bool(NLWORD.search(blob))}


def archive():
    res, pats = [], {}
    for f in glob.glob(REPO + r"\archive\*\*\*\uitslagen\*.json"):
        d = json.load(open(f, encoding="utf-8"))
        if d.get("subranking_of"): continue
        ids = set()
        for e in d["entries"]:
            if e.get("name") and len(norm(e["name"]).split()) >= 2:
                ids.add(" ".join(norm(e["name"]).split()[:3]))
        res.append((d["event"].get("year"), os.path.basename(os.path.dirname(os.path.dirname(f))), d["id"], ids))
    return res


def overlap(a, b):
    if not a or not b: return 0
    return len(a & b) / min(len(a), len(b))


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    items = []
    for p in files():
        try:
            m = meta(p)
        except Exception:
            m = None
        if m: items.append(m)
    print(len(items), "result files", flush=True)
    # duplicates: union-find on same year (+-1) and >= 80% the same riders and similar size
    parent = list(range(len(items)))
    def find(i):
        while parent[i] != i: parent[i] = parent[parent[i]]; i = parent[i]
        return i
    for i, a in enumerate(items):
        for j in range(i + 1, len(items)):
            b = items[j]
            if a["year"] and b["year"] and abs(a["year"] - b["year"]) > 1: continue
            if overlap(a["names"], b["names"]) >= 0.8 and min(len(a["names"]), len(b["names"])) >= 4 \
               and abs(len(a["names"]) - len(b["names"])) <= max(3, 0.25 * max(len(a["names"]), len(b["names"]))):
                parent[find(i)] = find(j)
    groups = collections.defaultdict(list)
    for i, it in enumerate(items): groups[find(i)].append(it)
    arch = archive()
    rows = []
    for g in groups.values():
        g.sort(key=lambda x: (x["tussen"], not x["complete"], -x["places"], x["kind"] != "html", -(int(x["ts"] or 0))))
        best = g[0]
        ov = max(((overlap(best["names"], ids), ev, rid) for y, ev, rid, ids in arch if y and best["year"] and abs(y - best["year"]) <= 0), default=(0, "", ""))
        if best["abroad"]: verdict = "buitenland"
        elif best["sail"]: verdict = "geen windsurf"
        elif ov[0] >= 0.8: verdict = f"al in archief ({ov[1]})"
        elif not best["complete"]: verdict = "niet volledig"
        elif best["tussen"]: verdict = "alleen tussenstand"
        else: verdict = "importeren"
        rows.append((best, g, verdict, ov))
    rows.sort(key=lambda r: (r[0]["year"] or 0, r[0]["title"]))
    rel = lambda p: os.path.relpath(p, REPO).replace("\\", "/")
    with open(os.path.join(N, "importlijst.tsv"), "w", encoding="utf-8") as t:
        t.write("jaar\toordeel\ttitel\tdatum\tklassen\tplaatsen\tentries\tbeste_bestand\tbron_url\tdubbel_aantal\tdubbele_bestanden\tarchief_overlap\n")
        for best, g, v, ov in rows:
            t.write("\t".join(str(x) for x in (best["year"], v, best["title"], best["date"], best["classes"], best["places"], best["entries"] or "",
                    rel(best["path"]), best["url"], len(g) - 1, " ; ".join(rel(x["path"]) for x in g[1:]), f"{ov[0]:.2f} {ov[2]}")) + "\n")
    cnt = collections.Counter(v.split(" (")[0] for _, _, v, _ in rows)
    md = ["# Importlijst: alle gevonden uitslagen, ontdubbeld en beoordeeld", "",
          f"{len(items)} uitslagbestanden (met een echte uitslagtabel en windsurfwoorden) uit de hele inbox, samengevoegd tot {len(rows)} verschillende uitslagen. "
          "Dubbel = zelfde jaar, minstens 80% dezelfde riders en vergelijkbare grootte; per groep is de beste versie gekozen (eindstand boven tussenstand, volledig, meeste regels, html, nieuwste). "
          "Vergeleken met het archief op riders in hetzelfde jaar. Machineleesbaar: importlijst.tsv.", "",
          "Oordelen: " + ", ".join(f"{k} {n}" for k, n in cnt.most_common()), ""]
    for key in ("importeren", "alleen tussenstand", "niet volledig", "al in archief", "buitenland", "geen windsurf"):
        sel = [r for r in rows if r[2].startswith(key)]
        md += [f"## {key.capitalize()}: {len(sel)}", "", "| Jaar | Uitslag | Datum | Plaatsen | Dubbel | Bestand |", "|---|---|---|---|---|---|"]
        for best, g, v, ov in sel:
            extra = f" ({v.split('(',1)[1]}" if "(" in v else ""
            md.append(f"| {best['year'] or '?'} | {best['title'].replace('|','/')[:100]}{extra} | {best['date']} | {best['places']}{' / E' + str(best['entries']) if best['entries'] else ''} | {len(g)-1} | [{os.path.basename(best['path'])[:40]}]({rel(best['path'])}) |")
        md.append("")
    open(os.path.join(N, "importlijst.md"), "w", encoding="utf-8").write("\n".join(md) + "\n")
    print(cnt)


if __name__ == "__main__":
    main()
