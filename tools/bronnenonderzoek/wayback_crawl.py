"""Polite Wayback crawler for round 2 of the results research.

Usage: venv/Scripts/python -I wayback_crawl.py [hours]

- Reads saved CDX lists (scratchpad/cdx_*.txt) and runs extra CDX queries.
- Fetches each result snapshot raw (id_), one request at a time, with a pause.
- When the Internet Archive is offline or refuses: waits longer and longer,
  then continues. Resumable: files already fetched are skipped.
- Output: ronde2/wayback/files/<name> + <name>.txt, index.tsv, log.txt
"""
import glob
import os
import re
import sys
import time
import urllib.parse
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fetchdoc import to_text  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
R2 = os.path.dirname(HERE)
SCR = os.path.dirname(R2)
OUT = os.path.join(R2, "wayback")
FILES = os.path.join(OUT, "files")
PAUSE = 7
UA = {"User-Agent": "Mozilla/5.0 (archive research, one request at a time)"}
RESULTISH = re.compile(r"uitslag|result|klassement|ranking|stand|einduitslag|uploads/results|page=115|r_klasse|/filez/", re.I)
SKIP = re.compile(r"/feed/|search\.php|\.(jpg|jpeg|png|gif|css|js|ico|svg)(\?|$)|well-known|wp-json|xmlrpc", re.I)

EXTRA_CDX = [
    "formulawindsurfing.org/filez/*",
    "formulawindsurfing.org/index.php*",
    "funsporttour.nl/*",
    "windsurfing.nl/*",
    "therealtrip.nl/*",
    "slalomxl.com/*",
    "northseacup.eu/*",
    "dfws.nl/*",
    "eilandrace.nl/*",
    "ijsselmeerrace.nl/*",
    "techno293.nl/*",
    "techno293.org/*",
    "dutchyouthregatta.org/*",
    "wedstrijdsurfen.nl/*",
    "nvw.nl/*",
    "windsurfwedstrijden.nl/*",
    "funboardtour.nl/*",
    "rotserver.mondriaanict.nl/*",
]


DUTCH = re.compile(r"ned|dutch|holl|lowland|(?<![a-z])o?nk(?![a-z])|almere|grevel|neth|nvw|north.?sea|texel|"
                   r"scheven|brouwers|workum|hargen|monnick|nederland|funsport", re.I)
ORDER = ["funsporttour", "hollandwindsurfing", "formulawindsurfing", "wedstrijdsurfen", "roundtexel", "rotserver", "windsurfing.nl",
         "therealtrip", "dutchyouthregatta"]


def priority(job):
    for i, key in enumerate(ORDER):
        if key in job[1]:
            return i
    return len(ORDER)


def log(msg):
    line = time.strftime("%H:%M:%S ") + msg
    print(line, flush=True)
    with open(os.path.join(OUT, "log.txt"), "a", encoding="utf-8") as f:
        f.write(line + "\n")


def get(url, deadline):
    wait = 120
    tries = 0
    while time.time() < deadline:
        tries += 1
        if tries > 5:
            log(f"skipped after 5 attempts: {url[:120]}")
            return None
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=90) as r:
                data = r.read(40 * 1024 * 1024)
            if b"Temporarily Offline" in data[:3000] and b"Internet Archive" in data[:3000]:
                raise IOError("IA offline page")
            time.sleep(PAUSE)
            return data
        except urllib.error.HTTPError as e:
            if e.code in (404, 403, 410):
                time.sleep(PAUSE)
                return None
            log(f"HTTP {e.code}, waiting {wait}s")
        except Exception as e:  # offline, refused, timeout
            log(f"{type(e).__name__}: {str(e)[:80]}, waiting {wait}s")
        time.sleep(wait)
        wait = min(wait * 2, 1800)
    return None


def read_cdx(path):
    rows = []
    with open(path, encoding="utf-8", errors="ignore") as f:
        for line in f:
            parts = line.split()
            if len(parts) >= 2 and parts[0].isdigit():
                rows.append((parts[0], parts[1]))
    return rows


def pick(rows):
    """Result-like URLs, newest snapshot per URL."""
    best = {}
    for ts, orig in rows:
        if SKIP.search(orig) or not RESULTISH.search(orig):
            continue
        key = re.sub(r"^https?://(www\.)?", "", orig).replace(":80/", "/")
        if key not in best or ts > best[key][0]:
            best[key] = (ts, orig)
    return sorted(best.values(), key=lambda x: x[1])


def main():
    hours = float(sys.argv[1]) if len(sys.argv) > 1 else 6
    deadline = time.time() + hours * 3600
    os.makedirs(FILES, exist_ok=True)
    jobs = []
    for name in ("cdx_hw_all.txt", "cdx_rt.txt", "cdx_dutchyouthregatta_org.txt"):
        p = os.path.join(SCR, name)
        if os.path.exists(p):
            jobs += pick(read_cdx(p))
    log(f"start: {len(jobs)} snapshots from saved lists")
    # the searchers' download list (wb.py queue/queuecdx) and their cdx lists
    qf = os.path.join(OUT, "queue.tsv")
    if os.path.exists(qf):
        qj = [tuple(l.split("\t")[:2]) for l in open(qf, encoding="utf-8") if l[:1].isdigit()]
        jobs += [j for j in qj if not SKIP.search(j[1])]
        log(f"queue.tsv: {len(qj)} snapshots")
    for p in sorted(glob.glob(os.path.join(OUT, "cdx", "*.txt"))):
        rows = read_cdx(p)
        if "wedstrijdsurfen" in p:
            # old NVW site: CMS pages without telling names (index.php?dx=..&ax=..): fetch every page, sort out the result tables afterwards
            best = {}
            for ts, orig in rows:
                if SKIP.search(orig) or "/LN/" in orig or re.search(r"/(wp-includes|wp-admin|wp-json)/|/media/elementor", orig): continue
                k = re.sub(r"^https?://(www\.)?", "", orig).replace(":80/", "/")
                if k not in best or ts > best[k][0]: best[k] = (ts, orig)
            found = sorted(best.values(), key=lambda x: x[1])
        else:
            found = pick(rows)
        log(f"cdx-cache {os.path.basename(p)}: {len(found)} urls")
        jobs += found[:900]
    extra = EXTRA_CDX + [l.strip().rstrip("/*") + "/*" for l in open(os.path.join(OUT, "domains.txt"), encoding="utf-8") if l.strip() and not l.startswith("#")] \
        if os.path.exists(os.path.join(OUT, "domains.txt")) else EXTRA_CDX
    done_cdx = set(os.listdir(OUT))
    flt = urllib.parse.quote(r"original:(?i).*(uitslag|result|klassement|ranking|stand|sailwave|kampioen|wedstrijd|\.pdf|\.xls).*", safe="")
    for pat in extra:
        fname = "cdx_" + re.sub(r"[^a-z0-9]+", "_", pat.lower()).strip("_") + ".txt"
        p = os.path.join(OUT, fname)
        if fname not in done_cdx:
            q = ("https://web.archive.org/cdx/search/cdx?url=" + urllib.parse.quote(pat, safe="*/:")
                 + f"&filter=statuscode:200&filter={flt}&collapse=urlkey&fl=timestamp,original&limit=8000")
            data = get(q, deadline)
            if data is None:
                continue
            with open(p, "wb") as f:
                f.write(data)
        found = pick(read_cdx(p))
        if "filez" in pat:
            found = [j for j in found if DUTCH.search(j[1]) and not re.search(r"ranking_?system", j[1], re.I)]
        log(f"cdx {pat}: {len(found)} result-like urls")
        jobs += found[:200]
    jobs.sort(key=priority)
    log(f"total jobs: {len(jobs)}")
    seen = set()
    index = os.path.join(OUT, "index.tsv")
    for i, (ts, orig) in enumerate(jobs):
        if time.time() > deadline:
            log("deadline reached")
            break
        key = (ts, orig)
        if key in seen:
            continue
        seen.add(key)
        tail = re.sub(r"[^A-Za-z0-9._-]+", "_", orig.split("://", 1)[-1])[-90:]
        name = f"{ts}_{tail}"
        if os.path.exists(os.path.join(FILES, name + ".txt")):
            continue
        data = get(f"https://web.archive.org/web/{ts}id_/{orig}", deadline)
        if data is None:
            with open(index, "a", encoding="utf-8") as f:
                f.write(f"{ts}\t{orig}\tMISSING\t0\t0\n")
            continue
        with open(os.path.join(FILES, name), "wb") as f:
            f.write(data)
        try:
            kind, pages, text = to_text(data)
        except Exception as e:
            kind, pages, text = "error", 0, f"{type(e).__name__}: {e}"
        with open(os.path.join(FILES, name + ".txt"), "w", encoding="utf-8") as f:
            f.write(f"https://web.archive.org/web/{ts}/{orig}\n\n{text}")
        nlines = len([l for l in text.splitlines() if l.strip()])
        with open(index, "a", encoding="utf-8") as f:
            f.write(f"{ts}\t{orig}\t{kind}\t{len(data)}\t{nlines}\n")
        if i % 10 == 0:
            log(f"{i}/{len(jobs)} fetched")
    log("finished")


if __name__ == "__main__":
    main()
