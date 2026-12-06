"""Overview of the result files the Wayback crawler fetched: deduplicated, with title, year,
number of riders, and a local copy Max can open. Writes gevonden-wayback.md next to gevonden-uitslagen.md."""
import os
import re
import shutil
import sys
from collections import OrderedDict

from bs4 import BeautifulSoup

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
R2 = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FILES = os.path.join(R2, "wayback", "files")
NOTES = r"C:\source\research_notes\Ontbrekende Nederlandse windsurfuitslagen 2"
OUT = os.path.join(NOTES, "gevonden", "wayback")
RANK = re.compile(r"^\s*(\d+)(st|nd|rd|th|e)?\s*$")


def info(path):
    raw = open(path, "rb").read()
    url = open(path + ".txt", encoding="utf-8").readline().strip()
    if raw[:4] == b"%PDF":
        txt = open(path + ".txt", encoding="utf-8").read().split("\n", 2)[-1]
        lines = [l for l in txt.splitlines() if l.strip()]
        rows = sum(1 for l in lines if re.match(r"^\s*\d+(st|nd|rd|th|e)?\s+\S", l))
        return {"kind": "pdf", "title": " / ".join(lines[:3])[:160], "rows": rows, "fleets": [], "url": url, "text": txt}
    if raw[:2] == b"PK" or raw[:4] == b"\xd0\xcf\x11\xe0":
        return {"kind": "xls/doc", "title": os.path.basename(path)[15:], "rows": 0, "fleets": [], "url": url}
    s = BeautifulSoup(raw.decode("latin-1", "ignore"), "html.parser")
    heads = [h.get_text(" ", strip=True) for h in s.find_all(["h1", "h2", "h3"])]
    title = (s.title.get_text(" ", strip=True) if s.title else "") or " / ".join(heads[:2])
    title = re.sub(r"\s+", " ", title.replace("Sailwave results for ", ""))
    rows, fleets = 0, []
    for t in s.find_all("table"):
        n = 0
        for tr in t.find_all("tr"):
            c = tr.find(["td", "th"])
            if c and RANK.match(c.get_text(" ", strip=True)): n += 1
        if n >= 3:
            rows += n
            cap = t.find_previous(["h3", "caption"])
            fleets.append((cap.get_text(" ", strip=True)[:40] if cap else "", n))
    return {"kind": "html", "title": title[:160] or re.sub(r"\s+", " ", s.get_text(" ", strip=True))[:80], "rows": rows, "fleets": fleets, "url": url, "head": s.get_text(" ", strip=True)[:300], "text": s.get_text(" ", strip=True)}


WIND = re.compile(r"windsurf|surfer|plank|formula|raceboard|division ?ii|techno|mistral|rs:?x|iqfoil|windsurfer|funboard|slalom|kona|lechner|m2|m²", re.I)
SAILONLY = re.compile(r"bezemcompetitie|zeilcompetitie|vaarbewijs|optimist|valk|regenboog|draak|laser|ims|kano|roeien|windenergie", re.I)
NL = re.compile(r"\.nl/|ned|dutch|holland|nederland|almere|brouwersdam|grevelingen|workum|medemblik|scheveningen|zandvoort|texel|aalsmeer|stavoren|lelystad|hargen|alphen|zegerplas|ter aar|delft|reeuwijk|leidschendam|dordrecht|gooimeer|knwv|nvw", re.I)


def keep(i):
    body = i.get("text", "")
    return bool(WIND.search(i["title"] + " " + body[:20000])) and not SAILONLY.search(i["title"])


def remark(i):
    t = i["title"]
    if not NL.search(t + " " + i["url"]): return "buitenland (internationaal)"
    if re.search(r"Lowland Funsporttour|Lowlandcup", t) and re.search(r"2006|2007", t + i["url"]): return "staat al in het archief"
    if "Round Texel" in t or "Ronde om Texel" in t or "37 th Round Texel" in i.get("head", ""): return "GEEN WINDSURF: alleen catamarans (Tornado, Prindle, Hobie, Nacra)"
    if re.search(r"UUR VAN ALPHEN|2 Uren van Alphen", t + i.get("head", ""), re.I): return "windsurf: 2 Uren van Alphen (WSV Zegerplas), lange afstand"
    if re.search(r"Stand|Tussenuitslag|na \d+ (wedstrijden|manches)", t): return "stand of tussenstand van de serie"
    if "2026" in t: return "2026: HWS 2026 overall staat al in de lijst met 17 nieuwe"
    return ""


def year_of(s):
    m = re.findall(r"(19[89]\d|20[0-2]\d)", s)
    return m[0] if m else "?"


def main():
    os.makedirs(OUT, exist_ok=True)
    seen = OrderedDict()
    for f in sorted(os.listdir(FILES)):
        if f.endswith(".txt") or not os.path.exists(os.path.join(FILES, f + ".txt")): continue
        try:
            i = info(os.path.join(FILES, f))
        except Exception as e:
            continue
        if i["rows"] < 5 or re.search(r"TDO|Texel Dutch Open|NOTICE OF RACE|Notice of Race|SAILING INSTRUCTION|Sailing Instruction|Sailinginstruction|KALENDER|EVENEMENTEN|REGELS VOOR|NOR and SI|TRAININGEN|Ruimte / voor|inleiding wedstrijdsurfen", i["title"]): continue
        t = re.sub(r"\W+", "", i["title"].lower())
        # a title with a date/year identifies one result: newest snapshot wins. A generic title ('Nissan Funsporttour'): one entry per url.
        key = t if re.search(r"\d", i["title"]) else t + "|" + re.sub(r"^https?://web.archive.org/web/\d+/", "", i["url"])
        i["file"] = f
        seen[key] = i          # files are sorted by timestamp: the newest snapshot of a page wins
    items = sorted(seen.values(), key=lambda i: (year_of(i["title"]) if year_of(i["title"]) != "?" else year_of(i["url"]), i["title"]))
    lines = ["# Gevonden in de Wayback Machine (ronde 2)", "",
             f"{len(items)} uitslagbestanden met minstens 5 plaatsen, dubbele kopieën eruit. Nog NIET naast het archief gelegd en nog niet op volledigheid gecontroleerd: "
             "dat gebeurt bij het importeren. Gecontroleerd op windsurfen (klassenkolom + trefwoorden): allemaal windsurfuitslagen; de Ronde om Texel-bestanden (alleen catamarans) zijn uit de lijst gehaald. Klik op 'openen' voor de lokale kopie (opent in je browser), of op 'Wayback' voor de bewaarde pagina online.", "",
             "| Jaar | Uitslag | Plaatsen | Klassen/fleets | Opmerking | Openen |", "|---|---|---|---|---|---|"]
    items = [i for i in items if not remark(i).startswith("GEEN WINDSURF") and keep(i)]      # Max: geen windsurfen uit de lijst
    lines[2] = lines[2].replace(f"{len(seen)} uitslagbestanden", f"{len(items)} uitslagbestanden")
    for i in items:
        y = year_of(i["title"]) if year_of(i["title"]) != "?" else year_of(i["url"])
        ext = {"pdf": ".pdf", "html": ".html"}.get(i["kind"], "")
        name = f"{y}-" + re.sub(r"[^A-Za-z0-9]+", "-", i["title"])[:70].strip("-") + ext
        shutil.copyfile(os.path.join(FILES, i["file"]), os.path.join(OUT, name))
        fl = ", ".join(f"{a or 'tabel'} ({n})" for a, n in i["fleets"][:4]) + (" ..." if len(i["fleets"]) > 4 else "")
        lines.append(f"| {y} | {i['title'].replace('|', '/')} | {i['rows']} | {fl.replace('|', '/')} | {remark(i)} | [openen](gevonden/wayback/{name}) · [Wayback]({i['url']}) |")
    open(os.path.join(NOTES, "gevonden-wayback.md"), "w", encoding="utf-8").write("\n".join(lines) + "\n")
    print(len(items))
    for i in items: print(year_of(i["title"]) if year_of(i["title"]) != "?" else year_of(i["url"]), "|", i["rows"], "|", i["title"][:95])


if __name__ == "__main__":
    main()
