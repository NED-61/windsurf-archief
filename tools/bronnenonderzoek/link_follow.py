"""Follow every link to a result file in all saved pages (inbox) and fetch it from the Wayback Machine
as the original ('id_'), if the archive has it. One request per 15 s; skips what we already have.

  python -I link_follow.py INBOXDIR
Output: INBOXDIR/links/<timestamp>_<name> + .txt, and INBOXDIR/links/_links.tsv (url, status, file, link text, found on).
"""
import os
import warnings
import re
import sys
import time
import urllib.parse
import urllib.request

from bs4 import BeautifulSoup
warnings.filterwarnings("ignore")

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from fetchdoc import to_text  # noqa: E402

UA = {"User-Agent": "Mozilla/5.0 (archive research, one request at a time)"}
FILE = re.compile(r"\.(pdf|xlsx?|docx?|csv)(\?|$)", re.I)
PAGE = re.compile(r"uitslag|result|klassement|ranking|stand(en)?[^a-z]|einduitslag|sailwave", re.I)
SKIP = re.compile(r"sailing\.org|facebook|twitter|google|youtube|instagram|wikipedia|pwaworldtour|manage2sail|"
                  r"windfinder|addtoany|linkedin|whatsapp|pinterest|sbeconsulting|archive\.org/(?!web)|mailto:|javascript:|\.(jpg|jpeg|png|gif|zip|wmv|mp4)(\?|$)", re.I)


def norm(u):
    return re.sub(r"^https?://(www\.)?", "", u).replace(":80/", "/").split("#")[0]


def source_url(path):
    t = path + ".txt"
    if not os.path.exists(t): return ""
    first = open(t, encoding="utf-8", errors="ignore").readline().strip()
    m = re.search(r"https?://web\.archive\.org/web/\d+/(\S+)", first) or re.search(r"commoncrawl \S+ (\S+)", first)
    return m.group(1) if m else ""


def have(inbox):
    got = set()
    for dp, _, fn in os.walk(inbox):
        for f in fn:
            if f.endswith(".txt"):
                u = source_url(os.path.join(dp, f[:-4]))
                if u: got.add(norm(u))
            if f.endswith(".tsv"):
                for l in open(os.path.join(dp, f), encoding="utf-8", errors="ignore"):
                    p = l.split("\t")
                    if len(p) > 1 and not p[0][:1].isdigit(): got.add(norm(p[0]))
                    if len(p) > 1 and p[0][:1].isdigit(): got.add(norm(p[1]))
    return got


def links(inbox):
    out = {}
    for dp, _, fn in os.walk(inbox):
        if os.sep + "links" in dp: pass
        for f in fn:
            if f.endswith((".txt", ".pdf", ".tsv", ".md")) or "zipnum" in dp: continue
            p = os.path.join(dp, f)
            raw = open(p, "rb").read()
            if raw[:4] == b"%PDF" or b"<a" not in raw[:300000].lower(): continue
            base = source_url(p)
            s = BeautifulSoup(raw.decode("latin-1", "ignore"), "html.parser")
            for a in s.find_all("a", href=True):
                h = re.sub(r"^https?://web\.archive\.org/web/\d+(id_|im_)?/", "", a["href"].strip())
                if SKIP.search(h): continue
                u = urllib.parse.urljoin(base, h) if base else h
                if not u.startswith("http"): continue
                if re.search(r"sneekweek|kws-sneek|opendutchsailing|regatta", u, re.I) and not re.search(r"windsurf|surf|rs-?x|mistral|techno|raceboard|iqfoil|windfoil|board", u, re.I): continue
                t = a.get_text(" ", strip=True)
                if FILE.search(u) or PAGE.search(u) or (PAGE.search(t) and re.search(r"\.(nl|be)/", u)):
                    out.setdefault(norm(u), (u, t[:80], f[:60]))
    return out


def get(url):
    wait = 60
    for _ in range(5):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120) as r:
                data = r.read(60 * 1024 * 1024)
            if b"Temporarily Offline" in data[:3000]: raise IOError("offline")
            return data
        except urllib.error.HTTPError as e:
            if e.code in (404, 403, 410): return b""
        except Exception:
            pass
        time.sleep(wait); wait = min(wait * 2, 900)
    return None


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    inbox = sys.argv[1]
    out = os.path.join(inbox, "links")
    os.makedirs(out, exist_ok=True)
    tsv = os.path.join(out, "_links.tsv")
    done = {l.split("\t")[0] for l in open(tsv, encoding="utf-8")} if os.path.exists(tsv) else set()
    got = have(inbox)
    ls = {k: v for k, v in links(inbox).items() if k not in got and k not in done}
    print(f"{len(ls)} links to look up", flush=True)
    for k, (u, text, src) in sorted(ls.items()):
        q = "https://web.archive.org/cdx/search/cdx?url=" + urllib.parse.quote(u, safe=":/?=&%") + "&fl=timestamp,statuscode&limit=30"
        raw = get(q)
        time.sleep(15)
        if raw is None:
            print(f"CDX failed | {k}", flush=True); continue          # not recorded: next run tries again
        rows = [r.split() for r in raw.decode("utf-8", "ignore").splitlines() if r[:1].isdigit()]
        ok = [r for r in rows if len(r) > 1 and r[1] == "200"]
        if not ok:
            status, f = ("not archived" if not rows else "only " + ",".join(sorted({r[1] for r in rows if len(r) > 1}))), ""
        else:
            ts = ok[-1][0]
            data = get(f"https://web.archive.org/web/{ts}id_/{u}")
            time.sleep(15)
            if not data:
                status, f = "fetch failed", ""
            else:
                f = ts + "_" + re.sub(r"[^A-Za-z0-9._-]+", "_", k)[-120:]
                open(os.path.join(out, f), "wb").write(data)
                try:
                    kind, pages, txt = to_text(data)
                except Exception:
                    kind, pages, txt = "?", 0, ""
                open(os.path.join(out, f + ".txt"), "w", encoding="utf-8").write(f"https://web.archive.org/web/{ts}/{u}" + chr(10) * 2 + txt)
                rows_n = sum(1 for x in txt.splitlines() if re.match(r"^\s*\d+(st|nd|rd|th|e)?\s*[|\s]\s*\S", x))
                status = f"fetched ({kind}, {rows_n} rows)"
        with open(tsv, "a", encoding="utf-8") as t:
            t.write(f"{k}\t{status}\t{f}\t{text}\t{src}\n")
        print(f"{status:28} | {k[:100]}", flush=True)


if __name__ == "__main__":
    main()
