"""Collect the external domains linked from all saved pages (inbox), as candidates for Common Crawl."""
import collections, os, re, sys
from bs4 import BeautifulSoup
root = sys.argv[1]; done = set(open(sys.argv[2]).read().split())
cnt = collections.Counter()
for dp, dn, fn in os.walk(root):
    for f in fn:
        if f.endswith(".txt") or f.endswith(".pdf"): continue
        try: raw = open(os.path.join(dp, f), "rb").read()
        except OSError: continue
        if raw[:4] == b"%PDF" or b"<a" not in raw[:200000].lower(): continue
        for h in re.findall(rb'href=["\']https?://([^/"\':]+)', raw):
            d = re.sub(r"^www\.", "", h.decode("latin-1").lower()).split(":")[0]
            d = re.sub(r"^web\.archive\.org.*", "", d)
            if d: cnt[d] += 1
keep = re.compile(r"surf|wind|zeil|watersport|regatta|wsv|wsc|scta|race|cup|tour|plank|board|wave|freestyle|slalom|sail|kampioen|uitslag|result|score|timing", re.I)
skip = re.compile(r"facebook|twitter|google|youtube|instagram|linkedin|pinterest|whatsapp|archive\.org|wordpress|apple|microsoft|adobe|kite|kitesurf|booking|tripadvisor|amazon|paypal|vimeo|flickr", re.I)
for d, n in cnt.most_common():
    if keep.search(d) and not skip.search(d) and d not in done and re.search(r"\.(nl|com|eu|org|net|info|be)$", d):
        print(n, d)
