"""Check each found result against the archive: same source, same event under
another name, or largely the same riders in the same year."""
import glob
import json
import os
import re
import sys
import unicodedata

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import maak_overzicht as mo  # noqa: E402

REPO = r"C:\source\windsurf-archief"


def norm(s):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9 ]+", " ", s)


def main():
    blob_parts = []
    results = []
    name_to_pid = {}
    for path in glob.glob(os.path.join(REPO, "archive", "*", "*", "*", "uitslagen", "*.json")):
        raw = open(path, encoding="utf-8").read()
        blob_parts.append(raw)
        d = json.loads(raw)
        ev = d.get("event", {})
        pids = set()
        for e in d.get("entries", []):
            pid = e.get("person") or norm(e.get("name", ""))
            pids.add(pid)
            if e.get("name"):
                name_to_pid[norm(e["name"]).strip()] = pid
        results.append({"id": d.get("id"), "year": ev.get("year"), "name": ev.get("name"), "date": ev.get("date"),
                        "loc": ev.get("location"), "cls": ev.get("class"), "pids": pids,
                        "dir": os.path.basename(os.path.dirname(os.path.dirname(path)))})
    for path in glob.glob(os.path.join(REPO, "archive", "*", "*", "*", "event.json")):
        blob_parts.append(open(path, encoding="utf-8").read())
        blob_parts.append(" ".join(os.listdir(os.path.join(os.path.dirname(path)))))
        b = os.path.join(os.path.dirname(path), "bronnen")
        if os.path.isdir(b):
            blob_parts.append(" ".join(os.listdir(b)))
    for extra in ("data/registry.json", "INDEX.md"):
        p = os.path.join(REPO, extra)
        if os.path.exists(p):
            blob_parts.append(open(p, encoding="utf-8").read())
    blob = "\n".join(blob_parts).lower()
    names = [(n, pid, n.split()) for n, pid in name_to_pid.items() if len(n.split()) >= 2]

    for i, (title, gap, url, prefix, target, remark) in enumerate(mo.ITEMS, 1):
        src = mo.find(prefix)
        text = open(src + ".txt", encoding="utf-8").read() if src else ""
        lines = [norm(l) for l in text.splitlines()]
        found = set()
        for n, pid, toks in names:
            pat = [re.compile(r"\b" + re.escape(t) + r"\b") for t in toks]
            for l in lines:
                if all(p.search(l) for p in pat):
                    found.add(pid)
                    break
        year = int(re.search(r"(19|20)\d\d", title).group(0))
        url_l = url.lower()
        base = re.sub(r"%20", " ", url_l.rstrip("/").split("/")[-1])
        hits = []
        if url_l in blob or url_l.replace("https://", "").replace("www.", "") in blob:
            hits.append("URL STAAT IN ARCHIEF/REGISTER")
        elif len(base) > 8 and base in blob:
            hits.append(f"bestandsnaam '{base}' staat in archief/register")
        cand = []
        for r in results:
            if r["year"] not in (year - 1, year, year + 1) or not r["pids"]:
                continue
            ov = len(found & r["pids"])
            if ov:
                cand.append((ov / max(len(found), 1), ov, r))
        cand.sort(key=lambda x: -x[0])
        print(f"\n#{i} {title} | riders recognised: {len(found)} | {'; '.join(hits) or 'source not in archive'}")
        for frac, ov, r in cand[:3]:
            print(f"   {frac:4.0%} ({ov}) {r['year']} {r['dir']} | {r['cls']} | date {r['date']} | {r['loc']} | {len(r['pids'])} entries")


if __name__ == "__main__":
    main()
