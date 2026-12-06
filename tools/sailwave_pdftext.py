#!/usr/bin/env python3
"""Reads a Sailwave results page that was printed from the browser to pdf (a text pdf) into tables, with the same output as
sailwave_html.tables(): per fleet a heading, the 'Sailed: n, Discards: d, To count: c, Entries: N, Scoring system: X' line,
a header row (Plaats/Rank, Competitor/CrewName, Nat, Sailno, Division, ..., R1..Rn, Total, Nett) and one row per rider.

In these pdfs every cell is centred in its column, so each word goes to the column whose heading centre is nearest.
Race columns that are empty for a whole fleet were not sailed by that fleet (Sailwave prints the race numbers of the
whole event, e.g. FOIL sailed R5-R8 only) and are dropped from that table; the published race numbers are kept.

    tables(path) -> {"title", "subtitle", "titles", "notes", "codes", "tables": [{"heading", "caption", "sailed", "discards",
                     "to_count", "entries", "scoring", "header", "races", "rows", "loose_lines"}]}
"""
import re
import pdfplumber

from sailwave_html import parse_cell, rank_of

CAP = re.compile(r"Sailed:\s*(\d+),\s*Discards:\s*(\d+),\s*To count:\s*(\d+),\s*Entries:\s*(\d+),\s*Scoring system:\s*(.+)$")
RANKTOK = re.compile(r"^(\d+)(st|nd|rd|th|e)?$")
RACE = re.compile(r"^R\d+$")
RANK_HEADS = ("plaats", "rank", "pos", "place", "pl.")
NAME_HEADS = ("competitor", "crewname", "helmname", "naam", "name")
MINUS = re.compile(r"^-(\d+(?:\.\d+)?)$")          # '-3' = discarded 3 (some exports write discards with a minus instead of brackets)


def lines_of(page, tol=3.0):
    out = []
    for w in sorted(page.extract_words(x_tolerance=1.5), key=lambda w: (w["top"], w["x0"])):
        if out and abs(out[-1][0] - w["top"]) <= tol: out[-1][1].append(w)
        else: out.append([w["top"], [w]])
    return [sorted(ws, key=lambda w: w["x0"]) for _, ws in out]


def cx(w):
    return (w["x0"] + w["x1"]) / 2


def header_cols(ws):
    cols = []
    for w in ws:
        if cols and w["x0"] - cols[-1]["x1"] <= 4 and not RACE.match(w["text"]) and not RACE.match(cols[-1]["name"]):
            cols[-1] = {"name": cols[-1]["name"] + " " + w["text"], "x0": cols[-1]["x0"], "x1": w["x1"]}      # 'Sub div'
        else:
            cols.append({"name": w["text"], "x0": w["x0"], "x1": w["x1"]})
    for c in cols: c["cx"] = (c["x0"] + c["x1"]) / 2
    return cols


def tables(path):
    with pdfplumber.open(path) as pdf:
        lines = [ws for page in pdf.pages for ws in lines_of(page)]
    out = {"title": "", "subtitle": "", "titles": [], "page_title": "", "notes": [], "codes": {}, "tables": []}
    cur, cap, prev_txt = None, None, ""
    for ws in lines:
        txt = " ".join(w["text"] for w in ws)
        m = CAP.search(txt)
        if m:
            cap = (m, prev_txt); prev_txt = txt; continue
        if ws[0]["text"].lower() in RANK_HEADS and any(RACE.match(w["text"]) for w in ws):
            cols = header_cols(ws)
            names = [c["name"] for c in cols]
            if cap is None and cur is not None and names == cur["header"]:      # header repeated on the next page
                prev_txt = txt; continue
            mm, heading = cap if cap else (None, "")
            cur = {"heading": heading, "caption": mm.group(0) if mm else "", "sailed": mm.group(1) if mm else None,
                   "discards": mm.group(2) if mm else None, "to_count": mm.group(3) if mm else None,
                   "entries": int(mm.group(4)) if mm else None, "scoring": mm.group(5).strip() if mm else None,
                   "header": names, "races": [n for n in names if RACE.match(n)], "rows": [], "loose_lines": [], "_cols": cols}
            out["tables"].append(cur); cap = None; prev_txt = txt; continue
        if cur is None:
            out["titles"].append(txt); prev_txt = txt; continue
        if "Sailwave" in txt or txt.startswith("www."):
            prev_txt = txt; continue
        if not RANKTOK.match(ws[0]["text"]):
            if not CAP.search(txt): cur["loose_lines"].append(txt)
            prev_txt = txt; continue
        cols = cur["_cols"]
        cells = {c["name"]: [] for c in cols}
        for w in ws[1:]:
            c = min(cols[1:], key=lambda c: abs(c["cx"] - cx(w)))
            cells[c["name"]].append(w["text"])
        name_col = next((c["name"] for c in cols if c["name"].lower() in NAME_HEADS), None)
        nat_col = next((c["name"] for c in cols if c["name"].lower() == "nat"), None)
        if name_col and nat_col and len(cells[nat_col]) > 1:          # a long (centred) name reaches past the middle of the Nat column
            cells[name_col] += cells[nat_col][:-1]; cells[nat_col] = cells[nat_col][-1:]
        cells = {k: " ".join(v) for k, v in cells.items()}
        cells[cols[0]["name"]] = ws[0]["text"]
        r = {"rank_published": ws[0]["text"], "rank": rank_of(ws[0]["text"]), "cells": cells, "points": [], "codes": {}, "discarded": [],
             "total": None, "net": None}
        for h, v in cells.items():
            if h.lower() in ("total", "totaal"): r["total"] = float(v) if re.fullmatch(r"\d+(\.\d+)?", v) else None
            if h.lower() in ("nett", "net", "netto"): r["net"] = float(v) if re.fullmatch(r"\d+(\.\d+)?", v) else None
        cur["rows"].append(r)
        prev_txt = txt
    for t in out["tables"]:
        sailed = [h for h in t["races"] if any(r["cells"].get(h) for r in t["rows"])]
        t["races"] = sailed
        for r in t["rows"]:
            for i, h in enumerate(sailed, 1):
                v = r["cells"].get(h, "")
                m = MINUS.match(v)
                if m: t["minus_discards"] = True
                pts, code, disc = parse_cell(f"({m.group(1)})" if m else v)
                r["points"].append(pts)
                if code: r["codes"][h] = code
                if disc: r["discarded"].append(i)
        del t["_cols"]
    if out["titles"]: out["title"] = out["titles"][0]
    if len(out["titles"]) > 1: out["subtitle"] = out["titles"][1]
    return out


def tables_wrapped(path, row_gap=11.0):
    """Like tables(), for printouts with left-aligned cells whose text wraps over several lines (newer Sailwave with Club and
    Boat Team columns, e.g. IJspegel Trofee 2026): the header continues on the lines below it ('Boat' / 'Name'), a row starts with
    a rank ('1st') and continues on the lines directly below it (closer than row_gap pt). Each word goes to the column whose heading
    starts at or left of it; the words of a cell are joined in reading order ('(4.0' + 'OCS)' = '(4.0 OCS)'). Per row also 'words'
    (line within the row, x0, text, column index), so that text that wraps across neighbouring columns (a long name) can be rebuilt."""
    with pdfplumber.open(path) as pdf:
        pages = [lines_of(page, tol=2.0) for page in pdf.pages]
    out = {"title": "", "subtitle": "", "titles": [], "notes": [], "codes": {}, "tables": []}
    cur, cap, row, last_top, in_header = None, None, None, None, False
    for lines in pages:
        last_top = None
        for k, ws in enumerate(lines):
            txt = " ".join(w["text"] for w in ws)
            top = ws[0]["top"]
            gap = (top - last_top) if last_top is not None else 99
            m = CAP.search(txt)
            if m:
                cap = (m, heading); row = None; in_header = False; last_top = top; continue
            nxt = " ".join(w["text"] for w in lines[k + 1]) if k + 1 < len(lines) else ""
            if CAP.search(nxt):                                  # the line above a caption is the heading of the next table
                heading = txt; row = None; last_top = top; continue
            if ws[0]["text"].lower() in RANK_HEADS and any(RACE.match(w["text"]) for w in ws):
                cols = [{"name": w["text"], "x0": w["x0"]} for w in ws]
                if cap is None and cur is not None and [c["name"].split()[0] for c in cols] == [c.split()[0] for c in cur["header"]]:
                    in_header = True; row = None; last_top = top; continue          # header repeated on the next page
                mm, head = cap if cap else (None, "")
                cur = {"heading": head, "caption": mm.group(0) if mm else "", "sailed": mm.group(1) if mm else None,
                       "discards": mm.group(2) if mm else None, "to_count": mm.group(3) if mm else None,
                       "entries": int(mm.group(4)) if mm else None, "scoring": mm.group(5).strip() if mm else None,
                       "header": None, "races": [], "rows": [], "loose_lines": [], "_cols": cols}
                out["tables"].append(cur); cap = None; row = None; in_header = True; last_top = top; continue
            if cur is None:
                out["titles"].append(txt); last_top = top; continue
            if "Sailwave" in txt or txt.startswith("www."):
                row = None; last_top = top; continue
            col_of = lambda w: max((c for c in cur["_cols"] if c["x0"] <= w["x0"] + 3), key=lambda c: c["x0"], default=cur["_cols"][0])
            if in_header and not RANKTOK.match(ws[0]["text"]):
                for w in ws:
                    c = col_of(w)
                    if not RACE.match(c["name"]): c.setdefault("more", []).append(w["text"])
                last_top = top; continue
            in_header = False
            if RANKTOK.match(ws[0]["text"]):
                row = {"rank_published": ws[0]["text"], "rank": rank_of(ws[0]["text"]), "_cells": {c["name"]: [] for c in cur["_cols"]}, "words": [], "_line": 0}
                cur["rows"].append(row); words = ws[1:]
            elif row is not None and gap < row_gap:
                words = ws; row["_line"] += 1
            else:
                cur["loose_lines"].append(txt); row = None; last_top = top; continue
            for w in words:
                c = col_of(w)
                row["_cells"][c["name"]].append(w["text"])
                row["words"].append({"line": row["_line"], "x0": round(w["x0"], 1), "text": w["text"], "col": cur["_cols"].index(c)})
            last_top = top
    for t in out["tables"]:
        names = {c["name"]: " ".join([c["name"]] + c.get("more", [])) for c in t["_cols"]}
        t["header"] = [names[c["name"]] for c in t["_cols"]]
        allraces = [c["name"] for c in t["_cols"] if RACE.match(c["name"])]
        for r in t["rows"]:
            r["cells"] = {names[k]: " ".join(v) for k, v in r.pop("_cells").items()}; r.pop("_line")
            r["cells"][t["header"][0]] = r["rank_published"]
        t["races"] = [h for h in allraces if any(r["cells"].get(h) for r in t["rows"])]
        for r in t["rows"]:
            r.update(points=[], codes={}, discarded=[], total=None, net=None)
            for h, v in r["cells"].items():
                if h.lower() in ("total", "totaal"): r["total"] = float(v) if re.fullmatch(r"\d+(\.\d+)?", v) else None
                if h.lower() in ("nett", "net", "netto"): r["net"] = float(v) if re.fullmatch(r"\d+(\.\d+)?", v) else None
            for i, h in enumerate(t["races"], 1):
                pts, code, disc = parse_cell(r["cells"].get(h, ""))
                r["points"].append(pts)
                if code: r["codes"][h] = code
                if disc: r["discarded"].append(i)
        del t["_cols"]
    if out["titles"]: out["title"] = out["titles"][0]
    if len(out["titles"]) > 1: out["subtitle"] = out["titles"][1]
    return out
