"""One list of all found results, checked against the archive (same year + largely the same riders = probably already in it).
Writes research_notes/.../nieuwe-uitslagen.md and prints a summary."""
import glob, json, os, re, sys, unicodedata
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fetchdoc import to_text  # noqa: E402
from bs4 import BeautifulSoup
import warnings; warnings.filterwarnings("ignore")

REPO = r"C:\source\windsurf-archief"
N = r"C:\source\research_notes\Ontbrekende Nederlandse windsurfuitslagen 2"
ZEG = REPO + r"\inbox\los\bronnenonderzoek-2026-12-05\commoncrawl\nl_wsvzegerplas"


def norm(s):
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    return " ".join(re.sub(r"[^a-z ]+", " ", re.sub(r"\bvd\b", "van der", s)).split())


def archive():
    res, names = [], {}
    for f in glob.glob(REPO + r"\archive\*\*\*\uitslagen\*.json"):
        d = json.load(open(f, encoding="utf-8"))
        if d.get("subranking_of"): continue
        ids = set()
        for e in d["entries"]:
            k = e.get("person") or norm(e.get("name"))
            ids.add(k)
            if e.get("name") and len(norm(e["name"]).split()) >= 2: names[norm(e["name"])] = k
        res.append((d["event"].get("year"), os.path.basename(os.path.dirname(os.path.dirname(f))), ids))
    pats = [(re.compile(r"\b" + re.escape(n) + r"\b"), k) for n, k in names.items()]
    return res, pats


def text_of(path):
    raw = open(path, "rb").read()
    if raw[:4] == b"%PDF" or raw[:2] == b"PK" or raw[:4] == b"\xd0\xcf\x11\xe0":
        try: return to_text(raw)[2]
        except Exception: return ""
    return BeautifulSoup(raw.decode("latin-1", "ignore"), "html.parser").get_text(" ", strip=True)


def status(year, txt, res, pats):
    t = norm(txt)
    found = {k for p, k in pats if p.search(t)}
    if len(found) < 4 or not year: return "nieuw", len(found)
    best = max(((len(found & ids) / len(found), ev) for y, ev, ids in res if y in (year,)), default=(0, ""))
    if best[0] >= 0.8: return f"waarschijnlijk al in archief ({best[1]})", len(found)
    return "nieuw", len(found)


def rows_of(md, pat):
    return [m for m in (re.match(pat, l) for l in open(md, encoding="utf-8")) if m]


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    res, pats = archive()
    items = []
    for m in rows_of(N + r"\gevonden-wayback.md", r"\| (\d{4}|\?) \| (.+?) \| (\d+) \| .*?\| (.*?) \| \[openen\]\(gevonden/wayback/(.+?)\) · \[Wayback\]\((.+?)\)"):
        y, title, n, rem, f, url = m.groups()
        p = os.path.join(N, "gevonden", "wayback", f)
        items.append([int(y) if y != "?" else None, title.strip(), int(n), "Wayback", p, rem.strip(), url])
    for m in rows_of(N + r"\gevonden-nvw-commoncrawl.md", r"\| (\d{4})-\d\d \| (.+?) \| (\d+) \| \[openen\]\(gevonden/nvw/(.+?)\)"):
        up, title, n, f = m.groups()
        y = re.search(r"20\d\d", title); y = int(y.group(0)) if y else int(up)
        items.append([y, "NVW: " + title.strip(), int(n), "Common Crawl (NVW)", os.path.join(N, "gevonden", "nvw", f), "", ""])
    if os.path.isdir(ZEG):
        for l in open(os.path.join(ZEG, "log.txt"), encoding="utf-8"):
            m = re.search(r"FETCHED \S+ \d+b rows~(\d+).*\| (\S+)", l)
            if m and int(m.group(1)) >= 8:
                name = re.sub(r"[^A-Za-z0-9._-]+", "_", m.group(2))[-140:]
                cand = [x for x in os.listdir(ZEG) if x.startswith(name[:100]) and not x.endswith(".txt")]
                if cand:
                    y = re.search(r"(19|20)\d\d", m.group(2))
                    items.append([int(y.group(0)) if y else None, "WSV Zegerplas: " + m.group(2).split("/", 1)[-1][:90], int(m.group(1)), "Common Crawl", os.path.join(ZEG, cand[0]), "", "https://" + m.group(2)])
    out = defaultdict(list)
    for y, title, n, src, p, rem, url in items:
        if "buitenland" in rem: st, k = "buitenland (internationaal)", 0
        else:
            try: st, k = status(y, text_of(p), res, pats)
            except Exception: st, k = "nieuw", 0
        out[st.split(" (")[0]].append((y or 0, title, n, src, st, p))
    lines = ["# Nieuwe uitslagen: alles op een rij", "",
             "Automatisch naast het archief gelegd: 'waarschijnlijk al in archief' = zelfde jaar en minstens 80% van de herkende riders zit in één uitslag die er al staat. Een controle per uitslag volgt bij het importeren. "
             "Daarnaast de lijsten in gevonden-uitslagen.md (17 nieuw, gecontroleerd) en de handmatige secties in gevonden-nvw-commoncrawl.md (Texel 2014/2015, GPA 2021, Ter Aar, internationale sites, Sneekweek).", ""]
    for key in ("nieuw", "waarschijnlijk al in archief", "buitenland"):
        rows = sorted(out.get(key, []))
        lines += [f"## {key.capitalize()}: {len(rows)}", "", "| Jaar | Uitslag | Plaatsen | Bron | Bestand |", "|---|---|---|---|---|"]
        for y, title, n, src, st, p in rows:
            rel = os.path.relpath(p, N).replace("\\", "/") if p.startswith(N) else p.replace("\\", "/")
            extra = f" ({st.split('(',1)[1]}" if "(" in st and key != "buitenland" else ""
            lines.append(f"| {y or '?'} | {title.replace('|', '/')[:110]}{extra} | {n} | {src} | [openen]({rel}) |")
        lines.append("")
    open(N + r"\nieuwe-uitslagen.md", "w", encoding="utf-8").write("\n".join(lines))
    for k in out: print(k, len(out[k]))


if __name__ == "__main__":
    main()
