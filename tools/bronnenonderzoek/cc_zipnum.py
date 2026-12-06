"""Common Crawl without the (overloaded) index server: binary search in the zipnum index files on
data.commoncrawl.org with HTTP range requests, then fetch the PDFs straight from the WARC files.

  python -I cc_zipnum.py [domain-surt] [years]     default: nl,wedstrijdsurfen)  2013-2024

Per crawl: cluster.idx (sorted; one line per block of 3000 index lines) -> the blocks holding the domain
-> those blocks from cdx-NNNNN.gz -> every capture of the domain. Saves all captures to
nvw/cc/zipnum/<crawl>.txt and downloads every PDF (status 200) to nvw/cc/.
"""
import gzip
import io
import json
import os
import re
import sys
import time
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from fetchdoc import to_text  # noqa: E402

R2 = os.path.dirname(HERE)
OUT = os.path.join(R2, "nvw", "cc")
ZN = os.path.join(OUT, "zipnum")
BASE = "https://data.commoncrawl.org/"
UA = {"User-Agent": "windsurf-archive-research"}
CRAWLS = os.path.join(R2, "nvw", "cc", "crawls.txt")
DOCS = re.compile(r"\.(pdf|xlsx?|docx?|csv|txt)($|\?)", re.I)


def log(msg):
    line = time.strftime("%H:%M:%S ") + msg
    print(line, flush=True)
    open(os.path.join(OUT, "log.txt"), "a", encoding="utf-8").write(line + "\n")


def rng(path, a, b, tries=6):
    wait = 20
    for _ in range(tries):
        try:
            req = urllib.request.Request(BASE + path, headers={**UA, "Range": f"bytes={a}-{b}"})
            with urllib.request.urlopen(req, timeout=120) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code in (403, 404): raise SystemExit(f"not available ({e.code}): {path}")
            log(f"HTTP {e.code} {path} {a}; waiting {wait}s")
            time.sleep(wait); wait = min(wait * 2, 600)
        except Exception as e:
            log(f"{type(e).__name__} {path} {a}; waiting {wait}s")
            time.sleep(wait); wait = min(wait * 2, 600)
    raise SystemExit(f"cannot read {path}")


def size(path):
    req = urllib.request.Request(BASE + path, method="HEAD", headers=UA)
    with urllib.request.urlopen(req, timeout=60) as r:
        return int(r.headers["Content-Length"])


def key_at(path, pos, total):
    """First complete line after byte pos: (key, line-start)."""
    chunk = rng(path, pos, min(pos + 4095, total - 1)).decode("utf-8", "ignore")
    if pos == 0: return chunk.split("\t", 1)[0], 0
    i = chunk.find("\n")
    if i < 0 or i + 1 >= len(chunk): return None, None
    return chunk[i + 1:].split("\t", 1)[0], pos + i + 1


def blocks_for(crawl, target):
    path = f"cc-index/collections/{crawl}/indexes/cluster.idx"
    total = size(path)
    lo, hi = 0, total
    while hi - lo > 65536:
        mid = (lo + hi) // 2
        k, _ = key_at(path, mid, total)
        if k is None or k.split(" ")[0] >= target: hi = mid
        else: lo = mid
    window = rng(path, max(0, lo - 4096), min(total - 1, hi + 65536)).decode("utf-8", "ignore").splitlines()[1:-1]
    rows = [l.split("\t") for l in window if l.count("\t") >= 3]
    out = []
    for i, r in enumerate(rows):
        k = r[0].split(" ")[0]
        nxt = rows[i + 1][0].split(" ")[0] if i + 1 < len(rows) else "~"
        if k.startswith(target) or (k < target <= nxt) or (k < target and nxt.startswith(target)):
            out.append((r[1], int(r[2]), int(r[3])))
    return out


def captures(crawl, target):
    lines = []
    for shard, off, ln in blocks_for(crawl, target):
        data = gzip.GzipFile(fileobj=io.BytesIO(rng(f"cc-index/collections/{crawl}/indexes/{shard}", off, off + ln - 1))).read()
        lines += [l for l in data.decode("utf-8", "ignore").splitlines() if l.startswith(target)]
        time.sleep(0.5)
    return lines


def crawls(years):
    req = urllib.request.Request("https://index.commoncrawl.org/collinfo.json", headers=UA)
    try:
        ids = [c["id"] for c in json.loads(urllib.request.urlopen(req, timeout=60).read())]
    except Exception:
        ids = [l.strip() for l in open(CRAWLS)] if os.path.exists(CRAWLS) else []
    if ids: open(CRAWLS, "w").write(chr(10).join(ids))
    a, b = years
    return sorted(c for c in ids if a <= int(c[8:12]) <= b)


def main():
    """args: SURT-prefix [years a-b] [output dir] [regex for result pages (html)]"""
    global OUT, ZN
    target = sys.argv[1] if len(sys.argv) > 1 else "nl,wedstrijdsurfen)"
    years = tuple(map(int, sys.argv[2].split("-"))) if len(sys.argv) > 2 else (2013, 2024)
    if len(sys.argv) > 3: OUT = sys.argv[3]
    page_re = re.compile(sys.argv[4], re.I) if len(sys.argv) > 4 else re.compile(r"uitslag|result|klassement|ranking|stand|sailwave|einduitslag", re.I)
    only = re.compile(sys.argv[5], re.I) if len(sys.argv) > 5 else None      # optional: only urls matching this
    ZN = os.path.join(OUT, "zipnum")
    os.makedirs(ZN, exist_ok=True)
    want = {}
    for c in crawls(years):
        p = os.path.join(ZN, c + ".txt")
        if not os.path.exists(p):
            try:
                caps = captures(c, target)
            except SystemExit as e:
                log(f"{c}: {e}"); continue
            open(p, "w", encoding="utf-8").write(chr(10).join(caps))
        caps = [l for l in open(p, encoding="utf-8").read().splitlines() if l]
        n = 0
        for l in caps:
            try:
                j = json.loads(l.split(" ", 2)[2])
            except (ValueError, IndexError):
                continue
            u = j.get("url", "")
            if j.get("status") != "200" or (only and not only.search(u)): continue
            if DOCS.search(u) or "pdf" in (j.get("mime") or "") or ("html" in (j.get("mime") or "") and page_re.search(u)):
                n += 1
                want[re.sub(r"^https?://(www\.)?", "", u)] = (c, j)          # newest crawl wins
        log(f"{c}: {len(caps)} captures, {n} wanted")
    log(f"{len(want)} different files/pages wanted")
    for k, (c, j) in sorted(want.items()):
        name = re.sub(r"[^A-Za-z0-9._-]+", "_", k)[-140:]
        if "." not in name[-6:] and "html" in (j.get("mime") or ""): name += ".html"
        path = os.path.join(OUT, name)
        if os.path.exists(path): continue
        off, ln = int(j["offset"]), int(j["length"])
        try:
            rec = gzip.GzipFile(fileobj=io.BytesIO(rng(j["filename"], off, off + ln - 1))).read()
            body = rec.split(bytes([13, 10, 13, 10]), 2)[2]
        except Exception as e:
            log(f"WARC not readable ({e}): {k}"); continue
        open(path, "wb").write(body)
        try:
            kind, pages, text = to_text(body)
        except Exception:
            kind, pages, text = "?", 0, ""
        open(path + ".txt", "w", encoding="utf-8").write(f"commoncrawl {c} {j['url']} {j.get('timestamp')}" + chr(10) * 2 + text)
        rows = sum(1 for x in text.splitlines() if re.match(r"^\s*\d+(st|nd|rd|th|e)?\s*[|\s]\s*\S", x))
        log(f"FETCHED {kind} {len(body)}b rows~{rows}{' TRUNCATED' if j.get('truncated') else ''} | {k}")
        time.sleep(0.5)
    log("finished")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    main()
