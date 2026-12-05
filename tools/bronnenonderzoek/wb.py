"""Shared, polite gateway to the Wayback Machine for all searchers.

  python -I wb.py cdx DOMAIN               list archived result-like pages of a domain (cached)
  python -I wb.py get TIMESTAMP URL [--grep REGEX] [--chars N]
                                           read one snapshot (cached) and print its text
  python -I wb.py queue TIMESTAMP URL NOTE put a snapshot on the list for bulk download

All processes together send at most one request per GAP seconds (lock file). When the Internet
Archive is offline or refuses, EVERYONE pauses (pause file) and the command waits; after
MAX_WAIT it stops with a clear message.
"""
import os
import re
import sys
import time
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from fetchdoc import to_text  # noqa: E402

WB = os.path.join(os.path.dirname(HERE), "wayback")
CDX = os.path.join(WB, "cdx")
FILES = os.path.join(WB, "agent_files")
QUEUE = os.path.join(WB, "queue.tsv")
LOCK, LAST, PAUSE = (os.path.join(WB, n) for n in (".lock", ".last", ".pause"))
GAP, MAX_WAIT = 6.0, 600
UA = {"User-Agent": "Mozilla/5.0 (archive research, rate limited)"}
RESULTISH = re.compile(r"uitslag|result|klassement|ranking|stand|einduitslag|sailwave|nk|onk|kampioen|wedstrijd|race|cup|serie|series", re.I)
SKIP = re.compile(r"\.(jpg|jpeg|png|gif|css|js|ico|svg|woff2?|ttf|mp4|mp3)(\?|$)|/feed/|wp-json|xmlrpc|well-known|/tag/|/author/|replytocom", re.I)


def _read(path, default=0.0):
    try:
        return float(open(path).read().strip() or default)
    except (OSError, ValueError):
        return default


def _acquire():
    t0 = time.time()
    while True:
        try:
            fd = os.open(LOCK, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            os.close(fd)
            return
        except FileExistsError:
            try:
                if time.time() - os.path.getmtime(LOCK) > 120: os.remove(LOCK)
            except OSError:
                pass
            if time.time() - t0 > MAX_WAIT: raise SystemExit("WAYBACK BUSY: lock not free; try again later")
            time.sleep(0.5)


def fetch(url):
    """One request through the shared gate. Returns bytes, or None on 404/403/410."""
    t0 = time.time()
    while True:
        pause = _read(PAUSE)
        if time.time() < pause:
            if time.time() - t0 > MAX_WAIT:
                raise SystemExit("WAYBACK OFFLINE: the Internet Archive refuses or is offline. Stop Wayback work for now; write your notes.")
            time.sleep(min(15, pause - time.time()))
            continue
        _acquire()
        try:
            wait = _read(LAST) + GAP - time.time()
            if wait > 0: time.sleep(wait)
            try:
                with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=90) as r:
                    data = r.read(40 * 1024 * 1024)
                if b"Temporarily Offline" in data[:3000] and b"Internet Archive" in data[:3000]:
                    raise IOError("offline page")
                return data
            except urllib.error.HTTPError as e:
                if e.code in (404, 403, 410): return None
                err = f"HTTP {e.code}"
            except Exception as e:
                err = type(e).__name__
            with open(PAUSE, "w") as f: f.write(str(time.time() + 90))
            print(f"(Wayback: {err}; everyone pauses 90 seconds)", flush=True)
        finally:
            with open(LAST, "w") as f: f.write(str(time.time()))
            try: os.remove(LOCK)
            except OSError: pass


def name_for(ts, url):
    return ts + "_" + re.sub(r"[^A-Za-z0-9._-]+", "_", url.split("://", 1)[-1])[-120:]


def cmd_cdx(domain):
    domain = re.sub(r"^https?://", "", domain).strip("/")
    os.makedirs(CDX, exist_ok=True)
    p = os.path.join(CDX, re.sub(r"[^a-z0-9.-]+", "_", domain.lower()) + ".txt")
    if not os.path.exists(p):
        # light query: the archive itself filters on result-like urls (a full list of a big site gave HTTP 503)
        flt = urllib.parse.quote(r"original:(?i).*(uitslag|result|klassement|ranking|stand|sailwave|kampioen|wedstrijd|\.pdf|\.xls).*", safe="")
        q = ("https://web.archive.org/cdx/search/cdx?url=" + urllib.parse.quote(domain + "/*", safe="*/:")
             + f"&filter=statuscode:200&filter={flt}&collapse=urlkey&fl=timestamp,original&limit=8000")
        data = fetch(q)
        if data is None:
            print(f"{domain}: CDX refused (403/404); not cached"); return
        open(p, "wb").write(data)
    rows = [l.split() for l in open(p, encoding="utf-8", errors="ignore") if l[:1].isdigit()]
    best = {}
    for ts, orig in (r[:2] for r in rows if len(r) >= 2):
        if SKIP.search(orig) or not RESULTISH.search(orig): continue
        k = re.sub(r"^https?://(www\.)?", "", orig).replace(":80/", "/")
        if k not in best or ts > best[k][0]: best[k] = (ts, orig)
    years = sorted({ts[:4] for ts, _ in (r[:2] for r in rows if len(r) >= 2)})
    print(f"{domain}: {len(rows)} archived urls ({years[0] if years else '-'}-{years[-1] if years else '-'}), {len(best)} result-like")
    for ts, orig in sorted(best.values(), key=lambda x: x[1])[:60]:
        print(ts, orig)
    if len(best) > 60: print(f"... {len(best) - 60} more in {p}")


def cmd_get(ts, url, grep=None, chars=1500):
    os.makedirs(FILES, exist_ok=True)
    p = os.path.join(FILES, name_for(ts, url))
    if not os.path.exists(p):
        data = fetch(f"https://web.archive.org/web/{ts}id_/{url}")
        if data is None:
            print("NOT IN WAYBACK (404)"); return
        open(p, "wb").write(data)
    data = open(p, "rb").read()
    kind, pages, text = to_text(data)
    lines = [l for l in text.splitlines() if l.strip()]
    title = re.search(rb"<title[^>]*>(.*?)</title>", data[:20000], re.I | re.S)
    print(f"type {kind}, {len(data)} bytes, {len(lines)} text lines" + (f", title: {title.group(1).decode('latin-1').strip()[:150]}" if title else ""))
    if grep:
        hits = [l for l in lines if re.search(grep, l, re.I)]
        print(f"--- {len(hits)} lines match"); print("\n".join(hits[:40]))
    print("---"); print(text[:chars])


def cmd_queue(ts, url, note):
    with open(QUEUE, "a", encoding="utf-8") as f:
        f.write(f"{ts}\t{url}\t{note}\n")
    print("queued")


def cmd_queuecdx(domain, regex, note):
    """Queue every archived URL of DOMAIN (from the cached cdx list) whose URL matches REGEX (newest snapshot per URL)."""
    domain = re.sub(r"^https?://", "", domain).strip("/")
    p = os.path.join(CDX, re.sub(r"[^a-z0-9.-]+", "_", domain.lower()) + ".txt")
    if not os.path.exists(p): raise SystemExit("run 'cdx DOMAIN' first")
    best = {}
    for l in open(p, encoding="utf-8", errors="ignore"):
        r = l.split()
        if len(r) < 2 or not r[0].isdigit() or SKIP.search(r[1]) or not re.search(regex, r[1], re.I): continue
        k = re.sub(r"^https?://(www\.)?", "", r[1]).replace(":80/", "/")
        if k not in best or r[0] > best[k][0]: best[k] = (r[0], r[1])
    with open(QUEUE, "a", encoding="utf-8") as f:
        for ts, orig in best.values(): f.write(f"{ts}\t{orig}\t{note}\n")
    print(f"queued {len(best)} urls of {domain} matching {regex!r}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    a = sys.argv[1:]
    if not a: raise SystemExit(__doc__)
    if a[0] == "cdx": cmd_cdx(a[1])
    elif a[0] == "get":
        g = a[a.index("--grep") + 1] if "--grep" in a else None
        c = int(a[a.index("--chars") + 1]) if "--chars" in a else 1500
        cmd_get(a[1], a[2], g, c)
    elif a[0] == "queue": cmd_queue(a[1], a[2], " ".join(a[3:]))
    elif a[0] == "queuecdx": cmd_queuecdx(a[1], a[2], " ".join(a[3:]))
    else: raise SystemExit(__doc__)
