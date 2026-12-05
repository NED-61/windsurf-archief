"""Download one result file (pdf/html/mht/doc/xls/xlsx) and print its text.

Usage:  venv/Scripts/python -I fetchdoc.py URL [--grep REGEX] [--chars N]

The file is saved in ronde2/dl/ (untrusted data, never executed) together with
a .txt file holding the extracted text. Prints type, size, pages and an excerpt.
"""
import email
import hashlib
import os
import re
import sys
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
DL = os.path.join(os.path.dirname(HERE), "dl")
MAX = 40 * 1024 * 1024


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (archive research)"})
    with urllib.request.urlopen(req, timeout=90) as r:
        data = r.read(MAX + 1)
    if len(data) > MAX:
        raise SystemExit("too large")
    return data


def html_text(raw):
    from bs4 import BeautifulSoup
    soup = BeautifulSoup(raw, "html.parser")
    for t in soup(["script", "style"]):
        t.decompose()
    rows = []
    for tr in soup.find_all("tr"):
        cells = [c.get_text(" ", strip=True) for c in tr.find_all(["td", "th"])]
        if any(cells):
            rows.append(" | ".join(cells))
    if rows:
        return "\n".join(rows)
    return re.sub(r"\n\s*\n+", "\n", soup.get_text("\n"))


def to_text(data):
    if data[:4] == b"%PDF":
        import io
        import pdfplumber
        out = []
        with pdfplumber.open(io.BytesIO(data)) as pdf:
            for p in pdf.pages:
                out.append(p.extract_text() or "")
            return "pdf", len(pdf.pages), "\n".join(out)
    if data[:8] == b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1":
        try:
            import xlrd
            book = xlrd.open_workbook(file_contents=data)
            lines = []
            for sh in book.sheets():
                lines.append("## sheet " + sh.name)
                for r in range(sh.nrows):
                    lines.append(" | ".join(str(v) for v in sh.row_values(r)))
            return "xls", book.nsheets, "\n".join(lines)
        except Exception:
            wide = [m.decode("utf-16le") for m in re.findall(rb"(?:[\x09\x20-\x7e]\x00){4,}", data)]
            narrow = [m.decode("latin-1") for m in re.findall(rb"[\x09\x20-\x7e\xc0-\xff]{4,}", data)]
            runs = wide if sum(map(len, wide)) > sum(map(len, narrow)) else narrow
            return "doc", 0, "\n".join(r.replace("\t", " | ") for r in runs)
    if data[:2] == b"PK":
        import io
        import openpyxl
        wb = openpyxl.load_workbook(io.BytesIO(data), read_only=True, data_only=True)
        lines = []
        for ws in wb.worksheets:
            lines.append("## sheet " + ws.title)
            for row in ws.iter_rows(values_only=True):
                if any(v is not None for v in row):
                    lines.append(" | ".join("" if v is None else str(v) for v in row))
        return "xlsx", len(wb.worksheets), "\n".join(lines)
    head = data[:2000].lower()
    if b"mime-version" in head or b"multipart/related" in head:
        msg = email.message_from_bytes(data)
        for part in msg.walk():
            if part.get_content_type() == "text/html":
                raw = part.get_payload(decode=True) or b""
                cs = part.get_content_charset() or "latin-1"
                return "mht", 1, html_text(raw.decode(cs, "ignore"))
    for enc in ("utf-8", "latin-1"):
        try:
            return "html", 1, html_text(data.decode(enc))
        except UnicodeDecodeError:
            continue
    return "unknown", 0, ""


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    args = sys.argv[1:]
    if not args:
        raise SystemExit(__doc__)
    url = args[0]
    grep = None
    chars = 3000
    if "--grep" in args:
        grep = re.compile(args[args.index("--grep") + 1], re.I)
    if "--chars" in args:
        chars = int(args[args.index("--chars") + 1])
    os.makedirs(DL, exist_ok=True)
    data = fetch(url)
    tail = re.sub(r"[^A-Za-z0-9._-]+", "_", url.rstrip("/").split("/")[-1])[-60:] or "file"
    name = hashlib.sha1(url.encode()).hexdigest()[:8] + "_" + tail
    with open(os.path.join(DL, name), "wb") as f:
        f.write(data)
    kind, pages, text = to_text(data)
    with open(os.path.join(DL, name + ".txt"), "w", encoding="utf-8") as f:
        f.write(url + "\n\n" + text)
    lines = [l for l in text.splitlines() if l.strip()]
    print(f"url: {url}\nsaved: dl/{name}\ntype: {kind}  bytes: {len(data)}  pages/sheets: {pages}  text lines: {len(lines)}")
    if grep:
        hits = [l for l in lines if grep.search(l)]
        print(f"--- {len(hits)} lines match {grep.pattern!r} (first 60)")
        print("\n".join(hits[:60]))
    print(f"--- first {chars} chars")
    print(text[:chars])


if __name__ == "__main__":
    main()
