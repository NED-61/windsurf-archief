#!/usr/bin/env python3
"""Back-up of the source files to a folder on the NAS (or any other folder).

Copies local-only/, every bronnen/ folder in archive/, data/backlog/ and what is still waiting in inbox/. Only adds: nothing is deleted or overwritten on either side.
So it can run on more than one PC; the NAS then holds the files of all of them together. Every copy is read back and compared (sha256).
At the end: which originals from data/registry.json are not on the NAS yet (they are on another PC).

    python tools/backup_bronnen.py --naar \\\\server\\map\\bronnen      first time; the folder is remembered in local-only/backup-map.txt (not in git)
    python tools/backup_bronnen.py                                  after that (or double-click backup-bronnen.bat)
    python tools/backup_bronnen.py --controle                       also read every file that is already there and compare it
"""
import argparse, hashlib, json, os, shutil, sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONFIG = ROOT / "local-only/backup-map.txt"
TEMP = ".deel"                                                        # a copy that is not finished or not checked yet
SKIP = {"Thumbs.db", ".DS_Store", "desktop.ini", CONFIG.name}


def lp(p):
    """Path for Windows calls without the limit of 260 characters."""
    p = os.path.abspath(p)
    if os.name != "nt" or p.startswith("\\\\?\\"): return p
    return "\\\\?\\UNC\\" + p[2:] if p.startswith("\\\\") else "\\\\?\\" + p


def sha(p):
    h = hashlib.sha256()
    with open(lp(p), "rb") as f:
        while b := f.read(1 << 20): h.update(b)
    return h.hexdigest()


def walk(top):
    for d, _, names in os.walk(lp(top)):
        for n in names:
            if n not in SKIP and not n.endswith(TEMP): yield Path(os.path.relpath(os.path.join(d, n), lp(ROOT)))


def sources():
    yield from walk(ROOT / "local-only")
    yield from walk(ROOT / "data/backlog")
    for f in walk(ROOT / "archive"):
        if "bronnen" in f.parts: yield f
    for f in walk(ROOT / "inbox"):
        if f.name != "README.md": yield f


def target(arg):
    if arg: return Path(arg)
    if CONFIG.exists(): return Path(CONFIG.read_text(encoding="utf-8").strip())
    if not sys.stdin.isatty(): sys.exit("Geef de eerste keer de map op: --naar <map>")
    answer = input("Naar welke map moet de back-up? (bijvoorbeeld \\\\server\\map\\bronnen): ").strip().strip('"')
    return Path(answer) if answer else sys.exit("Geen map opgegeven.")


def copy(src, dst):
    os.makedirs(lp(dst.parent), exist_ok=True)
    part = dst.with_name(dst.name + TEMP)
    shutil.copy2(lp(src), lp(part))
    if sha(part) != sha(src): raise OSError("de kopie is niet gelijk aan het origineel")
    os.rename(lp(part), lp(dst))                                       # fails on Windows if the file exists by now: never overwrites


def main():
    for s in (sys.stdout, sys.stderr): s.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(); ap.add_argument("--naar"); ap.add_argument("--controle", action="store_true"); a = ap.parse_args()
    dest = target(a.naar)
    if not dest.is_absolute(): sys.exit(f"Geef een volledige map op, niet '{dest}'.")
    if ROOT == dest or ROOT in dest.parents: sys.exit("De back-up kan niet in de archiefmap zelf staan.")
    try: os.makedirs(lp(dest), exist_ok=True)
    except OSError as e: sys.exit(f"Kan niet bij {dest}. Staat de NAS aan en ben je ingelogd? ({e})")
    CONFIG.parent.mkdir(exist_ok=True); CONFIG.write_text(str(dest) + "\n", encoding="utf-8")
    files = sorted(sources())
    print(f"{len(files)} bronbestanden op deze pc. Back-up naar {dest}")
    new = size = same = 0; differ, failed = [], []

    def one(f):
        src, dst = ROOT / f, dest / f
        try:
            n = os.path.getsize(lp(src))
            if not os.path.exists(lp(dst)): copy(src, dst); return f, "new", n
            return f, "same" if n == os.path.getsize(lp(dst)) and (not a.controle or sha(src) == sha(dst)) else "differ", n
        except OSError as e: return f, e, 0

    with ThreadPoolExecutor(12) as pool:                               # thousands of small files: most of the time is waiting for the disk or the network
        for k, (f, what, n) in enumerate(pool.map(one, files), 1):
            if what == "new": new += 1; size += n
            elif what == "same": same += 1
            elif what == "differ": differ.append(f)
            else: failed.append((f, what))
            if k % 1000 == 0: print(f"  {k} van {len(files)}...", flush=True)
    print(f"\nNieuw gekopieerd en gecontroleerd: {new} ({size / 1e6:.1f} MB). Stond er al: {same}.")
    if differ: print(f"LET OP, {len(differ)} bestanden staan op de back-up met een andere inhoud (niets overschreven):"); [print("  ", x.as_posix()) for x in differ[:20]]
    if failed: print(f"LET OP, {len(failed)} bestanden zijn niet gelukt:"); [print("  ", x.as_posix(), "|", e) for x, e in failed[:20]]
    reg = json.loads((ROOT / "data/registry.json").read_text(encoding="utf-8"))["items"]
    known = sorted({i["archived"] for i in reg if i.get("archived")})
    miss = [p for p in known if not os.path.exists(lp(dest / p))]
    if miss:
        lst = dest / f"ontbreekt-{datetime.now():%Y-%m-%d}.txt"
        Path(lp(lst)).write_text("\n".join(miss) + "\n", encoding="utf-8")
        print(f"Van de {len(known)} bronnen in de administratie staan er {len(miss)} nog niet op de back-up. Die staan op een andere pc: start dit daar ook. Lijst: {lst}")
    else: print(f"Alle {len(known)} bronnen uit de administratie staan op de back-up.")
    return 1 if differ or failed else 0


if __name__ == "__main__":
    sys.exit(main())
