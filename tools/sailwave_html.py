#!/usr/bin/env python3
"""Reads a Sailwave results page (html, as Sailwave published it) into tables.

Sailwave writes per fleet/class: an <h3> with the name, a <caption> 'Sailed:n, Discards:d, To count:c, Entries:N, Scoring system:X'
and a table with a header row (Plaats/Rank, Zeilnummer/SailNo, Naam/HelmName, Klasse/Class, ..., R1..Rn, Totaal/Total, Na aftrek/Nett).
Cells: '1.0', '(2.0)' (discarded), 'DNC', '(DNC)', '22.0 DNC' (code with points), '1st'/'2nd' ranks.

    tables(path) -> {"title": h1, "subtitle": h2, "notes": [h3 texts without a table], "codes": {code: description},
                     "tables": [{"heading", "caption", "sailed", "discards", "entries", "scoring", "header", "races", "rows"}]}
Each row: {"rank", "rank_published", "cells": {header: text}, "points": [...], "codes": {race: code}, "discarded": [1-based], "total", "net"}.
"""
import re
from bs4 import BeautifulSoup

RACE = re.compile(r"^(R|Race ?|Manche ?|M)\d+$", re.I)
CODE = r"DNC|DNS|DNF|OCS|DSQ|BFD|UFD|RET|RAF|RDG|DNE|DGM|SCP|ZFP|NSC|DPI|TLE|STP|ARB"
CELL = re.compile(r"^(\()?(?:(\d+(?:[.,]\d+)?)\s*)?(" + CODE + r")?(?:\s*(\d+(?:[.,]\d+)?))?\)?$", re.I)
TOTAL = {"totaal", "total", "tot", "punten", "points"}
NETT = {"na aftrek", "nett", "net", "netto", "nettpts"}
INFO = {"plaats", "rank", "pos", "pos.", "place", "pl.", "zeilnr", "zeilnr.", "zeilnummer", "sailno", "sail no", "sail number", "naam", "name", "helmname",
        "crewname", "competitor", "naam stuurman", "deelnemer", "klasse", "class", "groep", "group", "da/ma", "dame/master", "vereniging", "club", "nat", "nationality", "land",
        "division", "divisie", "divison", "fleet", "sex", "m/v", "gender", "boat", "boot", "categorie", "category", "leeftijd", "age", "sponsor", "rating", "youth",
        "woonplaats", "residence", "city", "town"}      # private: never a race and never copied


def num(s):
    return float(s.replace(",", ".")) if s not in (None, "") else None


def parse_cell(t):
    t = t.strip()
    if t in ("", "-", "&nbsp;"): return None, None, False
    m = CELL.match(t)
    if not m: return None, t, t.startswith("(")          # not recognised: the text is kept as the remark for that race
    disc = bool(m.group(1))
    pts = num(m.group(2) or m.group(4))
    code = (m.group(3) or "").upper() or None
    return pts, code, disc


def rank_of(t):
    m = re.match(r"^\s*(\d+)\s*(st|nd|rd|th|e)?\s*$", t or "")
    return int(m.group(1)) if m else None


def tables(path):
    raw = open(path, "rb").read()
    try:
        html = raw.decode("utf-8")                      # strict: a real utf-8 page
    except UnicodeDecodeError:
        html = raw.decode("cp1252", errors="replace")   # older Sailwave pages: Windows characters
    s = BeautifulSoup(html, "html.parser")
    out = {"title": (s.find("h1").get_text(" ", strip=True) if s.find("h1") else ""),
           "subtitle": (s.find("h2").get_text(" ", strip=True) if s.find("h2") else ""),
           "page_title": (s.title.get_text(" ", strip=True) if s.title else ""), "notes": [], "codes": {}, "tables": []}
    for t in s.find_all("table"):
        trs = t.find_all("tr")
        if not trs: continue
        header = [c.get_text(" ", strip=True) for c in trs[0].find_all(["th", "td"])]
        low = [h.lower() for h in header]
        if low[:2] == ["code", "description"] or (low and low[0] == "code"):
            for tr in trs[1:]:
                c = [x.get_text(" ", strip=True) for x in tr.find_all(["td", "th"])]
                if len(c) >= 2: out["codes"][c[0].upper()] = c[1] + (f" ({c[2]})" if len(c) > 2 and c[2] else "")
            continue
        if not any(r in low for r in ("plaats", "rank", "pos", "place", "pl.")) and not any(RACE.match(h) for h in header):
            continue
        cap = t.find("caption")
        if cap is None:                                  # newer Sailwave: <div class="caption summarycaption"> between the heading and the table
            prev = t.find_previous(["table", "div"], class_=lambda c: c and "summarycaption" in c)
            cap = prev if prev is not None and prev.find_next("table") is t else None
        cap = re.sub(r"\s+", " ", cap.get_text(" ", strip=True)) if cap else ""
        h3 = t.find_previous("h3")
        heading = h3.get_text(" ", strip=True) if h3 else ""
        g = lambda k: (re.search(k + r"\s*:\s*([^,]+)", cap) or [None, None])[1]
        races = [h for h in header if RACE.match(h)]
        if not races:
            # standing over a season: one column per race day ('STA', 'Plané', 'SC TA 26-3-06') between the rider columns and Totaal
            tot = next((i for i, h in enumerate(low) if h in TOTAL or h in NETT), None)
            first = next((i for i, h in enumerate(low) if h not in INFO), None)
            if tot is not None and first is not None and first < tot:
                races = header[first:tot]
                if len(set(races)) < len(races):                     # 'STA' twice: number the duplicates
                    seen, cnt = {}, {h: races.count(h) for h in races}
                    for i, h in enumerate(list(races)):
                        seen[h] = seen.get(h, 0) + 1
                        if cnt[h] > 1: races[i] = f"{h} ({seen[h]})"
                    header = header[:first] + races + header[tot:]
        rows = []
        for tr in trs[1:]:
            c = [x.get_text(" ", strip=True) for x in tr.find_all(["td", "th"])]
            if len(c) < len(header) - 1 or not any(c): continue
            cells = dict(zip(header, c))
            rk = next((v for h, v in cells.items() if h.lower() in ("plaats", "rank", "pos", "pos.", "place", "pl.")), c[0])
            r = {"rank_published": rk, "rank": rank_of(rk), "cells": cells, "points": [], "codes": {}, "discarded": [], "total": None, "net": None}
            for i, h in enumerate(races, 1):
                pts, code, disc = parse_cell(cells.get(h, ""))
                r["points"].append(pts)
                if code: r["codes"][h] = code
                if disc: r["discarded"].append(i)
            for h, v in cells.items():
                if h.lower() in TOTAL: r["total"] = num(v.replace("(", "").replace(")", "")) if re.match(r"^\(?\d", v) else None
                if h.lower() in NETT: r["net"] = num(v) if re.match(r"^\d", v) else None
            if r["net"] is None and not any(h.lower() in NETT for h in header): r["net"] = r["total"]      # only 'Total' published
            rows.append(r)
        out["tables"].append({"heading": heading, "caption": cap, "sailed": g("Sailed"), "discards": g("Discards"), "to_count": g("To count"),
                              "entries": int(g("Entries")) if g("Entries") and g("Entries").strip().isdigit() else None,
                              "scoring": g("Scoring system"), "header": header, "races": races, "rows": rows})
    for h in s.find_all("h3"):
        nxt = h.find_next(["h3", "table"])
        if nxt is None or nxt.name == "h3":
            txt = h.get_text(" ", strip=True)
            if txt and not txt.lower().startswith("scoring codes"): out["notes"].append(txt)
    return out
