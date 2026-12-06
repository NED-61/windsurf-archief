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
