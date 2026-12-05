"""Find every link to a file (pdf, doc, xls, results page) in the archived NVW pages, and fetch each one
from the Wayback Machine as the original file ('id_'), if the archive has it.

  python -I nvw_links.py list    only list the links (no internet)
  python -I nvw_links.py fetch   look each link up (cdx) and download it, one request per 10 s

Output: ronde2/nvw/links/ + nvw_links.tsv (link, status, file)."""
import os
import re
import sys
import time
import urllib.parse
import urllib.request

from bs4 import BeautifulSoup

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from fetchdoc import to_text  # noqa: E402

R2 = os.path.dirname(HERE)
SRC = [os.path.join(R2, "wayback", "files"), os.path.join(R2, "wayback", "agent_files"), os.path.join(R2, "nvw", "links")]
OUT = os.path.join(R2, "nvw", "links")
TSV = os.path.join(R2, "nvw", "nvw_links.tsv")
DOC = re.compile(r"\.(pdf|docx?|xlsx?|htm|html|txt|csv)(\?|$)|download|uitslag|result|klassement|stand", re.I)
UA = {"User-Agent": "Mozilla/5.0 (archive research, one request at a time)"}


def page_url(path):
    t = path + ".txt"
    if os.path.exists(t):
        first = open(t, encoding="utf-8").readline().strip()
        m = re.match(r"https?://web\.archive\.org/web/\d+/(.+)$", first)
        if m: return m.group(1)
    return None


def links():
    out = {}
    for d in SRC:
        if not os.path.isdir(d): continue
        for f in os.listdir(d):
            if f.endswith(".txt") or ("wedstrijdsurfen" not in f and "links" not in d): continue
            p = os.path.join(d, f)
            raw = open(p, "rb").read()
            if raw[:4] == b"%PDF": continue
            base = page_url(p) or ""
            s = BeautifulSoup(raw.decode("latin-1", "ignore"), "html.parser")
            for a in s.find_all("a", href=True):
                h = a["href"].strip()
                h = re.sub(r"^https?://web\.archive\.org/web/\d+(id_|im_)?/", "", h)
                if h.startswith(("mailto:", "javascript:", "#")): continue
                u = urllib.parse.urljoin(base, h)
                if not DOC.search(u) or "wedstrijdsurfen" not in u and not re.search(r"\.(pdf|docx?|xlsx?)", u, re.I): continue
                if re.search(r"index\.php\?", u) and not re.search(r"download|file|bestand", u, re.I): continue
                key = re.sub(r"^https?://(www\.)?", "", u).replace(":80/", "/")
                out.setdefault(key, (u, a.get_text(" ", strip=True)[:80], f[:14]))
    return out


def get(url):
    wait = 60
    for _ in range(6):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120) as r:
                data = r.read(60 * 1024 * 1024)
            if b"Temporarily Offline" in data[:3000]: raise IOError("offline")
            return data
        except urllib.error.HTTPError as e:
            if e.code in (404, 403, 410): return None
        except Exception:
            pass
        time.sleep(wait); wait = min(wait * 2, 900)
    return None


def fetch(ls):
    os.makedirs(OUT, exist_ok=True)
    done = {l.split("\t")[0] for l in open(TSV, encoding="utf-8")} if os.path.exists(TSV) else set()
    have = {re.sub(r"^\d+_", "", f) for f in os.listdir(os.path.join(R2, "nvw")) if f.endswith(".pdf")}
    for key, (u, text, src) in sorted(ls.items()):
        if key in done: continue
        fname = re.sub(r"[^A-Za-z0-9._-]+", "_", u.rsplit("/", 1)[-1])[-100:]
        if fname in have:
            status, f = "al opgehaald (pdf-lijst)", fname
        else:
            q = "https://web.archive.org/cdx/search/cdx?url=" + urllib.parse.quote(u, safe=":/?=&%") + "&fl=timestamp,statuscode,mimetype&limit=20"
            raw = get(q)
            time.sleep(10)
            if raw is None:
                print(f"CDX mislukt (archief weigert) | {key[:90]}", flush=True); continue      # niet vastleggen: volgende keer opnieuw
            rows = [r.split() for r in raw.decode("utf-8", "ignore").splitlines() if r[:1].isdigit()]
            ok = [r for r in rows if len(r) > 1 and r[1] == "200"] or [r for r in rows if len(r) > 1 and r[1].startswith("3")]
            if not ok:
                status, f = ("NIET BEWAARD" if not rows else "alleen fout-versies: " + ",".join(sorted({r[1] for r in rows if len(r) > 1}))), ""
            else:
                ts = ok[-1][0]
                data = get(f"https://web.archive.org/web/{ts}id_/{u}")
                time.sleep(10)
                if not data:
                    status, f = "ophalen mislukt", ""
                else:
                    f = ts + "_" + fname
                    open(os.path.join(OUT, f), "wb").write(data)
                    try:
                        kind, pages, txt = to_text(data)
                    except Exception:
                        kind, pages, txt = "?", 0, ""
                    open(os.path.join(OUT, f + ".txt"), "w", encoding="utf-8").write(f"https://web.archive.org/web/{ts}/{u}\n\n{txt}")
                    status = f"opgehaald ({kind}, {len(data)} bytes)"
        with open(TSV, "a", encoding="utf-8") as t:
            t.write(f"{key}\t{status}\t{f}\t{text}\n")
        print(f"{status:28} | {key[:90]} | {text[:40]}", flush=True)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ls = links()
    if sys.argv[1:] == ["list"]:
        print(len(ls), "links")
        for k, (u, t, s) in sorted(ls.items()): print(s, "|", k[:110], "|", t[:50])
    else:
        fetch(ls)
