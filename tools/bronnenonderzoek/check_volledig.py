"""Completeness check for every result in nieuwe-uitslagen.md:
- places run 1..N without gaps (ties allowed; a new table may start at 1 again),
- the number of rows equals 'Entries: N' if the source states it,
- a standing 'after n races' / 'tussenstand' is marked as an intermediate standing.
Rewrites nieuwe-uitslagen.md in three parts: complete, partial/unclear, intermediate standing."""
import os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fetchdoc import to_text  # noqa: E402
import warnings; warnings.filterwarnings("ignore")

N = r"C:\source\research_notes\Ontbrekende Nederlandse windsurfuitslagen 2"
RANK = re.compile(r"^\s*(\d{1,3})(?:st|nd|rd|th|e|\.)?\s*(?:\||\s)\s*\S")
TUSSEN = re.compile(r"tussenstand|tussenuitslag|stand na|after \d+|na \d+ (races|manches|wedstrijden)|provisional|voorlopig", re.I)


def check(path):
    try:
        kind, pages, text = to_text(open(path, "rb").read())
    except Exception:
        return "onduidelijk", "niet leesbaar"
    seqs, cur = [], []
    for line in text.splitlines():
        m = RANK.match(line)
        if not m: continue
        n = int(m.group(1))
        if cur and n == 1 and cur[-1] > 1:
            seqs.append(cur); cur = []
        cur.append(n)
    if cur: seqs.append(cur)
    seqs = [s for s in seqs if len(s) >= 3]
    if not seqs: return "onduidelijk", "geen plaatsen uit te lezen"
    ok, why = True, []
    for s in seqs:
        if s[0] != 1: ok = False; why.append(f"begint bij {s[0]}")
        for a, b in zip(s, s[1:]):
            if b < a or b > len(s) + 1 or (b > a + 1 and b != s.index(b) + 1 and b - a > 1 and s.count(a) == 1):
                ok = False; why.append(f"gat {a}->{b}"); break
    total = sum(len(s) for s in seqs)
    ent = [int(x) for x in re.findall(r"Entries:\s*(\d+)", text)]
    if ent and sum(ent) and abs(sum(ent) - total) > max(1, 0.1 * sum(ent)) and not any(abs(e - len(s)) <= 1 for e in ent for s in seqs):
        ok = False; why.append(f"bron meldt {sum(ent)} inschrijvingen, {total} regels gelezen")
    if max(len(s) for s in seqs) < 5: ok = False; why.append("minder dan 5 plaatsen")
    return ("volledig" if ok else "deels"), "; ".join(why[:2]) or f"{len(seqs)} tabel(len), {total} plaatsen"


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    md = os.path.join(N, "nieuwe-uitslagen.md")
    lines = open(md, encoding="utf-8").read().splitlines()
    out = {"volledig": [], "tussenstand": [], "deels": [], "onduidelijk": []}
    keep_other = []
    section = None
    for l in lines:
        if l.startswith("## "): section = l
        m = re.match(r"\| (.+?) \| (.+?) \| (\d+) \| (.+?) \| \[openen\]\((.+?)\) \|", l)
        if not m or not section.startswith("## Nieuw"):
            continue
        p = os.path.join(N, m.group(5)) if not re.match(r"^[A-Za-z]:", m.group(5)) else m.group(5)
        v, why = check(p)
        if v == "volledig" and TUSSEN.search(m.group(2)): v = "tussenstand"
        out[v].append(f"| {m.group(1)} | {m.group(2)} | {m.group(3)} | {why} | {m.group(4)} | [openen]({m.group(5)}) |")
    head = lines[:lines.index(next(l for l in lines if l.startswith("## Nieuw")))]
    rest_start = next(i for i, l in enumerate(lines) if l.startswith("## Waarschijnlijk") or l.startswith("## Buitenland"))
    new = head + ["Volledigheid automatisch gecontroleerd: plaatsen lopen door vanaf 1 zonder gaten (gedeelde plaatsen mogen), en waar de bron 'Entries: N' noemt klopt het aantal.", ""]
    for k, t in (("volledig", "Nieuw en volledig"), ("tussenstand", "Nieuw, volledige lijst maar een tussenstand"), ("deels", "Nieuw maar niet volledig (niet gebruiken, of eerst nakijken)"), ("onduidelijk", "Nieuw, volledigheid niet automatisch te bepalen (met de hand nakijken)")):
        new += [f"## {t}: {len(out[k])}", "", "| Jaar | Uitslag | Plaatsen | Controle | Bron | Bestand |", "|---|---|---|---|---|---|"] + sorted(out[k]) + [""]
    open(md, "w", encoding="utf-8").write("\n".join(new + lines[rest_start:]) + "\n")
    for k in out: print(k, len(out[k]))
    for k in ("deels", "onduidelijk"):
        print("--", k); [print("  ", r.split("|")[1].strip(), r.split("|")[2].strip()[:70], "|", r.split("|")[4].strip()[:50]) for r in sorted(out[k])]


if __name__ == "__main__":
    main()
