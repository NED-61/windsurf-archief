"""Check per found file whether it really is a windsurf result: the class/fleet column values (Sailwave)
plus keywords for windsurfing and for other sports. Prints one line per file: verdict | classes | title."""
import collections
import os
import re
import sys

from bs4 import BeautifulSoup

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
WIND = re.compile(r"windsurf|surf|plank|formula|raceboard|division ?ii|div\.? ?ii|techno|mistral|rs:?x|iqfoil|windsurfer|\blt\b|kona|funboard|slalom|bic\b|longboard|aloha|wave|freestyle|hydrofoil|sail ?no|zeilnr|m2|m²", re.I)
OTHER = re.compile(r"\bf ?18\b|f ?16\b|hobie|nacra|dart ?18|tornado|catamaran|multihull|\bcat\b|texel rating|kite|kiteboard|optimist|laser|sharpie|valk|pampus|regenboog|draak|\b420\b|\b470\b|zwaardboot|kano|sup\b|suppen|crew|bemanning", re.I)
CLASSCOL = re.compile(r"^(class|klasse|fleet|division|divison|divisie|categorie|category|boat|boot|type|board|rig)$", re.I)


def classes_html(raw):
    s = BeautifulSoup(raw.decode("latin-1", "ignore"), "html.parser")
    vals = collections.Counter()
    heads = [h.get_text(" ", strip=True) for h in s.find_all(["h1", "h2", "h3", "caption"])]
    for t in s.find_all("table"):
        rows = t.find_all("tr")
        if not rows: continue
        hdr = [c.get_text(" ", strip=True) for c in rows[0].find_all(["th", "td"])]
        idx = [i for i, h in enumerate(hdr) if CLASSCOL.match(h)]
        for tr in rows[1:]:
            cells = [c.get_text(" ", strip=True) for c in tr.find_all(["td", "th"])]
            for i in idx:
                if i < len(cells) and cells[i]: vals[cells[i]] += 1
    return vals, " ".join(heads), s.get_text(" ", strip=True)


def verdict(text, classes):
    w = len(WIND.findall(text)) + sum(n for c, n in classes.items() if WIND.search(c))
    o = len(OTHER.findall(text)) + sum(n for c, n in classes.items() if OTHER.search(c))
    if w and not o: return "WINDSURF"
    if w and o: return "GEMENGD"
    if o: return "NIET windsurf"
    return "ONDUIDELIJK"


def main(folder):
    out = []
    for f in sorted(os.listdir(folder)):
        p = os.path.join(folder, f)
        if os.path.isdir(p) or f.endswith((".txt", ".md", ".tsv")): continue
        raw = open(p, "rb").read()
        if raw[:4] == b"%PDF" or raw[:2] == b"PK" or raw[:4] == b"\xd0\xcf\x11\xe0":
            tf = p + ".txt"
            if not os.path.exists(tf):
                sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
                from fetchdoc import to_text
                text = to_text(raw)[2]
            else:
                text = open(tf, encoding="utf-8").read()
            classes, head = collections.Counter(), text[:200]
        else:
            classes, head, text = classes_html(raw)
        v = verdict(text, classes)
        cl = ", ".join(f"{c} ({n})" for c, n in classes.most_common(6))
        hits_o = sorted({m.lower() for m in OTHER.findall(text)})[:6]
        out.append((v, f, cl, hits_o, re.sub(r"\s+", " ", head)[:90]))
    for v, f, cl, ho, h in out:
        print(f"{v:14} | {f[:60]:60} | {cl[:110]} | andere sport: {', '.join(ho) or '-'}")
    print(collections.Counter(v for v, *_ in out))


if __name__ == "__main__":
    main(sys.argv[1])
